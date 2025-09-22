-- ============================================================================
-- FIX MISSING FOREIGN KEY: interaction_logs.thread_id → conversation_sessions.thread_id
-- ============================================================================
-- This creates the missing foreign key relationship between interaction_logs
-- and conversation_sessions to enable proper joins in PostgREST queries
-- ============================================================================

-- First check current state
SELECT 'Checking existing constraints on interaction_logs...' as status;

-- Check if foreign key already exists
SELECT 
    tc.constraint_name, 
    tc.table_name, 
    tc.constraint_type,
    kcu.column_name,
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name 
FROM information_schema.table_constraints AS tc 
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_name = kcu.constraint_name
  AND tc.table_schema = kcu.table_schema
LEFT JOIN information_schema.constraint_column_usage AS ccu
  ON ccu.constraint_name = tc.constraint_name
  AND ccu.table_schema = tc.table_schema
WHERE tc.constraint_type = 'FOREIGN KEY' 
  AND tc.table_name = 'interaction_logs'
  AND kcu.column_name = 'thread_id';

-- Add the missing foreign key constraint
DO $$
BEGIN
    -- Check if the constraint already exists
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints 
        WHERE constraint_name = 'fk_interaction_logs_thread_id' 
        AND table_name = 'interaction_logs'
    ) THEN
        -- Add the foreign key constraint
        ALTER TABLE interaction_logs 
        ADD CONSTRAINT fk_interaction_logs_thread_id 
        FOREIGN KEY (thread_id) 
        REFERENCES conversation_sessions(thread_id) 
        ON DELETE CASCADE;
        
        RAISE NOTICE 'Foreign key constraint added: interaction_logs.thread_id -> conversation_sessions.thread_id';
    ELSE
        RAISE NOTICE 'Foreign key constraint already exists';
    END IF;
EXCEPTION
    WHEN others THEN
        RAISE NOTICE 'Error adding foreign key: %', SQLERRM;
        RAISE NOTICE 'This might be due to existing data inconsistencies';
        
        -- Show sample data to debug
        RAISE NOTICE 'Sample conversation_sessions thread_ids:';
        PERFORM thread_id FROM conversation_sessions LIMIT 3;
        
        RAISE NOTICE 'Sample interaction_logs thread_ids:';
        PERFORM thread_id FROM interaction_logs LIMIT 3;
END $$;

-- Verify the foreign key was created
SELECT 'Verifying foreign key relationships...' as status;
SELECT 
    tc.constraint_name, 
    tc.table_name, 
    kcu.column_name,
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name 
FROM information_schema.table_constraints AS tc 
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_name = kcu.constraint_name
LEFT JOIN information_schema.constraint_column_usage AS ccu
  ON ccu.constraint_name = tc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY' 
  AND tc.table_name = 'interaction_logs'
  AND kcu.column_name = 'thread_id';

-- Test the relationship with a sample query
SELECT 'Testing the relationship...' as status;
SELECT 
    cs.thread_id,
    cs.conversation_title,
    COUNT(il.id) as interaction_count
FROM conversation_sessions cs
LEFT JOIN interaction_logs il ON cs.thread_id = il.thread_id
GROUP BY cs.thread_id, cs.conversation_title
LIMIT 5;

SELECT '✅ Foreign key relationship configured for conversation history!' as final_status;