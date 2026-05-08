-- 025_drop_orphaned_tables.sql
--
-- Drops five tables that have zero code references in the repo (verified
-- 2026-05-08 across .py / .sql / .ts / .tsx / .yml). Run manually on Supabase.
--
-- Two of these (company_intent_scores, signal_baselines) were created by
-- 024_hiring_signals.sql for the HS-2 sprint, but the feature that shipped
-- (HS-LITE in services/hiring_signals_service.py) recomputes from the
-- live `jobs` and `companies` tables on demand instead of reading from
-- the persisted intent / baseline tables. They've never been read.
--
-- Two are explicit backup snapshots from 2026-03-23 that nothing reads.
--
-- One (inbound_emails) was scaffolded but never wired up.
--
-- ORDER OF OPERATIONS:
--   1. Verify in Supabase that row counts match expectations (especially
--      signal_baselines, audit reported 5 rows). If you want to keep the
--      baseline values, run the SELECT below first and stash the JSON
--      somewhere (Notion / 1Password / a gist).
--   2. Take a manual database backup via the Supabase dashboard. Drops
--      are irreversible without one.
--   3. Run this migration.

-- ── Pre-flight: dump signal_baselines if it has rows ──────────────────────
-- Run this first; copy the output somewhere safe before dropping.
--
-- SELECT jsonb_agg(row_to_json(sb))
-- FROM signal_baselines sb;

-- ── Pre-flight: confirm row counts match the audit ────────────────────────
-- Audit (2026-05-07) reported: signal_baselines=5, others=0.
-- Run before the drops; abort if the numbers look surprising.
--
-- SELECT 'companies_backup_20260323' AS tbl, count(*) FROM companies_backup_20260323
-- UNION ALL SELECT 'jobs_backup_20260323',          count(*) FROM jobs_backup_20260323
-- UNION ALL SELECT 'company_intent_scores',         count(*) FROM company_intent_scores
-- UNION ALL SELECT 'signal_baselines',              count(*) FROM signal_baselines
-- UNION ALL SELECT 'inbound_emails',                count(*) FROM inbound_emails;

-- ── Drops ─────────────────────────────────────────────────────────────────
-- IF EXISTS so reruns are idempotent. CASCADE drops dependent indexes,
-- foreign keys, and policies — none of these tables are referenced by
-- foreign keys from anywhere else, but CASCADE is safe.

DROP TABLE IF EXISTS companies_backup_20260323 CASCADE;
DROP TABLE IF EXISTS jobs_backup_20260323      CASCADE;
DROP TABLE IF EXISTS company_intent_scores     CASCADE;
DROP TABLE IF EXISTS signal_baselines          CASCADE;
DROP TABLE IF EXISTS inbound_emails            CASCADE;

-- ── Post-drop verification ────────────────────────────────────────────────
-- All five queries should error with "relation does not exist".
--
-- SELECT * FROM companies_backup_20260323 LIMIT 1;
-- SELECT * FROM jobs_backup_20260323      LIMIT 1;
-- SELECT * FROM company_intent_scores     LIMIT 1;
-- SELECT * FROM signal_baselines          LIMIT 1;
-- SELECT * FROM inbound_emails            LIMIT 1;
