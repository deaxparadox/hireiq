-- Migration: Create activities and reminders tables for Application Tracking feature
-- Version: 005
-- Created: 2026-01-27

-- Enable UUID extension if not exists
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- ACTIVITIES TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS activities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL,
    activity_type TEXT NOT NULL CHECK (
        activity_type IN (
            'company_saved', 'company_status_changed', 'company_removed',
            'contact_added', 'contact_removed',
            'email_drafted', 'email_sent', 'email_opened', 'email_clicked', 'email_replied', 'email_bounced',
            'applied', 'interview_scheduled', 'offer_received', 'rejected', 'withdrawn', 'accepted',
            'reminder_set', 'reminder_completed', 'reminder_snoozed',
            'note_added'
        )
    ),
    company_id UUID NULL,
    contact_id UUID NULL,
    job_id UUID NULL,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_activities_user_id ON activities(user_id);
CREATE INDEX IF NOT EXISTS idx_activities_activity_type ON activities(activity_type);
CREATE INDEX IF NOT EXISTS idx_activities_company_id ON activities(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_activities_created_at ON activities(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activities_user_type_created ON activities(user_id, activity_type, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activities_metadata_gin ON activities USING GIN (metadata);

ALTER TABLE activities ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own activities" ON activities FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "Users can insert own activities" ON activities FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "Users can update own activities" ON activities FOR UPDATE USING (auth.uid() = user_id);
CREATE POLICY "Users can delete own activities" ON activities FOR DELETE USING (auth.uid() = user_id);
CREATE POLICY "Service role full access activities" ON activities FOR ALL USING (auth.role() = 'service_role');

GRANT SELECT, INSERT, UPDATE, DELETE ON activities TO authenticated;
GRANT ALL ON activities TO service_role;

-- ============================================================================
-- REMINDERS TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS reminders (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL,
    reminder_type TEXT NOT NULL CHECK (
        reminder_type IN ('follow_up', 'application_deadline', 'interview', 'thank_you', 'check_status', 'custom')
    ),
    title TEXT NOT NULL,
    note TEXT NULL,
    company_id UUID NULL,
    contact_id UUID NULL,
    job_id UUID NULL,
    due_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'completed', 'snoozed', 'cancelled')),
    snoozed_until TIMESTAMPTZ NULL,
    snooze_count INTEGER NOT NULL DEFAULT 0,
    completed_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reminders_user_id ON reminders(user_id);
CREATE INDEX IF NOT EXISTS idx_reminders_status ON reminders(status);
CREATE INDEX IF NOT EXISTS idx_reminders_due_at ON reminders(due_at);
CREATE INDEX IF NOT EXISTS idx_reminders_company_id ON reminders(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_reminders_user_status_due ON reminders(user_id, status, due_at);
CREATE INDEX IF NOT EXISTS idx_reminders_pending_due ON reminders(user_id, due_at) WHERE status = 'pending';

CREATE OR REPLACE FUNCTION update_reminders_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    IF OLD.status IS DISTINCT FROM NEW.status AND NEW.status = 'completed' THEN
        NEW.completed_at = NOW();
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_reminders_timestamp
    BEFORE UPDATE ON reminders
    FOR EACH ROW EXECUTE FUNCTION update_reminders_timestamp();

ALTER TABLE reminders ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own reminders" ON reminders FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "Users can insert own reminders" ON reminders FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "Users can update own reminders" ON reminders FOR UPDATE USING (auth.uid() = user_id);
CREATE POLICY "Users can delete own reminders" ON reminders FOR DELETE USING (auth.uid() = user_id);
CREATE POLICY "Service role full access reminders" ON reminders FOR ALL USING (auth.role() = 'service_role');

GRANT SELECT, INSERT, UPDATE, DELETE ON reminders TO authenticated;
GRANT ALL ON reminders TO service_role;
