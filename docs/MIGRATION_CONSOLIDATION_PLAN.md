# Migration Consolidation Plan — Audit A1 + A2

**Status:** Scoping doc. No code in this commit.
**Owner:** TBD (ops + backend).
**Effort:** High. Requires live Supabase access to confirm authoritative state.
**Blocks:** Nothing critical, but the repo cannot be reproduced from migration
files alone until this is done. A new contributor cannot stand up a parity
dev database with confidence.

## Why this matters (TL;DR)

Three problems compound each other:

1. **Three migration directories with overlapping numbers.** A future
   contributor cannot infer which file ran in production from the repo
   alone.
2. **One number used twice (#008) in `database/`.** Filesystem-sort order
   decides which DDL lands first — undefined behaviour.
3. **At least six tables exist in live Supabase with no `CREATE TABLE`
   migration anywhere in the repo** (`referral_codes`, `referral_clicks`,
   `digest_preferences`, `job_pipeline`, `user_behavior_summary`,
   `user_industry_patterns`). `backend/database/026_rls_unprotected_tables.sql`
   adds RLS *to tables it never defined*. The schema lives only in the
   live DB.

Either of these alone is recoverable; together they make it impossible
to certify what the production schema is without querying it directly.

## Current state of the three tracks

### `database/` — 001–019, with gaps + duplicates + a few un-numbered files
| File | Purpose | Status |
|---|---|---|
| 001-007 | Saved companies, shortlisted jobs, profile fields, ontology keys, tracking tables, kanban status, contacted status | Looks like original schema bootstrap |
| **008_add_rls_policies.sql** | Creates `audit_logs` + RLS on `user_profiles`, `conversation_sessions` | **Numbered 008** |
| **008_create_sent_emails.sql** | Creates `sent_emails` table (FK to `auth.users` without CASCADE) | **Also numbered 008 — DUPLICATE** |
| 009-015 | Email events, webhook hardening, status constraint, schema cleanup, fact sheet, outreach controls, rejection reasons | OK |
| (no 016 file) | — | **Gap** |
| 017_raw_cv_storage.sql | Raw CV storage column | OK |
| 018_voice_cost_tracking.sql | Voice cost tracking | OK |
| 019_fact_sheet.sql | Fact sheet | OK |
| SAFE_user_interactions.sql | `user_feedback`, `user_bookmarks`, `user_reports` with **VARCHAR(255)** user_id | **Un-numbered; conflicts with SIMPLE** |
| SIMPLE_user_interactions.sql | Same tables but with **TEXT** user_id | **Un-numbered; conflicts with SAFE** |
| add_conversation_foreign_keys.sql, add_missing_folder_columns.sql, add_text_columns.sql, audit_functions.sql, auth_migration.sql, company_enhancements.sql, create_conversation_functions.sql, custom_enhanced_data.sql, fix_conversation_function_types_v2.sql, fix_interaction_logs_foreign_key.sql, init.sql, job_seeker_priority_data.sql, job_seeker_priority_enhancements.sql, rollback_company_enhancements.sql, rollback_job_seeker_priorities.sql, simple_conversation_fields.sql | Un-numbered, mixed bootstrap + patches | **Unknown if applied** |

### `backend/database/` — 011–036 (sparse), the current "active" track
| Files | Scope |
|---|---|
| 011-016 | Skills extraction, persona+LMR, industry mappings, user preferences, conversation summary, **RLS enforcement** |
| (gaps: 017, 018, 019, 021, 022, 023) | — |
| 020 | Voice session columns |
| 024 | Hiring signals |
| 025 | Drop orphaned tables |
| 026 | RLS on unprotected tables (the migration that flagged A2 — references 6 undocumented tables) |
| 027 | Schema integrity (FK CASCADE on 8 tables) |
| 028 | Terms consent |
| 029 | Contact usage daily counters |
| 030 | Cached LMR industries |
| 031 | Jobs status + last_seen index |
| 032 | Voice session transcripts |
| **033** | RLS for user_reports + reminders (audit A3) |
| **034** | sent_emails ON DELETE SET NULL (audit C5) |
| **035** | UNIQUE constraints on natural keys (audit C4) |
| **036** | background_jobs table (audit D1) |

### `backend/migrations/` — 001–010 + 5 timestamped files
| Files | Scope |
|---|---|
| 001-010 | Phantom columns, job language description, company_contacts, Prospeo waterfall, tracking tables, kanban enhancements, contacted status, persona_summary_json, subscription status, Stripe billing |
| 20260120_create_company_contacts.sql | Re-creation? duplicate of 003? **Number collision with 001-010** |
| 20260410 | RLS shared compliance tables |
| 20260412 (×2) | Assessment confidence/evidence, voice_session_summaries |
| 20260414 | years_experience column |
| rename_target_company_to_target_company_type.sql | Column rename |

## Open questions (need ops/backend pairing to resolve)

1. **Which directory ran in production?** Most likely answer: `backend/database/`
   for the recent additions (it reaches 036) AND `backend/migrations/` for the
   earlier feature-scoped migrations (it has the timestamped files).
   `database/` may be the historical pre-monorepo schema dump that no longer
   runs but was kept as documentation. **This must be confirmed by querying
   live Supabase**, not guessed.
2. **What's the live state of the 6 undocumented tables (audit A2)?**
   Schema unknown. RLS migration 026 assumes column `user_id`. The actual
   types, FK behaviour, and column lists are not in version control.
3. **Did `database/008_create_sent_emails.sql` and `008_add_rls_policies.sql`
   both run?** If yes, in which order? The current `sent_emails` table in
   prod can answer this.
4. **Was `SAFE_user_interactions.sql` or `SIMPLE_user_interactions.sql`
   applied?** They define the same 3 tables with different column types
   (audit C1 — VARCHAR vs UUID/TEXT mismatch).

## Plan (4 phases, each independent)

### Phase 1 — Audit live Supabase (read-only, 1 day)

Run the SQL snippets below against the production Supabase project (via the
SQL editor or `supabase db dump --data-only=false`). The goal is a
**ground-truth schema snapshot**.

```sql
-- 1. List every public table and row count.
SELECT table_name,
       (SELECT COUNT(*) FROM ONLY public."<table>") AS row_count  -- substitute
FROM information_schema.tables
WHERE table_schema = 'public'
ORDER BY table_name;

-- 2. Full DDL for the 6 undocumented tables.
\d+ public.referral_codes
\d+ public.referral_clicks
\d+ public.digest_preferences
\d+ public.job_pipeline
\d+ public.user_behavior_summary
\d+ public.user_industry_patterns

-- 3. user_id column types across all user-scoped tables (C1 question).
SELECT table_name, column_name, data_type, udt_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND column_name = 'user_id'
ORDER BY table_name;

-- 4. All foreign-key constraints + their ON DELETE behaviour.
SELECT c.conrelid::regclass AS table_name, c.conname,
       confrelid::regclass AS references_table, c.confdeltype
FROM pg_constraint c
WHERE c.contype = 'f'
  AND c.conrelid::regclass::text NOT LIKE 'auth.%'
ORDER BY table_name;

-- 5. Indexes (for sanity-checking 037+ index plans).
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename, indexname;
```

**Deliverable for Phase 1:** A new file `docs/LIVE_SCHEMA_SNAPSHOT_2026-MM-DD.md`
checked in alongside the snapshot output. This becomes the authoritative
reference until reverse-engineered migrations land.

### Phase 2 — Reverse-engineer the 6 undocumented tables (1 day)

Author migrations against the Phase 1 snapshot, one file per table:

- `037_create_referral_codes.sql`
- `038_create_referral_clicks.sql`
- `039_create_digest_preferences.sql`
- `040_create_job_pipeline.sql`
- `041_create_user_behavior_summary.sql`
- `042_create_user_industry_patterns.sql`

Each migration should use `CREATE TABLE IF NOT EXISTS` so re-running against
the live DB is a no-op, and re-applying against an empty dev DB recreates
the table. Each must:

- Match the live column list exactly (types from Phase 1).
- Add FK to `auth.users(id) ON DELETE CASCADE` if user_id is present.
- Re-state the indexes the live table has.
- Drop the assumption that `user_id` is UUID; if Phase 1 shows VARCHAR,
  schedule a separate UUID conversion migration (C1).

### Phase 3 — Resolve the duplicate `008` + rename SAFE/SIMPLE (½ day)

Choose one of two equivalent strategies — both involve a SQL deploy:

**Option A — Rename in the repo only (preferred):**

- Move `database/008_create_sent_emails.sql` → `database/009_create_sent_emails.sql`
- Renumber subsequent `database/009*..019*` files by +1.
- Drop one of `SAFE_user_interactions.sql` / `SIMPLE_user_interactions.sql`
  based on Phase 1 (whichever matches live).
- Tag the kept file `020_create_user_interactions.sql` (or similar number
  that doesn't collide with `backend/database/`).
- Add a `database/_archived/` dir for un-numbered files (`auth_migration.sql`
  etc.) that were already applied; keep them for history but mark as not
  re-runnable.

**Option B — Adopt `backend/database/` as the single source of truth:**

- Move ALL of `database/*.sql` and `backend/migrations/*.sql` into
  `backend/database/_legacy/`. Mark as "ran historically — do not re-apply."
- Going forward, only `backend/database/NNN_*.sql` files run. Numbers keep
  sequencing from 036 onwards.

Both options leave the live DB untouched. The risk is purely cognitive: a
future developer running migrations in dev needs a clear answer.

### Phase 4 — Add a migration runner (1 day)

Currently every migration is "paste SQL into Supabase". Add a tracking
table + a runner script:

```sql
CREATE TABLE IF NOT EXISTS schema_migrations (
    filename TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    applied_by TEXT,
    checksum TEXT
);
```

A simple Python runner:

- Reads `backend/database/*.sql` in lexical order.
- For each, checks `SELECT 1 FROM schema_migrations WHERE filename = $1`.
- If absent: executes the SQL inside a transaction, then inserts the
  filename + sha256 of the file.
- Fails loudly if a previously-applied file's checksum has changed (someone
  edited a landed migration).

Backfill on first run:

```sql
INSERT INTO schema_migrations (filename, applied_at, applied_by)
SELECT unnest(ARRAY[
  '011_add_extracted_skills.sql',
  '012_persona_and_lmr.sql',
  -- … every backend/database/ file currently applied to prod
]), NOW(), 'phase4_backfill';
```

This is the foundation for audit C2 (no migration tracking).

## Order of operations (recommended)

1. Phase 1 first (read-only, can be done by anyone with prod SQL access).
2. Phase 2 second (depends on Phase 1's snapshot; pure repo work).
3. Phase 3 + Phase 4 can run in parallel after Phase 2.

## Out of scope (deliberately deferred)

- VARCHAR→UUID on `user_id` for the 3 SAFE/SIMPLE tables (audit **C1**) —
  a separate, riskier migration that needs data validation first.
- A full alembic migration. The proposed runner in Phase 4 is intentionally
  minimal. Adopt alembic later if the team prefers (e.g. for downgrades).

## Risks

- **Schema drift discovered during Phase 1.** Live tables may have columns
  the repo never knew about. The snapshot must be the source of truth even
  if it disagrees with migration files.
- **An undocumented migration was run that we cannot re-derive.** Mitigation:
  the `schema_migrations` table starts empty; only Phase-1-blessed migrations
  count as "already applied".
- **A team member edits a "landed" migration.** Phase 4's checksum check
  catches this on next run; CI should enforce a no-edit policy on any file
  in `backend/database/` older than 7 days.

---
*Drafted for audit items A1 + A2. Update this doc as the phases land.*
