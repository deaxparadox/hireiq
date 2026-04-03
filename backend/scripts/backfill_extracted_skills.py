"""
SC-1: Backfill extracted_skills for existing jobs.

This script processes jobs where extracted_skills IS NULL and description IS NOT NULL,
extracting real skills from descriptions using Gemini structured output.

Usage:
    cd backend && source venv/bin/activate
    
    # Test run (no changes)
    python scripts/backfill_extracted_skills.py --dry-run
    
    # Process 5 jobs (for testing)
    python scripts/backfill_extracted_skills.py --batch-size 5
    
    # Full backfill (default: 50 jobs per run)
    python scripts/backfill_extracted_skills.py
    
    # Large batch (for initial backfill)
    python scripts/backfill_extracted_skills.py --batch-size 200

Why this script exists:
- Existing jobs have NULL extracted_skills (column just added)
- New jobs from PredictLeads sync also land with NULL extracted_skills
- This script keeps extracted_skills populated for all jobs with descriptions

Cron setup (runs AFTER PredictLeads sync):
- PL sync runs every 3 days at 3:00 AM
- This script runs every 3 days at 5:00 AM (2 hours later)
- Picks up newly synced jobs automatically (queries WHERE extracted_skills IS NULL)
"""

import asyncio
import argparse
import logging
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.db_auth import db_auth_manager
from services.enrichment.skill_extractor import extract_job_skills

logger = logging.getLogger(__name__)
BATCH_SIZE = 50
DELAY_BETWEEN_JOBS = 0.5  # seconds - rate limiting to avoid Gemini quota


async def backfill(batch_size: int, dry_run: bool):
    """
    Backfill extracted_skills for jobs missing them.
    
    Args:
        batch_size: Number of jobs to process in this run
        dry_run: If True, extract skills but don't write to database
    """
    if not db_auth_manager.is_available():
        logger.error("Database not available. Check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
        return
    
    sb = db_auth_manager.supabase
    
    # Fetch jobs missing extracted_skills but have descriptions
    logger.info("Fetching up to %d jobs where extracted_skills IS NULL...", batch_size)
    result = sb.table("jobs").select(
        "id, title, description"
    ).is_("extracted_skills", "null").not_.is_(
        "description", "null"
    ).limit(batch_size).execute()

    jobs = result.data or []
    logger.info("Found %d jobs to process", len(jobs))
    
    if not jobs:
        logger.info("No jobs need processing. All jobs have extracted_skills or no description.")
        return

    updated = 0
    skipped = 0
    
    for i, job in enumerate(jobs, 1):
        job_id = job.get("id", "unknown")
        title = job.get("title", "Untitled")
        description = job.get("description", "")
        
        logger.info("[%d/%d] Processing job %s: '%s'", i, len(jobs), job_id[:8], title[:60])
        
        # Extract skills using Gemini
        skills = await extract_job_skills(
            description=description,
            job_title=title,
        )
        
        if skills:
            if not dry_run:
                try:
                    sb.table("jobs").update(
                        {"extracted_skills": skills}
                    ).eq("id", job_id).execute()
                    logger.info("  ✓ Updated with %d skills: %s", len(skills), skills[:5])
                    updated += 1
                except Exception as e:
                    logger.error("  ✗ Failed to update job %s: %s", job_id[:8], e)
                    skipped += 1
            else:
                logger.info("  [DRY RUN] Would update with %d skills: %s", len(skills), skills[:5])
                updated += 1
        else:
            logger.warning("  ⚠ No skills extracted (description too short or parse failed)")
            skipped += 1
        
        # Rate limiting
        if i < len(jobs):  # Don't delay after last job
            await asyncio.sleep(DELAY_BETWEEN_JOBS)
    
    # Summary
    logger.info("\n" + "="*60)
    logger.info("BACKFILL SUMMARY")
    logger.info("="*60)
    logger.info("Total jobs found:    %d", len(jobs))
    logger.info("Successfully updated: %d", updated)
    logger.info("Skipped/Failed:      %d", skipped)
    logger.info("Mode:                %s", "DRY RUN (no changes)" if dry_run else "LIVE (changes written)")
    logger.info("="*60)


def main():
    parser = argparse.ArgumentParser(
        description="Backfill extracted_skills for jobs missing them",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test with 5 jobs (no changes)
  python scripts/backfill_extracted_skills.py --batch-size 5 --dry-run
  
  # Process 50 jobs (default)
  python scripts/backfill_extracted_skills.py
  
  # Large backfill (initial run)
  python scripts/backfill_extracted_skills.py --batch-size 200
        """
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=BATCH_SIZE,
        help=f"Number of jobs to process (default: {BATCH_SIZE})"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Extract skills but don't write to database"
    )
    args = parser.parse_args()
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    logger.info("Starting skill extraction backfill")
    logger.info("Batch size: %d", args.batch_size)
    logger.info("Mode: %s", "DRY RUN" if args.dry_run else "LIVE")
    
    asyncio.run(backfill(args.batch_size, args.dry_run))


if __name__ == "__main__":
    main()
