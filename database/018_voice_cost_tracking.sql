-- Migration 018: Per-session voice cost tracking on conversation_sessions
-- Populated by backend/agents/cost_tracker.py at session end.
-- Used for cost monitoring, budget guardrails (VC-7), and optimization measurement.

ALTER TABLE conversation_sessions
  ADD COLUMN IF NOT EXISTS voice_cost_usd FLOAT,
  ADD COLUMN IF NOT EXISTS voice_duration_sec FLOAT,
  ADD COLUMN IF NOT EXISTS voice_audio_in_sec FLOAT,
  ADD COLUMN IF NOT EXISTS voice_audio_out_sec FLOAT,
  ADD COLUMN IF NOT EXISTS voice_tokens_in INTEGER,
  ADD COLUMN IF NOT EXISTS voice_tokens_out INTEGER;

COMMENT ON COLUMN conversation_sessions.voice_cost_usd IS
  'Estimated OpenAI Realtime cost for this voice session in USD';
COMMENT ON COLUMN conversation_sessions.voice_duration_sec IS
  'Total wall-clock session duration in seconds';
COMMENT ON COLUMN conversation_sessions.voice_audio_in_sec IS
  'Total user speech audio in seconds (input)';
COMMENT ON COLUMN conversation_sessions.voice_audio_out_sec IS
  'Total agent speech audio in seconds (output)';
COMMENT ON COLUMN conversation_sessions.voice_tokens_in IS
  'Text context input tokens (system prompt, uncached)';
COMMENT ON COLUMN conversation_sessions.voice_tokens_out IS
  'Text context output tokens';
