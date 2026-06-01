-- Migration 049: employer_notification_preferences
-- Per-user, per-event-type toggles for email and in-app notifications.
-- Rows are created on first PATCH; absence means all channels enabled (default-on).

CREATE TABLE IF NOT EXISTS employer_notification_preferences (
  id             uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id         uuid        NOT NULL REFERENCES employer_orgs(id) ON DELETE CASCADE,
  user_id        uuid        NOT NULL,
  event_type     text        NOT NULL,
  email_enabled  boolean     NOT NULL DEFAULT true,
  in_app_enabled boolean     NOT NULL DEFAULT true,
  updated_at     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, event_type)
);

CREATE INDEX IF NOT EXISTS idx_employer_notif_prefs_user
  ON employer_notification_preferences (user_id);

ALTER TABLE employer_notification_preferences ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS employer_notif_prefs_self ON employer_notification_preferences;
CREATE POLICY employer_notif_prefs_self ON employer_notification_preferences
  FOR ALL USING (user_id = auth.uid());
