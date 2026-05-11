-- 027_schema_integrity.sql
--
-- Closes audit #36 (a) and (c): foreign keys to auth.users with
-- ON DELETE CASCADE for tables that store user-scoped data, so deletes
-- in auth.users (admin or GDPR cleanup) propagate instead of leaving
-- orphan rows.
--
-- Audit #36 (b) — 6 undocumented tables (referral_codes, referral_clicks,
-- digest_preferences, job_pipeline, user_behavior_summary,
-- user_industry_patterns) — is NOT addressed here. Their live schemas
-- need to be inspected against the current Supabase project before
-- writing CREATE TABLE migrations; doing it blind risks divergence.
-- Tracked separately for ops follow-up.
--
-- Audit #36 (d) — VARCHAR(255) user_id columns on user_feedback /
-- user_bookmarks / user_reports — also NOT addressed here. Converting
-- to UUID is a production-data migration that needs verification that
-- every existing value is a valid UUID literal first. Cannot be done
-- safely from a code-only context.
--
-- Run via Supabase SQL Editor. Idempotent: each ALTER TABLE wraps in a
-- DO block that checks pg_constraint before adding, so re-runs are safe.

-- ── Helper: add FK only if it doesn't already exist ─────────────────────────
-- Postgres has no ADD CONSTRAINT IF NOT EXISTS, so we look up pg_constraint
-- before issuing the ALTER. The DO block keeps each one atomic.

DO $$
DECLARE
  rec RECORD;
BEGIN
  FOR rec IN
    SELECT * FROM (VALUES
      ('user_profiles',         'fk_user_profiles_user_id'),
      ('saved_companies',       'fk_saved_companies_user_id'),
      ('shortlisted_jobs',      'fk_shortlisted_jobs_user_id'),
      ('activities',            'fk_activities_user_id'),
      ('reminders',             'fk_reminders_user_id'),
      ('conversation_sessions', 'fk_conversation_sessions_user_id'),
      ('interaction_logs',      'fk_interaction_logs_user_id')
    ) AS t(table_name, fk_name)
  LOOP
    IF NOT EXISTS (
      SELECT 1 FROM pg_constraint
      WHERE conname = rec.fk_name
        AND conrelid = ('public.' || rec.table_name)::regclass
    ) THEN
      EXECUTE format(
        'ALTER TABLE public.%I
           ADD CONSTRAINT %I
           FOREIGN KEY (user_id)
           REFERENCES auth.users(id)
           ON DELETE CASCADE',
        rec.table_name, rec.fk_name
      );
      RAISE NOTICE 'Added FK %.user_id -> auth.users(id) (CASCADE)', rec.table_name;
    ELSE
      RAISE NOTICE 'FK % already exists on %', rec.fk_name, rec.table_name;
    END IF;
  END LOOP;
END $$;

-- ── sent_emails: replace existing FK without CASCADE with one that has it ──
-- The audit specifically called out sent_emails as having an FK but missing
-- ON DELETE CASCADE. Drop-and-recreate so the new constraint takes the
-- cascade behavior. If no FK exists yet, the DROP IF EXISTS is a no-op.

DO $$
DECLARE
  rec RECORD;
BEGIN
  -- Drop whatever FK currently constrains sent_emails.user_id (name varies
  -- by how the original migration was written). We look up the constraint
  -- name dynamically rather than guessing.
  PERFORM 1 FROM pg_constraint c
  JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
  WHERE c.conrelid = 'public.sent_emails'::regclass
    AND c.contype = 'f'
    AND a.attname = 'user_id';

  IF FOUND THEN
    -- Drop each FK that constrains the user_id column
    FOR rec IN
      SELECT c.conname
      FROM pg_constraint c
      JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY (c.conkey)
      WHERE c.conrelid = 'public.sent_emails'::regclass
        AND c.contype = 'f'
        AND a.attname = 'user_id'
    LOOP
      EXECUTE format('ALTER TABLE public.sent_emails DROP CONSTRAINT %I', rec.conname);
      RAISE NOTICE 'Dropped existing FK % on sent_emails', rec.conname;
    END LOOP;
  END IF;

  -- Now add the cascading FK
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'fk_sent_emails_user_id'
      AND conrelid = 'public.sent_emails'::regclass
  ) THEN
    ALTER TABLE public.sent_emails
      ADD CONSTRAINT fk_sent_emails_user_id
      FOREIGN KEY (user_id)
      REFERENCES auth.users(id)
      ON DELETE CASCADE;
    RAISE NOTICE 'Added FK sent_emails.user_id -> auth.users(id) (CASCADE)';
  END IF;
END $$;

-- ── Pre-flight check (run BEFORE applying this migration) ────────────────────
-- The FKs above will FAIL if any existing row has a user_id that doesn't
-- exist in auth.users. Find orphans first:
--
--   SELECT 'user_profiles' AS tbl, COUNT(*) AS orphans
--   FROM user_profiles up
--   WHERE NOT EXISTS (SELECT 1 FROM auth.users u WHERE u.id = up.user_id::uuid)
--     AND up.user_id IS NOT NULL
--   UNION ALL SELECT 'saved_companies', COUNT(*)
--   FROM saved_companies sc
--   WHERE NOT EXISTS (SELECT 1 FROM auth.users u WHERE u.id = sc.user_id::uuid)
--     AND sc.user_id IS NOT NULL
--   -- ... repeat for the other 5 tables
--   ;
--
-- If any row reports orphans > 0, decide whether to delete the orphans
-- (DELETE FROM <tbl> WHERE NOT EXISTS (SELECT 1 FROM auth.users ...))
-- or null out the user_id, before running this migration.

-- ── Verification (run AFTER) ─────────────────────────────────────────────────
-- All 8 FKs should be present and use ON DELETE CASCADE:
--
--   SELECT conrelid::regclass AS tbl, conname, confdeltype
--   FROM pg_constraint
--   WHERE contype = 'f'
--     AND confrelid = 'auth.users'::regclass
--     AND conrelid::regclass::text IN (
--       'user_profiles', 'saved_companies', 'shortlisted_jobs',
--       'activities', 'reminders', 'conversation_sessions',
--       'interaction_logs', 'sent_emails'
--     );
--
-- confdeltype 'c' means CASCADE.
