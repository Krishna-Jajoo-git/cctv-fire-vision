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

from backend.api.push_capture import PushCapture, is_browser_source
from backend.api.schemas import AlertEventSchema, StreamInfoSchema
from backend.decision.persistence_gate import PersistenceGate
from backend.decision.scene_baseline import SceneBaseline
from backend.decision.shadow import ShadowVerifier
from backend.decision.severity import SeverityTracker, largest_area_fraction
from backend.decision.smoke_motion import SmokeMotionCheck
from backend.decision.state import AlertState, FrameEvidence


READ_FAILURE_LIMIT = 15  # failed reads in a row before a camera counts as offline
RECONNECT_DELAYS_SEC = (1.0, 2.0, 5.0, 10.0)  # wait before each retry; the last repeats
BROWSER_GIVE_UP_SEC = 300.0  # a closed browser tab never returns, so drop its camera


def candidate_sources(raw_source: str) -> List[Union[int, str]]:
    """Expand a user-provided camera input into ordered OpenCV source candidates.

    Supports USB indices ('0', '1'), quoted/unquoted local files, RTSP URLs,
    and bare or root HTTP Wi-Fi phone camera URLs (IP Webcam / DroidCam).
    """
    cleaned = raw_source.strip().strip('"').strip("'")
    if not cleaned:
        return []
    if is_browser_source(cleaned):
        return [cleaned]  # not a network address, despite the colon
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
    if is_browser_source(source):
        return PushCapture()  # type: ignore[return-value]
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
        severity: Optional[SeverityTracker] = None,
        scene_baseline: Optional[SceneBaseline] = None,
        shadow: Optional[ShadowVerifier] = None,
        on_status: Optional[Callable[["CameraWorker", bool], None]] = None,
    ) -> None:
        """Initialize a camera worker for a single USB or IP video stream.

        ``image_size`` is the square detector input size in pixels, derived
        from ``data.image_size`` in the config by the stream manager; the
        other arguments describe the source, gate, model and alert callback.
        ``severity`` turns a confirmed alert into stages that rise as the
        detection grows and decides when each phone alarm is sent; without it
        every confirmed alert is Stage 1 and notifies once. ``scene_baseline``
        makes the camera spend its first seconds learning which still,
        smoke-like spots are just the scene (a wall, a lamp); without it nothing
        is learned and every detection goes to the gate at once. ``on_status`` is
        called with (worker, online) when the camera drops out or comes back.
        """
        self.on_status = on_status
        self.scene_baseline = scene_baseline
        self.shadow = shadow  # count-only checks; never affects the alert decision
        self.severity = severity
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
        self._capture: Optional[cv2.VideoCapture] = None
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
            stage=0,
            max_stage=severity.max_stage if severity is not None else 1,
            profile=severity.profile.preset if severity is not None else None,
            confidence=0.0,
            window_hits=0,
            window_size=gate.n_of_m_window,
            alarm_duration_sec=alarm_duration_sec,
            effective_fire_threshold=eff_fire,
            effective_smoke_threshold=eff_smoke,
            auto_threshold=gate.auto_threshold,
            learning=scene_baseline.learning if scene_baseline is not None else False,
            learning_remaining_sec=(
                scene_baseline.remaining_sec(0.0) if scene_baseline is not None else 0.0
            ),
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

        self._capture = cap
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

    def push_frame(self, frame: Any) -> bool:
        """Hand an uploaded BGR frame to a browser camera. Returns False for other cameras."""
        if not isinstance(self._capture, PushCapture):
            return False
        self._capture.push(frame)
        return True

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
        if self.severity is not None:
            self.severity.reset()
        if self.smoke_motion is not None:
            self.smoke_motion.reset()
        if self.shadow is not None:
            self.shadow.reset()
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
                    "stage": 0,
                    "alarm_due": False,
                    "confidence": 0.0,
                    "window_hits": 0,
                    "effective_fire_threshold": eff_fire,
                    "effective_smoke_threshold": eff_smoke,
                }
            )
            return self.info.state

    def relearn(self) -> bool:
        """Forget the learned background and learn the surroundings again.

        Use this after the camera was moved or the scene changed. It does not
        touch the alert state. Do not use it right after a real fire: smoke that
        lingers in view could be learned as background.

        Returns:
            True if this camera has a scene baseline and it was restarted.
        """
        if self.scene_baseline is None:
            return False
        self.scene_baseline.reset()
        if self.smoke_motion is not None:
            self.smoke_motion.reset()  # re-establish the frame history for the static test
        with self._lock:
            self.info = self.info.model_copy(
                update={
                    "learning": self.scene_baseline.learning,
                    "learning_remaining_sec": self.scene_baseline.remaining_sec(0.0),
                    "background_regions": 0,
                }
            )
        return True

    def _smoke_is_static(self, box: Tuple[int, int, int, int]) -> bool:
        """Say whether the region of a smoke box shows no change over time.

        The confidence bypass of the motion check is skipped on purpose (a
        confidence of 0): a wall that is detected with high confidence must still
        be recognised as motionless.

        Args:
            box: ``(x1, y1, x2, y2)`` in pixels.

        Returns:
            True when the region is motionless; False when it moves, or when
            there is no motion check to tell.
        """
        return self.smoke_motion is not None and not self.smoke_motion.is_moving(box, 0.0)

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

    def _save_alert_snapshot(self, frame: Any, event_id: str) -> Optional[str]:
        """Save the annotated alert frame to outputs/alerts/<event_id>.jpg."""
        try:
            alerts_dir = Path("outputs/alerts")
            alerts_dir.mkdir(parents=True, exist_ok=True)
            out_path = alerts_dir / f"{event_id}.jpg"
            annotated = self._draw_overlay(frame)
            if cv2.imwrite(str(out_path), annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 88]):
                return f"/api/v1/alerts/{event_id}/snapshot"
        except Exception:
            pass
        return None

    def _set_online(self, online: bool) -> None:
        """Mark the camera LIVE or OFFLINE and report the change through ``on_status``."""
        with self._lock:
            if not online:
                self._latest_jpeg = None
            self.info = self.info.model_copy(update={"status": "LIVE" if online else "OFFLINE"})
        if self.on_status is not None:
            self.on_status(self, online)

    def _reopen(self, cap: cv2.VideoCapture, attempt: int) -> cv2.VideoCapture:
        """Release a failed capture, wait, and open the source again.

        Args:
            cap: The capture that stopped delivering frames.
            attempt: Retries already made since the camera dropped.

        Returns:
            The new capture (it may not be open yet), or ``cap`` if the worker is stopping.
        """
        cap.release()
        delay = RECONNECT_DELAYS_SEC[min(attempt, len(RECONNECT_DELAYS_SEC) - 1)]
        if self._stop_event.wait(delay):
            return cap
        self._capture = _open_capture(self.source)
        return self._capture

    def _run_loop(self, cap: cv2.VideoCapture) -> None:
        """Continuously grab frames, run inference at sample_fps, and update state."""
        frame_idx = 0
        consecutive_failures = 0
        offline_since: Optional[float] = None
        reconnect_attempts = 0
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
                    if consecutive_failures < READ_FAILURE_LIMIT:
                        time.sleep(0.05)
                        continue
                    # The gate is left as it is: a fire may be what cut the camera off.
                    if offline_since is None:
                        offline_since = time.perf_counter()
                        self._set_online(False)
                    if isinstance(cap, PushCapture):
                        # Uploaded frames resume by themselves; there is nothing to reopen.
                        if time.perf_counter() - offline_since > BROWSER_GIVE_UP_SEC:
                            break
                    else:
                        cap = self._reopen(cap, reconnect_attempts)
                        reconnect_attempts += 1
                    continue

                consecutive_failures = 0
                if offline_since is not None:
                    offline_since = None
                    reconnect_attempts = 0
                    if self.smoke_motion is not None:
                        self.smoke_motion.reset()  # old frames would look like movement
                    self._set_online(True)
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

    def _update_severity(
        self, decision: Any, boxes: Any, frame: Any
    ) -> Tuple[int, bool]:
        """Advance the severity stage for one sampled frame.

        Args:
            decision: The gate's ``GateDecision`` for this frame.
            boxes: ``(x1, y1, x2, y2, conf)`` boxes of the alerting class this frame.
            frame: BGR frame ``(H, W, 3)``, used for the frame area.

        Returns:
            ``(stage, notify)``: the current stage (0 with no alert) and whether a
            phone alarm should go out now.
        """
        if self.severity is None:
            return (1 if decision.alert_active else 0), decision.notify
        height, width = frame.shape[:2]
        active = decision.active_class if decision.alert_active else None
        step = self.severity.update(active, largest_area_fraction(boxes, width, height))
        return step.stage, step.notify

    def _alarm_due(self, decision: Any, stage: int) -> bool:
        """Say whether the dashboard should alarm for this camera right now.

        Args:
            decision: The gate's ``GateDecision`` for this frame.
            stage: The current severity stage (0 with no alert).

        Returns:
            True when an alert is active and its stage has reached the stage this
            camera's place alarms at (always true without a severity tracker).
        """
        if not decision.alert_active:
            return False
        if self.severity is None:
            return True
        return stage >= self.severity.profile.notify_stage(decision.active_class)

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
            stage, _ = self._update_severity(decision, (), frame)  # no boxes: no growth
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
                        "stage": stage,
                        "alarm_due": self._alarm_due(decision, stage),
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
        # (box, is_static) for each smoke-like detection, for the learning phase.
        learned_smoke: List[Tuple[Tuple[int, int, int, int], bool]] = []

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
                    if self.scene_baseline is not None and self.scene_baseline.learning:
                        learned_smoke.append(((x1, y1, x2, y2), True))  # still counts as a sighting
                    continue
                if cls_name == "smoke" and self.scene_baseline is not None:
                    smoke_box = (x1, y1, x2, y2)
                    static = self._smoke_is_static(smoke_box)
                    if self.scene_baseline.learning:
                        learned_smoke.append((smoke_box, static))
                        if static:
                            # A still smoke-like spot while learning: probably the scene
                            # (a wall, a lamp). Show it, but do not feed it to the gate.
                            boxes.append((smoke_box, f"smoke(learning) {conf:.2f}", (160, 160, 160)))
                            continue
                    elif self.scene_baseline.is_background(smoke_box, static):
                        # Learned background that has not moved or grown: ignore it.
                        boxes.append((smoke_box, f"background {conf:.2f}", (160, 160, 160)))
                        continue
                color = (0, 0, 255) if cls_name == "fire" else (0, 165, 255)
                boxes.append(((x1, y1, x2, y2), f"{cls_name} {conf:.2f}", color))
                if cls_name == "fire":
                    fire_score = max(fire_score, conf)
                    fire_boxes.append((x1, y1, x2, y2, conf))
                elif cls_name == "smoke":
                    smoke_score = max(smoke_score, conf)
                    smoke_boxes.append((x1, y1, x2, y2, conf))

        # Feed the learning phase once per sampled frame, even when nothing was found,
        # so "how often a spot appeared" is measured against all frames.
        if self.scene_baseline is not None and self.scene_baseline.learning:
            self.scene_baseline.observe(ts_sec, learned_smoke)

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
        if self.shadow is not None:
            strongest = max(fire_boxes + smoke_boxes, key=lambda b: b[4], default=None)
            self.shadow.update(frame, strongest[:4] if strongest else None, ts_sec)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        # Growth is measured on the class that is alerting, so smoke boxes cannot
        # push a fire stage up and the other way round.
        active_boxes = fire_boxes if decision.active_class == "fire" else smoke_boxes
        stage, notify = self._update_severity(decision, active_boxes, frame)

        label = f"{self.stream_id} | {decision.state.value.upper()} hits={decision.window_hits}/{self.gate.n_of_m_window}"
        if decision.alert_active:
            label += f" stage {stage} ({decision.confidence:.2f})"
        status_color = (0, 0, 255) if decision.alert_active else (0, 200, 0)
        learning = self.scene_baseline is not None and self.scene_baseline.learning
        remaining = self.scene_baseline.remaining_sec(ts_sec) if self.scene_baseline else 0.0
        if learning and not decision.alert_active:
            # Say plainly that the camera is still getting to know the place.
            label = f"{self.stream_id} | LEARNING SURROUNDINGS {remaining:.0f}s"
            status_color = (255, 170, 0)

        self._last_boxes = boxes
        self._last_label = label
        self._last_color = status_color

        event_time = self.info.last_event
        if notify:
            event_time = datetime.now().strftime("%H:%M:%S")
            event_id = uuid.uuid4().hex
            snapshot_url = self._save_alert_snapshot(frame, event_id)
            if self.on_alert is not None:
                self.on_alert(
                    AlertEventSchema(
                        event_id=event_id,
                        stream_id=self.stream_id,
                        frame_index=frame_idx,
                        timestamp_sec=round(ts_sec, 2),
                        state=decision.state,
                        active_class=decision.active_class,
                        confidence=decision.confidence,
                        alarm_duration_sec=self.alarm_duration_sec,
                        reason=decision.reason,
                        stage=max(1, stage),
                        verification=(
                            self.shadow.on_alert(decision.active_class)
                            if self.shadow is not None
                            else None
                        ),
                        snapshot_url=snapshot_url,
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
                    "stage": stage,
                    "alarm_due": self._alarm_due(decision, stage),
                    "confidence": round(decision.confidence, 4),
                    "window_hits": decision.window_hits,
                    "effective_fire_threshold": eff_fire,
                    "effective_smoke_threshold": eff_smoke,
                    "auto_threshold": self.gate.auto_threshold,
                    "learning": learning,
                    "learning_remaining_sec": round(remaining, 1),
                    "background_regions": (
                        self.scene_baseline.region_count if self.scene_baseline else 0
                    ),
                    "inference_latency_ms": latency_ms,
                    "shadow_counts": dict(self.shadow.counts) if self.shadow else None,
                    "last_event": event_time,
                }
            )
        return
