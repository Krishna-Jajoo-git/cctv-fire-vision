"""Fixed-FPS video frame extraction interface (Phase 2 implementation)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional, Tuple


@dataclass(frozen=True)
class ExtractedFrame:
    """Container for a single sampled video frame."""

    video_id: str
    frame_index: int
    timestamp_sec: float
    image_path: Optional[Path] = None


class FrameExtractor:
    """Extracts frames from CCTV video files at a target sampling rate."""

    def __init__(
        self,
        sample_fps: float = 2.0,
        image_size: Tuple[int, int] = (640, 640),
    ) -> None:
        """Initialize extractor with target sampling rate and output (H, W) size."""
        if sample_fps <= 0:
            raise ValueError("sample_fps must be positive.")
        self.sample_fps = sample_fps
        self.image_size = image_size

    def extract_from_video(
        self,
        video_path: Path,
        output_dir: Optional[Path] = None,
    ) -> Iterator[ExtractedFrame]:
        """Yield sampled frames from a video file.

        Phase 2 handoff stub: will decode video via OpenCV (`cv2.VideoCapture`),
        resample to `self.sample_fps`, resize to `self.image_size`, and
        optionally persist frames under `output_dir`.
        """
        raise NotImplementedError(
            "FrameExtractor.extract_from_video is a Phase 2 handoff stub."
        )
