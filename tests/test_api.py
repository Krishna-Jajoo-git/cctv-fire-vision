"""Unit and integration tests for the FastAPI backend."""

import json
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.app import create_app


class TestBackendAPI(unittest.TestCase):
    """Tests for REST endpoints, WebSocket streaming, and stream isolation."""

    def setUp(self) -> None:
        os.environ["DISABLE_CAMERA_PROBE"] = "1"
        self.app = create_app()
        self.client_ctx = TestClient(self.app)
        self.client = self.client_ctx.__enter__()

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)

    def test_health_endpoint(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "ok")
        self.assertIn(body["mode"], ("mock", "live"))
        self.assertIsInstance(body["cuda"], bool)

    def test_infer_window_persistence_alerts_and_reset(self) -> None:
        # 2 hits -> not yet confirmed (3-of-5 required)
        for idx in range(2):
            resp = self.client.post(
                "/api/v1/infer/window",
                json={
                    "stream_id": "cam_01",
                    "window_index": idx,
                    "frame_index": idx * 2,
                    "timestamp_sec": idx * 1.0,
                    "fire_score": 0.05,
                    "smoke_score": 0.80,
                },
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data["decision"]["state"], "no_event")
            self.assertFalse(data["decision"]["alert_active"])
            self.assertEqual(data["decision"]["window_hits"], idx + 1)

        # 3rd hit -> confirmed SMOKE alert
        r3 = self.client.post(
            "/api/v1/infer/window",
            json={
                "stream_id": "cam_01",
                "window_index": 2,
                "frame_index": 4,
                "timestamp_sec": 2.0,
                "fire_score": 0.05,
                "smoke_score": 0.82,
            },
        )
        self.assertEqual(r3.status_code, 200)
        d3 = r3.json()
        self.assertEqual(d3["decision"]["state"], "smoke")
        self.assertTrue(d3["decision"]["alert_active"])
        self.assertEqual(d3["decision"]["alarm_duration_sec"], 5)
        self.assertEqual(d3["spatial_detections"], [])  # no model ran, no boxes
        self.assertIsNone(d3["physics"])
        self.assertIsNone(d3["temporal_scores"]["sigma"])

        # Isolated second stream stays NO_EVENT
        other = self.client.post(
            "/api/v1/infer/window",
            json={
                "stream_id": "cam_02",
                "window_index": 0,
                "frame_index": 0,
                "timestamp_sec": 0.0,
                "fire_score": 0.05,
                "smoke_score": 0.10,
            },
        )
        self.assertEqual(other.status_code, 200)
        self.assertEqual(other.json()["decision"]["state"], "no_event")

        # Alerts endpoint filters cleanly
        alerts = self.client.get("/api/v1/alerts?stream_id=cam_01")
        self.assertEqual(alerts.status_code, 200)
        self.assertEqual(len(alerts.json()), 1)
        self.assertEqual(alerts.json()[0]["state"], "smoke")

        # Reset stream gate
        reset_resp = self.client.post("/api/v1/streams/cam_01/reset")
        self.assertEqual(reset_resp.status_code, 200)
        self.assertEqual(reset_resp.json()["state"], "no_event")

    def test_metrics_summary_and_validation(self) -> None:
        # Point at an empty folder, then add results: 404 before, figures after.
        with tempfile.TemporaryDirectory() as tmp:
            self.app.state.stream_manager.paths_cfg["output_dir"] = tmp
            empty = self.client.get("/api/v1/metrics/summary")
            self.assertEqual(empty.status_code, 404)

            results = {
                "precision": 0.8, "recall": 0.7, "f1": 0.75, "ttd_sec": 4.0,
                "fah_per_hour": 0.5, "fah_ci_95": [0.2, 1.1],
                "inference_latency_ms": 20.0,
            }
            Path(tmp, "eval_summary.json").write_text(json.dumps(results))
            summary = self.client.get("/api/v1/metrics/summary")
            self.assertEqual(summary.status_code, 200)
            self.assertEqual(summary.json()["fah_per_hour"], 0.5)

        bad = self.client.post(
            "/api/v1/infer/window",
            json={"stream_id": "cam_01", "fire_score": 1.5},
        )
        self.assertEqual(bad.status_code, 422)

    def test_websocket_stream_events(self) -> None:
        with self.client.websocket_connect(
            "/api/v1/streams/cam_ws/events"
        ) as ws:
            ws.send_json({"window_index": 0, "fire_score": 0.85, "smoke_score": 0.1})
            msg = ws.receive_json()
            self.assertEqual(msg["stream_id"], "cam_ws")
            self.assertEqual(msg["decision"]["window_hits"], 1)

            ws.send_json({"fire_score": 2.0})
            err = ws.receive_json()
            self.assertEqual(err["error"], "validation_error")


    def test_dynamic_streams_list_and_invalid_connect(self) -> None:
        streams = self.client.get("/api/v1/streams")
        self.assertEqual(streams.status_code, 200)
        self.assertEqual(streams.json(), [])

        scan = self.client.post("/api/v1/streams/scan")
        self.assertEqual(scan.status_code, 200)
        self.assertEqual(scan.json()["connected_count"], 0)

        bad_src = self.client.post(
            "/api/v1/streams/connect",
            json={"source": "nonexistent_video_file_12345.mp4"},
        )
        self.assertEqual(bad_src.status_code, 400)

        cfg = self.client.get("/api/v1/config")
        self.assertEqual(cfg.status_code, 200)
        self.assertEqual(cfg.json()["alarm_duration_sec"], 5)

        upd = self.client.patch(
            "/api/v1/config",
            json={"use_prototype_duration": False},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["alarm_duration_sec"], 120)

    def test_connect_with_onboarding_answers_sets_the_cameras_profile(self) -> None:
        import cv2
        import numpy as np

        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp, "clip.mp4"))
            writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (64, 48))
            for _ in range(20):
                writer.write(np.full((48, 64, 3), 90, dtype=np.uint8))
            writer.release()

            answers = {"place": "parking", "environment": "outdoor", "routine": "none",
                       "sensitivity": "normal"}
            resp = self.client.post(
                "/api/v1/streams/connect", json={"source": path, "answers": answers}
            )
            self.assertEqual(resp.status_code, 200)
            info = resp.json()
            self.assertEqual(info["profile"], "outdoor")
            self.assertEqual(info["window_size"], 15)  # 7.5 s at 2 frames per second
            self.assertEqual(info["stage"], 0)  # nothing detected yet
            self.client.delete(f"/api/v1/streams/{info['stream_id']}")

            bad = self.client.post(
                "/api/v1/streams/connect",
                json={"source": path, "answers": {**answers, "sensitivity": "extreme"}},
            )
            self.assertEqual(bad.status_code, 422)

    def test_candidate_sources_expansion(self) -> None:
        from backend.api.camera_worker import candidate_sources

        self.assertEqual(candidate_sources("1"), [1])
        self.assertEqual(
            candidate_sources("192.168.1.25:8080"),
            [
                "http://192.168.1.25:8080/video",
                "http://192.168.1.25:8080/mjpegfeed",
                "http://192.168.1.25:8080/videofeed",
                "http://192.168.1.25:8080",
            ],
        )
        self.assertEqual(
            candidate_sources("rtsp://cam:554/stream1"),
            ["rtsp://cam:554/stream1"],
        )
        self.assertEqual(
            candidate_sources('"outputs/demo.mp4"'),
            ["outputs/demo.mp4"],
        )

    def test_blank_splash_frame_guard_preserves_night_fire(self) -> None:
        import numpy as np

        from backend.api.camera_worker import _is_blank_or_splash_frame

        # Black screen with white monochrome spinner -> blocked as waiting/splash frame
        splash = np.zeros((240, 320, 3), dtype=np.uint8)
        splash[100:130, 140:170] = (255, 255, 255)
        self.assertTrue(_is_blank_or_splash_frame(splash))

        # Nighttime scene with warm orange/red fire pixels -> NOT blocked
        night_fire = np.zeros((240, 320, 3), dtype=np.uint8)
        night_fire[100:130, 140:170] = (20, 110, 245)  # BGR orange-red flame
        self.assertFalse(_is_blank_or_splash_frame(night_fire))

    def test_alert_snapshot_saving_and_endpoint(self) -> None:
        from pathlib import Path
        import numpy as np

        from backend.api.camera_worker import CameraWorker
        from backend.decision.persistence_gate import PersistenceGate

        worker = CameraWorker(
            stream_id="CAM-TEST",
            name="Snapshot Test",
            source=0,
            gate=PersistenceGate(),
            model=None,
        )
        event_id = "testsnap123456"
        snap_file = Path("outputs/alerts") / f"{event_id}.jpg"
        try:
            frame = np.full((120, 160, 3), 64, dtype=np.uint8)
            url = worker._save_alert_snapshot(frame, event_id)
            self.assertEqual(url, f"/api/v1/alerts/{event_id}/snapshot")
            self.assertTrue(snap_file.is_file())

            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.headers["content-type"], "image/jpeg")

            bad = self.client.get("/api/v1/alerts/..bad../snapshot")
            self.assertEqual(bad.status_code, 400)
        finally:
            snap_file.unlink(missing_ok=True)

    def test_firebase_jwt_auth_enforcement(self) -> None:
        from unittest.mock import patch

        with patch.dict(os.environ, {"AUTH_ENABLED": "true"}):
            # /health stays public for AWS / Docker health checks
            health = self.client.get("/health")
            self.assertEqual(health.status_code, 200)

            # Protected routes reject missing token
            no_tok = self.client.get("/api/v1/streams")
            self.assertEqual(no_tok.status_code, 401)

            # Valid Bearer token passes
            with patch(
                "backend.api.auth.verify_firebase_token",
                return_value={"uid": "user-123", "email": "admin@gmail.com"},
            ):
                ok_hdr = self.client.get(
                    "/api/v1/streams",
                    headers={"Authorization": "Bearer valid-fb-jwt"},
                )
                self.assertEqual(ok_hdr.status_code, 200)

                # Query token (?token=...) also passes for MJPEG/snapshot <img>
                ok_qry = self.client.get("/api/v1/streams?token=valid-fb-jwt")
                self.assertEqual(ok_qry.status_code, 200)

            # Invalid token is rejected with 401
            with patch(
                "backend.api.auth.verify_firebase_token",
                side_effect=ValueError("bad token"),
            ):
                bad_tok = self.client.get(
                    "/api/v1/streams",
                    headers={"Authorization": "Bearer expired-jwt"},
                )
                self.assertEqual(bad_tok.status_code, 401)


if __name__ == "__main__":
    unittest.main()
