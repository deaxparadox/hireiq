-- 029_contact_usage_daily.sql
--
-- Audit fix #46: per-user daily budget for contact lookups.
--
-- Apollo and Prospeo charge per match. Before this migration there was
-- no per-user budget cap — slowapi @limiter.limit("10/minute") only
-- limits burst rate, so a single authenticated user could spread
-- 10 req/min × 60 × 24 ≈ 14,400 unique-company lookups across a day.
--
-- This table tracks a daily counter per user. Only credit-burning
-- provider responses count toward it (cache hits and linkedin_fallback
-- URL generation don't increment). Counter resets implicitly each day
-- because the primary key includes day_utc.

CREATE TABLE IF NOT EXISTS public.contact_usage_daily (
    user_id      uuid NOT NULL,
    day_utc      date NOT NULL,
    lookup_count integer NOT NULL DEFAULT 0,
    last_company_key text,
    updated_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, day_utc)
);

-- FK to auth.users with CASCADE so GDPR delete (027 migration pattern)
-- propagates here too. Wrapped in DO block so re-running on a deployment
-- where the FK already exists is a no-op.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'fk_contact_usage_daily_user_id'
          AND conrelid = 'public.contact_usage_daily'::regclass
    ) THEN
        ALTER TABLE public.contact_usage_daily
            ADD CONSTRAINT fk_contact_usage_daily_user_id
            FOREIGN KEY (user_id)
            REFERENCES auth.users(id)
            ON DELETE CASCADE;
    END IF;
END $$;

-- Lookups in the cap-check path filter by (user_id, day_utc), already
-- the primary key — so no separate index needed.
--
-- Reporting queries ("which user is hammering contacts today?") filter
-- by day_utc only; add a partial index for that admin use case.
CREATE INDEX IF NOT EXISTS idx_contact_usage_daily_day
    ON public.contact_usage_daily (day_utc, lookup_count DESC);

-- RLS: users see their own row, service role sees everything for the
-- cap-check path (which uses the service-role client to avoid being
-- blocked by RLS during the read itself).
ALTER TABLE public.contact_usage_daily ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'contact_usage_daily'
          AND policyname = 'contact_usage_daily_select_own'
    ) THEN
        CREATE POLICY contact_usage_daily_select_own
            ON public.contact_usage_daily
            FOR SELECT
            USING (auth.uid() = user_id);
    END IF;
END $$;

COMMENT ON TABLE public.contact_usage_daily IS
    'Per-user, per-day counter of credit-burning contact lookups (Apollo/Prospeo). '
    'Audit #46. Reset implicitly each day via the day_utc PK.';
COMMENT ON COLUMN public.contact_usage_daily.lookup_count IS
    'Number of provider-bound contact lookups today. Cache hits do not count.';
COMMENT ON COLUMN public.contact_usage_daily.last_company_key IS
    'Last company queried (company_id or company_name). Diagnostic, not security.';

-- ── Pre-flight (run BEFORE applying) ────────────────────────────────────────
-- This migration is additive only — no data migration risk. Safe to apply
-- without the orphan-row check used in 027.
--
-- ── Verification (run AFTER) ────────────────────────────────────────────────
-- SELECT count(*) FROM public.contact_usage_daily;        -- 0 expected
-- SELECT confdeltype FROM pg_constraint
--   WHERE conname = 'fk_contact_usage_daily_user_id';     -- 'c' = CASCADE
