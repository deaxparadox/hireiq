-- Migration 011: Fix previous_status_check constraint
-- Root cause: Migration 007 added 'contacted' to status_check but forgot previous_status_check
--
-- Problem: When a saved company has status='contacted' and an UPDATE happens,
-- the trigger tries to copy it to previous_status, which violates the constraint.
--
-- Fix: Add 'contacted' to the previous_status_check constraint

ALTER TABLE saved_companies DROP CONSTRAINT IF EXISTS saved_companies_previous_status_check;
ALTER TABLE saved_companies ADD CONSTRAINT saved_companies_previous_status_check CHECK (
    previous_status IS NULL OR
    previous_status IN ('interested', 'contacted', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn', 'accepted')
);
