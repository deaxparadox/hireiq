"""
Outreach limiter and compliance helpers for Story 12.
"""

from datetime import datetime, timedelta, timezone
import logging
from typing import Dict, List, Optional, Set, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from models.tracking import ActivityType
from utils.db_auth import db_auth_manager, get_shared_supabase_service_role

logger = logging.getLogger(__name__)


class OutreachLimiterService:
    """Encapsulates blacklist and outreach-frequency controls."""

    def __init__(self) -> None:
        self._db = db_auth_manager

    def _available(self) -> bool:
        return self._db.is_available()

    async def _service_client(self):
        client, _ = await get_shared_supabase_service_role()
        return client

    async def get_blacklisted_company_ids(self) -> Set[str]:
        """Return globally blacklisted company IDs."""
        service_client = await self._service_client()
        if not self._available() or service_client is None:
            raise RuntimeError("Blacklist check unavailable")
        try:
            result = await service_client.table("company_blacklist").select("company_id").execute()
            return {str(row.get("company_id")) for row in (result.data or []) if row.get("company_id")}
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.warning("BLACKLIST_CHECK_UNAVAILABLE: %s", e)
            raise RuntimeError("Blacklist check unavailable") from e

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
        service_client = await self._service_client()
        if not self._available() or service_client is None:
            return False, "Outreach safety checks unavailable"

        now = datetime.now(timezone.utc)
        day_ago = (now - timedelta(days=1)).isoformat()
        week_ago = (now - timedelta(days=7)).isoformat()

        try:
            blacklisted_company_ids = await self.get_blacklisted_company_ids()
            if company_id in blacklisted_company_ids:
                return False, "Company outreach blocked by compliance rules"

            if contact_id:
                by_contact = await (
                    service_client.table("outreach_log")
                    .select("id")
                    .eq("user_id", user_id)
                    .eq("contact_id", contact_id)
                    .gte("created_at", day_ago)
                    .execute()
                )
                if len(by_contact.data or []) >= 2:
                    return False, "Daily contact outreach limit reached"

            by_company = await (
                service_client.table("outreach_log")
                .select("id")
                .eq("user_id", user_id)
                .eq("company_id", company_id)
                .gte("created_at", week_ago)
                .execute()
            )
            if len(by_company.data or []) >= 5:
                return False, "Weekly company outreach limit reached"

            # Bug-fix: previously checked activity_type == "reply_received",
            # which is not a value the rest of the system writes — the
            # canonical reply-tracking activity is ActivityType.EMAIL_REPLIED
            # ("email_replied"), allowed by the activities CHECK constraint
            # in migration 005 and defined in models/tracking.py. The old
            # string mismatch made this safety check a silent no-op:
            # users who already received a reply weren't actually blocked
            # from sending another outreach to the same company.
            replies = await (
                service_client.table("activities")
                .select("id")
                .eq("user_id", user_id)
                .eq("company_id", company_id)
                .eq("activity_type", ActivityType.EMAIL_REPLIED.value)
                .limit(1)
                .execute()
            )
            if replies.data:
                return False, "Reply already received for this company"
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.warning("OUTREACH_SAFETY_CHECK_UNAVAILABLE: %s", e)
            return False, "Outreach safety checks unavailable"

        return True, None

    async def log_outreach_attempt(
        self,
        user_id: str,
        company_id: str,
        contact_id: Optional[str],
        channel: str = "email",
    ) -> None:
        """Write outreach attempt for frequency controls."""
        service_client = await self._service_client()
        if not self._available() or service_client is None:
            return
        try:
            await service_client.table("outreach_log").insert(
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

