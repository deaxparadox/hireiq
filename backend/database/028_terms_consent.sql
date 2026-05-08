-- 028_terms_consent.sql
--
-- GDPR Art 7(1) requires demonstrable consent. The current signup flow
-- has agreedToTerms as a frontend-only checkbox (frontend/app/auth/signup/page.tsx)
-- that is never persisted server-side, so we cannot prove a user
-- consented to the terms of service.
--
-- Adds two columns to user_profiles:
--   terms_accepted_at   -- timestamp when the user accepted ToS / Privacy Policy
--   terms_version       -- which version of the ToS they accepted (string,
--                          e.g. "2026-05-08") so a future ToS change can
--                          require re-acceptance without losing the audit trail
--
-- Backfill: existing users predate this column. We leave them NULL — the
-- application can prompt them to re-accept on next login. Don't backfill
-- with a fake timestamp; that would defeat the audit trail.

ALTER TABLE public.user_profiles
  ADD COLUMN IF NOT EXISTS terms_accepted_at timestamptz,
  ADD COLUMN IF NOT EXISTS terms_version text;

-- Index for compliance reporting ("show me users who haven't re-accepted
-- post-2026 ToS update"). Partial index on the NULL case keeps it small.
CREATE INDEX IF NOT EXISTS idx_user_profiles_terms_pending
  ON public.user_profiles (user_id)
  WHERE terms_accepted_at IS NULL;

COMMENT ON COLUMN public.user_profiles.terms_accepted_at IS
  'Timestamp of ToS / Privacy Policy acceptance. GDPR Art 7(1) compliance.';
COMMENT ON COLUMN public.user_profiles.terms_version IS
  'Version string of the ToS the user accepted (e.g. "2026-05-08"). '
  'Allows ToS revisions to require re-acceptance.';
