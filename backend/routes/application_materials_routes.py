import logging
from typing import Any, Dict, Literal, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from postgrest.exceptions import APIError as PostgrestAPIError
from pydantic import BaseModel, Field

from middleware.auth import get_current_user
from middleware.rate_limit import limiter
from services.engage.cover_letter_service import cover_letter_service
from services.engage.tailored_resume_service import tailored_resume_service

logger = logging.getLogger(__name__)

router = APIRouter(tags=["application-materials"])


class CoverLetterGenerateRequest(BaseModel):
    company_id: str = Field(..., description="Canonical companies.id value")
    job_id: str = Field(..., description="Canonical jobs.id value")
    tone: Literal["professional", "conversational", "formal"] = Field(
        "professional",
        description="Requested cover letter tone",
    )
    section_key: Optional[Literal["opening", "value_proposition", "achievements", "closing"]] = Field(
        None,
        description="Optional single section to regenerate",
    )
    feedback: str = Field("", description="Optional user feedback for regeneration")


class CoverLetterResponse(BaseModel):
    tone: str
    company_id: str
    job_id: str
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    matched_skills: list[str] = Field(default_factory=list)
    sections: Dict[str, str]


class TailoredResumeRequest(BaseModel):
    company_id: str = Field(..., description="Canonical companies.id value")
    job_id: str = Field(..., description="Canonical jobs.id value")


class TailoredResumeResponse(BaseModel):
    company_id: str
    job_id: str
    company_name: Optional[str] = None
    job_title: Optional[str] = None
    match_score: int
    changes: list[str] = Field(default_factory=list)
    highlighted_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    rendered_html: str
    from_cache: bool = False


@router.post("/api/application-materials/cover-letter", response_model=CoverLetterResponse)
@limiter.limit("5/minute")
async def generate_cover_letter(request: Request, body: CoverLetterGenerateRequest):
    """Generate a tailored cover letter from canonical DB records."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        result = await cover_letter_service.generate_cover_letter(
            user_id=current_user.id,
            company_id=body.company_id,
            job_id=body.job_id,
            tone=body.tone,
            section_key=body.section_key,
            feedback=body.feedback,
        )
        return CoverLetterResponse(**result)
    except HTTPException:
        raise
    except ValueError as exc:
        logger.warning("COVER_LETTER_VALIDATION: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid cover letter request") from exc
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, TypeError, KeyError) as exc:
        logger.error("COVER_LETTER_ROUTE_FAILED: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to generate cover letter") from exc


@router.post("/api/application-materials/resume", response_model=TailoredResumeResponse)
@limiter.limit("5/minute")
async def generate_tailored_resume(request: Request, body: TailoredResumeRequest):
    """Generate a role-tailored resume from canonical DB records."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        result = await tailored_resume_service.generate_tailored_resume(
            user_id=current_user.id,
            company_id=body.company_id,
            job_id=body.job_id,
        )
        return TailoredResumeResponse(**result)
    except HTTPException:
        raise
    except ValueError as exc:
        logger.warning("TAILORED_RESUME_VALIDATION: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid tailored resume request") from exc
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, TypeError, KeyError) as exc:
        logger.error("TAILORED_RESUME_ROUTE_FAILED: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to generate tailored resume") from exc
