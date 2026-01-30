-- Phase 2B.2: Webhook Hardening
-- Adds idempotency support and bounce tracking
--
-- This migration enables:
-- 1. Idempotent webhook processing (dedupe retries via resend_event_id)
-- 2. Bounce tracking on company_contacts (mark invalid emails)

-- 1. Add resend_event_id for idempotency (dedupe webhook retries)
ALTER TABLE email_events ADD COLUMN IF NOT EXISTS resend_event_id TEXT;

-- Create unique index for idempotency lookup
-- Only index non-null values (sparse index)
CREATE UNIQUE INDEX IF NOT EXISTS idx_email_events_resend_id
  ON email_events(resend_event_id) WHERE resend_event_id IS NOT NULL;

-- 2. Extend company_contacts.email_status to include 'invalid'
-- First drop existing constraint if it exists
ALTER TABLE company_contacts DROP CONSTRAINT IF EXISTS check_email_status;

-- Add updated constraint with 'invalid' status
ALTER TABLE company_contacts ADD CONSTRAINT check_email_status
  CHECK (email_status IS NULL OR email_status IN ('verified', 'guessed', 'unavailable', 'invalid'));

-- 3. Add bounce tracking columns to company_contacts
ALTER TABLE company_contacts ADD COLUMN IF NOT EXISTS bounce_reason TEXT;
ALTER TABLE company_contacts ADD COLUMN IF NOT EXISTS bounced_at TIMESTAMPTZ;

-- Add comment for documentation
COMMENT ON COLUMN email_events.resend_event_id IS 'Resend unique event ID for idempotency';
COMMENT ON COLUMN company_contacts.bounce_reason IS 'Reason for email bounce (from Resend webhook)';
COMMENT ON COLUMN company_contacts.bounced_at IS 'Timestamp when bounce was recorded';
