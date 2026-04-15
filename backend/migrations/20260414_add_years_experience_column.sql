-- Migration: add years_experience column to user_profiles
--
-- Context (CA.4): The voice agent and chat extraction pipeline have been
-- extracting `years_experience` from user messages for a long time, but the
-- column never existed in the live user_profiles table (though it appears in
-- the original auth_migration.sql). Every `.get("years_experience")` read
-- across ~7 files silently returns None, so:
--   - Career level inference in career_intelligence_service.compute_career_path
--     always falls back to role-only inference
--   - The enrichment score bonus (enrichment.py:1026) never fires
--   - The LLM extraction value is discarded on save
--
-- Adding the column lets the existing wired-up code finally use the signal
-- we've been capturing. No application code changes are required for writes
-- once db_auth.upsert_user_profile includes the key; reads already use
-- .get(..., default).
--
-- Safe to apply live -- column is nullable and defaults to NULL for existing
-- rows, so no backfill or downtime.

ALTER TABLE user_profiles
    ADD COLUMN IF NOT EXISTS years_experience INTEGER
    CHECK (years_experience IS NULL OR (years_experience >= 0 AND years_experience <= 50));

COMMENT ON COLUMN user_profiles.years_experience IS
    'Years of professional experience (0-50). Extracted from user chat by the '
    'LLM and persisted via the voice agent / profile save paths. Nullable: '
    'not required for the matches gate.';
