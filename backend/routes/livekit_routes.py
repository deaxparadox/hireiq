# backend/routes/livekit_routes.py
"""
LiveKit Token Service
Generates access tokens for LiveKit video/audio rooms.
Tokens are restricted to minimum grants and expire in 15 minutes.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel, Field, validator
from livekit import api

import httpx
from config.settings import settings
from middleware.auth import require_auth
from middleware.rate_limit import limiter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/livekit", tags=["livekit"])


class TokenRequest(BaseModel):
    """Request model for LiveKit token generation"""
    identity: str = Field(..., min_length=1, max_length=100, description="User identity (email or user ID)")
    room: str = Field(..., min_length=1, max_length=100, description="Room name to join")
    
    @validator('identity')
    def validate_identity(cls, v):
        """Sanitize identity to prevent injection"""
        # Remove any potentially dangerous characters
        sanitized = ''.join(c for c in v if c.isalnum() or c in ['@', '.', '-', '_'])
        if not sanitized:
            raise ValueError("Identity must contain valid characters")
        return sanitized
    
    @validator('room')
    def validate_room(cls, v):
        """Sanitize room name"""
        sanitized = ''.join(c for c in v if c.isalnum() or c in ['-', '_'])
        if not sanitized:
            raise ValueError("Room name must contain valid characters")
        return sanitized


class TokenResponse(BaseModel):
    """Response model for LiveKit token"""
    token: str
    identity: str
    room: str


def verify_livekit_config():
    """Verify LiveKit configuration is available"""
    if not settings.LIVEKIT_API_KEY or not settings.LIVEKIT_API_SECRET:
        raise HTTPException(
            status_code=500,
            detail="LiveKit configuration missing. Please set LIVEKIT_API_KEY and LIVEKIT_API_SECRET"
        )


@router.post("/token", response_model=TokenResponse)
@limiter.limit("5/minute")
async def create_token(
    req: TokenRequest,
    request: Request,
    current_user=Depends(require_auth),
    _config_check: None = Depends(verify_livekit_config)
):
    """
    Generate a LiveKit access token for joining a room.
    
    Requires authentication. Uses the authenticated user's ID as LiveKit identity
    so the voice agent can associate the session with the correct user for saving profile/assessment.
    """
    try:
        # Use authenticated user ID as identity (ignore body for security)
        identity = current_user.id
        if not identity:
            raise HTTPException(status_code=401, detail="Invalid user identity")
        room = req.room
        ttl = timedelta(minutes=15)

        token = (
            api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
            .with_identity(identity)
            .with_name(current_user.email or identity)
            .with_ttl(ttl)
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=room,
                    can_update_own_metadata=False,
                    can_publish=True,
                    can_subscribe=True,
                    can_publish_data=False,
                )
            )
            .to_jwt()
        )

        expiry_ts = datetime.now(timezone.utc) + ttl
        user_id_truncated = (identity[:8] + "...") if len(identity) > 8 else (identity or "***")
        logger.info(
            "LiveKit token issued user_id=%s room=%s expiry=%s",
            user_id_truncated,
            room,
            expiry_ts.isoformat(),
        )
        return TokenResponse(token=token, identity=identity, room=room)
        
    except HTTPException:
        # Re-raise HTTP exceptions (like 401)
        raise
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; token generation can fail for expected transport/shape issues.
        logger.error(f"Error generating LiveKit token: {e}", exc_info=True)
        # Don't expose internal error details in production
        raise HTTPException(
            status_code=500,
            detail="Failed to generate token. Please try again later."
        )


@router.get("/health")
@limiter.exempt
async def health():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": "livekit-token",
        "configured": bool(settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET)
    }
