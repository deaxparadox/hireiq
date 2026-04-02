#!/usr/bin/env python3
"""
Test that the PostgreSQL URL (POSTGRES_CHECKPOINT_URL or postgres DATABASE_URL) works.
Lists public tables and shows user_profiles row count + sample.

Run from project root:
  python backend/scripts/test_postgres_url.py
Or from backend with .env in root/backend:
  cd backend && python scripts/test_postgres_url.py
"""
import os
import sys

# Ensure backend root is on path for config.settings
backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

# Load .env from project root (one level up from backend)
root_dir = os.path.dirname(backend_dir)
env_path = os.path.join(root_dir, ".env")
if os.path.exists(env_path):
    from dotenv import load_dotenv
    load_dotenv(env_path)

from config.settings import settings


def main():
    url = settings.postgres_checkpoint_url
    if not url:
        print("No PostgreSQL URL set.")
        print("Set POSTGRES_CHECKPOINT_URL or DATABASE_URL (postgresql://...) in .env")
        sys.exit(1)

    # Mask password in log
    if "@" in url and ":" in url:
        try:
            before_at = url.split("@")[0]
            if ":" in before_at:
                user = before_at.split(":")[0]
                safe = url.replace(before_at, user + ":****")
            else:
                safe = url
        except (IndexError, ValueError, TypeError):
            # TD1-2: Avoid blind exception handling; URL masking is best-effort.
            safe = url[:50] + "..."
    else:
        safe = url[:60] + "..." if len(url) > 60 else url
    print(f"Using URL: {safe}")

    try:
        import psycopg
        conn_factory = lambda: psycopg.connect(url)
    except ImportError:
        try:
            import psycopg2
            conn_factory = lambda: psycopg2.connect(url)
        except ImportError:
            print("Install a Postgres driver: pip install 'langgraph-checkpoint-postgres' or pip install psycopg[binary] or psycopg2")
            sys.exit(1)

    try:
        with conn_factory() as conn:
            with conn.cursor() as cur:
                # List public tables
                cur.execute("""
                    SELECT tablename
                    FROM pg_tables
                    WHERE schemaname = 'public'
                    ORDER BY tablename
                """)
                tables = [row[0] for row in cur.fetchall()]
                print(f"\nPublic tables ({len(tables)}): {', '.join(tables)}")

                if "user_profiles" in tables:
                    cur.execute("SELECT COUNT(*) FROM user_profiles")
                    count = cur.fetchone()[0]
                    print(f"\nuser_profiles: {count} row(s)")
                    if count > 0:
                        cur.execute("""
                            SELECT user_id, resume_full_name, target_role, target_industry
                            FROM user_profiles
                            LIMIT 3
                        """)
                        rows = cur.fetchall()
                        print("Sample (user_id, name, target_role, target_industry):")
                        for row in rows:
                            print(" ", row)
                else:
                    print("\nuser_profiles table not found (optional).")
        print("\nOK: PostgreSQL URL is working.")
    except (OSError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; DB check should fail with actionable error.
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
