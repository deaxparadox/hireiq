"""
Contacts routes - Company contact suggestions for Connect & Engage.

Provides cached, intent-aware contact suggestions for saved companies.
Contacts are fetched on-demand based on company tier and stage.

Fixes Applied:
- FIX #3: Primary endpoint uses company_id (not company_name)
- FIX #4: Accepts job_id, target_role, target_function for precision
- FIX #5: Accepts user_location for external recruiter locality
- FIX #6: Returns linkedin_searches (multiple) as fallback

Endpoints:
- GET /api/companies/{company_id}/contacts - Get contacts by company UUID
- GET /api/companies/by-name/{company_name}/contacts - Fallback for LLM companies
- GET /api/contacts/linkedin-search - Generate LinkedIn Boolean search URLs
- POST /api/contacts/seed - Seed test contacts (dev only)
"""

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional, Literal
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from config.settings import settings
from middleware.auth import AuthenticatedUser, get_current_user
from middleware.rate_limit import limiter
from routes.admin_routes import require_admin
from services.contacts import ContactService, ContactsResponse, get_contact_service
from services.contacts.usage_tracker import (
    check_contact_budget,
    record_contact_lookup,
    is_provider_response,
)
from models.apply_now import MatchQualityPublic
from models.api_response import ApiResponse
from services.search.apply_now_contract import internal_tier_from_public_match_quality

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(tags=["contacts"])

# UUID validation pattern
UUID_PATTERN = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
    re.IGNORECASE
)


def validate_uuid(value: str, field_name: str = "company_id") -> str:
    """Validate that a string is a valid UUID format."""
    if not UUID_PATTERN.match(value):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {field_name}: must be a valid UUID"
        )
    return value


# Per-company in-flight lock: prevents two concurrent requests for the
# same company from both passing the cache-miss check and firing two
# simultaneous Apollo/Prospeo API calls (burning credits twice).
# After the lock is acquired, the second waiter re-checks the cache
# because the first call will have populated it.
_CONTACT_INFLIGHT: dict[str, asyncio.Lock] = {}


def _get_contact_lock(company_id: str) -> asyncio.Lock:
    if company_id not in _CONTACT_INFLIGHT:
        _CONTACT_INFLIGHT[company_id] = asyncio.Lock()
    return _CONTACT_INFLIGHT[company_id]


# ============================================
# REQUEST/RESPONSE MODELS
# ============================================

class ContactResponse(BaseModel):
    """Single contact in API response."""
    id: str
    full_name: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    current_title: Optional[str] = None
    headline: Optional[str] = None
    linkedin_url: Optional[str] = None
    contact_type: str
    contact_type_label: str = Field(..., description="Human-readable contact type")
    relevance_reason: Optional[str] = None
    why_them: Optional[str] = Field(None, description="UX label explaining relevance")
    seniority: Optional[str] = None
    signal_badge: Optional[str] = Field(None, description="Phase 2: Badge from job signal extraction")


class LinkedInSearchResponse(BaseModel):
    """LinkedIn Boolean search for fallback."""
    contact_type: str
    label: str
    query: str
    url: str


class ContactsListResponse(BaseModel):
    """Response for GET /contacts endpoint."""
    company_name: str
    company_id: Optional[str] = None  # FIX #3
    contacts: List[ContactResponse]
    source: Literal["cache", "live", "fallback"]  # masked: never expose provider names externally
    cached_at: Optional[str] = None
    expires_at: Optional[str] = None
    linkedin_searches: Optional[List[LinkedInSearchResponse]] = None  # FIX #6: Multiple searches
    fallback_reason: Optional[str] = None
    waterfall_tried: Optional[List[str]] = None  # FIX #6: Track which sources were tried


class SeedContactRequest(BaseModel):
    """Request to seed test contacts."""
    company_name: str
    company_id: Optional[str] = None
    match_quality: MatchQualityPublic
    contacts: List[Dict[str, Any]]


# ============================================
# HELPER FUNCTIONS
# ============================================

def _convert_to_api_response(
    response: ContactsResponse,
    service: ContactService,
) -> ContactsListResponse:
    """
    Convert internal ContactsResponse to API ContactsListResponse.

    Extracts the repeated conversion logic from endpoints to reduce duplication.

    Args:
        response: Internal service response
        service: ContactService for label lookup

    Returns:
        ContactsListResponse suitable for API return
    """
    # Convert contacts to API response format
    contacts_response = [
        ContactResponse(
            id=contact.id,
            full_name=contact.full_name,
            first_name=contact.first_name,
            last_name=contact.last_name,
            current_title=contact.current_title,
            headline=contact.headline,
            linkedin_url=contact.linkedin_url,
            contact_type=contact.contact_type,
            contact_type_label=service.get_contact_type_label(contact.contact_type),
            relevance_reason=contact.relevance_reason,
            why_them=contact.why_them,
            seniority=contact.seniority,
            signal_badge=contact.signal_badge,  # Phase 2
        )
        for contact in response.contacts
    ]

    # Convert LinkedIn searches to response model
    linkedin_searches = None
    if response.linkedin_searches:
        linkedin_searches = [
            LinkedInSearchResponse(**s) for s in response.linkedin_searches
        ]

    # Map internal provider names to generic public values so the API
    # never exposes which data vendor was used.
    _SOURCE_PUBLIC_MAP = {
        "cache": "cache",
        "apollo": "live",
        "prospeo": "live",
        "linkedin_fallback": "fallback",
    }
    public_source = _SOURCE_PUBLIC_MAP.get(response.source, "live")

    return ContactsListResponse(
        company_name=response.company_name,
        company_id=response.company_id,
        contacts=contacts_response,
        source=public_source,
        cached_at=response.cached_at,
        expires_at=response.expires_at,
        linkedin_searches=linkedin_searches,
        fallback_reason=response.fallback_reason,
        waterfall_tried=None,  # never expose internal provider waterfall to clients
    )


# ============================================
# ENDPOINTS - FIX #3: company_id as primary lookup
# ============================================

@router.get("/companies/{company_id}/contacts", response_model=ApiResponse[ContactsListResponse])
@limiter.limit("10/minute")  # SEC-9: Apollo/Prospeo have API credit limits
async def get_company_contacts(
    request: Request,  # SEC-9: Required for rate limiter
    company_id: str,
    match_quality: MatchQualityPublic = Query(
        ...,
        description="Apply Now: role_match, skills_match, or explore (networking)",
    ),
    job_id: Optional[str] = Query(None, description="Related job ID for role_match precision (FIX #4)"),
    target_role: Optional[str] = Query(None, description="User's target role (FIX #4)"),
    target_function: Optional[str] = Query(None, description="Target department: Engineering, Product, Data (FIX #4)"),
    user_location: Optional[str] = Query(None, description="User's location for external recruiter locality (FIX #5)"),
    company_name: Optional[str] = Query(None, description="Company name for display"),
    company_domain: Optional[str] = Query(None, description="Company domain for Apollo search"),
    industry: Optional[str] = Query(None, description="Industry for external recruiter search"),
    employee_count: Optional[int] = Query(None, description="Employee count for startup detection (explore)"),
    is_startup: Optional[bool] = Query(None, description="Override: explicitly mark as startup (explore)"),
    # Phase 2: Job signal extraction
    job_title: Optional[str] = Query(None, description="Job title for signal extraction (Phase 2)"),
    job_description: Optional[str] = Query(None, description="Job description for signal extraction (Phase 2)"),
):
    """
    Get contact suggestions for a company by UUID.

    Contact mix depends on match_quality (no Tier letters in the API):
    - role_match: recruiters + hiring manager
    - skills_match: recruiter + peer
    - explore: founder/dept head + external recruiter (pass employee_count / is_startup when relevant)
    """
    # Validate company_id is a valid UUID
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    validate_uuid(company_id, "company_id")

    # Validate job_id if provided
    if job_id:
        validate_uuid(job_id, "job_id")

    # Audit #46: per-user daily contact-lookup budget. Counts only
    # credit-burning provider responses (Apollo/Prospeo); cache hits
    # don't increment so reload-the-card UX isn't penalized.
    budget = await check_contact_budget(current_user.id)
    if not budget.allowed:
        logger.warning(
            "CONTACT_BUDGET_EXCEEDED user=%s used=%d cap=%d",
            current_user.id[:8], budget.used, budget.cap,
        )
        raise HTTPException(
            status_code=429,
            detail=(
                f"Daily contact-lookup limit reached ({budget.used}/{budget.cap}). "
                f"Resets at midnight UTC."
            ),
        )

    internal_tier = internal_tier_from_public_match_quality(match_quality)

    logger.info(
        f"CONTACTS_REQUEST company_id={company_id} match_quality={match_quality} "
        f"job_id={job_id} target_role={target_role}"
    )

    if match_quality == "role_match" and not job_id and not target_role:
        logger.warning(
            "role_match request without job context - hiring manager precision may be reduced"
        )

    try:
        service = get_contact_service()

        # Build company_data for startup detection (explore / internal C)
        company_data = None
        if match_quality == "explore":
            company_data = {}
            if is_startup is not None:
                # Explicit override takes precedence
                company_data["company_type"] = "startup" if is_startup else "established"
            if employee_count is not None:
                company_data["employee_count"] = employee_count
            # Warn if Tier C but no startup info provided
            if not company_data:
                logger.warning(
                    f"Tier C request without startup info - defaulting to established. "
                    f"company_id={company_id}. Pass employee_count or is_startup for accuracy."
                )
                company_data = None

        # Phase 2: Extract job signals if job description is provided
        job_signals = None
        if job_description and job_id:
            try:
                from services.contacts import get_job_signal_extractor

                extractor = get_job_signal_extractor()
                job_signals = await extractor.extract_signals(
                    job_id=job_id,
                    job_description=job_description,
                    job_title=job_title,
                )
                logger.info(
                    f"CONTACTS_SIGNALS_EXTRACTED company_id={company_id} job_id={job_id} "
                    f"has_any={job_signals.has_any_signal} "
                    f"has_manager={job_signals.has_hiring_manager} "
                    f"team={job_signals.team_name}"
                )
            except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Signal extraction failures never block contact fetching.
                # Signal extraction failures never block contact fetching
                logger.warning(f"CONTACTS_SIGNAL_EXTRACTION_ERROR job_id={job_id}: {e}")

        async with _get_contact_lock(company_id):
            response = await service.get_contacts_for_company(
                company_name=company_name or "Unknown Company",
                tier=internal_tier,
                company_id=company_id,
                company_domain=company_domain,
                company_data=company_data,  # Pass startup detection data
                target_role=target_role,
                target_function=target_function,
                user_location=user_location,
                industry=industry,
                job_signals=job_signals,  # Phase 2: Pass extracted signals
            )

        # Audit #46: increment the daily counter only for credit-burning
        # responses. Source values: cache | apollo | prospeo |
        # linkedin_fallback — only apollo/prospeo cost money.
        if is_provider_response(getattr(response, "source", None)):
            await record_contact_lookup(current_user.id, company_id)

        # TD1-7: Wrap list-style endpoint response.
        return ApiResponse(data=_convert_to_api_response(response, service))

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.exception("Error fetching contacts for company_id=%s", company_id)
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch contacts",
        )


@router.get("/companies/by-name/{company_name}/contacts", response_model=ApiResponse[ContactsListResponse])
async def get_llm_company_contacts(
    request: Request,
    company_name: str,
    match_quality: MatchQualityPublic = Query(
        "explore",
        description="Default explore for LLM-sourced companies",
    ),
    user_location: Optional[str] = Query(None, description="User's location for external recruiter locality (FIX #5)"),
    target_role: Optional[str] = Query(None, description="User's target role"),
    target_function: Optional[str] = Query(None, description="Target department"),
    industry: Optional[str] = Query(None, description="Industry for external recruiter search"),
    is_startup: Optional[bool] = Query(None, description="Is the company a startup (explore)"),
    # Phase 2: Job signal extraction
    job_id: Optional[str] = Query(None, description="Job ID for signal extraction (Phase 2)"),
    job_title: Optional[str] = Query(None, description="Job title for signal extraction (Phase 2)"),
    job_description: Optional[str] = Query(None, description="Job description for signal extraction (Phase 2)"),
):
    """
    Get contact suggestions for an LLM-generated company (no company_id).

    Default match_quality is explore. Pass is_startup for startup vs established contact mix.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    # Audit #46: per-user daily contact-lookup budget. See sibling
    # endpoint above for the rationale; the cap and counting rules are
    # the same regardless of whether the company has a UUID.
    budget = await check_contact_budget(current_user.id)
    if not budget.allowed:
        logger.warning(
            "CONTACT_BUDGET_EXCEEDED user=%s used=%d cap=%d (by-name path)",
            current_user.id[:8], budget.used, budget.cap,
        )
        raise HTTPException(
            status_code=429,
            detail=(
                f"Daily contact-lookup limit reached ({budget.used}/{budget.cap}). "
                f"Resets at midnight UTC."
            ),
        )

    internal_tier = internal_tier_from_public_match_quality(match_quality)

    logger.info(
        f"CONTACTS_REQUEST_LLM_COMPANY company_name={company_name} "
        f"match_quality={match_quality} is_startup={is_startup}"
    )

    try:
        service = get_contact_service()

        company_data = None
        if match_quality == "explore" and is_startup is not None:
            company_data = {"company_type": "startup" if is_startup else "established"}

        # Phase 2: Extract job signals if job description is provided
        job_signals = None
        if job_description and job_id:
            try:
                from services.contacts import get_job_signal_extractor

                extractor = get_job_signal_extractor()
                job_signals = await extractor.extract_signals(
                    job_id=job_id,
                    job_description=job_description,
                    job_title=job_title,
                )
                logger.info(
                    f"CONTACTS_SIGNALS_EXTRACTED_LLM company={company_name} job_id={job_id} "
                    f"has_any={job_signals.has_any_signal}"
                )
            except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Signal extraction failures never block contact fetching.
                logger.warning(f"CONTACTS_SIGNAL_EXTRACTION_ERROR job_id={job_id}: {e}")

        response = await service.get_contacts_for_company(
            company_name=company_name,
            tier=internal_tier,
            company_id=None,  # No company_id for LLM companies
            company_data=company_data,
            target_role=target_role,
            target_function=target_function,
            user_location=user_location,
            industry=industry,
            job_signals=job_signals,  # Phase 2
        )

        # Audit #46: cache hits + linkedin_fallback don't burn credits,
        # so only credit-burning provider responses increment the cap.
        if is_provider_response(getattr(response, "source", None)):
            await record_contact_lookup(current_user.id, company_name)

        # TD1-7: Wrap list-style endpoint response.
        return ApiResponse(data=_convert_to_api_response(response, service))

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.exception("Error fetching contacts for LLM company %s", company_name)
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch contacts",
        )


@router.post("/contacts/seed")
async def seed_contacts(
    seed_request: SeedContactRequest,
    _admin: AuthenticatedUser = Depends(require_admin),
):
    """
    Seed test contacts for a company (admin + debug mode only).

    Writes arbitrary contact rows to company_contacts; without admin auth a
    leaked DEBUG=true would let any authenticated user inject contact data.

    Args:
        seed_request: Company info and contacts to seed

    Returns:
        Count of contacts stored
    """
    if not settings.debug:
        raise HTTPException(
            status_code=403,
            detail="Contact seeding is only available in debug mode",
        )

    try:
        service = get_contact_service()

        stored = await service.store_contacts(
            company_name=seed_request.company_name,
            company_id=seed_request.company_id,
            contacts=seed_request.contacts,
            tier=internal_tier_from_public_match_quality(seed_request.match_quality),
            source_provider="manual",
        )

        return {
            "success": True,
            "company_name": seed_request.company_name,
            "contacts_stored": stored,
        }

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.exception("Error seeding contacts")
        raise HTTPException(
            status_code=500,
            detail="Failed to seed contacts",
        )


@router.get("/contacts/linkedin-search")
async def get_linkedin_search_urls(
    request: Request,
    company_name: str = Query(..., description="Company name"),
    match_quality: MatchQualityPublic = Query(
        ...,
        description="Apply Now: role_match, skills_match, or explore",
    ),
    is_startup: bool = Query(False, description="Is the company a startup (explore)"),
    target_role: Optional[str] = Query(None, description="User's target role (FIX #4)"),
    target_function: Optional[str] = Query(None, description="Target department (FIX #4)"),
    user_location: Optional[str] = Query(None, description="User's location (FIX #5)"),
    industry: Optional[str] = Query(None, description="Industry for external recruiter"),
):
    """
    Generate LinkedIn Boolean search URLs for a company.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    from services.contacts import get_linkedin_fallback

    fallback = get_linkedin_fallback()
    internal_tier = internal_tier_from_public_match_quality(match_quality)

    searches = fallback.get_searches_for_tier(
        tier=internal_tier,
        company_name=company_name,
        is_startup=is_startup,
        target_role=target_role,
        target_function=target_function,
        user_location=user_location,
        industry=industry,
    )

    return {
        "company_name": company_name,
        "match_quality": match_quality,
        "linkedin_searches": [
            {
                "contact_type": s.contact_type,
                "label": s.label,
                "query": s.query,
                "url": s.url,
            }
            for s in searches
        ],
    }
