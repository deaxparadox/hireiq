-- Migration 053: Add scoring component columns to employer_candidate_signals
-- S1-09: Feature vector logging — persist skill_match, experience_fit etc.
-- alongside the interested/skipped signal for future ML training (S5-01).

ALTER TABLE employer_candidate_signals
  ADD COLUMN IF NOT EXISTS skill_match          float DEFAULT null,
  ADD COLUMN IF NOT EXISTS experience_fit       float DEFAULT null,
  ADD COLUMN IF NOT EXISTS location_match       float DEFAULT null,
  ADD COLUMN IF NOT EXISTS assessment_strength  float DEFAULT null,
  ADD COLUMN IF NOT EXISTS freshness            float DEFAULT null;
