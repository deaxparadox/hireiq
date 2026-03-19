-- Migration: 008_add_rls_policies.sql
-- Security hardening: audit_logs table + RLS on user_profiles and conversation_sessions
-- saved_companies already has RLS (001_create_saved_companies.sql)

-- ============================================================================
-- 1. AUDIT_LOGS TABLE
-- ============================================================================
CREATE TABLE IF NOT EXISTS audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    action VARCHAR(100) NOT NULL,
    actor_id TEXT,
    actor_email TEXT,
    target_type VARCHAR(50),
    target_id TEXT,
    details JSONB DEFAULT '{}',
    ip_address INET,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON audit_logs(action);
CREATE INDEX IF NOT EXISTS idx_audit_logs_actor_id ON audit_logs(actor_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at DESC);

COMMENT ON TABLE audit_logs IS 'Security audit trail for admin actions, auth, and GDPR events';

-- ============================================================================
-- 2. RLS ON USER_PROFILES
-- ============================================================================
ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view own profile" ON user_profiles;
CREATE POLICY "Users can view own profile" ON user_profiles
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own profile" ON user_profiles;
CREATE POLICY "Users can insert own profile" ON user_profiles
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own profile" ON user_profiles;
CREATE POLICY "Users can update own profile" ON user_profiles
    FOR UPDATE USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own profile" ON user_profiles;
CREATE POLICY "Users can delete own profile" ON user_profiles
    FOR DELETE USING (auth.uid() = user_id);

-- ============================================================================
-- 3. RLS ON CONVERSATION_SESSIONS
-- ============================================================================
ALTER TABLE conversation_sessions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view own sessions" ON conversation_sessions;
CREATE POLICY "Users can view own sessions" ON conversation_sessions
    FOR SELECT USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can insert own sessions" ON conversation_sessions;
CREATE POLICY "Users can insert own sessions" ON conversation_sessions
    FOR INSERT WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own sessions" ON conversation_sessions;
CREATE POLICY "Users can update own sessions" ON conversation_sessions
    FOR UPDATE USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can delete own sessions" ON conversation_sessions;
CREATE POLICY "Users can delete own sessions" ON conversation_sessions
    FOR DELETE USING (auth.uid() = user_id);

-- ============================================================================
-- 4. AUDIT_LOGS: service_role can do everything; no RLS for app writes
-- (Application uses service key for inserts; admin reads via service key)
-- ============================================================================
-- Optional: enable RLS and allow service_role full access, authenticated no access
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Service role full access to audit_logs" ON audit_logs;
CREATE POLICY "Service role full access to audit_logs" ON audit_logs
    FOR ALL USING (auth.jwt() ->> 'role' = 'service_role');

DROP POLICY IF EXISTS "Allow insert for authenticated" ON audit_logs;
CREATE POLICY "Allow insert for authenticated" ON audit_logs
    FOR INSERT WITH CHECK (true);
