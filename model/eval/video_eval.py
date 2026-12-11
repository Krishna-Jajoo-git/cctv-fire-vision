"""Video-level evaluation of the detector with and without the persistence gate.

The detector runs once per video; the same detections are then scored by three
alert rules, so any difference between them comes from the rule alone.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from backend.decision.persistence_gate import PersistenceGate
from backend.decision.state import Box, FrameEvidence
from model.eval.metrics import (
    compute_binary_metrics,
    compute_fah_poisson_ci,
    compute_false_alarm_rate_per_hour,
    compute_time_to_detection,
)

POSITIVE_LABELS = ("fire", "smoke")
NEGATIVE_LABELS = ("normal", "lookalike")
METHODS = ("single_frame", "gate_fixed", "gate_auto")


@dataclass(frozen=True)
class VideoLabel:
    """Ground truth for one video: class, onset time, condition and place type."""

    file: str
    label: str
    onset_sec: float = 0.0
    condition: str = ""
    place: str = ""


@dataclass(frozen=True)
class FrameDetections:
    """Detector output for one sampled frame."""

    timestamp_sec: float
    fire_boxes: Tuple[Box, ...] = ()
    smoke_boxes: Tuple[Box, ...] = ()


@dataclass(frozen=True)
class VideoOutcome:
    """How one alert rule behaved on one video."""

    file: str
    label: str
    condition: str
    onset_sec: float
    detected: bool
    correct_class: bool
    delay_sec: Optional[float]
    false_alarms: int
    negative_sec: float
    place: str = ""


def load_labels(path: Path) -> List[VideoLabel]:
    """Read a labels CSV: ``file``, ``label``, optional ``onset_sec``/``condition``/``place``.

    Args:
        path: CSV file. A blank onset means the event is visible from the start.

    Returns:
        One ``VideoLabel`` per row.

    Raises:
        ValueError: If there are no rows, or a label or onset is not usable.
    """
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    labels = []
    for line, row in enumerate(rows, start=2):  # line 1 is the header
        name = (row.get("file") or "").strip()
        label = (row.get("label") or "").strip().lower()
        if not name or label not in POSITIVE_LABELS + NEGATIVE_LABELS:
            raise ValueError(
                f"{path} line {line}: need a file and a label from "
                f"{POSITIVE_LABELS + NEGATIVE_LABELS}, got {name!r}, {label!r}"
            )
        onset = float((row.get("onset_sec") or "0").strip() or 0)
        if onset < 0:
            raise ValueError(f"{path} line {line}: onset_sec must not be negative")
        condition = (row.get("condition") or "").strip().lower()
        place = (row.get("place") or "").strip().lower()
        labels.append(VideoLabel(name, label, onset, condition, place))
    if not labels:
        raise ValueError(f"{path} has no videos listed")
    return labels


def _alert_trace(
    frames: Sequence[FrameDetections], method: str, gate_cfg: Mapping[str, Any]
) -> List[Optional[str]]:
    """Return the alerting class (or None) at every frame under one rule.

    Args:
        frames: Detections for one video, in time order.
        method: One of ``METHODS``.
        gate_cfg: The ``decision_gate`` section of the config.

    Returns:
        A list the same length as ``frames``.
    """
    gate = PersistenceGate.from_config(
        {**gate_cfg, "auto_threshold": method == "gate_auto"}
    )
    trace: List[Optional[str]] = []
    for index, frame in enumerate(frames):
        fire = max((box[4] for box in frame.fire_boxes), default=0.0)
        smoke = max((box[4] for box in frame.smoke_boxes), default=0.0)
        if method == "single_frame":
            # Baseline: alert on any one frame above the fixed threshold.
            if fire >= gate.fire_threshold:
                trace.append("fire")
            elif smoke >= gate.smoke_threshold:
                trace.append("smoke")
            else:
                trace.append(None)
            continue
        decision = gate.update(
            FrameEvidence(
                index,
                frame.timestamp_sec,
                fire,
                smoke,
                fire_boxes=frame.fire_boxes,
                smoke_boxes=frame.smoke_boxes,
            )
        )
        trace.append(decision.active_class if decision.alert_active else None)
    return trace


def score_video(
    video: VideoLabel,
    frames: Sequence[FrameDetections],
    duration_sec: float,
    method: str,
    gate_cfg: Mapping[str, Any],
) -> VideoOutcome:
    """Score one video under one alert rule.

    An alert that starts before the onset (or anywhere in a normal or look-alike
    video) is a false alarm. Only an alert that starts at or after the onset
    counts as a detection.

    Args:
        video: Ground truth.
        frames: Detections for the video.
        duration_sec: Video length in seconds.
        method: One of ``METHODS``.
        gate_cfg: The ``decision_gate`` section of the config.

    Returns:
        The outcome for this video.
    """
    trace = _alert_trace(frames, method, gate_cfg)
    times = [frame.timestamp_sec for frame in frames]
    starts = [
        times[i] for i, name in enumerate(trace) if name and (i == 0 or not trace[i - 1])
    ]
    positive = video.label in POSITIVE_LABELS
    onset = video.onset_sec if positive else duration_sec

    hit_time = next((t for t in starts if positive and t >= onset), None)
    delay = compute_time_to_detection(onset, hit_time) if positive else None
    correct = hit_time is not None and any(
        name == video.label and t >= hit_time for t, name in zip(times, trace)
    )
    return VideoOutcome(
        file=video.file,
        label=video.label,
        condition=video.condition,
        onset_sec=video.onset_sec,
        detected=hit_time is not None,
        correct_class=correct,
        delay_sec=delay,
        false_alarms=sum(1 for t in starts if t < onset),
        negative_sec=min(onset, duration_sec),
        place=video.place,
    )


def _by_group(outcomes: Sequence[VideoOutcome], field: str) -> Dict[str, Dict[str, Any]]:
    """Break detections and false alarms down by ``condition`` or ``place``.

    Args:
        outcomes: Results of one rule over all videos.
        field: Name of the ``VideoOutcome`` attribute to group on.

    Returns:
        Per group: fire/smoke videos, how many were detected, false alarms and the
        hours without fire or smoke. Videos with a blank value are left out.
    """
    groups: Dict[str, Dict[str, Any]] = {}
    for outcome in outcomes:
        key = getattr(outcome, field)
        if not key:
            continue
        group = groups.setdefault(
            key, {"videos": 0, "detected": 0, "false_alarms": 0, "negative_hours": 0.0}
        )
        group["videos"] += outcome.label in POSITIVE_LABELS
        group["detected"] += outcome.detected
        group["false_alarms"] += outcome.false_alarms
        group["negative_hours"] += outcome.negative_sec / 3600.0
    return groups


def summarise(outcomes: Sequence[VideoOutcome]) -> Dict[str, Any]:
    """Combine per-video outcomes into the figures to report.

    Args:
        outcomes: Results of one rule over all videos.

    Returns:
        Counts per class, delays, and false alarms per hour. Anything that cannot
        be measured from these videos is None rather than zero.
    """
    positives = [o for o in outcomes if o.label in POSITIVE_LABELS]
    negatives = [o for o in outcomes if o.label in NEGATIVE_LABELS]
    per_class = {
        name: {
            "videos": sum(o.label == name for o in positives),
            "detected": sum(o.label == name and o.detected for o in positives),
            "correct_class": sum(o.label == name and o.correct_class for o in positives),
        }
        for name in POSITIVE_LABELS
    }
    # Delay means "early detection" only when the event appears during the clip.
    delays = [o.delay_sec for o in positives if o.onset_sec > 0 and o.delay_sec is not None]

    negative_sec = sum(o.negative_sec for o in outcomes)
    false_alarms = sum(o.false_alarms for o in outcomes)
    fah = ci = None
    if negative_sec > 0:
        fah = compute_false_alarm_rate_per_hour(false_alarms, negative_sec)
        ci = compute_fah_poisson_ci(false_alarms, negative_sec)

    # Video-level precision needs videos of both kinds to mean anything.
    precision = recall = f1 = None
    if positives and negatives:
        binary = compute_binary_metrics(
            [1] * len(positives) + [0] * len(negatives),
            [int(o.detected) for o in positives]
            + [int(o.false_alarms > 0) for o in negatives],
        )
        precision, recall, f1 = binary.precision, binary.recall, binary.f1

    return {
        "per_class": per_class,
        "by_condition": _by_group(outcomes, "condition"),
        "by_place": _by_group(outcomes, "place"),
        "delay_videos": len(delays),
        "median_delay_sec": median(delays) if delays else None,
        "false_alarms": false_alarms,
        "negative_hours": negative_sec / 3600.0,
        "fah_per_hour": fah,
        "fah_ci_95": ci,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }
