-- database/job_seeker_priority_enhancements.sql
-- Additional enhancements for critical job seeker priorities
-- Adds 9 new columns for Job Security, Leadership, and Client Base

-- ============================================
-- JOB SEEKER PRIORITY ENHANCEMENTS - PHASE 2
-- ============================================

-- 1. JOB SECURITY & STABILITY (5 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS financial_health_score DECIMAL(3,1) CHECK (financial_health_score >= 0 AND financial_health_score <= 10);
ALTER TABLE companies ADD COLUMN IF NOT EXISTS recent_layoffs JSONB;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS hiring_trends JSONB;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS funding_status JSONB;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS revenue_stability VARCHAR(20) CHECK (revenue_stability IN ('growing', 'stable', 'declining', 'volatile', 'unknown'));

-- 2. LEADERSHIP & MANAGEMENT (2 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS leadership_style VARCHAR(100);
ALTER TABLE companies ADD COLUMN IF NOT EXISTS management_transparency_score DECIMAL(3,1) CHECK (management_transparency_score >= 0 AND management_transparency_score <= 10);

-- 3. CLIENT BASE & PROJECTS (2 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS notable_clients TEXT[];
ALTER TABLE companies ADD COLUMN IF NOT EXISTS industry_impact_level VARCHAR(20) CHECK (industry_impact_level IN ('local', 'regional', 'national', 'global', 'unknown'));

-- ============================================
-- PERFORMANCE INDEXES
-- ============================================

-- Job Security Indexes
CREATE INDEX IF NOT EXISTS idx_companies_financial_health ON companies(financial_health_score);
CREATE INDEX IF NOT EXISTS idx_companies_revenue_stability ON companies(revenue_stability);

-- Leadership Indexes
CREATE INDEX IF NOT EXISTS idx_companies_leadership_style ON companies(leadership_style);
CREATE INDEX IF NOT EXISTS idx_companies_transparency_score ON companies(management_transparency_score);

-- Client Impact Indexes
CREATE INDEX IF NOT EXISTS idx_companies_notable_clients ON companies USING gin(notable_clients);
CREATE INDEX IF NOT EXISTS idx_companies_impact_level ON companies(industry_impact_level);

-- ============================================
-- HELPER FUNCTIONS
-- ============================================

-- Function to calculate job security score
CREATE OR REPLACE FUNCTION calculate_job_security_score(company_id UUID)
RETURNS DECIMAL(3,1) AS $$
DECLARE
    security_score DECIMAL(3,1) := 0.0;
    financial_score DECIMAL(3,1);
    revenue_status VARCHAR(20);
    layoff_data JSONB;
BEGIN
    SELECT financial_health_score, revenue_stability, recent_layoffs 
    INTO financial_score, revenue_status, layoff_data
    FROM companies WHERE id = company_id;
    
    -- Financial health contributes 40% (0-4 points)
    IF financial_score IS NOT NULL THEN
        security_score := security_score + (financial_score * 0.4);
    END IF;
    
    -- Revenue stability contributes 30% (0-3 points)
    CASE revenue_status
        WHEN 'growing' THEN security_score := security_score + 3.0;
        WHEN 'stable' THEN security_score := security_score + 2.5;
        WHEN 'volatile' THEN security_score := security_score + 1.0;
        WHEN 'declining' THEN security_score := security_score + 0.5;
        ELSE security_score := security_score + 1.5; -- unknown/default
    END CASE;
    
    -- Recent layoffs penalty (up to -2 points)
    IF layoff_data IS NOT NULL AND (layoff_data->>'percentage')::DECIMAL > 10 THEN
        security_score := security_score - 2.0;
    ELSIF layoff_data IS NOT NULL AND (layoff_data->>'percentage')::DECIMAL > 5 THEN
        security_score := security_score - 1.0;
    END IF;
    
    -- Leadership transparency bonus (up to +1.5 points)
    DECLARE transparency_score DECIMAL(3,1);
    BEGIN
        SELECT management_transparency_score INTO transparency_score FROM companies WHERE id = company_id;
        IF transparency_score IS NOT NULL THEN
            security_score := security_score + (transparency_score * 0.15);
        END IF;
    END;
    
    -- Ensure score is between 0 and 10
    security_score := GREATEST(0.0, LEAST(10.0, security_score));
    
    RETURN security_score;
END;
$$ LANGUAGE plpgsql;

-- Function to get companies by job security level
CREATE OR REPLACE FUNCTION get_secure_companies(
    min_security_score DECIMAL DEFAULT 6.0,
    p_limit INTEGER DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    name VARCHAR,
    industry VARCHAR,
    location VARCHAR,
    financial_health_score DECIMAL,
    revenue_stability VARCHAR,
    job_security_score DECIMAL
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        c.industry,
        c.location,
        c.financial_health_score,
        c.revenue_stability,
        calculate_job_security_score(c.id) as job_security_score
    FROM companies c
    WHERE calculate_job_security_score(c.id) >= min_security_score
    ORDER BY calculate_job_security_score(c.id) DESC, c.name
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- Function to get companies by leadership style
CREATE OR REPLACE FUNCTION get_companies_by_leadership(
    preferred_style VARCHAR,
    min_transparency DECIMAL DEFAULT 5.0,
    p_limit INTEGER DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    name VARCHAR,
    industry VARCHAR,
    location VARCHAR,
    leadership_style VARCHAR,
    management_transparency_score DECIMAL
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        c.industry,
        c.location,
        c.leadership_style,
        c.management_transparency_score
    FROM companies c
    WHERE 
        (preferred_style = '' OR c.leadership_style ILIKE '%' || preferred_style || '%')
        AND (c.management_transparency_score IS NULL OR c.management_transparency_score >= min_transparency)
    ORDER BY c.management_transparency_score DESC NULLS LAST, c.name
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- ENHANCED MONITORING VIEW
-- ============================================

-- Update the company enhancement status view
CREATE OR REPLACE VIEW job_seeker_priority_status AS
SELECT 
    COUNT(*) as total_companies,
    COUNT(CASE WHEN financial_health_score IS NOT NULL THEN 1 END) as companies_with_financial_health,
    COUNT(CASE WHEN revenue_stability IS NOT NULL THEN 1 END) as companies_with_revenue_status,
    COUNT(CASE WHEN recent_layoffs IS NOT NULL THEN 1 END) as companies_with_layoff_data,
    COUNT(CASE WHEN hiring_trends IS NOT NULL THEN 1 END) as companies_with_hiring_trends,
    COUNT(CASE WHEN funding_status IS NOT NULL THEN 1 END) as companies_with_funding_info,
    COUNT(CASE WHEN leadership_style IS NOT NULL THEN 1 END) as companies_with_leadership_style,
    COUNT(CASE WHEN management_transparency_score IS NOT NULL THEN 1 END) as companies_with_transparency_score,
    COUNT(CASE WHEN notable_clients IS NOT NULL THEN 1 END) as companies_with_notable_clients,
    COUNT(CASE WHEN industry_impact_level IS NOT NULL THEN 1 END) as companies_with_impact_level,
    ROUND(AVG(calculate_job_security_score(id)), 2) as avg_job_security_score
FROM companies;

-- ============================================
-- VERIFICATION QUERIES
-- ============================================

-- Check new columns were added
SELECT column_name, data_type, is_nullable
FROM information_schema.columns 
WHERE table_name = 'companies' 
AND column_name IN (
    'financial_health_score', 'recent_layoffs', 'hiring_trends', 'funding_status', 'revenue_stability',
    'leadership_style', 'management_transparency_score',
    'notable_clients', 'industry_impact_level'
)
ORDER BY column_name;

-- Check enhancement status
SELECT * FROM job_seeker_priority_status;

-- Test helper functions
SELECT name, calculate_job_security_score(id) as security_score
FROM companies
ORDER BY security_score DESC NULLS LAST
LIMIT 5;