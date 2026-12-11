"""Alert state machine types for temporal persistence gating."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple

# One detection as (x1, y1, x2, y2, confidence), in pixels of the source frame.
Box = Tuple[float, float, float, float, float]


class AlertState(str, Enum):
    """4-value operational state enum (3 active in Phase 1, UNCERTAIN reserved)."""

    SMOKE = "smoke"
    FIRE = "fire"
    UNCERTAIN = "uncertain"  # Reserved (Log-Only) in Phase 1; Phase 2 attaches sigma^2
    NO_EVENT = "no_event"


@dataclass(frozen=True)
class FrameEvidence:
    """Per-window/frame model and physics evidence fed into the persistence gate.

    ``fire_boxes`` and ``smoke_boxes`` are optional. When they are empty the gate
    treats the location as unknown and counts the class score alone.
    """

    frame_index: int
    timestamp_sec: float
    fire_score: float
    smoke_score: float
    physics_consistent: bool = True
    sigma: Optional[float] = None  # Reserved for Phase 2 epistemic variance
    fire_boxes: Tuple[Box, ...] = ()
    smoke_boxes: Tuple[Box, ...] = ()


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
    notify: bool = False  # True when this step should send a new notification
