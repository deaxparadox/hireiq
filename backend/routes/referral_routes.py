"""
Referral routes.

GET  /api/referral/click?code=XXXX  — log click, redirect to landing page
POST /api/referral/convert          — mark referral converted after signup
GET  /api/referral/stats            — return user's click/conversion counts
"""
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from middleware.auth import require_auth

logger = logging.getLogger(__name__)
router = APIRouter(tags=["referral"])


class ConvertRequest(BaseModel):
    code: str


class ConvertResult(BaseModel):
    converted: bool


class ReferralStats(BaseModel):
    """Inner shape comes from services/referral.get_stats(); kept extra-
    permissive so additive analytics columns don't break callers."""

    class Config:
        extra = "allow"

    clicks: int = 0
    conversions: int = 0
    code: Optional[str] = None


# ------------------------------------------------------------------ #
# GET /api/referral/click  (no auth — public redirect)
# ------------------------------------------------------------------ #

@router.get("/referral/click")
async def referral_click(
    code: str = Query(..., min_length=1, max_length=8),
    request: Request = None,
):
    """Log a referral link click and redirect to the landing page."""
    from services.referral import get_referral_service
    from config.settings import settings

    svc = get_referral_service()

    if not await svc.code_exists(code):
        # Redirect anyway — don't leak code validity
        return RedirectResponse(url=settings.frontend_url, status_code=302)

    ip = request.client.host if request and request.client else None
    await svc.log_click(code, ip)
    logger.info("REFERRAL_CLICK code=%s", code)

    landing_url = f"{settings.frontend_url.rstrip('/')}?ref={code}"
    return RedirectResponse(url=landing_url, status_code=302)


# ------------------------------------------------------------------ #
# POST /api/referral/convert  (requires auth — called after signup)
# ------------------------------------------------------------------ #

@router.post("/referral/convert", status_code=200, response_model=ConvertResult)
async def convert_referral(
    body: ConvertRequest,
    current_user=Depends(require_auth),
):
    """Mark the referral as converted for the newly signed-up user."""
    from services.referral import get_referral_service

    svc = get_referral_service()
    if not await svc.code_exists(body.code):
        raise HTTPException(status_code=404, detail="Referral code not found")

    success = await svc.convert(code=body.code, referred_user_id=current_user.id)
    return {"converted": success}


# ------------------------------------------------------------------ #
# GET /api/referral/stats  (requires auth)
# ------------------------------------------------------------------ #

@router.get("/referral/stats", response_model=ReferralStats)
async def referral_stats(current_user=Depends(require_auth)):
    from services.referral import get_referral_service

    stats = await get_referral_service().get_stats(current_user.id)
    return stats
