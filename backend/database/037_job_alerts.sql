-- 037_job_alerts.sql
--
-- Audit D4: saved-search alerts. The /app/notifications page currently
-- only shows profile-completion reminders and promises matches it never
-- delivers. This migration adds the two tables that make real job alerts
-- possible:
--
--   saved_searches   — what to re-run (query text + filters).
--   notifications    — what we want to surface to the user (new-match
--                      announcements + profile reminders + future types).
--
-- Wired by:
--   backend/services/job_handlers/diff_saved_search.py
--   backend/routes/notifications_routes.py
--   .github/workflows/saved-search-cron.yml
--
-- Re-runnable. RLS owner-only via the user-scoped client; service-role
-- (worker + cron) bypasses RLS at the role level.

-- ── saved_searches ──────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS saved_searches (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,

    -- Human-readable label, e.g. "ML roles in Amsterdam".
    name            TEXT NOT NULL,

    -- The user's actual query — feeds into core_search_service.
    query_text      TEXT NOT NULL,

    -- Search filters at save time (target_role, target_industry, location, etc.).
    -- Matches the shape `search_context.filters` from companies_routes.save.
    filters         JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- Off-switch for noisy alerts. Worker SKIPs is_active=false.
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,

    -- Last successful diff timestamp. NULL until first diff run.
    last_run_at     TIMESTAMPTZ,

    -- Company IDs returned on the most recent diff. The next diff compares
    -- the new result set against this snapshot — anything not in
    -- last_match_ids is a "new match" → notification.
    last_match_ids  UUID[] NOT NULL DEFAULT ARRAY[]::UUID[],

    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE saved_searches IS
    'Audit D4: a user-defined search that runs on a schedule and surfaces new matches as notifications.';
COMMENT ON COLUMN saved_searches.last_match_ids IS
    'Snapshot of company IDs from the last diff run. Used to detect "new" matches on the next run.';

-- Worker picks up active saved searches ordered by last_run_at (oldest first).
CREATE INDEX IF NOT EXISTS idx_saved_searches_active_run
    ON saved_searches (last_run_at NULLS FIRST)
    WHERE is_active = TRUE;

CREATE INDEX IF NOT EXISTS idx_saved_searches_user
    ON saved_searches (user_id, created_at DESC);

-- ── notifications ───────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS notifications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,

    -- Discriminator. Add new types as the product grows; the read API
    -- returns all types so the frontend handles rendering per-type.
    notification_type TEXT NOT NULL
                      CHECK (notification_type IN (
                          'new_match',
                          'profile_reminder',
                          'system'
                      )),

    -- Free-form per-type body. For 'new_match' the shape is:
    --   {"saved_search_id": uuid, "match_ids": [uuid, ...], "match_count": int}
    payload         JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- read_at NULL = unread (the only state the API distinguishes today).
    read_at         TIMESTAMPTZ,

    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE notifications IS
    'Audit D4: surfaced events for /app/notifications. Includes new-match alerts (from saved_searches) and other system events.';

-- Hot read path: the /notifications endpoint orders by created_at DESC,
-- optionally filtered on read_at IS NULL. A partial-on-unread index would
-- need a WHERE clause on read_at — but unread rows are the minority, so a
-- composite plus filter is fine.
CREATE INDEX IF NOT EXISTS idx_notifications_user_created
    ON notifications (user_id, created_at DESC);

-- Idempotency: a single diff run inserts at most one new_match row per
-- (user, saved_search, created_at minute). The unique constraint blocks
-- the second insert on accidental re-claim of a queue job within the
-- same minute. Outside that window we tolerate duplicates because new
-- matches really can appear back-to-back as the index changes.
--
-- created_at is TIMESTAMPTZ; DATE_TRUNC(text, timestamptz) is STABLE
-- (depends on session timezone) and cannot appear in an index expression.
-- Casting `AT TIME ZONE 'UTC'` first yields a plain TIMESTAMP, and both
-- AT TIME ZONE 'UTC' and DATE_TRUNC(text, timestamp) are IMMUTABLE — so
-- the composite expression is index-eligible while still producing the
-- same minute bucket regardless of session timezone.
CREATE UNIQUE INDEX IF NOT EXISTS uq_notifications_new_match_dedup
    ON notifications (
        user_id,
        notification_type,
        (payload->>'saved_search_id'),
        (DATE_TRUNC('minute', created_at AT TIME ZONE 'UTC'))
    )
    WHERE notification_type = 'new_match';

-- ── updated_at trigger on saved_searches ────────────────────────────────────
CREATE OR REPLACE FUNCTION _saved_searches_touch_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_saved_searches_touch_updated_at ON saved_searches;
CREATE TRIGGER trg_saved_searches_touch_updated_at
    BEFORE UPDATE ON saved_searches
    FOR EACH ROW
    EXECUTE FUNCTION _saved_searches_touch_updated_at();

-- ── RLS ──────────────────────────────────────────────────────────────────────
ALTER TABLE saved_searches ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_saved_searches ON saved_searches;
CREATE POLICY users_own_saved_searches ON saved_searches FOR ALL
    USING (auth.uid()::text = user_id::text);

ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS users_own_notifications ON notifications;
CREATE POLICY users_own_notifications ON notifications FOR ALL
    USING (auth.uid()::text = user_id::text);

-- ── Verification ─────────────────────────────────────────────────────────────
-- SELECT * FROM information_schema.tables
--  WHERE table_schema='public' AND table_name IN ('saved_searches','notifications');
--
-- SELECT indexname FROM pg_indexes WHERE tablename IN ('saved_searches','notifications');
--
-- SELECT tablename, policyname FROM pg_policies
--  WHERE tablename IN ('saved_searches','notifications') ORDER BY tablename;
