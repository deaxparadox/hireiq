-- ============================================================================
-- ADD MISSING CONVERSATION_FOLDERS COLUMNS
-- ============================================================================
-- This adds the missing sort_order column that the API expects
-- ============================================================================

-- Add missing columns to conversation_folders table
ALTER TABLE conversation_folders 
ADD COLUMN IF NOT EXISTS sort_order INTEGER DEFAULT 0;

-- Add missing columns that might be expected by the API
ALTER TABLE conversation_folders 
ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ DEFAULT NOW();

ALTER TABLE conversation_folders 
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

-- Update sort_order for existing folders (if any)
UPDATE conversation_folders 
SET sort_order = 0 
WHERE sort_order IS NULL;

-- Verify the columns exist
SELECT 'Checking conversation_folders table structure...' as status;
SELECT column_name, data_type, is_nullable, column_default
FROM information_schema.columns 
WHERE table_name = 'conversation_folders' 
AND table_schema = 'public'
ORDER BY ordinal_position;

SELECT '✅ Missing folder columns added!' as final_status;