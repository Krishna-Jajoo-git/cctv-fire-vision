"""Deterministic N-of-M temporal persistence gate and Phase 2 handoff stubs."""

import inspect
from collections import deque
from typing import Any, Deque, Dict, Mapping, Optional, Tuple, TypeVar

from backend.decision.state import AlertState, Box, FrameEvidence, GateDecision

T = TypeVar("T")

CLASS_PRIORITY = ("fire", "smoke")  # fire wins when both classes are confirmed


def _iou(a: Box, b: Box) -> float:
    """Return the intersection-over-union of two ``(x1, y1, x2, y2, conf)`` boxes."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    overlap = width * height
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - overlap
    return overlap / union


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
        sustain_floor: float = 0.30,
        require_physics_agreement: bool = False,
        auto_threshold: bool = False,
        min_fire_threshold: float = 0.35,
        min_smoke_threshold: float = 0.35,
        min_box_iou: float = 0.10,
    ) -> None:
        """Initialize the temporal PersistenceGate and optional auto-thresholding.

        Args:
            min_box_iou: Overlap two boxes need to count as the same place.
            sustain_floor: Lowest threshold an active alert can be held at, so the
                hysteresis offset never drops the sustain threshold toward zero.
                Other arguments mirror ``decision_gate`` in ``config.yaml``.
        """
        if not (0.0 <= min_box_iou <= 1.0):
            raise ValueError("min_box_iou must be in [0.0, 1.0].")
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
        self.sustain_floor = sustain_floor
        self.require_physics_agreement = require_physics_agreement
        self.auto_threshold = auto_threshold
        self.min_fire_threshold = min_fire_threshold
        self.min_smoke_threshold = min_smoke_threshold
        self.min_box_iou = min_box_iou

        self.state: AlertState = AlertState.NO_EVENT
        # One entry per frame: {class name: boxes above threshold}.
        self._history: Deque[Dict[str, Tuple[Box, ...]]] = deque(maxlen=n_of_m_window)
        self._ambient_fire: Deque[float] = deque(maxlen=30)
        self._ambient_smoke: Deque[float] = deque(maxlen=30)
        self.cooldown_remaining: int = 0
        self.active_class: Optional[str] = None
        self._notified_class: Optional[str] = None  # last class announced this alert

    @classmethod
    def from_config(cls, gate_cfg: Mapping[str, Any]) -> "PersistenceGate":
        """Build a gate from the ``decision_gate`` section of ``config.yaml``.

        Args:
            gate_cfg: Parsed ``decision_gate`` mapping. Keys the constructor does
                not take are ignored; missing keys keep their defaults.

        Returns:
            A configured ``PersistenceGate``.
        """
        accepted = inspect.signature(cls.__init__).parameters
        return cls(**{key: value for key, value in gate_cfg.items() if key in accepted})

    def reset(self) -> None:
        """Reset gate state between independent video streams."""
        self.state = AlertState.NO_EVENT
        self._history.clear()
        self._ambient_fire.clear()
        self._ambient_smoke.clear()
        self.cooldown_remaining = 0
        self.active_class = None
        self._notified_class = None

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
        """Best per-class, same-place hit count in the current M-window buffer."""
        return max(self._consistent_count(name) for name in CLASS_PRIORITY)

    def _is_active_alert(self) -> bool:
        """Return True if the gate is currently in an active FIRE or SMOKE alert."""
        return self.state in (AlertState.FIRE, AlertState.SMOKE)

    def _consistent_count(self, name: str) -> int:
        """Count recent frames that saw ``name`` in roughly the same place.

        Args:
            name: ``"fire"`` or ``"smoke"``.

        Returns:
            The largest number of frames in the window whose boxes overlap one
            common box. Frames without boxes (location unknown) always count.
        """
        entries = [frame[name] for frame in self._history if name in frame]
        located = [boxes for boxes in entries if boxes]
        unlocated = len(entries) - len(located)
        if not located:
            return unlocated

        # Try every box in the window as the anchor and keep the best-supported one.
        best = max(
            sum(
                any(_iou(anchor, box) >= self.min_box_iou for box in boxes)
                for boxes in located
            )
            for anchors in located
            for anchor in anchors
        )
        return best + unlocated

    def _evaluate_frame_hit(
        self, evidence: FrameEvidence
    ) -> tuple[Dict[str, Tuple[Box, ...]], float, str]:
        """Validate scores and list which classes this frame counts as hits.

        Args:
            evidence: Scores and optional boxes for one sampled frame.

        Returns:
            ``(hits, confidence, reason)`` where ``hits`` maps each class above its
            threshold to its boxes above that threshold.
        """
        # Phase 1 ignores evidence.sigma (reserved for Phase 2 uncertainty gating).
        if not (0.0 <= evidence.fire_score <= 1.0) or not (
            0.0 <= evidence.smoke_score <= 1.0
        ):
            raise ValueError("fire_score and smoke_score must be in [0.0, 1.0].")

        if self.require_physics_agreement and not evidence.physics_consistent:
            return (
                {},
                max(evidence.fire_score, evidence.smoke_score),
                "physics_disagreement",
            )

        # Apply hysteresis offset when already alerting to prevent rapid on/off chatter.
        base_fire, base_smoke = self.effective_thresholds()
        offset = self.hysteresis_delta if self._is_active_alert() else 0.0
        # The floor keeps the sustain threshold from sliding toward zero, but never
        # raises it above the normal threshold.
        fire_thr = min(base_fire, max(self.sustain_floor, base_fire - offset))
        smoke_thr = min(base_smoke, max(self.sustain_floor, base_smoke - offset))

        fire_hit = evidence.fire_score >= fire_thr
        smoke_hit = evidence.smoke_score >= smoke_thr

        # Update ambient noise baseline only on non-alert frames so real fires don't raise it.
        if not fire_hit and not smoke_hit:
            self._ambient_fire.append(evidence.fire_score)
            self._ambient_smoke.append(evidence.smoke_score)

        if not fire_hit and not smoke_hit:
            return (
                {},
                max(evidence.fire_score, evidence.smoke_score),
                "below_threshold",
            )

        # A frame can count for both classes; each is tallied separately.
        hits: Dict[str, Tuple[Box, ...]] = {}
        if fire_hit:
            hits["fire"] = tuple(b for b in evidence.fire_boxes if b[4] >= fire_thr)
        if smoke_hit:
            hits["smoke"] = tuple(b for b in evidence.smoke_boxes if b[4] >= smoke_thr)

        if fire_hit and (
            not smoke_hit or evidence.fire_score >= evidence.smoke_score
        ):
            return hits, evidence.fire_score, "fire_threshold_met"
        return hits, evidence.smoke_score, "smoke_threshold_met"

    def update(self, evidence: FrameEvidence) -> GateDecision:
        """Update the N-of-M gate state with evidence from the next window/frame.

        A class is confirmed only when it alone reaches N hits in overlapping
        places. If both fire and smoke are confirmed, fire is reported.

        Args:
            evidence: Scores and optional boxes for the new sampled frame.

        Returns:
            The gate decision after adding this frame.
        """
        frame_hits, confidence, reason = self._evaluate_frame_hit(evidence)
        self._history.append(frame_hits)
        counts = {name: self._consistent_count(name) for name in CLASS_PRIORITY}
        hits = max(counts.values())
        confirmed = next(
            (name for name in CLASS_PRIORITY if counts[name] >= self.n_of_m_required),
            None,
        )

        if confirmed is not None:
            self.active_class = confirmed
            self.state = (
                AlertState.FIRE if confirmed == "fire" else AlertState.SMOKE
            )
            self.cooldown_remaining = self.cooldown_frames
            # Report the confirmed class's score when this frame also saw it.
            if confirmed in frame_hits:
                confidence = getattr(evidence, f"{confirmed}_score")
                reason = f"{confirmed}_threshold_met"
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

        # Notify when an alert starts, and once more if smoke escalates to fire.
        notify = False
        if self._is_active_alert():
            notify = self._notified_class is None or (
                self.active_class == "fire" and self._notified_class != "fire"
            )
            if notify:
                self._notified_class = self.active_class
        else:
            self._notified_class = None

        return GateDecision(
            notify=notify,
            frame_index=evidence.frame_index,
            state=self.state,
            alert_active=self._is_active_alert(),
            active_class=self.active_class,
            confidence=confidence,
            window_hits=hits,
            cooldown_remaining=self.cooldown_remaining,
            reason=reason,
        )
