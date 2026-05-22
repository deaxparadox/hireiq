-- SPEC-078 BUG-A: Channel A and C timeout fix.
--
-- ILIKE '%term%' (leading wildcard) on jobs.title and companies.location
-- does a full sequential scan on 94k+ rows, exceeding Supabase statement timeout.
-- pg_trgm GIN indexes allow PostgreSQL to use the index for leading-wildcard ILIKE.
--
-- pg_trgm is pre-installed on Supabase — no manual extension activation needed.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Channel A: role search on job titles
CREATE INDEX IF NOT EXISTS idx_jobs_title_trgm
  ON jobs USING gin (title gin_trgm_ops)
  WHERE status = 'open';

-- Channel C: geography search on company location
CREATE INDEX IF NOT EXISTS idx_companies_location_trgm
  ON companies USING gin (location gin_trgm_ops);
