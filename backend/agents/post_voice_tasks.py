"""
Post-voice background tasks.

Runs after the voice session ends to generate persona artifacts that are
useful for the matches experience without blocking the realtime flow.
"""

import asyncio
import hashlib
import json
import logging
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)

# Must stay in sync with portfolio_routes._PROFILE_HASH_FIELDS so the portfolio
# page recognises the L2 cache entry written here without regenerating.
_PROFILE_HASH_FIELDS = (
    "current_role", "target_role", "target_industry", "target_company_type",
    "target_location", "resume_education", "resume_work_experience",
    "resume_skills", "quantified_achievements", "professional_summary",
    "deal_breakers", "remote_preference",
    "years_experience", "experience_level", "working_language_pref",
    "min_salary_fulltime", "target_salary",
)


_PERSONA_CACHE_VERSION = "v2"


def _profile_hash(profile: Dict[str, Any]) -> str:
    relevant = {k: profile.get(k) for k in _PROFILE_HASH_FIELDS if profile.get(k) is not None}
    relevant["_cache_version"] = _PERSONA_CACHE_VERSION
    blob = json.dumps(relevant, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, list):
        return len(value) > 0
    if isinstance(value, str):
        return bool(value.strip())
    return True


def can_generate_persona(profile: Dict[str, Any]) -> bool:
    """Minimum gate for post-voice persona generation."""
    return _has_value(profile.get("target_role")) and _has_value(profile.get("resume_skills"))


async def _load_latest_profile(user_id: str) -> Optional[Dict[str, Any]]:
    from utils.db_auth import get_user_profile

    return await get_user_profile(user_id)


async def _generate_persona_summary(profile: Dict[str, Any], user_id: str):
    from models.profile import get_candidate_and_brief_from_profile
    from services.user.portfolio_service import portfolio_service

    profile_for_persona = get_candidate_and_brief_from_profile(profile)
    return await portfolio_service.generate_persona_summary(
        profile_data=profile_for_persona,
        user_id=user_id,
    )


async def _persist_persona_summary(
    user_id: str, persona_payload: Dict[str, Any], profile_hash: Optional[str] = None
) -> None:
    from utils.db_auth import get_shared_supabase_service_role

    client, err = await get_shared_supabase_service_role()
    if not client:
        raise RuntimeError(f"service-role supabase unavailable: {err}")

    payload = {**persona_payload, "_profile_hash": profile_hash} if profile_hash else persona_payload
    await client.table("user_profiles").update(
        {"persona_summary_json": payload}
    ).eq("user_id", user_id).execute()


async def _generate_lmr(user_id: str, profile: Dict[str, Any]):
    """Compute and cache labor-market-relevant industries for the user.

    Uses hiring_signals_service to rank candidate industries by real hiring
    activity, then caches the top industries in user_profiles.cached_lmr_industries
    so the search normalizer can expand industry search without a live KG call.
    """
    role = profile.get("target_role") or profile.get("current_role")
    skills = profile.get("resume_skills") or []
    if not role and not skills:
        logger.info("POST_VOICE_TASKS: LMR skipped (no role/skills) user=%s", user_id[:8])
        return

    try:
        from services.user.portfolio_service import portfolio_service
        from services.hiring_signals_service import get_hiring_signals_service

        # Step 1: Get candidate industries from KG ontology
        ti = await portfolio_service._build_transferable_industries(profile)
        if not ti or not getattr(ti, "primary", None):
            logger.info("POST_VOICE_TASKS: LMR: no transferable industries for user=%s", user_id[:8])
            return

        candidate_industries = [
            fit.industry for fit in ti.primary[:10]
            if getattr(fit, "industry", None)
        ]
        if not candidate_industries:
            return

        # Step 2: Score each candidate industry by real hiring activity
        hs_service = await get_hiring_signals_service()
        if hs_service and role:
            scored: list = []
            for ind in candidate_industries:
                try:
                    demand = await hs_service.compute_industry_demand(str(role), str(ind))
                    scored.append((ind, demand.avg_activity_score))
                except Exception as _ie:
                    logger.debug("POST_VOICE_TASKS: LMR: demand failed for %s: %s", ind, _ie)
                    scored.append((ind, 0.0))
            # Sort by hiring activity descending; keep industries with any activity
            scored.sort(key=lambda x: x[1], reverse=True)
            industries = [ind for ind, score in scored if score > 0][:5]
            # Fallback: if no industry has activity, use top KG candidates
            if not industries:
                industries = candidate_industries[:5]
        else:
            industries = candidate_industries[:5]

        from utils.db_auth import get_shared_supabase_service_role

        client, err = await get_shared_supabase_service_role()
        if not client:
            logger.warning("POST_VOICE_TASKS: LMR: supabase unavailable: %s", err)
            return

        await client.table("user_profiles").update(
            {"cached_lmr_industries": industries}
        ).eq("user_id", user_id).execute()

        logger.info(
            "POST_VOICE_TASKS: LMR cached %d industries for user=%s: %s",
            len(industries), user_id[:8], industries,
        )
    except (ImportError, AttributeError, TypeError, ValueError, RuntimeError) as e:
        logger.warning("POST_VOICE_TASKS: LMR failed for user=%s: %s", user_id[:8], e)


def _model_to_dict(model: Any) -> Dict[str, Any]:
    if hasattr(model, "model_dump"):
        return model.model_dump()
    if hasattr(model, "dict"):
        return model.dict()
    return dict(model)


async def run_post_voice_tasks(user_id: str) -> None:
    """
    Generate and persist persona artifacts after the voice session completes.

    This is intentionally best-effort and non-blocking.
    """
    try:
        profile = await _load_latest_profile(user_id)
        if not profile:
            logger.info("POST_VOICE_TASKS: no profile found for user=%s", user_id[:8])
            return

        if not can_generate_persona(profile):
            logger.info(
                "POST_VOICE_TASKS: skipping persona generation for user=%s (minimum profile incomplete)",
                user_id[:8],
            )
            return

        p_hash = _profile_hash(profile)

        async def _persona_task() -> None:
            try:
                persona = await _generate_persona_summary(profile, user_id)
                await _persist_persona_summary(user_id, _model_to_dict(persona), profile_hash=p_hash)
                logger.info("POST_VOICE_TASKS: persona persisted for user=%s (hash=%s)", user_id[:8], p_hash)
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                logger.warning("POST_VOICE_TASKS: persona generation failed for user=%s: %s", user_id[:8], e)

        async def _lmr_task() -> None:
            try:
                await _generate_lmr(user_id, profile)
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                logger.warning("POST_VOICE_TASKS: LMR generation failed for user=%s: %s", user_id[:8], e)

        async def _referral_task() -> None:
            try:
                from services.referral import get_referral_service
                await get_referral_service().ensure_code(user_id)
            except Exception as e:
                logger.warning("POST_VOICE_TASKS: referral code generation failed for user=%s: %s", user_id[:8], e)

        await asyncio.gather(_persona_task(), _lmr_task(), _referral_task())

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.warning("POST_VOICE_TASKS: setup failed for user=%s: %s", user_id[:8], e)
