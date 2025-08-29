-- database/rollback_company_enhancements.sql
-- Rollback script for company_enhancements.sql
-- USE WITH CAUTION: This will remove all enhanced company data

-- ============================================
-- ROLLBACK WARNING
-- ============================================
-- This script will permanently delete all data in the enhanced columns.
-- Make sure to backup your data before running this script.
-- 
-- To backup: pg_dump -h your_host -U your_user -d your_database > backup.sql
-- ============================================

-- Drop enhanced indexes first
DROP INDEX IF EXISTS idx_companies_culture_keywords;
DROP INDEX IF EXISTS idx_companies_work_env_type;
DROP INDEX IF EXISTS idx_companies_career_growth;
DROP INDEX IF EXISTS idx_companies_common_roles;
DROP INDEX IF EXISTS idx_companies_tech_stack;
DROP INDEX IF EXISTS idx_companies_engineering_culture;
DROP INDEX IF EXISTS idx_companies_perks;
DROP INDEX IF EXISTS idx_companies_profile_fit_tags;
DROP INDEX IF EXISTS idx_companies_hiring_process;
DROP INDEX IF EXISTS idx_companies_remote_policy;
DROP INDEX IF EXISTS idx_companies_relocation_support;
DROP INDEX IF EXISTS idx_companies_esg_score;
DROP INDEX IF EXISTS idx_companies_interview_rating;
DROP INDEX IF EXISTS idx_companies_mission_fts;
DROP INDEX IF EXISTS idx_companies_learning_fts;
DROP INDEX IF EXISTS idx_companies_impact_fts;

-- Drop enhanced view FIRST (it depends on functions)
DROP VIEW IF EXISTS company_enhancement_status;

-- Now drop enhanced functions (order matters due to dependencies)
DROP FUNCTION IF EXISTS search_companies_enhanced(TEXT, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT, TEXT[], TEXT[], TEXT[], DECIMAL, DECIMAL, INTEGER, INTEGER);
DROP FUNCTION IF EXISTS get_companies_by_culture(TEXT[], INTEGER);
DROP FUNCTION IF EXISTS get_companies_by_role(TEXT, TEXT[], INTEGER);
DROP FUNCTION IF EXISTS get_remote_friendly_companies(TEXT, TEXT, INTEGER);
DROP FUNCTION IF EXISTS calculate_company_completeness(UUID);

-- Remove enhanced columns (in reverse order of dependencies)
-- 9. Recent News & Updates
ALTER TABLE companies DROP COLUMN IF EXISTS news_links;

-- 8. Location/Remote Details
ALTER TABLE companies DROP COLUMN IF EXISTS relocation_support;
ALTER TABLE companies DROP COLUMN IF EXISTS remote_policy;

-- 7. Profile & Q&A Support
ALTER TABLE companies DROP COLUMN IF EXISTS profile_fit_tags;
ALTER TABLE companies DROP COLUMN IF EXISTS faq_links;

-- 6. Tech Stack/Engineering Details
ALTER TABLE companies DROP COLUMN IF EXISTS engineering_culture;
ALTER TABLE companies DROP COLUMN IF EXISTS tech_stack;

-- 5. Perks (Beyond Standard Benefits)
ALTER TABLE companies DROP COLUMN IF EXISTS perks;

-- 4. Hiring Process & Interview Experience
ALTER TABLE companies DROP COLUMN IF EXISTS interview_experience_rating;
ALTER TABLE companies DROP COLUMN IF EXISTS hiring_process;

-- 3. Diversity, ESG, Social Impact
ALTER TABLE companies DROP COLUMN IF EXISTS impact_summary;
ALTER TABLE companies DROP COLUMN IF EXISTS diversity_inclusion;
ALTER TABLE companies DROP COLUMN IF EXISTS esg_score;

-- 2. Compensation & Career Paths
ALTER TABLE companies DROP COLUMN IF EXISTS learning_development;
ALTER TABLE companies DROP COLUMN IF EXISTS career_growth;
ALTER TABLE companies DROP COLUMN IF EXISTS salary_ranges;
ALTER TABLE companies DROP COLUMN IF EXISTS common_roles;

-- 1. Culture & Values
ALTER TABLE companies DROP COLUMN IF EXISTS mission_statement;
ALTER TABLE companies DROP COLUMN IF EXISTS review_scores;
ALTER TABLE companies DROP COLUMN IF EXISTS work_env_type;
ALTER TABLE companies DROP COLUMN IF EXISTS employee_benefits;
ALTER TABLE companies DROP COLUMN IF EXISTS culture_keywords;

-- Recreate original search function if it existed
CREATE OR REPLACE FUNCTION search_companies(
    p_query TEXT DEFAULT '',
    p_industry TEXT DEFAULT '',
    p_location TEXT DEFAULT '',
    p_company_type TEXT DEFAULT '',
    p_limit INTEGER DEFAULT 10,
    p_offset INTEGER DEFAULT 0
)
RETURNS TABLE (
    id UUID,
    name VARCHAR,
    industry VARCHAR,
    location VARCHAR,
    company_type VARCHAR,
    description TEXT,
    relevance_score REAL
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        c.industry,
        c.location,
        c.company_type,
        c.description,
        CASE 
            WHEN p_query != '' THEN 
                ts_rank(to_tsvector('english', c.name || ' ' || COALESCE(c.description, '')), plainto_tsquery('english', p_query))
            ELSE 1.0
        END as relevance_score
    FROM companies c
    WHERE 
        (p_query = '' OR to_tsvector('english', c.name || ' ' || COALESCE(c.description, '')) @@ plainto_tsquery('english', p_query))
        AND (p_industry = '' OR c.industry ILIKE '%' || p_industry || '%')
        AND (p_location = '' OR c.location ILIKE '%' || p_location || '%')
        AND (p_company_type = '' OR c.company_type = p_company_type)
    ORDER BY relevance_score DESC, c.name
    LIMIT p_limit OFFSET p_offset;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- ROLLBACK VERIFICATION
-- ============================================

-- Check that columns were removed
SELECT column_name 
FROM information_schema.columns 
WHERE table_name = 'companies' 
AND column_name IN (
    'culture_keywords', 'employee_benefits', 'work_env_type', 'review_scores', 'mission_statement',
    'common_roles', 'salary_ranges', 'career_growth', 'learning_development',
    'esg_score', 'diversity_inclusion', 'impact_summary',
    'hiring_process', 'interview_experience_rating',
    'perks', 'tech_stack', 'engineering_culture',
    'faq_links', 'profile_fit_tags',
    'remote_policy', 'relocation_support',
    'news_links'
);

-- This query should return empty if rollback was successful