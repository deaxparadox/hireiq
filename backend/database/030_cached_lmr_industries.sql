-- 030_cached_lmr_industries.sql
--
-- Critical fix: Priority-1 gap from REMAINING_GAPS_FOR_DEEPANSHU.txt
--
-- post_voice_tasks._generate_lmr() (backend/agents/post_voice_tasks.py)
-- writes a jsonb array of top labor-market-relevant industry names to
-- user_profiles.cached_lmr_industries after the voice session ends.
-- The search normalizer reads it back at backend/services/search/
-- normalizer.py:486 to expand industry search without a live KG call.
--
-- No prior migration created this column — the closest is
-- 012_persona_and_lmr.sql, which adds labor_market_research (a
-- different, richer JSONB blob with metadata). cached_lmr_industries
-- is the lighter array-only cache used by the search hot path.
--
-- Without this column, every LMR write raises Postgrest 42703
-- ("column does not exist"). The wrapping try/except in
-- post_voice_tasks.py catches PostgrestAPIError and logs a warning,
-- so the whole post-voice pipeline survives, but the LMR cache stays
-- empty forever. The downstream effect: search never gets the LMR
-- industry expansion the normalizer is wired to consume — users see
-- a narrower set of matched companies than the design intends.
--
-- The ALTER uses IF NOT EXISTS so this migration is safe to run
-- regardless of whether the column was already added by hand in the
-- Supabase dashboard at some point.

ALTER TABLE public.user_profiles
    ADD COLUMN IF NOT EXISTS cached_lmr_industries jsonb DEFAULT NULL;

COMMENT ON COLUMN public.user_profiles.cached_lmr_industries IS
    'Cached top-N labor-market-relevant industry names as a JSON array of '
    'strings (e.g. ["Software", "Data Infrastructure", ...]). Written by '
    'post_voice_tasks._generate_lmr after voice onboarding; read by '
    'services.search.normalizer to expand industry search when the user '
    'did not specify one explicitly. Distinct from labor_market_research '
    '(richer JSONB metadata), which is added by migration 012.';

-- ── Pre-flight (run BEFORE applying) ────────────────────────────────────────
-- Confirm whether the column already exists in your live schema. If the
-- count is 1, the ALTER below is a no-op; if 0, this migration creates it.
--
--   SELECT column_name, data_type, is_nullable
--   FROM information_schema.columns
--   WHERE table_schema = 'public'
--     AND table_name   = 'user_profiles'
--     AND column_name  = 'cached_lmr_industries';
--
-- ── Verification (run AFTER) ────────────────────────────────────────────────
-- The same SELECT above should now return one row:
--   data_type = 'jsonb', is_nullable = 'YES'.
--
-- Smoke-test the write path against a non-prod user_id:
--   UPDATE public.user_profiles
--      SET cached_lmr_industries = '["Software", "Data Infrastructure"]'::jsonb
--    WHERE user_id = '<test-user-uuid>';
--   SELECT cached_lmr_industries FROM public.user_profiles
--    WHERE user_id = '<test-user-uuid>';
-- Expected: the JSONB array, not NULL.
