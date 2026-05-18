"""
Referral code service.

Each user gets one 8-char alphanumeric referral code. When that user's
outreach emails are opened and the CTA link is clicked, the click is
logged. When the visitor signs up, the click is marked converted.
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import string
import uuid
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_ALPHABET = string.ascii_uppercase + string.digits


def _generate_code() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(8))


class ReferralService:

    # ------------------------------------------------------------------ #
    # Code management                                                      #
    # ------------------------------------------------------------------ #

    async def get_code(self, user_id: str) -> Optional[str]:
        """Return existing code for user, or None if not yet generated."""
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            return None
        try:
            result = await (
                db_auth_manager.supabase.table("referral_codes")
                .select("code")
                .eq("user_id", user_id)
                .limit(1)
                .execute()
            )
            return result.data[0]["code"] if result.data else None
        except Exception:
            logger.warning("REFERRAL_GET_CODE_ERROR user_id=%s", user_id, exc_info=True)
            return None

    async def ensure_code(self, user_id: str) -> Optional[str]:
        """Return existing code, creating one if it doesn't exist yet."""
        existing = await self.get_code(user_id)
        if existing:
            return existing
        return await self._create_code(user_id)

    async def _create_code(self, user_id: str) -> Optional[str]:
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            return None

        # Retry on (rare) collision
        for _ in range(5):
            code = _generate_code()
            try:
                result = await (
                    db_auth_manager.supabase.table("referral_codes")
                    .insert({"id": str(uuid.uuid4()), "user_id": user_id, "code": code})
                    .execute()
                )
                if result.data:
                    logger.info("REFERRAL_CODE_CREATED user_id=%s code=%s", user_id, code)
                    return code
            except Exception as e:
                if "unique" in str(e).lower():
                    continue  # code collision — try again
                logger.exception("REFERRAL_CREATE_ERROR user_id=%s", user_id)
                return None

        logger.error("REFERRAL_CODE_COLLISION_EXHAUSTED user_id=%s", user_id)
        return None

    # ------------------------------------------------------------------ #
    # Click tracking                                                       #
    # ------------------------------------------------------------------ #

    async def log_click(self, code: str, ip: Optional[str] = None) -> Optional[str]:
        """Insert a click record; returns click_id or None."""
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            return None

        ip_hash = (
            hashlib.sha256(ip.encode()).hexdigest() if ip else None
        )
        click_id = str(uuid.uuid4())
        try:
            result = await (
                db_auth_manager.supabase.table("referral_clicks")
                .insert({
                    "id": click_id,
                    "referral_code": code,
                    "ip_hash": ip_hash,
                    "converted": False,
                })
                .execute()
            )
            return click_id if result.data else None
        except Exception:
            logger.warning("REFERRAL_CLICK_ERROR code=%s", code, exc_info=True)
            return None

    async def convert(self, code: str, referred_user_id: str) -> bool:
        """Mark the most recent unconverted click for this code as converted."""
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            return False
        try:
            # Find most recent unconverted click
            result = await (
                db_auth_manager.supabase.table("referral_clicks")
                .select("id")
                .eq("referral_code", code)
                .eq("converted", False)
                .order("clicked_at", desc=True)
                .limit(1)
                .execute()
            )
            if not result.data:
                return False

            click_id = result.data[0]["id"]
            from datetime import datetime, timezone

            # Atomic guard: only update if still unconverted. If another concurrent
            # request claimed the click between our SELECT and UPDATE, the .eq filter
            # matches zero rows and result.data is empty — we report not-converted
            # so callers don't double-credit the referrer.
            update_result = await (
                db_auth_manager.supabase.table("referral_clicks")
                .update({
                    "converted": True,
                    "converted_at": datetime.now(timezone.utc).isoformat(),
                    "referred_user_id": referred_user_id,
                })
                .eq("id", click_id)
                .eq("converted", False)
                .execute()
            )
            if not update_result.data:
                logger.info("REFERRAL_CONVERT_RACE_LOST code=%s click_id=%s", code, click_id)
                return False

            logger.info("REFERRAL_CONVERTED code=%s referred_user=%s", code, referred_user_id)
            return True
        except Exception:
            logger.exception("REFERRAL_CONVERT_ERROR code=%s", code)
            return False

    # ------------------------------------------------------------------ #
    # Stats                                                                #
    # ------------------------------------------------------------------ #

    async def get_stats(self, user_id: str) -> Dict[str, Any]:
        """Return click/conversion counts for the user's referral code."""
        code = await self.get_code(user_id)
        if not code:
            return {"code": None, "total_clicks": 0, "conversions": 0}

        from utils.db_auth import db_auth_manager

        try:
            result = await (
                db_auth_manager.supabase.table("referral_clicks")
                .select("converted")
                .eq("referral_code", code)
                .execute()
            )
            rows: List[Dict] = result.data or []
            total = len(rows)
            converted = sum(1 for r in rows if r.get("converted"))
            return {"code": code, "total_clicks": total, "conversions": converted}
        except Exception:
            logger.exception("REFERRAL_STATS_ERROR user_id=%s", user_id)
            return {"code": code, "total_clicks": 0, "conversions": 0}

    # ------------------------------------------------------------------ #
    # Code lookup (for click endpoint)                                     #
    # ------------------------------------------------------------------ #

    async def code_exists(self, code: str) -> bool:
        from utils.db_auth import db_auth_manager

        try:
            result = await (
                db_auth_manager.supabase.table("referral_codes")
                .select("code")
                .eq("code", code)
                .limit(1)
                .execute()
            )
            return bool(result.data)
        except Exception:
            return False


_instance: Optional[ReferralService] = None


def get_referral_service() -> ReferralService:
    global _instance
    if _instance is None:
        _instance = ReferralService()
    return _instance
