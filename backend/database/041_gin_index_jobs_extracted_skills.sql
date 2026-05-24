-- Channel E (skills retrieval) queries jobs.extracted_skills with PostgREST
-- `overlaps`. Without a GIN index this is a sequential scan on ~90K rows.
-- Partial index on status='open' keeps it small and matches our query pattern.

CREATE INDEX IF NOT EXISTS idx_jobs_extracted_skills
ON jobs USING GIN (extracted_skills)
WHERE status = 'open';


