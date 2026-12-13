"""Reject static glare by verifying that borderline smoke boxes change over time."""

from collections import deque
from typing import Any, Deque, Mapping, Optional, Tuple

import cv2
import numpy as np


class SmokeMotionCheck:
    """Per-camera temporal pixel-change check that filters static glare false alarms."""

    def __init__(
        self,
        lookback_s: float = 1.5,
        min_changed: float = 0.08,
        noise_floor: float = 6.0,
        high_conf_bypass: float = 0.55,
    ) -> None:
        """Initialize ring-normalized smoke motion parameters.

        Args:
            lookback_s: Time span (seconds) between current and reference frame.
            min_changed: Minimum fraction of changed box pixels to count as moving.
            noise_floor: Minimum grayscale delta treated as camera sensor noise.
            high_conf_bypass: Smoke confidence at/above which static check is bypassed
                so thick, steady room-filling smoke is never suppressed.
        """
        self.lookback_s = lookback_s
        self.min_changed = min_changed
        self.noise_floor = noise_floor
        self.high_conf_bypass = high_conf_bypass
        self.history: Deque[Tuple[float, np.ndarray]] = deque()

    @classmethod
    def from_config(cls, cfg: Mapping[str, Any]) -> Optional["SmokeMotionCheck"]:
        """Build a check from the ``physics.smoke_motion`` section of ``config.yaml``.

        Args:
            cfg: Parsed ``physics.smoke_motion`` mapping; missing keys keep defaults.

        Returns:
            A configured ``SmokeMotionCheck``, or None when ``enabled`` is false.
        """
        if not bool(cfg.get("enabled", True)):
            return None
        return cls(
            lookback_s=float(cfg.get("lookback_s", 1.5)),
            min_changed=float(cfg.get("min_changed", 0.08)),
            noise_floor=float(cfg.get("noise_floor", 6.0)),
            high_conf_bypass=float(cfg.get("high_conf_bypass", 0.55)),
        )

    def reset(self) -> None:
        """Clear stored frame history when a camera stream resets."""
        self.history.clear()

    def add(self, frame_bgr: Any, t: float) -> None:
        """Record a blurred grayscale frame for a processed tick.

        Args:
            frame_bgr: Raw BGR frame from OpenCV.
            t: Monotonic timestamp in seconds.
        """
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        # Keep uint8 blurred frames to minimize per-camera RAM usage.
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        self.history.append((t, blurred))
        while len(self.history) > 2 and (t - self.history[1][0]) >= self.lookback_s:
            self.history.popleft()

    def changed_ratio(self, box: Tuple[int, int, int, int]) -> Optional[float]:
        """Compute fraction of box pixels that changed relative to the surrounding ring.

        Args:
            box: Bounding box ``(x1, y1, x2, y2)`` in pixel coordinates.

        Returns:
            Fraction of changed pixels in ``[0.0, 1.0]``, or ``None`` if history
            is shorter than ``0.8 * lookback_s`` or the box is degenerate.
        """
        if (
            len(self.history) < 2
            or (self.history[-1][0] - self.history[0][0]) < 0.8 * self.lookback_s
        ):
            return None

        curr_frame = self.history[-1][1]
        prev_frame = self.history[0][1]
        h, w = curr_frame.shape
        x1, y1, x2, y2 = (int(v) for v in box)
        x1, y1, x2, y2 = max(x1, 0), max(y1, 0), min(x2, w), min(y2, h)
        if x2 <= x1 or y2 <= y1:
            return None

        # Crop only the box + surrounding ring before casting to float32.
        px, py = (x2 - x1) // 2, (y2 - y1) // 2
        rx1, ry1 = max(x1 - px, 0), max(y1 - py, 0)
        rx2, ry2 = min(x2 + px, w), min(y2 + py, h)
        patch_diff = curr_frame[ry1:ry2, rx1:rx2].astype(np.float32) - prev_frame[
            ry1:ry2, rx1:rx2
        ].astype(np.float32)

        # Box coordinates relative to the cropped patch.
        bx1, by1 = x1 - rx1, y1 - ry1
        bx2, by2 = x2 - rx1, y2 - ry1

        ring = np.ones(patch_diff.shape, dtype=bool)
        ring[by1:by2, bx1:bx2] = False
        offset, noise = 0.0, 0.0
        if ring.any():
            # Median & MAD over the surrounding ring cancel global exposure shifts.
            offset = float(np.median(patch_diff[ring]))
            noise = float(np.median(np.abs(patch_diff[ring] - offset)))

        threshold = max(self.noise_floor, min(3.0 * noise, 20.0))
        box_diff = patch_diff[by1:by2, bx1:bx2]
        return float(np.mean(np.abs(box_diff - offset) > threshold))

    def is_moving(
        self,
        box: Tuple[int, int, int, int],
        confidence: float = 0.0,
    ) -> bool:
        """Return True if a smoke detection shows genuine temporal change.

        Args:
            box: Bounding box ``(x1, y1, x2, y2)`` in pixel coordinates.
            confidence: YOLO smoke confidence score in ``[0.0, 1.0]``.

        Returns:
            ``True`` for high-confidence smoke (``>= high_conf_bypass``) or when
            the changed pixel ratio meets ``min_changed``; ``False`` during the
            initial warm-up window or when the region is static glare.
        """
        if confidence >= self.high_conf_bypass:
            return True
        ratio = self.changed_ratio(box)
        if ratio is None:
            # Hold borderline smoke during initial 1.2s warm-up so static glare
            # cannot trip 3-of-5 before frame history is established.
            return False
        return ratio >= self.min_changed
