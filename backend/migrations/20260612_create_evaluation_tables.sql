-- Plan 2a Sprint 4: Team evaluation tables
-- Run in Supabase SQL editor

-- -----------------------------------------------------------------------
-- evaluation_assignments: which evaluator is assigned to which candidate
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS evaluation_assignments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id         UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    candidate_hash  TEXT NOT NULL,
    evaluator_id    UUID NOT NULL REFERENCES employer_team_members(id),
    assigned_by     UUID NOT NULL,
    assigned_at     TIMESTAMPTZ DEFAULT NOW(),
    status          TEXT DEFAULT 'pending'  -- pending | completed
);

CREATE INDEX IF NOT EXISTS idx_eval_assignments_role ON evaluation_assignments(role_id);
CREATE INDEX IF NOT EXISTS idx_eval_assignments_evaluator ON evaluation_assignments(evaluator_id);

ALTER TABLE evaluation_assignments ENABLE ROW LEVEL SECURITY;

-- Evaluator sees only their own assignments
CREATE POLICY "eval_assignments_evaluator_select"
    ON evaluation_assignments FOR SELECT
    USING (evaluator_id IN (
        SELECT id FROM employer_team_members WHERE user_id = auth.uid()
    ));

-- Org managers see all assignments for their roles
CREATE POLICY "eval_assignments_manager_all"
    ON evaluation_assignments FOR ALL
    USING (
        EXISTS (
            SELECT 1 FROM employer_roles r
            JOIN employer_team_members m ON m.org_id = r.org_id
            WHERE r.id = evaluation_assignments.role_id
              AND m.user_id = auth.uid()
              AND m.role IN ('owner', 'admin', 'member')
        )
    );

CREATE POLICY "eval_assignments_service_role"
    ON evaluation_assignments FOR ALL
    USING (auth.role() = 'service_role');

-- -----------------------------------------------------------------------
-- candidate_evaluations: evaluator scores and verdict
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS candidate_evaluations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id         UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    candidate_hash  TEXT NOT NULL,
    evaluator_id    UUID NOT NULL,
    scores          JSONB NOT NULL DEFAULT '{}',
    verdict         TEXT NOT NULL,  -- strong_yes | yes | maybe | no
    notes           TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_candidate_evals_role ON candidate_evaluations(role_id, candidate_hash);

ALTER TABLE candidate_evaluations ENABLE ROW LEVEL SECURITY;

-- Evaluators can write their own evaluations; managers can read all
CREATE POLICY "candidate_evals_evaluator_write"
    ON candidate_evaluations FOR INSERT
    WITH CHECK (evaluator_id IN (
        SELECT id FROM employer_team_members WHERE user_id = auth.uid()
    ));

CREATE POLICY "candidate_evals_manager_select"
    ON candidate_evaluations FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM employer_roles r
            JOIN employer_team_members m ON m.org_id = r.org_id
            WHERE r.id = candidate_evaluations.role_id
              AND m.user_id = auth.uid()
              AND m.role IN ('owner', 'admin', 'member')
        )
    );

CREATE POLICY "candidate_evals_service_role"
    ON candidate_evaluations FOR ALL
    USING (auth.role() = 'service_role');
