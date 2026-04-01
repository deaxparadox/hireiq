# backend/routes/portfolio_routes.py

import logging
import hashlib
import json
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException, Request
from typing import Dict, Any
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from models.portfolio_schemas import (
    PortfolioRequest,
    PersonaSummaryResponse,
    FIELD_DISPLAY_MAP,
)
from services.user.portfolio_service import portfolio_service
from models.profile import get_candidate_and_brief_from_profile
from utils.db_auth import get_user_profile

from middleware.auth import get_current_user
from middleware.rate_limit import limiter

logger = logging.getLogger(__name__)

# Simple in-memory cache for persona summaries
persona_cache: Dict[str, Dict[str, Any]] = {}
CACHE_EXPIRY_HOURS = 168  # 7 days


def get_cache_key(user_id: str, profile_data: Dict[str, Any]) -> str:
    """Generate cache key based on user ID and profile hash"""
    profile_json = json.dumps(profile_data, sort_keys=True)
    profile_hash = hashlib.md5(profile_json.encode()).hexdigest()[:8]
    return f"persona_{user_id}_{profile_hash}"


def get_cached_response(cache_key: str, cache_store: Dict[str, Dict[str, Any]], response_cls: type):
    """Get cached response if not expired"""
    if cache_key not in cache_store:
        return None

    cached_data = cache_store[cache_key]
    cached_at = datetime.fromisoformat(cached_data['cached_at'])
    expiry_time = cached_at + timedelta(hours=CACHE_EXPIRY_HOURS)

    if datetime.now() > expiry_time:
        logger.info("Cache expired for: %s", cache_key)
        del cache_store[cache_key]
        return None

    logger.info("Cache hit for: %s", cache_key)
    try:
        return response_cls(**cached_data['response'])
    except (TypeError, ValueError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; cached response payload may be invalid.
        logger.warning("Failed to deserialize cached response: %s", e)
        del cache_store[cache_key]
        return None


def cache_response(cache_key: str, response: Any, cache_store: Dict[str, Dict[str, Any]]) -> None:
    """Cache a response"""
    cache_store[cache_key] = {
        'response': response.dict(),
        'cached_at': datetime.now().isoformat(),
    }
    logger.info("Cached response: %s", cache_key)


async def _get_merged_profile(request: Request, provided_data: Dict[str, Any]):
    """Merge provided profile data with database profile for authenticated users.
    Returns (profile_data, current_user).
    """
    profile_data = provided_data or {}
    current_user = get_current_user(request)

    if current_user:
        user_id = current_user.id
        logger.info("Authenticated user: %s (ID: %s)", current_user.email, user_id)

        try:
            db_profile = await get_user_profile(user_id)
            if db_profile:
                # Remove metadata fields
                for field in ('id', 'user_id', 'created_at', 'updated_at', 'email'):
                    db_profile.pop(field, None)
                # Merge: database as base, request data overwrites
                profile_data = {**db_profile, **profile_data}
                logger.info("Merged profile has %d total fields", len(profile_data))
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; profile merge is best-effort.
            logger.warning("Could not fetch database profile: %s", e)
    else:
        logger.info("Anonymous portfolio request")

    return profile_data, current_user


router = APIRouter(prefix="/portfolio", tags=["portfolio"])


# ═══════════════════════════════════════════════════════════════════════════════
# Persona Summary endpoints
# ═══════════════════════════════════════════════════════════════════════════════

@router.post("/generate", response_model=PersonaSummaryResponse)
@limiter.limit("5/minute")
async def generate_portfolio(
    portfolio_request: PortfolioRequest,
    request: Request,
):
    """Generate lean persona summary — 1 LLM call, uses assessments + graph.

    This is the default endpoint for the Persona tab in ProfileModal.
    Returns PersonaSummaryResponse with persona, interview_profile,
    skill_plan, and transferable_industries blocks.
    """
    try:
        logger.info("Persona summary generation requested")

        profile_data, current_user = await _get_merged_profile(
            request, portfolio_request.profile_data
        )

        user_id = current_user.id if current_user else None

        # Check cache (authenticated users only)
        cached = None
        cache_key = None
        if current_user:
            cache_key = get_cache_key(current_user.id, profile_data)
            cached = get_cached_response(cache_key, persona_cache, PersonaSummaryResponse)

        if cached:
            return cached

        # Generate fresh persona summary (Story 7: persona uses Candidate + SearchBrief only)
        logger.info("Generating new persona summary...")
        profile_for_persona = get_candidate_and_brief_from_profile(profile_data)
        result = await portfolio_service.generate_persona_summary(
            profile_data=profile_for_persona,
            user_id=user_id,
        )

        # Cache result
        if current_user and cache_key:
            cache_response(cache_key, result, persona_cache)

        logger.info(
            "Persona summary generated: has_assessment=%s, llm_calls=%d, elapsed=%dms",
            result.metadata.has_assessment,
            result.metadata.llm_calls,
            result.metadata.generation_time_ms,
        )
        return result

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; persona generation can fail for expected transport/state issues.
        logger.error("Persona summary generation failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to generate persona summary: {e}")


@router.post("/regenerate", response_model=PersonaSummaryResponse)
@limiter.limit("5/minute")
async def regenerate_portfolio(
    portfolio_request: PortfolioRequest,
    request: Request,
):
    """Force regeneration of persona summary, bypassing cache."""
    try:
        logger.info("Persona summary regeneration requested")

        profile_data, current_user = await _get_merged_profile(
            request, portfolio_request.profile_data
        )
        user_id = current_user.id if current_user else None

        # Clear cache
        if current_user:
            cache_key = get_cache_key(current_user.id, profile_data)
            if cache_key in persona_cache:
                del persona_cache[cache_key]
                logger.info("Cleared persona cache for regeneration")

        # Force fresh generation (Story 7: Candidate + SearchBrief only)
        profile_for_persona = get_candidate_and_brief_from_profile(profile_data)
        result = await portfolio_service.generate_persona_summary(
            profile_data=profile_for_persona,
            user_id=user_id,
        )

        # Cache new result
        if current_user:
            cache_response(cache_key, result, persona_cache)

        return result

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; persona regeneration can fail for expected transport/state issues.
        logger.error("Persona summary regeneration failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to regenerate persona summary: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# Utility endpoints
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("/field-mappings")
async def get_field_mappings():
    """Get field display mappings for frontend."""
    return {
        "mappings": FIELD_DISPLAY_MAP,
        "total_fields": len(FIELD_DISPLAY_MAP),
        "categories": {
            "essential": ["current_role", "target_role", "target_industry", "target_company_type", "target_location"],
            "experience": ["resume_education", "resume_work_experience", "resume_skills", "quantified_achievements"],
            "preferences": ["remote_preference", "target_industry", "target_company_type", "career_priority", "deal_breakers"],
            "additional": ["professional_summary", "min_salary_fulltime", "target_salary", "working_language_pref"],
        },
    }


@router.get("/preview/{user_id}")
async def preview_portfolio(user_id: str, request: Request):
    """Preview a user's portfolio (requires authentication)."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        if current_user.id != user_id:
            raise HTTPException(status_code=403, detail="Cannot view other users' portfolios")

        profile = await get_user_profile(user_id)
        if not profile:
            raise HTTPException(status_code=404, detail="Profile not found")

        for field in ('id', 'user_id', 'created_at', 'updated_at', 'email'):
            profile.pop(field, None)

        # Preview uses lean persona summary (Story 7: Candidate + SearchBrief only)
        profile_for_persona = get_candidate_and_brief_from_profile(profile)
        result = await portfolio_service.generate_persona_summary(
            profile_data=profile_for_persona,
            user_id=user_id,
        )
        return result

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; portfolio preview can fail for expected transport/state issues.
        logger.error("Portfolio preview failed: %s", e)
        raise HTTPException(status_code=500, detail=f"Failed to preview portfolio: {e}")
