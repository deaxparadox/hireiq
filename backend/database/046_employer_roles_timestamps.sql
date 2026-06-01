-- Migration 046: add first_interest_at to employer_roles for time-to-first-intro tracking (S2-08)
ALTER TABLE employer_roles
    ADD COLUMN IF NOT EXISTS first_interest_at TIMESTAMPTZ DEFAULT NULL;
