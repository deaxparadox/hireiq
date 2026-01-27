-- Migration: Enhance saved_companies table for Phase 1 Application Tracking
-- Version: 006
-- Created: 2026-01-27
-- Description: Add tracking columns and expand status options

-- ============================================================================
-- ADD NEW COLUMNS FOR APPLICATION TRACKING
-- ============================================================================

-- Applied timestamp (when user marked as applied)
ALTER TABLE saved_companies ADD COLUMN IF NOT EXISTS applied_at TIMESTAMPTZ NULL;

-- Application source tracking
ALTER TABLE saved_companies ADD COLUMN IF NOT EXISTS application_source TEXT NULL CHECK (
    application_source IS NULL OR
    application_source IN ('linkedin', 'company_site', 'referral', 'indeed', 'email', 'other')
);

-- External job URL (link to actual job posting)
ALTER TABLE saved_companies ADD COLUMN IF NOT EXISTS external_job_url TEXT NULL;

-- Application notes (free-form user notes)
ALTER TABLE saved_companies ADD COLUMN IF NOT EXISTS application_notes TEXT NULL;

-- Follow-up date (user-set reminder date)
ALTER TABLE saved_companies ADD COLUMN IF NOT EXISTS follow_up_date DATE NULL;

-- Last activity timestamp (auto-updated on any change)
ALTER TABLE saved_companies ADD COLUMN IF NOT EXISTS last_activity_at TIMESTAMPTZ DEFAULT NOW();

-- ============================================================================
-- UPDATE STATUS CONSTRAINT TO INCLUDE NEW STATUSES
-- ============================================================================

-- Drop old constraint and create new one with expanded statuses
ALTER TABLE saved_companies DROP CONSTRAINT IF EXISTS saved_companies_status_check;
ALTER TABLE saved_companies ADD CONSTRAINT saved_companies_status_check CHECK (
    status IN ('interested', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn', 'accepted')
);

-- Update previous_status constraint too
ALTER TABLE saved_companies DROP CONSTRAINT IF EXISTS saved_companies_previous_status_check;
ALTER TABLE saved_companies ADD CONSTRAINT saved_companies_previous_status_check CHECK (
    previous_status IS NULL OR
    previous_status IN ('interested', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn', 'accepted')
);

-- ============================================================================
-- CREATE/UPDATE TRIGGER FOR TRACKING CHANGES
-- ============================================================================

-- Enhanced trigger to track status changes and update timestamps
CREATE OR REPLACE FUNCTION update_saved_company_tracking()
RETURNS TRIGGER AS $$
BEGIN
    -- Update last_activity_at on any change
    NEW.last_activity_at = NOW();

    -- Track status changes
    IF OLD.status IS DISTINCT FROM NEW.status THEN
        NEW.previous_status = OLD.status;
        NEW.status_updated_at = NOW();

        -- Auto-set applied_at when status changes to 'applied'
        IF NEW.status = 'applied' AND NEW.applied_at IS NULL THEN
            NEW.applied_at = NOW();
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Drop old trigger if exists and create new one
DROP TRIGGER IF EXISTS trigger_update_status_timestamp ON saved_companies;
CREATE TRIGGER trigger_update_saved_company_tracking
    BEFORE UPDATE ON saved_companies
    FOR EACH ROW EXECUTE FUNCTION update_saved_company_tracking();

-- ============================================================================
-- ADD INDEXES FOR NEW COLUMNS
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_saved_companies_applied_at ON saved_companies(applied_at) WHERE applied_at IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_saved_companies_follow_up_date ON saved_companies(follow_up_date) WHERE follow_up_date IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_saved_companies_last_activity ON saved_companies(last_activity_at DESC);
CREATE INDEX IF NOT EXISTS idx_saved_companies_application_source ON saved_companies(application_source) WHERE application_source IS NOT NULL;

-- ============================================================================
-- ADD COMMENTS
-- ============================================================================

COMMENT ON COLUMN saved_companies.applied_at IS 'Timestamp when user marked company as applied';
COMMENT ON COLUMN saved_companies.application_source IS 'Where user applied: linkedin, company_site, referral, indeed, email, other';
COMMENT ON COLUMN saved_companies.external_job_url IS 'URL to the actual job posting';
COMMENT ON COLUMN saved_companies.application_notes IS 'Free-form notes about the application';
COMMENT ON COLUMN saved_companies.follow_up_date IS 'User-set date for follow-up reminder';
COMMENT ON COLUMN saved_companies.last_activity_at IS 'Auto-updated timestamp of last modification';
