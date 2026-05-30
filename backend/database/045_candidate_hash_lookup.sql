-- Migration 045: candidate_hash_lookup
-- Replaces O(n) user_profiles scan in express_interest and get_candidate_brief
-- with O(1) lookup by (candidate_hash, org_id).
--
-- Populated by discovery_search whenever candidates are shown to an employer.
-- Primary key is (candidate_hash, org_id) — same candidate hashes differently
-- per org, so the pair is unique.

CREATE TABLE IF NOT EXISTS candidate_hash_lookup (
    candidate_hash  VARCHAR(64)  NOT NULL,
    org_id          UUID         NOT NULL REFERENCES employer_orgs(id) ON DELETE CASCADE,
    user_id         UUID         NOT NULL,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    PRIMARY KEY (candidate_hash, org_id)
);

-- Fast lookup index (also covered by PK but explicit for clarity)
CREATE INDEX IF NOT EXISTS idx_hash_lookup_hash_org
    ON candidate_hash_lookup (candidate_hash, org_id);

-- RLS: only service role can read — employers must never access user_id directly
ALTER TABLE candidate_hash_lookup ENABLE ROW LEVEL SECURITY;

CREATE POLICY "service_role_only" ON candidate_hash_lookup
    USING (auth.role() = 'service_role');
