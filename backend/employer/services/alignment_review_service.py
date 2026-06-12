"""
Role Alignment Review Service — Plan 2a Sprint 3 S3-08.

Enterprise Pack feature: before a role goes active, stakeholders (CTO, HR,
finance) can approve the hiring scope or flag concerns. Requires
employer_orgs.require_role_approval = true OR org has 50+ employees.
Hidden from scale-ups by default.
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)


async def _db():
    from utils.db_auth import get_shared_supabase_service_role
    client, err = await get_shared_supabase_service_role()
    if client is None:
        raise RuntimeError(f"DB unavailable: {err}")
    return client


async def send_alignment_review(
    role_id: str,
    reviewer_emails: list[str],
    role_title: str,
    invited_by_user_id: str,
) -> None:
    """Send alignment review requests to stakeholders."""
    import re
    from datetime import datetime, timezone
    db = await _db()

    email_re = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    valid_emails = list({
        e.strip().lower()
        for e in reviewer_emails[:10]  # cap at 10
        if e.strip() and email_re.match(e.strip())
    })
    if not valid_emails:
        return

    rows = [
        {"role_id": role_id, "reviewer_email": email, "status": "pending"}
        for email in valid_emails
    ]
    if rows:
        await db.table("role_alignment_reviews").insert(rows).execute()

    # Email stakeholders best-effort
    for email in reviewer_emails:
        try:
            await _send_review_request(email.strip(), role_title, role_id)
        except Exception as e:
            logger.warning("alignment_review: email failed %s: %s", email, e)


async def _send_review_request(to_email: str, role_title: str, role_id: str) -> None:
    from html import escape
    from config.settings import settings
    import httpx
    if not settings.resend_api_key:
        return
    # role_id is a validated UUID from the DB — safe for URL interpolation
    url = f"https://staging.trajectry.com/employer/roles/{role_id}"
    safe_title = escape(role_title)
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={
                "from": "Trajectry <notifications@trajectry.com>",
                "to": [to_email],
                "subject": f"Hiring scope review: {safe_title}",
                "html": f"<p>You've been asked to review the hiring scope for <strong>{safe_title}</strong> before the search starts.</p><p><a href='{url}'>Review and approve or flag a concern →</a></p>",
            },
        )


async def approve_review(review_id: str) -> None:
    from datetime import datetime, timezone
    db = await _db()
    await db.table("role_alignment_reviews").update({
        "status": "approved",
        "responded_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", review_id).execute()


async def flag_concern(
    review_id: str,
    concern_field: str,
    concern_text: str,
    suggestion: str = "",
) -> None:
    from datetime import datetime, timezone
    db = await _db()
    await db.table("role_alignment_reviews").update({
        "status": "flagged",
        "concern_field": concern_field,
        "concern_text": concern_text,
        "suggestion": suggestion or None,
        "responded_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", review_id).execute()


async def override_alignment(
    role_id: str,
    manager_id: str,
    override_reason: str,
) -> None:
    """Manager overrides flagged concerns and activates the role."""
    from datetime import datetime, timezone
    db = await _db()
    await db.table("role_alignment_reviews").update({
        "status": "overridden",
        "override_reason": override_reason,
        "responded_at": datetime.now(timezone.utc).isoformat(),
    }).eq("role_id", role_id).eq("status", "flagged").execute()
    await db.table("employer_roles").update({"status": "active"}).eq("id", role_id).execute()


async def get_alignment_reviews(role_id: str) -> list[dict]:
    db = await _db()
    result = await db.table("role_alignment_reviews").select("*").eq("role_id", role_id).execute()
    return result.data or []
