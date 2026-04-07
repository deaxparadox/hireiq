-- Migration 017: Raw CV storage on user_profiles
-- Stores extracted text from the uploaded CV file so it can be used later for
-- cover letter generation (M1/M2 sprints: raw CV + adjusted elevator pitch per job).

ALTER TABLE user_profiles
  ADD COLUMN IF NOT EXISTS raw_cv_text TEXT,
  ADD COLUMN IF NOT EXISTS raw_cv_filename TEXT;

COMMENT ON COLUMN user_profiles.raw_cv_text IS
  'Raw extracted text from the uploaded CV file — used for cover letter generation (M1/M2)';
COMMENT ON COLUMN user_profiles.raw_cv_filename IS
  'Original filename of the uploaded CV (e.g. "john_doe_cv.pdf")';
