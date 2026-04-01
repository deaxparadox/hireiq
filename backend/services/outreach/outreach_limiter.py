"""
Outreach limiter and compliance helpers for Story 12.
"""

from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from utils.db_auth import db_auth_manager


class OutreachLimiterService:
    """Encapsulates blacklist and outreach-frequency controls."""

    def __init__(self) -> None:
        self._db = db_auth_manager

    def _available(self) -> bool:
        return self._db.is_available()

    async def get_blacklisted_company_ids(self) -> Set[str]:
        """Return globally blacklisted company IDs."""
        if not self._available():
            return set()
        try:
            result = self._db.supabase.table("company_blacklist").select("company_id").execute()
            return {str(row.get("company_id")) for row in (result.data or []) if row.get("company_id")}
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
            # TD1-2: Avoid blind exception handling; blacklist checks are best-effort.
            return set()

    async def can_send_outreach(
        self,
        user_id: str,
        company_id: str,
        contact_id: Optional[str] = None,
    ) -> Tuple[bool, Optional[str]]:
        """
        Enforce basic outreach caps:
        - max 2 per contact/day
        - max 5 per company/week
        - stop if reply received for same company/user
        """
        if not self._available():
            return True, None

        now = datetime.now(timezone.utc)
        day_ago = (now - timedelta(days=1)).isoformat()
        week_ago = (now - timedelta(days=7)).isoformat()

        try:
            if contact_id:
                by_contact = (
                    self._db.supabase.table("outreach_log")
                    .select("id")
                    .eq("user_id", user_id)
                    .eq("contact_id", contact_id)
                    .gte("created_at", day_ago)
                    .execute()
                )
                if len(by_contact.data or []) >= 2:
                    return False, "Daily contact outreach limit reached"

            by_company = (
                self._db.supabase.table("outreach_log")
                .select("id")
                .eq("user_id", user_id)
                .eq("company_id", company_id)
                .gte("created_at", week_ago)
                .execute()
            )
            if len(by_company.data or []) >= 5:
                return False, "Weekly company outreach limit reached"

            replies = (
                self._db.supabase.table("activities")
                .select("id")
                .eq("user_id", user_id)
                .eq("company_id", company_id)
                .eq("activity_type", "reply_received")
                .limit(1)
                .execute()
            )
            if replies.data:
                return False, "Reply already received for this company"
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
            # TD1-2: Avoid blind exception handling; outreach caps should degrade safely on expected transport/DB errors.
            return True, None

        return True, None

    async def log_outreach_attempt(
        self,
        user_id: str,
        company_id: str,
        contact_id: Optional[str],
        channel: str = "email",
    ) -> None:
        """Write outreach attempt for frequency controls."""
        if not self._available():
            return
        try:
            self._db.supabase.table("outreach_log").insert(
                {
                    "user_id": user_id,
                    "company_id": company_id,
                    "contact_id": contact_id,
                    "channel": channel,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            ).execute()
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
            # TD1-2: Avoid blind exception handling; logging is best-effort.
            return

