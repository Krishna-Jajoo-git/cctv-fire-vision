"""Temporal sliding-window builder for video frame sequences."""

from dataclasses import dataclass
from typing import List, Sequence, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class TemporalWindow:
    """Represents a fixed-length temporal window of frame indices or items."""

    video_id: str
    start_index: int
    end_index: int
    frame_indices: List[int]


class SlidingWindowDataset:
    """Builds overlapping temporal windows over ordered frame sequences."""

    def __init__(self, window_size: int = 8, stride: int = 2) -> None:
        if window_size <= 0:
            raise ValueError("window_size must be positive.")
        if stride <= 0:
            raise ValueError("stride must be positive.")
        self.window_size = window_size
        self.stride = stride

    def build_windows(
        self,
        video_id: str,
        frame_indices: Sequence[int],
    ) -> List[TemporalWindow]:
        """Slice an ordered sequence of frame indices into temporal windows.

        Args:
            video_id: Identifier of the source video.
            frame_indices: Ordered sequence of sampled frame indices.

        Returns:
            List of TemporalWindow instances. If fewer than `window_size`
            frames are available, returns an empty list.
        """
        n = len(frame_indices)
        if n < self.window_size:
            return []

        windows: List[TemporalWindow] = []
        for start in range(0, n - self.window_size + 1, self.stride):
            end = start + self.window_size
            slice_indices = list(frame_indices[start:end])
            windows.append(
                TemporalWindow(
                    video_id=video_id,
                    start_index=slice_indices[0],
                    end_index=slice_indices[-1],
                    frame_indices=slice_indices,
                )
            )
        return windows
