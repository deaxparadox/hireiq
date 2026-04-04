"""
Persist extracted preferences to Supabase.

Handles deduplication — if user already has "exclude banks" preference,
don't create a duplicate when they say it again.

Created in M0b Sprint CI-1.
"""

import logging
from typing import List, Dict, Any, Optional

from utils.db_auth import db_auth_manager

logger = logging.getLogger(__name__)


async def store_preferences(
    user_id: str,
    preferences: List[Dict[str, Any]],
    session_id: Optional[str] = None,
) -> int:
    """
    Store extracted preferences. Returns count of new preferences stored.
    Skips duplicates (same user + type + value).

    Args:
        user_id: User UUID
        preferences: List of preference dicts from extract_preferences()
        session_id: Optional conversation thread_id for tracking

    Returns:
        Count of new preferences successfully stored
    """
    if not preferences:
        return 0

    sb = db_auth_manager.supabase
    if not sb:
        logger.warning("Database not available - preferences not stored")
        return 0

    stored = 0

    for pref in preferences:
        pref_type = pref.get("preference_type")
        value = pref.get("value", "").strip().lower()

        if not pref_type or not value:
            continue

        # Check for existing duplicate
        try:
            existing = sb.table("user_preferences").select("id").eq(
                "user_id", user_id
            ).eq("preference_type", pref_type).eq(
                "value", value
            ).eq("is_active", True).limit(1).execute()

            if existing.data:
                logger.debug(f"Preference already exists: {pref_type}={value}")
                continue  # Already have this preference
        except Exception as check_err:
            logger.warning(f"Failed to check existing preference: {check_err}")
            continue

        row = {
            "user_id": user_id,
            "preference_type": pref_type,
            "category": pref.get("category"),
            "value": value,
            "sentiment": pref.get("sentiment"),
            "reason": pref.get("reason"),
            "source_session_id": session_id,
            "confidence": pref.get("confidence", 0.8),
        }

        # Add company_id if it's a company reaction and we can resolve the name
        if pref_type == "company_reaction" and pref.get("company_name"):
            try:
                company = sb.table("companies").select("id").ilike(
                    "name", f"%{pref['company_name']}%"
                ).limit(1).execute()
                if company.data:
                    row["company_id"] = company.data[0]["id"]
            except Exception as company_err:
                logger.warning(f"Failed to resolve company name '{pref.get('company_name')}': {company_err}")

        try:
            sb.table("user_preferences").insert(row).execute()
            stored += 1
            logger.debug(f"Stored preference: {pref_type}={value} (confidence={row['confidence']})")
        except Exception as e:
            logger.warning(f"Failed to store preference: {e}")

    if stored:
        logger.info(f"Stored {stored} new preference(s) for user {user_id[:8]}...")
    return stored
