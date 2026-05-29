# backend/routes/livekit_routes.py
"""
LiveKit Token Service
Generates access tokens for LiveKit video/audio rooms.
Tokens are restricted to minimum grants and expire in 15 minutes.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, HTTPException, Depends, Request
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
    # VC-7: Budget gate — block token issuance if user has exceeded daily voice spend
    from agents.cost_tracker import check_user_daily_budget
    if not await check_user_daily_budget(current_user.id):
        raise HTTPException(
            status_code=429,
            detail="Daily voice session limit reached. Please use the chat interface or try again tomorrow.",
        )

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

        # Dispatch the Akira agent to this room so it joins when the user connects.
        # Without this, LiveKit never knows to route the session to the akira worker.
        try:
            from livekit.api import LiveKitAPI, CreateAgentDispatchRequest
            async with LiveKitAPI(
                url=settings.LIVEKIT_URL,
                api_key=settings.LIVEKIT_API_KEY,
                api_secret=settings.LIVEKIT_API_SECRET,
            ) as lk:
                await lk.agent_dispatch.create_dispatch(
                    CreateAgentDispatchRequest(
                        agent_name="akira",
                        room=room,
                    )
                )
            logger.info("livekit_token: akira dispatched to room=%s", room)
        except Exception as e:
            # Log but don't block token issuance — agent may already be in room
            logger.warning("livekit_token: akira dispatch failed room=%s: %s", room, e)

        # Log profile data that will be available to the voice agent
        try:
            from utils.db_auth import get_user_profile
            profile = await get_user_profile(identity)
            if profile:
                known = {k: profile.get(k) for k in (
                    "current_role", "target_role", "target_industry",
                    "resume_full_name", "resume_email", "working_language_pref",
                    "target_location",
                ) if profile.get(k)}
                skill_count = len(profile.get("resume_skills") or [])
                job_count = len(profile.get("resume_work_experience") or [])
                edu_count = len(profile.get("resume_education") or [])
                has_raw_cv = bool(profile.get("raw_cv_text"))
                logger.info(
                    "VOICE AGENT PROFILE: known_fields=%s | skills=%d | jobs=%d | edu=%d | has_raw_cv=%s",
                    list(known.keys()), skill_count, job_count, edu_count, has_raw_cv,
                )
                # SEC: do NOT log the values — `known` includes resume_email
                # and resume_full_name when present, both PII that would end
                # up in CloudWatch/Datadog. Field-name list alone is enough
                # operationally. Use a one-off DEBUG log locally if you need
                # to inspect the actual values.
            else:
                logger.info("VOICE AGENT PROFILE: no profile found — agent will start in NEW mode")
        except Exception as _pe:
            logger.warning("VOICE AGENT PROFILE: could not fetch profile: %s", _pe)

        return TokenResponse(token=token, identity=identity, room=room)
        
    except HTTPException:
        # Re-raise HTTP exceptions (like 401)
        raise
    except Exception as e:
        # Broadened from a narrow tuple — anything escaping (AttributeError,
        # LiveKit SDK errors, ImportError on deferred imports, etc.) was
        # surfacing as a bare FastAPI "Internal server error" with no logged
        # trace, making prod 500s impossible to triage. Log everything,
        # include the exception class in the response so the frontend can
        # surface a useful hint without exposing internals.
        logger.error(
            "Error generating LiveKit token (%s): %s",
            type(e).__name__, e, exc_info=True,
        )
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate token ({type(e).__name__}). Please try again later.",
        )


@router.post("/post-tasks", status_code=202)
async def trigger_post_voice_tasks(
    background_tasks: BackgroundTasks,
    current_user=Depends(require_auth),
):
    """
    Trigger post-voice background tasks (persona summary + LMR industry expansion)
    for the authenticated user. Runs asynchronously — returns 202 immediately.

    Audit G4: previously used FastAPI background_tasks.add_task, which is
    in-process — if the API worker restarted between the voice session
    ending and persona persistence completing, the user's session data
    was silently lost. Now enqueued into the D1 background_jobs queue so
    the work survives worker restarts (stale-running rescue covers the
    case where a worker dies mid-execution).

    Fallback: if the queue enqueue fails for any reason, we run the task
    in-process via background_tasks as before so users don't lose
    persona generation on top of a Redis/Supabase blip.
    """
    user_id = current_user.id
    from datetime import datetime, timezone
    from services.job_queue import enqueue

    try:
        # Idempotency window: one enqueue per (user, minute). The frontend
        # retries this POST on flaky network — without the key, every retry
        # would queue another full persona regen.
        idempotency_key = (
            f"voice_post_tasks:{user_id}:"
            f"{datetime.now(timezone.utc).strftime('%Y%m%d%H%M')}"
        )
        row = await enqueue(
            "run_post_voice_tasks",
            {"user_id": user_id},
            user_id=user_id,
            idempotency_key=idempotency_key,
            max_attempts=3,
        )
        if row is not None:
            logger.info(
                "POST_VOICE_TASKS_ENQUEUED user=%s job=%s",
                (user_id[:8] + "...") if user_id else "?", row.get("id"),
            )
            return {"status": "accepted", "queued": True, "job_id": row.get("id")}
        # row is None → idempotent collision OR service-role unavailable.
        # Fall back to in-process so we never silently drop the request.
        logger.warning("POST_VOICE_TASKS_ENQUEUE_NOOP user=%s — falling back in-process", user_id[:8])
    except Exception:
        logger.exception("POST_VOICE_TASKS_ENQUEUE_ERROR user=%s — falling back in-process", user_id[:8])

    from agents.post_voice_tasks import run_post_voice_tasks
    background_tasks.add_task(run_post_voice_tasks, user_id)
    logger.info("POST_VOICE_TASKS_INPROCESS user=%s", (user_id[:8] + "...") if user_id else "?")
    return {"status": "accepted", "queued": False}


@router.get("/health")
@limiter.exempt
async def health():
    """Health check endpoint"""
    return {
        "status": "ok",
        "service": "livekit-token",
        "configured": bool(settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET)
    }
