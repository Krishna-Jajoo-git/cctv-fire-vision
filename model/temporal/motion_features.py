"""Motion features for a window of detector output, used to tell real events from look-alikes.

The detector gives boxes frame by frame. A real fire or smoke plume tends to persist, keep a
stable position, and change size smoothly; a look-alike (glare, a lamp, steam from a kettle)
flickers, jumps around, or disappears. This module turns a short window of detections into a
small fixed-length feature vector that a simple classifier can learn from.

It reads the same ``VideoLabel`` / ``FrameDetections`` objects that ``scripts/eval_presets.py``
caches, so it needs no GPU and no new detector run.
"""

import math
from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np

from model.eval.video_eval import FrameDetections, VideoLabel

Box = Tuple[float, float, float, float, float]  # x1, y1, x2, y2, confidence

FEATURE_NAMES: Tuple[str, ...] = (
    "persistence",       # share of frames in the window with at least one box
    "mean_conf",         # mean best confidence over frames that have a box
    "max_conf",          # highest confidence in the window
    "conf_slope",        # per-frame trend of the best confidence (rising means building up)
    "drift_norm",        # centre movement of the best box, in box diagonals
    "jitter_norm",       # frame-to-frame centre jump, in box diagonals (flicker or jumping)
    "area_growth",       # last best-box area divided by first (1 = steady, above 1 = growing)
    "area_cv",           # variation of the best-box area (high = unstable box)
    "mean_iou",          # overlap between best boxes of consecutive frames (high = stable)
    "boxes_per_frame",   # mean number of boxes per frame (many = scattered detections)
    "fire_share",        # share of window frames whose best box is fire (not smoke)
)


def _best_box(frame: FrameDetections) -> Optional[Tuple[Box, int]]:
    """Return the highest-confidence box of a frame and its class (1 fire, 0 smoke), or None."""
    candidates: List[Tuple[Box, int]] = [(b, 1) for b in frame.fire_boxes]
    candidates += [(b, 0) for b in frame.smoke_boxes]
    if not candidates:
        return None
    return max(candidates, key=lambda c: c[0][4])


def _iou(a: Box, b: Box) -> float:
    """Intersection over union of two boxes."""
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def window_features(frames: Sequence[FrameDetections]) -> Optional[np.ndarray]:
    """Compute the feature vector for one window of frames.

    Args:
        frames: Consecutive sampled frames (same order as the video).

    Returns:
        A vector in the order of ``FEATURE_NAMES``, or ``None`` if no frame has a box.
    """
    best = [_best_box(f) for f in frames]
    present = [(i, bc) for i, bc in enumerate(best) if bc is not None]
    if not present:
        return None

    boxes = [bc[0] for _, bc in present]
    confs = np.array([b[4] for b in boxes])
    centres = np.array([((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) for b in boxes])
    areas = np.array([max(1e-6, (b[2] - b[0]) * (b[3] - b[1])) for b in boxes])
    diag = float(np.mean([math.hypot(b[2] - b[0], b[3] - b[1]) for b in boxes])) or 1.0

    idx = np.array([i for i, _ in present], dtype=float)
    slope = float(np.polyfit(idx, confs, 1)[0]) if len(present) >= 2 and np.ptp(idx) > 0 else 0.0
    drift = float(np.linalg.norm(centres[-1] - centres[0]) / diag)
    steps = np.linalg.norm(np.diff(centres, axis=0), axis=1) if len(centres) > 1 else np.array([0.0])
    ious = [_iou(boxes[k], boxes[k + 1]) for k in range(len(boxes) - 1)]

    counts = [len(f.fire_boxes) + len(f.smoke_boxes) for f in frames]
    return np.array([
        len(present) / len(frames),
        float(confs.mean()),
        float(confs.max()),
        slope,
        drift,
        float(steps.mean() / diag),
        float(areas[-1] / areas[0]),
        float(areas.std() / areas.mean()),
        float(np.mean(ious)) if ious else 0.0,
        float(np.mean(counts)),
        float(np.mean([bc[1] for _, bc in present])),
    ])


def build_dataset(
    items: Iterable[Tuple[VideoLabel, Sequence[FrameDetections], float]],
    window: int = 8,
    stride: int = 2,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, List[str]]:
    """Slide a window over every video and label each window.

    A window is a positive (1) when its video is a fire or smoke clip and the window starts at
    or after the labelled onset, and a negative (0) when the video is normal. Windows before the
    onset of a positive clip and windows with no box at all are skipped: the gate would not
    trigger on them, so the classifier never sees them.

    Args:
        items: ``(label, frames, duration_sec)`` as cached by ``scripts/eval_presets.py``.
        window: Frames per window (config ``window_size``).
        stride: Frames between window starts (config ``window_stride``).

    Returns:
        ``(X, y, groups, files)`` where ``groups`` is the video index, so a video's windows are
        never split between training and testing.
    """
    xs: List[np.ndarray] = []
    ys: List[int] = []
    groups: List[int] = []
    files: List[str] = []
    for gi, (video, frames, _duration) in enumerate(items):
        positive = video.label in ("fire", "smoke")
        for start in range(0, max(1, len(frames) - window + 1), stride):
            chunk = frames[start:start + window]
            if positive and chunk[0].timestamp_sec < video.onset_sec:
                continue
            feat = window_features(chunk)
            if feat is None:
                continue
            xs.append(feat)
            ys.append(1 if positive else 0)
            groups.append(gi)
            files.append(video.file)
    return np.vstack(xs), np.array(ys), np.array(groups), files
