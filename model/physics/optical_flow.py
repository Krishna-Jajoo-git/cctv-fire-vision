"""Optical flow buoyancy and smoke emergence kinematics prior."""

from dataclasses import dataclass
from typing import Any, Optional, Tuple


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

        Phase 2/P1-D implementation stub: will compute ROI-restricted Farneback
        optical flow via OpenCV and evaluate mean_vy, d(Area)/dt, and edge
        gradient degradation.
        """
        raise NotImplementedError(
            "OpticalFlowAnalyzer.compute_buoyancy_prior is a P1-D handoff stub."
        )
