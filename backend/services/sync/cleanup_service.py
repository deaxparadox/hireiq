"""
SC-12: Periodic cleanup tasks for data hygiene.

Two cleanup operations:
1. cleanup_expired_contacts() - Remove contacts where expires_at has passed
2. refresh_has_active_jobs() - Update companies.has_active_jobs based on actual open job count

Called by M2 agent cron (3h-4) or manually via API endpoint.
"""

import logging
from datetime import datetime, timezone
from typing import Dict

from utils.db_auth import db_auth_manager, get_shared_supabase_service_role

logger = logging.getLogger(__name__)


class CleanupService:
    """Data cleanup operations for contact expiry and job status refresh."""

    async def cleanup_expired_contacts(self) -> int:
        """
        Remove contacts whose expires_at has passed.

        company_contacts.expires_at defaults to now() + 30 days.
        This cleanup prevents stale contacts (bounced emails, departed employees)
        from degrading outreach quality.

        Returns:
            Number of deleted contacts.
        """
        if not db_auth_manager.is_available():
            logger.warning("CLEANUP: Database not available, skipping expired contacts cleanup")
            return 0

        sb, _ = await get_shared_supabase_service_role()
        if sb is None:
            logger.warning("CLEANUP: Service-role client unavailable, skipping expired contacts cleanup")
            return 0
        now = datetime.now(timezone.utc).isoformat()

        try:
            # Count expired contacts before deletion
            expired = await sb.table("company_contacts").select(
                "id", count="exact"
            ).lt("expires_at", now).execute()

            count = expired.count or 0
            if count == 0:
                logger.info("CLEANUP: No expired contacts found")
                return 0

            # Delete expired contacts
            await sb.table("company_contacts").delete().lt("expires_at", now).execute()
            logger.info(f"✅ CLEANUP: Deleted {count} expired contacts")
            return count

        except Exception:
            logger.exception("❌ CLEANUP: Failed to delete expired contacts")
            return 0

    async def refresh_has_active_jobs(self) -> Dict[str, int]:
        """
        Update companies.has_active_jobs based on actual open job count.

        Sets has_active_jobs=True for companies with >=1 open job,
        False for companies with 0 open jobs.

        This field is used by UX to distinguish "Apply Now" companies
        from "Get on Radar" companies (Sprint 3k Story 8).

        Returns:
            Dict with counts of companies updated to True/False.
        """
        if not db_auth_manager.is_available():
            logger.warning("CLEANUP: Database not available, skipping has_active_jobs refresh")
            return {"companies_with_jobs": 0, "companies_without_jobs": 0}

        sb, _ = await get_shared_supabase_service_role()
        if sb is None:
            logger.warning("CLEANUP: Service-role client unavailable, skipping has_active_jobs refresh")
            return {"companies_with_jobs": 0, "companies_without_jobs": 0}

        try:
            # Get all company_ids that have at least one open job
            open_jobs = await sb.table("jobs").select(
                "company_id"
            ).eq("status", "open").execute()

            active_company_ids = list({
                j["company_id"] for j in (open_jobs.data or []) if j.get("company_id")
            })

            companies_with_jobs = len(active_company_ids)
            companies_without_jobs = 0

            # Set has_active_jobs=True for companies with open jobs
            if active_company_ids:
                result = await sb.table("companies").update(
                    {"has_active_jobs": True}
                ).in_("id", active_company_ids).execute()
                logger.info(f"✅ CLEANUP: Set has_active_jobs=True for {companies_with_jobs} companies")

            # Set has_active_jobs=False for companies without open jobs
            # Only update if we have at least one active company (to avoid updating ALL companies)
            if active_company_ids:
                # Count companies that will be set to False
                inactive_companies = await sb.table("companies").select(
                    "id", count="exact"
                ).not_.in_("id", active_company_ids).execute()
                companies_without_jobs = inactive_companies.count or 0

                if companies_without_jobs > 0:
                    await sb.table("companies").update(
                        {"has_active_jobs": False}
                    ).not_.in_("id", active_company_ids).execute()
                    logger.info(f"✅ CLEANUP: Set has_active_jobs=False for {companies_without_jobs} companies")
            else:
                # No active companies - set all to False
                all_companies = await sb.table("companies").select("id", count="exact").execute()
                companies_without_jobs = all_companies.count or 0
                if companies_without_jobs > 0:
                    await sb.table("companies").update({"has_active_jobs": False}).neq("id", "").execute()
                    logger.info(f"✅ CLEANUP: No open jobs found. Set has_active_jobs=False for all {companies_without_jobs} companies")

            logger.info(
                f"✅ CLEANUP: has_active_jobs refresh complete. "
                f"{companies_with_jobs} with jobs, {companies_without_jobs} without jobs"
            )

            return {
                "companies_with_jobs": companies_with_jobs,
                "companies_without_jobs": companies_without_jobs,
            }

        except Exception:
            logger.exception("❌ CLEANUP: Failed to refresh has_active_jobs")
            return {"companies_with_jobs": 0, "companies_without_jobs": 0}

    async def run_all(self) -> Dict[str, any]:
        """
        Run all cleanup tasks.

        Called by M2 agent cron (3h-4) or manually via API endpoint.

        Returns:
            Summary of cleanup results.
        """
        logger.info("🧹 CLEANUP: Starting all cleanup tasks...")

        contacts_cleaned = await self.cleanup_expired_contacts()
        jobs_refresh_result = await self.refresh_has_active_jobs()

        result = {
            "expired_contacts_removed": contacts_cleaned,
            "companies_with_jobs": jobs_refresh_result.get("companies_with_jobs", 0),
            "companies_without_jobs": jobs_refresh_result.get("companies_without_jobs", 0),
        }

        logger.info(f"✅ CLEANUP: All tasks complete. Results: {result}")
        return result


# Singleton instance for easy import
cleanup_service = CleanupService()
