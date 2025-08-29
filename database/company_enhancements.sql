-- database/company_enhancements.sql
-- Company Schema Enhancements for World-Class Career Advice
-- Adds 24 new columns organized into 9 logical categories

-- ============================================
-- SCHEMA ENHANCEMENTS - ADD NEW COLUMNS
-- ============================================

-- 1. Culture & Values (5 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS culture_keywords TEXT[];
ALTER TABLE companies ADD COLUMN IF NOT EXISTS employee_benefits JSONB DEFAULT '{}';
ALTER TABLE companies ADD COLUMN IF NOT EXISTS work_env_type VARCHAR(50) CHECK (work_env_type IN ('remote', 'hybrid', 'onsite', 'flexible'));
ALTER TABLE companies ADD COLUMN IF NOT EXISTS review_scores JSONB DEFAULT '{}';
ALTER TABLE companies ADD COLUMN IF NOT EXISTS mission_statement TEXT;

-- 2. Compensation & Career Paths (4 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS common_roles TEXT[];
ALTER TABLE companies ADD COLUMN IF NOT EXISTS salary_ranges JSONB DEFAULT '{}';
ALTER TABLE companies ADD COLUMN IF NOT EXISTS career_growth VARCHAR(50) CHECK (career_growth IN ('rapid', 'lateral', 'structured', 'limited'));
ALTER TABLE companies ADD COLUMN IF NOT EXISTS learning_development TEXT;

-- 3. Diversity, ESG, Social Impact (3 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS esg_score DECIMAL(3,2) CHECK (esg_score >= 0 AND esg_score <= 10);
ALTER TABLE companies ADD COLUMN IF NOT EXISTS diversity_inclusion JSONB DEFAULT '{}';
ALTER TABLE companies ADD COLUMN IF NOT EXISTS impact_summary TEXT;

-- 4. Hiring Process & Interview Experience (2 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS hiring_process TEXT[];
ALTER TABLE companies ADD COLUMN IF NOT EXISTS interview_experience_rating DECIMAL(3,2) CHECK (interview_experience_rating >= 0 AND interview_experience_rating <= 5);

-- 5. Perks (Beyond Standard Benefits) (1 column)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS perks TEXT[];

-- 6. Tech Stack/Engineering Details (2 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS tech_stack TEXT[];
ALTER TABLE companies ADD COLUMN IF NOT EXISTS engineering_culture TEXT[];

-- 7. Profile & Q&A Support (2 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS faq_links TEXT[];
ALTER TABLE companies ADD COLUMN IF NOT EXISTS profile_fit_tags TEXT[];

-- 8. Location/Remote Details (2 columns)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS remote_policy VARCHAR(100);
ALTER TABLE companies ADD COLUMN IF NOT EXISTS relocation_support VARCHAR(50) CHECK (relocation_support IN ('yes', 'no', 'visa_sponsorship', 'eu_only', 'conditional'));

-- 9. Recent News & Updates (1 column)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS news_links JSONB DEFAULT '[]';

-- ============================================
-- INDEXES FOR ENHANCED SEARCH PERFORMANCE
-- ============================================

-- Culture and work environment indexes
CREATE INDEX IF NOT EXISTS idx_companies_culture_keywords ON companies USING gin(culture_keywords);
CREATE INDEX IF NOT EXISTS idx_companies_work_env_type ON companies(work_env_type);
CREATE INDEX IF NOT EXISTS idx_companies_career_growth ON companies(career_growth);

-- Role and skills indexes  
CREATE INDEX IF NOT EXISTS idx_companies_common_roles ON companies USING gin(common_roles);
CREATE INDEX IF NOT EXISTS idx_companies_tech_stack ON companies USING gin(tech_stack);
CREATE INDEX IF NOT EXISTS idx_companies_engineering_culture ON companies USING gin(engineering_culture);

-- Benefits and perks indexes
CREATE INDEX IF NOT EXISTS idx_companies_perks ON companies USING gin(perks);
CREATE INDEX IF NOT EXISTS idx_companies_profile_fit_tags ON companies USING gin(profile_fit_tags);

-- Hiring and remote work indexes
CREATE INDEX IF NOT EXISTS idx_companies_hiring_process ON companies USING gin(hiring_process);
CREATE INDEX IF NOT EXISTS idx_companies_remote_policy ON companies(remote_policy);
CREATE INDEX IF NOT EXISTS idx_companies_relocation_support ON companies(relocation_support);

-- Quality and rating indexes
CREATE INDEX IF NOT EXISTS idx_companies_esg_score ON companies(esg_score);
CREATE INDEX IF NOT EXISTS idx_companies_interview_rating ON companies(interview_experience_rating);

-- Full-text search indexes for new text fields
CREATE INDEX IF NOT EXISTS idx_companies_mission_fts ON companies USING gin(to_tsvector('english', mission_statement));
CREATE INDEX IF NOT EXISTS idx_companies_learning_fts ON companies USING gin(to_tsvector('english', learning_development));
CREATE INDEX IF NOT EXISTS idx_companies_impact_fts ON companies USING gin(to_tsvector('english', impact_summary));

-- ============================================
-- ENHANCED SEARCH FUNCTION
-- ============================================

-- Drop existing function to recreate with new parameters
DROP FUNCTION IF EXISTS search_companies(TEXT, TEXT, TEXT, TEXT, INTEGER, INTEGER);

-- Enhanced company search function with new filtering capabilities
CREATE OR REPLACE FUNCTION search_companies_enhanced(
    p_query TEXT DEFAULT '',
    p_industry TEXT DEFAULT '',
    p_location TEXT DEFAULT '',
    p_company_type TEXT DEFAULT '',
    p_work_env_type TEXT DEFAULT '',
    p_career_growth TEXT DEFAULT '',
    p_remote_policy TEXT DEFAULT '',
    p_culture_keywords TEXT[] DEFAULT ARRAY[]::TEXT[],
    p_required_skills TEXT[] DEFAULT ARRAY[]::TEXT[],
    p_profile_fit_tags TEXT[] DEFAULT ARRAY[]::TEXT[],
    p_min_esg_score DECIMAL DEFAULT 0,
    p_min_interview_rating DECIMAL DEFAULT 0,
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
    work_env_type VARCHAR,
    culture_keywords TEXT[],
    common_roles TEXT[],
    tech_stack TEXT[],
    perks TEXT[],
    remote_policy VARCHAR,
    esg_score DECIMAL,
    interview_experience_rating DECIMAL,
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
        c.work_env_type,
        c.culture_keywords,
        c.common_roles,
        c.tech_stack,
        c.perks,
        c.remote_policy,
        c.esg_score,
        c.interview_experience_rating,
        -- Enhanced relevance scoring
        CASE 
            WHEN p_query != '' THEN 
                ts_rank(
                    to_tsvector('english', 
                        c.name || ' ' || 
                        COALESCE(c.description, '') || ' ' || 
                        COALESCE(c.mission_statement, '') || ' ' ||
                        COALESCE(c.impact_summary, '')
                    ), 
                    plainto_tsquery('english', p_query)
                ) +
                -- Boost for culture keyword matches
                CASE WHEN c.culture_keywords && p_culture_keywords THEN 0.5 ELSE 0 END +
                -- Boost for skill matches
                CASE WHEN c.required_skills && p_required_skills THEN 0.3 ELSE 0 END +
                -- Boost for profile fit matches
                CASE WHEN c.profile_fit_tags && p_profile_fit_tags THEN 0.4 ELSE 0 END
            ELSE 1.0
        END as relevance_score
    FROM companies c
    WHERE 
        -- Basic filters
        (p_query = '' OR to_tsvector('english', 
            c.name || ' ' || 
            COALESCE(c.description, '') || ' ' || 
            COALESCE(c.mission_statement, '') || ' ' ||
            COALESCE(c.impact_summary, '')
        ) @@ plainto_tsquery('english', p_query))
        AND (p_industry = '' OR c.industry ILIKE '%' || p_industry || '%')
        AND (p_location = '' OR c.location ILIKE '%' || p_location || '%')
        AND (p_company_type = '' OR c.company_type = p_company_type)
        
        -- Enhanced filters
        AND (p_work_env_type = '' OR c.work_env_type = p_work_env_type)
        AND (p_career_growth = '' OR c.career_growth = p_career_growth)
        AND (p_remote_policy = '' OR c.remote_policy ILIKE '%' || p_remote_policy || '%')
        
        -- Array-based filters
        AND (array_length(p_culture_keywords, 1) IS NULL OR c.culture_keywords && p_culture_keywords)
        AND (array_length(p_required_skills, 1) IS NULL OR c.required_skills && p_required_skills)
        AND (array_length(p_profile_fit_tags, 1) IS NULL OR c.profile_fit_tags && p_profile_fit_tags)
        
        -- Quality filters
        AND (c.esg_score IS NULL OR c.esg_score >= p_min_esg_score)
        AND (c.interview_experience_rating IS NULL OR c.interview_experience_rating >= p_min_interview_rating)
        
    ORDER BY relevance_score DESC, c.name
    LIMIT p_limit OFFSET p_offset;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- HELPER FUNCTIONS FOR DATA MANAGEMENT
-- ============================================

-- Function to get companies by culture fit
CREATE OR REPLACE FUNCTION get_companies_by_culture(
    p_culture_keywords TEXT[],
    p_limit INTEGER DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    name VARCHAR,
    industry VARCHAR,
    culture_keywords TEXT[],
    work_env_type VARCHAR,
    perks TEXT[],
    culture_match_count INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        c.industry,
        c.culture_keywords,
        c.work_env_type,
        c.perks,
        (
            SELECT COUNT(*)::INTEGER
            FROM unnest(c.culture_keywords) AS keyword
            WHERE keyword = ANY(p_culture_keywords)
        ) as culture_match_count
    FROM companies c
    WHERE c.culture_keywords && p_culture_keywords
    ORDER BY culture_match_count DESC, c.name
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- Function to get companies by role compatibility
CREATE OR REPLACE FUNCTION get_companies_by_role(
    p_target_role TEXT,
    p_skills TEXT[] DEFAULT ARRAY[]::TEXT[],
    p_limit INTEGER DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    name VARCHAR,
    industry VARCHAR,
    common_roles TEXT[],
    required_skills TEXT[],
    tech_stack TEXT[],
    career_growth VARCHAR,
    role_match BOOLEAN,
    skill_match_count INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        c.industry,
        c.common_roles,
        c.required_skills,
        c.tech_stack,
        c.career_growth,
        (c.common_roles @> ARRAY[p_target_role] OR 
         EXISTS (
             SELECT 1 FROM unnest(c.common_roles) AS role 
             WHERE role ILIKE '%' || p_target_role || '%'
         )) as role_match,
        (
            SELECT COUNT(*)::INTEGER
            FROM unnest(c.required_skills) AS skill
            WHERE skill = ANY(p_skills)
        ) as skill_match_count
    FROM companies c
    WHERE 
        c.common_roles @> ARRAY[p_target_role] OR 
        EXISTS (
            SELECT 1 FROM unnest(c.common_roles) AS role 
            WHERE role ILIKE '%' || p_target_role || '%'
        ) OR
        (array_length(p_skills, 1) > 0 AND c.required_skills && p_skills)
    ORDER BY role_match DESC, skill_match_count DESC, c.name
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- Function to get remote-friendly companies
CREATE OR REPLACE FUNCTION get_remote_friendly_companies(
    p_remote_preference TEXT DEFAULT 'remote',
    p_location TEXT DEFAULT '',
    p_limit INTEGER DEFAULT 10
)
RETURNS TABLE (
    id UUID,
    name VARCHAR,
    industry VARCHAR,
    location VARCHAR,
    work_env_type VARCHAR,
    remote_policy VARCHAR,
    relocation_support VARCHAR,
    perks TEXT[]
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        c.id,
        c.name,
        c.industry,
        c.location,
        c.work_env_type,
        c.remote_policy,
        c.relocation_support,
        c.perks
    FROM companies c
    WHERE 
        (p_remote_preference = 'remote' AND (c.work_env_type IN ('remote', 'hybrid', 'flexible') OR c.remote_policy ILIKE '%remote%')) OR
        (p_remote_preference = 'hybrid' AND (c.work_env_type IN ('hybrid', 'flexible') OR c.remote_policy ILIKE '%hybrid%')) OR
        (p_remote_preference = 'onsite' AND (c.work_env_type = 'onsite' OR c.remote_policy IS NULL))
        AND (p_location = '' OR c.location ILIKE '%' || p_location || '%')
    ORDER BY 
        CASE 
            WHEN c.work_env_type = p_remote_preference THEN 1
            WHEN c.work_env_type = 'flexible' THEN 2
            ELSE 3
        END,
        c.name
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- DATA VALIDATION FUNCTIONS
-- ============================================

-- Function to validate company data completeness
CREATE OR REPLACE FUNCTION calculate_company_completeness(company_id UUID)
RETURNS DECIMAL(3,2) AS $$
DECLARE
    total_fields INTEGER := 20;  -- Core fields for completeness calculation
    filled_fields INTEGER := 0;
    company_record companies%ROWTYPE;
BEGIN
    SELECT * INTO company_record FROM companies WHERE id = company_id;
    
    -- Basic information
    IF company_record.name IS NOT NULL AND company_record.name != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.industry IS NOT NULL AND company_record.industry != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.location IS NOT NULL AND company_record.location != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.description IS NOT NULL AND company_record.description != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.website IS NOT NULL AND company_record.website != '' THEN filled_fields := filled_fields + 1; END IF;
    
    -- Enhanced fields
    IF company_record.culture_keywords IS NOT NULL AND array_length(company_record.culture_keywords, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.work_env_type IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.common_roles IS NOT NULL AND array_length(company_record.common_roles, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.required_skills IS NOT NULL AND array_length(company_record.required_skills, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.tech_stack IS NOT NULL AND array_length(company_record.tech_stack, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    
    -- Additional quality indicators
    IF company_record.mission_statement IS NOT NULL AND company_record.mission_statement != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.career_growth IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.remote_policy IS NOT NULL AND company_record.remote_policy != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.perks IS NOT NULL AND array_length(company_record.perks, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.hiring_process IS NOT NULL AND array_length(company_record.hiring_process, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    
    -- Quality scores
    IF company_record.esg_score IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.interview_experience_rating IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.learning_development IS NOT NULL AND company_record.learning_development != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.impact_summary IS NOT NULL AND company_record.impact_summary != '' THEN filled_fields := filled_fields + 1; END IF;
    IF company_record.profile_fit_tags IS NOT NULL AND array_length(company_record.profile_fit_tags, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    
    RETURN (filled_fields::DECIMAL / total_fields::DECIMAL);
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- MIGRATION VERIFICATION
-- ============================================

-- Create a view to check enhancement status
CREATE OR REPLACE VIEW company_enhancement_status AS
SELECT 
    COUNT(*) as total_companies,
    COUNT(culture_keywords) as companies_with_culture,
    COUNT(work_env_type) as companies_with_work_env,
    COUNT(common_roles) as companies_with_roles,
    COUNT(tech_stack) as companies_with_tech_stack,
    COUNT(perks) as companies_with_perks,
    COUNT(remote_policy) as companies_with_remote_policy,
    COUNT(esg_score) as companies_with_esg,
    COUNT(interview_experience_rating) as companies_with_interview_rating,
    ROUND(AVG(calculate_company_completeness(id)), 2) as avg_completeness_score
FROM companies;

-- ============================================
-- COMMENTS AND DOCUMENTATION
-- ============================================

COMMENT ON COLUMN companies.culture_keywords IS 'Array of culture descriptors like collaborative, fast-paced, diverse';
COMMENT ON COLUMN companies.employee_benefits IS 'JSONB structure for benefits like {"healthcare": true, "visa_support": true}';
COMMENT ON COLUMN companies.work_env_type IS 'Work environment type: remote, hybrid, onsite, flexible';
COMMENT ON COLUMN companies.review_scores IS 'JSONB with ratings like {"glassdoor": 4.2, "blind": 3.8}';
COMMENT ON COLUMN companies.mission_statement IS 'Company mission or values statement';

COMMENT ON COLUMN companies.common_roles IS 'Array of typical roles hired like ["Software Engineer", "Product Manager"]';
COMMENT ON COLUMN companies.salary_ranges IS 'JSONB with role-based salary ranges like {"Software Engineer": {"min": 80000, "max": 120000}}';
COMMENT ON COLUMN companies.career_growth IS 'Career growth pattern: rapid, lateral, structured, limited';
COMMENT ON COLUMN companies.learning_development IS 'Description of training, mentorship, upskilling opportunities';

COMMENT ON COLUMN companies.esg_score IS 'Environmental, Social, Governance score (0-10)';
COMMENT ON COLUMN companies.diversity_inclusion IS 'JSONB with D&I metrics and initiatives';
COMMENT ON COLUMN companies.impact_summary IS 'Description of social impact and company values in action';

COMMENT ON COLUMN companies.hiring_process IS 'Array of hiring process elements like ["Technical interviews", "Case studies"]';
COMMENT ON COLUMN companies.interview_experience_rating IS 'Average candidate rating of interview experience (0-5)';

COMMENT ON COLUMN companies.perks IS 'Array of additional perks like ["free lunches", "gym membership", "mental health resources"]';

COMMENT ON COLUMN companies.tech_stack IS 'Array of technologies used like ["React", "Node.js", "PostgreSQL"]';
COMMENT ON COLUMN companies.engineering_culture IS 'Array of engineering practices like ["Agile", "Test-driven", "Open source"]';

COMMENT ON COLUMN companies.faq_links IS 'Array of URLs to company FAQs and resources';
COMMENT ON COLUMN companies.profile_fit_tags IS 'Array of profile matching tags like ["entry-level friendly", "career-switchers"]';

COMMENT ON COLUMN companies.remote_policy IS 'Detailed remote work policy description';
COMMENT ON COLUMN companies.relocation_support IS 'Type of relocation support: yes, no, visa_sponsorship, eu_only, conditional';

COMMENT ON COLUMN companies.news_links IS 'JSONB array of recent news with timestamps like [{"url": "...", "title": "...", "date": "2024-01-01"}]';