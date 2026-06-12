-- Plan 2a Sprint 5: Interview workflow tables
-- Run in Supabase SQL editor

-- -----------------------------------------------------------------------
-- interview_rounds
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interview_rounds (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id         UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    candidate_hash  TEXT NOT NULL,
    round_number    INT NOT NULL DEFAULT 1,
    round_type      TEXT NOT NULL DEFAULT 'phone_screen',
    -- phone_screen | technical | culture_fit | hiring_manager | final
    interviewer_id  UUID REFERENCES employer_team_members(id),
    status          TEXT DEFAULT 'assigned',
    -- assigned | accepted | declined | completed | cancelled
    flagged_gaps    TEXT[] DEFAULT '{}',
    created_by      UUID,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_interview_rounds_role ON interview_rounds(role_id, candidate_hash);
ALTER TABLE interview_rounds ENABLE ROW LEVEL SECURITY;
CREATE POLICY "interview_rounds_service_role" ON interview_rounds FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "interview_rounds_org_member" ON interview_rounds FOR SELECT USING (
    EXISTS (SELECT 1 FROM employer_roles r JOIN employer_team_members m ON m.org_id = r.org_id
            WHERE r.id = interview_rounds.role_id AND m.user_id = auth.uid())
);

-- -----------------------------------------------------------------------
-- interview_feedback
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interview_feedback (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    interview_round_id  UUID NOT NULL REFERENCES interview_rounds(id) ON DELETE CASCADE,
    scores              JSONB NOT NULL DEFAULT '{}',
    recommendation      TEXT NOT NULL,
    -- strong_advance | advance | hold | reject
    notes               TEXT,
    submitted_at        TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE interview_feedback ENABLE ROW LEVEL SECURITY;
CREATE POLICY "interview_feedback_service_role" ON interview_feedback FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "interview_feedback_org_manager" ON interview_feedback FOR SELECT USING (
    EXISTS (SELECT 1 FROM interview_rounds ir
            JOIN employer_roles r ON r.id = ir.role_id
            JOIN employer_team_members m ON m.org_id = r.org_id
            WHERE ir.id = interview_feedback.interview_round_id
              AND m.user_id = auth.uid() AND m.role IN ('owner','admin'))
);

-- -----------------------------------------------------------------------
-- role_ranking_signals (S5-07)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS role_ranking_signals (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id         UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    candidate_hash  TEXT NOT NULL,
    signal_type     TEXT NOT NULL,
    -- shortlisted | removed | advanced | rejected | offered
    attributes      JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ranking_signals_role ON role_ranking_signals(role_id);
ALTER TABLE role_ranking_signals ENABLE ROW LEVEL SECURITY;
CREATE POLICY "ranking_signals_service_role" ON role_ranking_signals FOR ALL USING (auth.role() = 'service_role');

-- -----------------------------------------------------------------------
-- offers + offer_events (S5-08)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS offers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id         UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    candidate_hash  TEXT NOT NULL,
    salary_offered  DECIMAL,
    equity          TEXT,
    start_date      DATE,
    terms           TEXT,
    status          TEXT DEFAULT 'draft',
    -- draft | sent | negotiating | accepted | declined
    approved_by     UUID,
    approved_at     TIMESTAMPTZ,
    created_by      UUID,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS offer_events (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    offer_id    UUID NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
    event_type  TEXT NOT NULL,
    -- created | revised | approved | sent | countered | accepted | declined
    details     TEXT,
    created_by  UUID,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE offer_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY "offers_service_role" ON offers FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "offer_events_service_role" ON offer_events FOR ALL USING (auth.role() = 'service_role');

-- -----------------------------------------------------------------------
-- debriefs + debrief_comments + debrief_participants (S5-10)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS debriefs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role_id         UUID NOT NULL REFERENCES employer_roles(id) ON DELETE CASCADE,
    candidate_hash  TEXT NOT NULL,
    status          TEXT DEFAULT 'open',  -- open | decided
    decision        TEXT,  -- advance | reject | hold
    decision_reasoning TEXT,
    decided_by      UUID,
    decided_at      TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS debrief_comments (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    debrief_id  UUID NOT NULL REFERENCES debriefs(id) ON DELETE CASCADE,
    author_id   UUID,
    comment     TEXT NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS debrief_participants (
    debrief_id  UUID NOT NULL REFERENCES debriefs(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL,
    PRIMARY KEY (debrief_id, user_id)
);
ALTER TABLE debriefs ENABLE ROW LEVEL SECURITY;
ALTER TABLE debrief_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE debrief_participants ENABLE ROW LEVEL SECURITY;
CREATE POLICY "debriefs_service_role" ON debriefs FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "debrief_comments_service_role" ON debrief_comments FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "debrief_participants_service_role" ON debrief_participants FOR ALL USING (auth.role() = 'service_role');

-- -----------------------------------------------------------------------
-- interview_intelligence_packs (S5-12)
-- -----------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS interview_intelligence_packs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    interview_round_id  UUID NOT NULL REFERENCES interview_rounds(id) ON DELETE CASCADE,
    content             JSONB NOT NULL DEFAULT '{}',
    generated_at        TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE interview_intelligence_packs ENABLE ROW LEVEL SECURITY;
CREATE POLICY "iip_service_role" ON interview_intelligence_packs FOR ALL USING (auth.role() = 'service_role');
