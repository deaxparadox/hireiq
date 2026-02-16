# backend/routes/livekit_routes.py
"""
LiveKit Token Service
Generates access tokens for LiveKit video/audio rooms
"""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel, Field, validator
from livekit import api

from config.settings import settings
from middleware.auth import get_current_user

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
async def create_token(
    req: TokenRequest,
    request: Request,
    _config_check: None = Depends(verify_livekit_config)
):
    """
    Generate a LiveKit access token for joining a room.
    
    Requires authentication (user must be logged in).
    The token allows the user to join the specified room with video/audio permissions.
    """
    try:
        # Get current authenticated user
        user = get_current_user(request)
        if not user:
            raise HTTPException(
                status_code=401,
                detail="Authentication required to generate LiveKit tokens"
            )
        
        # Use authenticated user's email as identity (or allow override if needed)
        # For security, we use the authenticated user's identity, not the request
        identity = user.email or user.id
        
        # Log token generation for audit
        logger.info(f"Generating LiveKit token for user {identity} to join room {req.room}")
        
        # Create access token with appropriate grants
        token = (
            api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
            .with_identity(identity)
            .with_name(user.email or identity)  # Use email as display name
            .with_grants(
                api.VideoGrants(
                    room_join=True,
                    room=req.room,
                    can_update_own_metadata=True,
                    can_publish=True,  # Allow publishing video/audio
                    can_subscribe=True,  # Allow subscribing to others
                )
            )
            .to_jwt()
        )
        
        logger.info(f"Successfully generated LiveKit token for {identity} in room {req.room}")
        
        return TokenResponse(
            token=token,
            identity=identity,
            room=req.room
        )
        
    except HTTPException:
        # Re-raise HTTP exceptions (like 401)
        raise
    except Exception as e:
        logger.error(f"Error generating LiveKit token: {e}", exc_info=True)
        # Don't expose internal error details in production
        raise HTTPException(
            status_code=500,
            detail="Failed to generate token. Please try again later."
        )


@router.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": "livekit-token",
        "configured": bool(settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET)
    }
