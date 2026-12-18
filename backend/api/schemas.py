"""Pydantic v2 API schemas aligned with the detection engine and Frontend contract."""

from typing import Any, Dict, List, Literal, Optional, Tuple
from uuid import uuid4

from pydantic import BaseModel, Field

from backend.decision.state import AlertState


class SpatialDetectionSchema(BaseModel):
    """Single-frame bounding-box detection produced by YOLO11s."""

    class_id: int = Field(ge=0)
    class_name: Literal["fire", "smoke"]
    confidence: float = Field(ge=0.0, le=1.0)
    bbox_xyxy: Tuple[float, float, float, float]


class TemporalScoresSchema(BaseModel):
    """Clip-level class probabilities from TemporalConvLSTM."""

    no_event: float = Field(ge=0.0, le=1.0)
    fire: float = Field(ge=0.0, le=1.0)
    smoke: float = Field(ge=0.0, le=1.0)
    sigma: Optional[float] = Field(
        default=None, description="Reserved for Phase 2 epistemic variance."
    )


class PhysicsSchema(BaseModel):
    """ROI-restricted Farneback optical-flow emergence kinematics."""

    mean_vy: float
    area_growth_rate: float
    edge_gradient_degradation: float
    mean_magnitude: float = Field(ge=0.0)
    is_consistent: bool


class DecisionSchema(BaseModel):
    """N-of-M PersistenceGate decision output."""

    state: AlertState
    alert_active: bool
    active_class: Optional[str] = None
    confidence: float = Field(ge=0.0, le=1.0)
    window_hits: int = Field(ge=0)
    window_size: int = Field(ge=1)
    cooldown_remaining: int = Field(ge=0)
    alarm_duration_sec: int = Field(ge=1)
    reason: str


class WindowInferenceRequest(BaseModel):
    """Request payload for running inference or gate evaluation on a window."""

    stream_id: str = Field(min_length=1, max_length=128)
    window_index: int = Field(default=0, ge=0)
    frame_index: int = Field(default=0, ge=0)
    timestamp_sec: float = Field(default=0.0, ge=0.0)
    fire_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    smoke_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    physics_consistent: bool = True
    frames_b64: Optional[List[str]] = Field(
        default=None,
        description="Optional base64-encoded RGB frames for live model inference.",
    )


class WindowInferenceResponse(BaseModel):
    """Canonical per-window response shared between Backend and Frontend."""

    stream_id: str
    window_index: int
    frame_index: int
    timestamp_sec: float
    inference_latency_ms: float = Field(ge=0.0)
    spatial_detections: List[SpatialDetectionSchema]
    temporal_scores: TemporalScoresSchema
    physics: Optional[PhysicsSchema] = None  # None until optical flow is built
    decision: DecisionSchema


class AlertEventSchema(BaseModel):
    """Persisted confirmed alert event for timeline display."""

    stream_id: str
    frame_index: int
    timestamp_sec: float
    state: AlertState
    active_class: Optional[str]
    confidence: float = Field(ge=0.0, le=1.0)
    alarm_duration_sec: int = Field(ge=1)
    reason: str
    stage: int = Field(default=1, ge=1)  # severity stage when this alarm was raised
    # Stable per-event id: frame_index and timestamp_sec both restart with the
    # camera, so clients cannot key an acknowledgement on them.
    event_id: str = Field(default_factory=lambda: uuid4().hex)
    # What optical flow and the ConvLSTM said; recorded only, it decides nothing.
    verification: Optional[Dict[str, Any]] = None
    snapshot_url: Optional[str] = None


class MetricsSummaryResponse(BaseModel):
    """Evaluation and runtime latency summary."""

    mode: Literal["mock", "live"]
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    f1: float = Field(ge=0.0, le=1.0)
    ttd_sec: Optional[float] = None
    fah_per_hour: float = Field(ge=0.0)
    fah_ci_95: Tuple[float, float]
    inference_latency_ms: float = Field(ge=0.0)


class HealthResponse(BaseModel):
    """Service health and GPU readiness status."""

    status: Literal["ok"]
    cuda: bool
    mode: Literal["mock", "live"]
    active_streams: int = Field(ge=0)
    version: str
    # Checkpoint actually loaded, or None when no weights were found (mock mode).
    model: Optional[str] = None


class ResetStreamResponse(BaseModel):
    """Confirmation of stream PersistenceGate reset."""

    stream_id: str
    status: Literal["reset"]
    state: AlertState


class RelearnStreamResponse(BaseModel):
    """Confirmation that a camera started learning its surroundings again."""

    stream_id: str
    status: Literal["relearning"]


class StreamInfoSchema(BaseModel):
    """Live metadata and current gate state for an actively connected camera."""

    stream_id: str
    name: str
    source: str
    source_type: Literal["usb", "ip"]
    status: Literal["LIVE", "OFFLINE"]
    state: AlertState
    alert_active: bool
    active_class: Optional[str] = None
    # Severity stage: 0 = no fire or smoke, 1 = first confirmed alert, higher = it has grown.
    stage: int = Field(default=0, ge=0)
    # True once the stage has reached the one this camera's place alarms at. A small
    # steady fire where flame is normal is shown (stage 1) but stays quiet until it grows.
    alarm_due: bool = False
    max_stage: int = Field(default=3, ge=1)
    profile: Optional[str] = None  # location preset chosen from the onboarding answers
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    window_hits: int = Field(default=0, ge=0)
    window_size: int = Field(default=5, ge=1)
    alarm_duration_sec: int = Field(default=5, ge=1)
    effective_fire_threshold: float = Field(default=0.55, ge=0.0, le=1.0)
    effective_smoke_threshold: float = Field(default=0.50, ge=0.0, le=1.0)
    auto_threshold: bool = True
    # True while the camera is still learning what its surroundings look like. Still,
    # smoke-like spots seen in this time (a wall, a lamp) are remembered and ignored
    # afterwards; fire and moving smoke are never ignored.
    learning: bool = False
    learning_remaining_sec: float = Field(default=0.0, ge=0.0)
    background_regions: int = Field(default=0, ge=0)  # spots learned and now ignored
    fps: float = Field(default=2.0, ge=0.0)
    inference_latency_ms: float = Field(default=0.0, ge=0.0)
    last_event: Optional[str] = None
    shadow_counts: Optional[Dict[str, int]] = None  # count-only verification
    video_url: str


class CameraAnswersSchema(BaseModel):
    """Onboarding answers describing the place a camera watches."""

    place: str = Field(default="other", max_length=64)
    environment: Literal["indoor", "outdoor"] = "indoor"
    routine: Literal["none", "flame", "smoke", "both"] = "none"
    sensitivity: Literal["low", "normal", "high"] = "normal"


class ConnectStreamRequest(BaseModel):
    """Request payload to connect a USB index, RTSP URL, HTTP stream, or video file."""

    source: str = Field(min_length=1, max_length=512)
    name: Optional[str] = Field(default=None, max_length=128)
    # Without answers the camera uses the balanced settings from config.yaml.
    answers: Optional[CameraAnswersSchema] = None


class ScanCamerasResponse(BaseModel):
    """Result of probing connected USB/IP cameras."""

    connected_count: int = Field(ge=0)
    streams: List[StreamInfoSchema]


class GateConfigSchema(BaseModel):
    """Active decision gate and alarm settings exposed to the UI."""

    fire_threshold: float = Field(ge=0.0, le=1.0)
    smoke_threshold: float = Field(ge=0.0, le=1.0)
    auto_threshold: bool = True
    n_of_m_required: int = Field(ge=1)
    n_of_m_window: int = Field(ge=1)
    cooldown_frames: int = Field(ge=0)
    use_prototype_duration: bool
    alarm_duration_sec: int = Field(ge=1)
    webhook_url: Optional[str] = None


class UpdateGateConfigRequest(BaseModel):
    """Partial runtime update for decision gate and alarm settings."""

    fire_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    smoke_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    auto_threshold: Optional[bool] = None
    use_prototype_duration: Optional[bool] = None
    webhook_url: Optional[str] = None


class SignupCodeRequest(BaseModel):
    """Ask for a sign-up code to be sent to ``email``."""

    email: str = Field(max_length=254)


class SignupCodeResponse(BaseModel):
    """How the code was delivered and how many seconds it stays valid."""

    delivery: Literal["email", "log"]
    expires_in: int


class SignupVerifyRequest(BaseModel):
    """The emailed code plus the password for the new account."""

    email: str = Field(max_length=254)
    code: str = Field(min_length=6, max_length=6)
    password: str = Field(min_length=6, max_length=128)


class SignupVerifyResponse(BaseModel):
    """The verified address; ``account_created`` is False in demo mode."""

    email: str
    account_created: bool
