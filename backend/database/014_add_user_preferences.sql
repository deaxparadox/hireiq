-- Migration 014: Add user_preferences table for CI-1
-- Stores implicit career preferences extracted from chat conversations

CREATE TABLE IF NOT EXISTS user_preferences (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    preference_type TEXT NOT NULL,  -- 'exclusion', 'salary_floor', 'work_arrangement', 'location_preference', 'company_reaction'
    category TEXT,                  -- 'industry', 'company_type', 'role' (for exclusions)
    value TEXT NOT NULL,            -- the preference value
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,  -- for company_reaction type
    sentiment TEXT,                 -- 'positive', 'negative', 'neutral' (for company_reaction)
    reason TEXT,                    -- why the user expressed this preference
    source_session_id UUID,        -- which conversation session extracted this
    confidence FLOAT DEFAULT 0.8,  -- LLM extraction confidence
    is_active BOOLEAN DEFAULT true, -- user can override/deactivate
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_user_preferences_user_id ON user_preferences(user_id);
CREATE INDEX IF NOT EXISTS idx_user_preferences_type ON user_preferences(preference_type);
CREATE INDEX IF NOT EXISTS idx_user_preferences_user_type_active ON user_preferences(user_id, preference_type, is_active);

-- Auto-update timestamp trigger
CREATE OR REPLACE FUNCTION update_user_preferences_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER user_preferences_updated_at
    BEFORE UPDATE ON user_preferences
    FOR EACH ROW
    EXECUTE FUNCTION update_user_preferences_updated_at();

-- Table comments for documentation
COMMENT ON TABLE user_preferences IS
    'Implicit preferences extracted from chat conversations. '
    'Fed back into search/scoring to personalize results over time. '
    'Created in M0b Sprint CI-1.';

COMMENT ON COLUMN user_preferences.preference_type IS
    'Type of preference: exclusion (avoid X), salary_floor (min salary), '
    'work_arrangement (remote/hybrid/onsite), location_preference (specific locations), '
    'company_reaction (user feedback on specific companies)';

COMMENT ON COLUMN user_preferences.category IS
    'For exclusion type: industry, company_type, or role. '
    'Example: preference_type=exclusion, category=industry, value=banks';

COMMENT ON COLUMN user_preferences.value IS
    'The preference value. Examples: "banks" (for exclusion), "80000" (for salary_floor), '
    '"remote" (for work_arrangement), "Amsterdam" (for location_preference)';

COMMENT ON COLUMN user_preferences.sentiment IS
    'For company_reaction type: positive, negative, or neutral';

COMMENT ON COLUMN user_preferences.reason IS
    'Why the user expressed this preference. Example: "culture fit concerns", "salary too low"';

COMMENT ON COLUMN user_preferences.source_session_id IS
    'The conversation_sessions.thread_id where this preference was extracted';

COMMENT ON COLUMN user_preferences.confidence IS
    'LLM extraction confidence score (0.0-1.0). Higher confidence = clearer user intent';

COMMENT ON COLUMN user_preferences.is_active IS
    'Whether this preference is currently active. Users can deactivate via API (soft delete)';
