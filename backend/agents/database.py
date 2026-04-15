import asyncio
import logging
import pathlib
from functools import partial
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Load .env from project root (two levels up from agents/)
_project_root = pathlib.Path(__file__).resolve().parent.parent.parent
load_dotenv(_project_root / ".env")

# TD1-4: Reuse shared Supabase client (avoid per-request AsyncClient).
# Prefer service-role key (bypasses RLS); fall back to anon key if not configured.
from utils.db_auth import get_shared_supabase_service_role, get_shared_supabase

supabase_client, _supabase_err = get_shared_supabase_service_role()
if supabase_client is None:
    logger.warning("agents.database: service-role client unavailable (%s), falling back to anon client", _supabase_err)
    supabase_client, _supabase_err = get_shared_supabase()


# ---------------------------------------------------------------------------
# Sync methods (kept for backward compatibility)
# ---------------------------------------------------------------------------

def get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Fetch user profile row for voice session (Sprint 3c Story 2).
    Returns None if missing id, client error, or no row.
    """
    if not user_id or not str(user_id).strip():
        return None
    if not supabase_client:
        logger.warning("agents.database.get_user_profile skipped (no supabase client): %s", _supabase_err)
        return None
    try:
        result = supabase_client.table("user_profiles").select("*").eq("user_id", user_id).execute()
        row = result.data[0] if result.data else None
        if row:
            skill_count = len(row.get("resume_skills") or [])
            job_count = len(row.get("resume_work_experience") or [])
            logger.info("agents.database: profile fetched user_id=%s | skills=%d | jobs=%d | current_role=%s",
                        user_id[:8], skill_count, job_count, row.get("current_role"))
        else:
            logger.info("agents.database: no profile row found for user_id=%s", user_id[:8])
        return row
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("agents.database.get_user_profile failed for user_id=%r", user_id)
        return None


def _sync_upsert_profile(user_id: str, data: Dict[str, Any]) -> bool:
    """Upsert profile fields for a user. Returns True on success.

    CA.9: Use an atomic upsert (PostgreSQL `ON CONFLICT (user_id) DO UPDATE`)
    instead of SELECT-then-INSERT. The previous pattern had a race where two
    concurrent voice-turn saves could both see "no row" and both insert,
    violating the `user_id UNIQUE` constraint (or duplicating fields if the
    constraint was not enforced in some environments).
    """
    if not user_id or not supabase_client:
        return False
    try:
        payload = {"user_id": user_id, **data}
        supabase_client.table("user_profiles").upsert(
            payload,
            on_conflict="user_id",
        ).execute()
        logger.info("agents.database: upserted profile user_id=%s fields=%s", user_id[:8], list(data.keys()))
        return True
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.warning("agents.database: upsert failed user_id=%s: %s", user_id[:8], e)
        return False


# ---------------------------------------------------------------------------
# Async wrappers (non-blocking for voice agent event loop)
# ---------------------------------------------------------------------------

async def async_get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    """Non-blocking profile fetch. Runs sync call in thread executor."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, partial(get_user_profile, user_id))


async def async_upsert_profile(user_id: str, data: Dict[str, Any]) -> bool:
    """Non-blocking profile upsert. Runs sync call in thread executor."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, partial(_sync_upsert_profile, user_id, data))