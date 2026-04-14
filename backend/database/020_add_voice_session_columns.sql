-- Migration 020: Add voice session columns to conversation_sessions
-- Date: 2026-04-12
-- Purpose: Support cost tracking and session type distinction for voice sessions.
-- See docs/FIXES_PLAN.md P1.4.
--
-- The voice agent's SessionCostTracker was failing to persist because:
--   1. `session_type` column didn't exist (create_session_row insert failed)
--   2. `voice_cost_usd` / `voice_duration_sec` / `voice_tokens_*` columns
--      didn't exist (finalize_and_persist update matched 0 rows silently)
--
-- After this migration runs, cost data will persist correctly and the
-- $1/day per-user budget gate (VC-7) will actually function.

ALTER TABLE conversation_sessions
    ADD COLUMN IF NOT EXISTS session_type TEXT DEFAULT 'chat',
    ADD COLUMN IF NOT EXISTS voice_cost_usd NUMERIC(10, 6) DEFAULT 0,
    ADD COLUMN IF NOT EXISTS voice_duration_sec NUMERIC(10, 1) DEFAULT 0,
    ADD COLUMN IF NOT EXISTS voice_audio_in_sec NUMERIC(10, 1) DEFAULT 0,
    ADD COLUMN IF NOT EXISTS voice_audio_out_sec NUMERIC(10, 1) DEFAULT 0,
    ADD COLUMN IF NOT EXISTS voice_tokens_in INTEGER DEFAULT 0,
    ADD COLUMN IF NOT EXISTS voice_tokens_out INTEGER DEFAULT 0,
    ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ DEFAULT NOW();

-- Index for the daily budget check: queries per user, summing voice_cost_usd
-- for today's sessions. Composite index on (user_id, started_at).
CREATE INDEX IF NOT EXISTS idx_conversation_sessions_user_started
    ON conversation_sessions (user_id, started_at DESC)
    WHERE session_type = 'voice';

COMMENT ON COLUMN conversation_sessions.session_type IS
    'Session classification: chat (default) or voice. Used to filter cost reporting.';

COMMENT ON COLUMN conversation_sessions.voice_cost_usd IS
    'Estimated USD cost of a voice session (OpenAI Realtime tokens + audio). '
    'Written by voice agent SessionCostTracker.finalize_and_persist().';

COMMENT ON COLUMN conversation_sessions.voice_duration_sec IS
    'Voice session duration in seconds from SessionCostTracker.';

COMMENT ON COLUMN conversation_sessions.voice_tokens_in IS
    'Total input tokens for the voice session (text + audio tokens summed).';

COMMENT ON COLUMN conversation_sessions.voice_tokens_out IS
    'Total output tokens for the voice session.';
