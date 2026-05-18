import logging
import pathlib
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
# Client is resolved lazily at first async call since get_shared_supabase_service_role
# is now async (Phase 5 migration).
from utils.db_auth import get_shared_supabase_service_role, get_shared_supabase

_supabase_client = None
_supabase_err: Optional[str] = None


async def _get_supabase_client():
    """Lazily resolve and cache the shared Supabase client."""
    global _supabase_client, _supabase_err
    if _supabase_client is not None:
        return _supabase_client
    client, err = await get_shared_supabase_service_role()
    if client is None:
        logger.warning(
            "agents.database: service-role client unavailable (%s), falling back to anon client", err
        )
        client, err = await get_shared_supabase()
    _supabase_client = client
    _supabase_err = err
    return _supabase_client


# Backward-compatible module-level alias — callers that do
# `from agents.database import supabase_client` get None initially;
# async paths must use _get_supabase_client() instead.
supabase_client = None


# ---------------------------------------------------------------------------
# Async methods
# ---------------------------------------------------------------------------

async def get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    """
    Fetch user profile row for voice session (Sprint 3c Story 2).
    Returns None if missing id, client error, or no row.
    """
    if not user_id or not str(user_id).strip():
        return None
    client = await _get_supabase_client()
    if not client:
        logger.warning("agents.database.get_user_profile skipped (no supabase client): %s", _supabase_err)
        return None
    try:
        result = await client.table("user_profiles").select("*").eq("user_id", user_id).execute()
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


async def _sync_upsert_profile(user_id: str, data: Dict[str, Any]) -> bool:
    """Upsert profile fields for a user. Returns True on success.

    CA.9: Use an atomic upsert (PostgreSQL `ON CONFLICT (user_id) DO UPDATE`)
    instead of SELECT-then-INSERT. The previous pattern had a race where two
    concurrent voice-turn saves could both see "no row" and both insert,
    violating the `user_id UNIQUE` constraint (or duplicating fields if the
    constraint was not enforced in some environments).
    """
    if not user_id:
        return False
    client = await _get_supabase_client()
    if not client:
        return False
    try:
        payload = {"user_id": user_id, **data}
        await client.table("user_profiles").upsert(
            payload,
            on_conflict="user_id",
        ).execute()
        logger.info("agents.database: upserted profile user_id=%s fields=%s", user_id[:8], list(data.keys()))
        return True
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        logger.warning("agents.database: upsert failed user_id=%s: %s", user_id[:8], e)
        return False


# ---------------------------------------------------------------------------
# Async aliases (backward compatibility for callers using the old names)
# ---------------------------------------------------------------------------

async def async_get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    """Alias for get_user_profile — kept for backward compatibility."""
    return await get_user_profile(user_id)


async def async_upsert_profile(user_id: str, data: Dict[str, Any]) -> bool:
    """Alias for _sync_upsert_profile — kept for backward compatibility."""
    return await _sync_upsert_profile(user_id, data)