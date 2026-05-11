"""
Job digest routes.

GET  /api/digest/preferences        — read prefs (creates defaults on first call)
PATCH /api/digest/preferences       — update frequency / enabled
POST /api/digest/run                — trigger digest run for all due users (cron)
GET  /api/digest/unsubscribe        — one-click unsubscribe via signed token
"""
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from middleware.auth import require_auth
from utils.background_tasks import safe_create_task
from utils.tokens import decode_digest_token

logger = logging.getLogger(__name__)
router = APIRouter(tags=["digest"])


class DigestPrefsUpdate(BaseModel):
    frequency: Optional[str] = None
    enabled: Optional[bool] = None


# ---- Response models ---- #

class DigestPreferencesEnvelope(BaseModel):
    """Wrapper for the user's digest preferences row.

    The inner dict shape comes from the digest_preferences table and is
    documented in services/digest. extra="allow" so additive columns
    (last_sent_at, locale, etc.) don't break callers as the schema grows.
    """

    class Config:
        extra = "allow"

    preferences: Dict[str, Any] = Field(
        ..., description="Current digest preferences for the authenticated user."
    )


class DigestRunResult(BaseModel):
    """Cron summary — POST /digest/run returns the count queued."""

    queued: int = Field(
        ...,
        ge=0,
        description="Number of users whose send window had elapsed and were queued for digest delivery.",
    )


# ------------------------------------------------------------------ #
# GET /api/digest/preferences
# ------------------------------------------------------------------ #

@router.get("/digest/preferences", response_model=DigestPreferencesEnvelope)
async def get_digest_preferences(current_user=Depends(require_auth)):
    from services.digest import get_digest_service

    prefs = get_digest_service().get_or_create_preferences(current_user.id)
    return {"preferences": prefs}


# ------------------------------------------------------------------ #
# PATCH /api/digest/preferences
# ------------------------------------------------------------------ #

@router.patch("/digest/preferences", response_model=DigestPreferencesEnvelope)
async def update_digest_preferences(
    body: DigestPrefsUpdate,
    current_user=Depends(require_auth),
):
    from services.digest import get_digest_service

    try:
        updated = get_digest_service().update_preferences(
            user_id=current_user.id,
            frequency=body.frequency,
            enabled=body.enabled,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"preferences": updated}


# ------------------------------------------------------------------ #
# POST /api/digest/run  (cron — protected by X-Cron-Key header)
# ------------------------------------------------------------------ #

@router.post("/digest/run", status_code=202, response_model=DigestRunResult)
async def run_digest(
    request: Request,
    x_cron_key: Optional[str] = Header(None, alias="X-Cron-Key"),
):
    """Trigger digest generation for all users whose send window has elapsed."""
    import hmac
    from config.settings import settings

    # SEC: constant-time comparison so byte-level timing differences can't
    # leak the secret one character at a time. Network jitter likely buries
    # the signal in practice, but constant-time is the standard defense for
    # any secret comparison and costs us nothing.
    if not settings.secret_key or not hmac.compare_digest(
        (x_cron_key or "").encode("utf-8"),
        settings.secret_key.encode("utf-8"),
    ):
        raise HTTPException(status_code=403, detail="Invalid cron key")

    from services.digest import get_digest_service

    svc = get_digest_service()
    due_users = svc.get_users_due_for_digest()

    if not due_users:
        logger.info("DIGEST_RUN_NOTHING_DUE")
        return {"queued": 0}

    logger.info("DIGEST_RUN_QUEUED count=%d", len(due_users))

    async def _run_all():
        for user_id in due_users:
            try:
                await svc.generate_and_send_digest(user_id)
            except Exception as e:
                logger.error("DIGEST_RUN_USER_ERROR user_id=%s error=%s", user_id, e)

    safe_create_task(_run_all(), name="digest_run_all")
    return {"queued": len(due_users)}


# ------------------------------------------------------------------ #
# GET /api/digest/unsubscribe  (one-click, no auth required)
# ------------------------------------------------------------------ #

@router.get("/digest/unsubscribe", response_class=HTMLResponse)
async def unsubscribe_digest(token: str = Query(...)):
    user_id = decode_digest_token(token)
    if not user_id:
        raise HTTPException(status_code=400, detail="Invalid or expired unsubscribe link")

    from services.digest import get_digest_service
    try:
        get_digest_service().update_preferences(user_id=user_id, enabled=False)
        logger.info("DIGEST_UNSUBSCRIBED user_id=%s", user_id)
    except Exception as e:
        logger.error("DIGEST_UNSUBSCRIBE_ERROR user_id=%s error=%s", user_id, e)

    return HTMLResponse("""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><title>Unsubscribed</title></head>
<body style="font-family:-apple-system,sans-serif;text-align:center;padding:80px 20px;">
  <h2 style="color:#111;">You've been unsubscribed.</h2>
  <p style="color:#555;margin-top:8px;">You won't receive any more job digest emails from Trajectry.</p>
  <p style="margin-top:24px;color:#888;font-size:13px;">
    Changed your mind? You can re-enable digests any time from your
    <a href="/" style="color:#2589C9;">Trajectry settings</a>.
  </p>
</body>
</html>""")
