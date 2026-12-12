"""Stateful temporal persistence gating and alert state definitions."""

from backend.decision.persistence_gate import PersistenceGate, calibrate, gate
from backend.decision.smoke_motion import SmokeMotionCheck
from backend.decision.state import AlertState, FrameEvidence, GateDecision

__all__ = [
    "AlertState",
    "FrameEvidence",
    "GateDecision",
    "PersistenceGate",
    "SmokeMotionCheck",
    "calibrate",
    "gate",
]
