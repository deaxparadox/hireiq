-- 035_unique_natural_keys.sql
--
-- Audit C4: defense-in-depth UNIQUE constraints on natural keys. App-level
-- dedup (24h email dedup at email_service.py:368-388, 5-min report dedup
-- in user_reports flows) prevents most duplicates today, but a stale
-- cache or a race can slip through. UNIQUE at the DB level guarantees
-- correctness regardless of caller behaviour.
--
-- Re-runnable: each constraint is added inside a DO block that checks
-- pg_constraint first, so the migration is idempotent.
--
-- Pairs with C5 / 034 (ON DELETE behaviour on sent_emails) and D3 (advisory
-- locks in email_service.py).

DO $$
BEGIN
    -- ── sent_emails: prevent same user emailing same recipient twice in the
    -- ── same second (clock granularity dedup; same-day dedup stays in app
    -- ── code at email_service.py:368-388 because per-day UNIQUE would block
    -- ── intentional follow-ups across the date boundary).
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        WHERE t.relname = 'sent_emails'
          AND c.conname = 'sent_emails_user_recipient_sent_at_unique'
    ) THEN
        ALTER TABLE sent_emails
            ADD CONSTRAINT sent_emails_user_recipient_sent_at_unique
            UNIQUE (user_id, to_email, sent_at);
    END IF;

    -- ── sent_emails.external_id: Resend message IDs must be unique when
    -- ── present. Allows multiple NULLs (Postgres default behaviour) for
    -- ── rows where the external send failed before Resend assigned an ID.
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        WHERE t.relname = 'sent_emails'
          AND c.conname = 'sent_emails_external_id_unique'
    ) THEN
        ALTER TABLE sent_emails
            ADD CONSTRAINT sent_emails_external_id_unique
            UNIQUE (external_id);
    END IF;
END $$;

-- ── user_reports: one report per (user, target, type) — duplicate reports
-- ── from a single user on the same target add no signal and inflate the
-- ── moderation queue.
-- ── NOTE: this assumes user_reports has columns user_id, target_type,
-- ── target_id, report_type. Adjust column names if the live schema differs
-- ── (this is one of the undocumented tables flagged in audit A2 — verify
-- ── before applying).
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = 'user_reports'
    ) AND NOT EXISTS (
        SELECT 1 FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        WHERE t.relname = 'user_reports'
          AND c.conname = 'user_reports_user_target_type_unique'
    ) THEN
        -- Use a guarded ALTER so we only fire if all 4 columns actually exist.
        -- If user_reports has a different schema, this NOTICE fires and the
        -- constraint is skipped — preferable to a hard failure.
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'user_reports'
              AND column_name IN ('user_id', 'target_type', 'target_id', 'report_type')
            GROUP BY ()
            HAVING COUNT(DISTINCT column_name) = 4
        ) THEN
            ALTER TABLE user_reports
                ADD CONSTRAINT user_reports_user_target_type_unique
                UNIQUE (user_id, target_type, target_id, report_type);
        ELSE
            RAISE NOTICE 'user_reports schema differs from expected; skipping UNIQUE constraint. Verify column names against live schema (audit A2).';
        END IF;
    END IF;
END $$;

-- ── Verification ─────────────────────────────────────────────────────────────
-- SELECT conname, conrelid::regclass AS table_name
-- FROM pg_constraint
-- WHERE conname IN (
--   'sent_emails_user_recipient_sent_at_unique',
--   'sent_emails_external_id_unique',
--   'user_reports_user_target_type_unique'
-- );
