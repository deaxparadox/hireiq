# Backup and Recovery

Operational runbook for backing up and restoring Trajectry data. Last
reviewed 2026-05-08. Owner: platform/ops.

## What lives where

All durable application data lives in **Supabase Postgres**. The image and
Docker layers are stateless — they can be rebuilt from this repo.

| Data | Storage | Backed up by |
|------|---------|--------------|
| User profiles, jobs, companies, saved/shortlisted, contacts, etc. (~20 tables) | Supabase Postgres | Supabase managed backups |
| Parsed resume text (`user_profiles.raw_cv_text`) | Supabase Postgres (TEXT column) | Supabase managed backups |
| LangGraph conversation checkpoints (prod) | Supabase Postgres via `POSTGRES_CHECKPOINT_URL` | Supabase managed backups |
| Sent-email and email-events log | Supabase Postgres | Supabase managed backups |
| Activity log, interaction log, feedback | Supabase Postgres | Supabase managed backups |

Resume binaries (PDF/DOCX) are parsed at upload time and discarded — only
the extracted text is persisted. There is no Supabase Storage bucket and no
local filesystem upload directory in this codebase. If that changes
(e.g. we start storing original PDFs), this doc must be updated.

## What is NOT backed up

These need a separate process:

- **Secrets / `.env`** — `.gitignore` and the new `.dockerignore` files
  intentionally exclude them. Store production secrets in the platform's
  secret store (Railway/Render/Fly env vars, Vercel project env, AWS
  Secrets Manager, etc.). Keep a copy in the team password manager
  (1Password / Bitwarden) so onboarding and rotation don't depend on the
  platform UI being accessible.
- **Local dev SQLite** (`career_advisor.db`, `*.sqlite3` in backend/) —
  dev-only checkpoint store. Not critical; don't bother backing up.
- **LangSmith traces** — observability only; their retention is handled by
  LangSmith and is not part of our recovery plan.
- **Sentry events** — same as LangSmith. Not authoritative state.

## Supabase backup configuration

**[NEEDS-VERIFY before launch]** Confirm in Supabase Dashboard → Project
Settings → Database → Backups:

- Plan tier (Free / Pro / Team / Enterprise)
- Point-in-time recovery (PITR) enabled or not
- Daily backup retention window (Free: 1 day, Pro: 7 days, Team: 14 days,
  Enterprise: configurable)

For production, the minimum acceptable configuration is **Pro tier with
PITR enabled** so we can recover to any second within the retention window.
Free-tier daily-only backups are not sufficient for a production deploy.

If PITR is enabled, the WAL is continuously archived; recovery RPO is
seconds, not days.

## Recovery runbook

### Scenario A: accidental data corruption (single-row / single-table)

Use this when a bad migration, a buggy backfill, or operator error
clobbers a small slice of data and the bad change is recent (within PITR
window).

1. **Freeze writes**. Either turn off the affected feature flag, scale the
   backend to zero replicas, or set the table's RLS to `false` for writes.
   Confirm no further writes are landing before you start.
2. **Identify the bad commit / time**. Check Sentry, application logs, and
   `git log` for when the buggy code shipped. Note the exact UTC timestamp
   to recover *to* (one minute before the bad change is a safe default).
3. **Snapshot first**. In Supabase Dashboard → Database → Backups, take a
   manual backup of the current (corrupted) state before any restore so
   you can reverse the recovery if needed.
4. **Restore**. Supabase Dashboard → Database → Backups → Point-in-time
   Recovery → pick the timestamp from step 2. Supabase performs the
   restore into a new database; the old DB is preserved.
5. **Cut over**. Supabase swaps the connection string automatically. The
   `SUPABASE_URL` env var does not change; only the underlying database
   does. Verify the backend reconnects (it should — `supabase-py` reuses
   the URL).
6. **Unfreeze** writes once a smoke test on the affected table passes.

### Scenario B: full database loss

Worst case: project deleted, region outage, account takeover. RTO target:
under 4 hours.

1. **Create a new Supabase project** in the same region (or the closest
   region if the original is unavailable).
2. **Restore from the most recent backup**. Supabase Dashboard → Database
   → Backups → Restore. If using a different project, you may need to
   `pg_dump` from the old project and `pg_restore` into the new one.
3. **Update environment variables** (`SUPABASE_URL`, `SUPABASE_ANON_KEY`,
   `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`,
   `POSTGRES_CHECKPOINT_URL`, plus any `NEXT_PUBLIC_SUPABASE_*` for the
   frontend) in the platform secret store. Trigger a redeploy.
4. **Re-issue user sessions**. Existing JWTs were signed with the old
   project's secret. Users will be logged out on next request. This is
   expected — auth recovery is more important than session continuity.
5. **Verify** `/health` is green and a chat smoke test returns companies.

### Scenario C: secrets compromise

Different shape of recovery — data is fine but credentials must rotate.

1. Rotate the Supabase service role key, JWT secret, and any third-party
   API keys (Google, OpenAI, Cartesia, Apollo, Prospeo, Resend, etc.).
2. Update the platform secret store with the new values.
3. **Critical:** if `SUPABASE_JWT_SECRET` rotates, all outstanding session
   JWTs are invalidated. Ensure the frontend's session expiry handling is
   working (`auth_routes.delete_session` returns 200 even on invalid
   tokens — see commit dd5f42a + 5b6e2a1).
4. If `SECRET_KEY` rotates, all unsubscribe tokens and digest tokens
   become invalid. Users with active digest emails will see "link expired"
   on existing emails. Generate fresh tokens on next digest send.

## Test plan (do this before launch)

Recovery procedures that haven't been exercised aren't recovery
procedures. Before production traffic:

- [ ] **[NEEDS-VERIFY]** Confirm Supabase plan tier and PITR window.
- [ ] **[NEEDS-VERIFY]** Take one manual backup via the dashboard so the
      "Backups" tab is non-empty.
- [ ] **[NEEDS-VERIFY]** Run Scenario A end-to-end: corrupt one row in a
      throwaway staging project, restore via PITR, confirm the row
      reverted. Document the time taken.
- [ ] **[NEEDS-VERIFY]** Confirm the team password manager has the
      current values for every `[REQUIRED]` var listed in `.env.example`.
- [ ] **[NEEDS-VERIFY]** Confirm the platform secret store mirrors the
      password-manager values (no drift).

## Out of scope

- Cross-region disaster recovery (we run single-region; if Supabase loses
  a region, RTO is whatever Supabase publishes).
- Application code rollback — handled by `git revert` + redeploy, not a
  database concern.
- User-initiated data deletion (GDPR right-to-erasure) — handled by
  `routes/user_routes.delete_all_data`, not by backup tooling.
