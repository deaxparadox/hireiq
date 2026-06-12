-- Plan 2a Sprint 3: Role alignment review (Enterprise Pack)
-- Run in Supabase SQL editor

CREATE TABLE IF NOT EXISTS role_alignment_reviews (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id          UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    reviewer_id      UUID,
    reviewer_email   TEXT NOT NULL,
    status           TEXT DEFAULT 'pending',  -- pending | approved | flagged | overridden | expired
    concern_field    TEXT,
    concern_text     TEXT,
    suggestion       TEXT,
    override_reason  TEXT,
    responded_at     TIMESTAMPTZ,
    created_at       TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_role_alignment_reviews_role_id ON role_alignment_reviews(role_id);

ALTER TABLE role_alignment_reviews ENABLE ROW LEVEL SECURITY;

CREATE POLICY "role_alignment_reviews_service_role_all"
    ON role_alignment_reviews FOR ALL
    USING (auth.role() = 'service_role');

CREATE POLICY "role_alignment_reviews_org_member_select"
    ON role_alignment_reviews FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM employer_roles r
            JOIN employer_team_members m ON m.org_id = r.org_id
            WHERE r.id = role_alignment_reviews.role_id
              AND m.user_id = auth.uid()
        )
    );
