-- 034_sent_emails_on_delete.sql
--
-- Audit C5: sent_emails FK constraints on contact_id and company_id were
-- created in database/008_create_sent_emails.sql without an ON DELETE
-- clause, so they default to NO ACTION. Deleting a saved_company or
-- company_contact (e.g. a user removes a company from their list) raises
-- a foreign-key violation if any email was ever sent to that company.
--
-- Choice: SET NULL (not CASCADE). The email-sent event is a domain fact
-- that happened in reality; the user's right to clean up their kanban
-- shouldn't retroactively erase that audit trail. GDPR right-to-erasure
-- still works because /user/delete-all-data sweeps sent_emails by user_id.
--
-- user_id keeps its existing ON DELETE CASCADE from
-- backend/database/027_schema_integrity.sql — when an auth.users row is
-- deleted, every row this user owns goes with them. We are NOT changing
-- that here.
--
-- Re-runnable: each DROP CONSTRAINT IF EXISTS guards against partial
-- application. ADD CONSTRAINT names are stable so a re-run is a no-op
-- if the constraint already has the right ON DELETE clause.

DO $$
BEGIN
    -- contact_id → company_contacts(id) SET NULL
    IF EXISTS (
        SELECT 1
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        WHERE t.relname = 'sent_emails'
          AND c.conname = 'sent_emails_contact_id_fkey'
    ) THEN
        ALTER TABLE sent_emails DROP CONSTRAINT sent_emails_contact_id_fkey;
    END IF;
    ALTER TABLE sent_emails
        ADD CONSTRAINT sent_emails_contact_id_fkey
        FOREIGN KEY (contact_id) REFERENCES company_contacts(id) ON DELETE SET NULL;

    -- company_id → saved_companies(id) SET NULL
    IF EXISTS (
        SELECT 1
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        WHERE t.relname = 'sent_emails'
          AND c.conname = 'sent_emails_company_id_fkey'
    ) THEN
        ALTER TABLE sent_emails DROP CONSTRAINT sent_emails_company_id_fkey;
    END IF;
    ALTER TABLE sent_emails
        ADD CONSTRAINT sent_emails_company_id_fkey
        FOREIGN KEY (company_id) REFERENCES saved_companies(id) ON DELETE SET NULL;
END $$;

-- ── Verification ─────────────────────────────────────────────────────────────
-- After running, the two FKs below should show 'n' (SET NULL) in confdeltype.
--
-- SELECT c.conname, c.confdeltype
-- FROM pg_constraint c
-- JOIN pg_class t ON t.oid = c.conrelid
-- WHERE t.relname = 'sent_emails'
--   AND c.conname IN ('sent_emails_contact_id_fkey', 'sent_emails_company_id_fkey');
--
-- confdeltype legend: a=NO ACTION, r=RESTRICT, c=CASCADE, n=SET NULL, d=SET DEFAULT
