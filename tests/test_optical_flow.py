import cv2
import numpy as np

from model.physics.optical_flow import OpticalFlowAnalyzer

BOX = (40, 40, 200, 200)


def _texture() -> np.ndarray:
    noise = np.random.default_rng(0).integers(0, 255, (240, 240), dtype=np.uint8)
    return cv2.GaussianBlur(noise, (7, 7), 0)


def test_upward_motion_is_consistent():
    frame = _texture()
    result = OpticalFlowAnalyzer().compute_buoyancy_prior(frame, np.roll(frame, -3, 0), BOX)
    assert result.mean_vy < -1 and result.is_consistent


def test_downward_motion_without_growth_is_rejected():
    frame = _texture()
    result = OpticalFlowAnalyzer().compute_buoyancy_prior(frame, np.roll(frame, 3, 0), BOX)
    assert result.mean_vy > 1 and not result.is_consistent


def test_still_scene_is_rejected():
    frame = _texture()
    result = OpticalFlowAnalyzer().compute_buoyancy_prior(frame, frame.copy(), BOX)
    assert result.mean_magnitude == 0 and not result.is_consistent


def test_growth_and_blur_are_measured():
    frame = _texture()
    result = OpticalFlowAnalyzer().compute_buoyancy_prior(
        frame, cv2.GaussianBlur(frame, (9, 9), 0), BOX, prev_roi_box=(60, 60, 180, 180)
    )
    assert result.area_growth_rate > 0 and result.edge_gradient_degradation > 0
