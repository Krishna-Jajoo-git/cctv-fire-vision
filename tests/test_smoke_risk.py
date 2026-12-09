from backend.decision.smoke_risk import (
    ESCALATE,
    FIRE,
    INVESTIGATE,
    LOW,
    SUPPRESSED,
    SmokeRiskTracker,
)


def _feed(tracker, start, end, area, step=0.33, **kw):
    last = None
    t = start
    while t <= end + 1e-9:
        last = tracker.update(t, area, **kw)
        t += step
    return last


def test_brief_smoke_is_low():
    assert _feed(SmokeRiskTracker(), 0, 2, 1000).tier == LOW


def test_persistent_smoke_is_investigate():
    assert _feed(SmokeRiskTracker(), 0, 11, 1000).tier == INVESTIGATE


def test_growing_smoke_escalates():
    tracker = SmokeRiskTracker()
    _feed(tracker, 0, 4, 1000)
    assert _feed(tracker, 4.33, 6, 2000).tier == ESCALATE


def test_fire_beats_everything():
    assert SmokeRiskTracker().update(0, 1000, fire_active=True).tier == FIRE


def test_near_person_is_suppressed():
    assert _feed(SmokeRiskTracker(), 0, 11, 1000, near_person=True).tier == SUPPRESSED


def test_gap_resets_episode():
    tracker = SmokeRiskTracker()
    _feed(tracker, 0, 2, 1000)
    assert tracker.update(10, 1000).tier == LOW
