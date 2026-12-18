"""Tests for the email one-time-code sign-up and the approved-email list."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api import signup

REQUEST = "/api/v1/signup/request-code"
VERIFY = "/api/v1/signup/verify"
EMAIL = "person@example.com"


@pytest.fixture
def client(monkeypatch):
    """Return (client, sent): a sign-up-only app whose codes are captured, not emailed."""
    for name in ("ALLOWED_EMAILS", "FIREBASE_PROJECT_ID", "SMTP_HOST"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "false")
    sent = {}
    monkeypatch.setattr(signup, "send_code", lambda email, code: sent.update({email: code}) or "email")
    signup._pending.clear()
    signup._sent_times.clear()
    app = FastAPI()
    app.include_router(signup.router)
    return TestClient(app), sent


def _verify(http, code):
    """Submit a code for the test address. Returns: the response."""
    return http.post(VERIFY, json={"email": EMAIL, "code": code, "password": "secret1"})


def test_correct_code_works_once(client):
    """A right code verifies, and cannot be replayed."""
    http, sent = client
    assert http.post(REQUEST, json={"email": EMAIL}).status_code == 200
    assert _verify(http, sent[EMAIL]).json() == {"email": EMAIL, "account_created": False}
    assert _verify(http, sent[EMAIL]).status_code == 400


def test_code_is_discarded_after_five_wrong_guesses(client):
    """Guessing is limited: the real code stops working too."""
    http, sent = client
    http.post(REQUEST, json={"email": EMAIL})
    wrong = "000000" if sent[EMAIL] != "000000" else "111111"
    for _ in range(signup.MAX_ATTEMPTS):
        assert _verify(http, wrong).status_code == 400
    assert _verify(http, sent[EMAIL]).status_code == 400


def test_expired_code_is_refused(client):
    """A code older than its lifetime does not work."""
    http, sent = client
    http.post(REQUEST, json={"email": EMAIL})
    signup._pending[EMAIL]["sent"] -= signup.CODE_TTL_SECONDS + 1
    assert _verify(http, sent[EMAIL]).status_code == 400


def test_resend_is_rate_limited(client):
    """A second code straight away is refused."""
    http, _ = client
    http.post(REQUEST, json={"email": EMAIL})
    assert http.post(REQUEST, json={"email": EMAIL}).status_code == 429


@pytest.mark.parametrize("allowed", ["", "someone-else@example.com"])
def test_unapproved_address_cannot_sign_up(client, monkeypatch, allowed):
    """With login on, only listed addresses get a code."""
    http, sent = client
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("ALLOWED_EMAILS", allowed)
    assert http.post(REQUEST, json={"email": EMAIL}).status_code == 403
    assert not sent


def test_token_needs_an_approved_verified_email(monkeypatch):
    """A directly registered, unverified account is rejected when a list is set."""
    firebase_auth = pytest.importorskip("firebase_admin.auth")
    from backend.api import auth

    claims = {"email": EMAIL, "email_verified": False}
    monkeypatch.setattr(auth, "_ensure_firebase_app", lambda: None)
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda token: claims)
    monkeypatch.setenv("ALLOWED_EMAILS", EMAIL)
    with pytest.raises(PermissionError):
        auth.verify_firebase_token("token")
    claims["email_verified"] = True
    assert auth.verify_firebase_token("token")["email"] == EMAIL
