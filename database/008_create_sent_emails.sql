-- Migration: 008_create_sent_emails.sql
-- Version: 008
-- Created: 2026-01-27
-- Description: Create sent_emails table for Phase 2A email sending
--
-- PHASE 2A: Minimal Email Send via Resend
-- - Send emails from platform
-- - Store sent email records
-- - Auto-update company status to 'contacted'
-- - Log email_sent activity
--
-- DESIGN DECISIONS (from GPT5.2 review):
-- 1. status is DELIVERY-ONLY: sent | failed | delivered | bounced
--    - "opened" is NOT a status (derived from counters in Phase 2B)
-- 2. body_hash instead of full body (privacy-conscious)
-- 3. external_id for Resend tracking correlation

-- ============================================================================
-- 1. CREATE sent_emails TABLE
-- ============================================================================
CREATE TABLE IF NOT EXISTS sent_emails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id),
    contact_id UUID REFERENCES company_contacts(id),
    company_id UUID REFERENCES saved_companies(id),

    -- Email metadata (not full body for privacy)
    to_email VARCHAR(255) NOT NULL,
    subject TEXT NOT NULL,
    body_hash VARCHAR(64),  -- SHA-256 of body, not full content

    -- Resend tracking
    external_id VARCHAR(255),  -- Resend message ID for webhook correlation

    -- IMPORTANT: status is DELIVERY state only, not engagement
    -- "opened" is derived from open_count > 0 (added in Phase 2B), not stored here
    status VARCHAR(20) DEFAULT 'sent' CHECK (status IN ('sent', 'failed', 'delivered', 'bounced')),

    -- Timestamps
    -- NOTE: sent_at = domain fact (when email was sent)
    --       created_at = DB bookkeeping (when record was created)
    -- Currently both default to NOW(), but if we ever enqueue emails
    -- asynchronously, sent_at would be set when actually sent.
    sent_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

COMMENT ON TABLE sent_emails IS 'Emails sent via platform (Phase 2A). Status is delivery-only.';
COMMENT ON COLUMN sent_emails.status IS 'Delivery status only: sent | failed | delivered | bounced. NOT opened/clicked (those are derived).';
COMMENT ON COLUMN sent_emails.body_hash IS 'SHA-256 hash of email body. Full body not stored for privacy.';
COMMENT ON COLUMN sent_emails.external_id IS 'Resend message ID for correlating webhook events.';

-- ============================================================================
-- 2. CREATE INDEXES
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_sent_emails_user ON sent_emails(user_id, sent_at DESC);
CREATE INDEX IF NOT EXISTS idx_sent_emails_contact ON sent_emails(contact_id);
CREATE INDEX IF NOT EXISTS idx_sent_emails_company ON sent_emails(company_id);
CREATE INDEX IF NOT EXISTS idx_sent_emails_external_id ON sent_emails(external_id);

-- ============================================================================
-- 3. ENABLE ROW LEVEL SECURITY
-- ============================================================================
ALTER TABLE sent_emails ENABLE ROW LEVEL SECURITY;

-- Users can only access their own sent emails
CREATE POLICY sent_emails_user_policy ON sent_emails
    FOR ALL USING (auth.uid() = user_id);

-- ============================================================================
-- VERIFICATION (run after migration)
-- ============================================================================
-- SELECT table_name, column_name, data_type, is_nullable
-- FROM information_schema.columns
-- WHERE table_name = 'sent_emails'
-- ORDER BY ordinal_position;
