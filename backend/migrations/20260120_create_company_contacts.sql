-- Migration: Create company_contacts table
-- Feature: Connect & Engage - Cached, Intent-Aware Contact Suggestions
-- Date: 2026-01-20

-- Drop existing table if it exists (for development)
DROP TABLE IF EXISTS company_contacts;

CREATE TABLE company_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Foreign Keys (FIX #3: Cache lookup by company_id, not company_name)
    company_id UUID REFERENCES companies(id),       -- PRIMARY lookup key (nullable for LLM companies)
    company_name TEXT NOT NULL,                     -- Denormalized for display + LLM company fallback

    -- Contact Info
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    full_name TEXT GENERATED ALWAYS AS (first_name || ' ' || last_name) STORED,
    linkedin_url TEXT,                              -- Primary contact method in MVP
    headline TEXT,                                  -- LinkedIn headline
    current_title TEXT,
    current_department TEXT,                        -- 'Engineering', 'Talent Acquisition', etc.
    seniority TEXT,                                 -- 'IC', 'Manager', 'Director', 'VP', 'C-Suite'

    -- Contact Classification
    contact_type TEXT NOT NULL,                     -- 'internal_recruiter', 'hiring_manager', 'peer', 'dept_head', 'founder', 'external_recruiter'
    relevance_tier TEXT,                            -- 'A', 'B', 'C' - which tier triggered this
    relevance_reason TEXT,                          -- "Recruits for Engineering", "Manages QA team"
    why_them TEXT,                                  -- UX label: "Recruiter for Data roles", "Head of Product likely hiring"

    -- Job Context (FIX #4: Required for Tier A hiring manager precision)
    related_job_id UUID REFERENCES jobs(id),
    related_job_title TEXT,
    target_function TEXT,                           -- 'Engineering', 'Product', 'Data', 'Design'

    -- Location Context (FIX #5: External recruiter locality)
    contact_location TEXT,                          -- Contact's city/country from Apollo
    user_location TEXT,                             -- User's preferred location (for external recruiter matching)

    -- Source Tracking
    source_provider TEXT NOT NULL DEFAULT 'apollo', -- 'apollo' (primary), 'linkedin_fallback' (when Apollo fails)
    apollo_person_id TEXT,                          -- Apollo's unique ID - PRIMARY dedupe key
    apollo_fetched_at TIMESTAMPTZ,
    apollo_raw_response JSONB,

    -- Dedupe Key (FIX #2: Layered deduplication)
    dedupe_key TEXT GENERATED ALWAYS AS (
        LOWER(COALESCE(first_name, '') || '|' || COALESCE(last_name, '') || '|' || COALESCE(current_title, ''))
    ) STORED,

    -- Email (Phase 2 - not exposed in MVP)
    email TEXT,
    email_status TEXT,                              -- 'verified', 'guessed', 'unavailable'

    -- Lifecycle
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '30 days')  -- 30-day TTL
);

-- Constraints (FIX #2: Layered deduplication strategy)
-- Note: Using partial unique indexes instead of table constraints for better NULL handling

-- Primary dedupe: Apollo ID is unique per company (when Apollo provides it)
CREATE UNIQUE INDEX idx_uq_company_apollo
ON company_contacts(company_id, apollo_person_id)
WHERE apollo_person_id IS NOT NULL AND company_id IS NOT NULL;

-- Fallback dedupe for LLM companies (no company_id)
CREATE UNIQUE INDEX idx_uq_company_name_apollo
ON company_contacts(company_name, apollo_person_id)
WHERE apollo_person_id IS NOT NULL AND company_id IS NULL;

-- Secondary dedupe: Hash of name+title when no Apollo ID
CREATE UNIQUE INDEX idx_uq_company_dedupe
ON company_contacts(company_id, dedupe_key)
WHERE apollo_person_id IS NULL AND company_id IS NOT NULL;

-- Indexes (FIX #3: Index by company_id for fast cache lookup)
CREATE INDEX idx_company_contacts_company_id ON company_contacts(company_id);
CREATE INDEX idx_company_contacts_company_name ON company_contacts(company_name);  -- For LLM companies only
CREATE INDEX idx_company_contacts_type ON company_contacts(contact_type);
CREATE INDEX idx_company_contacts_expires ON company_contacts(expires_at);
CREATE INDEX idx_company_contacts_apollo_id ON company_contacts(apollo_person_id);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_company_contacts_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update updated_at
CREATE TRIGGER trigger_company_contacts_updated_at
    BEFORE UPDATE ON company_contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_company_contacts_updated_at();

-- Comment on table
COMMENT ON TABLE company_contacts IS 'Cached contact suggestions for companies, fetched from Apollo with 30-day TTL';
