"""
Funnel alert service — S2-08.

Sends a 48h nudge to employers whose JD intake is complete but who haven't
yet run a discovery search. Run as a cron job via scripts/run_funnel_alerts.py.
"""

import logging
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(f"{__name__}.FunnelAlertService")

_THRESHOLD_HOURS = 48


async def run_48h_funnel_alerts() -> int:
    """
    Find active roles where enriched_jd_complete_at was >48h ago and
    first_discovery_search_at is still NULL. Notify each org owner once.

    Returns the count of notifications sent.
    """
    from utils.db_auth import db_auth_manager
    from employer.services.notification_service import create_employer_notification

    if not db_auth_manager.is_available():
        logger.warning("funnel_alert: DB unavailable, skipping")
        return 0

    db = db_auth_manager.supabase
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=_THRESHOLD_HOURS)).isoformat()

    try:
        result = await (
            db.table("employer_roles")
            .select("id, org_id, title, enriched_jd_complete_at")
            .eq("status", "active")
            .not_.is_("enriched_jd_complete_at", "null")
            .lt("enriched_jd_complete_at", cutoff)
            .is_("first_discovery_search_at", "null")
            .execute()
        )
    except Exception as e:
        logger.error("funnel_alert: role query failed: %s", e)
        return 0

    stale_roles = result.data or []
    if not stale_roles:
        logger.info("funnel_alert: no stale roles found")
        return 0

    sent = 0
    for role in stale_roles:
        role_id = role["id"]
        org_id = role["org_id"]
        role_title = role.get("title", "your role")

        # Check if we already notified for this role to prevent duplicate alerts
        try:
            existing = await (
                db.table("notifications")
                .select("id")
                .eq("notification_type", "intake_complete_no_search")
                .eq("metadata->>role_id", role_id)
                .limit(1)
                .execute()
            )
            if existing.data:
                logger.debug("funnel_alert: already notified role=%s, skipping", role_id[:8])
                continue
        except Exception as e:
            logger.warning("funnel_alert: duplicate check failed role=%s: %s", role_id[:8], e)

        # Find org owner
        try:
            owner = await (
                db.table("employer_team_members")
                .select("user_id")
                .eq("org_id", org_id)
                .eq("role", "owner")
                .limit(1)
                .execute()
            )
            if not owner.data:
                logger.warning("funnel_alert: no owner found org=%s", org_id[:8])
                continue
            owner_id = owner.data[0]["user_id"]
        except Exception as e:
            logger.warning("funnel_alert: owner lookup failed org=%s: %s", org_id[:8], e)
            continue

        await create_employer_notification(
            org_id=org_id,
            user_id=owner_id,
            notification_type="intake_complete_no_search",
            role_id=role_id,
            role_title=role_title,
        )
        logger.info("funnel_alert: notified owner=%s role=%s", owner_id[:8], role_id[:8])
        sent += 1

    logger.info("funnel_alert: complete sent=%d stale=%d", sent, len(stale_roles))
    return sent
