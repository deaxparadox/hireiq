-- Migration: Create activities and reminders tables for Application Tracking feature
-- Version: 005
-- Created: 2026-01-27
-- Description: Phase 1 of APPLICATION_TRACKING_PLAN - Enhanced Manual Tracking
-- Implements activity logging and reminder system with proper RLS

-- Enable UUID extension if not exists
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- ACTIVITIES TABLE
-- Logs all user activities for timeline view and analytics
-- ============================================================================

CREATE TABLE IF NOT EXISTS activities (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- User reference
    user_id UUID NOT NULL, -- References auth.users(id) in Supabase

    -- Activity classification (synced with backend/models/tracking.py ActivityType enum)
    activity_type TEXT NOT NULL CHECK (
        activity_type IN (
            -- Company actions
            'company_saved',
            'company_status_changed',
            'company_removed',
            -- Contact actions
            'contact_added',
            'contact_removed',
            -- Email actions (Phase 2)
            'email_drafted',
            'email_sent',
            'email_opened',
            'email_clicked',
            'email_replied',
            'email_bounced',
            -- Application actions
            'applied',
            'interview_scheduled',
            'offer_received',
            'rejected',
            'withdrawn',
            'accepted',
            -- Reminder actions
            'reminder_set',
            'reminder_completed',
            'reminder_snoozed',
            -- Notes
            'note_added'
        )
    ),

    -- Related entities (all nullable - not all activities have all references)
    company_id UUID NULL, -- References saved_companies(id)
    contact_id UUID NULL, -- Future: References contacts table
    job_id UUID NULL,     -- References shortlisted_jobs(id)

    -- Flexible metadata for activity-specific data
    metadata JSONB NOT NULL DEFAULT '{}',

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_activities_user_id ON activities(user_id);
CREATE INDEX IF NOT EXISTS idx_activities_activity_type ON activities(activity_type);
CREATE INDEX IF NOT EXISTS idx_activities_company_id ON activities(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_activities_created_at ON activities(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_activities_user_type_created ON activities(user_id, activity_type, created_at DESC);

-- Create GIN index for metadata queries
CREATE INDEX IF NOT EXISTS idx_activities_metadata_gin ON activities USING GIN (metadata);

-- Add comments for documentation
COMMENT ON TABLE activities IS 'Activity timeline for tracking user actions and events';
COMMENT ON COLUMN activities.activity_type IS 'Classification of the activity for filtering and display';
COMMENT ON COLUMN activities.metadata IS 'Flexible JSON for activity-specific data (e.g., old_status, new_status for status changes)';

-- Enable Row Level Security (RLS) for data isolation
ALTER TABLE activities ENABLE ROW LEVEL SECURITY;

-- RLS Policies: Users can only access their own activities
CREATE POLICY "Users can view own activities" ON activities
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own activities" ON activities
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own activities" ON activities
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own activities" ON activities
    FOR DELETE USING (auth.uid() = user_id);

-- Service role access for backend operations
CREATE POLICY "Service role full access activities" ON activities
    FOR ALL USING (auth.role() = 'service_role');

-- Grant permissions
GRANT SELECT, INSERT, UPDATE, DELETE ON activities TO authenticated;
GRANT ALL ON activities TO service_role;


-- ============================================================================
-- REMINDERS TABLE
-- Manages follow-up reminders with due dates and completion tracking
-- ============================================================================

CREATE TABLE IF NOT EXISTS reminders (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),

    -- User reference
    user_id UUID NOT NULL, -- References auth.users(id) in Supabase

    -- Reminder classification
    reminder_type TEXT NOT NULL CHECK (
        reminder_type IN (
            'follow_up',
            'application_deadline',
            'interview',
            'thank_you',
            'check_status',
            'custom'
        )
    ),

    -- Reminder content
    title TEXT NOT NULL,
    note TEXT NULL,

    -- Related entities (optional context)
    company_id UUID NULL, -- References saved_companies(id)
    contact_id UUID NULL, -- Future: References contacts table
    job_id UUID NULL,     -- References shortlisted_jobs(id)

    -- Scheduling
    due_at TIMESTAMPTZ NOT NULL,

    -- Status tracking (synced with backend/models/tracking.py ReminderStatus enum)
    status TEXT NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'completed', 'snoozed', 'cancelled')
    ),

    -- Snooze tracking
    snoozed_until TIMESTAMPTZ NULL,
    snooze_count INTEGER NOT NULL DEFAULT 0,

    -- Completion tracking
    completed_at TIMESTAMPTZ NULL,

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_reminders_user_id ON reminders(user_id);
CREATE INDEX IF NOT EXISTS idx_reminders_status ON reminders(status);
CREATE INDEX IF NOT EXISTS idx_reminders_due_at ON reminders(due_at);
CREATE INDEX IF NOT EXISTS idx_reminders_company_id ON reminders(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_reminders_user_status_due ON reminders(user_id, status, due_at);
CREATE INDEX IF NOT EXISTS idx_reminders_pending_due ON reminders(user_id, due_at) WHERE status = 'pending';

-- Create trigger to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_reminders_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    -- Auto-set completed_at when status changes to completed
    IF OLD.status IS DISTINCT FROM NEW.status AND NEW.status = 'completed' THEN
        NEW.completed_at = NOW();
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_update_reminders_timestamp
    BEFORE UPDATE ON reminders
    FOR EACH ROW EXECUTE FUNCTION update_reminders_timestamp();

-- Add comments for documentation
COMMENT ON TABLE reminders IS 'User reminders for follow-ups, deadlines, and tasks';
COMMENT ON COLUMN reminders.reminder_type IS 'Classification for reminder categorization and display';
COMMENT ON COLUMN reminders.due_at IS 'When the reminder should fire/be shown to user';
COMMENT ON COLUMN reminders.snoozed_until IS 'If snoozed, when to show again';
COMMENT ON COLUMN reminders.snooze_count IS 'How many times this reminder has been snoozed';

-- Enable Row Level Security (RLS) for data isolation
ALTER TABLE reminders ENABLE ROW LEVEL SECURITY;

-- RLS Policies: Users can only access their own reminders
CREATE POLICY "Users can view own reminders" ON reminders
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can insert own reminders" ON reminders
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY "Users can update own reminders" ON reminders
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Users can delete own reminders" ON reminders
    FOR DELETE USING (auth.uid() = user_id);

-- Service role access for backend operations
CREATE POLICY "Service role full access reminders" ON reminders
    FOR ALL USING (auth.role() = 'service_role');

-- Grant permissions
GRANT SELECT, INSERT, UPDATE, DELETE ON reminders TO authenticated;
GRANT ALL ON reminders TO service_role;


-- ============================================================================
-- HELPER FUNCTION: Get overdue reminders count for a user
-- ============================================================================

CREATE OR REPLACE FUNCTION get_overdue_reminders_count(p_user_id UUID)
RETURNS INTEGER AS $$
DECLARE
    v_count INTEGER;
BEGIN
    SELECT COUNT(*)
    INTO v_count
    FROM reminders
    WHERE user_id = p_user_id
      AND status = 'pending'
      AND due_at < NOW();

    RETURN v_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON FUNCTION get_overdue_reminders_count IS 'Returns count of overdue pending reminders for a user';


-- ============================================================================
-- HELPER FUNCTION: Get activity counts by type for a user (last N days)
-- ============================================================================

CREATE OR REPLACE FUNCTION get_activity_counts(p_user_id UUID, p_days INTEGER DEFAULT 7)
RETURNS TABLE (
    activity_type TEXT,
    count BIGINT
) AS $$
BEGIN
    RETURN QUERY
    SELECT a.activity_type, COUNT(*) as count
    FROM activities a
    WHERE a.user_id = p_user_id
      AND a.created_at >= NOW() - (p_days || ' days')::INTERVAL
    GROUP BY a.activity_type
    ORDER BY count DESC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON FUNCTION get_activity_counts IS 'Returns activity counts by type for the last N days';
