"""Email sign-up with a 6-digit one-time code (OTP).

Flow: ``request-code`` emails a code, ``verify`` checks it and, when a Firebase project
is configured, creates the account with its email already marked as verified.
Pending codes live in memory, so a backend restart cancels them.
"""

import hashlib
import hmac
import logging
import os
import re
import secrets
import smtplib
import threading
import time
from email.message import EmailMessage
from typing import Dict, List

from fastapi import APIRouter, HTTPException

from backend.api.auth import admin_emails, allowed_emails, is_auth_enabled
from backend.api.schemas import (
    SignupCodeRequest,
    SignupCodeResponse,
    SignupVerifyRequest,
    SignupVerifyResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/signup", tags=["signup"])

CODE_TTL_SECONDS = 600  # a code is valid for 10 minutes
RESEND_SECONDS = 60  # minimum gap between codes for one address
MAX_ATTEMPTS = 5  # wrong guesses before the code is discarded
MAX_SENDS_PER_HOUR = 30  # across all addresses, so the endpoint cannot be used to spam

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

_pending: Dict[str, dict] = {}
_sent_times: List[float] = []
_lock = threading.Lock()


def _clean_email(email: str) -> str:
    """Normalise an address. Input: raw text. Returns: it lowercased; raises 422 if malformed."""
    cleaned = email.strip().lower()
    if not EMAIL_PATTERN.match(cleaned):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    return cleaned


def _check_allowed(email: str) -> None:
    """Raise 403 unless this address may sign up.

    With ``AUTH_ENABLED=true`` an empty ``ALLOWED_EMAILS`` allows nobody, because every
    account can control the cameras.
    """
    allowed = allowed_emails() | admin_emails()
    if (allowed and email not in allowed) or (not allowed and is_auth_enabled()):
        raise HTTPException(status_code=403, detail="This email is not approved to sign up.")


def _hash(code: str, salt: str) -> str:
    """Hash a code with its salt. Returns: a hex digest, so codes are never stored as text."""
    return hashlib.sha256(f"{salt}:{code}".encode()).hexdigest()


def send_code(email: str, code: str) -> str:
    """Deliver a code by SMTP, or print it to the backend log in local development.

    Args:
        email: Recipient address.
        code: The 6-digit code.

    Returns:
        ``"email"`` if it was sent, or ``"log"`` if it was only printed.
    """
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        if is_auth_enabled():
            raise HTTPException(status_code=503, detail="Email sending is not set up on the server.")
        logger.warning("Sign-up code for %s: %s (SMTP_HOST is not set, so no email was sent)", email, code)
        return "log"

    user = os.getenv("SMTP_USER", "").strip()
    message = EmailMessage()
    message["Subject"] = "Your CCTV Fire Vision sign-up code"
    message["From"] = os.getenv("SMTP_FROM", "").strip() or user
    message["To"] = email
    message.set_content(f"Your code is {code}. It expires in {CODE_TTL_SECONDS // 60} minutes.")
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=15) as smtp:
            smtp.starttls()
            if user:
                smtp.login(user, os.getenv("SMTP_PASSWORD", ""))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.error("Could not send a sign-up code: %s", exc)
        raise HTTPException(status_code=502, detail="Could not send the email. Try again later.") from exc
    return "email"


def create_account(email: str, password: str) -> bool:
    """Create the Firebase account for a verified address.

    Args:
        email: Address that has just passed the code check.
        password: Password chosen by the person.

    Returns:
        True if an account was created; False when no Firebase project is configured
        (demo mode, which has no accounts).
    """
    if not os.getenv("FIREBASE_PROJECT_ID", "").strip():
        if is_auth_enabled():
            raise HTTPException(status_code=503, detail="Firebase is not set up on the server.")
        return False

    from backend.api import auth

    auth._ensure_firebase_app()
    from firebase_admin import auth as fb_auth

    try:
        fb_auth.create_user(email=email, password=password, email_verified=True)
    except fb_auth.EmailAlreadyExistsError as exc:
        raise HTTPException(status_code=409, detail="This email already has an account. Sign in instead.") from exc
    except Exception as exc:  # missing service account, weak password, network
        logger.error("Could not create the Firebase account: %s", exc)
        raise HTTPException(status_code=503, detail="Could not create the account. Check the server log.") from exc
    return True


@router.post("/request-code", response_model=SignupCodeResponse)
def request_code(payload: SignupCodeRequest) -> SignupCodeResponse:
    """Send a new 6-digit code to the address, replacing any earlier one."""
    email = _clean_email(payload.email)
    _check_allowed(email)
    now = time.time()
    with _lock:
        previous = _pending.get(email)
        if previous and now - previous["sent"] < RESEND_SECONDS:
            raise HTTPException(status_code=429, detail="Wait a minute before asking for another code.")
        _sent_times[:] = [t for t in _sent_times if now - t < 3600]
        if len(_sent_times) >= MAX_SENDS_PER_HOUR:
            raise HTTPException(status_code=429, detail="Too many codes requested. Try again later.")
        _sent_times.append(now)

        code = f"{secrets.randbelow(1_000_000):06d}"
        salt = secrets.token_hex(8)
        _pending[email] = {"hash": _hash(code, salt), "salt": salt, "sent": now, "attempts": 0}

    return SignupCodeResponse(delivery=send_code(email, code), expires_in=CODE_TTL_SECONDS)


@router.post("/verify", response_model=SignupVerifyResponse)
def verify(payload: SignupVerifyRequest) -> SignupVerifyResponse:
    """Check the code and create the account. Each code works once."""
    email = _clean_email(payload.email)
    _check_allowed(email)
    with _lock:
        entry = _pending.get(email)
        if not entry or time.time() - entry["sent"] > CODE_TTL_SECONDS:
            _pending.pop(email, None)
            raise HTTPException(status_code=400, detail="The code has expired. Ask for a new one.")
        if not hmac.compare_digest(entry["hash"], _hash(payload.code.strip(), entry["salt"])):
            entry["attempts"] += 1
            if entry["attempts"] >= MAX_ATTEMPTS:
                _pending.pop(email, None)
                raise HTTPException(status_code=400, detail="Too many wrong codes. Ask for a new one.")
            raise HTTPException(status_code=400, detail="That code is not correct.")
        _pending.pop(email)

    return SignupVerifyResponse(email=email, account_created=create_account(email, payload.password))
