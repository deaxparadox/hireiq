-- SIMPLE_user_interactions.sql
-- This script creates user interaction tables with simplified RLS policies
-- Avoids all UUID casting issues by using different security approach

-- ============================================
-- ENABLE UUID EXTENSION (if not already enabled)
-- ============================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================
-- CREATE USER INTERACTION TABLES
-- ============================================

-- Create user_feedback table
CREATE TABLE IF NOT EXISTS user_feedback (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- User and session identification
    user_id TEXT,  -- Changed from VARCHAR(255) to TEXT for consistency
    thread_id TEXT NOT NULL,  -- Conversation thread
    message_id INTEGER NOT NULL,  -- Message identifier
    
    -- Feedback data
    feedback_type TEXT NOT NULL CHECK (feedback_type IN ('thumbs_up', 'thumbs_down')),
    feedback_value BOOLEAN NOT NULL,  -- true for positive, false for negative
    previous_value BOOLEAN,  -- Track feedback changes
    
    -- Context information
    message_content TEXT,  -- Store content for analytics
    response_context JSONB,  -- Additional context about the response
    user_intent TEXT,  -- What the user was trying to do
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Constraints
    UNIQUE(user_id, thread_id, message_id, feedback_type)
);

-- Create user_bookmarks table
CREATE TABLE IF NOT EXISTS user_bookmarks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- User and session identification
    user_id TEXT,  -- Changed from VARCHAR(255) to TEXT
    thread_id TEXT NOT NULL,  -- Conversation thread
    message_id INTEGER NOT NULL,  -- Message identifier
    
    -- Bookmark data
    message_content TEXT NOT NULL,  -- Full message content
    message_type TEXT NOT NULL CHECK (message_type IN ('user', 'bot')),
    bookmark_title TEXT,  -- Optional user-provided title
    user_notes TEXT,  -- Optional user notes
    
    -- Categorization
    tags TEXT[],  -- User-defined tags
    category TEXT,  -- Optional category
    
    -- Context information
    conversation_context JSONB,  -- Context at time of bookmark
    companies_shown INTEGER DEFAULT 0,  -- Number of companies in response
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_deleted BOOLEAN DEFAULT FALSE,  -- Soft delete
    
    -- Constraints
    UNIQUE(user_id, thread_id, message_id)
);

-- Create user_reports table
CREATE TABLE IF NOT EXISTS user_reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- User and session identification  
    user_id TEXT,  -- Changed from VARCHAR(255) to TEXT
    thread_id TEXT NOT NULL,  -- Conversation thread
    message_id INTEGER NOT NULL,  -- Message identifier
    
    -- Report data
    report_type TEXT NOT NULL CHECK (report_type IN (
        'inappropriate_content', 'incorrect_information', 'harmful_advice', 
        'bias_discrimination', 'spam', 'technical_error', 'other'
    )),
    report_reason TEXT NOT NULL,  -- User-provided explanation
    severity TEXT DEFAULT 'medium' CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    
    -- Reported content
    reported_content TEXT NOT NULL,  -- Content being reported
    content_type TEXT DEFAULT 'bot_response' CHECK (content_type IN ('user_message', 'bot_response')),
    
    -- Admin handling
    status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'under_review', 'resolved', 'dismissed')),
    admin_user_id TEXT,  -- Admin who handled the report
    admin_notes TEXT,  -- Admin comments
    resolution_action TEXT,  -- Action taken
    
    -- Metadata
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP,
    
    -- Analytics
    review_priority INTEGER DEFAULT 3 CHECK (review_priority >= 1 AND review_priority <= 5),
    auto_flagged BOOLEAN DEFAULT FALSE  -- If automatically flagged by content filters
);

-- ============================================
-- ADD COLUMNS TO INTERACTION_LOGS (if they don't exist)
-- ============================================
DO $$ 
BEGIN 
    -- Add columns to interaction_logs if they don't exist
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='interaction_logs' AND column_name='feedback_given') THEN
        ALTER TABLE interaction_logs ADD COLUMN feedback_given BOOLEAN DEFAULT FALSE;
    END IF;
    
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='interaction_logs' AND column_name='bookmark_created') THEN
        ALTER TABLE interaction_logs ADD COLUMN bookmark_created BOOLEAN DEFAULT FALSE;
    END IF;
    
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='interaction_logs' AND column_name='report_submitted') THEN
        ALTER TABLE interaction_logs ADD COLUMN report_submitted BOOLEAN DEFAULT FALSE;
    END IF;
    
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='interaction_logs' AND column_name='interaction_type') THEN
        ALTER TABLE interaction_logs ADD COLUMN interaction_type TEXT;
    END IF;
    
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='interaction_logs' AND column_name='ui_interaction_data') THEN
        ALTER TABLE interaction_logs ADD COLUMN ui_interaction_data JSONB;
    END IF;
    
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name='interaction_logs' AND column_name='user_id') THEN
        ALTER TABLE interaction_logs ADD COLUMN user_id TEXT;
    END IF;
END $$;

-- ============================================
-- ENABLE ROW LEVEL SECURITY 
-- ============================================
ALTER TABLE user_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_bookmarks ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_reports ENABLE ROW LEVEL SECURITY;

-- ============================================
-- RLS POLICIES — owner-only, no anonymous bypass
-- ============================================
-- HISTORY: an earlier version of this file shipped policies whose USING
-- clause included `(user_id IS NULL) OR ...`, which let the anon role
-- read every row that had a NULL user_id (anonymous-session rows).
-- That leak was discovered 2026-05-08 via a curl probe with the public
-- anon key returning 6 bookmark rows + 14 feedback rows, and the broken
-- policies were dropped from production. This file is kept patched so
-- a re-run on a fresh DB doesn't re-introduce the leak.
--
-- Service-role bypass is NOT needed in the policy: the Supabase
-- service_role has the BYPASSRLS attribute at the role level, so it
-- ignores all per-table RLS regardless of what we write here.
--
-- The strict pattern below mirrors backend/database/016_rls_enforcement.sql.
-- Rows with NULL user_id are unreachable to authenticated users — that
-- is intentional. Backfill or delete those rows out-of-band if needed.

-- USER_FEEDBACK POLICIES
CREATE POLICY "users_own_feedback" ON user_feedback FOR ALL
  USING (auth.uid()::text = user_id::text);

-- USER_BOOKMARKS POLICIES
CREATE POLICY "users_own_bookmarks" ON user_bookmarks FOR ALL
  USING (
    auth.uid()::text = user_id::text
    AND is_deleted = FALSE
  );

-- USER_REPORTS POLICIES
CREATE POLICY "users_own_reports" ON user_reports FOR ALL
  USING (auth.uid()::text = user_id::text);

-- ============================================
-- CREATE PERFORMANCE INDEXES
-- ============================================

-- User Feedback Indexes
CREATE INDEX IF NOT EXISTS idx_user_feedback_user_id ON user_feedback(user_id);
CREATE INDEX IF NOT EXISTS idx_user_feedback_thread_id ON user_feedback(thread_id);
CREATE INDEX IF NOT EXISTS idx_user_feedback_created_at ON user_feedback(created_at);

-- User Bookmarks Indexes  
CREATE INDEX IF NOT EXISTS idx_user_bookmarks_user_id ON user_bookmarks(user_id);
CREATE INDEX IF NOT EXISTS idx_user_bookmarks_thread_id ON user_bookmarks(thread_id);
CREATE INDEX IF NOT EXISTS idx_user_bookmarks_created_at ON user_bookmarks(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_bookmarks_active ON user_bookmarks(user_id) WHERE is_deleted = FALSE;

-- User Reports Indexes
CREATE INDEX IF NOT EXISTS idx_user_reports_status ON user_reports(status);
CREATE INDEX IF NOT EXISTS idx_user_reports_created_at ON user_reports(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_reports_user_id ON user_reports(user_id);

-- ============================================
-- GRANT PERMISSIONS
-- ============================================

-- Grant permissions to authenticated users
GRANT SELECT, INSERT, UPDATE, DELETE ON user_feedback TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON user_bookmarks TO authenticated;
GRANT SELECT, INSERT ON user_reports TO authenticated;

-- Grant permissions to anonymous users (limited)
GRANT INSERT ON user_feedback TO anon;
GRANT INSERT ON user_bookmarks TO anon;
GRANT INSERT ON user_reports TO anon;

-- Grant all permissions to service role (for backend operations)
GRANT ALL ON user_feedback TO service_role;
GRANT ALL ON user_bookmarks TO service_role;
GRANT ALL ON user_reports TO service_role;

-- ============================================
-- ADD COMMENTS FOR DOCUMENTATION
-- ============================================
COMMENT ON TABLE user_feedback IS 'User feedback (thumbs up/down) with simplified RLS';
COMMENT ON TABLE user_bookmarks IS 'User bookmarked messages with simplified RLS';  
COMMENT ON TABLE user_reports IS 'User reports for content moderation with simplified RLS';

-- ============================================
-- SCRIPT COMPLETE
-- ============================================
-- This simplified script:
-- ✅ Creates 3 tables with TEXT columns (no VARCHAR sizing issues)
-- ✅ Uses simplified RLS policies that avoid auth.uid() UUID casting
-- ✅ Safely adds columns to interaction_logs
-- ✅ Creates performance indexes
-- ✅ Grants appropriate permissions
-- ✅ Uses current_setting() approach instead of auth.uid()
--
-- SECURITY: Users can only access their own data via JWT claims
-- ANONYMOUS: NULL user_id records are accessible for anonymous operations