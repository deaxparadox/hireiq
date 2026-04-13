-- Migration: Create voice_session_summaries table
-- Date: 2026-04-12
-- Purpose: Persist per-session voice summaries so RETURNING mode activates.
-- See docs/FIXES_PLAN.md P0.4.
--
-- Previously the voice agent generated session summaries via OpenAI but only
-- wrote them to log files. ConversationState.load_session_summaries() queries
-- an in-memory LongTermMemory store that never receives these summaries, so
-- RETURNING mode never activates.
--
-- This table gives us durable, per-user session history. The voice agent
-- writes after each session; the next session's load_session_summaries()
-- reads the last N summaries to populate the RETURNING prompt.

CREATE TABLE IF NOT EXISTS voice_session_summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    session_id TEXT NOT NULL,
    summary TEXT NOT NULL,
    fields_collected INT DEFAULT 0,
    duration_sec INT DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_voice_summaries_user_created
    ON voice_session_summaries (user_id, created_at DESC);

CREATE UNIQUE INDEX IF NOT EXISTS idx_voice_summaries_session_id
    ON voice_session_summaries (session_id);

-- RLS: users can only read their own summaries.
-- Voice agent writes via service-role client so INSERT policy is permissive
-- (service role bypasses RLS anyway, but we keep this explicit).
ALTER TABLE voice_session_summaries ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS voice_summaries_select_own ON voice_session_summaries;
CREATE POLICY voice_summaries_select_own
    ON voice_session_summaries
    FOR SELECT
    USING (auth.uid() = user_id);

DROP POLICY IF EXISTS voice_summaries_service_role_all ON voice_session_summaries;
CREATE POLICY voice_summaries_service_role_all
    ON voice_session_summaries
    FOR ALL
    TO public
    USING (auth.role() = 'service_role')
    WITH CHECK (auth.role() = 'service_role');

COMMENT ON TABLE voice_session_summaries IS
    'Per-session voice agent summaries for RETURNING mode context. Written by voice worker, read on next session start.';
