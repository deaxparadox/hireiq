-- Migration 052: Time-to-first-intro funnel timestamps on employer_roles
-- S2-08: Adds enriched_jd_complete_at and first_discovery_search_at so the
-- full funnel (signup → role → JD → search → interest) can be measured.
-- first_interest_at already exists from migration 046.

ALTER TABLE employer_roles
  ADD COLUMN IF NOT EXISTS enriched_jd_complete_at  timestamptz DEFAULT null,
  ADD COLUMN IF NOT EXISTS first_discovery_search_at timestamptz DEFAULT null;
