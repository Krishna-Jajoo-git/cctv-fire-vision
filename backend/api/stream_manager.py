"""Per-stream PersistenceGate management, config loading, and mock/live inference."""

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import yaml

from backend.api.schemas import (
    AlertEventSchema,
    DecisionSchema,
    MetricsSummaryResponse,
    PhysicsSchema,
    SpatialDetectionSchema,
    TemporalScoresSchema,
    WindowInferenceRequest,
    WindowInferenceResponse,
)
from backend.decision.persistence_gate import PersistenceGate
from backend.decision.state import AlertState, FrameEvidence
from model.eval.metrics import compute_fah_poisson_ci, compute_false_alarm_rate_per_hour


def _load_yaml_config(config_path: Path) -> Dict[str, Any]:
    """Load YAML configuration into a dictionary, returning {} if missing."""
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    return data if isinstance(data, dict) else {}


def _cuda_available() -> bool:
    """Return True if PyTorch is installed and a CUDA GPU is accessible."""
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
        self.paths_cfg = self.config.get("paths", {})
        self.gates: Dict[str, PersistenceGate] = {}
        self.alerts: List[AlertEventSchema] = []
        self.cuda: bool = _cuda_available()
        self.mode: Literal["mock", "live"] = self._resolve_mode()

    def _resolve_mode(self) -> Literal["mock", "live"]:
        """Determine whether to run in 'mock' mode or 'live' checkpoint mode."""
        # Explicit MOCK_MODE env var always takes precedence for testing/UI dev.
        env_mock = os.getenv("MOCK_MODE", "").strip().lower()
        if env_mock in ("1", "true", "yes"):
            return "mock"
        output_dir = Path(self.paths_cfg.get("output_dir", "outputs"))
        yolo_ckpt = output_dir / "weights" / "yolo11s_fire_smoke.pt"
        lstm_ckpt = output_dir / "weights" / "convlstm_64ch.pt"
        if yolo_ckpt.exists() and lstm_ckpt.exists():
            return "live"
        return "mock"

    def _get_or_create_gate(self, stream_id: str) -> PersistenceGate:
        """Fetch an existing PersistenceGate for stream_id or initialize a new one."""
        if stream_id not in self.gates:
            # Isolate temporal window history per camera stream so streams never mix.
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
            )
        return self.gates[stream_id]

    def reset_stream(self, stream_id: str) -> AlertState:
        """Reset the PersistenceGate state for a specific stream."""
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

        # Feed per-frame/window scores through the deterministic N-of-M PersistenceGate.
        decision = gate.update(
            FrameEvidence(
                frame_index=req.frame_index,
                timestamp_sec=req.timestamp_sec,
                fire_score=fire_score,
                smoke_score=smoke_score,
                physics_consistent=req.physics_consistent,
            )
        )

        # Persist confirmed FIRE/SMOKE alerts so GET /api/v1/alerts can serve the timeline.
        if decision.alert_active:
            self.alerts.append(
                AlertEventSchema(
                    stream_id=req.stream_id,
                    frame_index=decision.frame_index,
                    timestamp_sec=req.timestamp_sec,
                    state=decision.state,
                    active_class=decision.active_class,
                    confidence=decision.confidence,
                    reason=decision.reason,
                )
            )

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
