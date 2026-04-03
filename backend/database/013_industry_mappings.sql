-- SC-18: Auto-resolve unknown LinkedIn industry strings
-- Migration: 013_industry_mappings.sql
-- Date: 2026-04-03
--
-- Why: PredictLeads syncs companies with LinkedIn industry strings that don't
-- match our ontology keys. When unmapped, graph ranking fails (loses ~20% of score).
-- This migration creates tables for auto-learned mappings and review queues.
--
-- Usage: Run this migration in Supabase SQL editor

-- Table 1: Auto-learned mappings (persistent cache of fuzzy match results)
CREATE TABLE IF NOT EXISTS industry_mappings (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    linkedin_string TEXT NOT NULL UNIQUE,
    ontology_key TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'fuzzy',  -- 'fuzzy', 'manual', 'llm_batch'
    confidence FLOAT NOT NULL DEFAULT 0.0,  -- 0.0-1.0 fuzzy match confidence
    verified BOOLEAN DEFAULT FALSE,  -- TRUE after human review
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Index for fast lookups by LinkedIn string
CREATE INDEX IF NOT EXISTS idx_industry_mappings_string
  ON industry_mappings (linkedin_string);

-- Index for finding unverified mappings for review
CREATE INDEX IF NOT EXISTS idx_industry_mappings_verified
  ON industry_mappings (verified) WHERE NOT verified;

-- Column comments for documentation
COMMENT ON TABLE industry_mappings IS
  'Auto-learned LinkedIn industry → ontology key mappings. '
  'Populated by fuzzy resolution at runtime, loaded into memory at startup. '
  'Acts as persistent cache to avoid repeated fuzzy matching.';

COMMENT ON COLUMN industry_mappings.linkedin_string IS
  'Exact LinkedIn industry string as it appears in companies.industry column.';

COMMENT ON COLUMN industry_mappings.ontology_key IS
  'Target ontology key from industries.json (e.g. "information", "healthcare_social"). '
  'Must be a valid key in the ontology.';

COMMENT ON COLUMN industry_mappings.source IS
  'How this mapping was created: '
  'fuzzy = auto-matched via edit distance + token overlap; '
  'manual = human assigned via review script; '
  'llm_batch = Gemini LLM batch mapping.';

COMMENT ON COLUMN industry_mappings.confidence IS
  'Fuzzy match confidence score (0.0-1.0). Higher = better match. '
  'Threshold is 0.70 for auto-acceptance. Below 0.70 goes to unmapped queue.';

COMMENT ON COLUMN industry_mappings.verified IS
  'TRUE after human review confirms mapping is correct. '
  'FALSE for auto-generated mappings awaiting review.';


-- Table 2: Unmapped strings review queue
CREATE TABLE IF NOT EXISTS unmapped_industries (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    linkedin_string TEXT NOT NULL UNIQUE,
    hit_count INTEGER DEFAULT 1,  -- How many companies have this string?
    first_seen TIMESTAMPTZ DEFAULT now(),
    last_seen TIMESTAMPTZ DEFAULT now(),
    resolved BOOLEAN DEFAULT FALSE,  -- TRUE once mapped via industry_mappings
    notes TEXT  -- Optional: admin notes about why it's hard to map
);

-- Index for sorting by impact (high hit_count = affects many companies)
CREATE INDEX IF NOT EXISTS idx_unmapped_industries_count
  ON unmapped_industries (hit_count DESC);

-- Index for finding unresolved strings
CREATE INDEX IF NOT EXISTS idx_unmapped_industries_resolved
  ON unmapped_industries (resolved) WHERE NOT resolved;

-- Column comments for documentation
COMMENT ON TABLE unmapped_industries IS
  'Queue of LinkedIn industry strings that could not be auto-resolved via fuzzy matching. '
  'Review periodically — high hit_count items affect the most companies. '
  'Once manually mapped, mark resolved=TRUE and add entry to industry_mappings.';

COMMENT ON COLUMN unmapped_industries.hit_count IS
  'Number of companies with this industry string. Higher = more urgent to resolve. '
  'Updated via UPSERT on each occurrence (increments if row exists).';

COMMENT ON COLUMN unmapped_industries.resolved IS
  'FALSE = needs review; TRUE = mapped via industry_mappings table. '
  'Set to TRUE via review script after creating corresponding industry_mappings row.';


-- Trigger to update updated_at timestamp on industry_mappings
CREATE OR REPLACE FUNCTION update_industry_mappings_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_industry_mappings_timestamp
BEFORE UPDATE ON industry_mappings
FOR EACH ROW
EXECUTE FUNCTION update_industry_mappings_timestamp();


-- Trigger to update last_seen timestamp on unmapped_industries
CREATE OR REPLACE FUNCTION update_unmapped_industries_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.last_seen = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_unmapped_industries_timestamp
BEFORE UPDATE ON unmapped_industries
FOR EACH ROW
EXECUTE FUNCTION update_unmapped_industries_timestamp();


-- Helpful queries for admins (commented out, copy to run manually)

-- Find unmapped strings by impact
-- SELECT linkedin_string, hit_count, first_seen 
-- FROM unmapped_industries 
-- WHERE NOT resolved 
-- ORDER BY hit_count DESC 
-- LIMIT 20;

-- Find unverified auto-mappings for review
-- SELECT linkedin_string, ontology_key, confidence, source, created_at
-- FROM industry_mappings
-- WHERE NOT verified AND source = 'fuzzy'
-- ORDER BY confidence ASC
-- LIMIT 20;

-- Count total mappings by source
-- SELECT source, COUNT(*) as count, AVG(confidence) as avg_confidence
-- FROM industry_mappings
-- GROUP BY source;
