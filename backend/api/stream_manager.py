"""Per-stream PersistenceGate management, config loading, and mock/live inference."""

import json
import os
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Set, Union

import yaml

from backend.api.camera_worker import CameraWorker, candidate_sources, probe_usb_cameras
from backend.decision.smoke_motion import SmokeMotionCheck
from backend.api.schemas import (
    AlertEventSchema,
    DecisionSchema,
    GateConfigSchema,
    MetricsSummaryResponse,
    PhysicsSchema,
    SpatialDetectionSchema,
    StreamInfoSchema,
    TemporalScoresSchema,
    UpdateGateConfigRequest,
    WindowInferenceRequest,
    WindowInferenceResponse,
)
from backend.decision.persistence_gate import PersistenceGate
from backend.decision.state import AlertState, FrameEvidence
from model.eval.metrics import compute_fah_poisson_ci, compute_false_alarm_rate_per_hour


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
        self.paths_cfg = self.config.get("paths", {})
        self.gates: Dict[str, PersistenceGate] = {}
        self.workers: Dict[str, CameraWorker] = {}
        self.alerts: List[AlertEventSchema] = []
        self._alerts_lock = threading.Lock()
        self._workers_lock = threading.Lock()
        self._model_lock = threading.Lock()
        self.cuda: bool = _cuda_available()
        self.yolo_model: Any = self._load_yolo_model()
        self.mode: Literal["mock", "live"] = self._resolve_mode()
        self.alarm_duration_sec: int = self._resolve_alarm_duration()
        self.webhook_url: Optional[str] = (
            os.getenv("ALERT_WEBHOOK_URL", "").strip()
            or self.alarm_cfg.get("webhook_url")
        )

    def _load_yolo_model(self) -> Any:
        """Load trained YOLO11s weights if available on disk."""
        output_dir = Path(self.paths_cfg.get("output_dir", "outputs"))
        yolo_ckpt = output_dir / "weights" / "yolo11s_fire_smoke.pt"
        if not yolo_ckpt.exists():
            return None
        try:
            from ultralytics import YOLO

            return YOLO(str(yolo_ckpt))
        except Exception:
            return None

    def _resolve_alarm_duration(self) -> int:
        """Return active alarm duration in seconds (default 120s, prototype 5s)."""
        default_sec = int(self.alarm_cfg.get("default_duration_sec", 120))
        proto_sec = int(self.alarm_cfg.get("prototype_duration_sec", 5))
        use_proto = bool(self.alarm_cfg.get("use_prototype_duration", False))
        return proto_sec if use_proto else default_sec

    def _dispatch_alarm_webhook(self, alert: AlertEventSchema) -> None:
        """Send a non-blocking HTTP POST notification when an alarm webhook is configured."""
        if not self.webhook_url:
            return

        def _send() -> None:
            try:
                body = (
                    f"ALERT [{alert.stream_id}] {alert.state.value.upper()} "
                    f"(conf={alert.confidence:.2f}, duration={alert.alarm_duration_sec}s)"
                ).encode("utf-8")
                req = urllib.request.Request(
                    self.webhook_url,
                    data=body,
                    headers={"Title": "CCTV Fire/Smoke Alert", "Priority": "urgent"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=3)
            except Exception:
                # Never interrupt real-time inference if webhook delivery fails.
                pass

        threading.Thread(target=_send, daemon=True).start()

    def _resolve_mode(self) -> Literal["mock", "live"]:
        env_mock = os.getenv("MOCK_MODE", "").strip().lower()
        if env_mock in ("1", "true", "yes"):
            return "mock"
        if self.yolo_model is not None:
            return "live"
        return "mock"

    def _record_alert(self, alert_event: AlertEventSchema) -> None:
        """Append an alert event thread-safely and dispatch webhook notification."""
        with self._alerts_lock:
            self.alerts.append(alert_event)
        self._dispatch_alarm_webhook(alert_event)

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

    def _build_smoke_motion(self) -> Optional[SmokeMotionCheck]:
        """Build a configured SmokeMotionCheck instance if enabled in config."""
        if not bool(self.smoke_motion_cfg.get("enabled", True)):
            return None
        return SmokeMotionCheck(
            lookback_s=float(self.smoke_motion_cfg.get("lookback_s", 1.5)),
            min_changed=float(self.smoke_motion_cfg.get("min_changed", 0.08)),
            noise_floor=float(self.smoke_motion_cfg.get("noise_floor", 6.0)),
            high_conf_bypass=float(
                self.smoke_motion_cfg.get("high_conf_bypass", 0.55)
            ),
        )

    @staticmethod
    def _infer_stream_name(parsed_source: Union[int, str], stream_id: str) -> str:
        """Return a human-readable camera label based on the resolved source."""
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

    def connect_stream(
        self, source: str, name: Optional[str] = None
    ) -> Optional[StreamInfoSchema]:
        """Connect a USB index, RTSP URL, HTTP Wi-Fi phone stream, or local video file."""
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
            gate = self._get_or_create_gate(stream_id)
            gate.reset()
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
                    smoke_motion=self._build_smoke_motion(),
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
        with self._workers_lock:
            workers = list(self.workers.values())
            self.workers.clear()
        for worker in workers:
            worker.stop()

    def _get_or_create_gate(self, stream_id: str) -> PersistenceGate:
        if stream_id not in self.gates:
            self.gates[stream_id] = PersistenceGate(
                fire_threshold=float(self.gate_cfg.get("fire_threshold", 0.55)),
                smoke_threshold=float(self.gate_cfg.get("smoke_threshold", 0.50)),
                n_of_m_required=int(self.gate_cfg.get("n_of_m_required", 3)),
                n_of_m_window=int(self.gate_cfg.get("n_of_m_window", 5)),
                cooldown_frames=int(self.gate_cfg.get("cooldown_frames", 6)),
                hysteresis_delta=float(self.gate_cfg.get("hysteresis_delta", 0.10)),
                require_physics_agreement=bool(
                    self.gate_cfg.get("require_physics_agreement", False)
                ),
                auto_threshold=bool(self.gate_cfg.get("auto_threshold", True)),
                min_fire_threshold=float(self.gate_cfg.get("min_fire_threshold", 0.35)),
                min_smoke_threshold=float(self.gate_cfg.get("min_smoke_threshold", 0.35)),
            )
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

    def infer_window(self, req: WindowInferenceRequest) -> WindowInferenceResponse:
        """Process a temporal window through detection + PersistenceGate."""
        t0 = time.perf_counter()
        gate = self._get_or_create_gate(req.stream_id)

        fire_score = req.fire_score if req.fire_score is not None else 0.05
        smoke_score = req.smoke_score if req.smoke_score is not None else 0.05
        no_event_score = max(0.0, 1.0 - max(fire_score, smoke_score))

        detections: List[SpatialDetectionSchema] = []
        if fire_score >= float(self.gate_cfg.get("fire_threshold", 0.55)):
            detections.append(
                SpatialDetectionSchema(
                    class_id=0,
                    class_name="fire",
                    confidence=round(fire_score, 4),
                    bbox_xyxy=(180.0, 160.0, 290.0, 280.0),
                )
            )
        if smoke_score >= float(self.gate_cfg.get("smoke_threshold", 0.50)):
            detections.append(
                SpatialDetectionSchema(
                    class_id=1,
                    class_name="smoke",
                    confidence=round(smoke_score, 4),
                    bbox_xyxy=(210.5, 145.0, 312.0, 268.4),
                )
            )

        physics = PhysicsSchema(
            mean_vy=-1.25 if req.physics_consistent else 0.15,
            area_growth_rate=0.08 if req.physics_consistent else 0.0,
            edge_gradient_degradation=0.18 if req.physics_consistent else 0.02,
            mean_magnitude=1.45 if req.physics_consistent else 0.12,
            is_consistent=req.physics_consistent,
        )

        decision = gate.update(
            FrameEvidence(
                frame_index=req.frame_index,
                timestamp_sec=req.timestamp_sec,
                fire_score=fire_score,
                smoke_score=smoke_score,
                physics_consistent=req.physics_consistent,
            )
        )

        if decision.alert_active:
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
            self.alerts.append(alert_event)
            self._dispatch_alarm_webhook(alert_event)

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return WindowInferenceResponse(
            stream_id=req.stream_id,
            window_index=req.window_index,
            frame_index=req.frame_index,
            timestamp_sec=req.timestamp_sec,
            inference_latency_ms=latency_ms,
            spatial_detections=detections,
            temporal_scores=TemporalScoresSchema(
                no_event=round(no_event_score, 4),
                fire=round(fire_score, 4),
                smoke=round(smoke_score, 4),
                sigma=None,
            ),
            physics=physics,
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
        results = self.alerts
        if stream_id is not None:
            results = [a for a in results if a.stream_id == stream_id]
        if state is not None:
            results = [a for a in results if a.state == state]
        return results

    def get_metrics_summary(self) -> MetricsSummaryResponse:
        """Load eval_summary.json if available, or return baseline mock summary."""
        output_dir = Path(self.paths_cfg.get("output_dir", "outputs"))
        summary_path = output_dir / "eval_summary.json"
        if summary_path.exists():
            with summary_path.open("r", encoding="utf-8") as handle:
                raw = json.load(handle)
            return MetricsSummaryResponse(mode=self.mode, **raw)

        fah = compute_false_alarm_rate_per_hour(0, 36000.0)
        ci_low, ci_high = compute_fah_poisson_ci(0, 36000.0)
        return MetricsSummaryResponse(
            mode=self.mode,
            precision=0.0,
            recall=0.0,
            f1=0.0,
            ttd_sec=None,
            fah_per_hour=round(fah, 4),
            fah_ci_95=(round(ci_low, 4), round(ci_high, 4)),
            inference_latency_ms=0.0,
        )
