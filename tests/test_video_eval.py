"""Unit tests for video-level scoring, using hand-made detections (no model)."""

import tempfile
import unittest
from pathlib import Path

from model.eval.video_eval import (
    FrameDetections,
    VideoLabel,
    load_labels,
    score_video,
    summarise,
)

GATE_CFG = {"fire_threshold": 0.55, "smoke_threshold": 0.50, "cooldown_frames": 1}
BOX = (10.0, 10.0, 60.0, 60.0, 0.9)


def frames_with_fire(on: set, total: int = 20) -> list:
    """Build ``total`` frames at 2 per second with a fire box on the frames in ``on``."""
    return [
        FrameDetections(i / 2, fire_boxes=(BOX,) if i in on else ()) for i in range(total)
    ]


class TestVideoEval(unittest.TestCase):
    """Tests for detection, delay, false alarms and what counts as unmeasured."""

    def test_delay_is_measured_from_onset(self) -> None:
        video = VideoLabel("a.mp4", "fire", onset_sec=3.0)
        outcome = score_video(video, frames_with_fire(set(range(6, 20))), 10.0,
                              "gate_fixed", GATE_CFG)
        self.assertTrue(outcome.detected and outcome.correct_class)
        self.assertAlmostEqual(outcome.delay_sec, 1.0)  # third hit is at 4.0 s
        self.assertEqual(outcome.false_alarms, 0)

    def test_alert_before_onset_is_a_false_alarm_not_a_detection(self) -> None:
        video = VideoLabel("a.mp4", "fire", onset_sec=8.0)
        outcome = score_video(video, frames_with_fire({0, 1, 2}), 10.0,
                              "gate_fixed", GATE_CFG)
        self.assertFalse(outcome.detected)
        self.assertIsNone(outcome.delay_sec)
        self.assertEqual(outcome.false_alarms, 1)
        self.assertAlmostEqual(outcome.negative_sec, 8.0)

    def test_gate_suppresses_a_single_flash_that_the_baseline_reports(self) -> None:
        video = VideoLabel("n.mp4", "normal")
        frames = frames_with_fire({4})
        single = score_video(video, frames, 10.0, "single_frame", GATE_CFG)
        gated = score_video(video, frames, 10.0, "gate_fixed", GATE_CFG)
        self.assertEqual((single.false_alarms, gated.false_alarms), (1, 0))

    def test_unmeasurable_figures_are_none_not_zero(self) -> None:
        video = VideoLabel("a.mp4", "fire")  # no normal footage, onset at the start
        summary = summarise([score_video(video, frames_with_fire(set(range(20))),
                                         10.0, "gate_fixed", GATE_CFG)])
        self.assertIsNone(summary["fah_per_hour"])
        self.assertIsNone(summary["precision"])
        self.assertIsNone(summary["median_delay_sec"])
        self.assertEqual(summary["per_class"]["fire"]["detected"], 1)

    def test_results_are_broken_down_by_place(self) -> None:
        kitchen = VideoLabel("n.mp4", "normal", place="kitchen")
        outcome = score_video(kitchen, frames_with_fire({0, 1, 2}), 10.0,
                              "gate_fixed", GATE_CFG)
        group = summarise([outcome])["by_place"]["kitchen"]
        self.assertEqual((group["videos"], group["false_alarms"]), (0, 1))

    def test_load_labels_rejects_an_unknown_label(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "labels.csv")
            path.write_text("file,label,onset_sec\na.mp4,smoke,\n")
            self.assertEqual(load_labels(path), [VideoLabel("a.mp4", "smoke")])
            path.write_text("file,label\na.mp4,flames\n")
            with self.assertRaises(ValueError):
                load_labels(path)


if __name__ == "__main__":
    unittest.main()
