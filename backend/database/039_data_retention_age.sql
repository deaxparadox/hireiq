-- 039_data_retention_age.sql
--
-- Audit B3: GDPR-driven data-minimisation + age verification.
--
-- Privacy policy promises "conversation logs retained for 12 months,
-- then automatically purged" but no code implemented this. Cron now
-- enforces it (see backend/routes/retention_routes.py +
-- .github/workflows/retention-cron.yml).
--
-- This migration is purely schema:
--   1. Adds date_of_birth + parental_consent_given_at + age_verified_at
--      to user_profiles for GDPR Art 8 + COPPA age verification.
--   2. Adds an index on conversation_sessions.created_at /
--      interaction_logs.created_at if not already present, so the
--      purge cron's range-delete is efficient.

-- ── Age verification columns on user_profiles ───────────────────────────────
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='user_profiles'
          AND column_name='date_of_birth'
    ) THEN
        ALTER TABLE user_profiles ADD COLUMN date_of_birth DATE;
        COMMENT ON COLUMN user_profiles.date_of_birth IS
            'For GDPR Art 8 (EU) / COPPA (US) age verification. Optional; '
            'users may decline to share. NULL means age has not been confirmed.';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='user_profiles'
          AND column_name='age_verified_at'
    ) THEN
        ALTER TABLE user_profiles ADD COLUMN age_verified_at TIMESTAMPTZ;
        COMMENT ON COLUMN user_profiles.age_verified_at IS
            'When the user confirmed they are 16+ (EU) / 13+ (US). '
            'Server-stamped, cannot be backdated by the client.';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema='public' AND table_name='user_profiles'
          AND column_name='parental_consent_given_at'
    ) THEN
        ALTER TABLE user_profiles ADD COLUMN parental_consent_given_at TIMESTAMPTZ;
        COMMENT ON COLUMN user_profiles.parental_consent_given_at IS
            'When parental consent was recorded for an under-age user. '
            'Required for under-16 (EU) / under-13 (US) users to use the service.';
    END IF;
END $$;

-- ── Indexes that make the retention purge fast ──────────────────────────────
-- conversation_sessions: likely already has an index on created_at; the
-- IF NOT EXISTS guard makes this a no-op when so.
CREATE INDEX IF NOT EXISTS idx_conversation_sessions_created_at
    ON conversation_sessions (created_at);

CREATE INDEX IF NOT EXISTS idx_interaction_logs_created_at
    ON interaction_logs (created_at);

-- text_llm_calls already has an index from 038 (user_id + created_at).
-- The retention cron also purges this table.

-- ── Verification ─────────────────────────────────────────────────────────────
-- SELECT column_name, data_type, is_nullable
-- FROM information_schema.columns
-- WHERE table_schema='public' AND table_name='user_profiles'
--   AND column_name IN ('date_of_birth','age_verified_at','parental_consent_given_at');
