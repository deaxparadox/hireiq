-- database/013_private_fact_sheet.sql
-- Story 7: Add PrivateFactSheet columns (logical split - Option A)
-- These columns are never shared with employer agents or public profile.

-- ============================================
-- ADD 5 PRIVATE FACT SHEET COLUMNS
-- ============================================

ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS other_applications JSONB DEFAULT '[]';
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS negotiation_notes TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS urgency_level TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS personal_context TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS rejection_history JSONB DEFAULT '[]';

-- ============================================
-- COMMENTS
-- ============================================

COMMENT ON COLUMN user_profiles.other_applications IS 'Other companies being considered (private, never shared)';
COMMENT ON COLUMN user_profiles.negotiation_notes IS 'Salary/negotiation strategy (private, never shared)';
COMMENT ON COLUMN user_profiles.urgency_level IS 'How urgently they need a new role (private, never shared)';
COMMENT ON COLUMN user_profiles.personal_context IS 'Personal reasons for job change (private, never shared)';
COMMENT ON COLUMN user_profiles.rejection_history IS 'Compressed signals from past rejections (private, never shared)';
