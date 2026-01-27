-- Migration: Add 'contacted' status for networking-first job search
-- Version: 007
-- Created: 2026-01-27
-- Description: Add 'contacted' status and contacted_at timestamp for tracking outreach
--
-- STATUS FLOW (updated):
-- interested → contacted → applied → interviewing → offer/rejected/withdrawn → accepted
--
-- RATIONALE:
-- Many job seekers reach out to contacts at companies BEFORE applying.
-- The 'contacted' status tracks this networking-first approach:
-- - User saves company (status: interested)
-- - User reaches out via email/LinkedIn (status: contacted, contacted_at auto-set)
-- - User applies to job (status: applied, applied_at auto-set)
--
-- AUTOMATIC STATUS DETECTION (Phase 2):
-- When email sending is implemented, the system will auto-set status to 'contacted'
-- when user sends an outreach email through the Connect & Engage feature.

-- ============================================================================
-- 1. ADD contacted_at TIMESTAMP COLUMN
-- ============================================================================
ALTER TABLE saved_companies
ADD COLUMN IF NOT EXISTS contacted_at TIMESTAMPTZ NULL;

COMMENT ON COLUMN saved_companies.contacted_at IS
'Timestamp when user first contacted someone at this company. Auto-set when status changes to contacted.';

-- ============================================================================
-- 2. UPDATE STATUS CHECK CONSTRAINT TO INCLUDE 'contacted'
-- ============================================================================
ALTER TABLE saved_companies DROP CONSTRAINT IF EXISTS saved_companies_status_check;
ALTER TABLE saved_companies ADD CONSTRAINT saved_companies_status_check CHECK (
    status IN ('interested', 'contacted', 'applied', 'interviewing', 'offer', 'rejected', 'withdrawn', 'accepted')
);

-- ============================================================================
-- 3. UPDATE TRIGGER FUNCTION TO AUTO-SET contacted_at
-- ============================================================================
CREATE OR REPLACE FUNCTION update_saved_company_tracking()
RETURNS TRIGGER AS $$
BEGIN
    -- Always update last_activity_at on any change
    NEW.last_activity_at = NOW();

    -- If status changed, track the transition
    IF OLD.status IS DISTINCT FROM NEW.status THEN
        NEW.previous_status = OLD.status;
        NEW.status_updated_at = NOW();

        -- Auto-set contacted_at when status changes to 'contacted'
        IF NEW.status = 'contacted' AND NEW.contacted_at IS NULL THEN
            NEW.contacted_at = NOW();
        END IF;

        -- Auto-set applied_at when status changes to 'applied'
        IF NEW.status = 'applied' AND NEW.applied_at IS NULL THEN
            NEW.applied_at = NOW();
        END IF;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- 4. RECREATE TRIGGER (to use updated function)
-- ============================================================================
DROP TRIGGER IF EXISTS update_saved_company_tracking_trigger ON saved_companies;
CREATE TRIGGER update_saved_company_tracking_trigger
    BEFORE UPDATE ON saved_companies
    FOR EACH ROW
    EXECUTE FUNCTION update_saved_company_tracking();

-- ============================================================================
-- VERIFICATION (run after migration)
-- ============================================================================
-- SELECT column_name, data_type, is_nullable
-- FROM information_schema.columns
-- WHERE table_name = 'saved_companies' AND column_name IN ('status', 'contacted_at', 'applied_at');
