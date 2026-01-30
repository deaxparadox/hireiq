-- Migration: 009_create_email_events.sql
-- Phase 2B: Email webhook tracking
--
-- This migration creates:
-- 1. email_events table for raw webhook event log
-- 2. Engagement tracking columns on sent_emails (counters + timestamps)
--
-- Design decisions (from GPT5.2 review):
-- - status is DELIVERY-ONLY: sent | delivered | bounced | failed
-- - "opened" and "clicked" are derived from counters, NOT stored as status
-- - This allows rules like "delivered but not opened after X days"

-- ============================================
-- 1. Create email_events table (raw event log)
-- ============================================

-- Email tracking events from Resend webhooks
-- HARDENING NOTE: For Phase 2B+, consider adding idempotency protection:
-- Option A: UNIQUE(email_id, event_type, occurred_at)
-- Option B: Store resend_event_id in metadata and dedupe on insert
-- For now: Accept possible duplicates, fix in hardening phase if needed

CREATE TABLE IF NOT EXISTS email_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Link to sent email
    email_id UUID NOT NULL REFERENCES sent_emails(id) ON DELETE CASCADE,

    -- Event type from Resend webhook
    -- Note: Resend sends "email.delivered", we store just "delivered"
    event_type VARCHAR(50) NOT NULL CHECK (
        event_type IN ('delivered', 'opened', 'clicked', 'bounced', 'complained')
    ),

    -- Raw webhook payload for debugging/auditing
    -- Can also store resend_event_id here for future deduping
    metadata JSONB DEFAULT '{}',

    -- When the event occurred (from webhook, not when we received it)
    occurred_at TIMESTAMPTZ DEFAULT NOW(),

    -- When we received/processed the webhook
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Index for looking up events by email
CREATE INDEX IF NOT EXISTS idx_email_events_email_id ON email_events(email_id);

-- Index for filtering by event type (e.g., "show me all bounces")
CREATE INDEX IF NOT EXISTS idx_email_events_type ON email_events(event_type);

-- Index for time-based queries (e.g., "events in last 24 hours")
CREATE INDEX IF NOT EXISTS idx_email_events_occurred_at ON email_events(occurred_at DESC);

-- Composite index for common query: "all events for an email, ordered by time"
CREATE INDEX IF NOT EXISTS idx_email_events_email_time ON email_events(email_id, occurred_at DESC);

-- RLS for email_events (inherit from sent_emails via join)
ALTER TABLE email_events ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only see events for their own emails
-- This requires a subquery to check ownership via sent_emails
CREATE POLICY email_events_user_policy ON email_events
    FOR ALL USING (
        email_id IN (
            SELECT id FROM sent_emails WHERE user_id = auth.uid()
        )
    );


-- ============================================
-- 2. Add engagement tracking columns to sent_emails
-- ============================================

-- IMPORTANT: These columns track ENGAGEMENT, not delivery status
-- - status column remains DELIVERY-ONLY: sent | delivered | bounced | failed
-- - "Opened" display is derived from open_count > 0
-- - This separation allows rules like "delivered but not opened after X days"

-- Delivery timestamp (when Resend confirmed delivery)
ALTER TABLE sent_emails
ADD COLUMN IF NOT EXISTS delivered_at TIMESTAMPTZ;

-- Open tracking
ALTER TABLE sent_emails
ADD COLUMN IF NOT EXISTS first_opened_at TIMESTAMPTZ;

ALTER TABLE sent_emails
ADD COLUMN IF NOT EXISTS open_count INT DEFAULT 0;

-- Click tracking
ALTER TABLE sent_emails
ADD COLUMN IF NOT EXISTS first_clicked_at TIMESTAMPTZ;

ALTER TABLE sent_emails
ADD COLUMN IF NOT EXISTS click_count INT DEFAULT 0;

-- Bounce tracking (timestamp for when bounce occurred)
ALTER TABLE sent_emails
ADD COLUMN IF NOT EXISTS bounced_at TIMESTAMPTZ;


-- ============================================
-- 3. Create index for engagement-based queries
-- ============================================

-- Index for finding emails that need follow-up
-- (delivered but not opened, or opened but not clicked)
CREATE INDEX IF NOT EXISTS idx_sent_emails_engagement
ON sent_emails(user_id, status, open_count, click_count)
WHERE status = 'delivered';

-- Index for finding bounced emails
CREATE INDEX IF NOT EXISTS idx_sent_emails_bounced
ON sent_emails(user_id, bounced_at)
WHERE bounced_at IS NOT NULL;


-- ============================================
-- Comments
-- ============================================

COMMENT ON TABLE email_events IS 'Raw webhook events from Resend for email tracking';
COMMENT ON COLUMN email_events.event_type IS 'Event type: delivered, opened, clicked, bounced, complained';
COMMENT ON COLUMN email_events.metadata IS 'Raw webhook payload, can include resend_event_id for deduping';

COMMENT ON COLUMN sent_emails.delivered_at IS 'When Resend confirmed delivery (from webhook)';
COMMENT ON COLUMN sent_emails.first_opened_at IS 'First open timestamp (engagement tracking)';
COMMENT ON COLUMN sent_emails.open_count IS 'Total open count (engagement tracking)';
COMMENT ON COLUMN sent_emails.first_clicked_at IS 'First click timestamp (engagement tracking)';
COMMENT ON COLUMN sent_emails.click_count IS 'Total click count (engagement tracking)';
COMMENT ON COLUMN sent_emails.bounced_at IS 'When email bounced (from webhook)';
