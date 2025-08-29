-- database/rollback_job_seeker_priorities.sql
-- Rollback script for job_seeker_priority_enhancements.sql
-- USE WITH CAUTION: This will remove all job security, leadership, and client data

-- ============================================
-- ROLLBACK WARNING
-- ============================================
-- This script will permanently delete all data in these new columns:
-- - financial_health_score, recent_layoffs, hiring_trends, funding_status, revenue_stability
-- - leadership_style, management_transparency_score
-- - notable_clients, industry_impact_level
--
-- Make sure to backup your data before running this script.
-- To backup: pg_dump -h your_host -U your_user -d your_database > backup.sql
-- ============================================

-- Drop indexes first
DROP INDEX IF EXISTS idx_companies_financial_health;
DROP INDEX IF EXISTS idx_companies_revenue_stability;
DROP INDEX IF EXISTS idx_companies_leadership_style;
DROP INDEX IF EXISTS idx_companies_transparency_score;
DROP INDEX IF EXISTS idx_companies_notable_clients;
DROP INDEX IF EXISTS idx_companies_impact_level;

-- Drop enhanced view FIRST (it depends on functions)
DROP VIEW IF EXISTS job_seeker_priority_status;

-- Drop enhanced functions (order matters due to dependencies)
DROP FUNCTION IF EXISTS get_companies_by_leadership(VARCHAR, DECIMAL, INTEGER);
DROP FUNCTION IF EXISTS get_secure_companies(DECIMAL, INTEGER);
DROP FUNCTION IF EXISTS calculate_job_security_score(UUID);

-- Remove job seeker priority columns
-- 3. CLIENT BASE & PROJECTS
ALTER TABLE companies DROP COLUMN IF EXISTS industry_impact_level;
ALTER TABLE companies DROP COLUMN IF EXISTS notable_clients;

-- 2. LEADERSHIP & MANAGEMENT
ALTER TABLE companies DROP COLUMN IF EXISTS management_transparency_score;
ALTER TABLE companies DROP COLUMN IF EXISTS leadership_style;

-- 1. JOB SECURITY & STABILITY
ALTER TABLE companies DROP COLUMN IF EXISTS revenue_stability;
ALTER TABLE companies DROP COLUMN IF EXISTS funding_status;
ALTER TABLE companies DROP COLUMN IF EXISTS hiring_trends;
ALTER TABLE companies DROP COLUMN IF EXISTS recent_layoffs;
ALTER TABLE companies DROP COLUMN IF EXISTS financial_health_score;

-- ============================================
-- ROLLBACK VERIFICATION
-- ============================================

-- Check that columns were removed
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'companies' 
AND column_name IN (
    'financial_health_score', 'recent_layoffs', 'hiring_trends', 'funding_status', 'revenue_stability',
    'leadership_style', 'management_transparency_score',
    'notable_clients', 'industry_impact_level'
);

-- This query should return empty if rollback was successful