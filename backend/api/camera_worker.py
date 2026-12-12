"""Background camera capture, YOLO11s inference, and MJPEG frame buffering."""

import os
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, List, Optional, Set, Tuple, Union
from urllib.parse import urlparse

import cv2
import numpy as np

from backend.api.schemas import AlertEventSchema, StreamInfoSchema
from backend.decision.persistence_gate import PersistenceGate
from backend.decision.smoke_motion import SmokeMotionCheck
from backend.decision.state import AlertState, FrameEvidence


def candidate_sources(raw_source: str) -> List[Union[int, str]]:
    """Expand a user-provided camera input into ordered OpenCV source candidates.

    Supports USB indices ('0', '1'), quoted/unquoted local files, RTSP URLs,
    and bare or root HTTP Wi-Fi phone camera URLs (IP Webcam / DroidCam).
    """
    cleaned = raw_source.strip().strip('"').strip("'")
    if not cleaned:
        return []
    if cleaned.isdigit():
        return [int(cleaned)]
    if Path(cleaned).is_file():
        return [cleaned]

    lower = cleaned.lower()
    if lower.startswith(("rtsp://", "rtsps://")):
        return [cleaned]

    # Prepend http:// if the user entered bare host:port (e.g., 192.168.1.25:8080).
    if "://" not in cleaned and ":" in cleaned:
        cleaned = f"http://{cleaned}"
        lower = cleaned.lower()

    if lower.startswith(("http://", "https://")):
        parsed = urlparse(cleaned)
        if parsed.path in ("", "/"):
            base = cleaned.rstrip("/")
            # Try IP Webcam (/video) and DroidCam (/mjpegfeed, /videofeed) paths first.
            return [
                f"{base}/video",
                f"{base}/mjpegfeed",
                f"{base}/videofeed",
                cleaned,
            ]
    return [cleaned]


def _is_blank_or_splash_frame(frame: Any) -> bool:
    """Return True for pure-black or monochrome virtual-camera waiting/no-signal screens.

    Checks whether >=90% of pixels are near-black (<12) and any bright pixels
    are monochrome (e.g., Iriun/DroidCam loading spinner), so real nighttime
    fires with warm R>B color are never suppressed.
    """
    small = cv2.resize(frame, (160, 120), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    dark_ratio = float(np.mean(gray < 12))
    if dark_ratio < 0.90:
        return False
    # Check color spread (BGR channel difference) so warm night flames pass.
    b, g, r = small[:, :, 0], small[:, :, 1], small[:, :, 2]
    chroma = np.maximum(
        np.abs(r.astype(np.int16) - b.astype(np.int16)),
        np.abs(r.astype(np.int16) - g.astype(np.int16)),
    )
    return int(chroma.max()) < 25


def _read_valid_frame(cap: cv2.VideoCapture, attempts: int = 4) -> bool:
    """Read up to ``attempts`` frames and verify at least one non-black frame arrives."""
    for _ in range(attempts):
        ok, frame = cap.read()
        if ok and frame is not None and float(frame.mean()) >= 1.5:
            return True
    return False


def _open_capture(source: Union[int, str], verify_frame: bool = False) -> cv2.VideoCapture:
    """Open an OpenCV VideoCapture with Windows DirectShow/MSMF fallback for USB."""
    if isinstance(source, int) and sys.platform.startswith("win"):
        cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        if cap.isOpened() and (not verify_frame or _read_valid_frame(cap, attempts=3)):
            return cap
        cap.release()
        # Fall back to default MSMF backend when DirectShow cannot open/read the index.
        cap = cv2.VideoCapture(source)
        return cap

    cap = cv2.VideoCapture(source)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def probe_usb_cameras(
    active_indices: Set[int],
    max_index: int = 5,
) -> List[int]:
    """Probe local USB/UVC/virtual camera indices 0..max_index not already active."""
    if os.getenv("DISABLE_CAMERA_PROBE", "").strip().lower() in ("1", "true", "yes"):
        return []

    found: List[int] = []
    for idx in range(max_index + 1):
        if idx in active_indices:
            continue
        cap = _open_capture(idx, verify_frame=False)
        try:
            # Read up to 4 frames so Iriun/DroidCam virtual webcams can finish warm-up.
            if cap.isOpened() and _read_valid_frame(cap, attempts=4):
                found.append(idx)
        finally:
            cap.release()
    return found


class CameraWorker:
    """Dedicated background thread reading frames, running YOLO11s + PersistenceGate."""

    def __init__(
        self,
        stream_id: str,
        name: str,
        source: Union[int, str],
        gate: PersistenceGate,
        model: Any,
        sample_fps: float = 2.0,
        conf_threshold: float = 0.35,
        alarm_duration_sec: int = 5,
        model_lock: Optional[threading.Lock] = None,
        on_alert: Optional[Callable[[AlertEventSchema], None]] = None,
        smoke_motion: Optional[SmokeMotionCheck] = None,
        image_size: int = 640,
    ) -> None:
        """Initialize a camera worker for a single USB or IP video stream.

        ``image_size`` is the square detector input size in pixels, derived
        from ``data.image_size`` in the config by the stream manager; the
        other arguments describe the source, gate, model and alert callback.
        """
        self.image_size = image_size
        self.stream_id = stream_id
        self.name = name
        self.source = source
        self.source_str = str(source)
        self.source_type = "usb" if isinstance(source, int) else "ip"
        self.is_file_source = isinstance(source, str) and Path(source).is_file()
        self.gate = gate
        self.model = model
        self.model_lock = model_lock
        self.sample_fps = max(0.5, sample_fps)
        self.conf_threshold = conf_threshold
        self.alarm_duration_sec = alarm_duration_sec
        self.on_alert = on_alert
        self.smoke_motion = smoke_motion if smoke_motion is not None else SmokeMotionCheck()

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._latest_jpeg: Optional[bytes] = None
        self._running: bool = False
        self._last_boxes: List[Tuple[Tuple[int, int, int, int], str, Tuple[int, int, int]]] = []
        self._last_label: str = f"{stream_id} | NO_EVENT hits=0/{gate.n_of_m_window}"
        self._last_color: Tuple[int, int, int] = (0, 200, 0)
        self.session_id: str = uuid.uuid4().hex[:8]

        eff_fire, eff_smoke = gate.effective_thresholds()
        self.info = StreamInfoSchema(
            stream_id=stream_id,
            name=name,
            source=self.source_str,
            source_type=self.source_type,  # type: ignore[arg-type]
            status="LIVE",
            state=AlertState.NO_EVENT,
            alert_active=False,
            active_class=None,
            confidence=0.0,
            window_hits=0,
            window_size=gate.n_of_m_window,
            alarm_duration_sec=alarm_duration_sec,
            effective_fire_threshold=eff_fire,
            effective_smoke_threshold=eff_smoke,
            auto_threshold=gate.auto_threshold,
            fps=self.sample_fps,
            inference_latency_ms=0.0,
            last_event=None,
            video_url=f"/api/v1/streams/{stream_id}/video?session={self.session_id}",
        )

    def start(self) -> bool:
        """Verify the camera source opens and start the background capture thread."""
        cap = _open_capture(self.source, verify_frame=isinstance(self.source, int))
        if not cap.isOpened():
            cap.release()
            return False

        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop, args=(cap,), daemon=True
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        """Signal the capture thread to stop and wait for Windows camera release."""
        self._stop_event.set()
        self._running = False
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=4.0)
        with self._lock:
            self._latest_jpeg = None

    @property
    def is_alive(self) -> bool:
        """Return True while the camera capture thread is actively running."""
        return self._running and not self._stop_event.is_set()

    def get_latest_jpeg(self) -> Optional[bytes]:
        """Return the most recent annotated JPEG frame bytes."""
        with self._lock:
            return self._latest_jpeg

    def get_info(self) -> StreamInfoSchema:
        """Return a thread-safe snapshot of the current camera stream state."""
        with self._lock:
            return self.info.model_copy()

    def reset(self) -> AlertState:
        """Reset gate state, smoke motion history, cached boxes, and UI metadata immediately."""
        self.gate.reset()
        if self.smoke_motion is not None:
            self.smoke_motion.reset()
        eff_fire, eff_smoke = self.gate.effective_thresholds()
        with self._lock:
            self._last_boxes = []
            self._last_label = f"{self.stream_id} | NO_EVENT hits=0/{self.gate.n_of_m_window}"
            self._last_color = (0, 200, 0)
            self.info = self.info.model_copy(
                update={
                    "state": AlertState.NO_EVENT,
                    "alert_active": False,
                    "active_class": None,
                    "confidence": 0.0,
                    "window_hits": 0,
                    "effective_fire_threshold": eff_fire,
                    "effective_smoke_threshold": eff_smoke,
                }
            )
            return self.info.state

    def _draw_overlay(self, frame: Any) -> Any:
        """Draw the latest cached bounding boxes and gate status onto a frame copy."""
        annotated = frame.copy()
        for (x1, y1, x2, y2), box_label, color in self._last_boxes:
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                annotated,
                box_label,
                (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2,
            )
        cv2.putText(
            annotated,
            self._last_label,
            (12, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            self._last_color,
            2,
        )
        return annotated

    def _run_loop(self, cap: cv2.VideoCapture) -> None:
        """Continuously grab frames, run inference at sample_fps, and update state."""
        frame_idx = 0
        consecutive_failures = 0
        interval_sec = 1.0 / self.sample_fps
        native_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        file_frame_delay = (1.0 / native_fps) if self.is_file_source and native_fps > 0 else 0.01
        last_infer_ts = 0.0
        start_time = time.perf_counter()

        try:
            while not self._stop_event.is_set():
                loop_start = time.perf_counter()
                ok, frame = cap.read()
                if not ok or frame is None:
                    if self.is_file_source:
                        # Loop local video files cleanly instead of going OFFLINE at EOF.
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    consecutive_failures += 1
                    if consecutive_failures >= 15:
                        break
                    time.sleep(0.05)
                    continue

                consecutive_failures = 0
                now = time.perf_counter()

                # Run YOLO11s + PersistenceGate at target sample_fps; reuse cached boxes between ticks.
                if (now - last_infer_ts) >= interval_sec:
                    last_infer_ts = now
                    ts_sec = now - start_time
                    self._process_frame(frame, frame_idx, ts_sec)
                    frame_idx += 1

                annotated = self._draw_overlay(frame)
                ok_enc, buf = cv2.imencode(
                    ".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
                )
                if ok_enc:
                    with self._lock:
                        self._latest_jpeg = buf.tobytes()

                elapsed = time.perf_counter() - loop_start
                sleep_for = max(0.005, file_frame_delay - elapsed)
                time.sleep(sleep_for)
        finally:
            cap.release()
            # Brief pause lets Windows MediaFoundation release the hardware handle.
            time.sleep(0.15)
            with self._lock:
                self._running = False
                self._latest_jpeg = None
                self.info = self.info.model_copy(update={"status": "OFFLINE"})

    def _process_frame(self, frame: Any, frame_idx: int, ts_sec: float) -> None:
        """Run YOLO11s prediction (thread-safe) and update the N-of-M PersistenceGate.

        Takes the frame, its sample index and timestamp; returns nothing and
        updates the stream info, overlay and alerts in place.
        """
        t0 = time.perf_counter()
        if _is_blank_or_splash_frame(frame):
            # Skip YOLO on black/monochrome waiting screens (e.g., unpaired Iriun spinner).
            decision = self.gate.update(
                FrameEvidence(
                    frame_index=frame_idx,
                    timestamp_sec=ts_sec,
                    fire_score=0.0,
                    smoke_score=0.0,
                    physics_consistent=True,
                )
            )
            eff_fire, eff_smoke = self.gate.effective_thresholds()
            self._last_boxes = []
            self._last_label = f"{self.stream_id} | WAITING (NO SIGNAL)"
            self._last_color = (180, 180, 180)
            self._was_active = decision.alert_active
            with self._lock:
                self.info = self.info.model_copy(
                    update={
                        "status": "LIVE",
                        "state": decision.state,
                        "alert_active": decision.alert_active,
                        "active_class": decision.active_class,
                        "confidence": 0.0,
                        "window_hits": decision.window_hits,
                        "effective_fire_threshold": eff_fire,
                        "effective_smoke_threshold": eff_smoke,
                        "inference_latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }
                )
            return

        if self.smoke_motion is not None:
            self.smoke_motion.add(frame, ts_sec)
        fire_score = 0.0
        smoke_score = 0.0
        fire_boxes: List[Tuple[int, int, int, int, float]] = []
        smoke_boxes: List[Tuple[int, int, int, int, float]] = []
        boxes: List[Tuple[Tuple[int, int, int, int], str, Tuple[int, int, int]]] = []

        if self.model is not None:
            if self.model_lock is not None:
                with self.model_lock:
                    result = self.model.predict(
                        frame,
                        conf=self.conf_threshold,
                        imgsz=self.image_size,
                        verbose=False,
                    )[0]
            else:
                result = self.model.predict(
                    frame,
                    conf=self.conf_threshold,
                    imgsz=self.image_size,
                    verbose=False,
                )[0]
            for box in result.boxes:
                cls_name = str(result.names[int(box.cls)]).lower()
                conf = float(box.conf)
                x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                if (
                    cls_name == "smoke"
                    and self.smoke_motion is not None
                    and not self.smoke_motion.is_moving((x1, y1, x2, y2), confidence=conf)
                ):
                    # Static borderline smoke (likely specular glare): annotate & ignore.
                    boxes.append(((x1, y1, x2, y2), f"smoke(static) {conf:.2f}", (160, 160, 160)))
                    continue
                color = (0, 0, 255) if cls_name == "fire" else (0, 165, 255)
                boxes.append(((x1, y1, x2, y2), f"{cls_name} {conf:.2f}", color))
                if cls_name == "fire":
                    fire_score = max(fire_score, conf)
                    fire_boxes.append((x1, y1, x2, y2, conf))
                elif cls_name == "smoke":
                    smoke_score = max(smoke_score, conf)
                    smoke_boxes.append((x1, y1, x2, y2, conf))

        decision = self.gate.update(
            FrameEvidence(
                frame_index=frame_idx,
                timestamp_sec=ts_sec,
                fire_score=fire_score,
                smoke_score=smoke_score,
                physics_consistent=True,
                fire_boxes=tuple(fire_boxes),
                smoke_boxes=tuple(smoke_boxes),
            )
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        label = f"{self.stream_id} | {decision.state.value.upper()} hits={decision.window_hits}/{self.gate.n_of_m_window}"
        if decision.alert_active:
            label += f" ({decision.confidence:.2f})"
        status_color = (0, 0, 255) if decision.alert_active else (0, 200, 0)

        self._last_boxes = boxes
        self._last_label = label
        self._last_color = status_color

        event_time = self.info.last_event
        if decision.notify:
            event_time = datetime.now().strftime("%H:%M:%S")
            if self.on_alert is not None:
                self.on_alert(
                    AlertEventSchema(
                        stream_id=self.stream_id,
                        frame_index=frame_idx,
                        timestamp_sec=round(ts_sec, 2),
                        state=decision.state,
                        active_class=decision.active_class,
                        confidence=decision.confidence,
                        alarm_duration_sec=self.alarm_duration_sec,
                        reason=decision.reason,
                    )
                )

        eff_fire, eff_smoke = self.gate.effective_thresholds()
        with self._lock:
            self.info = self.info.model_copy(
                update={
                    "status": "LIVE",
                    "state": decision.state,
                    "alert_active": decision.alert_active,
                    "active_class": decision.active_class,
                    "confidence": round(decision.confidence, 4),
                    "window_hits": decision.window_hits,
                    "effective_fire_threshold": eff_fire,
                    "effective_smoke_threshold": eff_smoke,
                    "auto_threshold": self.gate.auto_threshold,
                    "inference_latency_ms": latency_ms,
                    "last_event": event_time,
                }
            )
        return
