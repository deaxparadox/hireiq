-- SPEC-081: E-MVP-2 employer table additions.
--
-- Extends existing employer_orgs, employer_roles, employer_team_members
-- with missing columns from the E-MVP-1 spec and v9 multi-stakeholder
-- additions. Creates employer_candidate_signals, employer_interests,
-- employer_pipeline (E-MVP-2/3 tables).
--
-- All new columns have safe defaults so existing E-MVP-1 data and
-- flows are unchanged after migration.


-- ─── employer_orgs ────────────────────────────────────────────────────────────

ALTER TABLE employer_orgs
  ADD COLUMN IF NOT EXISTS domain              text,
  ADD COLUMN IF NOT EXISTS location            text,
  ADD COLUMN IF NOT EXISTS contact_email       text,
  ADD COLUMN IF NOT EXISTS billing_email       text,
  ADD COLUMN IF NOT EXISTS culture_signals     jsonb    DEFAULT '[]',
  -- v9: multi-stakeholder approval gate (default: disabled)
  ADD COLUMN IF NOT EXISTS require_role_approval boolean NOT NULL DEFAULT false,
  ADD COLUMN IF NOT EXISTS default_approver_id  uuid    DEFAULT null,
  -- v9: employer identity verification
  ADD COLUMN IF NOT EXISTS verification_status  text    NOT NULL DEFAULT 'pending_review';

ALTER TABLE employer_orgs
  DROP CONSTRAINT IF EXISTS employer_orgs_verification_status_check;
ALTER TABLE employer_orgs
  ADD CONSTRAINT employer_orgs_verification_status_check
    CHECK (verification_status IN ('verified', 'pending_review', 'flagged'));


-- ─── employer_roles ───────────────────────────────────────────────────────────

ALTER TABLE employer_roles
  ADD COLUMN IF NOT EXISTS role_type       text    NOT NULL DEFAULT 'hire'
    CHECK (role_type IN ('hire', 'project')),
  ADD COLUMN IF NOT EXISTS source_role_id  uuid    DEFAULT null
    REFERENCES employer_roles(id) ON DELETE SET NULL,
  -- v9: multi-stakeholder data model
  ADD COLUMN IF NOT EXISTS stakeholders    jsonb   NOT NULL DEFAULT '[{"role":"OWNER"}]',
  ADD COLUMN IF NOT EXISTS alignment_status text   NOT NULL DEFAULT 'unreviewed',
  ADD COLUMN IF NOT EXISTS approval_status  text   NOT NULL DEFAULT 'not_required';

-- Expand status enum to include pending_review and paused
ALTER TABLE employer_roles
  DROP CONSTRAINT IF EXISTS employer_roles_status_check;
ALTER TABLE employer_roles
  ADD CONSTRAINT employer_roles_status_check
    CHECK (status IN ('draft', 'pending_review', 'active', 'paused', 'filled', 'closed'));

ALTER TABLE employer_roles
  DROP CONSTRAINT IF EXISTS employer_roles_alignment_status_check;
ALTER TABLE employer_roles
  ADD CONSTRAINT employer_roles_alignment_status_check
    CHECK (alignment_status IN ('unreviewed', 'pending', 'aligned', 'conflicted'));

ALTER TABLE employer_roles
  DROP CONSTRAINT IF EXISTS employer_roles_approval_status_check;
ALTER TABLE employer_roles
  ADD CONSTRAINT employer_roles_approval_status_check
    CHECK (approval_status IN ('not_required', 'pending', 'approved', 'rejected'));


-- ─── employer_team_members ────────────────────────────────────────────────────

ALTER TABLE employer_team_members
  ADD COLUMN IF NOT EXISTS email              text,
  ADD COLUMN IF NOT EXISTS name               text,
  ADD COLUMN IF NOT EXISTS department         text,
  ADD COLUMN IF NOT EXISTS permissions        jsonb   DEFAULT '{}',
  ADD COLUMN IF NOT EXISTS invite_token       text    DEFAULT null,
  ADD COLUMN IF NOT EXISTS invite_expires_at  timestamptz DEFAULT null,
  ADD COLUMN IF NOT EXISTS accepted_at        timestamptz DEFAULT null,
  -- v9: multi-channel intake (deferred feature, schema ships now)
  ADD COLUMN IF NOT EXISTS preferred_channel  text    NOT NULL DEFAULT 'web',
  ADD COLUMN IF NOT EXISTS channel_config     jsonb   DEFAULT null;

ALTER TABLE employer_team_members
  DROP CONSTRAINT IF EXISTS employer_team_members_preferred_channel_check;
ALTER TABLE employer_team_members
  ADD CONSTRAINT employer_team_members_preferred_channel_check
    CHECK (preferred_channel IN ('web', 'slack', 'teams', 'email'));


-- ─── employer_candidate_signals (new) ────────────────────────────────────────
-- Tracks employer reactions to surfaced candidates per role.
-- Powers per-role learning (±5% reranking) and recalibration loop.

CREATE TABLE IF NOT EXISTS employer_candidate_signals (
  id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id          uuid        NOT NULL REFERENCES employer_orgs(id) ON DELETE CASCADE,
  role_id         uuid        NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
  candidate_hash  text        NOT NULL,
  signal          text        NOT NULL CHECK (signal IN ('interested', 'skipped', 'saved')),
  -- v9: why employer skipped — powers recalibration
  skip_reason     text        DEFAULT null
    CHECK (skip_reason IS NULL OR skip_reason IN (
      'too_junior', 'too_senior', 'wrong_skills', 'wrong_location',
      'compensation_mismatch', 'not_a_fit', 'other'
    )),
  created_at      timestamptz NOT NULL DEFAULT now(),
  UNIQUE (org_id, role_id, candidate_hash)
);

CREATE INDEX IF NOT EXISTS idx_employer_signals_role
  ON employer_candidate_signals(role_id, signal);

CREATE INDEX IF NOT EXISTS idx_employer_signals_candidate
  ON employer_candidate_signals(candidate_hash);

ALTER TABLE employer_candidate_signals ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS employer_signals_org_isolation ON employer_candidate_signals;
CREATE POLICY employer_signals_org_isolation ON employer_candidate_signals
  FOR ALL USING (
    org_id IN (
      SELECT org_id FROM employer_team_members
      WHERE user_id = auth.uid()
    )
  );


-- ─── employer_interests (new) ─────────────────────────────────────────────────
-- Tracks express-interest events: employer → candidate notification → consent.

CREATE TABLE IF NOT EXISTS employer_interests (
  id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id          uuid        NOT NULL REFERENCES employer_orgs(id) ON DELETE CASCADE,
  role_id         uuid        NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
  candidate_hash  text        NOT NULL,
  candidate_id    uuid        DEFAULT null,  -- revealed after consent
  status          text        NOT NULL DEFAULT 'interested'
    CHECK (status IN ('interested', 'candidate_notified', 'consented', 'declined')),
  -- v9: why candidate declined — shown to employer anonymously
  decline_reason  text        DEFAULT null
    CHECK (decline_reason IS NULL OR decline_reason IN (
      'compensation_mismatch', 'not_interested_role_type',
      'not_actively_looking', 'location_doesnt_work', 'prefer_not_to_say'
    )),
  expressed_at    timestamptz NOT NULL DEFAULT now(),
  notified_at     timestamptz DEFAULT null,
  consented_at    timestamptz DEFAULT null,
  declined_at     timestamptz DEFAULT null,
  -- Token for candidate consent page (no login required)
  consent_token   text        DEFAULT null,
  UNIQUE (org_id, role_id, candidate_hash)
);

CREATE INDEX IF NOT EXISTS idx_employer_interests_role
  ON employer_interests(role_id, status);

CREATE INDEX IF NOT EXISTS idx_employer_interests_candidate
  ON employer_interests(candidate_id) WHERE candidate_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_employer_interests_token
  ON employer_interests(consent_token) WHERE consent_token IS NOT NULL;

ALTER TABLE employer_interests ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS employer_interests_org_isolation ON employer_interests;
CREATE POLICY employer_interests_org_isolation ON employer_interests
  FOR ALL USING (
    org_id IN (
      SELECT org_id FROM employer_team_members
      WHERE user_id = auth.uid()
    )
  );


-- ─── employer_pipeline (new) ─────────────────────────────────────────────────
-- Tracks candidates through hiring stages after consent.

CREATE TABLE IF NOT EXISTS employer_pipeline (
  id              uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id          uuid        NOT NULL REFERENCES employer_orgs(id) ON DELETE CASCADE,
  role_id         uuid        NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
  candidate_id    uuid        DEFAULT null,
  candidate_hash  text        NOT NULL,
  stage           text        NOT NULL DEFAULT 'INTERESTED'
    CHECK (stage IN (
      'INTERESTED', 'CANDIDATE_ACCEPTED', 'INTERVIEWING', 'OFFERED', 'HIRED'
    )),
  moved_at        timestamptz NOT NULL DEFAULT now(),
  moved_by        uuid        DEFAULT null,
  notes           text        DEFAULT null,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_employer_pipeline_role
  ON employer_pipeline(role_id, stage);

ALTER TABLE employer_pipeline ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS employer_pipeline_org_isolation ON employer_pipeline;
CREATE POLICY employer_pipeline_org_isolation ON employer_pipeline
  FOR ALL USING (
    org_id IN (
      SELECT org_id FROM employer_team_members
      WHERE user_id = auth.uid()
    )
  );
