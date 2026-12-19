"""Login defaults, server-side admin rights, camera reconnect and webhook retries."""

import time
import urllib.error
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.api import auth, camera_worker
from backend.api.app import create_app
from backend.api.camera_worker import CameraWorker
from backend.api.stream_manager import StreamManager
from backend.decision.persistence_gate import PersistenceGate

ADMIN = "boss@example.com"
GUARD = "guard@example.com"
HEADERS = {"Authorization": "Bearer token"}
ADMIN_ACTIONS = [
    ("patch", "/api/v1/config", {"json": {"webhook_url": "http://example.com/x"}}),
    ("post", "/api/v1/streams/scan", {}),
    ("delete", "/api/v1/streams/CAM-01", {}),
    ("post", "/api/v1/streams/CAM-01/reset", {}),
    ("post", "/api/v1/streams/CAM-01/relearn", {}),
]


@pytest.fixture
def client(monkeypatch):
    """A running app with login on, one admin and one ordinary user."""
    monkeypatch.setenv("DISABLE_CAMERA_PROBE", "1")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("ADMIN_EMAILS", ADMIN)
    monkeypatch.setenv("ALLOWED_EMAILS", GUARD)
    with TestClient(create_app()) as http:
        yield http


def signed_in(email, verified=True):
    """Patch token checking so any token belongs to ``email``."""
    return patch(
        "backend.api.auth.verify_firebase_token",
        return_value={"uid": email, "email": email, "email_verified": verified},
    )


def test_login_is_on_unless_switched_off(monkeypatch):
    """A server with no setting must require sign-in."""
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    assert auth.is_auth_enabled()
    monkeypatch.setenv("AUTH_ENABLED", "false")
    assert not auth.is_auth_enabled()


@pytest.mark.parametrize("method,url,kwargs", ADMIN_ACTIONS)
def test_ordinary_user_cannot_use_admin_controls(client, method, url, kwargs):
    """The server, not just the website, refuses admin actions."""
    with signed_in(GUARD):
        response = getattr(client, method)(url, headers=HEADERS, **kwargs)
    assert response.status_code == 403


def test_admin_can_change_settings_and_user_cannot_read_the_webhook(client):
    """The webhook address is a secret, so only an admin sees it."""
    with signed_in(ADMIN):
        done = client.patch("/api/v1/config", headers=HEADERS, json={"webhook_url": "http://example.com/x"})
        assert done.status_code == 200
        assert client.get("/api/v1/config", headers=HEADERS).json()["webhook_url"] == "http://example.com/x"
    with signed_in(GUARD):
        assert client.get("/api/v1/config", headers=HEADERS).json()["webhook_url"] is None


def test_unverified_admin_address_is_not_an_admin(client):
    """Anyone can register an address, so it has to be verified."""
    with signed_in(ADMIN, verified=False):
        assert client.post("/api/v1/streams/scan", headers=HEADERS).status_code == 403


def test_empty_allow_list_admits_nobody(monkeypatch):
    """With login on and no lists, a valid Firebase account is still refused."""
    firebase_auth = pytest.importorskip("firebase_admin.auth")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.delenv("ALLOWED_EMAILS", raising=False)
    monkeypatch.delenv("ADMIN_EMAILS", raising=False)
    monkeypatch.setattr(auth, "_ensure_firebase_app", lambda: None)
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda token: {"email": GUARD, "email_verified": True})
    with pytest.raises(PermissionError):
        auth.verify_firebase_token("token")


class FakeCapture:
    """Stands in for a camera: ``camera["alive"]`` decides whether reads succeed."""

    def __init__(self, camera):
        self.camera = camera

    def isOpened(self):
        """Always opens."""
        return True

    def read(self):
        """Return a grey frame while the camera is plugged in."""
        time.sleep(0.005)
        if not self.camera["alive"]:
            return False, None
        return True, np.full((120, 160, 3), 90, np.uint8)

    def get(self, _prop):
        """Report a high frame rate so the test runs quickly."""
        return 100.0

    def set(self, _prop, _value):
        """Accept any property."""
        return True

    def release(self):
        """Nothing to free."""


def wait_until(condition, timeout=5.0):
    """Poll ``condition`` until it is true or ``timeout`` seconds pass."""
    end = time.time() + timeout
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


def test_unplugged_camera_warns_and_reconnects(monkeypatch):
    """The camera stays listed as OFFLINE and returns by itself."""
    camera = {"alive": True}
    changes = []
    monkeypatch.setattr(camera_worker, "_open_capture", lambda *a, **k: FakeCapture(camera))
    monkeypatch.setattr(camera_worker, "RECONNECT_DELAYS_SEC", (0.02,), raising=False)
    worker = CameraWorker(
        "CAM-01", "Gate", "rtsp://camera", PersistenceGate(), model=None,
        on_status=lambda w, online: changes.append(online),
    )
    assert worker.start()
    try:
        camera["alive"] = False
        assert wait_until(lambda: worker.get_info().status == "OFFLINE")
        assert worker.is_alive
        camera["alive"] = True
        assert wait_until(lambda: worker.get_info().status == "LIVE")
        assert changes == [False, True]
    finally:
        worker.stop()


@pytest.mark.parametrize("failures,expected_calls", [(2, 3), (10, 4)])
def test_failed_webhook_is_retried(monkeypatch, failures, expected_calls):
    """Delivery is retried, and gives up after the last delay."""
    monkeypatch.setenv("DISABLE_CAMERA_PROBE", "1")
    manager = StreamManager()
    manager.webhook_url = "http://example.com/hook"
    manager.webhook_retry_delays = (0.01, 0.01, 0.01)
    calls = []

    class Reply:
        """Minimal stand-in for a successful HTTP response."""

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def fake_urlopen(request, timeout):
        calls.append(request.data)
        if len(calls) <= failures:
            raise urllib.error.URLError("down")
        return Reply()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    manager.send_webhook("CCTV camera offline", "CAM-01 stopped").join(timeout=5)
    assert len(calls) == expected_calls
