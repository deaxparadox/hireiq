-- database/004_add_ontology_keys.sql
-- Phase 1: Add canonical key columns for ontology-based retrieval
-- Safe migration: additive only, no breaking changes

-- ============================================
-- ADD KEY COLUMNS TO COMPANIES TABLE
-- ============================================

-- Industry key (single value - most companies have one primary industry)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS industry_key VARCHAR(100);

-- Location key (single value - normalized location)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS location_key VARCHAR(100);

-- Profession keys (array - companies may hire for multiple professions)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS profession_keys TEXT[];

-- Skill IDs (array - maps to skills.json SK### format)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS skill_ids TEXT[];

-- Language keys (array - working languages)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS language_keys TEXT[];

-- Career level key (single value - typical seniority level)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS career_level_key VARCHAR(20);

-- ============================================
-- ADD INDEXES FOR KEY-BASED QUERIES
-- ============================================

-- B-tree indexes for single-value equality lookups
CREATE INDEX IF NOT EXISTS idx_companies_industry_key ON companies(industry_key);
CREATE INDEX IF NOT EXISTS idx_companies_location_key ON companies(location_key);
CREATE INDEX IF NOT EXISTS idx_companies_career_level_key ON companies(career_level_key);

-- GIN indexes for array overlap queries (&&)
CREATE INDEX IF NOT EXISTS idx_companies_profession_keys ON companies USING GIN(profession_keys);
CREATE INDEX IF NOT EXISTS idx_companies_skill_ids ON companies USING GIN(skill_ids);
CREATE INDEX IF NOT EXISTS idx_companies_language_keys ON companies USING GIN(language_keys);

-- Composite indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_companies_industry_location_key
    ON companies(industry_key, location_key);
CREATE INDEX IF NOT EXISTS idx_companies_industry_key_type
    ON companies(industry_key, company_type);

-- ============================================
-- COMMENTS FOR DOCUMENTATION
-- ============================================

COMMENT ON COLUMN companies.industry_key IS 'Canonical industry key from ontology (e.g., finance_insurance)';
COMMENT ON COLUMN companies.location_key IS 'Canonical location key from ontology (e.g., amsterdam_region)';
COMMENT ON COLUMN companies.profession_keys IS 'Array of canonical profession keys';
COMMENT ON COLUMN companies.skill_ids IS 'Array of skill IDs in SK### format';
COMMENT ON COLUMN companies.language_keys IS 'Array of language keys (e.g., english, dutch)';
COMMENT ON COLUMN companies.career_level_key IS 'Typical career level (IC1-IC6, M1-M6)';

-- ============================================
-- MIGRATION NOTES
-- ============================================
--
-- After running this migration:
-- 1. Run backfill script to populate keys from existing labels
-- 2. Update ingestion to dual-write keys
-- 3. Update search to use key-based queries
-- 4. Monitor fallback rate
-- 5. Remove fallback when coverage > 95%
