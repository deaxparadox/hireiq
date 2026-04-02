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

# TD1-4: Reuse shared Supabase service-role client (avoid per-request AsyncClient).
from utils.db_auth import get_shared_supabase_service_role

supabase_client, _supabase_err = get_shared_supabase_service_role()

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
        return result.data[0] if result.data else None
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        # TD1-2: Avoid blind exception handling; Supabase read is best-effort for voice session hydration.
        logger.exception("agents.database.get_user_profile failed for user_id=%r", user_id)
        return None