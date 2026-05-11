# END-TO-END PRODUCTION AUDIT — V2 (FRESH PASS)

**Date:** 2026-05-11
**Branch:** `feature/search-scoring-improvement`
**Last commit at time of audit:** `a84178f` (F2 dynamic robots.ts)
**Predecessor:** `END_TO_END_AUDIT.md` (v1) — most of its A-H items shipped since.

This pass was done after applying migrations 027-039 to live Supabase, wiring Redis for distributed locks + slowapi storage, and shipping the Resend `Idempotency-Key` close-out for audit #25. Three independent passes (backend, frontend, infra/tests/CI) were synthesised here. Counts that follow were spot-checked against the live tree, not just trusted from the scanning passes.

------------------------------------------------------------------------
EXECUTIVE SUMMARY
------------------------------------------------------------------------

**Shipped since v1 (not relisted here):**
- B2 prompt injection (fenced HumanMessage for user profile)
- B3 retention cron + Art 8 age columns (migration 039)
- B4 per-user text-LLM cost ledger + $2/day cap (migration 038)
- C3 datetime.utcnow → now(timezone.utc) *(partial — see CR-2)*
- C5 sent_emails ON DELETE SET NULL (migration 034)
- D1 background_jobs queue + worker (migration 036)
- D2 contacts auto-prep on company save
- D3 distributed locks (Redis now live)
- D4 saved-search alerts + notifications (migration 037)
- D6 Redis URL hardening + slowapi backed by Redis
- D7 request-id middleware + JSON-on-prod structured logging
- E1 /api/ prefix dedup
- F1 root error boundary (`RootErrorBoundary`)
- F2 sitemap origin + dynamic robots.ts disallowing /app/, /admin/, /auth/callback (commit `a84178f`)
- F7 frontend test coverage (122 tests / 17 suites)
- G1 ranker user_preferences read/write
- G3 emails monitoring page at `/app/emails`
- G4 ranker hardening
- H1 browse-side `shown_ids` dedup
- H8 LLM Retry-After parsing
- #11 broken smoke test import fixed
- #25 outreach idempotency (Resend `Idempotency-Key`)
- 027-039 SQL migrations all applied to live DB (verified)
- Migration bugs fixed in repo: 027 DECLARE, 037 IMMUTABLE, 039 column names

**Open critical items from v1, status this turn:**
- A1 migration numbering chaos — partially closed (live state now known)
- A2 four missing tables (`referral_codes`, `referral_clicks`, `digest_preferences`, `job_pipeline`) — code paths still degrade silently
- C1 VARCHAR(255) user_id → UUID — still blocked on production-data migration
- CSP `unsafe-inline` for script-src in prod — open (eval already correctly dev-only)

**Newly surfaced this pass: 18 items below.**

------------------------------------------------------------------------
A. BACKEND CORRECTNESS
------------------------------------------------------------------------

### CR-1. Bare `asyncio.create_task` for background work (not wrapped by `safe_create_task`)
**Severity:** CRITICAL  |  **Effort:** TRIVIAL

Reference: [backend/agents/background_assessment.py:8](backend/agents/background_assessment.py#L8), [backend/agents/voice_agent.py:511,556-557](backend/agents/voice_agent.py#L511)

`safe_create_task()` was introduced specifically so background work that crashes is logged, not silently swallowed. Several spots still use the raw `asyncio.create_task(...)`. When the wrapped coroutine raises, the task is GC'd and Python emits a `Task exception was never retrieved` warning that nothing watches — the failure is invisible in prod.

**Fix:** Replace each bare `asyncio.create_task(coro)` with `safe_create_task(coro, name="...")` from `utils/background_tasks.py`. Add a ruff rule to flag the bare form in `backend/agents/` and `backend/services/`.

---

### CR-2. C3 was claimed done but ~94 naive `datetime.now()` calls remain
**Severity:** CRITICAL  |  **Effort:** MEDIUM

Reference: `backend/core/metrics.py`, `backend/core/embeddings.py`, `backend/graph/state.py`, `backend/core/search_context.py`, and ~40 other files.

`rg "datetime\.now\(\)" backend --type py | rg -v "datetime.now\(timezone" | rg -v tests | wc -l` returns **94**. Each one returns a naive timestamp whose meaning depends on the server's local timezone. When these get compared against UTC-stamped DB values (most of them), TTL/window math is off by the server-to-UTC offset (hours). In containers it's typically UTC and benign, but on dev macOS or a misconfigured host the TTL bugs are real and silent.

**Fix:** Repo-wide replace (excluding tests) and add a CI guard:
```
ruff: select = ["DTZ005"]  # naive datetime
```
or a `pre-commit` grep that fails on `datetime\.now\(\)` (no timezone arg).

---

### CR-3. 151 `except Exception:` clauses make failures unactionable
**Severity:** HIGH  |  **Effort:** MEDIUM

Reference: count via `rg "except Exception" backend --type py | rg -v tests | wc -l` = **151**.

Bare `Exception` catches mask whether a failure was a network timeout, a Postgrest 23505 unique-violation, a JSON parse error, or a coding bug. Several of these are inside `try`/`except`/`pass` triples in `services/digest/`, `services/referral/`, `services/contacts/`, so callers see "feature worked" while nothing was persisted (this is exactly how the four missing-table failures from A2 stay invisible).

**Fix:** Walk the highest-traffic call sites first (chat_agent, email_service, contacts/*) and narrow to specific exception classes (`PostgrestAPIError`, `httpx.HTTPError`, `asyncio.TimeoutError`, `json.JSONDecodeError`, …). The blanket clause should only survive at the outermost request boundary, and even there log with `logger.exception()`.

---

### CR-4. Response shape contracts: ~12 of 24 route files have *no* `response_model`
**Severity:** HIGH  |  **Effort:** HIGH

Reference: spot check from this audit — `admin_routes.py` 0/13, `chat_routes.py` 0/4, `companies_routes.py` 0/11, `notifications_routes.py` 0/10, `referral_routes.py` 0/3, `digest_routes.py` 0/4, `core_routes.py` 0/3, `billing_routes.py` 0/4, `retention_routes.py` 0/3, `resume_routes.py` 0/3, `email_webhooks.py` 0/2, `salary_routes.py` 0/1.

Routes return ad-hoc dicts without FastAPI validating the outgoing shape. OpenAPI is incomplete, the frontend has no contract to type against, and refactors (renaming a field, changing a list to an object) silently break callers. We have a `ApiListResponse[T]` envelope already used in a few places — the pattern is right, just not enforced.

**Fix:** For each route file, define Pydantic response models and add `response_model=` to the decorators. Doable per-file across one sprint; doesn't block other work.

---

### CR-5. Permissive `Dict[str, Any]` / `List[Dict[str, Any]]` on request models
**Severity:** MEDIUM  |  **Effort:** MEDIUM

Reference: [backend/models/apply_now.py](backend/models/apply_now.py) `matching_jobs: List[Dict[str, Any]]`, [backend/models/portfolio_schemas.py](backend/models/portfolio_schemas.py) `profile_data: Dict[str, Any]`, plus 15+ Any-typed fields across `models/profile.py`.

These accept arbitrary nested JSON without depth/size limits. Downstream code then `.get("key", default)` and crashes on unexpected shapes. Also makes the OpenAPI doc useless for these endpoints (clients see "object" with no fields).

**Fix:** Replace each blob with a real Pydantic model. Cap nested depth at 3, cap list lengths.

---

### CR-6. Inconsistent ON DELETE on `sent_emails` FKs
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [backend/database/034_sent_emails_on_delete.sql](backend/database/034_sent_emails_on_delete.sql), 027, and the original 008.

027 made `user_id` ON DELETE CASCADE (correct — GDPR cleanup). 034 made `contact_id` and `company_id` ON DELETE SET NULL (correct — audit trail is preserved when a user removes a kanban entry). Migration 008's original constraints were inconsistent. Worth documenting the decision matrix so the next migration doesn't drift.

**Fix:** Add a 1-page `backend/database/FK_POLICY.md` with the rule: user_id → CASCADE, foreign refs to user-owned tables (saved_companies, company_contacts) → SET NULL, foreign refs to shared/global tables → RESTRICT.

---

### CR-7. Email `5/minute` rate limit applies to transactional sends too
**Severity:** HIGH  |  **Effort:** MEDIUM

Reference: [backend/routes/email_routes.py](backend/routes/email_routes.py) and the slowapi decorators.

A user who hits 5 outreach sends in a minute also gets 429s on password-reset / verification mails that ride the same path. We have one rate-limit ceiling for two very different kinds of traffic.

**Fix:** Add `is_transactional: bool = False` to `send_email()`. Skip the slowapi limit for `True`. Keep a separate, looser cap (e.g. 30/min) for transactional sends behind a different bucket key (`tx:{user_id}`).

---

### CR-8. `/health` only probes the DB
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [backend/main.py:302-324](backend/main.py#L302-L324)

A pod where Redis is unreachable can still pass health-check and serve traffic, but every distributed-lock attempt no-ops and slowapi falls back to in-memory (per-pod) counters. The pod looks healthy to the LB but is degraded.

**Fix:** Add `redis_client.ping()` with a 200ms timeout and a `genai`-availability boolean (no actual API call — just `bool(settings.google_api_key)`). Return mixed status: DB up + Redis down → `degraded`, not `ok`. LB can keep routing but ops gets paged.

---

### CR-9. `_get_referral_code` and 3 other paths silently swallow `Exception`
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [backend/services/email/email_service.py:242-257](backend/services/email/email_service.py#L242), [backend/services/referral/referral_service.py:32-50, 89-130](backend/services/referral/referral_service.py#L32) and 4+ siblings.

These are the silent-failure paths for the four missing tables (A2). Each is wrapped in `try / except Exception / return None`, so users see "feature appeared to work" while nothing was written. Combined with #CR-3 above, this is how A2 hides.

**Fix:** Either ship the missing tables (referral_codes / referral_clicks / digest_preferences / job_pipeline have known CREATE TABLE intent in code) or feature-flag the code paths off with a single env var so failures are loud at startup, not silent at runtime.

------------------------------------------------------------------------
B. BACKEND SECURITY & PRIVACY
------------------------------------------------------------------------

### CR-10. PII can still leak via `logger.exception()` paths
**Severity:** HIGH  |  **Effort:** TRIVIAL

Reference: [backend/routes/user_routes.py:447-449](backend/routes/user_routes.py#L447) (and similar pattern in other routes).

We've masked email in our own log lines, but `logger.exception()` dumps the original exception message which can include email from Supabase responses ("user user@example.com not found"). PII in tracebacks ends up in Sentry + JSON logs.

**Fix:** Add a `JsonFormatter`-level scrubber that regexes `[\w.+-]+@[\w-]+\.[\w.-]+` → `<email>` in every message and exception. One place, catches everything.

---

### CR-11. Emoji in production log lines
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [backend/main.py:145](backend/main.py#L145), [backend/routes/companies_routes.py:166-167](backend/routes/companies_routes.py#L166), and many `logger.info(f"💾 …")` / `logger.info(f"✅ …")` across services.

JSON log shippers sometimes mangle multi-byte runes; Sentry's PII-detection heuristics occasionally choke. Aesthetic on `stdout`, friction in prod tooling.

**Fix:** Sweep with `rg -P "logger\.[a-z]+.*[\\x{1F000}-\\x{1FFFF}\\x{2600}-\\x{27BF}]" backend` and strip. Add a flake8 plugin or a pre-commit grep.

------------------------------------------------------------------------
C. FRONTEND CORRECTNESS
------------------------------------------------------------------------

### CR-12. Index-based keys on lists that can reorder
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [frontend/components/settings/UpgradePlanModal.tsx:61](frontend/components/settings/UpgradePlanModal.tsx#L61), [frontend/components/settings/HelpModal.tsx:117](frontend/components/settings/HelpModal.tsx#L117), `SuggestedContacts.tsx`, `KanbanNetworkingPanel.tsx`, `ResumeTab.tsx:284,294` and 10+ more in skeletons / badge lists.

When the list adds/removes/reorders mid-render, React keys-by-index reuse the wrong DOM nodes — manifests as flashed wrong text, lost input focus, wrong CSS transition target. Most acute in the kanban + suggested-contacts surfaces where items genuinely reorder.

**Fix:** Replace with a stable ID where available (`company.id`, `contact.id`, `faq.question.hashCode`). For static lists (skeletons), `key={i}` is fine.

---

### CR-13. Icon buttons use `title=` instead of `aria-label=` (a11y)
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [frontend/components/chat/MessageBubble.tsx:153,166](frontend/components/chat/MessageBubble.tsx#L153), [frontend/components/settings/LanguageSelector.tsx:109](frontend/components/settings/LanguageSelector.tsx#L109), `OpportunityCard.tsx:179`, `ContactCard.tsx` ×3, Sidebar.tsx (v1 #F3 carried over).

`title` is browser-dependent for screen readers and ignored by voice-nav software like Dragon. Real a11y means `aria-label` on every icon-only button.

**Fix:** Sweep `<button title=` → `aria-label=` in components that render lucide icons.

---

### CR-14. Unguarded `localStorage` / `sessionStorage` access
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [frontend/components/settings/DiscoverModal.tsx:135-160](frontend/components/settings/DiscoverModal.tsx#L135), [frontend/components/opportunities/FilteredCompanyList.tsx:87](frontend/components/opportunities/FilteredCompanyList.tsx#L87), `MatchesOnboarding.tsx:40-41`, `contexts/AuthContext.tsx:34,124`.

Private/incognito Safari throws `QuotaExceededError` on first write. Currently propagates uncaught — the affected component crashes and the root error boundary fires. Most users won't see this but every Sentry hit is a real human's session.

**Fix:** Wrap the writes in `try/catch` and log via `debugLog`. Reads are already safe.

---

### CR-15. Per-route `error.tsx` boundaries missing under `/app/*`
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: [frontend/app/app/chat/](frontend/app/app/chat/), [frontend/app/app/emails/](frontend/app/app/emails/), [frontend/app/app/pipeline/](frontend/app/app/pipeline/) — none have a sibling `error.tsx`.

Right now any thrown render error in chat or pipeline takes the whole authenticated app to the root error boundary's "reload page" fallback. With route-level boundaries, the rest of the shell (sidebar, header, other tabs) stays usable.

**Fix:** Drop a minimal `error.tsx` in each `app/app/<route>/` directory with a localised retry button.

---

### CR-16. Skeletons exist but aren't rendered while data is loading
**Severity:** MEDIUM  |  **Effort:** LOW

Reference: `PersonaSkeleton`, `KanbanSkeleton`, etc. are imported in some files but not gated on `isLoading`. Examples: [frontend/components/portfolio/PortfolioRenderer.tsx:245](frontend/components/portfolio/PortfolioRenderer.tsx#L245), `FilteredCompanyList.tsx` blank during load.

Users see a blank box → content pops in. Layout shift hurts CLS, and "blank" reads as "nothing here" not "loading".

**Fix:** Wire `if (isLoading && !data) return <SkeletonX />;` at the top of each affected component.

------------------------------------------------------------------------
D. TEST / INFRA / CI
------------------------------------------------------------------------

### CR-17. Cron failures don't alert
**Severity:** HIGH  |  **Effort:** LOW

Reference: [.github/workflows/retention-cron.yml](.github/workflows/retention-cron.yml), [saved-search-cron.yml](.github/workflows/saved-search-cron.yml), [digest-cron.yml](.github/workflows/digest-cron.yml).

All three crons run on schedule and exit silently on failure. A failed retention purge is invisible until a privacy review; a failed saved-search diff means users never see their alerts; nobody finds out.

**Fix:** Add `on_failure:` step that pings Slack or opens a GitHub issue. Single shared workflow snippet, copy across the three crons. Less than a sprint hour.

---

### CR-18. Backend test coverage is uncapped — CI passes with no threshold
**Severity:** HIGH  |  **Effort:** LOW

Reference: [.github/workflows/backend-ci.yml:160-214](.github/workflows/backend-ci.yml#L160).

CI runs 14 curated test files but doesn't run `--cov` or fail under a threshold. New code can ship with zero tests and CI is green. We have 1600+ test functions but no enforcement.

**Fix:** Add `pytest --cov=backend --cov-fail-under=70` to the unit-test job (ratchet up later). Publish coverage HTML as an artifact. PR comments via `codecov` or `pytest-cov` action.

---

### CR-19. `mypy` allowlist covers only 4 files
**Severity:** HIGH  |  **Effort:** MEDIUM

Reference: [.github/workflows/backend-ci.yml:150-158](.github/workflows/backend-ci.yml#L150).

`mypy` runs on `utils/usage_tracker.py`, `utils/background_tasks.py`, `services/email/constants.py`, `models/api_response.py`. Everything else is unchecked. Route and service modules can drift their types freely.

**Fix:** Expand allowlist to all of `routes/`, `services/`, `middleware/` with `--ignore-missing-imports`. Fix the resulting errors per-module across one sprint.

---

### CR-20. No load test for the background-jobs queue
**Severity:** MEDIUM  |  **Effort:** MEDIUM

Reference: [backend/services/job_queue.py](backend/services/job_queue.py)

The atomic `UPDATE … WHERE status='pending' RETURNING` claim pattern is correct in theory, but no test exercises 10+ concurrent workers against 500+ jobs to verify no orphans, no double-claims, and bounded retry. We discovered ON DELETE issues only after the live DB tripped them; better to find queue bugs before prod.

**Fix:** Pytest fixture that spawns N async workers + enqueues M jobs; assert exactly M completions and 0 orphans.

---

### CR-21. Untested route modules: `user_interactions_routes.py`, `digest_routes.py`, `engage_routes.py`, `referral_routes.py`
**Severity:** HIGH  |  **Effort:** MEDIUM

Reference: ~20% of endpoint logic has zero unit tests. `user_interactions_routes.py` writes to `user_reports` (which has a schema mismatch with what migration 035 expected — already confirmed live).

**Fix:** Start with `user_interactions_routes.py` since it writes user-generated content. Use the `TestClient` pattern from `test_accept_terms_migration_guard.py` we just landed.

---

### CR-22. No env-var drift check between `settings.py` and `.env.example`
**Severity:** LOW  |  **Effort:** TRIVIAL

Reference: [backend/.env.example](backend/.env.example), [backend/config/settings.py](backend/config/settings.py).

Adding a `Field(..., env="NEW_THING")` to settings doesn't fail CI if `.env.example` isn't updated. New env vars silently miss the deploy checklist.

**Fix:** A 10-line script that parses settings.py for `env="..."` references and grep -F-checks `.env.example`. Run in CI.

------------------------------------------------------------------------
E. ALREADY-VERIFIED SECURE (NO ACTION)
------------------------------------------------------------------------

These were investigated and don't need work — captured so the next audit doesn't re-list them:

- `NEXT_PUBLIC_*` env vars contain only the intended public values (Supabase URL, PostHog key, LiveKit URL, Sentry DSN, site URL). No private keys or DB URLs.
- CSP `unsafe-eval` is correctly dev-only ([frontend/next.config.ts:47-49](frontend/next.config.ts#L47-L49)). Only `unsafe-inline` on `script-src` remains — that's a real fix but moderate effort (nonces via middleware).
- Resend `Idempotency-Key` shipped, with sha256(user_id : to_email.lower() : body_hash). DB UNIQUE + lock + 24h check now stack at four layers.
- Redis live (verified via `PING` against `redis-12900.c300.eu-central-1-1.ec2.cloud.redislabs.com:12900`). **Password rotation still pending from ops.**

------------------------------------------------------------------------
F. RECOMMENDED EXECUTION ORDER
------------------------------------------------------------------------

**Sprint 1 (this week)**
1. CR-1 raw `asyncio.create_task` → `safe_create_task` (TRIVIAL, 1h)
2. CR-2 naive `datetime.now()` sweep + ruff rule (MEDIUM, 0.5d)
3. CR-10 logger PII scrubber at JsonFormatter level (TRIVIAL, 1h)
4. CR-17 cron failure alerting (LOW, 2h)
5. CR-18 coverage threshold in CI (LOW, 1h)

**Sprint 2**
6. CR-3 narrow `except Exception` in chat / email / contacts (MEDIUM, 1d)
7. CR-7 transactional email rate-limit bypass (MEDIUM, 0.5d)
8. CR-8 health endpoint Redis probe (LOW, 1h)
9. CR-9 A2 missing tables — ship migrations OR feature-flag (LOW, 2h once decided)
10. CR-12 / CR-13 / CR-14 / CR-15 / CR-16 — frontend hygiene batch (each LOW, batchable to 1d)

**Sprint 3**
11. CR-4 response_model coverage (HIGH effort — chip away per route)
12. CR-19 mypy expansion (MEDIUM, 2d)
13. CR-21 untested route tests (MEDIUM, 1d)
14. CSP nonces for `script-src` (carried from v1)

**Backlog**
- CR-5 Dict[str, Any] tightening
- CR-6 FK_POLICY.md doc
- CR-11 emoji sweep
- CR-20 job queue load test
- CR-22 env var drift checker

------------------------------------------------------------------------
G. METRICS
------------------------------------------------------------------------

- Naive `datetime.now()` calls (excl. tests): **94**
- `except Exception:` clauses (excl. tests): **151**
- Route files with 0 response_models: **12 of 24**
- Migrations applied to live DB: **028 → 039 ✅** (verified this session)
- Frontend test suites / tests: **17 / 122**
- Backend unit tests in curated CI suite: **14 files**
- v1 audit items closed this session: **20+**
- Days since v1: **9** (2026-05-02 → 2026-05-11)
