-- database/012_profile_schema_cleanup.sql
-- Profile schema migration: 37 columns → 29 columns
-- Run AFTER backup. Drops 14 low-value columns, renames 1, adds 5.
-- Story 2 from DEVELOPER_SPRINT_PLAN_1.txt

-- ============================================
-- STEP 1: DROP 14 COLUMNS (IF EXISTS)
-- ============================================

ALTER TABLE user_profiles
  DROP COLUMN IF EXISTS personality_type,
  DROP COLUMN IF EXISTS communication_style,
  DROP COLUMN IF EXISTS teamwork_leadership,
  DROP COLUMN IF EXISTS adaptability_creativity,
  DROP COLUMN IF EXISTS work_life_balance_priority,
  DROP COLUMN IF EXISTS tech_stack_priority,
  DROP COLUMN IF EXISTS diversity_inclusion_priority,
  DROP COLUMN IF EXISTS purpose_culture_priority,
  DROP COLUMN IF EXISTS location_flexibility_priority,
  DROP COLUMN IF EXISTS min_salary_parttime,
  DROP COLUMN IF EXISTS preferred_hours_per_week,
  DROP COLUMN IF EXISTS resume_certifications,
  DROP COLUMN IF EXISTS confidence_scores,
  DROP COLUMN IF EXISTS role;

-- ============================================
-- STEP 2: RENAME career_growth_priority → career_priority
-- ============================================

ALTER TABLE user_profiles
  RENAME COLUMN career_growth_priority TO career_priority;

-- Ensure type is text (values: "growth" / "stability" / "balanced")
ALTER TABLE user_profiles
  ALTER COLUMN career_priority TYPE TEXT USING career_priority::TEXT;

-- ============================================
-- STEP 3: ADD 5 NEW COLUMNS
-- ============================================

ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS target_salary INTEGER CHECK (target_salary IS NULL OR target_salary >= 0);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS deal_breakers JSONB DEFAULT '[]';
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS remote_preference VARCHAR(20) CHECK (remote_preference IS NULL OR remote_preference IN ('remote', 'hybrid', 'onsite', 'flexible'));
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS quantified_achievements JSONB DEFAULT '[]';
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS professional_summary TEXT;

-- ============================================
-- STEP 4: UPDATE PROFILE COMPLETENESS FUNCTION
-- 20 profile fields counted for completeness (post-migration schema)
-- ============================================

CREATE OR REPLACE FUNCTION calculate_profile_completeness(profile_id UUID)
RETURNS DECIMAL(3,2) AS $$
DECLARE
    total_fields INTEGER := 20;
    filled_fields INTEGER := 0;
    profile_record user_profiles%ROWTYPE;
BEGIN
    SELECT * INTO profile_record FROM user_profiles WHERE id = profile_id;

    -- Career / role (2)
    IF profile_record.current_role IS NOT NULL AND profile_record.current_role != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.target_role IS NOT NULL AND profile_record.target_role != '' THEN filled_fields := filled_fields + 1; END IF;

    -- Target (3)
    IF profile_record.target_industry IS NOT NULL AND profile_record.target_industry != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.target_company_type IS NOT NULL AND profile_record.target_company_type != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.target_location IS NOT NULL AND profile_record.target_location != '' THEN filled_fields := filled_fields + 1; END IF;

    -- Compensation & availability (4)
    IF profile_record.min_salary_fulltime IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.target_salary IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.availability_to_start IS NOT NULL AND profile_record.availability_to_start != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.remote_preference IS NOT NULL AND profile_record.remote_preference != '' THEN filled_fields := filled_fields + 1; END IF;

    -- Preferences (3)
    IF profile_record.visa_sponsorship_required IS NOT NULL AND profile_record.visa_sponsorship_required != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.working_language_pref IS NOT NULL AND profile_record.working_language_pref != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.career_priority IS NOT NULL AND profile_record.career_priority != '' THEN filled_fields := filled_fields + 1; END IF;

    -- Deal breakers (1) – count if non-empty array
    IF profile_record.deal_breakers IS NOT NULL AND jsonb_array_length(profile_record.deal_breakers) > 0 THEN filled_fields := filled_fields + 1; END IF;

    -- Resume (5)
    IF profile_record.resume_full_name IS NOT NULL AND profile_record.resume_full_name != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.resume_email IS NOT NULL AND profile_record.resume_email != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.resume_education IS NOT NULL AND profile_record.resume_education != '[]'::jsonb THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.resume_work_experience IS NOT NULL AND profile_record.resume_work_experience != '[]'::jsonb THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.resume_skills IS NOT NULL AND array_length(profile_record.resume_skills, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;

    -- New / enriched (2)
    IF profile_record.quantified_achievements IS NOT NULL AND jsonb_array_length(profile_record.quantified_achievements) > 0 THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.professional_summary IS NOT NULL AND profile_record.professional_summary != '' THEN filled_fields := filled_fields + 1; END IF;

    RETURN ROUND((filled_fields::DECIMAL / total_fields::DECIMAL), 2);
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- COMMENTS (optional documentation)
-- ============================================

COMMENT ON COLUMN user_profiles.career_priority IS 'Career focus: growth, stability, or balanced';
COMMENT ON COLUMN user_profiles.target_salary IS 'Target salary (min_salary_fulltime is floor)';
COMMENT ON COLUMN user_profiles.deal_breakers IS 'Array of deal-breakers, e.g. ["no fully onsite"]';
COMMENT ON COLUMN user_profiles.remote_preference IS 'remote, hybrid, onsite, or flexible';
COMMENT ON COLUMN user_profiles.quantified_achievements IS 'Array of quantified achievements, e.g. ["17% YoY revenue"]';
COMMENT ON COLUMN user_profiles.professional_summary IS 'AI-generated narrative for outreach';

-- ============================================
-- VERIFICATION (run manually after migration)
-- ============================================
-- SELECT column_name, data_type
-- FROM information_schema.columns
-- WHERE table_name = 'user_profiles'
-- ORDER BY ordinal_position;
