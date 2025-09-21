-- ============================================================================
-- ADD MISSING FOREIGN KEY RELATIONSHIPS
-- ============================================================================
-- This creates the missing foreign key relationship between conversation_sessions
-- and conversation_folders to enable proper joins in PostgREST queries
-- ============================================================================

-- First check if foreign key already exists
SELECT 'Checking existing foreign key constraints...' as status;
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
  AND tc.table_name IN ('conversation_sessions', 'conversation_folders');

-- Add foreign key constraint if it doesn't exist
-- This allows conversation_sessions.folder_id to reference conversation_folders.id
DO $$
BEGIN
    -- Check if the constraint already exists
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints 
        WHERE constraint_name = 'fk_conversation_sessions_folder_id' 
        AND table_name = 'conversation_sessions'
    ) THEN
        -- Add the foreign key constraint
        ALTER TABLE conversation_sessions 
        ADD CONSTRAINT fk_conversation_sessions_folder_id 
        FOREIGN KEY (folder_id) 
        REFERENCES conversation_folders(id) 
        ON DELETE SET NULL;
        
        RAISE NOTICE 'Foreign key constraint added: conversation_sessions.folder_id -> conversation_folders.id';
    ELSE
        RAISE NOTICE 'Foreign key constraint already exists';
    END IF;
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
  AND tc.table_name = 'conversation_sessions'
  AND kcu.column_name = 'folder_id';

SELECT '✅ Foreign key relationships configured!' as final_status;