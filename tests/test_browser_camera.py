"""Tests for the webcam whose frames the browser uploads."""

import cv2
import numpy as np
from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.api.push_capture import PushCapture


def test_read_returns_each_pushed_frame_once():
    """Only the newest frame is kept, and it is not replayed."""
    cap = PushCapture(timeout_sec=0.01)
    cap.push("old")
    cap.push("new")
    assert cap.read() == (True, "new")
    assert cap.read() == (False, None)
    cap.release()
    assert not cap.isOpened()


def test_upload_needs_a_browser_camera_and_its_session():
    """Frames are accepted only for a connected browser camera with the right session."""
    jpeg = cv2.imencode(".jpg", np.full((48, 64, 3), 128, np.uint8))[1].tobytes()
    with TestClient(create_app()) as client:
        info = client.post("/api/v1/streams/connect", json={"source": "browser:test"}).json()
        url = info["video_url"].replace("/video?", "/frames?")
        assert client.post(url, content=jpeg).status_code == 204
        assert client.post(url, content=b"not a picture").status_code == 400
        assert client.post(url, content=b"x" * 2_000_000).status_code == 413
        assert client.post(url.split("?")[0] + "?session=stale", content=jpeg).status_code == 404
        client.delete(f"/api/v1/streams/{info['stream_id']}")
        assert client.post(url, content=jpeg).status_code == 404
