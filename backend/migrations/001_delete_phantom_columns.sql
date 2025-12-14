-- ============================================
-- MIGRATION: Delete Phantom Columns
-- ============================================
-- Date: December 2024
-- Description: Remove 19 unused columns from companies table
--
-- Run this in Supabase SQL Editor:
-- Dashboard -> SQL Editor -> New Query
-- ============================================

-- 19 phantom columns to delete (no longer used by code)
ALTER TABLE companies DROP COLUMN IF EXISTS career_growth;
ALTER TABLE companies DROP COLUMN IF EXISTS compensation_competitiveness_score;
ALTER TABLE companies DROP COLUMN IF EXISTS competitor_intel;
ALTER TABLE companies DROP COLUMN IF EXISTS employee_benefits;
ALTER TABLE companies DROP COLUMN IF EXISTS engineering_culture;
ALTER TABLE companies DROP COLUMN IF EXISTS flexibility;
ALTER TABLE companies DROP COLUMN IF EXISTS functions;
ALTER TABLE companies DROP COLUMN IF EXISTS headcount_growth_rate;
ALTER TABLE companies DROP COLUMN IF EXISTS hiring_intent_score;
ALTER TABLE companies DROP COLUMN IF EXISTS hiring_process;
ALTER TABLE companies DROP COLUMN IF EXISTS hiring_trends;
ALTER TABLE companies DROP COLUMN IF EXISTS hiring_urgency_indicators;
ALTER TABLE companies DROP COLUMN IF EXISTS layoff_risk_score;
ALTER TABLE companies DROP COLUMN IF EXISTS market_position;
ALTER TABLE companies DROP COLUMN IF EXISTS overall_sentiment;
ALTER TABLE companies DROP COLUMN IF EXISTS posting_frequency_30d;
ALTER TABLE companies DROP COLUMN IF EXISTS recent_job_postings;
ALTER TABLE companies DROP COLUMN IF EXISTS skills_fingerprint;
ALTER TABLE companies DROP COLUMN IF EXISTS unique_value_props;

-- ============================================
-- VERIFICATION QUERY
-- ============================================
-- Run this after the migration to verify columns were deleted:

SELECT column_name
FROM information_schema.columns
WHERE table_name = 'companies'
ORDER BY ordinal_position;

-- Expected: 29 columns remaining (was 48)
