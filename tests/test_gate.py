"""Unit tests for the N-of-M PersistenceGate and Phase 2 handoff stubs."""

import unittest

import numpy as np

from backend.decision import (
    AlertState,
    FrameEvidence,
    PersistenceGate,
    SmokeMotionCheck,
    calibrate,
    gate,
)


class TestPersistenceGate(unittest.TestCase):
    """Tests for 4-value AlertState, N-of-M persistence, hysteresis, and stubs."""

    def test_4_value_enum_includes_uncertain(self) -> None:
        self.assertEqual(
            {s.value for s in AlertState},
            {"smoke", "fire", "uncertain", "no_event"},
        )

    def test_single_spike_does_not_confirm_alert(self) -> None:
        pg = PersistenceGate(
            fire_threshold=0.55,
            smoke_threshold=0.50,
            n_of_m_required=3,
            n_of_m_window=5,
            cooldown_frames=3,
        )
        d1 = pg.update(FrameEvidence(0, 0.0, fire_score=0.90, smoke_score=0.10))
        self.assertEqual(d1.state, AlertState.NO_EVENT)
        self.assertFalse(d1.alert_active)
        self.assertEqual(d1.window_hits, 1)

        d2 = pg.update(FrameEvidence(1, 0.5, fire_score=0.10, smoke_score=0.10))
        self.assertEqual(d2.state, AlertState.NO_EVENT)
        self.assertFalse(d2.alert_active)
        self.assertEqual(d2.window_hits, 1)

    def test_three_of_five_windows_confirm_fire_and_cooldown_expires(self) -> None:
        pg = PersistenceGate(
            fire_threshold=0.60,
            smoke_threshold=0.50,
            n_of_m_required=3,
            n_of_m_window=5,
            cooldown_frames=1,
            hysteresis_delta=0.10,
        )
        # 2 hits + 1 miss + 1 hit = 3 hits in 4 windows -> FIRE
        pg.update(FrameEvidence(0, 0.0, fire_score=0.70, smoke_score=0.10))
        pg.update(FrameEvidence(1, 0.5, fire_score=0.75, smoke_score=0.10))
        pg.update(FrameEvidence(2, 1.0, fire_score=0.10, smoke_score=0.10))
        confirmed = pg.update(
            FrameEvidence(3, 1.5, fire_score=0.72, smoke_score=0.10)
        )
        self.assertEqual(confirmed.state, AlertState.FIRE)
        self.assertTrue(confirmed.alert_active)
        self.assertEqual(confirmed.active_class, "fire")
        self.assertEqual(confirmed.window_hits, 3)

        # Hysteresis sustains hit at 0.52 >= (0.60 - 0.10)
        sustained = pg.update(
            FrameEvidence(4, 2.0, fire_score=0.52, smoke_score=0.10)
        )
        self.assertEqual(sustained.state, AlertState.FIRE)
        self.assertTrue(sustained.alert_active)

        # Push hits out of 5-window buffer with misses until cooldown expires
        pg.update(FrameEvidence(5, 2.5, fire_score=0.10, smoke_score=0.10))
        # Buffer at idx 6: [miss, hit, hit, miss, miss] -> 2 hits < 3 -> cooldown=0
        c1 = pg.update(FrameEvidence(6, 3.0, fire_score=0.10, smoke_score=0.10))
        self.assertEqual(c1.state, AlertState.FIRE)
        self.assertEqual(c1.cooldown_remaining, 0)

        # Next miss at idx 7 drops to NO_EVENT
        reset_dec = pg.update(
            FrameEvidence(7, 3.5, fire_score=0.10, smoke_score=0.10)
        )
        self.assertEqual(reset_dec.state, AlertState.NO_EVENT)
        self.assertFalse(reset_dec.alert_active)
        self.assertIsNone(reset_dec.active_class)

    def test_physics_agreement_and_sigma_ignored_in_phase1(self) -> None:
        pg = PersistenceGate(
            fire_threshold=0.50,
            smoke_threshold=0.50,
            n_of_m_required=1,
            n_of_m_window=3,
            require_physics_agreement=True,
        )
        d1 = pg.update(
            FrameEvidence(
                0,
                0.0,
                fire_score=0.95,
                smoke_score=0.80,
                physics_consistent=False,
                sigma=0.99,
            )
        )
        self.assertEqual(d1.state, AlertState.NO_EVENT)
        self.assertEqual(d1.reason, "physics_disagreement")

        d2 = pg.update(
            FrameEvidence(
                1,
                0.5,
                fire_score=0.10,
                smoke_score=0.85,
                physics_consistent=True,
                sigma=0.99,
            )
        )
        self.assertEqual(d2.state, AlertState.SMOKE)
        self.assertTrue(d2.alert_active)

    def test_phase2_handoff_stubs(self) -> None:
        logits = [1.2, -0.4, 0.8]
        self.assertEqual(calibrate(logits, temperature=1.5), logits)
        self.assertTrue(gate(0.7, 0.6, flow_consistent=True, sigma=0.5))
        self.assertFalse(gate(0.7, 0.6, flow_consistent=False, sigma=0.0))

    def test_reset_and_score_validation(self) -> None:
        pg = PersistenceGate(n_of_m_required=2, n_of_m_window=3)
        pg.update(FrameEvidence(0, 0.0, fire_score=0.8, smoke_score=0.1))
        pg.reset()
        self.assertEqual(pg.state, AlertState.NO_EVENT)
        self.assertEqual(pg.window_hits, 0)

        with self.assertRaises(ValueError):
            pg.update(FrameEvidence(1, 0.5, fire_score=1.2, smoke_score=0.1))

    def test_sustain_threshold_never_drops_below_floor(self) -> None:
        pg = PersistenceGate(
            fire_threshold=0.40,
            smoke_threshold=0.40,
            hysteresis_delta=0.30,
            sustain_floor=0.30,
        )
        # Force an active alert: the offset alone would give 0.10, the floor holds it at 0.30.
        pg.state = AlertState.FIRE
        pg.active_class = AlertState.FIRE
        low = FrameEvidence(0, 0.0, fire_score=0.20, smoke_score=0.0)
        hits, _, reason = pg._evaluate_frame_hit(low)
        self.assertEqual(hits, {})
        self.assertEqual(reason, "below_threshold")
        held = FrameEvidence(1, 0.5, fire_score=0.32, smoke_score=0.0)
        hits, _, _ = pg._evaluate_frame_hit(held)
        self.assertIn("fire", hits)

    def test_auto_threshold_adapts_to_scene_noise(self) -> None:
        pg = PersistenceGate(
            n_of_m_required=1,
            n_of_m_window=3,
            auto_threshold=True,
            min_fire_threshold=0.35,
            min_smoke_threshold=0.35,
        )
        # Clean scene -> effective threshold stays at 0.35 floor
        eff_clean, _ = pg.effective_thresholds()
        self.assertAlmostEqual(eff_clean, 0.35)

        # Noisy scene (ambient scores ~0.20) -> effective threshold rises to suppress distractors
        for i in range(10):
            pg.update(FrameEvidence(i, float(i), fire_score=0.20, smoke_score=0.20))
        eff_noisy, _ = pg.effective_thresholds()
        self.assertGreater(eff_noisy, 0.55)

    def test_smoke_motion_rejects_static_glare_and_warmup_allows_moving_smoke(self) -> None:
        check = SmokeMotionCheck(
            lookback_s=1.5,
            min_changed=0.08,
            noise_floor=6.0,
            high_conf_bypass=0.55,
        )
        base = np.full((120, 120, 3), 80, dtype=np.uint8)
        box = (40, 40, 80, 80)

        # Warm-up: borderline smoke (<0.55) is held False until lookback history exists
        check.add(base, 0.0)
        self.assertFalse(check.is_moving(box, confidence=0.45))

        # High-confidence smoke (>=0.55) bypasses static check even during warm-up
        self.assertTrue(check.is_moving(box, confidence=0.60))

        # Global brightness shift (+25 across whole frame) with static glare -> still rejected
        shifted = np.clip(base.astype(np.int16) + 25, 0, 255).astype(np.uint8)
        check.add(shifted, 1.5)
        self.assertFalse(check.is_moving(box, confidence=0.45))

        # Localized plume growth inside box -> accepted as moving smoke
        plume = base.copy()
        plume[45:75, 45:75] = 170
        check.add(plume, 3.0)
        self.assertTrue(check.is_moving(box, confidence=0.45))


if __name__ == "__main__":
    unittest.main()
