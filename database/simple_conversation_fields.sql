-- ============================================================================
-- SIMPLE CONVERSATION FIELDS MIGRATION
-- ============================================================================
-- Just add the required fields - nothing fancy
-- ============================================================================

-- Add conversation metadata columns
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS conversation_title TEXT DEFAULT 'New Conversation';
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS first_message TEXT;
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS last_message_preview TEXT;
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS message_count INTEGER DEFAULT 0;
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS has_companies BOOLEAN DEFAULT FALSE;
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS conversation_summary TEXT;
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS is_pinned BOOLEAN DEFAULT FALSE;
ALTER TABLE conversation_sessions ADD COLUMN IF NOT EXISTS folder_id UUID;

-- Create basic folders table
CREATE TABLE IF NOT EXISTS conversation_folders (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL,
    name VARCHAR(100) NOT NULL,
    color VARCHAR(7),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Basic indexes
CREATE INDEX IF NOT EXISTS idx_conversations_title ON conversation_sessions(conversation_title);
CREATE INDEX IF NOT EXISTS idx_conversations_pinned ON conversation_sessions(is_pinned);
CREATE INDEX IF NOT EXISTS idx_folders_user_id ON conversation_folders(user_id);

-- Verification
SELECT 'Simple migration completed!' as status;
SELECT COUNT(*) as total_conversations FROM conversation_sessions;