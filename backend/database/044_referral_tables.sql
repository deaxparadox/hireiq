-- 044_referral_tables.sql
--
-- Creates referral_codes and referral_clicks tables.
-- These were referenced in services/referral/referral_service.py and
-- in migration 026_rls_unprotected_tables.sql (RLS policies), but the
-- CREATE TABLE was never written — tables don't exist in production.
-- Bug #5 fix (SPEC-080: ensure_code now awaited) silently fails until
-- these tables exist.

-- ── referral_codes ────────────────────────────────────────────────────────────
-- One 8-char alphanumeric code per user. Used as a referral link identifier.

CREATE TABLE IF NOT EXISTS referral_codes (
    id          uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     uuid        NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    code        text        NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id),   -- one code per user
    UNIQUE (code)       -- codes are globally unique
);

CREATE INDEX IF NOT EXISTS idx_referral_codes_code
    ON referral_codes (code);

CREATE INDEX IF NOT EXISTS idx_referral_codes_user_id
    ON referral_codes (user_id);

ALTER TABLE referral_codes ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS users_own_referral_codes ON referral_codes;
CREATE POLICY users_own_referral_codes ON referral_codes
    FOR ALL
    USING (user_id = auth.uid());


-- ── referral_clicks ───────────────────────────────────────────────────────────
-- Tracks every click on a referral link. One click can be converted
-- (new signup attributed to this referral).

CREATE TABLE IF NOT EXISTS referral_clicks (
    id               uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    referral_code    text        NOT NULL REFERENCES referral_codes(code) ON DELETE CASCADE,
    ip_hash          text        DEFAULT null,  -- sha256 of visitor IP, for dedup
    converted        boolean     NOT NULL DEFAULT false,
    converted_at     timestamptz DEFAULT null,
    referred_user_id uuid        DEFAULT null REFERENCES auth.users(id) ON DELETE SET NULL,
    clicked_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_referral_clicks_code
    ON referral_clicks (referral_code, converted);

CREATE INDEX IF NOT EXISTS idx_referral_clicks_referred
    ON referral_clicks (referred_user_id) WHERE referred_user_id IS NOT NULL;

-- No RLS on referral_clicks — service role reads them for stats.
-- Candidate users can only see their own via referral_codes join.
