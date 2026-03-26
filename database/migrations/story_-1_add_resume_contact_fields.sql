-- Story -1, Item 1: Add missing resume contact fields to user_profiles
-- These fields are already referenced in backend/utils/db_auth.py (lines 246-248)
-- but the SQL migration was never run, causing data loss on profile save.

-- Run this in Supabase SQL Editor

ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS resume_phone TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS resume_linkedin TEXT;
ALTER TABLE user_profiles ADD COLUMN IF NOT EXISTS resume_file_name TEXT;

-- Verify columns were added
-- SELECT column_name, data_type FROM information_schema.columns 
-- WHERE table_name = 'user_profiles' 
-- AND column_name IN ('resume_phone', 'resume_linkedin', 'resume_file_name');
