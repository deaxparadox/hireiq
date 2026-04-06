import os
import logging
import pathlib
from typing import Any, Dict, Optional

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from dotenv import load_dotenv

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

logger = logging.getLogger(__name__)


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
            logger.warning("agents.database: no profile row found for user_id=%s", user_id[:8])
        return row
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        # TD1-2: Avoid blind exception handling; Supabase read is best-effort for voice session hydration.
        logger.exception("agents.database.get_user_profile failed for user_id=%r", user_id)
        return None