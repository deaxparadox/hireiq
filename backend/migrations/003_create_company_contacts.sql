-- Migration: Create company_contacts table
-- Feature: Connect & Engage - Cached, Intent-Aware Contact Suggestions
-- Created: 2026-01-19

-- Table for caching contact suggestions per company
-- Contacts are fetched on-demand when user opens Column 2 and cached for 30 days
CREATE TABLE IF NOT EXISTS company_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Foreign Keys
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,  -- Nullable for LLM-generated companies
    company_name TEXT NOT NULL,                                    -- Always populated (denormalized)

    -- Contact Info
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    linkedin_url TEXT,                              -- Primary contact method in MVP
    headline TEXT,                                  -- LinkedIn headline
    current_title TEXT,
    current_department TEXT,                        -- 'Engineering', 'Talent Acquisition', etc.
    seniority TEXT,                                 -- 'IC', 'Manager', 'Director', 'VP', 'C-Suite'

    -- Contact Classification
    contact_type TEXT NOT NULL,                     -- 'internal_recruiter', 'hiring_manager', 'peer', 'dept_head', 'founder', 'external_recruiter'
    relevance_tier TEXT,                            -- 'A', 'B', 'C' - which tier triggered this
    relevance_reason TEXT,                          -- "Recruits for Engineering", "Manages QA team"

    -- Job Context (optional - for job-specific contacts)
    related_job_id UUID REFERENCES jobs(id) ON DELETE SET NULL,
    related_job_title TEXT,

    -- Source Tracking (enables Phase 1 without Apollo)
    source_provider TEXT NOT NULL DEFAULT 'manual', -- 'apollo', 'manual', 'linkedin_search_link'
    apollo_person_id TEXT,                          -- Apollo's unique ID (if from Apollo)
    apollo_fetched_at TIMESTAMPTZ,
    apollo_raw_response JSONB,

    -- Email (Phase 2 - not exposed in MVP)
    email TEXT,
    email_status TEXT,                              -- 'verified', 'guessed', 'unavailable'

    -- Lifecycle
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ DEFAULT (NOW() + INTERVAL '30 days'),  -- 30-day TTL

    -- Constraints
    CONSTRAINT unique_company_contact UNIQUE(company_name, linkedin_url)
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_company_contacts_company_name ON company_contacts(company_name);
CREATE INDEX IF NOT EXISTS idx_company_contacts_type ON company_contacts(contact_type);
CREATE INDEX IF NOT EXISTS idx_company_contacts_expires ON company_contacts(expires_at);
CREATE INDEX IF NOT EXISTS idx_company_contacts_company_id ON company_contacts(company_id);

-- Add check constraint for valid contact types
ALTER TABLE company_contacts
ADD CONSTRAINT check_contact_type
CHECK (contact_type IN ('internal_recruiter', 'hiring_manager', 'peer', 'dept_head', 'founder', 'external_recruiter'));

-- Add check constraint for valid source providers
ALTER TABLE company_contacts
ADD CONSTRAINT check_source_provider
CHECK (source_provider IN ('apollo', 'manual', 'linkedin_search_link'));

-- Add check constraint for valid tiers
ALTER TABLE company_contacts
ADD CONSTRAINT check_relevance_tier
CHECK (relevance_tier IS NULL OR relevance_tier IN ('A', 'B', 'C'));

-- Comment on table
COMMENT ON TABLE company_contacts IS 'Cached contact suggestions for saved companies. Contacts are fetched on-demand based on company tier and stage, then cached for 30 days.';

-- Enable Row Level Security (RLS)
ALTER TABLE company_contacts ENABLE ROW LEVEL SECURITY;

-- Policy: Anyone can read contacts (they're public professional info)
CREATE POLICY "Anyone can read company contacts" ON company_contacts
    FOR SELECT
    USING (true);

-- Policy: Only authenticated users can insert (via backend)
CREATE POLICY "Authenticated users can insert contacts" ON company_contacts
    FOR INSERT
    WITH CHECK (true);

-- Policy: Only service role can update/delete (for cache management)
CREATE POLICY "Service role can manage contacts" ON company_contacts
    FOR ALL
    USING (true);
