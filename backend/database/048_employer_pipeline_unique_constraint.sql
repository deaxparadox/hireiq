-- Migration 048: Unique constraint on employer_pipeline (org_id, role_id, candidate_hash)
-- Required for the ON CONFLICT upsert in interest_routes.py respond_to_interest().
-- Without this constraint the upsert throws "no unique constraint matching ON CONFLICT"
-- and silently fails -- pipeline table stays empty after candidate consent.

ALTER TABLE employer_pipeline
  ADD CONSTRAINT IF NOT EXISTS employer_pipeline_org_role_candidate_unique
  UNIQUE (org_id, role_id, candidate_hash);
