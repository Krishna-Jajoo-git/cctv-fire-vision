"""Frame-level and temporal event-level evaluation metrics."""

import math
from dataclasses import dataclass
from typing import Any, Optional, Sequence, Tuple


@dataclass(frozen=True)
class BinaryMetrics:
    """Standard binary classification metrics for fire/smoke alerting."""

    tp: int
    fp: int
    tn: int
    fn: int
    precision: float
    recall: float
    f1: float
    false_positive_rate: float


def compute_binary_metrics(
    y_true: Sequence[int],
    y_pred: Sequence[int],
) -> BinaryMetrics:
    """Compute binary classification metrics from ground-truth and predicted labels."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length.")
    if len(y_true) == 0:
        raise ValueError("y_true and y_pred must not be empty.")

    tp = fp = tn = fn = 0
    for truth, pred in zip(y_true, y_pred):
        if truth not in (0, 1) or pred not in (0, 1):
            raise ValueError("Labels must be binary (0 or 1).")
        if truth == 1 and pred == 1:
            tp += 1
        elif truth == 0 and pred == 1:
            fp += 1
        elif truth == 0 and pred == 0:
            tn += 1
        else:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (
        (2.0 * precision * recall / (precision + recall))
        if (precision + recall) > 0
        else 0.0
    )
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return BinaryMetrics(
        tp=tp,
        fp=fp,
        tn=tn,
        fn=fn,
        precision=precision,
        recall=recall,
        f1=f1,
        false_positive_rate=fpr,
    )


def compute_time_to_detection(
    onset_timestamp_sec: float,
    first_alert_timestamp_sec: Optional[float],
) -> Optional[float]:
    """Compute latency in seconds between fire/smoke onset and first alert.

    Args:
        onset_timestamp_sec: When fire or smoke first became visible.
        first_alert_timestamp_sec: Time of the first alert, or None.

    Returns:
        The delay in seconds, or None if the event was not detected. An alert
        raised before onset is a false alarm, not a detection, so it also gives
        None; pass the first alert at or after onset to measure the delay.
    """
    if (
        first_alert_timestamp_sec is None
        or first_alert_timestamp_sec < onset_timestamp_sec
    ):
        return None
    return first_alert_timestamp_sec - onset_timestamp_sec


def compute_false_alarm_rate_per_hour(
    false_alarm_events: int,
    total_negative_seconds: float,
) -> float:
    """Compute false-alarm event rate normalized per hour of negative video."""
    if false_alarm_events < 0:
        raise ValueError("false_alarm_events must be non-negative.")
    if total_negative_seconds <= 0:
        raise ValueError("total_negative_seconds must be positive.")
    hours = total_negative_seconds / 3600.0
    return false_alarm_events / hours


def compute_fah_poisson_ci(
    false_alarm_events: int,
    total_negative_seconds: float,
    z_score: float = 1.959963984540054,
) -> Tuple[float, float]:
    """Compute 95% Poisson confidence interval for false alarms per hour (FAH).

    Uses exact zero-event upper bound (-ln(0.025)) and Byar's approximation
    for positive event counts.
    """
    if false_alarm_events < 0:
        raise ValueError("false_alarm_events must be non-negative.")
    if total_negative_seconds <= 0:
        raise ValueError("total_negative_seconds must be positive.")

    hours = total_negative_seconds / 3600.0
    k = false_alarm_events
    if k == 0:
        lower_events = 0.0
        upper_events = -math.log(0.025)
    else:
        lower_events = k * (1.0 - 1.0 / (9.0 * k) - z_score / (3.0 * math.sqrt(k))) ** 3
        upper_events = (k + 1) * (
            1.0 - 1.0 / (9.0 * (k + 1)) + z_score / (3.0 * math.sqrt(k + 1))
        ) ** 3

    return (max(0.0, lower_events) / hours, upper_events / hours)


def compute_ece(
    confidences: Any,
    accuracies: Any,
    n_bins: int = 15,
) -> None:
    """Phase 2 handoff no-op stub for Expected Calibration Error (ECE)."""
    _ = (confidences, accuracies, n_bins)
    return None


def plot_reliability_diagram(
    confidences: Any,
    accuracies: Any,
    output_path: Optional[str] = None,
    n_bins: int = 15,
) -> None:
    """Phase 2 handoff no-op stub for reliability diagram plotting."""
    _ = (confidences, accuracies, output_path, n_bins)
    return None
