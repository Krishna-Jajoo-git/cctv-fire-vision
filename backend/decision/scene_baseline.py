"""Learn what a camera's scene normally looks like, so the scene itself is not an alarm.

A new camera first watches for a short time. Smoke-like detections that stay in
the same place and do not move (a wall, a lamp, a reflection) are remembered as
background and ignored afterwards. Only smoke can be learned: fire is never
background, and smoke that moves or grows is never ignored, so a real fire still
alarms.
"""

from dataclasses import dataclass
from typing import Any, List, Mapping, Optional, Sequence, Tuple

Box = Tuple[int, int, int, int]


def _area(box: Box) -> float:
    """Return the pixel area of ``(x1, y1, x2, y2)`` (0 for a degenerate box)."""
    return float(max(0, box[2] - box[0]) * max(0, box[3] - box[1]))


def box_iou(a: Box, b: Box) -> float:
    """Return the intersection over union of two boxes.

    Args:
        a: First box ``(x1, y1, x2, y2)``.
        b: Second box ``(x1, y1, x2, y2)``.

    Returns:
        A value in ``[0, 1]``; 0 when they do not overlap or either is empty.
    """
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    union = _area(a) + _area(b) - inter
    return float(inter / union) if union > 0 else 0.0


@dataclass
class _Spot:
    """One place where smoke-like detections kept appearing while learning."""

    box: Box  # running average of the boxes seen there
    seen: int = 0  # learning frames in which a detection matched this spot
    static: int = 0  # of those, frames in which it was motionless

    def add(self, box: Box, static: bool) -> None:
        """Fold one more detection into the spot and refresh its average box."""
        n = self.seen
        x1, y1, x2, y2 = (
            int(round((old * n + new) / (n + 1))) for old, new in zip(self.box, box)
        )
        self.box = (x1, y1, x2, y2)
        self.seen += 1
        self.static += int(static)


class SceneBaseline:
    """Per-camera learning phase plus the list of background spots it found."""

    def __init__(
        self,
        learning_sec: float = 20.0,
        min_seen_ratio: float = 0.5,
        min_static_ratio: float = 0.8,
        iou_match: float = 0.4,
        max_growth: float = 1.5,
        max_regions: int = 8,
    ) -> None:
        """Set the learning window and the rules for what counts as background.

        Args:
            learning_sec: Seconds the camera watches before it starts ignoring spots.
            min_seen_ratio: Share of learning frames a spot must appear in.
            min_static_ratio: Share of those appearances that must be motionless.
            iou_match: Box overlap that counts as "the same spot".
            max_growth: A later box bigger than this times the learned one is not background.
            max_regions: Most spots to remember (the most frequently seen win).
        """
        self.learning_sec = max(0.0, learning_sec)
        self.min_seen_ratio = min_seen_ratio
        self.min_static_ratio = min_static_ratio
        self.iou_match = iou_match
        self.max_growth = max_growth
        self.max_regions = max(1, max_regions)
        self.reset()

    @classmethod
    def from_config(cls, cfg: Mapping[str, Any]) -> Optional["SceneBaseline"]:
        """Build a baseline from the ``scene_baseline`` section of ``config.yaml``.

        Args:
            cfg: The parsed section; missing keys keep the defaults.

        Returns:
            A ``SceneBaseline``, or None when ``enabled`` is false.
        """
        if not bool(cfg.get("enabled", True)):
            return None
        return cls(
            learning_sec=float(cfg.get("learning_sec", 20.0)),
            min_seen_ratio=float(cfg.get("min_seen_ratio", 0.5)),
            min_static_ratio=float(cfg.get("min_static_ratio", 0.8)),
            iou_match=float(cfg.get("iou_match", 0.4)),
            max_growth=float(cfg.get("max_growth", 1.5)),
            max_regions=int(cfg.get("max_regions", 8)),
        )

    def reset(self) -> None:
        """Forget everything and start learning again from the next frame."""
        self._t0: Optional[float] = None
        self._ticks = 0
        self._spots: List[_Spot] = []
        self._background: List[Box] = []
        self._done = self.learning_sec <= 0.0  # a zero window means "do not learn"

    @property
    def learning(self) -> bool:
        """True while the camera is still learning its surroundings."""
        return not self._done

    @property
    def region_count(self) -> int:
        """Number of background spots learned so far (0 while learning)."""
        return len(self._background)

    def remaining_sec(self, ts_sec: float) -> float:
        """Return the seconds of learning left (0 once learning is over).

        Args:
            ts_sec: The current frame time in seconds.
        """
        if self._done:
            return 0.0
        if self._t0 is None:
            return self.learning_sec
        return max(0.0, self.learning_sec - (ts_sec - self._t0))

    def observe(self, ts_sec: float, smoke: Sequence[Tuple[Box, bool]]) -> None:
        """Record one sampled frame while learning; finish learning when time is up.

        Args:
            ts_sec: The current frame time in seconds.
            smoke: ``(box, is_static)`` for each smoke-like detection in the frame.
                ``is_static`` means the region did not change over time. Fire
                detections must not be passed in: fire is never learned.
        """
        if self._done:
            return
        if self._t0 is None:
            self._t0 = ts_sec
        self._ticks += 1
        for box, static in smoke:
            best: Optional[_Spot] = None
            best_iou = self.iou_match
            for spot in self._spots:
                iou = box_iou(spot.box, box)
                if iou >= best_iou:
                    best, best_iou = spot, iou
            if best is None:
                self._spots.append(_Spot(box=box, seen=1, static=int(static)))
            else:
                best.add(box, static)
        if ts_sec - self._t0 >= self.learning_sec:
            self._finish()

    def _finish(self) -> None:
        """Keep the spots that were frequent and motionless; end the learning phase."""
        keep = [
            s
            for s in self._spots
            if s.seen >= self.min_seen_ratio * self._ticks
            and s.static >= self.min_static_ratio * s.seen
        ]
        keep.sort(key=lambda s: s.seen, reverse=True)
        self._background = [s.box for s in keep[: self.max_regions]]
        self._spots = []
        self._done = True

    def is_background(self, box: Box, static: bool) -> bool:
        """Say whether a smoke detection is just the learned scene.

        Args:
            box: The detection box ``(x1, y1, x2, y2)``.
            static: True when the region is motionless right now. Moving smoke
                is never background.

        Returns:
            True only when learning is over, the detection sits on a learned
            spot, has not grown past ``max_growth`` times it, and is static.
        """
        if not self._done or not static:
            return False
        for spot in self._background:
            if box_iou(spot, box) >= self.iou_match and _area(box) <= self.max_growth * _area(spot):
                return True
        return False
