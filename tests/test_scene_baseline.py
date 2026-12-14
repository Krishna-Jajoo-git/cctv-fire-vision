"""Unit tests for learning a camera's surroundings (static smoke-like background)."""

import unittest
from pathlib import Path

import yaml

from backend.decision.scene_baseline import SceneBaseline, box_iou

CONFIG = yaml.safe_load(Path("shared/configs/config.yaml").read_text(encoding="utf-8"))
WALL = (100, 100, 300, 250)  # a motionless box, like a wall mistaken for smoke


def learn(base: SceneBaseline, frames: int, boxes_per_frame, step: float = 0.5) -> float:
    """Feed ``frames`` sampled frames and return the time of the last one.

    ``boxes_per_frame(i)`` returns the ``(box, is_static)`` list for frame ``i``.
    """
    t = 0.0
    for i in range(frames):
        t = i * step
        base.observe(t, boxes_per_frame(i))
    return t


class TestSceneBaseline(unittest.TestCase):
    """The camera learns still, smoke-like spots and never learns fire or movement."""

    def make(self, **kw) -> SceneBaseline:
        """Return a short-window baseline (10 s) for fast tests."""
        return SceneBaseline(learning_sec=kw.pop("learning_sec", 10.0), **kw)

    def test_iou_of_identical_and_disjoint_boxes(self) -> None:
        self.assertEqual(box_iou(WALL, WALL), 1.0)
        self.assertEqual(box_iou(WALL, (400, 400, 500, 500)), 0.0)

    def test_nothing_is_ignored_while_learning(self) -> None:
        base = self.make()
        base.observe(0.0, [(WALL, True)])
        self.assertTrue(base.learning)
        self.assertFalse(base.is_background(WALL, static=True))

    def test_remaining_time_counts_down_then_stops(self) -> None:
        base = self.make()
        self.assertEqual(base.remaining_sec(0.0), 10.0)
        base.observe(2.0, [])
        self.assertAlmostEqual(base.remaining_sec(5.0), 7.0)
        base.observe(12.0, [])
        self.assertFalse(base.learning)
        self.assertEqual(base.remaining_sec(13.0), 0.0)

    def test_a_motionless_wall_seen_every_frame_becomes_background(self) -> None:
        base = self.make()
        learn(base, 21, lambda i: [(WALL, True)])
        self.assertFalse(base.learning)
        self.assertEqual(base.region_count, 1)
        self.assertTrue(base.is_background((105, 98, 296, 252), static=True))  # small jitter

    def test_moving_smoke_on_the_same_spot_is_not_ignored(self) -> None:
        base = self.make()
        learn(base, 21, lambda i: [(WALL, True)])
        self.assertFalse(base.is_background(WALL, static=False))

    def test_smoke_that_grew_is_not_ignored(self) -> None:
        base = self.make()
        learn(base, 21, lambda i: [(WALL, True)])
        grown = (60, 60, 380, 330)  # about 2.5x the learned area, still overlapping it
        self.assertFalse(base.is_background(grown, static=True))

    def test_a_spot_that_only_flickered_is_not_learned(self) -> None:
        base = self.make()
        learn(base, 21, lambda i: [(WALL, True)] if i % 5 == 0 else [])  # 20% of frames
        self.assertEqual(base.region_count, 0)
        self.assertFalse(base.is_background(WALL, static=True))

    def test_a_spot_that_kept_moving_is_not_learned(self) -> None:
        base = self.make()
        learn(base, 21, lambda i: [(WALL, i % 2 == 0)])  # static only half the time
        self.assertEqual(base.region_count, 0)

    def test_a_different_spot_is_not_ignored(self) -> None:
        base = self.make()
        learn(base, 21, lambda i: [(WALL, True)])
        self.assertFalse(base.is_background((500, 300, 620, 400), static=True))

    def test_only_the_most_seen_spots_are_kept(self) -> None:
        base = self.make(max_regions=1)
        other = (400, 100, 520, 220)
        learn(base, 21, lambda i: [(WALL, True), (other, True)] if i % 4 else [(WALL, True)])
        self.assertEqual(base.region_count, 1)
        self.assertTrue(base.is_background(WALL, static=True))

    def test_reset_starts_learning_again(self) -> None:
        base = self.make()
        learn(base, 21, lambda i: [(WALL, True)])
        base.reset()
        self.assertTrue(base.learning)
        self.assertEqual(base.region_count, 0)
        self.assertFalse(base.is_background(WALL, static=True))

    def test_zero_window_means_no_learning_and_nothing_ignored(self) -> None:
        base = SceneBaseline(learning_sec=0.0)
        self.assertFalse(base.learning)
        self.assertFalse(base.is_background(WALL, static=True))

    def test_config_builds_a_baseline_and_can_be_disabled(self) -> None:
        base = SceneBaseline.from_config(CONFIG["scene_baseline"])
        self.assertIsNotNone(base)
        self.assertGreater(base.learning_sec, 0)
        self.assertIsNone(SceneBaseline.from_config({"enabled": False}))


if __name__ == "__main__":
    unittest.main()
