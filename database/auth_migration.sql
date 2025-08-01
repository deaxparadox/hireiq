-- database/auth_migration.sql
-- Add user authentication support to existing tables
-- Run this after the initial schema creation
-- FIXED: Reserved word issues and compatibility

-- ============================================
-- ADD USER_ID COLUMNS TO EXISTING TABLES
-- ============================================

-- Add user_id to conversation_sessions
ALTER TABLE conversation_sessions 
ADD COLUMN IF NOT EXISTS user_id UUID NULL,
ADD COLUMN IF NOT EXISTS is_anonymous BOOLEAN DEFAULT TRUE,
ADD COLUMN IF NOT EXISTS migrated_from_anonymous BOOLEAN DEFAULT FALSE;

-- Add user_id to interaction_logs  
ALTER TABLE interaction_logs
ADD COLUMN IF NOT EXISTS user_id UUID NULL;

-- ============================================
-- CREATE USER PROFILES TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS user_profiles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL UNIQUE, -- Supabase auth.users.id
    
    -- Basic Information
    name VARCHAR(100),
    email VARCHAR(255) NOT NULL, -- From Supabase auth
    user_role VARCHAR(200), -- FIXED: was current_role (reserved word)
    career_goal VARCHAR(200),
    
    -- Experience and Skills
    years_experience INTEGER CHECK (years_experience >= 0 AND years_experience <= 50),
    skills TEXT[], -- Array of skills
    education VARCHAR(200),
    
    -- Preferences
    location VARCHAR(100),
    work_preferences VARCHAR(50) CHECK (work_preferences IN ('remote', 'hybrid', 'onsite', 'flexible')),
    target_industry VARCHAR(100),
    target_company_type VARCHAR(50) CHECK (target_company_type IN ('startup', 'scaleup', 'mid-size', 'enterprise', 'public', 'private')),
    
    -- Current Context
    company VARCHAR(200),
    
    -- Metadata
    profile_completeness DECIMAL(3,2) DEFAULT 0.0 CHECK (profile_completeness >= 0 AND profile_completeness <= 1),
    confidence_scores JSONB DEFAULT '{}',
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Sync metadata
    sync_version INTEGER DEFAULT 1,
    last_sync TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================
-- INDEXES FOR PERFORMANCE
-- ============================================

-- User profile indexes
CREATE INDEX IF NOT EXISTS idx_user_profiles_user_id ON user_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_user_profiles_email ON user_profiles(email);
CREATE INDEX IF NOT EXISTS idx_user_profiles_updated_at ON user_profiles(updated_at);
CREATE INDEX IF NOT EXISTS idx_user_profiles_last_active ON user_profiles(last_active);

-- Session-user relationship indexes
CREATE INDEX IF NOT EXISTS idx_conversation_sessions_user_id ON conversation_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_conversation_sessions_anonymous ON conversation_sessions(is_anonymous);
CREATE INDEX IF NOT EXISTS idx_interaction_logs_user_id ON interaction_logs(user_id);

-- Composite indexes for user queries
CREATE INDEX IF NOT EXISTS idx_user_sessions ON conversation_sessions(user_id, started_at);
CREATE INDEX IF NOT EXISTS idx_user_interactions ON interaction_logs(user_id, timestamp);

-- ============================================
-- TRIGGERS FOR AUTOMATIC UPDATES
-- ============================================

-- Update user_profiles.updated_at on changes
CREATE OR REPLACE TRIGGER update_user_profiles_updated_at 
    BEFORE UPDATE ON user_profiles 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Update last_active when profile is accessed
CREATE OR REPLACE FUNCTION update_user_last_active()
RETURNS TRIGGER AS $$
BEGIN
    NEW.last_active = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE OR REPLACE TRIGGER update_user_last_active_trigger
    BEFORE UPDATE ON user_profiles 
    FOR EACH ROW 
    EXECUTE FUNCTION update_user_last_active();

-- ============================================
-- FUNCTIONS FOR USER MANAGEMENT
-- ============================================

-- Function to create or update user profile
CREATE OR REPLACE FUNCTION upsert_user_profile(
    p_user_id UUID,
    p_email VARCHAR(255),
    p_profile_data JSONB
)
RETURNS user_profiles AS $$
DECLARE
    result user_profiles%ROWTYPE;
BEGIN
    -- Insert or update user profile
    INSERT INTO user_profiles (
        user_id, 
        email, 
        name,
        user_role, -- FIXED: was current_role
        career_goal,
        years_experience,
        skills,
        education,
        location,
        work_preferences,
        target_industry,
        target_company_type,
        company
    )
    VALUES (
        p_user_id,
        p_email,
        p_profile_data->>'name',
        p_profile_data->>'current_role', -- Still accepts current_role from frontend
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
        p_profile_data->>'company'
    )
    ON CONFLICT (user_id) DO UPDATE SET
        email = EXCLUDED.email,
        name = COALESCE(EXCLUDED.name, user_profiles.name),
        user_role = COALESCE(EXCLUDED.user_role, user_profiles.user_role), -- FIXED: was current_role
        career_goal = COALESCE(EXCLUDED.career_goal, user_profiles.career_goal),
        years_experience = COALESCE(EXCLUDED.years_experience, user_profiles.years_experience),
        skills = COALESCE(EXCLUDED.skills, user_profiles.skills),
        education = COALESCE(EXCLUDED.education, user_profiles.education),
        location = COALESCE(EXCLUDED.location, user_profiles.location),
        work_preferences = COALESCE(EXCLUDED.work_preferences, user_profiles.work_preferences),
        target_industry = COALESCE(EXCLUDED.target_industry, user_profiles.target_industry),
        target_company_type = COALESCE(EXCLUDED.target_company_type, user_profiles.target_company_type),
        company = COALESCE(EXCLUDED.company, user_profiles.company),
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

-- Function to calculate profile completeness
CREATE OR REPLACE FUNCTION calculate_profile_completeness(profile_id UUID)
RETURNS DECIMAL(3,2) AS $$
DECLARE
    total_fields INTEGER := 8;
    filled_fields INTEGER := 0;
    profile_record user_profiles%ROWTYPE;
BEGIN
    SELECT * INTO profile_record FROM user_profiles WHERE id = profile_id;
    
    IF profile_record.name IS NOT NULL AND profile_record.name != '' THEN
        filled_fields := filled_fields + 1;
    END IF;
    
    IF profile_record.user_role IS NOT NULL AND profile_record.user_role != '' THEN -- FIXED: was current_role
        filled_fields := filled_fields + 1;
    END IF;
    
    IF profile_record.career_goal IS NOT NULL AND profile_record.career_goal != '' THEN
        filled_fields := filled_fields + 1;
    END IF;
    
    IF profile_record.years_experience IS NOT NULL THEN
        filled_fields := filled_fields + 1;
    END IF;
    
    IF profile_record.skills IS NOT NULL AND array_length(profile_record.skills, 1) > 0 THEN
        filled_fields := filled_fields + 1;
    END IF;
    
    IF profile_record.location IS NOT NULL AND profile_record.location != '' THEN
        filled_fields := filled_fields + 1;
    END IF;
    
    IF profile_record.work_preferences IS NOT NULL THEN
        filled_fields := filled_fields + 1;
    END IF;
    
    IF profile_record.target_industry IS NOT NULL AND profile_record.target_industry != '' THEN
        filled_fields := filled_fields + 1;
    END IF;
    
    RETURN (filled_fields::DECIMAL / total_fields::DECIMAL);
END;
$$ LANGUAGE plpgsql;

-- Function to migrate anonymous sessions to authenticated user
CREATE OR REPLACE FUNCTION migrate_anonymous_session(
    p_thread_id VARCHAR(255),
    p_user_id UUID
)
RETURNS BOOLEAN AS $$
DECLARE
    session_exists BOOLEAN := FALSE;
BEGIN
    -- Check if session exists and is anonymous
    SELECT EXISTS (
        SELECT 1 FROM conversation_sessions 
        WHERE thread_id = p_thread_id 
        AND (user_id IS NULL OR is_anonymous = TRUE)
    ) INTO session_exists;
    
    IF session_exists THEN
        -- Update conversation session
        UPDATE conversation_sessions 
        SET 
            user_id = p_user_id,
            is_anonymous = FALSE,
            migrated_from_anonymous = TRUE,
            last_activity = CURRENT_TIMESTAMP
        WHERE thread_id = p_thread_id;
        
        -- Update interaction logs
        UPDATE interaction_logs 
        SET user_id = p_user_id
        WHERE thread_id = p_thread_id AND user_id IS NULL;
        
        RETURN TRUE;
    END IF;
    
    RETURN FALSE;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- MIGRATION VERIFICATION
-- ============================================

-- Create a view to check migration status
CREATE OR REPLACE VIEW migration_status AS
SELECT 
    'conversation_sessions' as table_name,
    COUNT(*) as total_records,
    COUNT(user_id) as records_with_user_id,
    COUNT(*) - COUNT(user_id) as anonymous_records
FROM conversation_sessions
UNION ALL
SELECT 
    'interaction_logs' as table_name,
    COUNT(*) as total_records,
    COUNT(user_id) as records_with_user_id,
    COUNT(*) - COUNT(user_id) as anonymous_records  
FROM interaction_logs
UNION ALL
SELECT 
    'user_profiles' as table_name,
    COUNT(*) as total_records,
    COUNT(*) as records_with_user_id,
    0 as anonymous_records
FROM user_profiles;

-- ============================================
-- VERIFICATION QUERY
-- ============================================

-- Run this to verify migration completed successfully:
-- SELECT * FROM migration_status;