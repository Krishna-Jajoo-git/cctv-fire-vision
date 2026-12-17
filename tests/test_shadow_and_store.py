import numpy as np

from backend.api.schemas import AlertEventSchema
from backend.decision.shadow import ShadowVerifier
from backend.storage.alert_store import JsonlAlertStore
from model.physics.optical_flow import OpticalFlowAnalyzer


def _alert() -> AlertEventSchema:
    return AlertEventSchema(
        stream_id="CAM-01", frame_index=1, timestamp_sec=1.0, state="smoke",
        active_class="smoke", confidence=0.8, alarm_duration_sec=5, reason="test",
    )


def test_alerts_survive_a_restart(tmp_path):
    path = tmp_path / "alerts.jsonl"
    JsonlAlertStore(path).add(_alert())
    path.open("a").write("not json\n")
    assert [a.stream_id for a in JsonlAlertStore(path).recent()] == ["CAM-01"]


def test_shadow_counts_flow_and_alerts():
    shadow = ShadowVerifier(flow=OpticalFlowAnalyzer())
    frame = np.random.default_rng(0).integers(0, 255, (120, 120, 3), dtype=np.uint8)
    shadow.update(frame, (10, 10, 90, 90), 0.0)
    shadow.update(np.roll(frame, -3, 0), (10, 10, 90, 90), 0.5)
    shadow.on_alert("smoke")
    assert shadow.counts["flow_checked"] == 1 and shadow.counts["alerts"] == 1


def test_shadow_failure_never_raises():
    class Broken:
        def features(self, frame):
            raise RuntimeError("boom")

    shadow = ShadowVerifier(temporal=Broken())
    shadow.update(np.zeros((32, 32, 3), np.uint8), None, 0.0)
    assert shadow.counts["errors"] == 1
