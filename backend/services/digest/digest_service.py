"""
Job Digest Email Service.

Generates and sends personalized job digest emails to users using the
existing L1/L2/L3 search pipeline and Resend email infrastructure.

Architecture:
- Digest emails go FROM platform TO user (different from outreach which goes user → contact)
- Search is driven by user profile (target_role, target_industry, target_location)
- Already-saved companies are excluded
- sent_emails log uses email_type='digest'
- One-click unsubscribe via signed token (digest-unsubscribe salt, separate from outreach)
"""
from __future__ import annotations

import hashlib
import html
import logging
import os
import statistics
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set
from urllib.parse import quote as url_quote

import resend


def _h(value: Any) -> str:
    """HTML-escape a value for safe interpolation into element bodies AND
    attribute values. quote=True escapes both " and ', so the same output
    is safe inside href="..." and inside <p>...</p>. Non-string inputs are
    coerced via str() so a stray int/None doesn't crash the template.
    """
    if value is None:
        return ""
    return html.escape(str(value), quote=True)

from config.settings import settings
from services.email.constants import DEFAULT_FROM_DOMAIN
from utils.tokens import generate_digest_token

logger = logging.getLogger(__name__)

_FREQUENCY_DAYS: Dict[str, int] = {
    "daily": 1,
    "weekly": 7,
    "biweekly": 14,
}

_DEFAULT_FREQUENCY = "weekly"

_TOP_N = 8  # Max companies per digest


class DigestService:
    """Manages digest preferences and email generation/sending."""

    def __init__(self) -> None:
        # Audit fix: use the unified DEFAULT_FROM_DOMAIN so digest and
        # outreach emails share one source of truth instead of three
        # diverging hardcoded values across services.
        self._from_domain = os.getenv("EMAIL_FROM_DOMAIN", DEFAULT_FROM_DOMAIN)

    # ------------------------------------------------------------------ #
    # Preferences                                                          #
    # ------------------------------------------------------------------ #

    async def get_or_create_preferences(self, user_id: str) -> Dict[str, Any]:
        """Return existing digest prefs or create defaults (weekly, enabled)."""
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            return self._default_prefs(user_id)

        try:
            result = await (
                db_auth_manager.supabase.table("digest_preferences")
                .select("*")
                .eq("user_id", user_id)
                .limit(1)
                .execute()
            )
            if result.data:
                return result.data[0]
        except Exception:
            logger.warning("DIGEST_PREFS_READ_ERROR user_id=%s", user_id, exc_info=True)

        # Create default row
        return await self._create_default_preferences(user_id)

    async def _create_default_preferences(self, user_id: str) -> Dict[str, Any]:
        from utils.db_auth import db_auth_manager

        row = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "frequency": _DEFAULT_FREQUENCY,
            "enabled": True,
        }
        try:
            result = await (
                db_auth_manager.supabase.table("digest_preferences")
                .insert(row)
                .execute()
            )
            return result.data[0] if result.data else row
        except Exception:
            logger.warning("DIGEST_PREFS_CREATE_ERROR user_id=%s", user_id, exc_info=True)
            return row

    def _default_prefs(self, user_id: str) -> Dict[str, Any]:
        return {
            "user_id": user_id,
            "frequency": _DEFAULT_FREQUENCY,
            "enabled": True,
            "last_sent_at": None,
        }

    async def update_preferences(
        self,
        user_id: str,
        frequency: Optional[str] = None,
        enabled: Optional[bool] = None,
    ) -> Dict[str, Any]:
        from utils.db_auth import db_auth_manager

        # Ensure row exists
        await self.get_or_create_preferences(user_id)

        updates: Dict[str, Any] = {"updated_at": datetime.now(timezone.utc).isoformat()}
        if frequency is not None:
            if frequency not in _FREQUENCY_DAYS:
                raise ValueError(f"frequency must be one of {list(_FREQUENCY_DAYS)}")
            updates["frequency"] = frequency
        if enabled is not None:
            updates["enabled"] = enabled

        try:
            result = await (
                db_auth_manager.supabase.table("digest_preferences")
                .update(updates)
                .eq("user_id", user_id)
                .execute()
            )
            return result.data[0] if result.data else updates
        except Exception:
            logger.exception("DIGEST_PREFS_UPDATE_ERROR user_id=%s", user_id)
            raise

    # ------------------------------------------------------------------ #
    # Scheduled runner                                                     #
    # ------------------------------------------------------------------ #

    async def get_users_due_for_digest(self) -> List[str]:
        """Return user_ids where enabled=true and send window has elapsed."""
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            return []

        try:
            result = await (
                db_auth_manager.supabase.table("digest_preferences")
                .select("user_id, frequency, last_sent_at")
                .eq("enabled", True)
                .execute()
            )
        except Exception:
            logger.exception("DIGEST_DUE_QUERY_ERROR")
            return []

        due: List[str] = []
        now = datetime.now(timezone.utc)
        for row in result.data or []:
            days = _FREQUENCY_DAYS.get(row.get("frequency", _DEFAULT_FREQUENCY), 7)
            last_sent = row.get("last_sent_at")
            if last_sent is None:
                due.append(row["user_id"])
            else:
                try:
                    sent_dt = datetime.fromisoformat(last_sent.replace("Z", "+00:00")).replace(tzinfo=None)
                    if now - sent_dt >= timedelta(days=days):
                        due.append(row["user_id"])
                except (ValueError, TypeError):
                    due.append(row["user_id"])

        return due

    # ------------------------------------------------------------------ #
    # Digest generation & sending                                          #
    # ------------------------------------------------------------------ #

    async def generate_and_send_digest(self, user_id: str) -> bool:
        """Generate and send a digest email for one user. Returns True on success."""
        from utils.db_auth import db_auth_manager, get_user_profile
        from services.search.core_search_service import execute_core_search, CoreSearchInput

        profile = await get_user_profile(user_id) or {}
        target_role = profile.get("target_role")
        user_email = profile.get("resume_email")

        if not target_role:
            logger.info("DIGEST_SKIP_NO_ROLE user_id=%s", user_id)
            return False
        if not user_email:
            logger.info("DIGEST_SKIP_NO_EMAIL user_id=%s", user_id)
            return False

        # Excluded company IDs (already saved)
        excluded_ids: Set[str] = set()
        try:
            saved = await (
                db_auth_manager.supabase.table("saved_companies")
                .select("company_id")
                .eq("user_id", user_id)
                .not_.is_("company_id", "null")
                .execute()
            )
            excluded_ids = {r["company_id"] for r in (saved.data or []) if r.get("company_id")}
        except Exception:
            logger.warning("DIGEST_EXCLUDED_IDS_ERROR user_id=%s", user_id, exc_info=True)

        # Audit G1: feed user_preferences (positive industry/type signals
        # from past saves + any exclusions) so the digest matches the
        # user's preferred set, not just the raw role+location query.
        from utils.db_auth import get_user_preferences
        try:
            user_preferences = await get_user_preferences(user_id)
        except Exception:
            user_preferences = []
            logger.warning("DIGEST_USER_PREFS_ERROR user_id=%s", user_id, exc_info=True)

        # Run search
        search_input = CoreSearchInput(
            raw_fields={
                "query": target_role,
                "location": profile.get("target_location"),
                "industry": profile.get("target_industry"),
            },
            explicit_fields=set(),
        )
        try:
            result = await execute_core_search(
                search_input=search_input,
                mode="browse",
                user_profile=profile,
                user_preferences=user_preferences,
                limit=_TOP_N + len(excluded_ids) + 5,
                thread_id=f"digest-{user_id[:8]}",
                exclude_ids=excluded_ids,
            )
        except Exception:
            logger.exception("DIGEST_SEARCH_ERROR user_id=%s", user_id)
            return False

        companies = (result.companies or [])[:_TOP_N]
        if not companies:
            logger.info("DIGEST_SKIP_NO_RESULTS user_id=%s", user_id)
            return False

        user_name = profile.get("resume_full_name") or "there"
        unsubscribe_token = generate_digest_token(user_id)
        unsubscribe_url = (
            f"{settings.backend_url.rstrip('/')}/apiv1/api/digest/unsubscribe"
            f"?token={unsubscribe_token}"
        )

        subject = f"Your weekly job matches — {len(companies)} new opportunities"
        body_html = self._build_html(companies, user_name, target_role, unsubscribe_url)

        sent = await self._send_via_resend(
            user_id=user_id,
            user_email=user_email,
            subject=subject,
            body_html=body_html,
        )

        if sent:
            await self._update_last_sent(user_id)
            logger.info("DIGEST_SENT user_id=%s companies=%d", user_id, len(companies))

        return sent

    async def _send_via_resend(
        self,
        user_id: str,
        user_email: str,
        subject: str,
        body_html: str,
    ) -> bool:
        resend.api_key = settings.resend_api_key
        from_email = f"Trajectry <noreply@{self._from_domain}>"
        email_id = str(uuid.uuid4())

        try:
            resend.Emails.send({
                "from": from_email,
                "to": user_email,
                "subject": subject,
                "html": body_html,
                "headers": {"X-Trajectry-Email-Id": email_id},
            })
        except Exception:
            logger.exception("DIGEST_RESEND_ERROR user_id=%s", user_id)
            return False

        await self._log_sent_email(user_id, user_email, subject, body_html, email_id)
        return True

    async def _log_sent_email(
        self,
        user_id: str,
        to_email: str,
        subject: str,
        body_html: str,
        email_id: str,
    ) -> None:
        from utils.db_auth import db_auth_manager

        try:
            await db_auth_manager.supabase.table("sent_emails").insert({
                "id": email_id,
                "user_id": user_id,
                "to_email": to_email,
                "subject": subject,
                "body_hash": hashlib.sha256(body_html.encode()).hexdigest(),
                "email_type": "digest",
                "status": "sent",
            }).execute()
        except Exception:
            logger.warning("DIGEST_LOG_ERROR email_id=%s", email_id, exc_info=True)

    async def _update_last_sent(self, user_id: str) -> None:
        from utils.db_auth import db_auth_manager

        try:
            await db_auth_manager.supabase.table("digest_preferences").update({
                "last_sent_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }).eq("user_id", user_id).execute()
        except Exception:
            logger.warning("DIGEST_LAST_SENT_UPDATE_ERROR user_id=%s", user_id, exc_info=True)

    # ------------------------------------------------------------------ #
    # HTML template                                                        #
    # ------------------------------------------------------------------ #

    def _build_html(
        self,
        companies: List[Dict[str, Any]],
        user_name: str,
        target_role: str,
        unsubscribe_url: str,
    ) -> str:
        # SEC: every dynamic value below flows through _h() before reaching
        # the template. user_name/target_role come from user_profiles which
        # is user-controlled; companies cards are built per-company in
        # _company_card and arrive already-escaped. URLs are app-internal
        # but still escaped (quote=True) as defense in depth in case
        # frontend_url ever picks up a query string.
        app_url = settings.frontend_url.rstrip("/")
        cards = "\n".join(self._company_card(c, app_url) for c in companies)
        safe_user_name = _h(user_name)
        safe_target_role = _h(target_role)
        safe_app_url = _h(app_url)
        safe_unsubscribe_url = _h(unsubscribe_url)

        return f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f4f5f7;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">
  <div style="max-width:600px;margin:32px auto;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,.08);">

    <!-- Header -->
    <div style="background:#2589C9;padding:28px 32px;">
      <p style="margin:0;font-size:22px;font-weight:700;color:#fff;">Your job matches this week</p>
      <p style="margin:6px 0 0;font-size:14px;color:rgba(255,255,255,.85);">
        Hi {safe_user_name} — here are your top {len(companies)} picks for <strong>{safe_target_role}</strong>
      </p>
    </div>

    <!-- Cards -->
    <div style="padding:24px 32px;">
{cards}
    </div>

    <!-- CTA -->
    <div style="padding:0 32px 32px;text-align:center;">
      <a href="{safe_app_url}" style="display:inline-block;background:#2589C9;color:#fff;text-decoration:none;
         padding:12px 28px;border-radius:6px;font-size:14px;font-weight:600;">
        View all matches on Trajectry →
      </a>
    </div>

    <!-- Footer -->
    <div style="border-top:1px solid #eee;padding:20px 32px;background:#fafafa;">
      <p style="margin:0;font-size:12px;color:#999;line-height:1.6;">
        You're receiving this because you enabled weekly job digests on Trajectry.<br>
        <a href="{safe_unsubscribe_url}" style="color:#999;">Unsubscribe from digests</a>
      </p>
    </div>
  </div>
</body>
</html>"""

    def _company_card(self, company: Dict[str, Any], app_url: str) -> str:
        # SEC: companies fields are DB-controlled and have arrived from
        # external enrichment APIs (PredictLeads, Apollo). A company named
        # `<img src=x onerror=alert(1)>` would otherwise execute in any
        # mail client that renders HTML (most do). Escape every
        # interpolated value with quote=True so it's safe both inside
        # element bodies and inside attribute values.
        name = company.get("name", "")
        industry = company.get("industry") or company.get("industries", [""])[0] if company.get("industries") else ""
        location = company.get("location", "")
        # Slice the raw text (200 chars) BEFORE escaping so we don't truncate
        # mid-entity (e.g. "&am" instead of "&amp;").
        description = (company.get("description_short") or company.get("description") or "")[:200]
        match_quality = company.get("match_quality", "")
        funding = company.get("funding_stage", "")
        employees = self._employee_range(company)
        # company.id is a Supabase UUID in practice, but URL-encode anyway —
        # a stray quote in the id would break out of the href attribute and
        # html.escape after that wouldn't help with URL semantics.
        raw_id = str(company.get("id", "") or "")
        company_url = f"{app_url}/?company={url_quote(raw_id, safe='')}"
        safe_company_url = _h(company_url)
        safe_name = _h(name)
        safe_description = _h(description)

        badge = ""
        if match_quality in ("Top Match", "Strong Match"):
            # match_quality only enters this branch when it's one of two
            # known constants, so it's already safe — but escape anyway in
            # case the allow-list ever expands without revisiting this site.
            badge = (
                f'<span style="background:#e8f4ff;color:#2589C9;font-size:11px;'
                f'font-weight:600;padding:2px 8px;border-radius:100px;margin-left:8px;">'
                f'{_h(match_quality)}</span>'
            )

        meta_parts = [_h(p) for p in [industry, location, funding, employees] if p]
        meta_html = " · ".join(meta_parts)

        return f"""      <div style="border:1px solid #eee;border-radius:6px;padding:18px 20px;margin-bottom:16px;">
        <div style="display:flex;align-items:center;flex-wrap:wrap;gap:4px;">
          <a href="{safe_company_url}" style="font-size:16px;font-weight:600;color:#111;text-decoration:none;">{safe_name}</a>
          {badge}
        </div>
        <p style="margin:4px 0 0;font-size:12px;color:#888;">{meta_html}</p>
        <p style="margin:10px 0 0;font-size:13px;color:#444;line-height:1.5;">{safe_description}</p>
        <a href="{safe_company_url}" style="display:inline-block;margin-top:12px;font-size:13px;color:#2589C9;text-decoration:none;font-weight:500;">
          View &amp; save →
        </a>
      </div>"""

    @staticmethod
    def _employee_range(company: Dict[str, Any]) -> str:
        lo = company.get("employees_min")
        hi = company.get("employees_max")
        if lo and hi:
            return f"{lo:,}–{hi:,} employees"
        if lo:
            return f"{lo:,}+ employees"
        return ""


_instance: Optional[DigestService] = None


def get_digest_service() -> DigestService:
    global _instance
    if _instance is None:
        _instance = DigestService()
    return _instance
