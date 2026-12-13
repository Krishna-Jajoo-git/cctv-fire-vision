"""Unit tests for video-level scoring, using hand-made detections (no model)."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from backend.decision.smoke_motion import SmokeMotionCheck
from model.eval.video_eval import (
    FrameDetections,
    VideoLabel,
    drop_static_smoke,
    load_labels,
    score_video,
    summarise,
    sweep_cooldowns,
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

    def test_longer_hold_joins_a_flickering_event_into_one_alert(self) -> None:
        """Fire disappears for three frames mid-event: a short hold splits it, a long one bridges it."""
        video = VideoLabel("a.mp4", "fire")
        frames = frames_with_fire({5, 6, 7, 12, 13, 14})
        sweep = sweep_cooldowns([(video, frames, 10.0)], GATE_CFG, [1, 4], methods=("gate_fixed",))
        short = sweep[1]["gate_fixed"]["alerts_per_detected_video"]
        long = sweep[4]["gate_fixed"]["alerts_per_detected_video"]
        self.assertEqual((short, long), (2.0, 1.0))
        # The hold time must not change whether the fire is detected at all.
        self.assertEqual(sweep[1]["gate_fixed"]["per_class"], sweep[4]["gate_fixed"]["per_class"])

    def test_alert_count_is_none_when_nothing_was_detected(self) -> None:
        video = VideoLabel("a.mp4", "fire")
        summary = summarise([score_video(video, frames_with_fire(set()), 10.0,
                                         "gate_fixed", GATE_CFG)])
        self.assertIsNone(summary["alerts_per_detected_video"])

    def _run_filter(self, check, changing: bool, conf: float) -> tuple:
        """Feed 5 frames (0.5 s apart) and return the boxes kept on the last one.

        Args:
            check: ``SmokeMotionCheck`` or None.
            changing: If True the pixels inside the box alternate between dark and
                bright every frame; otherwise the whole frame never changes.
            conf: Confidence of the single smoke box.
        """
        box = (40.0, 40.0, 100.0, 100.0, conf)
        kept: tuple = ()
        for i in range(5):
            image = np.full((160, 160, 3), 128, dtype=np.uint8)  # (H, W, BGR)
            if changing:
                image[40:100, 40:100] = 40 if i % 2 else 220
            kept = drop_static_smoke(check, image, i * 0.5, [box])
        return kept

    def test_static_borderline_smoke_is_dropped_but_moving_or_confident_is_kept(self) -> None:
        cfg = {"lookback_s": 1.5, "min_changed": 0.08, "noise_floor": 6.0, "high_conf_bypass": 0.55}
        self.assertEqual(self._run_filter(SmokeMotionCheck.from_config(cfg), False, 0.40), ())
        self.assertEqual(len(self._run_filter(SmokeMotionCheck.from_config(cfg), True, 0.40)), 1)
        self.assertEqual(len(self._run_filter(SmokeMotionCheck.from_config(cfg), False, 0.80)), 1)

    def test_filter_off_keeps_every_box(self) -> None:
        self.assertEqual(len(self._run_filter(None, False, 0.40)), 1)
        self.assertIsNone(SmokeMotionCheck.from_config({"enabled": False}))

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
