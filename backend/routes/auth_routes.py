# backend/routes/auth_routes.py
"""
SEC-4: Authentication routes for httpOnly cookie JWT storage.
Handles session creation (JWT → cookie) and deletion (logout).
"""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from typing import Optional
import logging

from middleware.auth import get_current_user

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
    - Cookie is SameSite=Lax (CSRF protection)
    """
    try:
        # Validate the JWT by attempting to extract user info
        # We temporarily set the Authorization header to validate the token
        request.headers.__dict__["_list"].append(
            (b"authorization", f"Bearer {request_body.supabase_jwt}".encode())
        )
        
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Invalid JWT token")
        
        # Set httpOnly cookie with the JWT
        # SEC-4: Cookie security settings
        response.set_cookie(
            key="session_token",
            value=request_body.supabase_jwt,
            httponly=True,  # Cannot be accessed by JavaScript
            secure=not request.url.hostname in ["localhost", "127.0.0.1"],  # HTTPS only in production
            samesite="lax",  # CSRF protection (allow top-level navigation)
            max_age=7 * 24 * 60 * 60,  # 7 days (match Supabase session duration)
            path="/",  # Available for all routes
        )
        
        logger.info(
            "SESSION_COOKIE_CREATED",
            extra={
                "user_id": current_user.id,
                "secure": not request.url.hostname in ["localhost", "127.0.0.1"],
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
    SEC-4: Logout - delete httpOnly session cookie.
    
    Frontend workflow:
    1. User clicks logout
    2. Frontend calls DELETE /auth/session
    3. Backend deletes the httpOnly cookie
    4. Frontend also clears Supabase session (client-side)
    
    Note: This only removes the cookie. Frontend should also call
    Supabase signOut() to invalidate the JWT on Supabase's side.
    """
    try:
        # Check if user is authenticated (optional - can logout even if not authenticated)
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else "anonymous"
        
        # Delete the session cookie
        response.delete_cookie(
            key="session_token",
            path="/",
            samesite="lax",
        )
        
        logger.info(
            "SESSION_COOKIE_DELETED",
            extra={"user_id": user_id}
        )
        
        return SessionResponse(
            success=True,
            message="Session cookie deleted successfully"
        )
        
    except Exception as e:
        logger.error(f"SESSION_DELETE_ERROR: {e}")
        # Don't fail - always return success for logout
        response.delete_cookie(key="session_token", path="/")
        return SessionResponse(
            success=True,
            message="Session cookie deleted"
        )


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
