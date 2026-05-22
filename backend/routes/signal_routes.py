"""HS-2: Hiring signals + intent grade API endpoints."""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from middleware.auth import get_current_user
from models.api_response import ApiResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["signals"])


# ── Response Models ──────────────────────────────────────────────

class HiringSignalsResponse(BaseModel):
    company_id: str
    active_job_count: int = 0
    jobs_posted_30d: int = 0
    hiring_velocity: float = 0
    hiring_intensity: float = 0
    freshness_ratio: float = 0
    fill_rate: float = 0
    role_diversity: int = 0
    category_spread: int = 0
    hiring_activity_score: float = 0
    seniority_distribution: Dict[str, Any] = Field(default_factory=dict)


class IntentGradeResponse(BaseModel):
    company_id: str
    intent_grade: str = Field(..., description="A-F hiring intent grade")
    intent_score: int = Field(..., description="0-100 intent score (capped at 90 in Phase 1)")
    intent_signals: List[str] = Field(default_factory=list, description="Human-readable signal descriptions")
    activity_score: float = 0
    hiring_velocity: float = 0
    hiring_intensity: float = 0
    freshness_ratio: float = 0


# ── Endpoints ────────────────────────────────────────────────────

@router.get("/signals/company/{company_id}", response_model=ApiResponse[HiringSignalsResponse])
async def get_company_signals(company_id: str, request: Request):
    """Get raw hiring signals for a company."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    from services.hiring_signals_service import get_hiring_signals_service

    hs_service = await get_hiring_signals_service()
    if not hs_service:
        raise HTTPException(status_code=503, detail="Hiring signals service unavailable")

    try:
        results = await hs_service.compute_batch([company_id])
        signals = results.get(company_id)
        if not signals:
            return {"data": HiringSignalsResponse(company_id=company_id)}

        data = signals.to_dict()
        return {"data": HiringSignalsResponse(**data)}
    except Exception as e:
        logger.error("Failed to compute signals for %s: %s", company_id, e)
        raise HTTPException(status_code=500, detail="Failed to compute hiring signals")


@router.get("/signals/company/{company_id}/intent", response_model=ApiResponse[IntentGradeResponse])
async def get_company_intent(company_id: str, request: Request):
    """Get A-F intent grade + score for a company."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    from services.hiring_signals_service import get_hiring_signals_service
    from services.signals.intent_scorer import score_company_intent

    hs_service = await get_hiring_signals_service()
    if not hs_service:
        return {"data": IntentGradeResponse(
            company_id=company_id, intent_grade="F", intent_score=0,
        )}

    try:
        results = await hs_service.compute_batch([company_id])
        signals = results.get(company_id)
        signals_dict = signals.to_dict() if signals else None

        intent = score_company_intent({}, signals_dict)

        return {"data": IntentGradeResponse(
            company_id=company_id,
            intent_grade=intent["intent_grade"],
            intent_score=intent["intent_score"],
            intent_signals=intent["intent_signals"],
            activity_score=signals_dict.get("hiring_activity_score", 0) if signals_dict else 0,
            hiring_velocity=signals_dict.get("hiring_velocity", 0) if signals_dict else 0,
            hiring_intensity=signals_dict.get("hiring_intensity", 0) if signals_dict else 0,
            freshness_ratio=signals_dict.get("freshness_ratio", 0) if signals_dict else 0,
        )}
    except Exception as e:
        logger.error("Failed to compute intent for %s: %s", company_id, e)
        raise HTTPException(status_code=500, detail="Failed to compute intent grade")
