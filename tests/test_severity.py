"""Unit tests for location profiles and growth-driven severity stages."""

import unittest
from pathlib import Path

import yaml

from backend.decision.location_profile import CameraAnswers, resolve_profile
from backend.decision.severity import SeverityTracker, largest_area_fraction

CONFIG = yaml.safe_load(Path("shared/configs/config.yaml").read_text(encoding="utf-8"))
PROFILES = CONFIG["location_profiles"]
FPS = 2.0


def profile(**answers):
    """Resolve a profile from keyword answers using the real config."""
    return resolve_profile(CameraAnswers(**answers), PROFILES, FPS)


class TestLocationProfile(unittest.TestCase):
    """Answers change the observation window, thresholds and when alarms start."""

    def test_balanced_matches_the_current_three_of_five_gate(self) -> None:
        p = profile(place="home")
        self.assertEqual((p.n_of_m_window, p.n_of_m_required), (5, 3))
        self.assertEqual((p.fire_threshold, p.smoke_threshold), (0.55, 0.50))
        self.assertEqual((p.fire_notify_stage, p.smoke_notify_stage), (1, 1))

    def test_outdoor_parking_watches_longer_and_waits_for_growth(self) -> None:
        p = profile(place="Parking", environment="outdoor")
        self.assertEqual(p.preset, "outdoor")
        self.assertEqual((p.n_of_m_window, p.n_of_m_required), (15, 9))  # 7.5 s at 2 fps
        self.assertEqual((p.fire_notify_stage, p.smoke_notify_stage), (2, 2))

    def test_warehouse_smoke_alerts_at_once_even_when_small(self) -> None:
        p = profile(place="warehouse")
        self.assertEqual(p.smoke_notify_stage, 1)
        self.assertLess(p.smoke_threshold, 0.50)

    def test_routine_flame_delays_only_the_fire_alarm_and_widens_the_window(self) -> None:
        plain = profile(place="warehouse")
        routine = profile(place="warehouse", routine="flame")
        self.assertEqual((routine.fire_notify_stage, routine.smoke_notify_stage), (2, 1))
        self.assertGreater(routine.n_of_m_window, plain.n_of_m_window)

    def test_high_sensitivity_alerts_at_once_and_cannot_go_below_the_floor(self) -> None:
        p = profile(place="server room", sensitivity="high")
        self.assertEqual((p.fire_notify_stage, p.smoke_notify_stage), (1, 1))
        self.assertGreaterEqual(min(p.fire_threshold, p.smoke_threshold), 0.35)
        outdoor = profile(place="parking", sensitivity="high")
        self.assertEqual(outdoor.fire_notify_stage, 1)  # asking for sensitivity wins over place

    def test_detection_can_never_be_switched_off(self) -> None:
        for place in PROFILES["place_to_preset"]:
            for routine in ("none", "flame", "smoke", "both"):
                for sensitivity in ("low", "normal", "high"):
                    p = profile(place=place, routine=routine, sensitivity=sensitivity)
                    self.assertLessEqual(max(p.fire_notify_stage, p.smoke_notify_stage), 2)
                    self.assertLessEqual(p.n_of_m_required, p.n_of_m_window)
                    self.assertGreaterEqual(p.n_of_m_required, 2)

    def test_unknown_place_is_balanced_and_unknown_outdoor_place_is_outdoor(self) -> None:
        self.assertEqual(profile(place="somewhere odd").preset, "balanced")
        self.assertEqual(profile(place="somewhere odd", environment="outdoor").preset, "outdoor")

    def test_places_are_grouped_by_how_likely_and_how_costly_a_fire_is(self) -> None:
        expected = {
            "kitchen": "tolerant",  # cooking and hot work: fire starts here often
            "home": "balanced",  # most fires and deaths
            "parking": "outdoor",  # outside fires are about half of all fires
            "warehouse": "sensitive",  # storage: goods burn fast
            "server_room": "most_sensitive",  # rare but costly
            "office": "low_risk",  # fires are rare
            "school": "low_risk",
            "shop": "low_risk",
        }
        for place, preset in expected.items():
            self.assertEqual(profile(place=place).preset, preset, place)

    def test_low_risk_places_confirm_a_little_longer_but_still_alert_at_stage_one(self) -> None:
        low, balanced = profile(place="office"), profile(place="home")
        self.assertGreater(low.n_of_m_window, balanced.n_of_m_window)
        self.assertEqual((low.fire_notify_stage, low.smoke_notify_stage), (1, 1))
        self.assertEqual((low.fire_threshold, low.smoke_threshold), (0.55, 0.50))

    def test_guard_post_is_not_a_place_group(self) -> None:
        self.assertNotIn("guard_post", PROFILES["place_to_preset"])

    def test_bad_answer_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            CameraAnswers(sensitivity="extreme")

    def test_gate_overrides_use_the_gate_key_names(self) -> None:
        keys = set(profile(place="home").gate_overrides())
        self.assertEqual(
            keys, {"n_of_m_window", "n_of_m_required", "fire_threshold", "smoke_threshold"}
        )


class TestSeverityTracker(unittest.TestCase):
    """Stages rise with growth; alarms follow the profile's notify stage."""

    def tracker(self, **answers) -> SeverityTracker:
        """Build a tracker (max stage 3) for the given answers."""
        return SeverityTracker(profile(**answers), max_stage=3)

    def test_first_confirmed_alert_is_stage_one_and_notifies_in_a_balanced_place(self) -> None:
        t = self.tracker(place="home")
        step = t.update("smoke", 0.01)
        self.assertEqual((step.stage, step.notify, step.escalated), (1, True, False))
        self.assertFalse(t.update("smoke", 0.01).notify)  # no repeat alarm without growth

    def test_growth_held_long_enough_raises_the_stage_and_notifies_again(self) -> None:
        t = self.tracker(place="home")  # hold = 4 frames, growth 1.5x
        t.update("smoke", 0.010)
        steps = [t.update("smoke", 0.016) for _ in range(4)]
        self.assertEqual([s.stage for s in steps], [1, 1, 1, 2])
        self.assertTrue(steps[-1].escalated and steps[-1].notify)

    def test_a_brief_jump_does_not_escalate(self) -> None:
        t = self.tracker(place="home")
        t.update("smoke", 0.010)
        for area in (0.02, 0.02, 0.01, 0.02, 0.02, 0.01):  # never 4 in a row
            self.assertEqual(t.update("smoke", area).stage, 1)

    def test_stage_stops_at_the_maximum(self) -> None:
        t = self.tracker(place="home")
        t.update("fire", 0.01)
        stage = 1
        for _ in range(60):
            stage = t.update("fire", 0.9).stage
        self.assertEqual(stage, 3)

    def test_small_steady_fire_outdoors_stays_quiet_until_it_grows(self) -> None:
        t = self.tracker(place="parking", environment="outdoor")  # fire notify stage 2
        quiet = [t.update("fire", 0.01) for _ in range(30)]
        self.assertTrue(all(not s.notify for s in quiet))
        grown = [t.update("fire", 0.02) for _ in range(t.profile.escalation_hold_frames)]
        self.assertTrue(grown[-1].escalated and grown[-1].notify)
        self.assertEqual(grown[-1].stage, 2)

    def test_smoke_turning_into_fire_is_one_step_up(self) -> None:
        t = self.tracker(place="home")
        t.update("smoke", 0.01)
        step = t.update("fire", 0.01)
        self.assertEqual((step.stage, step.escalated, step.notify), (2, True, True))

    def test_alert_ending_resets_the_stage(self) -> None:
        t = self.tracker(place="home")
        t.update("fire", 0.01)
        self.assertEqual(t.update(None, 0.0).stage, 0)
        self.assertTrue(t.update("fire", 0.01).notify)  # a new event alarms again

    def test_dashboard_alarm_waits_for_the_places_notify_stage(self) -> None:
        from types import SimpleNamespace

        from backend.api.camera_worker import CameraWorker
        from backend.decision.persistence_gate import PersistenceGate

        outdoor = self.tracker(place="parking", environment="outdoor")  # fire alarms at stage 2
        worker = CameraWorker("CAM-01", "t", 0, PersistenceGate(), None, severity=outdoor)
        fire = SimpleNamespace(alert_active=True, active_class="fire")
        self.assertFalse(worker._alarm_due(fire, 1))  # shown, but quiet
        self.assertTrue(worker._alarm_due(fire, 2))  # grown: alarm
        self.assertFalse(worker._alarm_due(SimpleNamespace(alert_active=False, active_class=None), 0))

    def test_area_fraction_uses_the_largest_box(self) -> None:
        boxes = [(0, 0, 10, 10, 0.9), (0, 0, 50, 40, 0.6)]
        self.assertAlmostEqual(largest_area_fraction(boxes, 100, 100), 0.2)
        self.assertEqual(largest_area_fraction([], 100, 100), 0.0)


if __name__ == "__main__":
    unittest.main()
