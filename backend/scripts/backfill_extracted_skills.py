"""SC-1: Backfill extracted_skills for jobs missing them.

Processes jobs where extracted_skills IS NULL and description IS NOT NULL,
extracting skills from descriptions via Gemini and writing them back.

Why this script exists
----------------------
- The jobs table's extracted_skills column is the PRIMARY skill signal in
  the search/ranking pipeline (services/search/ranker.py et al). Every
  consumer falls back to PredictLeads tags only when extracted_skills is
  NULL, and tags are low-quality keywords (mismatched ~50% of the time
  per the SC-1 audit).
- New jobs sync from PredictLeads with extracted_skills = NULL. Without
  this script running on a schedule, coverage decays to zero for every
  newly-synced job.
- An audit on 2026-05-08 found only 626 / 87,257 jobs (0.7%) had
  extracted_skills — the script ran once on 2026-04-20, then nothing
  scheduled it again.

Running it
----------
    cd backend && source ../venv/bin/activate

    # Show coverage stats only, no writes:
    python scripts/backfill_extracted_skills.py --report

    # Test extraction on 5 jobs without writing:
    python scripts/backfill_extracted_skills.py --batch-size 5 --dry-run

    # Process one batch (default 50 jobs):
    python scripts/backfill_extracted_skills.py

    # Drain ALL outstanding jobs in repeated batches until none remain.
    # Use this for the initial big backfill AND from cron (idempotent).
    python scripts/backfill_extracted_skills.py --all --batch-size 200

Cron (operator action — see docs/SKILL_BACKFILL.md)
---------------------------------------------------
PredictLeads syncs every 3 days at 03:00 UTC. Run this 2 hours later so
new jobs are picked up the same morning:

    0 5 */3 * * cd /path/to/backend && /path/to/venv/bin/python \
                scripts/backfill_extracted_skills.py --all --batch-size 200 \
                >> /var/log/skill-backfill.log 2>&1
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from postgrest.exceptions import APIError as PostgrestAPIError  # noqa: E402

from services.enrichment.skill_extractor import extract_job_skills  # noqa: E402
from utils.db_auth import db_auth_manager  # noqa: E402

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 50
DELAY_BETWEEN_JOBS_S = 0.5  # gentle Gemini rate limit

# Adaptive backoff: when a streak of consecutive jobs fail to extract
# (typically Gemini quota or transport), pause longer to let the quota
# reset rather than burning through the whole batch with empty results.
CONSECUTIVE_FAIL_THRESHOLD = 5
QUOTA_BACKOFF_S = 60.0


# ---------------------------------------------------------------------------
# Coverage report
# ---------------------------------------------------------------------------


async def _print_coverage_report() -> None:
    """One-shot read-only report of jobs / extracted_skills / tags coverage.

    Cheap — three count queries. Useful before kicking off a large
    backfill so the operator knows the starting point, and useful from
    cron logs to see end-of-run state.
    """
    sb = db_auth_manager.supabase

    total = (await sb.table("jobs").select("id", count="planned").limit(1).execute()).count or 0
    with_skills = (
        (
            await sb.table("jobs")
            .select("id", count="planned")
            .not_.is_("extracted_skills", "null")
            .limit(1)
            .execute()
        ).count
        or 0
    )
    with_tags = (
        (
            await sb.table("jobs")
            .select("id", count="planned")
            .not_.is_("tags", "null")
            .limit(1)
            .execute()
        ).count
        or 0
    )
    with_description = (
        (
            await sb.table("jobs")
            .select("id", count="planned")
            .not_.is_("description", "null")
            .limit(1)
            .execute()
        ).count
        or 0
    )

    pending = max(0, with_description - with_skills)

    def pct(n: int) -> str:
        return f"{(100.0 * n / total):.1f}%" if total else "n/a"

    logger.info("=" * 60)
    logger.info("SKILL EXTRACTION COVERAGE")
    logger.info("=" * 60)
    logger.info("Total jobs:                   %d", total)
    logger.info("With extracted_skills:        %d (%s)", with_skills, pct(with_skills))
    logger.info("With tags (fallback only):    %d (%s)", with_tags, pct(with_tags))
    logger.info("With description (eligible):  %d (%s)", with_description, pct(with_description))
    logger.info("Pending backfill:             %d", pending)
    logger.info("=" * 60)


# ---------------------------------------------------------------------------
# Single-batch backfill
# ---------------------------------------------------------------------------


async def _process_one_batch(batch_size: int, dry_run: bool) -> tuple[int, int, int]:
    """Run one batch. Returns (found, updated, failed).

    found == 0 means "nothing left to do" — used by --all to terminate.
    """
    sb = db_auth_manager.supabase

    result = await (
        sb.table("jobs")
        .select("id, title, description")
        .is_("extracted_skills", "null")
        .not_.is_("description", "null")
        .limit(batch_size)
        .execute()
    )
    jobs = result.data or []
    if not jobs:
        return 0, 0, 0

    logger.info("Found %d jobs to process in this batch", len(jobs))

    updated = 0
    failed = 0
    consecutive_failures = 0

    for i, job in enumerate(jobs, 1):
        job_id = job.get("id", "unknown")
        title = job.get("title", "Untitled") or "Untitled"
        description = job.get("description") or ""

        logger.info("[%d/%d] %s: %s", i, len(jobs), str(job_id)[:8], title[:60])

        skills = await extract_job_skills(description=description, job_title=title)

        if not skills:
            failed += 1
            consecutive_failures += 1
            logger.warning("  ⚠ no skills extracted (description too short or LLM error)")
            if consecutive_failures >= CONSECUTIVE_FAIL_THRESHOLD:
                # Likely Gemini quota or transport issue. Long pause beats
                # ploughing through the rest of the batch with empty results.
                logger.warning(
                    "  %d consecutive failures — backing off %.0fs before continuing",
                    consecutive_failures,
                    QUOTA_BACKOFF_S,
                )
                await asyncio.sleep(QUOTA_BACKOFF_S)
                consecutive_failures = 0
            else:
                await asyncio.sleep(DELAY_BETWEEN_JOBS_S)
            continue

        consecutive_failures = 0

        if dry_run:
            logger.info("  [DRY RUN] would write %d skills: %s", len(skills), skills[:5])
            updated += 1
        else:
            try:
                await sb.table("jobs").update({"extracted_skills": skills}).eq("id", job_id).execute()
                logger.info("  ✓ wrote %d skills: %s", len(skills), skills[:5])
                updated += 1
            except (PostgrestAPIError, RuntimeError, ValueError, TypeError) as e:
                # Restricted to expected transport/shape errors per project
                # standard (TD1-2). Real DB-side problems should propagate.
                logger.error("  ✗ failed to update job %s: %s", str(job_id)[:8], e)
                failed += 1

        if i < len(jobs):
            await asyncio.sleep(DELAY_BETWEEN_JOBS_S)

    return len(jobs), updated, failed


# ---------------------------------------------------------------------------
# Drain mode (--all)
# ---------------------------------------------------------------------------


async def _drain_all(batch_size: int, dry_run: bool, max_batches: Optional[int]) -> None:
    """Loop --all: process batches until the WHERE clause matches zero rows."""
    total_found = 0
    total_updated = 0
    total_failed = 0
    batch_n = 0

    while True:
        batch_n += 1
        if max_batches is not None and batch_n > max_batches:
            logger.info("Reached --max-batches=%d cap; stopping.", max_batches)
            break

        logger.info("=" * 60)
        logger.info("BATCH %d", batch_n)
        logger.info("=" * 60)

        found, updated, failed = await _process_one_batch(batch_size, dry_run)
        total_found += found
        total_updated += updated
        total_failed += failed

        if found == 0:
            logger.info("No more jobs need extracted_skills — drain complete.")
            break

        # Brief pause between batches so we don't hammer Gemini back-to-back
        # when batch size is small.
        if found < batch_size:
            # Last batch was a partial — likely no more rows. Loop will exit.
            continue
        await asyncio.sleep(2.0)

    logger.info("=" * 60)
    logger.info("DRAIN SUMMARY")
    logger.info("=" * 60)
    logger.info("Batches run:        %d", batch_n)
    logger.info("Total found:        %d", total_found)
    logger.info("Total updated:      %d", total_updated)
    logger.info("Total failed:       %d", total_failed)
    logger.info("Mode:               %s", "DRY RUN" if dry_run else "LIVE")
    logger.info("=" * 60)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Backfill extracted_skills for jobs missing them",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Jobs per batch (default: {DEFAULT_BATCH_SIZE})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Extract but do not write to the database",
    )
    parser.add_argument(
        "--all",
        dest="drain_all",
        action="store_true",
        help="Drain mode: loop batches until no jobs need backfill (idempotent; cron-safe)",
    )
    parser.add_argument(
        "--max-batches",
        type=int,
        default=None,
        help="Hard cap on --all batches (safety stop; default: unbounded)",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Print coverage stats only — no extraction, no writes",
    )
    return parser


async def _amain(args: argparse.Namespace) -> int:
    await db_auth_manager.initialize()
    if not db_auth_manager.is_available():
        logger.error("Database not available. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.")
        return 2

    if args.report:
        await _print_coverage_report()
        return 0

    if args.drain_all:
        await _drain_all(args.batch_size, args.dry_run, args.max_batches)
    else:
        found, updated, failed = await _process_one_batch(args.batch_size, args.dry_run)
        logger.info("=" * 60)
        logger.info("BATCH SUMMARY")
        logger.info("=" * 60)
        logger.info("Found:    %d", found)
        logger.info("Updated:  %d", updated)
        logger.info("Failed:   %d", failed)
        logger.info("Mode:     %s", "DRY RUN" if args.dry_run else "LIVE")
        logger.info("=" * 60)

    # End every run with a coverage snapshot so cron logs show progress.
    if not args.dry_run:
        try:
            await _print_coverage_report()
        except (PostgrestAPIError, RuntimeError) as e:
            logger.warning("Coverage report failed (non-critical): %s", e)

    return 0


def main() -> int:
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logger.info(
        "Skill backfill starting (batch_size=%d, mode=%s, drain=%s, report=%s)",
        args.batch_size,
        "DRY RUN" if args.dry_run else "LIVE",
        args.drain_all,
        args.report,
    )
    try:
        return asyncio.run(_amain(args))
    except KeyboardInterrupt:
        logger.info("Interrupted by operator. Partial progress is persisted.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
