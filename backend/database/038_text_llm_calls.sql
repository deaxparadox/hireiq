-- 038_text_llm_calls.sql
--
-- Audit B4: per-user spend tracking + daily caps for TEXT LLM calls.
--
-- Voice cost is already tracked on conversation_sessions (cost_tracker.py)
-- with a $1/user/day cap. Text LLM calls (chat tool calling, cover letter
-- generation, persona, digest summaries) had NO per-user attribution —
-- a single misbehaving user could rack up unlimited Gemini cost on chat
-- alone.
--
-- This table is the per-call ledger. SUM(est_cost_usd) WHERE user_id=$1
-- AND created_at >= today-midnight gives the user's daily spend; the
-- caller blocks when it crosses the cap (currently $2/day for text —
-- chat is heavier traffic than voice, so the cap is higher).

CREATE TABLE IF NOT EXISTS text_llm_calls (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Owner. Nullable for system-triggered calls (digest cron, etc.) —
    -- those don't count against any user's quota but we still record
    -- them so total spend is reconstructable.
    user_id         UUID REFERENCES auth.users(id) ON DELETE CASCADE,

    -- Gemini model identifier (e.g. 'gemini-2.5-flash', 'gemini-2.5-pro').
    -- We track per-model because pricing differs ~16x between Flash and Pro.
    model           TEXT NOT NULL,

    -- Token counts as reported by the response usage_metadata. Both can
    -- be NULL if the underlying client didn't surface usage (mocks /
    -- older clients) — the cost is then 0 and the row is informational.
    input_tokens    INTEGER NOT NULL DEFAULT 0,
    output_tokens   INTEGER NOT NULL DEFAULT 0,

    -- Estimated USD cost using current Gemini pricing
    -- (see core/llm._GEMINI_PRICING_PER_1K). Stored at write time so
    -- historic budgets are not perturbed by future pricing changes.
    est_cost_usd    NUMERIC(12, 6) NOT NULL DEFAULT 0,

    -- Free-form caller tag — e.g. 'chat', 'cover_letter', 'persona',
    -- 'digest', 'tailored_resume'. Useful for cost-attribution dashboards.
    called_from     TEXT,

    -- Latency for the same observability stream we already log.
    duration_ms     INTEGER,

    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE text_llm_calls IS
    'Audit B4: per-call ledger for Gemini text calls. Used to gate daily per-user spend.';

-- Hot read: SUM(est_cost_usd) for a user since midnight UTC.
CREATE INDEX IF NOT EXISTS idx_text_llm_calls_user_day
    ON text_llm_calls (user_id, created_at DESC)
    WHERE user_id IS NOT NULL;

-- Cost-attribution dashboards (Phase 2): rollup by called_from + day.
CREATE INDEX IF NOT EXISTS idx_text_llm_calls_caller_day
    ON text_llm_calls (called_from, created_at DESC);

-- RLS owner-only. Backend writes via service-role bypass.
ALTER TABLE text_llm_calls ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_text_llm_calls ON text_llm_calls;
CREATE POLICY users_own_text_llm_calls ON text_llm_calls FOR SELECT
    USING (auth.uid()::text = user_id::text);

-- ── Verification ─────────────────────────────────────────────────────────────
-- SELECT user_id, SUM(est_cost_usd) AS spend
-- FROM text_llm_calls
-- WHERE created_at >= NOW() - INTERVAL '24 hours'
-- GROUP BY user_id
-- ORDER BY spend DESC
-- LIMIT 20;
