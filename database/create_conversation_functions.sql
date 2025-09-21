-- ============================================================================
-- CREATE MISSING CONVERSATION DATABASE FUNCTIONS
-- ============================================================================
-- These functions are required by the conversation API but are missing from the database
-- ============================================================================

-- Function to get user conversations for sidebar
CREATE OR REPLACE FUNCTION get_user_conversations(
    p_user_id UUID,
    p_folder_id UUID DEFAULT NULL,
    p_limit INTEGER DEFAULT 50,
    p_offset INTEGER DEFAULT 0
)
RETURNS TABLE (
    thread_id TEXT,
    conversation_title TEXT,
    first_message TEXT,
    last_message_preview TEXT,
    message_count INTEGER,
    has_companies BOOLEAN,
    is_pinned BOOLEAN,
    folder_name TEXT,
    folder_color TEXT,
    last_activity TIMESTAMPTZ,
    started_at TIMESTAMPTZ
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        cs.thread_id,
        cs.conversation_title,
        cs.first_message,
        cs.last_message_preview,
        cs.message_count,
        cs.has_companies,
        cs.is_pinned,
        cf.name as folder_name,
        cf.color as folder_color,
        cs.last_activity,
        cs.started_at
    FROM conversation_sessions cs
    LEFT JOIN conversation_folders cf ON cs.folder_id = cf.id
    WHERE cs.user_id = p_user_id
      AND (p_folder_id IS NULL OR cs.folder_id = p_folder_id)
    ORDER BY 
        cs.is_pinned DESC,
        cs.last_activity DESC
    LIMIT p_limit
    OFFSET p_offset;
END;
$$ LANGUAGE plpgsql;

-- Function to search conversations
CREATE OR REPLACE FUNCTION search_user_conversations(
    p_user_id UUID,
    p_search_query TEXT,
    p_limit INTEGER DEFAULT 20
)
RETURNS TABLE (
    thread_id TEXT,
    conversation_title TEXT,
    first_message TEXT,
    last_message_preview TEXT,
    message_count INTEGER,
    has_companies BOOLEAN,
    folder_name TEXT,
    rank REAL
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        cs.thread_id,
        cs.conversation_title,
        cs.first_message,
        cs.last_message_preview,
        cs.message_count,
        cs.has_companies,
        cf.name as folder_name,
        0.5::REAL as rank  -- Simple ranking for now
    FROM conversation_sessions cs
    LEFT JOIN conversation_folders cf ON cs.folder_id = cf.id
    WHERE cs.user_id = p_user_id
      AND (
          cs.conversation_title ILIKE '%' || p_search_query || '%'
          OR cs.first_message ILIKE '%' || p_search_query || '%'
          OR cs.conversation_summary ILIKE '%' || p_search_query || '%'
      )
    ORDER BY cs.last_activity DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- Verification
SELECT 'Conversation functions created successfully!' as status;

-- Test the functions
SELECT 'Testing get_user_conversations function...' as test;
SELECT COUNT(*) as function_exists 
FROM pg_proc 
WHERE proname = 'get_user_conversations';

SELECT 'Testing search_user_conversations function...' as test;
SELECT COUNT(*) as function_exists 
FROM pg_proc 
WHERE proname = 'search_user_conversations';

SELECT '✅ Conversation functions ready for API!' as final_status;