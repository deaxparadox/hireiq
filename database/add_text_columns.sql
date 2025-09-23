-- Add achievements and project_experience as TEXT columns
ALTER TABLE user_profiles 
ADD COLUMN achievements TEXT,
ADD COLUMN project_experience TEXT;

-- Add indexes for text search performance
CREATE INDEX IF NOT EXISTS idx_user_profiles_achievements_text ON user_profiles USING btree (achievements);
CREATE INDEX IF NOT EXISTS idx_user_profiles_project_experience_text ON user_profiles USING btree (project_experience);