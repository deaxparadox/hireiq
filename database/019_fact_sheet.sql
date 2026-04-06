-- database/019_fact_sheet.sql
-- VA-4 (M0e): AI-generated candidate fact sheet
-- A compact natural-language summary updated after each voice/chat session.
-- Used for cross-session voice agent context and voice→chat handoff.

ALTER TABLE user_profiles
  ADD COLUMN IF NOT EXISTS fact_sheet TEXT;

COMMENT ON COLUMN user_profiles.fact_sheet IS
  'AI-generated structured summary of candidate — generated/updated after voice/chat sessions. Used for cross-session context injection.';
