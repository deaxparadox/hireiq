# backend/routes/auth_routes.py
"""
SEC-4: Authentication routes for httpOnly cookie JWT storage.
Handles session creation (JWT → cookie) and deletion (logout).
"""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from typing import Any, Optional
import logging
from urllib.parse import urlparse

from middleware.auth import get_current_user, jwt_validator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


# ============================================
# REQUEST/RESPONSE MODELS
# ============================================

class CreateSessionRequest(BaseModel):
    """Request to exchange Supabase JWT for httpOnly cookie"""
    supabase_jwt: str


class SessionResponse(BaseModel):
    """Response after session creation"""
    success: bool
    message: str


def _is_local_hostname(hostname: Optional[str]) -> bool:
    return hostname in {"localhost", "127.0.0.1"}


def _get_session_cookie_settings(request: Request) -> dict[str, Any]:
    """
    Use a strict local-dev cookie, but switch to cross-site-safe cookies when the
    frontend is calling the API from a different production origin.
    """
    request_hostname = request.url.hostname
    secure = not _is_local_hostname(request_hostname)
    same_site = "lax"

    origin = request.headers.get("origin")
    if secure and origin:
        parsed_origin = urlparse(origin)
        if parsed_origin.scheme in {"http", "https"} and parsed_origin.hostname and parsed_origin.hostname != request_hostname:
            same_site = "none"

    return {
        "secure": secure,
        "samesite": same_site,
    }


# ============================================
# SEC-4: SESSION ENDPOINTS
# ============================================

@router.post("/session", response_model=SessionResponse)
async def create_session(
    request_body: CreateSessionRequest,
    response: Response,
    request: Request
):
    """
    SEC-4: Exchange Supabase JWT for httpOnly cookie.
    
    Frontend workflow:
    1. User signs in via Supabase auth
    2. Frontend gets JWT from Supabase session
    3. Frontend calls POST /auth/session with JWT
    4. Backend validates JWT and sets httpOnly cookie
    5. Frontend can now make API calls without Authorization header
    
    Security:
    - Cookie is httpOnly (not accessible to JavaScript)
    - Cookie is secure (HTTPS only in production)
    - Cookie is SameSite=Lax locally, or SameSite=None for cross-origin production frontends
    """
    try:
        # SEC-4: Validate the JWT directly without mutating request headers
        # (Don't hack Starlette's immutable headers - will break on upgrades)
        current_user = await jwt_validator.validate_token(request_body.supabase_jwt)
        if not current_user:
            raise HTTPException(status_code=401, detail="Invalid JWT token")

        cookie_settings = _get_session_cookie_settings(request)

        # Set httpOnly cookie with the JWT
        # SEC-4: Cookie security settings
        response.set_cookie(
            key="session_token",
            value=request_body.supabase_jwt,
            httponly=True,  # Cannot be accessed by JavaScript
            secure=cookie_settings["secure"],
            samesite=cookie_settings["samesite"],
            max_age=7 * 24 * 60 * 60,  # 7 days (match Supabase session duration)
            path="/",  # Available for all routes
        )
        
        logger.info(
            "SESSION_COOKIE_CREATED",
            extra={
                "user_id": current_user.id,
                "secure": cookie_settings["secure"],
                "samesite": cookie_settings["samesite"],
            }
        )
        
        return SessionResponse(
            success=True,
            message="Session cookie created successfully"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"SESSION_COOKIE_ERROR: {e}")
        raise HTTPException(status_code=500, detail="Failed to create session")


@router.delete("/session")
async def delete_session(response: Response, request: Request):
    """
    SEC-4: Logout - delete httpOnly session cookie and blacklist the JTI.

    Frontend workflow:
    1. User clicks logout
    2. Frontend calls DELETE /auth/session
    3. Backend deletes the httpOnly cookie and revokes the JTI in Redis
    4. Frontend also clears Supabase session (client-side)
    """
    try:
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else "anonymous"

        # Revoke the session so the token can't be replayed even if the cookie is stolen.
        # Supabase Auth (gotrue) issues `session_id` in its JWTs, not `jti`. We check
        # session_id first; jti is a fallback in case a non-Supabase JWT shows up here
        # (custom SSO, legacy fixtures). Blacklisting session_id revokes the entire
        # session including any refresh tokens issued under it — strictly safer than
        # per-token jti revocation.
        token = request.cookies.get("session_token")
        if not token:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header[7:]
        if token:
            try:
                import jwt as _jwt
                import time
                payload = _jwt.decode(token, options={"verify_signature": False})
                revocation_id = payload.get("session_id") or payload.get("jti")
                exp = payload.get("exp")
                if revocation_id and exp:
                    ttl = max(int(exp - time.time()), 1)
                    from utils.redis_client import blacklist_jti
                    await blacklist_jti(revocation_id, ttl)
            except Exception:
                pass  # Best-effort; never block logout on Redis failure

        cookie_settings = _get_session_cookie_settings(request)
        response.delete_cookie(
            key="session_token",
            path="/",
            secure=cookie_settings["secure"],
            samesite=cookie_settings["samesite"],
        )

        logger.info("SESSION_COOKIE_DELETED", extra={"user_id": user_id})
        return SessionResponse(success=True, message="Session cookie deleted successfully")

    except Exception as e:
        logger.error(f"SESSION_DELETE_ERROR: {e}")
        cookie_settings = _get_session_cookie_settings(request)
        response.delete_cookie(
            key="session_token",
            path="/",
            secure=cookie_settings["secure"],
            samesite=cookie_settings["samesite"],
        )
        return SessionResponse(success=True, message="Session cookie deleted")


@router.get("/session/verify")
async def verify_session(request: Request):
    """
    SEC-4: Verify that the httpOnly cookie is valid.
    
    Useful for frontend to check if user is authenticated
    without exposing the JWT to JavaScript.
    
    Returns:
    - 200 with user info if authenticated
    - 401 if not authenticated
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    return {
        "authenticated": True,
        "user_id": current_user.id,
        "email": current_user.email,
    }
