# Foreign-Key ON DELETE policy

When you add a new FK to a Postgres table, this is the decision matrix.
Migrations 008, 027, 034 each made their own call in isolation — the
result was three inconsistent patterns on `sent_emails` alone. This
doc captures the rule going forward so a future migration doesn't drift.

## TL;DR

| Foreign key references… | ON DELETE behaviour | Rationale |
|---|---|---|
| `auth.users(id)` | **CASCADE** | The user exercised GDPR right-to-erasure or admin deleted them. Everything user-scoped goes with them. |
| Another user-owned record (e.g. `saved_companies.id`, `company_contacts.id`) | **SET NULL** | The user removed their kanban entry. We preserve the audit-trail row (e.g. `sent_emails`) but unlink it. |
| A shared / global record (e.g. `companies.id`, `jobs.id`) | **RESTRICT** | These rows belong to nobody and shouldn't disappear out from under references. If you genuinely want to delete a `companies` row, you must clean up its dependents first. |
| A lookup/dictionary table (`industries.id`, `skills.id`) | **RESTRICT** | Same as above. Treat lookup tables as immutable. |

## Why these defaults

1. **CASCADE for `auth.users`** is correct because the user owns the data.
   GDPR Art 17 ("right to erasure") requires propagation; without
   CASCADE we'd need an explicit `DELETE FROM …` for every user-scoped
   table at the application layer (which the GDPR delete sweep in
   `routes/user_routes.py` does as belt-and-suspenders). CASCADE is the
   primary mechanism; the app-level sweep is the safety net.

2. **SET NULL for user-owned secondary records.** Example:
   `sent_emails.contact_id → company_contacts.id`. If the user removes a
   contact from their kanban, we keep the email-sent fact in
   `sent_emails` (it's a domain event that actually happened) but null
   the back-reference. The fact survives; the lookup goes stale, as it
   should. The user's right to clean up their kanban shouldn't
   retroactively rewrite history.

3. **RESTRICT for shared / global tables.** The `companies` and `jobs`
   tables are populated by PredictLeads and shared across all users. A
   stray `DELETE FROM companies WHERE id = …` should fail loudly if
   anyone is referencing it. If you truly need to remove a company,
   write a migration that cleans up dependents first.

4. **Avoid SET DEFAULT, NO ACTION (the default), and partial CASCADE
   trees.** SET DEFAULT requires you to maintain a sentinel row; NO
   ACTION silently leaves orphan rows when the parent goes away (the
   bug 027 fixed); partial CASCADE trees create surprise data loss.

## Adding a new FK — checklist

- [ ] Pick the rule from the table above.
- [ ] Decide what should happen if a parent row is deleted while child
      rows reference it. Write a one-line comment in the migration
      explaining the choice (so the next person doesn't have to re-derive
      it from this doc).
- [ ] Run the pre-flight orphan census from `027_schema_integrity.sql`'s
      header. If orphans exist, decide whether to delete or backfill
      before the migration. Don't ship a migration that aborts on FK
      validation against existing data.
- [ ] Confirm `GDPR_DELETE_OPERATIONS` in `routes/user_routes.py`
      includes the new table if it's user-scoped. CASCADE handles most
      cases automatically but the explicit sweep is the safety net for
      deployments where 027 isn't applied yet.

## Current state (as of 2026-05-11, post-migrations 027-039)

CASCADE on `user_id` → `auth.users(id)`:
- `user_profiles`
- `saved_companies`
- `shortlisted_jobs`
- `activities`
- `reminders`
- `conversation_sessions`
- `interaction_logs`
- `sent_emails`

SET NULL on user-owned secondary refs (migration 034):
- `sent_emails.contact_id → company_contacts(id)`
- `sent_emails.company_id → saved_companies(id)`

Verify with:

```sql
SELECT conrelid::regclass AS tbl, conname, confdeltype
FROM pg_constraint
WHERE contype = 'f'
  AND confrelid IN (
    'auth.users'::regclass,
    'public.company_contacts'::regclass,
    'public.saved_companies'::regclass
  )
ORDER BY tbl;
-- confdeltype legend: a=NO ACTION, r=RESTRICT, c=CASCADE, n=SET NULL, d=SET DEFAULT
```

## Open question (defer until needed)

`audit_logs` deliberately uses pseudonymisation rather than deletion
(see `routes/user_routes.py:455` — actor_email is hashed on GDPR
delete). If we add an `audit_logs.actor_id → auth.users(id)` FK in
the future, use **SET NULL** so the trail of who-did-what-when survives
the user's deletion. Document it here when that lands.
