-- HS-2: Hiring signals persistence + intent scoring tables
-- Run manually on Supabase after code deploy

-- Daily snapshots of hiring metrics per company
CREATE TABLE IF NOT EXISTS hiring_signals (
    id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    company_id uuid NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    snapshot_date date NOT NULL DEFAULT CURRENT_DATE,
    active_job_count integer NOT NULL DEFAULT 0,
    jobs_posted_30d integer NOT NULL DEFAULT 0,
    hiring_velocity numeric(6,2) NOT NULL DEFAULT 0,
    hiring_intensity numeric(6,2) NOT NULL DEFAULT 0,
    freshness_ratio numeric(5,3) NOT NULL DEFAULT 0,
    fill_rate numeric(5,3) NOT NULL DEFAULT 0,
    role_diversity integer NOT NULL DEFAULT 0,
    category_spread integer NOT NULL DEFAULT 0,
    hiring_activity_score numeric(5,1) NOT NULL DEFAULT 0,
    seniority_distribution jsonb DEFAULT '{}',
    created_at timestamptz DEFAULT now(),
    UNIQUE (company_id, snapshot_date)
);

CREATE INDEX idx_hiring_signals_company ON hiring_signals(company_id);
CREATE INDEX idx_hiring_signals_date ON hiring_signals(snapshot_date DESC);

-- One live A-F intent grade per company (cache with TTL)
CREATE TABLE IF NOT EXISTS company_intent_scores (
    id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    company_id uuid NOT NULL REFERENCES companies(id) ON DELETE CASCADE UNIQUE,
    intent_grade char(1) NOT NULL CHECK (intent_grade IN ('A','B','C','D','F')),
    intent_score integer NOT NULL CHECK (intent_score BETWEEN 0 AND 100),
    activity_score numeric(5,1) DEFAULT 0,
    velocity_score numeric(6,2) DEFAULT 0,
    intensity_score numeric(6,2) DEFAULT 0,
    freshness_ratio numeric(5,3) DEFAULT 0,
    computed_at timestamptz DEFAULT now(),
    expires_at timestamptz DEFAULT (now() + interval '24 hours'),
    created_at timestamptz DEFAULT now(),
    updated_at timestamptz DEFAULT now()
);

CREATE INDEX idx_intent_scores_grade ON company_intent_scores(intent_grade);
CREATE INDEX idx_intent_scores_expires ON company_intent_scores(expires_at);

-- Seeded thresholds for grade boundaries (admin-tunable)
CREATE TABLE IF NOT EXISTS signal_baselines (
    id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    metric_name text NOT NULL,
    grade char(1) NOT NULL CHECK (grade IN ('A','B','C','D','F')),
    min_value numeric NOT NULL,
    created_at timestamptz DEFAULT now(),
    UNIQUE (metric_name, grade)
);

-- Seed default thresholds (matches search_config.py)
INSERT INTO signal_baselines (metric_name, grade, min_value) VALUES
    ('hiring_activity_score', 'A', 70),
    ('hiring_activity_score', 'B', 50),
    ('hiring_activity_score', 'C', 25),
    ('hiring_activity_score', 'D', 10),
    ('hiring_activity_score', 'F', 0)
ON CONFLICT (metric_name, grade) DO NOTHING;
