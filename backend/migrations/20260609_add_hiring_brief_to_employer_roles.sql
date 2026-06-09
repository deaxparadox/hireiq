-- Migration 054: Add hiring_brief jsonb column to employer_roles
-- Plan 2a S1-09: Pre-role hiring context (reason, type, priority, salary band, urgency note)
ALTER TABLE employer_roles
  ADD COLUMN IF NOT EXISTS hiring_brief jsonb DEFAULT NULL;
