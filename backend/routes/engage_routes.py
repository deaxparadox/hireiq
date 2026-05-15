"""
Engage routes - Email draft generation for Connect & Engage.

Provides endpoints for generating personalized outreach emails.
HTTP layer only - business logic lives in services.

Endpoints:
- POST /api/engage/email-draft - Generate email draft for a contact
"""

import logging
from typing import Optional, List, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
import httpx

from services.engage.email_draft_service import EmailDraftService
from middleware.auth import get_current_user
from middleware.rate_limit import limiter
from models.apply_now import MatchQualityPublic
from services.search.apply_now_contract import internal_tier_from_public_match_quality

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(prefix="/engage", tags=["engage"])


# ============================================
# REQUEST/RESPONSE MODELS
# ============================================

class ContactInput(BaseModel):
    """Contact information for email draft."""
    name: str = Field(..., description="Contact's full name")
    title: Optional[str] = Field(None, description="Contact's job title")
    contact_type: str = Field(..., description="Type: hiring_manager, recruiter, peer, founder, etc.")
    email: Optional[str] = Field(None, description="Contact's email address")
    linkedin_url: Optional[str] = Field(None, description="Contact's LinkedIn URL")


class JobInput(BaseModel):
    """Job context for role/skills Apply Now emails."""
    job_id: str = Field(..., description="Job identifier")
    job_title: str = Field(..., description="Job title")
    description: Optional[str] = Field(None, description="Job description")
    role_domain: Optional[str] = Field(None, description="Role domain: Engineering, Product, Data")
    team_name: Optional[str] = Field(None, description="Team or department name")
    reports_to: Optional[str] = Field(None, description="Hiring manager name if known")


class CompanyInput(BaseModel):
    """Company information for email draft."""
    company_id: Optional[str] = Field(None, description="Company UUID")
    name: str = Field(..., description="Company name")
    domain: Optional[str] = Field(None, description="Company domain (e.g., stripe.com)")
    industry: Optional[str] = Field(None, description="Company industry")
    location: Optional[str] = Field(None, description="Company HQ location")
    signals: List[str] = Field(default_factory=list, description="Company signals for personalization")


class EmailDraftRequest(BaseModel):
    """Request body for email draft generation."""
    match_quality: MatchQualityPublic = Field(
        ...,
        description="Apply Now: role_match, skills_match, or explore (networking)",
    )
    contact: ContactInput = Field(..., description="Contact to email")
    company: CompanyInput = Field(..., description="Target company")
    job: Optional[JobInput] = Field(None, description="Job context when applying to a specific role")
    tone: Literal["direct", "warm"] = Field(default="warm", description="Email tone")


class EmailDraftMetadata(BaseModel):
    """Metadata about the generated draft."""
    match_quality: MatchQualityPublic
    tone: str
    word_count: int
    used_signals: List[str]
    fallback: bool = False


class EmailDraftResponse(BaseModel):
    """Response from email draft generation."""
    subject: str = Field(..., description="Email subject line (max 60 chars)")
    body: str = Field(..., description="Email body (70-120 words)")
    metadata: EmailDraftMetadata = Field(..., description="Generation metadata")


# ============================================
# ENDPOINTS
# ============================================

@router.post("/email-draft", response_model=EmailDraftResponse)
@limiter.limit("5/minute")
async def generate_email_draft(
    request: Request,
    body: EmailDraftRequest,
):
    """
    Generate personalized email draft for outreach.

    Creates a concise, personalized email based on:
    - Contact type and role
    - Company tier and signals
    - Job context (if available)
    - User's background

    Returns subject line (max 60 chars) and body (70-120 words).

    Rate limit: 5/minute per IP — Gemini call cost guard.
    """
    # SEC-08: Require authentication — prevents anonymous LLM token abuse
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    user_email = getattr(current_user, 'email', 'unknown')
    user_id = str(current_user.id)
    logger.info(f"EMAIL_DRAFT_REQUEST user={user_id[:8]} match_quality={body.match_quality}")

    # Load full profile from DB — JWT only carries id/email/full_name, not resume data
    from utils.db_auth import db_auth_manager  # per-function import — project pattern
    profile = {}
    try:
        profile_result = await db_auth_manager.supabase.table("user_profiles") \
            .select(
                "resume_full_name, target_role, resume_skills, resume_work_experience, "
                "current_role, quantified_achievements, recruiter_pitch"
            ) \
            .eq("user_id", user_id) \
            .single() \
            .execute()
        profile = profile_result.data or {}
    except Exception as e:  # noqa: BLE001 — profile load is best-effort; missing data falls through to the per-field defaults below so the draft endpoint still responds
        logger.warning("EMAIL_DRAFT: failed to load user profile, using fallback: %s", e)

    # Use current_role from DB column; fall back to deriving from most recent work experience
    work_exp = profile.get("resume_work_experience") or []
    current_role = profile.get("current_role") or (
        work_exp[0].get("role") or work_exp[0].get("title")
        if isinstance(work_exp, list) and work_exp and isinstance(work_exp[0], dict)
        else None
    )

    user_context = {
        "name": profile.get("resume_full_name") or getattr(current_user, 'full_name', None),
        "current_role": current_role,
        "target_role": profile.get("target_role") or None,
        "skills": profile.get("resume_skills") or [],
        "quantified_achievements": profile.get("quantified_achievements") or [],
        # Audit fix #4 — pass persona pitch through so the LLM can ground
        # the email in the user's actual elevator pitch instead of writing
        # generic networking prose. None when the user hasn't done voice.
        "recruiter_pitch": profile.get("recruiter_pitch") or None,
    }

    try:
        service = EmailDraftService()

        internal_tier = internal_tier_from_public_match_quality(body.match_quality)

        result = await service.generate_draft(
            tier=internal_tier,
            contact=body.contact.model_dump(),
            company=body.company.model_dump(),
            user=user_context,
            job=body.job.model_dump() if body.job else None,
            tone=body.tone,
        )

        # Replace [Sender first name] placeholder with actual first name.
        # The LLM never sees the real name (GDPR); substitution happens here.
        sender_first_name = (user_context.get("name") or "").split()[0] if user_context.get("name") else ""
        email_body = result["body"]
        if sender_first_name:
            email_body = email_body.replace("[Sender first name]", sender_first_name)

        meta = dict(result["metadata"])
        return EmailDraftResponse(
            subject=result["subject"],
            body=email_body,
            metadata=EmailDraftMetadata(
                match_quality=body.match_quality,
                tone=meta.get("tone", body.tone),
                word_count=meta.get("word_count", 0),
                used_signals=meta.get("used_signals", []),
                fallback=meta.get("fallback", False),
            ),
        )

    except ValueError as e:
        # Input validation errors
        logger.warning("EMAIL_DRAFT_VALIDATION_ERROR: %s", e)
        raise HTTPException(
            status_code=400,
            detail="Invalid email draft request",
        )
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; email draft should fail only on expected transport/shape errors.
        logger.exception("EMAIL_DRAFT_FAILED")
        raise HTTPException(
            status_code=500,
            detail="Failed to generate email draft. Please try again.",
        )


@router.get("/health")
async def engage_health():
    """Health check for engage service."""
    return {
        "status": "healthy",
        "service": "engage",
        "features": ["email-draft"],
    }
