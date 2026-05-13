-- 040_interaction_logs_streamed.sql
-- Adds streamed boolean to distinguish SSE streaming turns from JSON endpoint turns.
-- The column was referenced in routes/chat_routes.py:chat_stream but never migrated
-- to the live database, causing HTTP 400 PGRST204 on every streamed chat turn.

ALTER TABLE interaction_logs
    ADD COLUMN IF NOT EXISTS streamed boolean DEFAULT false;
