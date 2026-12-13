"""Escalate a confirmed alert through stages as the detection grows."""

from dataclasses import dataclass
from typing import Optional, Sequence

from backend.decision.location_profile import LocationProfile
from backend.decision.state import Box

# Heuristic ladder, not a measured one: the detector has no notion of severity.
CLASS_RANK = {"smoke": 0, "fire": 1}


@dataclass(frozen=True)
class SeverityUpdate:
    """Result of one tracker step.

    ``stage`` is 0 when there is no alert. ``escalated`` is True on the frame the
    stage went up. ``notify`` is True when a phone alarm should go out now.
    """

    stage: int
    escalated: bool
    notify: bool


def largest_area_fraction(boxes: Sequence[Box], width: int, height: int) -> float:
    """Return the biggest box's share of the frame.

    Args:
        boxes: ``(x1, y1, x2, y2, conf)`` boxes in pixels.
        width: Frame width in pixels.
        height: Frame height in pixels.

    Returns:
        Largest box area divided by frame area, in ``[0, 1]``; 0.0 with no boxes.
    """
    if not boxes or width <= 0 or height <= 0:
        return 0.0
    area = max(max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1]) for b in boxes)
    return min(1.0, area / float(width * height))


class SeverityTracker:
    """Per-camera stage counter driven by detection size and class.

    Stage 1 starts with the gate's confirmed alert. The stage then goes up by one
    each time the detection stays at least ``growth_factor`` times bigger than the
    previous step for ``escalation_hold_frames`` frames, or when smoke becomes
    fire. A phone alarm is due once the stage reaches the class's notify stage and
    again on every later step up, so a small steady fire in a place where flame is
    routine stays quiet until it grows, but is never ignored.
    """

    def __init__(
        self, profile: LocationProfile, max_stage: int = 3, min_area_fraction: float = 0.0005
    ) -> None:
        """Create a tracker for one camera.

        Args:
            profile: The camera's resolved location profile.
            max_stage: Highest stage (the ``severity.max_stage`` config value).
            min_area_fraction: Floor for the starting size, so a tiny box cannot
                appear to double from noise.
        """
        if max_stage < 1:
            raise ValueError("max_stage must be at least 1.")
        self.profile = profile
        self.max_stage = max_stage
        self.min_area_fraction = min_area_fraction
        self.reset()

    def reset(self) -> None:
        """Forget the current event (called when the alert ends or the camera resets)."""
        self.stage = 0
        self._baseline = 0.0  # detection size when stage 1 started
        self._streak = 0  # frames in a row at or above the next size
        self._class: Optional[str] = None
        self._notified = False

    def update(self, active_class: Optional[str], area_fraction: float) -> SeverityUpdate:
        """Advance one sampled frame.

        Args:
            active_class: The gate's alerting class (``"fire"``, ``"smoke"``) or
                None when no alert is active.
            area_fraction: Largest box of that class as a share of the frame.

        Returns:
            The new stage and whether to escalate and notify.
        """
        if active_class is None:
            self.reset()
            return SeverityUpdate(0, False, False)

        escalated = False
        if self.stage == 0:
            self.stage = 1
            self._baseline = max(area_fraction, self.min_area_fraction)
            self._class = active_class
        elif CLASS_RANK.get(active_class, 0) > CLASS_RANK.get(self._class or "", 0):
            # Smoke turning into fire counts as one step up on its own.
            self._class = active_class
            self._streak = 0
            if self.stage < self.max_stage:
                self.stage += 1
                escalated = True
        elif self.stage < self.max_stage:
            # Each stage needs another growth_factor of size over the starting size.
            target = self._baseline * self.profile.growth_factor ** self.stage
            self._streak = self._streak + 1 if area_fraction >= target else 0
            if self._streak >= self.profile.escalation_hold_frames:
                self.stage += 1
                self._streak = 0
                escalated = True

        due = self.stage >= self.profile.notify_stage(active_class)
        notify = due and (escalated or not self._notified)
        if notify:
            self._notified = True
        return SeverityUpdate(self.stage, escalated, notify)
