"""
cleanup_test_accounts.py — Delete test accounts from yopmail, mailinator, and rrsn2006.

Usage:
    cd backend && source ../venv/career-advisor/bin/activate
    python scripts/cleanup_test_accounts.py --dry-run   # list accounts only
    python scripts/cleanup_test_accounts.py             # actually delete

Deletes ALL data for each test account using the same GDPR sweep as
the right-to-erasure endpoint (GDPR_DELETE_OPERATIONS in user_routes.py).
"""

import asyncio
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings  # noqa: E402 — loads .env

TEST_EMAIL_PATTERNS = [
    "yopmail.com",
    "mailinator.com",
    "rrsn2006",
]

GDPR_DELETE_TABLES = [
    ("user_preferences", "user_id"),
    ("user_assessments", "user_id"),
    ("conversation_sessions", "user_id"),
    ("sent_emails", "user_id"),
    ("saved_companies", "user_id"),
    ("shortlisted_jobs", "user_id"),
    ("user_behavior_summary", "user_id"),
    ("user_industry_patterns", "user_id"),
    ("voice_session_summaries", "user_id"),
    ("referral_codes", "user_id"),
    ("referral_clicks", "user_id"),
    ("digest_preferences", "user_id"),
    ("job_pipeline", "user_id"),
    ("activities", "user_id"),
    ("interaction_logs", "user_id"),
    ("user_bookmarks", "user_id"),
    ("user_feedback", "user_id"),
    ("user_reports", "user_id"),
    ("notifications", "user_id"),
    ("saved_searches", "user_id"),
    ("user_profiles", "user_id"),  # last — others FK to user_id
]


async def main(dry_run: bool) -> None:
    from utils.db_auth import get_shared_supabase_service_role

    client, err = await get_shared_supabase_service_role()
    if not client:
        print(f"ERROR: Cannot connect to Supabase — {err}")
        sys.exit(1)

    # Find test accounts
    result = await client.auth.admin.list_users()
    users = getattr(result, "users", result) or []

    test_users = []
    for user in users:
        email = getattr(user, "email", "") or ""
        if any(pattern in email.lower() for pattern in TEST_EMAIL_PATTERNS):
            test_users.append({
                "id": user.id,
                "email": email,
            })

    if not test_users:
        print("No test accounts found.")
        return

    print(f"\nFound {len(test_users)} test account(s):")
    for u in test_users:
        print(f"  - {u['email']} ({u['id'][:8]}...)")

    if dry_run:
        print("\n[DRY RUN] No deletions performed. Run without --dry-run to delete.")
        return

    confirm = input(f"\nDelete all {len(test_users)} test accounts? [yes/no]: ").strip().lower()
    if confirm != "yes":
        print("Aborted.")
        return

    for u in test_users:
        user_id = u["id"]
        email = u["email"]
        print(f"\nDeleting {email}...")

        for table, col in GDPR_DELETE_TABLES:
            try:
                await client.table(table).delete().eq(col, user_id).execute()
                print(f"  ✓ {table}")
            except Exception as e:
                print(f"  ✗ {table}: {e}")

        # Delete auth.users record
        try:
            await client.auth.admin.delete_user(user_id)
            print(f"  ✓ auth.users")
        except Exception as e:
            print(f"  ✗ auth.users: {e}")

    print(f"\nDone. {len(test_users)} test account(s) deleted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="List accounts without deleting")
    args = parser.parse_args()
    asyncio.run(main(dry_run=args.dry_run))
