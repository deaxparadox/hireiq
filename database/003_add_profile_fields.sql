-- database/003_add_profile_fields.sql
-- Add missing profile fields to match frontend Profile Modal
-- Run this after auth_migration.sql

-- ============================================
-- ADD NEW COLUMNS TO USER_PROFILES TABLE
-- ============================================

-- Career Priorities (1-5 rating scale) - if not already added
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS purpose_culture_priority INTEGER CHECK (purpose_culture_priority >= 1 AND purpose_culture_priority <= 5);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS diversity_inclusion_priority INTEGER CHECK (diversity_inclusion_priority >= 1 AND diversity_inclusion_priority <= 5);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS career_growth_priority INTEGER CHECK (career_growth_priority >= 1 AND career_growth_priority <= 5);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS work_life_balance_priority INTEGER CHECK (work_life_balance_priority >= 1 AND work_life_balance_priority <= 5);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS tech_stack_priority INTEGER CHECK (tech_stack_priority >= 1 AND tech_stack_priority <= 5);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS location_flexibility_priority INTEGER CHECK (location_flexibility_priority >= 1 AND location_flexibility_priority <= 5);

-- Compensation Fields
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS min_salary_fulltime INTEGER CHECK (min_salary_fulltime >= 0);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS min_salary_parttime INTEGER CHECK (min_salary_parttime >= 0);

-- Availability Fields
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS availability_to_start VARCHAR(20) CHECK (availability_to_start IN ('immediately', '2_weeks', '1_month', '2_months', '3_months'));
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS preferred_hours_per_week INTEGER CHECK (preferred_hours_per_week >= 0 AND preferred_hours_per_week <= 168);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS timezone VARCHAR(50);

-- Power Skills / Soft Skills
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS communication_style VARCHAR(200);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS teamwork_leadership VARCHAR(200);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS adaptability_creativity VARCHAR(200);
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS personality_type VARCHAR(100);

-- Resume Data (stored as JSONB for flexibility)
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS resume_data JSONB DEFAULT '{}';

-- ============================================
-- UPDATE UPSERT FUNCTION TO HANDLE NEW FIELDS
-- ============================================

CREATE OR REPLACE FUNCTION upsert_user_profile(
    p_user_id UUID,
    p_email VARCHAR(255),
    p_profile_data JSONB
)
RETURNS user_profiles AS $$
DECLARE
    result user_profiles%ROWTYPE;
BEGIN
    -- Insert or update user profile with all fields
    INSERT INTO user_profiles (
        user_id,
        email,
        name,
        user_role,
        career_goal,
        years_experience,
        skills,
        education,
        location,
        work_preferences,
        target_industry,
        target_company_type,
        company,
        -- Career Priorities
        purpose_culture_priority,
        diversity_inclusion_priority,
        career_growth_priority,
        work_life_balance_priority,
        tech_stack_priority,
        location_flexibility_priority,
        -- Compensation
        min_salary_fulltime,
        min_salary_parttime,
        -- Availability
        availability_to_start,
        preferred_hours_per_week,
        timezone,
        -- Power Skills
        communication_style,
        teamwork_leadership,
        adaptability_creativity,
        personality_type,
        -- Resume Data
        resume_data
    )
    VALUES (
        p_user_id,
        p_email,
        p_profile_data->>'name',
        p_profile_data->>'current_role',
        p_profile_data->>'career_goal',
        (p_profile_data->>'years_experience')::INTEGER,
        CASE
            WHEN p_profile_data->'skills' IS NOT NULL
            THEN ARRAY(SELECT jsonb_array_elements_text(p_profile_data->'skills'))
            ELSE NULL
        END,
        p_profile_data->>'education',
        p_profile_data->>'location',
        p_profile_data->>'work_preferences',
        p_profile_data->>'target_industry',
        p_profile_data->>'target_company_type',
        p_profile_data->>'company',
        -- Career Priorities
        (p_profile_data->>'purpose_culture_priority')::INTEGER,
        (p_profile_data->>'diversity_inclusion_priority')::INTEGER,
        (p_profile_data->>'career_growth_priority')::INTEGER,
        (p_profile_data->>'work_life_balance_priority')::INTEGER,
        (p_profile_data->>'tech_stack_priority')::INTEGER,
        (p_profile_data->>'location_flexibility_priority')::INTEGER,
        -- Compensation
        (p_profile_data->>'min_salary_fulltime')::INTEGER,
        (p_profile_data->>'min_salary_parttime')::INTEGER,
        -- Availability
        p_profile_data->>'availability_to_start',
        (p_profile_data->>'preferred_hours_per_week')::INTEGER,
        p_profile_data->>'timezone',
        -- Power Skills
        p_profile_data->>'communication_style',
        p_profile_data->>'teamwork_leadership',
        p_profile_data->>'adaptability_creativity',
        p_profile_data->>'personality_type',
        -- Resume Data (extract resume fields into JSONB)
        jsonb_build_object(
            'full_name', p_profile_data->>'resume_full_name',
            'email', p_profile_data->>'resume_email',
            'city', p_profile_data->>'resume_city',
            'country', p_profile_data->>'resume_country',
            'education', p_profile_data->'resume_education',
            'work_experience', p_profile_data->'resume_work_experience',
            'skills', p_profile_data->'resume_skills',
            'certifications', p_profile_data->'resume_certifications',
            'projects', p_profile_data->'resume_projects',
            'languages', p_profile_data->'resume_languages',
            'achievements', p_profile_data->'resume_achievements',
            'published_works', p_profile_data->'resume_published_works',
            'interests', p_profile_data->'resume_interests'
        )
    )
    ON CONFLICT (user_id) DO UPDATE SET
        email = EXCLUDED.email,
        name = COALESCE(EXCLUDED.name, user_profiles.name),
        user_role = COALESCE(EXCLUDED.user_role, user_profiles.user_role),
        career_goal = COALESCE(EXCLUDED.career_goal, user_profiles.career_goal),
        years_experience = COALESCE(EXCLUDED.years_experience, user_profiles.years_experience),
        skills = COALESCE(EXCLUDED.skills, user_profiles.skills),
        education = COALESCE(EXCLUDED.education, user_profiles.education),
        location = COALESCE(EXCLUDED.location, user_profiles.location),
        work_preferences = COALESCE(EXCLUDED.work_preferences, user_profiles.work_preferences),
        target_industry = COALESCE(EXCLUDED.target_industry, user_profiles.target_industry),
        target_company_type = COALESCE(EXCLUDED.target_company_type, user_profiles.target_company_type),
        company = COALESCE(EXCLUDED.company, user_profiles.company),
        -- Career Priorities
        purpose_culture_priority = COALESCE(EXCLUDED.purpose_culture_priority, user_profiles.purpose_culture_priority),
        diversity_inclusion_priority = COALESCE(EXCLUDED.diversity_inclusion_priority, user_profiles.diversity_inclusion_priority),
        career_growth_priority = COALESCE(EXCLUDED.career_growth_priority, user_profiles.career_growth_priority),
        work_life_balance_priority = COALESCE(EXCLUDED.work_life_balance_priority, user_profiles.work_life_balance_priority),
        tech_stack_priority = COALESCE(EXCLUDED.tech_stack_priority, user_profiles.tech_stack_priority),
        location_flexibility_priority = COALESCE(EXCLUDED.location_flexibility_priority, user_profiles.location_flexibility_priority),
        -- Compensation
        min_salary_fulltime = COALESCE(EXCLUDED.min_salary_fulltime, user_profiles.min_salary_fulltime),
        min_salary_parttime = COALESCE(EXCLUDED.min_salary_parttime, user_profiles.min_salary_parttime),
        -- Availability
        availability_to_start = COALESCE(EXCLUDED.availability_to_start, user_profiles.availability_to_start),
        preferred_hours_per_week = COALESCE(EXCLUDED.preferred_hours_per_week, user_profiles.preferred_hours_per_week),
        timezone = COALESCE(EXCLUDED.timezone, user_profiles.timezone),
        -- Power Skills
        communication_style = COALESCE(EXCLUDED.communication_style, user_profiles.communication_style),
        teamwork_leadership = COALESCE(EXCLUDED.teamwork_leadership, user_profiles.teamwork_leadership),
        adaptability_creativity = COALESCE(EXCLUDED.adaptability_creativity, user_profiles.adaptability_creativity),
        personality_type = COALESCE(EXCLUDED.personality_type, user_profiles.personality_type),
        -- Resume Data (merge with existing)
        resume_data = user_profiles.resume_data || EXCLUDED.resume_data,
        -- Metadata
        updated_at = CURRENT_TIMESTAMP,
        sync_version = user_profiles.sync_version + 1
    RETURNING * INTO result;

    -- Calculate and update completeness
    UPDATE user_profiles
    SET profile_completeness = calculate_profile_completeness(result.id)
    WHERE id = result.id;

    -- Return updated result
    SELECT * INTO result FROM user_profiles WHERE id = result.id;
    RETURN result;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- UPDATE PROFILE COMPLETENESS CALCULATION
-- ============================================

CREATE OR REPLACE FUNCTION calculate_profile_completeness(profile_id UUID)
RETURNS DECIMAL(3,2) AS $$
DECLARE
    total_fields INTEGER := 20;  -- Updated: more fields to track
    filled_fields INTEGER := 0;
    profile_record user_profiles%ROWTYPE;
BEGIN
    SELECT * INTO profile_record FROM user_profiles WHERE id = profile_id;

    -- Basic Info (4 fields)
    IF profile_record.name IS NOT NULL AND profile_record.name != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.user_role IS NOT NULL AND profile_record.user_role != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.career_goal IS NOT NULL AND profile_record.career_goal != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.years_experience IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;

    -- Skills & Education (3 fields)
    IF profile_record.skills IS NOT NULL AND array_length(profile_record.skills, 1) > 0 THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.education IS NOT NULL AND profile_record.education != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.location IS NOT NULL AND profile_record.location != '' THEN filled_fields := filled_fields + 1; END IF;

    -- Preferences (3 fields)
    IF profile_record.work_preferences IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.target_industry IS NOT NULL AND profile_record.target_industry != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.target_company_type IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;

    -- Compensation (2 fields)
    IF profile_record.min_salary_fulltime IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.min_salary_parttime IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;

    -- Availability (3 fields)
    IF profile_record.availability_to_start IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.preferred_hours_per_week IS NOT NULL THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.timezone IS NOT NULL AND profile_record.timezone != '' THEN filled_fields := filled_fields + 1; END IF;

    -- Power Skills (4 fields)
    IF profile_record.communication_style IS NOT NULL AND profile_record.communication_style != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.teamwork_leadership IS NOT NULL AND profile_record.teamwork_leadership != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.adaptability_creativity IS NOT NULL AND profile_record.adaptability_creativity != '' THEN filled_fields := filled_fields + 1; END IF;
    IF profile_record.personality_type IS NOT NULL AND profile_record.personality_type != '' THEN filled_fields := filled_fields + 1; END IF;

    -- Resume Data (1 field - check if has any content)
    IF profile_record.resume_data IS NOT NULL AND profile_record.resume_data != '{}'::jsonb THEN filled_fields := filled_fields + 1; END IF;

    RETURN (filled_fields::DECIMAL / total_fields::DECIMAL);
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- ADD INDEXES FOR NEW FIELDS
-- ============================================

CREATE INDEX IF NOT EXISTS idx_user_profiles_availability ON user_profiles(availability_to_start);
CREATE INDEX IF NOT EXISTS idx_user_profiles_timezone ON user_profiles(timezone);
CREATE INDEX IF NOT EXISTS idx_user_profiles_salary ON user_profiles(min_salary_fulltime, min_salary_parttime);

-- ============================================
-- ADD COMMENTS FOR DOCUMENTATION
-- ============================================

COMMENT ON COLUMN user_profiles.min_salary_fulltime IS 'Minimum expected full-time salary per year';
COMMENT ON COLUMN user_profiles.min_salary_parttime IS 'Minimum expected part-time hourly rate';
COMMENT ON COLUMN user_profiles.availability_to_start IS 'When user can start a new role';
COMMENT ON COLUMN user_profiles.preferred_hours_per_week IS 'Preferred weekly work hours';
COMMENT ON COLUMN user_profiles.timezone IS 'User primary timezone (IANA format)';
COMMENT ON COLUMN user_profiles.communication_style IS 'Self-assessed communication style';
COMMENT ON COLUMN user_profiles.teamwork_leadership IS 'Self-assessed teamwork and leadership approach';
COMMENT ON COLUMN user_profiles.adaptability_creativity IS 'Self-assessed adaptability and problem-solving style';
COMMENT ON COLUMN user_profiles.personality_type IS 'Personality type (e.g., MBTI or descriptive)';
COMMENT ON COLUMN user_profiles.resume_data IS 'Structured resume data (JSONB): education, work experience, projects, etc.';

-- ============================================
-- VERIFICATION QUERY
-- ============================================

-- Run this to verify migration completed successfully:
-- SELECT column_name, data_type, is_nullable
-- FROM information_schema.columns
-- WHERE table_name = 'user_profiles'
-- ORDER BY ordinal_position;
