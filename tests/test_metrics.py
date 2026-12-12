"""Unit tests for evaluation metrics and Phase 2 calibration stubs."""

import unittest

from model.eval.metrics import (
    compute_binary_metrics,
    compute_ece,
    compute_fah_poisson_ci,
    compute_false_alarm_rate_per_hour,
    compute_time_to_detection,
    plot_reliability_diagram,
)


class TestMetrics(unittest.TestCase):
    """Tests for frame-level, event-level, and Poisson CI metrics."""

    def test_compute_binary_metrics(self) -> None:
        y_true = [1, 1, 0, 0, 1, 0]
        y_pred = [1, 0, 1, 0, 1, 0]
        metrics = compute_binary_metrics(y_true, y_pred)

        self.assertEqual(metrics.tp, 2)
        self.assertEqual(metrics.fp, 1)
        self.assertEqual(metrics.tn, 2)
        self.assertEqual(metrics.fn, 1)
        self.assertAlmostEqual(metrics.precision, 2.0 / 3.0)
        self.assertAlmostEqual(metrics.recall, 2.0 / 3.0)
        self.assertAlmostEqual(metrics.f1, 2.0 / 3.0)
        self.assertAlmostEqual(metrics.false_positive_rate, 1.0 / 3.0)

    def test_compute_binary_metrics_all_negatives(self) -> None:
        metrics = compute_binary_metrics([0, 0, 0], [0, 0, 0])
        self.assertEqual(metrics.precision, 0.0)
        self.assertEqual(metrics.recall, 0.0)
        self.assertEqual(metrics.f1, 0.0)
        self.assertEqual(metrics.false_positive_rate, 0.0)

    def test_compute_binary_metrics_validation(self) -> None:
        with self.assertRaises(ValueError):
            compute_binary_metrics([0, 1], [0])
        with self.assertRaises(ValueError):
            compute_binary_metrics([], [])
        with self.assertRaises(ValueError):
            compute_binary_metrics([2], [1])

    def test_time_to_detection_fah_and_poisson_ci(self) -> None:
        self.assertAlmostEqual(compute_time_to_detection(10.0, 13.5), 3.5)
        self.assertIsNone(compute_time_to_detection(10.0, None))
        self.assertIsNone(compute_time_to_detection(10.0, 4.0))  # before onset
        self.assertAlmostEqual(compute_time_to_detection(10.0, 10.0), 0.0)
        self.assertAlmostEqual(
            compute_false_alarm_rate_per_hour(2, 1800.0), 4.0
        )

        lo0, hi0 = compute_fah_poisson_ci(0, 36000.0)  # 10 hours, 0 events
        self.assertEqual(lo0, 0.0)
        self.assertAlmostEqual(hi0, 0.3688879454, places=5)

        lo5, hi5 = compute_fah_poisson_ci(5, 36000.0)  # 10 hours, 5 events (0.5 FAH)
        self.assertLess(lo5, 0.5)
        self.assertGreater(hi5, 0.5)

    def test_phase2_calibration_noop_stubs(self) -> None:
        self.assertIsNone(compute_ece([0.9], [1]))
        self.assertIsNone(plot_reliability_diagram([0.9], [1]))


if __name__ == "__main__":
    unittest.main()
