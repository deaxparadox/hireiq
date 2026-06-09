-- Migration 056: Add enriched_company column to employer_orgs
-- S1-08: Store PredictLeads-derived company profile for Arika context injection
-- Fields: size_band, industry, funding_stage, location, specialties, tech_stack, source, enriched_at

ALTER TABLE employer_orgs
  ADD COLUMN IF NOT EXISTS enriched_company jsonb DEFAULT NULL;
