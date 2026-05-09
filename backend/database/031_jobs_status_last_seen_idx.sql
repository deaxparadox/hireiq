-- 031_jobs_status_last_seen_idx.sql
--
-- Restores the freshness gate on the search retriever (paths A and C in
-- backend/services/search/retriever.py). The 30-day cutoff was removed
-- on 2026-04-27 (commit a0880cd) because last_seen_at had no index and
-- a full-table scan on 90K+ rows was timing out at the PostgREST layer.
--
-- This composite index covers the exact predicate the retriever uses:
--
--     SELECT company_id FROM jobs
--      WHERE status = 'open'
--        AND last_seen_at >= <cutoff>
--      [+ overlaps/categories or title ILIKE]
--      LIMIT 300;
--
-- Putting status first (equality leading column, then range column in
-- DESC order) is the standard composite-btree pattern for this query
-- shape — the planner walks the open-status partition and stops as
-- soon as last_seen_at drops below the cutoff.
--
-- The same index also covers the per-company batch fetch in
-- ranker.py:560-566, which already applies .gte("last_seen_at", cutoff)
-- and was the only code path doing freshness filtering after a0880cd.

CREATE INDEX IF NOT EXISTS idx_jobs_status_last_seen
    ON public.jobs (status, last_seen_at DESC);

-- Optional companion: when the UI switches "Active for X days" to use
-- first_seen_at (frontend/components/dashboard/InlineJobCard.tsx),
-- queries that group/order by first_seen_at would benefit from this
-- second index. Adding it preemptively because it's cheap on a 90K-row
-- table and prevents the same "no index → full scan" footgun from
-- recurring on first_seen_at later.
CREATE INDEX IF NOT EXISTS idx_jobs_first_seen
    ON public.jobs (first_seen_at DESC);

COMMENT ON INDEX public.idx_jobs_status_last_seen IS
    'Backs the retriever freshness gate: WHERE status = ''open'' AND '
    'last_seen_at >= cutoff. Required for paths A and C in '
    'services/search/retriever.py and the per-company job fetch in '
    'services/search/ranker.py.';

-- ── Pre-flight (run BEFORE applying) ────────────────────────────────────────
-- See whether the index already exists in your live schema:
--
--   SELECT indexname, indexdef
--   FROM pg_indexes
--   WHERE schemaname = 'public'
--     AND tablename = 'jobs'
--     AND indexname IN ('idx_jobs_status_last_seen', 'idx_jobs_first_seen');
--
-- ── Verification (run AFTER) ────────────────────────────────────────────────
-- Confirm the planner picks the new index for the retriever's hot query:
--
--   EXPLAIN ANALYZE
--   SELECT company_id FROM public.jobs
--    WHERE status = 'open'
--      AND last_seen_at >= now() - interval '30 days'
--    LIMIT 300;
--
-- Expected: "Index Scan using idx_jobs_status_last_seen" (NOT "Seq Scan").
