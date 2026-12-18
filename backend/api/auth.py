"""Firebase JWT verification for protected FastAPI HTTP and WebSocket routes."""

import os
from typing import Any, Dict, Optional, Set

from fastapi import HTTPException, Query, Request, WebSocket

_firebase_initialized = False


def is_auth_enabled() -> bool:
    """Return True when AUTH_ENABLED is set to a truthy value in the environment."""
    return os.getenv("AUTH_ENABLED", "false").strip().lower() in (
        "1",
        "true",
        "yes",
    )


def allowed_emails() -> Set[str]:
    """Return the lowercased addresses in ALLOWED_EMAILS (comma-separated); empty if unset."""
    return {e.strip().lower() for e in os.getenv("ALLOWED_EMAILS", "").split(",") if e.strip()}


def _ensure_firebase_app() -> None:
    """Initialize the default Firebase Admin app once using environment credentials."""
    global _firebase_initialized
    if _firebase_initialized:
        return
    import firebase_admin

    if not firebase_admin._apps:
        project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip() or None
        options = {"projectId": project_id} if project_id else None
        firebase_admin.initialize_app(options=options)
    _firebase_initialized = True


def verify_firebase_token(token: str) -> Dict[str, Any]:
    """Verify a Firebase ID JWT token and return its decoded claims.

    Args:
        token: Raw Firebase ID token string.

    Returns:
        Decoded JWT claims dictionary (including ``uid`` and optional ``email``).
    """
    _ensure_firebase_app()
    from firebase_admin import auth as fb_auth

    claims = dict(fb_auth.verify_id_token(token))
    allowed = allowed_emails()
    # Firebase lets anyone register directly, so also require an approved, verified address.
    if allowed and not (claims.get("email_verified") and str(claims.get("email", "")).lower() in allowed):
        raise PermissionError("This account is not approved")
    return claims


def _extract_bearer_or_query(
    auth_header: Optional[str],
    query_token: Optional[str],
) -> Optional[str]:
    """Extract JWT from Authorization Bearer header or query parameter."""
    if auth_header:
        parts = auth_header.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    if query_token and query_token.strip():
        return query_token.strip()
    return None


def require_auth(
    request: Request,
    token: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """FastAPI dependency enforcing Firebase JWT authentication when AUTH_ENABLED=true.

    Supports both ``Authorization: Bearer <jwt>`` headers (for JSON fetches) and
    ``?token=<jwt>`` query parameters (for MJPEG ``<img>`` tags and snapshots).
    """
    if not is_auth_enabled():
        return {"uid": "dev", "auth_disabled": True}

    raw_token = _extract_bearer_or_query(request.headers.get("authorization"), token)
    if not raw_token:
        raise HTTPException(status_code=401, detail="Missing authentication token")

    try:
        return verify_firebase_token(raw_token)
    except Exception as exc:
        raise HTTPException(
            status_code=401, detail=f"Invalid or expired token: {exc}"
        ) from exc


async def verify_websocket_auth(websocket: WebSocket) -> Optional[Dict[str, Any]]:
    """Verify Firebase JWT on a WebSocket handshake; closes with 4401 if invalid."""
    if not is_auth_enabled():
        return {"uid": "dev", "auth_disabled": True}

    raw_token = _extract_bearer_or_query(
        websocket.headers.get("authorization"),
        websocket.query_params.get("token"),
    )
    if not raw_token:
        await websocket.close(code=4401, reason="Missing authentication token")
        return None

    try:
        return verify_firebase_token(raw_token)
    except Exception:
        await websocket.close(code=4401, reason="Invalid or expired token")
        return None
