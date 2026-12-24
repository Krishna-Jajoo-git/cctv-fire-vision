"""Firebase JWT verification for protected FastAPI HTTP and WebSocket routes."""

import os
from typing import Any, Dict, Optional, Set

from fastapi import Depends, HTTPException, Query, Request, WebSocket

_firebase_initialized = False


def is_auth_enabled() -> bool:
    """Return True unless AUTH_ENABLED explicitly switches login off (it is on by default)."""
    return os.getenv("AUTH_ENABLED", "true").strip().lower() not in ("0", "false", "no")


def allowed_emails() -> Set[str]:
    """Return the lowercased addresses in ALLOWED_EMAILS (comma-separated); empty if unset."""
    return {e.strip().lower() for e in os.getenv("ALLOWED_EMAILS", "").split(",") if e.strip()}


def admin_emails() -> Set[str]:
    """Return the lowercased addresses in ADMIN_EMAILS (comma-separated); empty if unset."""
    return {e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()}


def is_admin(claims: Dict[str, Any]) -> bool:
    """Return True if these token claims may change settings and manage cameras.

    With login off everyone is an admin. With login on the address must be listed in
    ADMIN_EMAILS and verified, so nobody is an admin while the list is empty.
    """
    if not is_auth_enabled():
        return True
    email = str(claims.get("email", "")).lower()
    return bool(claims.get("email_verified")) and email in admin_emails()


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
    # Firebase lets anyone register directly, so require an approved, verified address.
    # Empty lists therefore admit nobody.
    allowed = allowed_emails() | admin_emails()
    if not (claims.get("email_verified") and str(claims.get("email", "")).lower() in allowed):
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


def require_admin(claims: Dict[str, Any] = Depends(require_auth)) -> Dict[str, Any]:
    """FastAPI dependency allowing only admins. Returns the claims; raises 403 otherwise."""
    if not is_admin(claims):
        raise HTTPException(status_code=403, detail="Only an admin can do this")
    return claims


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
