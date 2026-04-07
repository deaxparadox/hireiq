-- Migration 008: Add persona_summary_json column to user_profiles
-- SC-13: Persist persona so it survives server restarts
-- Cover letter and resume tailoring read persona from DB instead of regenerating

ALTER TABLE user_profiles
    ADD COLUMN IF NOT EXISTS persona_summary_json JSONB DEFAULT NULL;

COMMENT ON COLUMN user_profiles.persona_summary_json IS
    'Cached PersonaSummaryResponse JSON from portfolio_service.generate_persona_summary(). '
    'Saved after each generation. Invalidated on profile changes. SC-13.';
