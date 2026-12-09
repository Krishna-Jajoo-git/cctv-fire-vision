"""Ultralytics YOLO11s spatial detector and feature-map extractor."""

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple


@dataclass(frozen=True)
class SpatialDetection:
    """Single-frame bounding-box detection produced by YOLO11s."""

    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: Tuple[float, float, float, float]


class SpatialDetector:
    """Wrapper around Ultralytics YOLO11s for fire/smoke detection and features."""

    def __init__(
        self,
        model_name: str = "yolo11s.pt",
        weights_path: Optional[str] = None,
        conf_threshold: float = 0.25,
        iou_threshold: float = 0.45,
        device: str = "auto",
    ) -> None:
        """Configure YOLO11s model path, NMS thresholds, and target compute device."""
        self.model_name = model_name
        self.weights_path = weights_path
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.device = device
        self._model: Any = None

    def load(self) -> None:
        """Load the Ultralytics YOLO11s model into memory.

        Phase 2 handoff stub: will instantiate `ultralytics.YOLO(...)` and
        register backbone feature-extraction hooks.
        """
        raise NotImplementedError("SpatialDetector.load is a Phase 2 handoff stub.")

    def predict_frame(self, frame: Any) -> List[SpatialDetection]:
        """Run spatial fire/smoke detection on a single RGB/BGR frame."""
        raise NotImplementedError(
            "SpatialDetector.predict_frame is a Phase 2 handoff stub."
        )

    def extract_features(self, frames: Any) -> Any:
        """Extract spatial backbone feature maps for a clip of frames."""
        raise NotImplementedError(
            "SpatialDetector.extract_features is a Phase 2 handoff stub."
        )
