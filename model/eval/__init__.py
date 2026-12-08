"""Evaluation metrics for frame-level and event-level fire/smoke detection."""

from model.eval.metrics import (
    BinaryMetrics,
    compute_binary_metrics,
    compute_ece,
    compute_fah_poisson_ci,
    compute_false_alarm_rate_per_hour,
    compute_time_to_detection,
    plot_reliability_diagram,
)

__all__ = [
    "BinaryMetrics",
    "compute_binary_metrics",
    "compute_ece",
    "compute_fah_poisson_ci",
    "compute_false_alarm_rate_per_hour",
    "compute_time_to_detection",
    "plot_reliability_diagram",
]
