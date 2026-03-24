-- ============================================================================
-- Story 2: Migrate Supabase to PredictLeads-Only Schema
-- ============================================================================
--
-- PURPOSE:
--   Transform from old 36+20 column schema (many NULL fields) to clean 
--   18+25 column schema (all real data from PredictLeads API).
--
-- CRITICAL WARNINGS:
--   ⚠️ This migration DROPS 28 company columns and 4 job columns
--   ⚠️ All existing data will be DELETED after migration
--   ⚠️ Data will be RE-IMPORTED using fixed mappers from Story 1
--
-- EXECUTION ORDER (MUST FOLLOW):
--   1. Run Story 1 first (fix mappers in predictleads-enrichment repo)
--   2. Backup database (optional but recommended)
--   3. Run THIS SQL file in Supabase SQL Editor
--   4. DELETE FROM jobs; DELETE FROM companies;
--   5. Re-import: python scripts/sync_companies.py
--   6. Re-import: python scripts/sync_jobs.py
--   7. Run verification queries (bottom of this file)
--
-- BEFORE: companies (36 cols), jobs (20 cols)
-- AFTER:  companies (18 cols), jobs (25 cols)
--
-- Created: Sprint 2b Story 2
-- Date: 2026-03-23
-- ============================================================================


-- ============================================================================
-- PART 1: COMPANIES TABLE (36 → 18 columns)
-- ============================================================================

-- ────────────────────────────────────────────────────────────────────────────
-- STEP 1.1: Drop 28 Old Columns (Everything Not From PredictLeads)
-- ────────────────────────────────────────────────────────────────────────────

-- Derived columns (will be computed at runtime in Story 3)
ALTER TABLE companies DROP COLUMN IF EXISTS industry_key;      -- Runtime via ontology translator
ALTER TABLE companies DROP COLUMN IF EXISTS location_key;      -- Runtime via location_data queries

-- Stale/incomplete columns from old Excel import
ALTER TABLE companies DROP COLUMN IF EXISTS industries;        -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS company_type;      -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS employee_count;    -- Not in PL API (yet)
ALTER TABLE companies DROP COLUMN IF EXISTS founded;           -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS logo_url;          -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS revenue_band;      -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS funding_status;    -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS tech_stack;        -- Not in PL API

-- Job-related columns (now in jobs table)
ALTER TABLE companies DROP COLUMN IF EXISTS active_job_count;  -- Computed from jobs table
ALTER TABLE companies DROP COLUMN IF EXISTS required_skills;   -- In jobs table now
ALTER TABLE companies DROP COLUMN IF EXISTS skill_ids;         -- In jobs table now
ALTER TABLE companies DROP COLUMN IF EXISTS salary_ranges;     -- In jobs table now

-- Ontology columns (runtime translation in Story 3)
ALTER TABLE companies DROP COLUMN IF EXISTS career_level_key;  -- Runtime mapping
ALTER TABLE companies DROP COLUMN IF EXISTS profession_keys;   -- Runtime mapping
ALTER TABLE companies DROP COLUMN IF EXISTS language_keys;     -- In jobs.language now

-- Metadata columns (not in PL API)
ALTER TABLE companies DROP COLUMN IF EXISTS career_page_urls;  -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS recent_layoffs;    -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS visa_sponsorship;  -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS work_env_type;     -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS culture_keywords;  -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS perks;             -- Not in PL API

-- Data quality columns (not needed with PL API)
ALTER TABLE companies DROP COLUMN IF EXISTS confidence_scores; -- PL data is verified
ALTER TABLE companies DROP COLUMN IF EXISTS data_sources;      -- All from PL API
ALTER TABLE companies DROP COLUMN IF EXISTS skills_signal_strength; -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS review_scores;     -- Not in PL API
ALTER TABLE companies DROP COLUMN IF EXISTS diversity_inclusion; -- Not in PL API

-- Duplicate/redundant columns
ALTER TABLE companies DROP COLUMN IF EXISTS working_language;  -- Duplicate of language
ALTER TABLE companies DROP COLUMN IF EXISTS updated_at;        -- Use created_at only


-- ────────────────────────────────────────────────────────────────────────────
-- STEP 1.2: Add 10 New Company Columns (All From PredictLeads API)
-- ────────────────────────────────────────────────────────────────────────────

-- Company identification
ALTER TABLE companies ADD COLUMN IF NOT EXISTS company_name_full text;
  COMMENT ON COLUMN companies.company_name_full IS 'Full legal company name from PL API';

-- Enhanced descriptions
ALTER TABLE companies ADD COLUMN IF NOT EXISTS description_short text;
  COMMENT ON COLUMN companies.description_short IS 'Short company description from PL API';

-- Financial/public company data
ALTER TABLE companies ADD COLUMN IF NOT EXISTS ticker text;
  COMMENT ON COLUMN companies.ticker IS 'Stock ticker symbol (if publicly traded)';

-- SEO metadata
ALTER TABLE companies ADD COLUMN IF NOT EXISTS meta_title text;
  COMMENT ON COLUMN companies.meta_title IS 'SEO meta title from PL API';

ALTER TABLE companies ADD COLUMN IF NOT EXISTS meta_description text;
  COMMENT ON COLUMN companies.meta_description IS 'SEO meta description from PL API';

-- Structured location data (for fast queries)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS location_data jsonb;
  COMMENT ON COLUMN companies.location_data IS 'Structured location data: [{"city":"Amsterdam","country":"Netherlands","continent":"Europe"}]';

-- Company relationships (from PL API)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS parent_company_id text;
  COMMENT ON COLUMN companies.parent_company_id IS 'PredictLeads ID of parent company';

ALTER TABLE companies ADD COLUMN IF NOT EXISTS subsidiary_company_ids text[];
  COMMENT ON COLUMN companies.subsidiary_company_ids IS 'Array of PredictLeads IDs of subsidiary companies';

ALTER TABLE companies ADD COLUMN IF NOT EXISTS lookalike_company_ids text[];
  COMMENT ON COLUMN companies.lookalike_company_ids IS 'Array of PredictLeads IDs of similar companies';

ALTER TABLE companies ADD COLUMN IF NOT EXISTS redirects_to text;
  COMMENT ON COLUMN companies.redirects_to IS 'PredictLeads ID if this company redirects to another';


-- ────────────────────────────────────────────────────────────────────────────
-- STEP 1.3: Companies Table Summary
-- ────────────────────────────────────────────────────────────────────────────
-- KEPT (8 columns): id, company_id, name, description, website, location, language, created_at
-- ADDED (10 columns): company_name_full, description_short, ticker, meta_title, 
--                     meta_description, location_data, parent_company_id, 
--                     subsidiary_company_ids, lookalike_company_ids, redirects_to
-- TOTAL: 18 columns


-- ============================================================================
-- PART 2: SAVED_COMPANIES CONSTRAINT UPDATE
-- ============================================================================
-- Old constraint required 'industry' field in company_data JSONB
-- New constraint only requires 'name' (always present)
-- This prevents saves from failing after industry column is dropped

ALTER TABLE saved_companies DROP CONSTRAINT IF EXISTS saved_companies_valid_company_data;

ALTER TABLE saved_companies ADD CONSTRAINT saved_companies_valid_company_data
  CHECK (company_data ? 'name');
  
COMMENT ON CONSTRAINT saved_companies_valid_company_data ON saved_companies IS 
  'Ensures company_data JSONB has at minimum a name field (industry is optional after Sprint 2b)';


-- ============================================================================
-- PART 3: JOBS TABLE (20 → 25 columns)
-- ============================================================================

-- ────────────────────────────────────────────────────────────────────────────
-- STEP 3.1: Drop 4 Old Columns
-- ────────────────────────────────────────────────────────────────────────────

ALTER TABLE jobs DROP COLUMN IF EXISTS required_skills;    -- Not in PL API
ALTER TABLE jobs DROP COLUMN IF EXISTS source;             -- Redundant with source_url
ALTER TABLE jobs DROP COLUMN IF EXISTS confidence_scores;  -- Not in PL API
ALTER TABLE jobs DROP COLUMN IF EXISTS data_sources;       -- All from PL API


-- ────────────────────────────────────────────────────────────────────────────
-- STEP 3.2: Rename Column (Match PL API Field Name)
-- ────────────────────────────────────────────────────────────────────────────

-- Only rename if column exists (handles re-running migration)
DO $$ 
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'jobs' AND column_name = 'currency'
    ) THEN
        ALTER TABLE jobs RENAME COLUMN currency TO salary_currency;
    END IF;
END $$;

COMMENT ON COLUMN jobs.salary_currency IS 'Salary currency code (EUR, USD, GBP, etc.) from PL API';


-- ────────────────────────────────────────────────────────────────────────────
-- STEP 3.3: Add 9 New Job Columns (All From PredictLeads API)
-- ────────────────────────────────────────────────────────────────────────────

-- Structured location data (same as companies)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS location_data jsonb;
  COMMENT ON COLUMN jobs.location_data IS 'Structured job location: [{"city":"Amsterdam","country":"Netherlands"}]';

-- USD normalized salary (for cross-currency comparisons)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS salary_min_usd integer;
  COMMENT ON COLUMN jobs.salary_min_usd IS 'Minimum salary in USD (normalized by PL API)';

ALTER TABLE jobs ADD COLUMN IF NOT EXISTS salary_max_usd integer;
  COMMENT ON COLUMN jobs.salary_max_usd IS 'Maximum salary in USD (normalized by PL API)';

ALTER TABLE jobs ADD COLUMN IF NOT EXISTS salary_time_unit text;
  COMMENT ON COLUMN jobs.salary_time_unit IS 'Salary period: yearly, monthly, hourly';

-- Job categories (replaces industry_key on companies)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS categories text[];
  COMMENT ON COLUMN jobs.categories IS 'PredictLeads job categories: ["software_development", "engineering"]';

-- O*NET occupation classification (standardized role taxonomy)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS onet_code text;
  COMMENT ON COLUMN jobs.onet_code IS 'O*NET code: 15-1252.00 (Software Developers)';

ALTER TABLE jobs ADD COLUMN IF NOT EXISTS onet_family text;
  COMMENT ON COLUMN jobs.onet_family IS 'O*NET family: 15-1252 (Software Developers family)';

ALTER TABLE jobs ADD COLUMN IF NOT EXISTS onet_occupation text;
  COMMENT ON COLUMN jobs.onet_occupation IS 'O*NET occupation name: Software Developers';

-- Job lifecycle timestamps
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS first_seen_at timestamptz;
  COMMENT ON COLUMN jobs.first_seen_at IS 'When job first appeared in PL database';


-- ────────────────────────────────────────────────────────────────────────────
-- STEP 3.4: Jobs Table Summary
-- ────────────────────────────────────────────────────────────────────────────
-- KEPT (16 columns): id, company_id, title, description, location, salary_min, 
--                    salary_max, employment_type, seniority, language, source_url,
--                    posted_at, last_seen_at, status, created_at
-- RENAMED (1 column): currency → salary_currency
-- ADDED (9 columns): location_data, salary_min_usd, salary_max_usd, salary_time_unit,
--                    categories, onet_code, onet_family, onet_occupation, first_seen_at
-- TOTAL: 25 columns


-- ============================================================================
-- PART 4: PERFORMANCE INDEXES
-- ============================================================================
-- Create indexes for common query patterns in Stories 3-6

-- Companies: Fast location queries
CREATE INDEX IF NOT EXISTS idx_companies_location_data 
  ON companies USING GIN (location_data);
  
COMMENT ON INDEX idx_companies_location_data IS 
  'GIN index for fast JSONB queries: WHERE location_data @> ''[{"city":"Amsterdam"}]''';

-- Jobs: Fast company+status lookups
CREATE INDEX IF NOT EXISTS idx_jobs_company_id_status 
  ON jobs (company_id, status);
  
COMMENT ON INDEX idx_jobs_company_id_status IS 
  'Composite index for: WHERE company_id = ? AND status = ''open''';

-- Jobs: Fast category-based search (powers ontology translator in Story 3)
CREATE INDEX IF NOT EXISTS idx_jobs_categories 
  ON jobs USING GIN (categories);
  
COMMENT ON INDEX idx_jobs_categories IS 
  'GIN index for: WHERE categories && ARRAY[''software_development'']';

-- Jobs: O*NET family lookups (standardized role matching)
CREATE INDEX IF NOT EXISTS idx_jobs_onet_family 
  ON jobs (onet_family);
  
COMMENT ON INDEX idx_jobs_onet_family IS 
  'Index for role matching: WHERE onet_family = ''15-1252''';

-- Jobs: Seniority filtering
CREATE INDEX IF NOT EXISTS idx_jobs_seniority 
  ON jobs (seniority);
  
COMMENT ON INDEX idx_jobs_seniority IS 
  'Index for: WHERE seniority = ''senior''';

-- Jobs: Fast location queries
CREATE INDEX IF NOT EXISTS idx_jobs_location_data 
  ON jobs USING GIN (location_data);
  
COMMENT ON INDEX idx_jobs_location_data IS 
  'GIN index for: WHERE location_data @> ''[{"city":"Amsterdam"}]''';


-- ============================================================================
-- PART 5: VERIFICATION QUERIES (Run After Migration)
-- ============================================================================
-- Copy these queries and run them AFTER the migration to verify success

/*
-- Verify companies table has exactly 18 columns
SELECT 
  COUNT(*) as total_columns,
  array_agg(column_name ORDER BY ordinal_position) as column_names
FROM information_schema.columns
WHERE table_name = 'companies'
  AND table_schema = 'public';
-- Expected: total_columns = 18


-- Verify jobs table has exactly 25 columns
SELECT 
  COUNT(*) as total_columns,
  array_agg(column_name ORDER BY ordinal_position) as column_names
FROM information_schema.columns
WHERE table_name = 'jobs'
  AND table_schema = 'public';
-- Expected: total_columns = 25


-- Verify new company columns exist
SELECT column_name, data_type 
FROM information_schema.columns
WHERE table_name = 'companies'
  AND column_name IN (
    'company_name_full', 'description_short', 'ticker', 'meta_title',
    'meta_description', 'location_data', 'parent_company_id',
    'subsidiary_company_ids', 'lookalike_company_ids', 'redirects_to'
  )
ORDER BY column_name;
-- Expected: 10 rows


-- Verify new job columns exist
SELECT column_name, data_type 
FROM information_schema.columns
WHERE table_name = 'jobs'
  AND column_name IN (
    'location_data', 'salary_min_usd', 'salary_max_usd', 'salary_time_unit',
    'categories', 'onet_code', 'onet_family', 'onet_occupation', 'first_seen_at'
  )
ORDER BY column_name;
-- Expected: 9 rows


-- Verify old columns are dropped
SELECT column_name 
FROM information_schema.columns
WHERE table_name = 'companies'
  AND column_name IN (
    'industry_key', 'location_key', 'company_type', 'employee_count',
    'work_env_type', 'visa_sponsorship', 'tech_stack', 'active_job_count'
  );
-- Expected: 0 rows (all dropped)


-- Verify indexes were created
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename IN ('companies', 'jobs')
  AND indexname LIKE 'idx_%'
ORDER BY tablename, indexname;
-- Expected: 6 indexes
*/


-- ============================================================================
-- MIGRATION COMPLETE
-- ============================================================================
-- 
-- NEXT STEPS:
--   1. ✅ Migration SQL complete
--   2. ⏭️ DELETE all data: DELETE FROM jobs; DELETE FROM companies;
--   3. ⏭️ Re-import companies: python scripts/sync_companies.py
--   4. ⏭️ Re-import jobs: python scripts/sync_jobs.py
--   5. ⏭️ Run Story 0 tests: pytest test_pipeline_e2e.py::TestStage1Mappers
--
-- SCHEMA SUMMARY:
--   - Companies: 36 → 18 columns (-28 dropped, +10 added)
--   - Jobs: 20 → 25 columns (-4 dropped, +9 added, 1 renamed)
--   - Indexes: 6 new GIN/composite indexes for performance
--   - All data from PredictLeads API (zero derived columns)
--
-- ============================================================================
