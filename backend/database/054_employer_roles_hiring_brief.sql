-- Migration 054: Add hiring_brief column to employer_roles
-- S1-09: Pre-role hiring context (reason, type, priority, salary band, urgency note)
-- Populated before JD creation via PATCH /api/employer/roles/{role_id}/brief
-- Injected into Arika's system prompt at session start

ALTER TABLE employer_roles
  ADD COLUMN IF NOT EXISTS hiring_brief jsonb DEFAULT NULL;
