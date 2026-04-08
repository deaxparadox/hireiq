-- Migration 010: Add Stripe billing identifiers to user_profiles
-- 3h-2: Checkout, portal, and webhook reconciliation use one canonical storage path.

ALTER TABLE user_profiles
    ADD COLUMN IF NOT EXISTS stripe_customer_id TEXT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS stripe_subscription_id TEXT DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS stripe_price_id TEXT DEFAULT NULL;

COMMENT ON COLUMN user_profiles.stripe_customer_id IS
    'Stripe customer identifier for billing portal and checkout reuse. 3h-2.';
COMMENT ON COLUMN user_profiles.stripe_subscription_id IS
    'Active or latest Stripe subscription ID. 3h-2.';
COMMENT ON COLUMN user_profiles.stripe_price_id IS
    'Stripe price ID for the user''s active/latest plan. 3h-2.';
