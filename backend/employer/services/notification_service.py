"""
Employer Notification Service — Story 17.

4 notification templates from the v9 sprint plan:
  candidate_accepted  — candidate consented to introduction
  candidate_declined  — candidate declined
  pipeline_stale      — candidate hasn't moved stage in 14 days
  role_matches_ready  — new candidates matched for a role

Notifications stored in the shared `notifications` table.
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)

_TEMPLATES = {
    "candidate_accepted": "{candidate_name} accepted your introduction for {role_title}. {pii_reveal}",
    "candidate_declined": "A candidate declined your introduction for {role_title}.",
    "pipeline_stale":     "{candidate_count} candidate(s) in {role_title} haven't moved in 14+ days.",
    "role_matches_ready": "New candidates matched for {role_title} — check your recommendations.",
    # v9 additions
    "review_requested":       "{reviewer} has been asked to review {role_title}.",
    "approval_requested":     "{role_title} is ready for your approval.",
    "recalibration_suggested":"{skip_count} skips on {role_title} — talk to Arika to recalibrate?",
    "intake_complete_no_search": "Your role '{role_title}' is ready — start browsing matched candidates.",
    "join_request":              "{role_title}",  # role_title used as message body for join notifications
}


def render_template(template_key: str, **kwargs) -> str:
    """Render a notification template with variables."""
    from collections import defaultdict
    tpl = _TEMPLATES.get(template_key)
    if not tpl:
        return template_key
    return tpl.format_map(defaultdict(str, **kwargs))


async def create_employer_notification(
    org_id: str,
    user_id: str,
    notification_type: str,
    role_id: Optional[str] = None,
    **template_vars,
) -> None:
    """Insert a notification for an employer user. Non-raising — best-effort."""
    try:
        from utils.db_auth import db_auth_manager
        if not db_auth_manager.is_available():
            return

        message = render_template(notification_type, **template_vars)

        await (
            db_auth_manager.supabase
            .table("notifications")
            .insert({
                "user_id": user_id,
                "notification_type": notification_type,
                "message": message,
                "metadata": {
                    "org_id": org_id,
                    "role_id": role_id,
                    **{k: str(v) for k, v in template_vars.items()},
                },
            })
            .execute()
        )
        logger.debug("EMPLOYER_NOTIFICATION user=%s type=%s", user_id[:8], notification_type)
    except Exception as e:
        logger.warning("create_employer_notification failed: %s", e)
