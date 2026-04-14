-- Migration: Add confidence and evidence columns to user_assessments
-- Date: 2026-04-12
-- Purpose: Restore the fields that background_assessment.py was trying to write.
-- See docs/FIXES_PLAN.md P1.5.
--
-- Earlier work removed 'confidence' and 'evidence' from the insert payload
-- because live DB was returning "Could not find the 'confidence' column".
-- We need these columns for downstream use (tiering reads overall_credibility;
-- evidence provides per-dimension explanation for UI / debugging).

ALTER TABLE user_assessments
    ADD COLUMN IF NOT EXISTS confidence TEXT,
    ADD COLUMN IF NOT EXISTS evidence JSONB;

COMMENT ON COLUMN user_assessments.confidence IS
    'Assessment confidence level: high|medium|low (set by background_assessment.py).';

COMMENT ON COLUMN user_assessments.evidence IS
    'Per-dimension evidence quotes from the voice transcript. JSON object keyed by dimension name.';
