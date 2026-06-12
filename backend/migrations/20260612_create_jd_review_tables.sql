-- Plan 2a Sprint 3: JD review tables
-- Run in Supabase SQL editor

-- -----------------------------------------------------------------------
-- jd_suggestions: reviewer-proposed changes to enriched_jd fields
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS jd_suggestions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id         UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    field_name      TEXT NOT NULL,
    suggested_value TEXT NOT NULL,
    note            TEXT,
    suggested_by    UUID,
    suggested_by_email TEXT,
    status          TEXT DEFAULT 'pending',  -- pending | accepted | rejected
    resolved_by     UUID,
    resolved_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_jd_suggestions_role_id ON jd_suggestions(role_id);

ALTER TABLE jd_suggestions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "jd_suggestions_service_role_all"
    ON jd_suggestions FOR ALL
    USING (auth.role() = 'service_role');

CREATE POLICY "jd_suggestions_org_member_all"
    ON jd_suggestions FOR ALL
    USING (
        EXISTS (
            SELECT 1 FROM employer_roles r
            JOIN employer_team_members m ON m.org_id = r.org_id
            WHERE r.id = jd_suggestions.role_id
              AND m.user_id = auth.uid()
        )
    );

-- -----------------------------------------------------------------------
-- jd_change_log: audit trail of every enriched_jd field change
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS jd_change_log (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id     UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    user_id     UUID,
    user_email  TEXT,
    field_name  TEXT NOT NULL,
    old_value   TEXT,
    new_value   TEXT,
    change_type TEXT NOT NULL DEFAULT 'direct_edit',  -- direct_edit | suggestion_accepted | gap_filled
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_jd_change_log_role_id ON jd_change_log(role_id);

ALTER TABLE jd_change_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY "jd_change_log_service_role_all"
    ON jd_change_log FOR ALL
    USING (auth.role() = 'service_role');

CREATE POLICY "jd_change_log_org_member_select"
    ON jd_change_log FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM employer_roles r
            JOIN employer_team_members m ON m.org_id = r.org_id
            WHERE r.id = jd_change_log.role_id
              AND m.user_id = auth.uid()
        )
    );

-- -----------------------------------------------------------------------
-- jd_reviewers: who was invited to review a role
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS jd_reviewers (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id     UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    email       TEXT NOT NULL,
    invited_by  UUID,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_jd_reviewers_role_id ON jd_reviewers(role_id);
