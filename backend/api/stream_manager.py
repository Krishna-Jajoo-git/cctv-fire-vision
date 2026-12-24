"""Per-stream PersistenceGate management, config loading, and mock/live inference."""

import json
import logging
import os
import threading
import time
import urllib.request
from pathlib import Path
from typing import Tuple, Any, Dict, List, Literal, Optional, Set, Union

import yaml

from backend.api.camera_worker import CameraWorker, candidate_sources, probe_usb_cameras
from backend.api.push_capture import is_browser_source
from backend.decision.location_profile import (
    CameraAnswers,
    LocationProfile,
    resolve_profile,
)
from backend.decision.scene_baseline import SceneBaseline
from backend.decision.severity import SeverityTracker
from backend.decision.shadow import ShadowVerifier, TemporalScorer
from backend.storage.alert_store import build_alert_store
from model.physics.optical_flow import OpticalFlowAnalyzer
from backend.decision.smoke_motion import SmokeMotionCheck
from backend.api.schemas import (
    AlertEventSchema,
    CameraAnswersSchema,
    DecisionSchema,
    GateConfigSchema,
    MetricsSummaryResponse,
    StreamInfoSchema,
    TemporalScoresSchema,
    UpdateGateConfigRequest,
    WindowInferenceRequest,
    WindowInferenceResponse,
)
from backend.decision.persistence_gate import PersistenceGate
from backend.decision.state import AlertState, FrameEvidence

logger = logging.getLogger(__name__)

WEBHOOK_RETRY_DELAYS_SEC = (2.0, 10.0, 30.0)  # waits between delivery attempts


def _load_yaml_config(config_path: Path) -> Dict[str, Any]:
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    return data if isinstance(data, dict) else {}


def _cuda_available() -> bool:
    try:
        import torch

        return bool(torch.cuda.is_available())
    except ImportError:
        return False


class StreamManager:
    """Manages isolated PersistenceGate instances and inference per camera stream."""

    def __init__(self, config_path: Path = Path("shared/configs/config.yaml")) -> None:
        self.config_path = config_path
        self.config = _load_yaml_config(config_path)
        self.gate_cfg = self.config.get("decision_gate", {})
        self.data_cfg = self.config.get("data", {})
        self.spatial_cfg = self.config.get("spatial_detector", {})
        self.physics_cfg = self.config.get("physics", {})
        self.smoke_motion_cfg = self.physics_cfg.get("smoke_motion", {})
        self.alarm_cfg = self.config.get("alarm", {})
        self.severity_cfg = self.config.get("severity", {})
        self.profiles_cfg = self.config.get("location_profiles", {})
        self.scene_cfg = self.config.get("scene_baseline", {})
        self.paths_cfg = self.config.get("paths", {})
        self.gates: Dict[str, PersistenceGate] = {}
        self.workers: Dict[str, CameraWorker] = {}
        self.model_path: Optional[str] = None
        self.alert_store = build_alert_store(
            self.config.get("storage", {}), os.getenv("ALERT_STORE", "").strip() or None
        )
        self.temporal_cfg = self.config.get("temporal_model", {})
        self._workers_lock = threading.Lock()
        self._model_lock = threading.Lock()
        self._closing = threading.Event()
        self.webhook_retry_delays: Tuple[float, ...] = WEBHOOK_RETRY_DELAYS_SEC
        self.cuda: bool = _cuda_available()
        self.yolo_model: Any = self._load_yolo_model()
        self.mode: Literal["mock", "live"] = self._resolve_mode()
        self.alarm_duration_sec: int = self._resolve_alarm_duration()
        self.temporal_scorer: Optional[TemporalScorer] = self._load_temporal_scorer()
        self.webhook_url: Optional[str] = (
            os.getenv("ALERT_WEBHOOK_URL", "").strip()
            or self.alarm_cfg.get("webhook_url")
        )

    def _load_yolo_model(self) -> Any:
        """Load the first trained YOLO11s checkpoint found on disk.

        Search order: ``spatial_detector.weights_path`` from the config, then
        ``<output_dir>/weights/yolo11s_fire_smoke.pt``, then ``models/best.pt``.

        Returns:
            The loaded Ultralytics model, or None (mock mode) if no checkpoint
            exists or loading fails.
        """
        output_dir = Path(self.paths_cfg.get("output_dir", "outputs"))
        candidates = [
            output_dir / "weights" / "yolo11s_fire_smoke.pt",
            Path("models/best.pt"),
        ]
        configured = self.spatial_cfg.get("weights_path")
        if configured:
            candidates.insert(0, Path(configured))

        yolo_ckpt = next((path for path in candidates if path.is_file()), None)
        self.model_path = str(yolo_ckpt) if yolo_ckpt is not None else None
        if yolo_ckpt is None:
            logger.warning("No YOLO weights found; running in mock mode.")
            return None
        try:
            from ultralytics import YOLO

            return YOLO(str(yolo_ckpt))
        except Exception:
            # Keep the API up, but make the failed load visible in the logs.
            logger.exception("Could not load %s; running in mock mode.", yolo_ckpt)
            return None

    def _resolve_alarm_duration(self) -> int:
        """Return active alarm duration in seconds (default 120s, prototype 5s)."""
        default_sec = int(self.alarm_cfg.get("default_duration_sec", 120))
        proto_sec = int(self.alarm_cfg.get("prototype_duration_sec", 5))
        use_proto = bool(self.alarm_cfg.get("use_prototype_duration", False))
        return proto_sec if use_proto else default_sec

    def send_webhook(self, title: str, message: str) -> Optional[threading.Thread]:
        """Send a notification in the background, retrying if delivery fails.

        Args:
            title: Notification title.
            message: Notification text.

        Returns:
            The delivery thread, or None when no webhook is configured.
        """
        url = self.webhook_url
        if not url:
            return None

        def _send() -> None:
            """Try once, then once after each retry delay, until delivered or shut down."""
            delays = (0.0, *self.webhook_retry_delays)
            for attempt, delay in enumerate(delays, start=1):
                if delay and self._closing.wait(delay):
                    return
                try:
                    request = urllib.request.Request(
                        url,
                        data=message.encode("utf-8"),
                        headers={"Title": title, "Priority": "urgent"},
                        method="POST",
                    )
                    with urllib.request.urlopen(request, timeout=5):
                        return
                except Exception as exc:
                    # The address is secret, so only the error type is logged.
                    logger.warning("Notification attempt %d failed: %s", attempt, type(exc).__name__)
            logger.error("Notification not delivered after %d attempts: %s", len(delays), message)

        thread = threading.Thread(target=_send, daemon=True)
        thread.start()
        return thread

    def _dispatch_alarm_webhook(self, alert: AlertEventSchema) -> None:
        """Send the notification for one alert."""
        self.send_webhook(
            "CCTV Fire/Smoke Alert",
            f"ALERT [{alert.stream_id}] {alert.state.value.upper()} stage {alert.stage} "
            f"(conf={alert.confidence:.2f}, duration={alert.alarm_duration_sec}s)",
        )

    def _on_camera_status(self, worker: CameraWorker, online: bool) -> None:
        """Warn by notification when a camera stops sending video, and when it returns."""
        if online:
            logger.info("%s is sending video again.", worker.stream_id)
            self.send_webhook("CCTV camera back online", f"[{worker.stream_id}] {worker.name} is monitored again.")
        else:
            logger.warning("%s stopped sending video.", worker.stream_id)
            self.send_webhook(
                "CCTV camera offline",
                f"[{worker.stream_id}] {worker.name} stopped sending video. It is not being monitored.",
            )

    def _resolve_mode(self) -> Literal["mock", "live"]:
        env_mock = os.getenv("MOCK_MODE", "").strip().lower()
        if env_mock in ("1", "true", "yes"):
            return "mock"
        if self.yolo_model is not None:
            return "live"
        return "mock"

    def _record_alert(self, alert_event: AlertEventSchema) -> None:
        """Store an alert event and dispatch the webhook notification."""
        self.alert_store.add(alert_event)
        self._dispatch_alarm_webhook(alert_event)

    def _load_temporal_scorer(self) -> Optional[TemporalScorer]:
        """Load the ConvLSTM for count-only checks, or None if it is not available."""
        weights = self.temporal_cfg.get("weights")
        if not self.temporal_cfg.get("shadow") or self.yolo_model is None or not weights:
            return None
        if not Path(weights).is_file():
            logger.warning("ConvLSTM weights not found at %s; temporal check is off.", weights)
            return None
        try:
            return TemporalScorer(self.yolo_model, Path(weights), self.temporal_cfg, self._model_lock)
        except Exception:
            logger.exception("Could not load the ConvLSTM; temporal check is off.")
            return None

    def _build_shadow(self) -> Optional[ShadowVerifier]:
        """Count-only optical flow and ConvLSTM checks for one camera."""
        cfg = self.physics_cfg.get("optical_flow", {})
        flow = None
        if cfg.get("enabled"):
            keys = ("method", "max_vy_upward", "min_area_growth_rate", "min_flow_magnitude")
            flow = OpticalFlowAnalyzer(**{k: cfg[k] for k in keys if k in cfg})
        if flow is None and self.temporal_scorer is None:
            return None
        window = int(self.data_cfg.get("window_size", 8))
        return ShadowVerifier(flow, self.temporal_scorer, window)

    def _next_stream_id(self) -> str:
        """Allocate the lowest unused CAM-XX identifier dynamically."""
        idx = 1
        while f"CAM-{idx:02d}" in self.workers:
            idx += 1
        return f"CAM-{idx:02d}"

    def _prune_dead_workers(self) -> None:
        """Remove workers whose camera source disconnected or stopped."""
        dead = [sid for sid, w in self.workers.items() if not w.is_alive]
        for sid in dead:
            worker = self.workers.pop(sid)
            worker.stop()

    def _detector_image_size(self) -> int:
        """Return the square detector input size from ``data.image_size``.

        The config stores ``[height, width]`` (or a single int); the larger side
        is used so YOLO letterboxes the frame to a square of that size.
        Returns an int, 640 when the key is missing.
        """
        size = self.data_cfg.get("image_size", 640)
        return int(max(size)) if isinstance(size, (list, tuple)) else int(size)

    def _build_smoke_motion(self) -> Optional[SmokeMotionCheck]:
        """Build a configured SmokeMotionCheck instance if enabled in config."""
        return SmokeMotionCheck.from_config(self.smoke_motion_cfg)

    def _build_scene_baseline(self) -> Optional[SceneBaseline]:
        """Build a fresh per-camera scene baseline from ``scene_baseline`` in the config."""
        return SceneBaseline.from_config(self.scene_cfg)

    @staticmethod
    def _infer_stream_name(parsed_source: Union[int, str], stream_id: str) -> str:
        """Return a human-readable camera label based on the resolved source."""
        if is_browser_source(parsed_source):
            return f"Browser webcam ({stream_id})"
        if isinstance(parsed_source, int):
            return f"USB Camera {parsed_source}"
        if Path(parsed_source).is_file():
            return f"Video ({Path(parsed_source).name})"
        lower = parsed_source.lower()
        if lower.startswith(("http://", "https://")):
            return f"Wi-Fi Phone ({stream_id})"
        if lower.startswith(("rtsp://", "rtsps://")):
            return f"RTSP Camera ({stream_id})"
        return f"Network Stream ({stream_id})"

    def _resolve_profile(self, answers: Optional[CameraAnswersSchema]) -> LocationProfile:
        """Turn onboarding answers into a camera's settings.

        Args:
            answers: The user's answers, or None for the balanced defaults.

        Returns:
            The resolved ``LocationProfile`` (frames computed from ``data.sample_fps``).
        """
        chosen = CameraAnswers(**answers.model_dump()) if answers is not None else CameraAnswers()
        return resolve_profile(
            chosen, self.profiles_cfg, float(self.data_cfg.get("sample_fps", 2.0))
        )

    def _build_severity(self, profile: LocationProfile) -> SeverityTracker:
        """Create a fresh severity tracker for one camera from ``severity`` in the config."""
        return SeverityTracker(
            profile,
            max_stage=int(self.severity_cfg.get("max_stage", 3)),
            min_area_fraction=float(self.severity_cfg.get("min_area_fraction", 0.0005)),
        )

    def connect_stream(
        self,
        source: str,
        name: Optional[str] = None,
        answers: Optional[CameraAnswersSchema] = None,
    ) -> Optional[StreamInfoSchema]:
        """Connect a USB index, RTSP URL, HTTP Wi-Fi phone stream, or local video file.

        ``answers`` are the onboarding answers for this camera. They set its
        observation window, thresholds and alarm stages; without them the camera
        uses the ``decision_gate`` values from ``config.yaml`` unchanged.
        """
        candidates = candidate_sources(source)
        if not candidates:
            return None
        with self._workers_lock:
            self._prune_dead_workers()
            for cand in candidates:
                for existing in self.workers.values():
                    if existing.source_str == str(cand):
                        return existing.get_info()

            stream_id = self._next_stream_id()
            profile = self._resolve_profile(answers)
            overrides = profile.gate_overrides() if answers is not None else {}
            gate = PersistenceGate.from_config({**self.gate_cfg, **overrides})
            self.gates[stream_id] = gate
            for cand in candidates:
                cam_name = name or self._infer_stream_name(cand, stream_id)
                worker = CameraWorker(
                    stream_id=stream_id,
                    name=cam_name,
                    source=cand,
                    gate=gate,
                    model=self.yolo_model,
                    sample_fps=float(self.data_cfg.get("sample_fps", 2.0)),
                    conf_threshold=float(self.spatial_cfg.get("conf_threshold", 0.35)),
                    alarm_duration_sec=self.alarm_duration_sec,
                    model_lock=self._model_lock,
                    on_alert=self._record_alert,
                    on_status=self._on_camera_status,
                    smoke_motion=self._build_smoke_motion(),
                    image_size=self._detector_image_size(),
                    severity=self._build_severity(profile),
                    scene_baseline=self._build_scene_baseline(),
                    shadow=self._build_shadow(),
                )
                if worker.start():
                    self.workers[stream_id] = worker
                    return worker.get_info()
            return None

    def disconnect_stream(self, stream_id: str) -> bool:
        """Stop and remove an active camera stream by stream_id."""
        with self._workers_lock:
            worker = self.workers.pop(stream_id, None)
        if worker is None:
            return False
        worker.stop()
        # The lazily created gate would otherwise outlive its camera forever.
        self.gates.pop(stream_id, None)
        return True

    def scan_and_sync_usb_cameras(self) -> List[StreamInfoSchema]:
        """Probe USB cameras, attach newly connected ones, and prune disconnected ones."""
        with self._workers_lock:
            self._prune_dead_workers()
            active_usb: Set[int] = {
                w.source for w in self.workers.values() if isinstance(w.source, int)
            }
        new_indices = probe_usb_cameras(active_indices=active_usb)
        for idx in new_indices:
            self.connect_stream(str(idx))
        return self.list_streams()

    def list_streams(self) -> List[StreamInfoSchema]:
        """Return metadata for all currently connected and active camera streams."""
        with self._workers_lock:
            self._prune_dead_workers()
            return [w.get_info() for w in self.workers.values()]

    def get_stream_frame(self, stream_id: str) -> Optional[bytes]:
        """Return latest annotated JPEG bytes for an active stream_id."""
        with self._workers_lock:
            worker = self.workers.get(stream_id)
        return worker.get_latest_jpeg() if worker is not None else None

    def get_config(self) -> GateConfigSchema:
        """Return active decision gate and alarm configuration."""
        return GateConfigSchema(
            fire_threshold=float(self.gate_cfg.get("fire_threshold", 0.55)),
            smoke_threshold=float(self.gate_cfg.get("smoke_threshold", 0.50)),
            auto_threshold=bool(self.gate_cfg.get("auto_threshold", True)),
            n_of_m_required=int(self.gate_cfg.get("n_of_m_required", 3)),
            n_of_m_window=int(self.gate_cfg.get("n_of_m_window", 5)),
            cooldown_frames=int(self.gate_cfg.get("cooldown_frames", 6)),
            use_prototype_duration=bool(self.alarm_cfg.get("use_prototype_duration", False)),
            alarm_duration_sec=self.alarm_duration_sec,
            webhook_url=self.webhook_url,
        )

    def update_config(self, payload: UpdateGateConfigRequest) -> GateConfigSchema:
        """Update runtime thresholds/alarm duration across all active gates and workers."""
        if payload.fire_threshold is not None:
            self.gate_cfg["fire_threshold"] = payload.fire_threshold
            for gate in self.gates.values():
                gate.fire_threshold = payload.fire_threshold
        if payload.smoke_threshold is not None:
            self.gate_cfg["smoke_threshold"] = payload.smoke_threshold
            for gate in self.gates.values():
                gate.smoke_threshold = payload.smoke_threshold
        if payload.auto_threshold is not None:
            self.gate_cfg["auto_threshold"] = payload.auto_threshold
            for gate in self.gates.values():
                gate.auto_threshold = payload.auto_threshold
        if payload.use_prototype_duration is not None:
            self.alarm_cfg["use_prototype_duration"] = payload.use_prototype_duration
            self.alarm_duration_sec = self._resolve_alarm_duration()
            for worker in self.workers.values():
                worker.alarm_duration_sec = self.alarm_duration_sec
                worker.info = worker.info.model_copy(
                    update={"alarm_duration_sec": self.alarm_duration_sec}
                )
        if payload.webhook_url is not None:
            self.webhook_url = payload.webhook_url.strip() or None
        return self.get_config()

    def shutdown(self) -> None:
        """Stop all active camera worker threads cleanly on app shutdown."""
        self._closing.set()  # abandon pending notification retries
        with self._workers_lock:
            workers = list(self.workers.values())
            self.workers.clear()
        for worker in workers:
            worker.stop()

    def _get_or_create_gate(self, stream_id: str) -> PersistenceGate:
        """Return the gate for ``stream_id``, building it from the config if new."""
        if stream_id not in self.gates:
            self.gates[stream_id] = PersistenceGate.from_config(self.gate_cfg)
        return self.gates[stream_id]

    def reset_stream(self, stream_id: str) -> AlertState:
        """Reset the PersistenceGate (and active CameraWorker if any) for stream_id."""
        with self._workers_lock:
            worker = self.workers.get(stream_id)
        if worker is not None:
            return worker.reset()
        gate = self._get_or_create_gate(stream_id)
        gate.reset()
        return gate.state

    def relearn_stream(self, stream_id: str) -> bool:
        """Make a camera forget its learned background and learn its surroundings again.

        Args:
            stream_id: The camera to restart.

        Returns:
            True if the camera exists and has a scene baseline; False otherwise.
        """
        with self._workers_lock:
            worker = self.workers.get(stream_id)
        return worker.relearn() if worker is not None else False

    def infer_window(self, req: WindowInferenceRequest) -> WindowInferenceResponse:
        """Feed caller-supplied scores through the PersistenceGate (testing only).

        No model runs here and ``frames_b64`` is ignored, so the response has no
        boxes or motion values. Live detection happens in ``CameraWorker``.

        Args:
            req: Window indices and the fire/smoke scores to evaluate.

        Returns:
            The echoed scores and the gate decision.
        """
        t0 = time.perf_counter()
        gate = self._get_or_create_gate(req.stream_id)

        # A score that was not supplied is zero, not an invented background value.
        fire_score = req.fire_score if req.fire_score is not None else 0.0
        smoke_score = req.smoke_score if req.smoke_score is not None else 0.0
        no_event_score = max(0.0, 1.0 - max(fire_score, smoke_score))

        decision = gate.update(
            FrameEvidence(
                frame_index=req.frame_index,
                timestamp_sec=req.timestamp_sec,
                fire_score=fire_score,
                smoke_score=smoke_score,
                physics_consistent=req.physics_consistent,
            )
        )

        if decision.notify:
            alert_event = AlertEventSchema(
                stream_id=req.stream_id,
                frame_index=decision.frame_index,
                timestamp_sec=req.timestamp_sec,
                state=decision.state,
                active_class=decision.active_class,
                confidence=decision.confidence,
                alarm_duration_sec=self.alarm_duration_sec,
                reason=decision.reason,
            )
            self._record_alert(alert_event)

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return WindowInferenceResponse(
            stream_id=req.stream_id,
            window_index=req.window_index,
            frame_index=req.frame_index,
            timestamp_sec=req.timestamp_sec,
            inference_latency_ms=latency_ms,
            spatial_detections=[],
            temporal_scores=TemporalScoresSchema(
                no_event=round(no_event_score, 4),
                fire=round(fire_score, 4),
                smoke=round(smoke_score, 4),
                sigma=None,
            ),
            physics=None,
            decision=DecisionSchema(
                state=decision.state,
                alert_active=decision.alert_active,
                active_class=decision.active_class,
                confidence=decision.confidence,
                window_hits=decision.window_hits,
                window_size=gate.n_of_m_window,
                cooldown_remaining=decision.cooldown_remaining,
                alarm_duration_sec=self.alarm_duration_sec,
                reason=decision.reason,
            ),
        )

    def get_alerts(
        self,
        stream_id: Optional[str] = None,
        state: Optional[AlertState] = None,
    ) -> List[AlertEventSchema]:
        """Return confirmed alerts filtered by stream_id and/or AlertState."""
        results = self.alert_store.recent()
        if stream_id is not None:
            results = [a for a in results if a.stream_id == stream_id]
        if state is not None:
            results = [a for a in results if a.state == state]
        return results

    def get_metrics_summary(self) -> Optional[MetricsSummaryResponse]:
        """Return the saved evaluation results, if an evaluation has been run.

        Returns:
            Metrics read from ``<output_dir>/eval_summary.json``, or None when
            that file does not exist (nothing has been measured).
        """
        output_dir = Path(self.paths_cfg.get("output_dir", "outputs"))
        summary_path = output_dir / "eval_summary.json"
        if not summary_path.exists():
            return None
        with summary_path.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)
        return MetricsSummaryResponse(mode=self.mode, **raw)
