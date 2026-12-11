"""Deterministic N-of-M temporal persistence gate and Phase 2 handoff stubs."""

from collections import deque
from typing import Deque, Optional, TypeVar

from backend.decision.state import AlertState, FrameEvidence, GateDecision

T = TypeVar("T")


def calibrate(logits: T, temperature: Optional[float] = None) -> T:
    """Pass-through identity transform until Phase 2 temperature scaling."""
    _ = temperature
    return logits


def gate(
    spatial_conf: float,
    temporal_score: float,
    flow_consistent: bool,
    sigma: Optional[float] = None,
    threshold: float = 0.50,
) -> bool:
    """Phase 2 handoff stub: deterministic single-step gate ignoring sigma."""
    _ = sigma
    combined_score = 0.5 * (spatial_conf + temporal_score)
    return flow_consistent and combined_score >= threshold


class PersistenceGate:
    """Deterministic N-of-M (e.g., 3-of-5) persistence gate with cooldown hysteresis."""

    def __init__(
        self,
        fire_threshold: float = 0.55,
        smoke_threshold: float = 0.50,
        n_of_m_required: int = 3,
        n_of_m_window: int = 5,
        cooldown_frames: int = 6,
        hysteresis_delta: float = 0.10,
        require_physics_agreement: bool = False,
        auto_threshold: bool = False,
        min_fire_threshold: float = 0.35,
        min_smoke_threshold: float = 0.35,
    ) -> None:
        """Initialize the temporal PersistenceGate and optional auto-thresholding."""
        if n_of_m_required <= 0:
            raise ValueError("n_of_m_required must be positive.")
        if n_of_m_window < n_of_m_required:
            raise ValueError("n_of_m_window must be >= n_of_m_required.")
        if cooldown_frames < 0:
            raise ValueError("cooldown_frames must be non-negative.")
        if not (0.0 <= hysteresis_delta <= 0.5):
            raise ValueError("hysteresis_delta must be in [0.0, 0.5].")

        self.fire_threshold = fire_threshold
        self.smoke_threshold = smoke_threshold
        self.n_of_m_required = n_of_m_required
        self.n_of_m_window = n_of_m_window
        self.cooldown_frames = cooldown_frames
        self.hysteresis_delta = hysteresis_delta
        self.require_physics_agreement = require_physics_agreement
        self.auto_threshold = auto_threshold
        self.min_fire_threshold = min_fire_threshold
        self.min_smoke_threshold = min_smoke_threshold

        self.state: AlertState = AlertState.NO_EVENT
        self._history: Deque[Optional[str]] = deque(maxlen=n_of_m_window)
        self._ambient_fire: Deque[float] = deque(maxlen=30)
        self._ambient_smoke: Deque[float] = deque(maxlen=30)
        self.cooldown_remaining: int = 0
        self.active_class: Optional[str] = None

    def reset(self) -> None:
        """Reset gate state between independent video streams."""
        self.state = AlertState.NO_EVENT
        self._history.clear()
        self._ambient_fire.clear()
        self._ambient_smoke.clear()
        self.cooldown_remaining = 0
        self.active_class = None

    def effective_thresholds(self) -> tuple[float, float]:
        """Compute active (fire_threshold, smoke_threshold), adapting to ambient noise if enabled."""
        if not self.auto_threshold:
            return self.fire_threshold, self.smoke_threshold

        # Quiet scenes lower the cutoff toward min_threshold for early/dim detections;
        # noisy scenes (high distractor scores) raise the cutoff to prevent false alarms.
        avg_fire = (
            sum(self._ambient_fire) / len(self._ambient_fire)
            if self._ambient_fire
            else 0.0
        )
        avg_smoke = (
            sum(self._ambient_smoke) / len(self._ambient_smoke)
            if self._ambient_smoke
            else 0.0
        )

        eff_fire = min(
            0.70,
            max(self.min_fire_threshold, self.min_fire_threshold + avg_fire * 1.5),
        )
        eff_smoke = min(
            0.70,
            max(self.min_smoke_threshold, self.min_smoke_threshold + avg_smoke * 1.5),
        )
        return round(eff_fire, 4), round(eff_smoke, 4)

    @property
    def window_hits(self) -> int:
        """Number of positive hits in the current M-window FIFO buffer."""
        return sum(1 for item in self._history if item is not None)

    def _is_active_alert(self) -> bool:
        """Return True if the gate is currently in an active FIRE or SMOKE alert."""
        return self.state in (AlertState.FIRE, AlertState.SMOKE)

    def _evaluate_frame_hit(
        self, evidence: FrameEvidence
    ) -> tuple[bool, Optional[str], float, str]:
        """Validate scores and decide whether the current step counts as a hit."""
        # Phase 1 ignores evidence.sigma (reserved for Phase 2 uncertainty gating).
        if not (0.0 <= evidence.fire_score <= 1.0) or not (
            0.0 <= evidence.smoke_score <= 1.0
        ):
            raise ValueError("fire_score and smoke_score must be in [0.0, 1.0].")

        if self.require_physics_agreement and not evidence.physics_consistent:
            return (
                False,
                None,
                max(evidence.fire_score, evidence.smoke_score),
                "physics_disagreement",
            )

        # Apply hysteresis offset when already alerting to prevent rapid on/off chatter.
        base_fire, base_smoke = self.effective_thresholds()
        offset = self.hysteresis_delta if self._is_active_alert() else 0.0
        fire_thr = max(0.0, base_fire - offset)
        smoke_thr = max(0.0, base_smoke - offset)

        fire_hit = evidence.fire_score >= fire_thr
        smoke_hit = evidence.smoke_score >= smoke_thr

        # Update ambient noise baseline only on non-alert frames so real fires don't raise it.
        if not fire_hit and not smoke_hit:
            self._ambient_fire.append(evidence.fire_score)
            self._ambient_smoke.append(evidence.smoke_score)

        if not fire_hit and not smoke_hit:
            return (
                False,
                None,
                max(evidence.fire_score, evidence.smoke_score),
                "below_threshold",
            )

        if fire_hit and (
            not smoke_hit or evidence.fire_score >= evidence.smoke_score
        ):
            return True, "fire", evidence.fire_score, "fire_threshold_met"
        return True, "smoke", evidence.smoke_score, "smoke_threshold_met"

    def update(self, evidence: FrameEvidence) -> GateDecision:
        """Update the N-of-M gate state with evidence from the next window/frame."""
        is_hit, hit_class, confidence, reason = self._evaluate_frame_hit(evidence)
        self._history.append(hit_class if is_hit else None)
        hits = self.window_hits

        if hits >= self.n_of_m_required:
            fire_count = sum(1 for item in self._history if item == "fire")
            smoke_count = sum(1 for item in self._history if item == "smoke")
            dominant = (
                "fire"
                if (fire_count > smoke_count or (fire_count == smoke_count and hit_class == "fire"))
                else "smoke"
            )
            self.active_class = dominant
            self.state = (
                AlertState.FIRE if dominant == "fire" else AlertState.SMOKE
            )
            self.cooldown_remaining = self.cooldown_frames
        else:
            if self._is_active_alert():
                if self.cooldown_remaining > 0:
                    self.cooldown_remaining -= 1
                    reason = f"cooldown_active ({reason})"
                else:
                    self.state = AlertState.NO_EVENT
                    self.active_class = None
            else:
                self.state = AlertState.NO_EVENT
                self.active_class = None

        return GateDecision(
            frame_index=evidence.frame_index,
            state=self.state,
            alert_active=self._is_active_alert(),
            active_class=self.active_class,
            confidence=confidence,
            window_hits=hits,
            cooldown_remaining=self.cooldown_remaining,
            reason=reason,
        )
