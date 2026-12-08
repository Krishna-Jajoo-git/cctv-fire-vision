"""Alert state machine types for temporal persistence gating."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class AlertState(str, Enum):
    """4-value operational state enum (3 active in Phase 1, UNCERTAIN reserved)."""

    SMOKE = "smoke"
    FIRE = "fire"
    UNCERTAIN = "uncertain"  # Reserved (Log-Only) in Phase 1; Phase 2 attaches sigma^2
    NO_EVENT = "no_event"


@dataclass(frozen=True)
class FrameEvidence:
    """Per-window/frame model and physics evidence fed into the persistence gate."""

    frame_index: int
    timestamp_sec: float
    fire_score: float
    smoke_score: float
    physics_consistent: bool = True
    sigma: Optional[float] = None  # Reserved for Phase 2 epistemic variance


@dataclass(frozen=True)
class GateDecision:
    """Decision output emitted by PersistenceGate for a single step."""

    frame_index: int
    state: AlertState
    alert_active: bool
    active_class: Optional[str]
    confidence: float
    window_hits: int
    cooldown_remaining: int
    reason: str
