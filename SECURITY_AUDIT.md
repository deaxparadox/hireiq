# Security Audit — 2026-04-08 (Updated 2026-04-09)

Every finding was verified against actual source code on `main`.
File paths include line numbers for easy lookup.

**Fixed in this audit session:** SEC-01, SEC-04, SEC-05, SEC-07, SEC-08, SEC-09, SEC-11, SEC-20, SEC-21, DB-02, API-03
**Fixed by Deepanshu (BUG-4 PR #37):** SEC-11

---

## S0 — Critical (Fix Before Deployment)

### SEC-02: Service role key used for ALL database operations — RLS bypassed
**File:** `backend/utils/db_auth.py` — `get_shared_supabase()`
**What:** `get_shared_supabase()` uses `settings.backend_database_key` which prefers the
service role key. Every DB query in the entire app runs with service role privileges,
bypassing Supabase Row Level Security completely. All authorization depends on
application-level `user_id` filtering. One missing `.eq("user_id", ...)` in any route
= direct data breach with no safety net.

### SEC-03: httpOnly cookie is a dead letter — all auth uses localStorage (XSS-vulnerable)
**Files:** `frontend/lib/apiClient.ts:84-91`, `frontend/hooks/useAuth.ts:62-63`
**What:** The backend sets an httpOnly cookie via `POST /auth/session` (`auth_routes.py:72`),
but `apiClient.ts` (the centralized API client) never sends `credentials: 'include'`.
It reads the JWT from localStorage and sends it as a Bearer header. This means:
- The httpOnly cookie is never used for API calls
- The JWT is always in localStorage, accessible to any JS on the page
- An XSS vulnerability anywhere = full account takeover

---

## S1 — High (Fix Before Launch)

### SEC-06: Email verification parsed but never enforced
**File:** `backend/middleware/auth.py:77`
**What:** `email_confirmed = user_data.get("email_confirmed_at") is not None` is set on
`AuthenticatedUser` but never checked as a condition for access anywhere.
Unverified email accounts have full access to all authenticated endpoints.

### SEC-10: 80+ print() statements leak PII to stdout in production
**Files:** `backend/utils/db_auth.py` (~80 calls)
**Assigned to:** Deepanshu
**What:** `db_auth.py` prints emails, user IDs, profile data, and session IDs on every
DB operation. In production these go to container logs — PII exposure.

---

## S2 — Medium

### SEC-12: Debug endpoints only gated by settings.debug, not admin auth
**Files:** `backend/routes/admin_routes.py:403,488,522`, `backend/routes/contacts_routes.py:390`
**What:** These endpoints check `if not settings.debug: raise HTTPException(404)` but do NOT
require admin authentication:
- `POST /metrics/search/reset`
- `POST /metrics/fallback/mode/{mode}`
- `GET /debug/context/{thread_id}` — dumps full conversation for ANY thread_id
- `POST /api/contacts/seed`
When DEBUG=true, any authenticated user can access them. `/debug/context` has no
ownership check — any user can read any other user's conversation.
**Note:** SEC-04 fix now blocks DEBUG=true in production, so these are unreachable in prod.

### SEC-13: 3+ routes accept raw request.json() with no schema validation
**Files:**
- `backend/routes/user_routes.py:149` — `PUT /user/profile` legacy path
- `backend/routes/companies_routes.py:836` — `PATCH /saved/{id}/status`
- `backend/routes/companies_routes.py:931` — `DELETE /saved/remove`
- `backend/routes/user_interactions_routes.py:1048` — `POST /session/validate` (also no auth)
**What:** These routes parse raw JSON dicts with no Pydantic model. No type checking,
no field allowlisting, no length validation.

### SEC-14: Resume upload validates extension only, not MIME type or magic bytes
**File:** `backend/routes/resume_routes.py:50-54`, `backend/services/resume_parser.py:17`
**What:** Only checks `.pdf` and `.docx` file extensions. A renamed malicious file passes
the extension check and gets processed by pdfplumber/python-docx directly.
No virus/malware scanning.

### SEC-15: Request size middleware bypassed by chunked transfer encoding
**File:** `backend/middleware/request_size.py`
**What:** Only checks `Content-Length` header. Chunked requests (no Content-Length) bypass
the 1MB body limit entirely.

### SEC-16: Anonymous users can submit feedback/bookmarks for any thread_id
**File:** `backend/routes/user_interactions_routes.py:140-273,388-515`
**What:** `validate_session` at line 37-85 only checks ownership when `user_id` is provided.
Anonymous users can submit feedback or create bookmarks targeting any thread_id.

### SEC-17: Rate limiting is in-memory per-process, not distributed
**File:** `backend/middleware/rate_limit.py:63`
**What:** `self._store: dict[str, Tuple[int, float]]` is per-process. With multiple workers
(gunicorn/uvicorn), each worker has its own counter. A 200/min limit becomes
200*N/min where N = number of workers. No Redis or distributed backing store.

---

## S3 — Low / Informational

### SEC-18: Cookie max_age (7 days) exceeds token lifetime (~1 hour)
**File:** `backend/routes/auth_routes.py:74`
**What:** httpOnly cookie set with `max_age=7*24*60*60` but Supabase access tokens expire
in ~1 hour. Stale cookie persists for up to 7 days. Backend rejects expired tokens,
but the cookie stays in the browser unnecessarily.

### SEC-19: HSTS without preload, no HTTP redirect in app code
**File:** `backend/middleware/security_headers.py:91-92`
**What:** HSTS header only added when request is already HTTPS. No `preload` directive.
No HTTP-to-HTTPS redirect in application code — relies entirely on infrastructure.

### SEC-22: No account lockout after repeated login failures
**What:** No tracking of failed login attempts, no progressive delays, no account locking.
Entirely delegated to Supabase's defaults. Supabase has its own rate limiting but
no configurable lockout policy by default.

### SEC-23: JWT remains valid after logout until exp claim
**What:** `supabase.auth.signOut()` revokes the refresh token and clears the cookie,
but the access token JWT is valid until its `exp` claim (~1 hour). Standard JWT
limitation. If someone extracts the token before logout, it works until expiry.

---

## DB — Database Schema Design Issues

### DB-01: FK constraints are comments, not real constraints (CRITICAL)
**Files:** `backend/migrations/001_create_saved_companies.sql`, `002_create_shortlisted_jobs.sql`,
`005_create_tracking_tables.sql`
**What:** Core CRM tables have SQL comments like `-- References auth.users(id)` and
`-- References companies(id)` but NO actual `REFERENCES` clause in the DDL.
Affected tables:
- `saved_companies.user_id` — comment says FK to auth.users, no real FK
- `saved_companies.company_id` — comment says FK to companies, no real FK
- `shortlisted_jobs.user_id` — comment says FK to auth.users, no real FK
- `shortlisted_jobs.company_id` — comment says FK to companies, no real FK
- `activities.user_id` — comment says FK to auth.users, no real FK
- `activities.company_id` — comment says FK to saved_companies, no real FK
- `activities.job_id` — comment says FK to shortlisted_jobs, no real FK
- `reminders.user_id` — comment says FK to auth.users, no real FK
- `reminders.company_id` — comment says FK to saved_companies, no real FK
- `user_profiles.user_id` — has UNIQUE but no FK to auth.users
- `conversation_sessions.user_id` — no FK
- `interaction_logs.user_id` — no FK
This is worse than having no comments — it creates false confidence that referential
integrity exists when it doesn't. Orphaned rows are possible on any of these tables.

### DB-03: user_feedback, user_bookmarks, user_reports use TEXT for user_id
**Files:** `backend/migrations/SIMPLE_user_interactions.sql`
**What:** These tables define `user_id TEXT` instead of `user_id UUID`. Since `auth.users.id`
is UUID, a FK constraint is impossible due to type mismatch. Referential integrity
cannot be enforced at DB level for these tables. Also means no type safety — any
string can be inserted as a user_id.

### DB-04: saved_companies missing UNIQUE constraint on (user_id, company_id)
**File:** `backend/migrations/001_create_saved_companies.sql`
**What:** No unique constraint on `(user_id, company_id)` or `(user_id, company_name)`.
A user can save the same company multiple times, creating duplicates.
`shortlisted_jobs` correctly has `UNIQUE(user_id, job_id)` — saved_companies should
have the equivalent.

### DB-05: companies.updated_at dropped but trigger not dropped
**File:** `backend/migrations/story_2_migrate_to_predictleads_schema.sql:81`
**What:** Migration drops `companies.updated_at` column with comment "Use created_at only".
But the trigger `update_companies_updated_at` from `init.sql` was NOT dropped.
If the trigger still exists in Supabase, company UPDATE operations may error because
the trigger tries to set a column that no longer exists.

### DB-06: No soft delete — hard deletes everywhere
**What:** Only `user_bookmarks` has `is_deleted BOOLEAN`. Every other table uses hard
`DELETE` operations:
- `reminders`: `.delete().eq("id", ...)` at `tracking_routes.py:471`
- `saved_companies`: `.delete().eq("id", ...)` at `companies_routes.py:999`
- `shortlisted_jobs`: `.delete().eq(...)` at `jobs_routes.py:218`
- `company_contacts`: `.delete().lt("expires_at", ...)` at `cleanup_service.py:53`
- GDPR: 13 tables wiped via `.delete().eq("user_id", ...)` at `user_routes.py:298`
No `deleted_at` timestamp exists on any table. Deleted data is unrecoverable.

### DB-07: updated_at inconsistent — some columns exist without triggers
**What:** `company_contacts` has an `updated_at` column but no auto-update trigger —
the value stays at its initial default forever. `sent_emails` has no `updated_at`
at all despite engagement fields being updated by webhooks. Tables with working
triggers: `companies` (but column was dropped — see DB-05), `user_profiles`,
`shortlisted_jobs`, `reminders`, `user_preferences`.

### DB-08: sent_emails FK to auth.users has no ON DELETE rule
**File:** `backend/migrations/008_create_sent_emails.sql`
**What:** `user_id UUID NOT NULL REFERENCES auth.users(id)` — no `ON DELETE` specified,
which defaults to `RESTRICT`. If a user is deleted from `auth.users` (or via Supabase
dashboard), the FK blocks the delete because `sent_emails` rows still reference them.
The GDPR endpoint at `user_routes.py:265` now deletes `sent_emails` (DB-02 fixed),
but the FK on auth.users side would still block if auth.users deletion is attempted directly.

### DB-09: Multiple tables created outside migration files
**What:** At least 5 tables were created directly in Supabase dashboard with no migration:
- `user_assessments` (13 cols) — referenced in `db_auth.py:238-262`
- `jobs` (29 cols) — original CREATE TABLE missing, only ALTER TABLE in migrations
- `conversation_folders` — referenced in FK from `conversation_sessions`
- `user_behavior_summary` — referenced in GDPR delete list
- `user_industry_patterns` — referenced in GDPR delete list
The schema cannot be reconstructed from migration files alone. There is no single
version-controlled source of truth for the database schema.

---

## API — API Design Issues

### API-01: db_auth functions return full rows via .select("*") — no field filtering
**File:** `backend/utils/db_auth.py:222,247,611,749,795`
**What:** 5 core data-access functions use `.select("*")`:
- `get_user_profile()` (:222) — returns all 36 columns of `user_profiles`
- `get_user_assessments()` (:247) — returns all 13 columns of `user_assessments`
- `get_user_interaction_history()` (:611) — returns full `interaction_logs` rows
- `get_user_engagement_metrics()` (:749) — returns full rows from two tables
- `get_migration_status()` (:795) — returns full `migration_status` rows
Some callers apply sanitization afterward (tracking_routes, companies_routes, jobs_routes),
but many don't — they pass raw rows to the response. If a column is added to a table
(e.g., an internal flag), it automatically leaks to every client.
**Fix:** Use explicit `.select("col1, col2, ...")` in db_auth so the DB layer never
returns more than needed, regardless of what callers do.

### API-02: PrivateFactSheet returned to frontend via GET /user/profile
**File:** `backend/routes/user_routes.py:38-71`
**What:** `get_user_profile()` fetches all 36 columns, `split_profile()` divides them into
CandidateProfile, SearchBrief, and PrivateFactSheet. All three are returned to the
client. PrivateFactSheet includes fields like `raw_cv_text`, `other_applications`,
`negotiation_notes`, `personal_context` — data explicitly labeled "never shared with
employers" that shouldn't need to reach the browser at all for most views.

### API-04: GET /unsubscribe performs DB writes — HTTP verb misuse
**File:** `backend/routes/unsubscribe_routes.py:19-20`
**What:** `@router.get("")` endpoint performs two write operations:
- UPSERT into `suppression_list`
- UPDATE on `company_contacts` (sets `email_status = 'unsubscribed'`)
GET must be safe and idempotent per RFC 7231. Practical risks:
- Browser prefetch and link scanners can trigger unsubscribes
- Proxy caches may replay the request
- Browser back/forward navigation re-fires the mutation
This exists because email unsubscribe links are traditionally GET (email clients only
support GET links). Fix: GET renders a confirmation page, POST performs the mutation.

---

## CODE — Code Quality / Maintainability Issues

### CODE-01: 8 god components over 500 lines each
**Files:**
- `frontend/components/dashboard/SavedCompaniesKanban.tsx` — 989 lines
- `frontend/components/profile/ProfileModal.tsx` — 946 lines
- `frontend/components/profile/ResumeTab.tsx` — 883 lines
- `frontend/components/portfolio/PortfolioRenderer.tsx` — 712 lines
- `frontend/components/tracking/TrackingModal.tsx` — 698 lines
- `frontend/components/tracking/ReminderWidget.tsx` — 669 lines
- `frontend/components/chat/ChatInterface.tsx` — 549 lines
- `frontend/components/dashboard/ApplicationMaterialsModal.tsx` — 533 lines
**What:** Each of these handles state management, data fetching, and UI rendering in a
single component. Untestable, unreviewable, and any change risks breaking unrelated
parts of the same component.

### CODE-02: 51 direct DB calls in route handlers — no service layer
**Files:** `backend/routes/tracking_routes.py` (18 calls), `backend/routes/companies_routes.py` (15),
`backend/routes/jobs_routes.py` (10), `backend/routes/user_routes.py` (4),
`backend/routes/chat_routes.py` (2), `backend/routes/unsubscribe_routes.py` (2)
**What:** Route handlers make direct `supabase.table()` calls instead of going through
a service layer. Business logic (filtering, transforming, validating) is tangled with
framework code. Changing a DB query means touching route files. Makes testing harder
because you can't test business logic without HTTP context.

### CODE-03: Zero backend linting config — Makefile doesn't exist
**What:** `CLAUDE.md` references `make lint && make format && make type-check` but there is
no `Makefile` in `backend/`. No `pyproject.toml`, `.flake8`, `ruff.toml`, or any Python
linting/formatting config exists. The backend has zero automated code quality enforcement.
Frontend has only `next lint` with default rules — no custom ESLint config, no Prettier.

### CODE-04: 8 empty catch {} blocks in AudioVisualizer.tsx
**File:** `frontend/components/voice/AudioVisualizer.tsx:45,52,59,66,78,297,303,306`
**What:** Eight `catch {}` blocks that silently swallow errors with no logging, no user
feedback, no error tracking. If audio cleanup fails, nobody will ever know.
Backend equivalent: `outreach_limiter.py:29,87,113` catches 7 exception types and
returns empty defaults without logging.

### CODE-05: Inconsistent API response shapes — no standard envelope
**What:** Different routes return different response structures:
- `user_routes.py`: `{"profile": {...}}`
- `tracking_routes.py`: `{"activities": [...], "total": N, "offset": N}`
- `companies_routes.py`: `{"companies": [...]}`
- `chat_routes.py`: `{"message": ..., "panel_data": ..., "extracted_fields": ...}`
- `user_interactions_routes.py`: some return `{"data": [...]}`, others return raw arrays
- Error responses: some use `{"error": "..."}`, others use FastAPI's `{"detail": "..."}`
No standard envelope (like `{data, meta, error}`) exists. Frontend has to handle
each endpoint's response shape individually.

### CODE-06: Zero AbortController usage — fetch calls can't cancel on unmount
**What:** No `AbortController` found anywhere in the frontend codebase. All `fetch` calls
via `apiClient` run to completion even if the component that initiated them unmounts.
For long-running requests (chat streaming, profile polling, search), this means:
- Wasted network/server resources after navigation
- `setState` calls on unmounted components (React warnings)
- Potential race conditions when navigating quickly between pages

### CODE-07: CI doesn't cover general test suite or frontend build
**Files:** `.github/workflows/` — 4 workflows exist but narrowly scoped
**What:** CI covers only: ontology validation, contract tests, tiering tests, golden audit.
Not covered:
- `pytest tests/` (general backend test suite — 96 test files)
- `npm run build` (frontend production build)
- `npm run lint` (frontend linting)
- Frontend tests
- Deployment automation
`tiering-ci.yml:91-95` runs ESLint with `|| true` (non-blocking), so lint failures
are silently ignored. A broken build or failing test suite won't block a PR merge.

### CODE-08: Frontend test coverage is near-zero
**What:** 5 frontend test files exist for ~20+ components:
- `frontend/components/opportunities/__tests__/types.test.ts`
- `frontend/components/opportunities/__tests__/TierBadge.test.ts`
- `frontend/lib/__tests__/profileJourney.test.ts`
- `frontend/e2e/smoke.spec.ts`
- `frontend/e2e/examples.spec.ts`
No tests for: ProfileModal, ChatInterface, SavedCompaniesKanban, Sidebar, any modal,
any form, any auth flow. A change to any component has zero automated verification.

### CODE-09: DOM manipulation bypassing React in 4 patterns
**Files:**
- `frontend/lib/userInteractionsApi.ts:217-231` — `showNotification()` creates divs via
  `document.createElement('div')` and appends to `document.body`. Should use Toast.
- `frontend/components/profile/ProfileModal.tsx:459` — `document.querySelector('.flex-1.overflow-auto')`
  to find a scroll container. Fragile — should use a React ref.
- 4 files duplicate the same download-via-anchor pattern (`SettingsModal.tsx:70`,
  `ActionBar.tsx:65`, `ResumeTab.tsx:391`, `ApplicationMaterialsModal.tsx:223`).
  Should be a shared utility.
- `frontend/components/voice/AudioVisualizer.tsx:260-264` — creates `<audio>` elements
  via `document.createElement("audio")` and appends to body.

### CODE-10: Pagination missing on several list endpoints
**What:** Some endpoints paginate correctly (`tracking_routes.py` has offset/limit,
`user_interactions_routes.py` has page/per_page). But these do not:
- `GET /user/conversations` (`user_routes.py`) — returns all conversations, no pagination
- `GET /admin/users` (`admin_routes.py`) — returns all users, no pagination
- `GET /api/companies/saved` (`companies_routes.py:331`) — has `.limit(limit)` param
  but defaults to returning all if not specified by client
Works fine with 10 test users. Will break at scale.
