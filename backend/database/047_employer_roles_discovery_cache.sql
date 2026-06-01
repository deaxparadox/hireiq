-- Migration 047: Add discovery result cache to employer_roles
-- Persists the last discovery search result per role so the
-- GET /api/employer/discovery/results/{role_id} endpoint can
-- return cached candidates without re-running matching + brief generation.

ALTER TABLE employer_roles
    ADD COLUMN IF NOT EXISTS discovery_cache      JSONB        DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS discovery_cache_at   TIMESTAMPTZ  DEFAULT NULL;
