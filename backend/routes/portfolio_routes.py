# backend/routes/portfolio_routes.py

import hashlib
import json
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Request
from typing import Any, Dict, Optional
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

# SC-13: L1 in-process cache (avoids DB round-trip on repeated requests within the same server process)
# L2 is persona_summary_json in user_profiles (survives restarts)
_persona_l1_cache: Dict[str, Dict[str, Any]] = {}
_L1_CACHE_TTL_SECONDS = 300  # 5 minutes — short, DB is source of truth

_PROFILE_HASH_FIELDS = (
    "current_role", "target_role", "target_industry", "target_company_type",
    "target_location", "resume_education", "resume_work_experience",
    "resume_skills", "quantified_achievements", "professional_summary",
    "deal_breakers", "remote_preference",
    "years_experience", "experience_level", "working_language_pref",
    "min_salary_fulltime", "target_salary",
)

# Bump this when KG structure or persona generation logic changes
# to invalidate all cached personas without requiring profile edits.
_PERSONA_CACHE_VERSION = "v2"


def _profile_hash(profile_data: Dict[str, Any]) -> str:
    relevant = {k: profile_data.get(k) for k in _PROFILE_HASH_FIELDS if profile_data.get(k) is not None}
    relevant["_cache_version"] = _PERSONA_CACHE_VERSION
    blob = json.dumps(relevant, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def _l1_get(user_id: str, profile_hash: str) -> Optional[PersonaSummaryResponse]:
    """Read from L1 in-process cache. Returns None on hash mismatch."""
    entry = _persona_l1_cache.get(user_id)
    if not entry:
        return None
    if entry.get("profile_hash") != profile_hash:
        logger.info("SC-13: L1 cache hash mismatch for user=%s — invalidating", user_id[:8])
        del _persona_l1_cache[user_id]
        return None
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(entry["cached_at"])).total_seconds()
    if age > _L1_CACHE_TTL_SECONDS:
        del _persona_l1_cache[user_id]
        return None
    try:
        return PersonaSummaryResponse(**entry["response"])
    except (TypeError, ValueError, KeyError) as e:
        logger.warning("SC-13: L1 cache deserialization failed: %s", e)
        del _persona_l1_cache[user_id]
        return None


def _l1_put(user_id: str, response: PersonaSummaryResponse, profile_hash: str) -> None:
    """Write to L1 in-process cache with profile hash."""
    _persona_l1_cache[user_id] = {
        "response": response.dict(),
        "cached_at": datetime.now(timezone.utc).isoformat(),
        "profile_hash": profile_hash,
    }


async def _save_persona_to_db(user_id: str, response: PersonaSummaryResponse, profile_hash: str) -> None:
    """SC-13: Persist persona to user_profiles.persona_summary_json (L2 cache)."""
    try:
        from utils.db_auth import get_shared_supabase
        client, err = await get_shared_supabase()
        if not client:
            logger.warning("SC-13: DB unavailable, persona not persisted (%s)", err)
            return
        payload = response.dict()
        payload["_profile_hash"] = profile_hash
        await client.table("user_profiles").update(
            {"persona_summary_json": payload}
        ).eq("user_id", user_id).execute()
        logger.info("SC-13: persona persisted to DB for user=%s (hash=%s)", user_id[:8], profile_hash)
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.warning("SC-13: persona DB save failed for user=%s: %s", user_id[:8], e)


async def _load_persona_from_db(user_id: str, profile_hash: str) -> Optional[PersonaSummaryResponse]:
    """SC-13: Load persona from user_profiles.persona_summary_json (L2 cache).
    Returns None if stored hash doesn't match current profile hash."""
    try:
        from utils.db_auth import get_shared_supabase
        client, err = await get_shared_supabase()
        if not client:
            return None
        result = await (
            client.table("user_profiles")
            .select("persona_summary_json")
            .eq("user_id", user_id)
            .execute()
        )
        row = result.data[0] if result.data else None
        if not row or not row.get("persona_summary_json"):
            return None
        stored = row["persona_summary_json"]
        stored_hash = stored.pop("_profile_hash", None)
        if stored_hash != profile_hash:
            logger.info("SC-13: L2 cache hash mismatch for user=%s (stored=%s, current=%s) — invalidating", user_id[:8], stored_hash, profile_hash)
            return None
        persona = PersonaSummaryResponse(**stored)
        logger.info("SC-13: persona loaded from DB for user=%s (hash=%s)", user_id[:8], profile_hash)
        return persona
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.warning("SC-13: persona DB load failed for user=%s: %s", user_id[:8], e)
        return None


async def _get_merged_profile(request: Request, provided_data: Dict[str, Any]):
    """Merge provided profile data with database profile for authenticated users.
    Returns (profile_data, current_user).
    """
    profile_data = provided_data or {}
    current_user = get_current_user(request)

    if current_user:
        user_id = current_user.id
        logger.info("Authenticated user: %s", (user_id or "")[:8])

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
        p_hash = _profile_hash(profile_data) if user_id else None

        logger.info(
            "Persona input: target_role=%s, target_industry=%s, skills=%s, hash=%s",
            profile_data.get("target_role"), profile_data.get("target_industry"),
            str(profile_data.get("resume_skills", []))[:80], p_hash,
        )

        # SC-13: Check L1 (in-process) then L2 (DB) cache for authenticated users
        if user_id and p_hash:
            cached = _l1_get(user_id, p_hash)
            if cached:
                return cached
            cached = await _load_persona_from_db(user_id, p_hash)
            if cached:
                _l1_put(user_id, cached, p_hash)
                return cached

        # Generate fresh persona summary (Story 7: persona uses Candidate + SearchBrief only)
        logger.info("Generating new persona summary...")
        profile_for_persona = get_candidate_and_brief_from_profile(profile_data)
        result = await portfolio_service.generate_persona_summary(
            profile_data=profile_for_persona,
            user_id=user_id,
        )

        # SC-13: Persist to DB (L2) and warm L1 cache
        if user_id and p_hash:
            _l1_put(user_id, result, p_hash)
            await _save_persona_to_db(user_id, result, p_hash)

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
        raise HTTPException(status_code=500, detail="Failed to generate persona summary")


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
        p_hash = _profile_hash(profile_data) if user_id else None

        # SC-13: Clear L1 cache on forced regeneration
        if user_id and user_id in _persona_l1_cache:
            del _persona_l1_cache[user_id]
            logger.info("SC-13: L1 persona cache cleared for regeneration")

        # Force fresh generation (Story 7: Candidate + SearchBrief only)
        profile_for_persona = get_candidate_and_brief_from_profile(profile_data)
        result = await portfolio_service.generate_persona_summary(
            profile_data=profile_for_persona,
            user_id=user_id,
        )

        # SC-13: Persist to DB (L2) and warm L1 cache
        if user_id and p_hash:
            _l1_put(user_id, result, p_hash)
            await _save_persona_to_db(user_id, result, p_hash)

        return result

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; persona regeneration can fail for expected transport/state issues.
        logger.error("Persona summary regeneration failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to regenerate persona summary")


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
            "preferences": ["remote_preference", "target_industry", "target_company_type", "deal_breakers"],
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
        raise HTTPException(status_code=500, detail="Failed to preview portfolio")
