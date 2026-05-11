-- 036_background_jobs.sql
--
-- Audit D1: Supabase-backed background job queue.
--
-- Replaces fire-and-forget asyncio.create_task() for work that must
-- survive a worker restart — cover-letter / tailored-resume / email-draft
-- generation on company save (D2), daily saved-search match diffing (D4),
-- and any other side effect we don't want to lose to a Railway redeploy.
--
-- Existing safe_create_task() in backend/utils/background_tasks.py stays
-- for short-lived analytics/activity logs where the cost of loss is zero;
-- this table is for jobs where we'd rather retry than drop.
--
-- Re-runnable: each CREATE uses IF NOT EXISTS / OR REPLACE / guard blocks.

CREATE TABLE IF NOT EXISTS background_jobs (
    -- Identity
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    -- Free-form discriminator (e.g. "generate_cover_letter", "diff_saved_search").
    -- Workers register handlers keyed by this string.
    job_type        TEXT NOT NULL,
    -- Owning user, when the job is per-user. Nullable for system-wide jobs.
    user_id         UUID REFERENCES auth.users(id) ON DELETE CASCADE,
    -- JSON payload — handler-specific.
    payload         JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- State machine: pending -> running -> done | failed
    -- (running rows older than running_timeout_seconds get re-queued by the worker.)
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'running', 'done', 'failed')),

    -- Retry control
    attempts        INTEGER NOT NULL DEFAULT 0,
    max_attempts    INTEGER NOT NULL DEFAULT 3,
    -- Soonest the worker may pick this row up. Lets us schedule deferred
    -- work (cron) and exponential backoff retries.
    run_after       TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Idempotency key — if set, INSERTs are deduplicated. Prevents
    -- accidental double-enqueue if a caller retries an HTTP request.
    idempotency_key TEXT,

    -- Worker bookkeeping
    locked_at       TIMESTAMPTZ,
    locked_by       TEXT,
    last_error      TEXT,

    -- Audit
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

COMMENT ON TABLE background_jobs IS
    'Persistent background job queue. See backend/services/job_queue.py.';
COMMENT ON COLUMN background_jobs.job_type IS
    'Handler discriminator. Register handlers in services/job_queue.JOB_HANDLERS.';
COMMENT ON COLUMN background_jobs.run_after IS
    'Job is invisible to workers until NOW() >= run_after. Used for retries (set to NOW + backoff) and scheduled work.';

-- Idempotency: same (job_type, idempotency_key) can only exist once.
-- Allows multiple NULL keys (Postgres default), so jobs that don't opt in
-- are not affected.
CREATE UNIQUE INDEX IF NOT EXISTS uq_background_jobs_idempotency
    ON background_jobs (job_type, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

-- Hot read path: workers SELECT pending jobs whose run_after has elapsed,
-- ordered by run_after to maintain rough FIFO. Partial index keeps it tiny.
CREATE INDEX IF NOT EXISTS idx_background_jobs_dequeue
    ON background_jobs (run_after)
    WHERE status = 'pending';

-- Lookups by owning user (for "show my pending applications-prep work" UI).
CREATE INDEX IF NOT EXISTS idx_background_jobs_user_status
    ON background_jobs (user_id, status, created_at DESC)
    WHERE user_id IS NOT NULL;

-- updated_at trigger so any UPDATE bumps the timestamp automatically.
CREATE OR REPLACE FUNCTION _background_jobs_touch_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_background_jobs_touch_updated_at ON background_jobs;
CREATE TRIGGER trg_background_jobs_touch_updated_at
    BEFORE UPDATE ON background_jobs
    FOR EACH ROW
    EXECUTE FUNCTION _background_jobs_touch_updated_at();

-- RLS: owner-only reads via the user-scoped client. Backend writes go
-- through the service-role key which has BYPASSRLS at the role level, so
-- the worker is unaffected.
ALTER TABLE background_jobs ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_background_jobs ON background_jobs;
CREATE POLICY users_own_background_jobs ON background_jobs FOR SELECT
    USING (auth.uid()::text = user_id::text);

-- ── Verification ─────────────────────────────────────────────────────────────
-- SELECT * FROM information_schema.columns
--  WHERE table_name = 'background_jobs' ORDER BY ordinal_position;
--
-- SELECT indexname FROM pg_indexes WHERE tablename = 'background_jobs';
--
-- SELECT * FROM pg_policies WHERE tablename = 'background_jobs';
