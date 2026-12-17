"""Optical flow buoyancy and smoke emergence kinematics prior."""

from dataclasses import dataclass
from typing import Any, Optional, Tuple

import cv2
import numpy as np


@dataclass(frozen=True)
class BuoyancyPriorResult:
    """Summary of ROI-restricted Farneback smoke emergence kinematics."""

    mean_vy: float
    area_growth_rate: float
    edge_gradient_degradation: float
    mean_magnitude: float
    is_consistent: bool


class OpticalFlowAnalyzer:
    """Computes ROI-restricted Farneback optical flow and emergence kinematics.

    Phase 1 emergence physics evaluates:
    - Mean vertical velocity (mean_vy < 0 indicates upward plume rise)
    - Bounding-box expansion rate d(Area)/dt
    - Regional edge-gradient degradation
    """

    def __init__(
        self,
        method: str = "farneback",
        max_vy_upward: float = 0.0,
        min_area_growth_rate: float = 0.0,
        min_flow_magnitude: float = 0.5,
    ) -> None:
        """Configure optical flow algorithm and upward-plume consistency thresholds."""
        self.method = method
        self.max_vy_upward = max_vy_upward
        self.min_area_growth_rate = min_area_growth_rate
        self.min_flow_magnitude = min_flow_magnitude

    def compute_buoyancy_prior(
        self,
        prev_frame: Any,
        curr_frame: Any,
        roi_box: Optional[Tuple[int, int, int, int]] = None,
        prev_roi_box: Optional[Tuple[int, int, int, int]] = None,
        dt_sec: float = 0.5,
    ) -> BuoyancyPriorResult:
        """Compute upward-motion and emergence consistency between two frames.

        Flow values are pixels per frame pair; area growth is a fraction per second.
        A region is consistent when it moves and also rises or grows.
        """
        if dt_sec <= 0:
            raise ValueError("dt_sec must be positive.")
        prev_gray, curr_gray = self._gray(prev_frame), self._gray(curr_frame)
        if prev_gray.shape != curr_gray.shape:
            raise ValueError("Frames must have the same size.")

        height, width = curr_gray.shape
        x1, y1, x2, y2 = roi_box if roi_box is not None else (0, 0, width, height)
        x1, y1 = max(0, int(x1)), max(0, int(y1))
        x2, y2 = min(width, int(x2)), min(height, int(y2))
        if x2 - x1 < 8 or y2 - y1 < 8:
            return BuoyancyPriorResult(0.0, 0.0, 0.0, 0.0, False)
        before, after = prev_gray[y1:y2, x1:x2], curr_gray[y1:y2, x1:x2]

        flow = cv2.calcOpticalFlowFarneback(before, after, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        magnitude = np.hypot(flow[..., 0], flow[..., 1])
        moving = magnitude >= self.min_flow_magnitude
        # Average over moving pixels only, so a small plume in a large box is not diluted.
        mean_vy = float(flow[..., 1][moving].mean()) if moving.any() else 0.0
        mean_magnitude = float(magnitude[moving].mean()) if moving.any() else 0.0

        area_growth_rate = 0.0
        if prev_roi_box is not None and roi_box is not None:
            old = self._area(prev_roi_box)
            if old > 0:
                area_growth_rate = (self._area(roi_box) - old) / old / dt_sec

        # Smoke veils the background, so edge strength in the region drops.
        old_edges = float(np.abs(cv2.Laplacian(before, cv2.CV_32F)).mean())
        new_edges = float(np.abs(cv2.Laplacian(after, cv2.CV_32F)).mean())
        degradation = (old_edges - new_edges) / old_edges if old_edges > 0 else 0.0

        rising = mean_vy < self.max_vy_upward
        growing = area_growth_rate > self.min_area_growth_rate
        is_consistent = bool(moving.mean() >= 0.02 and (rising or growing))
        return BuoyancyPriorResult(
            mean_vy, float(area_growth_rate), float(degradation), mean_magnitude, is_consistent
        )

    @staticmethod
    def _gray(frame: Any) -> np.ndarray:
        """Return the image as a single-channel array."""
        image = np.asarray(frame)
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image

    @staticmethod
    def _area(box: Tuple[int, int, int, int]) -> float:
        """Return the pixel area of an (x1, y1, x2, y2) box."""
        return float(max(0, box[2] - box[0]) * max(0, box[3] - box[1]))
