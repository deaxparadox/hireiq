-- 033_rls_user_reports_reminders.sql
--
-- Closes the remaining RLS gap on two user-scoped tables that 026 did
-- not cover: user_reports and reminders. Both appear in the
-- GDPR_DELETE_OPERATIONS list in backend/routes/user_routes.py:41,46,
-- which confirms they store per-user data. Without RLS they are
-- readable via the public PostgREST endpoint by anyone with the anon
-- key (which lives in the frontend bundle).
--
-- Run via Supabase SQL Editor. Re-runnable: DROP POLICY IF EXISTS
-- before each CREATE POLICY, and ALTER TABLE ... ENABLE is a no-op if
-- RLS is already on.
--
-- All policies use auth.uid()::text = user_id::text — the same strict
-- owner-only pattern from 016 / 026. Service-role bypass at the role
-- level means backend writes (with SUPABASE_SERVICE_ROLE_KEY) still
-- work regardless of policy.

-- ── user_reports ─────────────────────────────────────────────────────────────
ALTER TABLE user_reports ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_reports ON user_reports;
CREATE POLICY users_own_reports ON user_reports FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── reminders ────────────────────────────────────────────────────────────────
ALTER TABLE reminders ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_reminders ON reminders;
CREATE POLICY users_own_reminders ON reminders FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ── Verification ─────────────────────────────────────────────────────────────
-- After running, both queries below should show RLS enabled and one
-- policy per table.
--
-- SELECT c.relname, c.relrowsecurity AS rls_enabled
-- FROM pg_class c
-- JOIN pg_namespace n ON n.oid = c.relnamespace
-- WHERE n.nspname = 'public'
--   AND c.relname IN ('user_reports', 'reminders');
--
-- SELECT tablename, policyname, qual
-- FROM pg_policies
-- WHERE schemaname = 'public'
--   AND tablename IN ('user_reports', 'reminders')
-- ORDER BY tablename, policyname;

-- ── Smoke test from a terminal (recommended) ─────────────────────────────────
-- After running, confirm no leak via the REST API as anon:
--
--     ANON_KEY="<NEXT_PUBLIC_SUPABASE_ANON_KEY>"
--     PROJECT_URL="<SUPABASE_URL no trailing slash>"
--     for t in user_reports reminders; do
--       echo -n "$t: "
--       curl -s "$PROJECT_URL/rest/v1/$t?select=count" \
--         -H "apikey: $ANON_KEY" -H "Authorization: Bearer $ANON_KEY" \
--         -H "Prefer: count=exact"
--       echo ""
--     done
--
-- Both must return [{"count":0}].
