"""Regression: migration for cached_lmr_industries must exist.

This column is required by post_voice_tasks._generate_lmr (write) and
services.search.normalizer (read). REMAINING_GAPS_FOR_DEEPANSHU.txt
caught a Priority-1 bug where the column was missing in live Supabase,
and the LMR cache silently no-op'd because PostgrestAPIError 42703 was
swallowed by the outer try/except.

This test fails loudly if anyone deletes migration 030 or removes the
ALTER ... ADD COLUMN line, so the same gap can't sneak back in via a
"clean up old migrations" pass.
"""

from pathlib import Path

import pytest

# Migration files live at backend/database/*.sql. We resolve relative to this
# test file so the test works whether pytest is run from backend/ or repo root.
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "database"


def test_migration_030_file_exists():
    candidates = sorted(MIGRATIONS_DIR.glob("*cached_lmr_industries*.sql"))
    assert candidates, (
        f"No migration file matching *cached_lmr_industries*.sql found in "
        f"{MIGRATIONS_DIR}. The post_voice_tasks LMR cache write at "
        f"backend/agents/post_voice_tasks.py:144 will silently fail without "
        f"the cached_lmr_industries column."
    )


def test_migration_030_adds_jsonb_column():
    """The migration must ALTER user_profiles to add cached_lmr_industries
    as jsonb. Anything else would diverge from what post_voice_tasks
    writes (a JSON array of industry name strings)."""
    candidates = sorted(MIGRATIONS_DIR.glob("*cached_lmr_industries*.sql"))
    if not candidates:
        pytest.skip("Companion test test_migration_030_file_exists already failed")
    sql = candidates[-1].read_text(encoding="utf-8").lower()
    assert "alter table" in sql
    assert "user_profiles" in sql
    assert "cached_lmr_industries" in sql
    assert "jsonb" in sql, "column type must be jsonb to match post_voice_tasks write payload"
    # IF NOT EXISTS keeps the migration idempotent against deployments
    # where the column was previously added by hand.
    assert "if not exists" in sql, (
        "ALTER must use IF NOT EXISTS so re-running on a deployment that "
        "already has the column is a no-op rather than an error."
    )
