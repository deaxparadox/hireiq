-- Migration 055: Domain-based org detection (Plan 2a S1-07)
-- verified_domain: stored on first signup from that domain, used for collision detection
-- employer_join_requests: pending join requests from users whose domain matched an existing org

ALTER TABLE employer_orgs
  ADD COLUMN IF NOT EXISTS verified_domain text DEFAULT NULL;

CREATE TABLE IF NOT EXISTS employer_join_requests (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id             uuid NOT NULL REFERENCES employer_orgs(id) ON DELETE CASCADE,
  requesting_email   text NOT NULL,
  requesting_user_id uuid DEFAULT NULL,
  status             text NOT NULL DEFAULT 'pending',
  created_at         timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS employer_join_requests_org_id_idx ON employer_join_requests(org_id);
CREATE INDEX IF NOT EXISTS employer_join_requests_email_idx  ON employer_join_requests(requesting_email);
