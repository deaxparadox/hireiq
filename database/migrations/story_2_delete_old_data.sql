-- ============================================================================
-- Story 2: Delete Old Data (Step 2 of Migration)
-- ============================================================================
--
-- PURPOSE:
--   Delete all existing data from companies and jobs tables after schema
--   migration. This data is stale/incorrect and will be re-imported using
--   the fixed mappers from Story 1.
--
-- ⚠️ WARNING: This is DESTRUCTIVE. All data will be deleted.
--
-- WHEN TO RUN:
--   ONLY run this AFTER running story_2_migrate_to_predictleads_schema.sql
--
-- EXECUTION:
--   Run this in Supabase SQL Editor
--
-- ============================================================================

-- Delete all jobs first (has foreign key to companies)
DELETE FROM jobs;

-- Delete all companies
DELETE FROM companies;

-- Verify deletion
SELECT 
  (SELECT COUNT(*) FROM companies) as companies_count,
  (SELECT COUNT(*) FROM jobs) as jobs_count;
-- Expected: companies_count = 0, jobs_count = 0

-- ============================================================================
-- DATA DELETED
-- ============================================================================
--
-- NEXT STEPS:
--   1. ✅ Old data deleted
--   2. ⏭️ Re-import companies: python scripts/sync_companies.py
--   3. ⏭️ Re-import jobs: python scripts/sync_jobs.py
--   4. ⏭️ Verify data quality (see story_2_verify_data.sql)
--
-- ============================================================================
