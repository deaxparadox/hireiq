"""SPEC-074 BUG-03: Backfill — strip PII placeholder strings from user_profiles.

PII redaction runs before Gemini during CV parsing. spaCy false positives caused
tech terms (Node.js, LangChain) to be redacted as [LOCATION] or [CANDIDATE].
Gemini then echoed those placeholders verbatim into the parsed output, which was
saved to user_profiles without any cleanup pass.

This script finds all affected rows and cleans them in-place.

Running it
----------
    cd backend && source ../venv/bin/activate

    # Show how many rows are affected (no writes):
    python scripts/backfill_strip_placeholders.py --report

    # Preview what would be cleaned on a specific user:
    python scripts/backfill_strip_placeholders.py --dry-run --user-id <uuid>

    # Clean all affected rows:
    python scripts/backfill_strip_placeholders.py --all

    # Clean one specific user:
    python scripts/backfill_strip_placeholders.py --user-id <uuid>
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from utils.db_auth import db_auth_manager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

_PLACEHOLDER_PAT = re.compile(r'\[(?:CANDIDATE|EMAIL|PHONE|LOCATION|URL)\]', re.IGNORECASE)

_COLUMNS_TO_CLEAN = [
    "resume_skills",
    "resume_work_experience",
    "resume_education",
    "quantified_achievements",
    "current_role",
    "working_language_pref",
    "candidate_location",
]

# SQL: rows where any cleaned column contains a placeholder string
_DETECTION_FILTER = (
    "resume_skills::text ILIKE '%[LOCATION]%'"
    " OR resume_skills::text ILIKE '%[CANDIDATE]%'"
    " OR resume_skills::text ILIKE '%[PHONE]%'"
    " OR resume_skills::text ILIKE '%[EMAIL]%'"
    " OR resume_skills::text ILIKE '%[URL]%'"
    " OR resume_work_experience::text ILIKE '%[LOCATION]%'"
    " OR resume_work_experience::text ILIKE '%[CANDIDATE]%'"
    " OR resume_work_experience::text ILIKE '%[PHONE]%'"
    " OR resume_work_experience::text ILIKE '%[EMAIL]%'"
    " OR resume_work_experience::text ILIKE '%[URL]%'"
    " OR quantified_achievements::text ILIKE '%[LOCATION]%'"
    " OR quantified_achievements::text ILIKE '%[CANDIDATE]%'"
    " OR quantified_achievements::text ILIKE '%[PHONE]%'"
    " OR quantified_achievements::text ILIKE '%[EMAIL]%'"
    " OR quantified_achievements::text ILIKE '%[URL]%'"
)


def _strip(value):
    """Recursively strip placeholder strings. Mirrors resume_parser._strip_placeholders."""
    if isinstance(value, str):
        cleaned = _PLACEHOLDER_PAT.sub("", value).strip(" ,;:-")
        return cleaned if cleaned else None
    if isinstance(value, list):
        result = [_strip(item) for item in value]
        return [item for item in result if item not in (None, "", [], {})]
    if isinstance(value, dict):
        return {k: _strip(v) for k, v in value.items()}
    return value


def _has_placeholder(value) -> bool:
    """True if value (string, list, or dict) contains any placeholder."""
    if isinstance(value, str):
        return bool(_PLACEHOLDER_PAT.search(value))
    if isinstance(value, (list, dict)):
        return bool(_PLACEHOLDER_PAT.search(json.dumps(value)))
    return False


def _clean_row(row: dict) -> tuple[dict, list[str]]:
    """Return (updates_dict, list_of_changed_fields) for a user_profiles row."""
    updates: dict = {}
    changed: list[str] = []

    for col in _COLUMNS_TO_CLEAN:
        original = row.get(col)
        if original is None:
            continue
        if not _has_placeholder(original):
            continue
        cleaned = _strip(original)
        # For list columns, default to empty list not None if everything was stripped
        if isinstance(original, list) and cleaned is None:
            cleaned = []
        updates[col] = cleaned
        changed.append(col)

    return updates, changed


async def _fetch_affected(sb, user_id: str | None) -> list[dict]:
    """Fetch all affected user_profiles rows."""
    query = (
        sb.table("user_profiles")
        .select("id, user_id, " + ", ".join(_COLUMNS_TO_CLEAN))
    )
    if user_id:
        query = query.eq("user_id", user_id)
    else:
        # Use raw SQL filter via .filter() — postgrest accepts this
        for i, clause in enumerate(_DETECTION_FILTER.split(" OR ")):
            col, op, val = clause.strip().split(None, 2)
            col = col.replace("::text", "")
            val = val.strip("'")
            if i == 0:
                query = query.ilike(col, val)
            else:
                query = query.or_(f"{col}.ilike.{val}")

    result = await asyncio.to_thread(lambda: query.execute())
    return result.data or []


async def _fetch_affected_raw(sb, user_id: str | None) -> list[dict]:
    """Fetch affected rows using simple per-column ilike queries merged client-side."""
    seen_ids: set = set()
    all_rows: list[dict] = []

    placeholder_values = ["%[LOCATION]%", "%[CANDIDATE]%", "%[PHONE]%", "%[EMAIL]%", "%[URL]%"]
    json_columns = ["resume_skills", "resume_work_experience", "quantified_achievements"]

    for col in json_columns:
        for ph in placeholder_values:
            q = (
                sb.table("user_profiles")
                .select("id, user_id, " + ", ".join(_COLUMNS_TO_CLEAN))
                .ilike(col, ph)
            )
            if user_id:
                q = q.eq("user_id", user_id)
            result = await asyncio.to_thread(lambda: q.execute())
            for row in result.data or []:
                if row["id"] not in seen_ids:
                    seen_ids.add(row["id"])
                    all_rows.append(row)

    return all_rows


async def _run_report(sb) -> None:
    logger.info("Scanning user_profiles for placeholder pollution...")
    rows = await _fetch_affected_raw(sb, user_id=None)
    if not rows:
        print("\n  No affected rows found — database is clean.")
        return

    print(f"\n  Affected rows: {len(rows)}")
    print(f"  {'user_id':<38}  {'changed columns'}")
    print(f"  {'-'*38}  {'-'*40}")
    for row in rows[:50]:
        _, changed = _clean_row(row)
        print(f"  {row['user_id']:<38}  {', '.join(changed)}")
    if len(rows) > 50:
        print(f"  ... and {len(rows) - 50} more")


async def _run_clean(sb, user_id: str | None, dry_run: bool) -> None:
    rows = await _fetch_affected_raw(sb, user_id=user_id)

    if not rows:
        print("\n  No affected rows found.")
        return

    print(f"\n  Found {len(rows)} row(s) to clean.")
    cleaned_count = 0

    for row in rows:
        updates, changed = _clean_row(row)
        if not updates:
            continue

        uid = row["user_id"]
        print(f"\n  user_id: {uid}")
        for col in changed:
            before = row.get(col)
            after = updates[col]
            before_str = json.dumps(before)[:120]
            after_str = json.dumps(after)[:120]
            print(f"    {col}:")
            print(f"      before: {before_str}")
            print(f"      after : {after_str}")

        if dry_run:
            print("    [DRY RUN — no write]")
            continue

        await asyncio.to_thread(
            lambda: sb.table("user_profiles")
            .update(updates)
            .eq("user_id", uid)
            .execute()
        )
        cleaned_count += 1
        logger.info("Cleaned user_id=%s fields=%s", uid, changed)

    if not dry_run:
        print(f"\n  Done. Cleaned {cleaned_count} row(s).")
    else:
        print(f"\n  Dry run complete. {len(rows)} row(s) would be cleaned.")


async def _amain(args: argparse.Namespace) -> None:
    await db_auth_manager.initialize()
    if not db_auth_manager.is_available():
        logger.error("Database not available — check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")
        sys.exit(1)

    sb = db_auth_manager.supabase_admin

    if args.report:
        await _run_report(sb)
    elif args.all or args.user_id:
        await _run_clean(sb, user_id=args.user_id, dry_run=args.dry_run)
    else:
        print("No action specified. Use --report, --all, or --user-id <uuid>.")
        print("Run with --help for usage.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--report", action="store_true", help="Show affected rows (no writes)")
    group.add_argument("--all", action="store_true", help="Clean all affected rows")
    group.add_argument("--user-id", metavar="UUID", help="Clean one specific user")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing (use with --all or --user-id)")
    args = parser.parse_args()
    asyncio.run(_amain(args))


if __name__ == "__main__":
    main()
