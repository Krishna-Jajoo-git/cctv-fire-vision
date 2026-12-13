"""Worker-level tests: a camera learns its surroundings before it ignores anything.

A stand-in detector reports smoke on one motionless region (a "wall") in every
frame, which is what a real detector can do on a plain wall. The real
``SmokeMotionCheck``, ``PersistenceGate`` and ``SceneBaseline`` run unchanged.
"""

import unittest
from pathlib import Path
from typing import List, Tuple

import numpy as np
import yaml

from backend.api.camera_worker import CameraWorker
from backend.decision.persistence_gate import PersistenceGate
from backend.decision.scene_baseline import SceneBaseline
from backend.decision.smoke_motion import SmokeMotionCheck

CONFIG = yaml.safe_load(Path("shared/configs/config.yaml").read_text(encoding="utf-8"))
WALL = (40, 40, 200, 160)  # x1, y1, x2, y2 of the "wall" box in a 320x240 frame
STEP = 0.5  # seconds between sampled frames (2 fps)
LEARN_SEC = 10.0


class _Box:
    """One detection in the shape the worker reads from an Ultralytics result."""

    def __init__(self, cls: int, conf: float, xyxy: Tuple[int, int, int, int]) -> None:
        self.cls = cls
        self.conf = conf
        self.xyxy = np.array([xyxy], dtype=float)


class _Result:
    """A fake detector result with the class names the real model uses."""

    names = {0: "smoke", 1: "fire"}

    def __init__(self, boxes: List[_Box]) -> None:
        self.boxes = boxes


class _FakeModel:
    """A detector that returns whatever boxes the test sets for the next frame."""

    def __init__(self) -> None:
        self.boxes: List[_Box] = []

    def predict(self, frame, conf, imgsz, verbose):  # noqa: D401 - mirrors Ultralytics
        """Return the preset boxes as a one-item result list."""
        return [_Result(list(self.boxes))]


def make_worker(learn: bool, model: _FakeModel) -> CameraWorker:
    """Build a worker on the real config; ``learn`` switches the baseline on or off."""
    gate = PersistenceGate.from_config(CONFIG["decision_gate"])
    baseline = SceneBaseline(learning_sec=LEARN_SEC) if learn else None
    return CameraWorker(
        "CAM-T",
        "test",
        0,
        gate,
        model,
        smoke_motion=SmokeMotionCheck.from_config(CONFIG["physics"]["smoke_motion"]),
        scene_baseline=baseline,
    )


class Scene:
    """Textured frames that stay identical (a still room), with optional movement in the wall box."""

    def __init__(self) -> None:
        rng = np.random.default_rng(7)
        self.base = rng.integers(60, 190, size=(240, 320, 3), dtype=np.uint8)

    def frame(self, moving: bool, i: int) -> np.ndarray:
        """Return frame ``i``; with ``moving`` the wall box flickers strongly."""
        out = self.base.copy()
        if moving:
            x1, y1, x2, y2 = WALL
            out[y1:y2, x1:x2] = np.clip(out[y1:y2, x1:x2].astype(int) + (60 if i % 2 else -60), 0, 255)
        return out


def run(worker: CameraWorker, model: _FakeModel, scene: Scene, frames: int, start: int,
        boxes: List[_Box], moving: bool = False) -> List[bool]:
    """Process ``frames`` frames and return ``alert_active`` after each one."""
    model.boxes = boxes
    seen = []
    for k in range(frames):
        i = start + k
        worker._process_frame(scene.frame(moving, i), i, i * STEP)
        seen.append(worker.get_info().alert_active)
    return seen


class TestSceneLearning(unittest.TestCase):
    """Learning stops a still wall from alarming, and never mutes fire or moving smoke."""

    def setUp(self) -> None:
        self.scene = Scene()
        self.model = _FakeModel()

    def smoke(self) -> List[_Box]:
        """A confident smoke detection on the wall."""
        return [_Box(0, 0.8, WALL)]

    def test_without_learning_a_confident_still_wall_raises_a_false_alarm(self) -> None:
        worker = make_worker(False, self.model)
        alerts = run(worker, self.model, self.scene, 30, 0, self.smoke())
        self.assertTrue(any(alerts))  # the problem being fixed

    def test_with_learning_the_wall_never_alarms_while_learning_or_after(self) -> None:
        worker = make_worker(True, self.model)
        alerts = run(worker, self.model, self.scene, 45, 0, self.smoke())  # 22 s: learn, then 12 s
        self.assertFalse(any(alerts))
        info = worker.get_info()
        self.assertFalse(info.learning)
        self.assertEqual(info.background_regions, 1)

    def test_status_says_learning_with_a_countdown_then_done(self) -> None:
        worker = make_worker(True, self.model)
        run(worker, self.model, self.scene, 4, 0, [])
        info = worker.get_info()
        self.assertTrue(info.learning)
        self.assertGreater(info.learning_remaining_sec, 0)
        run(worker, self.model, self.scene, 30, 4, [])
        self.assertFalse(worker.get_info().learning)

    def test_fire_during_learning_still_alarms(self) -> None:
        worker = make_worker(True, self.model)
        alerts = run(worker, self.model, self.scene, 12, 0, [_Box(1, 0.85, WALL)])  # 6 s: learning
        self.assertTrue(worker.get_info().learning)
        self.assertTrue(any(alerts))

    def test_moving_smoke_on_the_learned_spot_is_not_ignored(self) -> None:
        worker = make_worker(True, self.model)
        run(worker, self.model, self.scene, 25, 0, self.smoke())  # learn the still wall
        self.assertEqual(worker.get_info().background_regions, 1)
        alerts = run(worker, self.model, self.scene, 30, 25, self.smoke(), moving=True)
        self.assertTrue(any(alerts))

    def test_relearn_restarts_the_learning_phase(self) -> None:
        worker = make_worker(True, self.model)
        run(worker, self.model, self.scene, 25, 0, self.smoke())
        self.assertFalse(worker.get_info().learning)
        self.assertTrue(worker.relearn())
        info = worker.get_info()
        self.assertTrue(info.learning)
        self.assertEqual(info.background_regions, 0)

    def test_relearn_is_refused_when_scene_learning_is_off(self) -> None:
        self.assertFalse(make_worker(False, self.model).relearn())


if __name__ == "__main__":
    unittest.main()
