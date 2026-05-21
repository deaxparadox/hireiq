"""
SC-12: Manual backfill script for companies.has_active_jobs.

This script performs a one-time update of has_active_jobs based on
actual open job counts. Run this once after deployment to initialize
the field correctly for all existing companies.

Usage:
    cd backend
    source venv/bin/activate
    python scripts/backfill_has_active_jobs.py [--dry-run]
"""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.sync.cleanup_service import cleanup_service
from utils.db_auth import db_auth_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)


async def backfill_has_active_jobs(dry_run: bool = False):
    """
    Backfill companies.has_active_jobs based on actual open job count.

    Args:
        dry_run: If True, only show what would be updated without making changes.
    """
    logger.info("="*80)
    logger.info("SC-12: Backfill companies.has_active_jobs")
    logger.info("="*80)

    await db_auth_manager.initialize()
    if not db_auth_manager.is_available():
        logger.error("❌ Database not available. Check Supabase configuration.")
        return

    sb = db_auth_manager.supabase

    try:
        # Get all company_ids with open jobs
        logger.info("📊 Querying companies with open jobs...")
        open_jobs = sb.table("jobs").select(
            "company_id"
        ).eq("status", "open").execute()

        active_company_ids = list({
            j["company_id"] for j in (open_jobs.data or []) if j.get("company_id")
        })

        # Get total company count
        all_companies = sb.table("companies").select("id", count="exact").execute()
        total_companies = all_companies.count or 0

        companies_with_jobs = len(active_company_ids)
        companies_without_jobs = total_companies - companies_with_jobs

        logger.info(f"\n📈 Statistics:")
        logger.info(f"  Total companies: {total_companies}")
        logger.info(f"  Companies with open jobs: {companies_with_jobs}")
        logger.info(f"  Companies without open jobs: {companies_without_jobs}")

        if dry_run:
            logger.info("\n🔍 DRY RUN MODE - No changes will be made")
            logger.info(f"  Would set has_active_jobs=True for {companies_with_jobs} companies")
            logger.info(f"  Would set has_active_jobs=False for {companies_without_jobs} companies")
            return

        logger.info("\n🚀 Starting backfill...")

        # Use the cleanup service for consistency
        result = await cleanup_service.refresh_has_active_jobs()

        logger.info(f"\n✅ Backfill complete!")
        logger.info(f"  Companies with jobs (has_active_jobs=True): {result['companies_with_jobs']}")
        logger.info(f"  Companies without jobs (has_active_jobs=False): {result['companies_without_jobs']}")

    except Exception as e:
        logger.error(f"\n❌ Backfill failed: {e}")
        raise


async def verify_backfill():
    """
    Verify the backfill results by spot-checking some companies.
    """
    logger.info("\n🔍 Verifying backfill results...")

    if not db_auth_manager.is_available():
        logger.error("❌ Database not available for verification")
        return

    sb = db_auth_manager.supabase

    try:
        # Sample: Companies with has_active_jobs=True should have open jobs
        companies_with_flag = sb.table("companies").select(
            "id, name, has_active_jobs"
        ).eq("has_active_jobs", True).limit(5).execute()

        logger.info("\n📋 Sample companies with has_active_jobs=True:")
        for company in (companies_with_flag.data or []):
            company_id = company["id"]
            open_jobs = sb.table("jobs").select(
                "id", count="exact"
            ).eq("company_id", company_id).eq("status", "open").execute()

            job_count = open_jobs.count or 0
            status = "✅" if job_count > 0 else "❌"
            logger.info(f"  {status} {company['name'][:50]}: {job_count} open jobs")

        # Sample: Companies with has_active_jobs=False should have no open jobs
        companies_without_flag = sb.table("companies").select(
            "id, name, has_active_jobs"
        ).eq("has_active_jobs", False).limit(5).execute()

        logger.info("\n📋 Sample companies with has_active_jobs=False:")
        for company in (companies_without_flag.data or []):
            company_id = company["id"]
            open_jobs = sb.table("jobs").select(
                "id", count="exact"
            ).eq("company_id", company_id).eq("status", "open").execute()

            job_count = open_jobs.count or 0
            status = "✅" if job_count == 0 else "❌"
            logger.info(f"  {status} {company['name'][:50]}: {job_count} open jobs")

        logger.info("\n✅ Verification complete")

    except Exception as e:
        logger.error(f"❌ Verification failed: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="Backfill companies.has_active_jobs based on actual open job counts"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be updated without making changes"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify the backfill results after completion"
    )

    args = parser.parse_args()

    # Run backfill
    asyncio.run(backfill_has_active_jobs(dry_run=args.dry_run))

    # Run verification if requested
    if args.verify and not args.dry_run:
        asyncio.run(verify_backfill())


if __name__ == "__main__":
    main()
