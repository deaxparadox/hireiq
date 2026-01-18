-- ============================================
-- MIGRATION: Add Job Language and Description Columns
-- ============================================
-- Date: 2026-01-18
-- Description: Add language and description columns to jobs table
--              for PredictLeads data alignment
--
-- Run this in Supabase SQL Editor:
-- Dashboard -> SQL Editor -> New Query
-- ============================================

-- Add new columns to jobs table
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS language TEXT;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS description TEXT;

-- ============================================
-- COLUMN DOCUMENTATION (Source Tracking)
-- ============================================

-- Document new columns
COMMENT ON COLUMN jobs.language IS 'Source: PredictLeads Job Language column';
COMMENT ON COLUMN jobs.description IS 'Source: PredictLeads Description column. For future skills extraction.';

-- Document existing column limitation
COMMENT ON COLUMN jobs.required_skills IS 'WARNING: Contains PredictLeads Keywords (tags), NOT parsed job skills';

-- ============================================
-- COMPANIES TABLE DOCUMENTATION
-- ============================================
-- Document deprecated/future columns for clarity

COMMENT ON COLUMN companies.career_level_key IS 'DEPRECATED: 100% NULL, no data source exists';
COMMENT ON COLUMN companies.profession_keys IS 'DEPRECATED: 100% NULL, no data source exists';
COMMENT ON COLUMN companies.tech_stack IS 'FUTURE: To be populated via crawl4ai';
COMMENT ON COLUMN companies.visa_sponsorship IS 'FUTURE: To be populated via crawl4ai';
COMMENT ON COLUMN companies.work_env_type IS 'FUTURE: To be populated via crawl4ai';
COMMENT ON COLUMN companies.required_skills IS 'LEGACY: LLM-seeded, skills now on jobs table';

-- ============================================
-- VERIFICATION QUERIES
-- ============================================
-- Run these after the migration to verify:

-- 1. Verify new columns exist on jobs table
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'jobs' AND column_name IN ('language', 'description');

-- Expected: 2 rows (language TEXT, description TEXT)

-- 2. Check current column count for jobs table
SELECT COUNT(*) as job_column_count
FROM information_schema.columns
WHERE table_name = 'jobs';

-- Expected: 19 columns (was 17)
