"""
Post-voice background tasks.

Runs after the voice session ends to generate persona artifacts that are
useful for the matches experience without blocking the realtime flow.
"""

import logging
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)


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


async def _persist_persona_summary(user_id: str, persona_payload: Dict[str, Any]) -> None:
    from utils.db_auth import get_shared_supabase_service_role

    client, err = get_shared_supabase_service_role()
    if not client:
        raise RuntimeError(f"service-role supabase unavailable: {err}")

    client.table("user_profiles").update(
        {"persona_summary_json": persona_payload}
    ).eq("user_id", user_id).execute()


async def _generate_lmr(user_id: str, profile: Dict[str, Any]):
    from services.intelligence.labor_market_research_service import generate_and_persist_lmr

    return await generate_and_persist_lmr(user_id, profile)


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

        try:
            persona = await _generate_persona_summary(profile, user_id)
            await _persist_persona_summary(user_id, _model_to_dict(persona))
            logger.info("POST_VOICE_TASKS: persona persisted for user=%s", user_id[:8])
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.warning("POST_VOICE_TASKS: persona generation failed for user=%s: %s", user_id[:8], e)

        try:
            await _generate_lmr(user_id, profile)
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.warning("POST_VOICE_TASKS: LMR generation failed for user=%s: %s", user_id[:8], e)

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.warning("POST_VOICE_TASKS: setup failed for user=%s: %s", user_id[:8], e)
