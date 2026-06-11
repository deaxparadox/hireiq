-- Plan 3 Job 2: Narrative extraction tables
-- Run in Supabase SQL editor

-- -----------------------------------------------------------------------
-- candidate_narratives
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS candidate_narratives (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES user_profiles(user_id) ON DELETE CASCADE,
    session_id      TEXT,
    systems         TEXT[]   DEFAULT '{}',
    scale           TEXT[]   DEFAULT '{}',
    context         TEXT     DEFAULT '',
    stakeholders    TEXT[]   DEFAULT '{}',
    outcomes        TEXT[]   DEFAULT '{}',
    problems_solved TEXT[]   DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_candidate_narratives_user_id ON candidate_narratives(user_id);

ALTER TABLE candidate_narratives ENABLE ROW LEVEL SECURITY;

-- Candidate can read their own
CREATE POLICY "candidate_narratives_select_own"
    ON candidate_narratives FOR SELECT
    USING (auth.uid() = user_id);

-- Service role has full access (backend writes)
CREATE POLICY "candidate_narratives_service_role_all"
    ON candidate_narratives FOR ALL
    USING (auth.role() = 'service_role');

-- -----------------------------------------------------------------------
-- role_narratives
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS role_narratives (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id           UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    session_id        TEXT,
    systems           TEXT[]   DEFAULT '{}',
    scale             TEXT[]   DEFAULT '{}',
    context           TEXT     DEFAULT '',
    stakeholders      TEXT[]   DEFAULT '{}',
    success_metrics   TEXT[]   DEFAULT '{}',
    business_problems TEXT[]   DEFAULT '{}',
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_role_narratives_role_id ON role_narratives(role_id);

ALTER TABLE role_narratives ENABLE ROW LEVEL SECURITY;

-- Service role has full access
CREATE POLICY "role_narratives_service_role_all"
    ON role_narratives FOR ALL
    USING (auth.role() = 'service_role');

-- Org members can read narratives for their roles
CREATE POLICY "role_narratives_org_member_select"
    ON role_narratives FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM employer_roles r
            JOIN employer_org_members m ON m.org_id = r.org_id
            WHERE r.id = role_narratives.role_id
              AND m.user_id = auth.uid()
        )
    );
