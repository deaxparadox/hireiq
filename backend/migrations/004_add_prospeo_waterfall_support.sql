-- Migration: Add Prospeo waterfall enrichment support
-- Feature: FIX #6 - Waterfall enrichment (Apollo → Prospeo → LinkedIn)
-- Created: 2026-01-20

-- Add Prospeo-specific columns
ALTER TABLE company_contacts
ADD COLUMN IF NOT EXISTS prospeo_person_id TEXT;

ALTER TABLE company_contacts
ADD COLUMN IF NOT EXISTS prospeo_fetched_at TIMESTAMPTZ;

ALTER TABLE company_contacts
ADD COLUMN IF NOT EXISTS prospeo_raw_response JSONB;

-- Add why_them column (UX improvement)
ALTER TABLE company_contacts
ADD COLUMN IF NOT EXISTS why_them TEXT;

-- Update source_provider constraint to include 'prospeo'
ALTER TABLE company_contacts
DROP CONSTRAINT IF EXISTS check_source_provider;

ALTER TABLE company_contacts
ADD CONSTRAINT check_source_provider
CHECK (source_provider IN ('apollo', 'prospeo', 'manual', 'linkedin_search_link'));

-- Index for Prospeo lookups
CREATE INDEX IF NOT EXISTS idx_company_contacts_prospeo_id ON company_contacts(prospeo_person_id);

-- Add unique constraint for Prospeo deduplication
-- (Only add if not exists - may conflict with existing data)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'unique_company_prospeo_contact'
    ) THEN
        ALTER TABLE company_contacts
        ADD CONSTRAINT unique_company_prospeo_contact
        UNIQUE (company_id, prospeo_person_id);
    END IF;
EXCEPTION
    WHEN duplicate_table THEN NULL;
    WHEN others THEN NULL;
END $$;

-- Comment update
COMMENT ON TABLE company_contacts IS 'Cached contact suggestions for saved companies. Supports waterfall enrichment: Apollo → Prospeo → LinkedIn fallback. Contacts cached for 30 days.';
