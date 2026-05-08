-- 026_rls_unprotected_tables.sql
--
-- Closes the RLS gap on 7 tables that store user-specific data but
-- were missing Row-Level Security entirely. Without RLS, anyone with
-- the public anon key (which lives in the frontend bundle) could read
-- every row in these tables via the PostgREST endpoint:
--
--     GET <project>.supabase.co/rest/v1/<table>
--
-- The most sensitive of the seven is interaction_logs — it stores
-- user chat messages and conversation telemetry.
--
-- Run via Supabase SQL Editor. Each statement uses IF EXISTS / OR
-- REPLACE-style guards where Postgres supports them, so re-running is
-- idempotent. The CREATE POLICY statements drop-then-recreate to make
-- re-runs safe (Postgres has no CREATE POLICY IF NOT EXISTS).
--
-- All policies use auth.uid()::text = user_id::text — the same strict
-- pattern from 016_rls_enforcement.sql. Service-role bypass is NOT
-- needed in the policy: the Supabase service_role has BYPASSRLS at
-- the role level, so backend writes (using SUPABASE_SERVICE_ROLE_KEY)
-- ignore RLS regardless.

-- ── interaction_logs ─────────────────────────────────────────────────────────
ALTER TABLE interaction_logs ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_interaction_logs ON interaction_logs;
CREATE POLICY users_own_interaction_logs ON interaction_logs FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── referral_codes ───────────────────────────────────────────────────────────
ALTER TABLE referral_codes ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_referral_codes ON referral_codes;
CREATE POLICY users_own_referral_codes ON referral_codes FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── referral_clicks ──────────────────────────────────────────────────────────
-- referral_clicks tracks anonymous clicks on a referral link before signup,
-- so user_id may be NULL until conversion. Owner-only policy still applies
-- once user_id is populated; rows with NULL user_id stay invisible to anon
-- (auth.uid()::text = NULL is NULL, treated as false).
ALTER TABLE referral_clicks ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_referral_clicks ON referral_clicks;
CREATE POLICY users_own_referral_clicks ON referral_clicks FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── digest_preferences ───────────────────────────────────────────────────────
ALTER TABLE digest_preferences ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_digest_preferences ON digest_preferences;
CREATE POLICY users_own_digest_preferences ON digest_preferences FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── job_pipeline ─────────────────────────────────────────────────────────────
ALTER TABLE job_pipeline ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_job_pipeline ON job_pipeline;
CREATE POLICY users_own_job_pipeline ON job_pipeline FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── user_behavior_summary ────────────────────────────────────────────────────
ALTER TABLE user_behavior_summary ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_behavior_summary ON user_behavior_summary;
CREATE POLICY users_own_behavior_summary ON user_behavior_summary FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── user_industry_patterns ───────────────────────────────────────────────────
ALTER TABLE user_industry_patterns ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_industry_patterns ON user_industry_patterns;
CREATE POLICY users_own_industry_patterns ON user_industry_patterns FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── Verification ─────────────────────────────────────────────────────────────
-- After running, both queries below should show RLS enabled and one
-- policy per table.
--
-- SELECT c.relname, c.relrowsecurity AS rls_enabled
-- FROM pg_class c
-- JOIN pg_namespace n ON n.oid = c.relnamespace
-- WHERE n.nspname = 'public'
--   AND c.relname IN (
--     'interaction_logs', 'referral_codes', 'referral_clicks',
--     'digest_preferences', 'job_pipeline',
--     'user_behavior_summary', 'user_industry_patterns'
--   );
--
-- SELECT tablename, policyname, qual
-- FROM pg_policies
-- WHERE schemaname = 'public'
--   AND tablename IN (
--     'interaction_logs', 'referral_codes', 'referral_clicks',
--     'digest_preferences', 'job_pipeline',
--     'user_behavior_summary', 'user_industry_patterns'
--   )
-- ORDER BY tablename, policyname;

-- ── Smoke test from a terminal (recommended) ─────────────────────────────────
-- After running, confirm no leak via the REST API as anon (matches the
-- pattern used to verify 016/025 in this branch):
--
--     ANON_KEY="<NEXT_PUBLIC_SUPABASE_ANON_KEY>"
--     PROJECT_URL="<SUPABASE_URL no trailing slash>"
--     for t in interaction_logs referral_codes referral_clicks digest_preferences \
--              job_pipeline user_behavior_summary user_industry_patterns; do
--       echo -n "$t: "
--       curl -s "$PROJECT_URL/rest/v1/$t?select=count" \
--         -H "apikey: $ANON_KEY" -H "Authorization: Bearer $ANON_KEY" \
--         -H "Prefer: count=exact"
--       echo ""
--     done
--
-- All seven must return [{"count":0}].
