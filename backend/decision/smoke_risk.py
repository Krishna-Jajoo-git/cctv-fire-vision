"""Smoke risk tiering: brief → persistent → growing → fire.

The tier describes what the camera can observe (duration, growth), not real danger.
"""

from collections import deque
from dataclasses import dataclass
from typing import Deque, Optional, Tuple

LOW = "low"
INVESTIGATE = "investigate"
ESCALATE = "escalate"
FIRE = "fire"
SUPPRESSED = "suppressed"

TIER_RANK = {SUPPRESSED: -1, LOW: 0, INVESTIGATE: 1, ESCALATE: 2, FIRE: 3}


@dataclass(frozen=True)
class RiskAssessment:
    tier: str
    duration_s: float
    area_ratio: float
    reason: str


class SmokeRiskTracker:
    """Turns per-sample smoke evidence into a risk tier.

    persistence: smoke seen continuously for `persistent_s` seconds.
    growth: current box area >= `growth_ratio` x the smallest area in the window.
    suppression: smoke near a person (vape/cigarette) is flagged, never alarmed.
    """

    def __init__(
        self,
        persistent_s: float = 10.0,
        growth_window_s: float = 5.0,
        growth_ratio: float = 1.3,
        min_growth_s: float = 3.0,
        max_gap_s: float = 2.0,
    ) -> None:
        if persistent_s <= 0 or growth_window_s <= 0:
            raise ValueError("time windows must be positive.")
        if growth_ratio <= 1.0:
            raise ValueError("growth_ratio must be > 1.0.")
        self.persistent_s = persistent_s
        self.growth_window_s = growth_window_s
        self.growth_ratio = growth_ratio
        self.min_growth_s = min_growth_s
        self.max_gap_s = max_gap_s
        self._first_ts: Optional[float] = None
        self._last_ts: Optional[float] = None
        self._areas: Deque[Tuple[float, float]] = deque()

    def reset(self) -> None:
        self._first_ts = None
        self._last_ts = None
        self._areas.clear()

    def update(
        self,
        ts: float,
        smoke_area: float,
        fire_active: bool = False,
        near_person: bool = False,
    ) -> RiskAssessment:
        duration = 0.0 if self._first_ts is None else ts - self._first_ts
        ratio = self._area_ratio(smoke_area)

        if fire_active:
            return RiskAssessment(FIRE, duration, ratio, "fire_detected")

        if smoke_area <= 0.0:
            if self._last_ts is not None and ts - self._last_ts > self.max_gap_s:
                self.reset()
            return RiskAssessment(LOW, 0.0, 1.0, "no_smoke")

        if self._last_ts is None or ts - self._last_ts > self.max_gap_s:
            self.reset()
            self._first_ts = ts
        self._last_ts = ts
        self._areas.append((ts, smoke_area))
        while self._areas and ts - self._areas[0][0] > self.growth_window_s:
            self._areas.popleft()

        duration = ts - self._first_ts
        ratio = self._area_ratio(smoke_area)

        if near_person:
            return RiskAssessment(SUPPRESSED, duration, ratio, "smoke_near_person")
        if ratio >= self.growth_ratio and duration >= self.min_growth_s:
            return RiskAssessment(ESCALATE, duration, ratio, "smoke_growing")
        if duration >= self.persistent_s:
            return RiskAssessment(INVESTIGATE, duration, ratio, "smoke_persistent")
        return RiskAssessment(LOW, duration, ratio, "smoke_brief")

    def _area_ratio(self, smoke_area: float) -> float:
        if not self._areas or smoke_area <= 0.0:
            return 1.0
        baseline = min(area for _, area in self._areas)
        return smoke_area / max(baseline, 1e-6)
