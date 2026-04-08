-- Migration 009: Add subscription status fields to user_profiles
-- 3h-1: Trial/active/expired/cancelled gating via one middleware.

ALTER TABLE user_profiles
    ADD COLUMN IF NOT EXISTS subscription_status TEXT NOT NULL DEFAULT 'trial',
    ADD COLUMN IF NOT EXISTS trial_expires_at TIMESTAMPTZ DEFAULT (now() + interval '7 days'),
    ADD COLUMN IF NOT EXISTS subscription_current_period_end TIMESTAMPTZ DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS subscription_started_at TIMESTAMPTZ DEFAULT now(),
    ADD COLUMN IF NOT EXISTS subscription_updated_at TIMESTAMPTZ DEFAULT now();

ALTER TABLE user_profiles
    DROP CONSTRAINT IF EXISTS user_profiles_subscription_status_check;

ALTER TABLE user_profiles
    ADD CONSTRAINT user_profiles_subscription_status_check
    CHECK (subscription_status IN ('trial', 'active', 'expired', 'cancelled'));

COMMENT ON COLUMN user_profiles.subscription_status IS
    'Billing access state for authenticated app features. 3h-1.';
COMMENT ON COLUMN user_profiles.trial_expires_at IS
    'Trial end timestamp for trial users. 3h-1.';
COMMENT ON COLUMN user_profiles.subscription_current_period_end IS
    'Billing period end for cancelled subscriptions that still retain access. 3h-1.';
COMMENT ON COLUMN user_profiles.subscription_started_at IS
    'When the billing lifecycle began for this user. 3h-1.';
COMMENT ON COLUMN user_profiles.subscription_updated_at IS
    'Last subscription status update timestamp. 3h-1.';

-- Grandfather existing rows to avoid retroactive lockout when the feature flag is enabled later.
UPDATE user_profiles
SET
    subscription_status = 'active',
    trial_expires_at = COALESCE(trial_expires_at, now() + interval '7 days'),
    subscription_started_at = COALESCE(subscription_started_at, created_at, now()),
    subscription_updated_at = now()
WHERE user_id IS NOT NULL;
