"""
JD Review Service — Plan 2a Sprint 3 (S3-04 through S3-07).

Handles:
- share_for_review: invite reviewers, transition role to pending_review
- create_suggestion: reviewer proposes a field change
- accept_suggestion / reject_suggestion: manager resolves suggestions
- log_change: write to jd_change_log on every enriched_jd field update
- finalize: pending_review → active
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


async def share_for_review(
    role_id: str,
    reviewer_emails: list[str],
    invited_by_user_id: str,
    invited_by_email: str,
    role_title: str,
) -> None:
    """Transition role to pending_review and store reviewers. Sends email best-effort."""
    db = await _db()

    # Transition status
    await db.table("employer_roles").update({"status": "pending_review"}).eq("id", role_id).execute()

    # Store reviewer records
    rows = [
        {"role_id": role_id, "email": email.strip(), "invited_by": invited_by_user_id}
        for email in reviewer_emails
        if email.strip()
    ]
    if rows:
        await db.table("jd_reviewers").insert(rows).execute()

    # Send review invitation emails best-effort
    for email in reviewer_emails:
        try:
            await _send_review_invitation(
                to_email=email.strip(),
                role_title=role_title,
                role_id=role_id,
                invited_by_email=invited_by_email,
            )
        except Exception as e:
            logger.warning("share_for_review: email failed to %s: %s", email, e)


async def _send_review_invitation(
    to_email: str,
    role_title: str,
    role_id: str,
    invited_by_email: str,
) -> None:
    """Send a simple review invitation via Resend."""
    from html import escape
    from config.settings import settings
    import httpx

    if not settings.resend_api_key:
        logger.info("share_for_review: no RESEND_API_KEY, skipping email to %s", to_email)
        return

    # role_id is a UUID from the DB — safe for URL. Escape all user-controlled strings.
    review_url = f"https://staging.trajectry.com/employer/roles/{role_id}"
    body = f"""
<p>You've been invited to review the job description for <strong>{escape(role_title)}</strong>.</p>
<p>Invited by: {escape(invited_by_email)}</p>
<p><a href="{review_url}">View the role and leave suggestions →</a></p>
<p style="color:#666;font-size:12px">This is an automated message from Trajectry.</p>
"""
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={
                "from": "Trajectry <notifications@trajectry.com>",
                "to": [to_email],
                "subject": f"Review requested: {role_title}",
                "html": body,
            },
        )


async def create_suggestion(
    role_id: str,
    field_name: str,
    suggested_value: str,
    note: str,
    suggested_by_email: str,
    suggested_by: Optional[str] = None,
) -> dict:
    db = await _db()
    result = await db.table("jd_suggestions").insert({
        "role_id": role_id,
        "field_name": field_name,
        "suggested_value": suggested_value,
        "note": note,
        "suggested_by": suggested_by,
        "suggested_by_email": suggested_by_email,
        "status": "pending",
    }).execute()
    return result.data[0] if result.data else {}


async def accept_suggestion(
    suggestion_id: str,
    resolver_id: str,
    role_id: str,
) -> None:
    """Accept a suggestion — scoped to role_id to prevent cross-role IDOR."""
    from datetime import datetime, timezone
    db = await _db()

    # Scope the lookup to both id AND role_id — prevents accepting a suggestion from another role
    result = await db.table("jd_suggestions").select("*").eq("id", suggestion_id).eq("role_id", role_id).limit(1).execute()
    if not result.data:
        raise ValueError("Suggestion not found")
    suggestion = result.data[0]

    await db.table("jd_suggestions").update({
        "status": "accepted",
        "resolved_by": resolver_id,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", suggestion_id).eq("role_id", role_id).execute()

    await log_change(
        role_id=role_id,
        user_id=resolver_id,
        field_name=suggestion["field_name"],
        new_value=suggestion["suggested_value"],
        change_type="suggestion_accepted",
    )


async def reject_suggestion(suggestion_id: str, resolver_id: str, role_id: str) -> None:
    """Reject a suggestion — scoped to role_id to prevent cross-role IDOR."""
    from datetime import datetime, timezone
    db = await _db()
    await db.table("jd_suggestions").update({
        "status": "rejected",
        "resolved_by": resolver_id,
        "resolved_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", suggestion_id).eq("role_id", role_id).execute()


async def log_change(
    role_id: str,
    user_id: Optional[str],
    field_name: str,
    new_value: str,
    old_value: str = "",
    change_type: str = "direct_edit",
    user_email: str = "",
) -> None:
    """Append an entry to jd_change_log. Best-effort — never raises."""
    try:
        db = await _db()
        await db.table("jd_change_log").insert({
            "role_id": role_id,
            "user_id": user_id,
            "user_email": user_email,
            "field_name": field_name,
            "old_value": old_value or None,
            "new_value": new_value,
            "change_type": change_type,
        }).execute()
    except Exception as e:
        logger.warning("jd_review_service.log_change failed: %s", e)


async def finalize_jd(role_id: str, manager_id: str) -> None:
    """Transition pending_review → active and notify reviewers."""
    db = await _db()
    await db.table("employer_roles").update({"status": "active"}).eq("id", role_id).execute()

    # Notify reviewers best-effort
    reviewers = await db.table("jd_reviewers").select("email").eq("role_id", role_id).execute()
    role_result = await db.table("employer_roles").select("title").eq("id", role_id).limit(1).execute()
    title = (role_result.data or [{}])[0].get("title", "the role")

    for r in (reviewers.data or []):
        try:
            from config.settings import settings
            import httpx
            if not settings.resend_api_key:
                break
            async with httpx.AsyncClient(timeout=10) as client:
                await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                    json={
                        "from": "Trajectry <notifications@trajectry.com>",
                        "to": [r["email"]],
                        "subject": f"JD finalized: {__import__('html').escape(title)}",
                        "html": f"<p>The job description for <strong>{__import__('html').escape(title)}</strong> has been finalized and is now active.</p>",
                    },
                )
        except Exception as e:
            logger.warning("finalize_jd: notification failed: %s", e)
