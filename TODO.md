# TODO Tracker

> Task flow: **TODO** -> **IN PROGRESS** -> **DONE**
> Priorities align with `docs/FIXES_PLAN.md` tiers (P0 → P3)
> Blockers noted inline with `[BLOCKED BY: #id]`

---

## DONE

### Voice Agent Rebuild (2026-04-11)

- [x] Audited 30 real voice sessions, identified 3% success rate
- [x] Created rebuild plan at `docs/VOICE_AGENT_REBUILD_PLAN.md`
- [x] Rebuilt voice agent with modular architecture (9 files, was 1 monolith)
- [x] `session_logger.py` -- dual-stream logging (JSONL + conversation log)
- [x] `conversation_state.py` -- runtime state tracker, SessionMode enum
- [x] `prompts.py` -- dynamic prompt builder with confirmation rules
- [x] `greeting.py` -- adaptive greetings (NEW / CV_PREFILL / RETURNING)
- [x] `transcript_handler.py` -- event extraction + dedup
- [x] `agent_tools.py` -- 3 tools (get_profile_status, save_profile_fields, get_platform_info)
- [x] `database.py` -- added async wrappers
- [x] `cost_tracker.py` -- added `create_session_row()` method
- [x] Model switch: gpt-4o-mini-realtime-preview -> gpt-4o-realtime-preview
- [x] Voice switch: marin -> ash
- [x] Fixed: background_assessment ON CONFLICT error (select-then-insert pattern)
- [x] Fixed: post-session tasks killing process (lightweight OpenAI-only approach)
- [x] Fixed: DB column errors (confidence, evidence, voice_session_summaries)
- [x] Fixed: `save_profile_fields` validating entire profile instead of saved fields
- [x] Fixed: wall clock cap (5min -> 8min for new, added verbal wrap-up)
- [x] Added: COMPLETE_PROFILE_OBJECTIVE for users with full profiles
- [x] Added: natural reactions ("Oh nice!", "Ah interesting") to agent tone

### Analysis & Documentation (2026-04-11)

- [x] Voice agent validation report: `docs/VOICE_AGENT_VALIDATION_REPORT.md`
- [x] Competitive analysis vs magnet.me: `docs/COMPETITIVE_ANALYSIS_VS_MAGNET_ME.md`
- [x] System reality check (full stack): `docs/SYSTEM_REALITY_CHECK.md`
- [x] Documentation drift report (client-facing): `docs/DOCUMENTATION_DRIFT_REPORT.md`
- [x] Comprehensive fix plan: `docs/FIXES_PLAN.md`

### Hotfixes from Live Testing (2026-04-12/13)

- [x] **Voice name bug** -- OpenAI rejected "Shimmer" (capital S); forced `.lower()` on VOICE env var. Hundreds of TTS cancellations, agent silent.
- [x] **Duplicate LiveKit sessions** -- added `inflightConnectRef` + `activeRoomRef` in `useLiveKit.ts` for synchronous dedup (state-based guards were racy on double-click).
- [x] **Wall-clock watchdog crash** -- `ConnectionError: engine is closed`. Removed `allow_interruptions=False` (conflicted with server-side VAD), added `ctx.room.isconnected()` checks in sleep loop.
- [x] **Placeholder leakage** -- LLM saving `[Your Company Type]`, `[your location]`, "Not specified", "N/A" into profile. Added `_is_placeholder_value()` regex + bare-phrase frozenset filter in `agent_tools.py`.
- [x] **Memory balloon to 1034MB** -- `lookup_term`'s semantic fallback loaded BERT on unknown terms. Bypassed it; use `_industry_synonyms`/`_skill_synonyms` dict lookups directly. Verified ~158MB steady.
- [x] **VAD tuning** -- THRESHOLD 0.5→0.7, SILENCE_MS 500→800, PREFIX_MS 500. Reduced false VAD fires from background noise.
- [x] **Whisper language hint** -- added `InputAudioTranscription(model="whisper-1", language="en")` to reduce non-Latin hallucinations (Chinese/Thai/Arabic from noise).
- [x] **Reflex "Got it" on noise** -- removed "natural reactions" bullet, strengthened UNCLEAR AUDIO rule (rule #1), added explicit non-Latin-character clause in `prompts.py`.
- [x] **Noise transcript detection** -- `_looks_like_noise_transcript()` in `transcript_handler.py` logs suspected Whisper hallucinations (non-Latin ratio, length) as system events for VAD tuning.
- [x] **RETURNING mode context confusion** -- agent was responding to prior-session context as if the user just said it. Strengthened RETURNING_OBJECTIVE with reference-only disclaimer.
- [x] **Cost tracker column fallbacks** -- `voice_cost_usd`, `session_type` columns missing on some envs; added try/except and column-detection fallback.
- [x] **Race: voice save → frontend read** -- handleVoiceDone retry loop (5x 500ms) for profile refresh after voice session ends.

### UX Polish (2026-04-13)

- [x] **#P3.4** Page transition animations. Created `components/layout/PageTransition.tsx` -- AnimatePresence + motion.div keyed on pathname, 220ms opacity + 4px translate fade with `mode="wait"`. Wired into `app/app/layout.tsx` around `{children}`. Auth pages unaffected (only /app/* routes).

- [x] **#P3.5** Skeleton loading screens. Created `Skeleton` primitive, `ProfileSkeleton` (tabbed form shell), `KanbanSkeleton` (card stack), `PersonaSkeleton` (3-block layout for Your Persona tab), and `TrackingSkeletons` (overview KPI grid + activity list + reminder list). Wired into profile page, SavedCompaniesKanban, PortfolioRenderer (both isLoading + waiting states), TrackingModal, ActivityTimeline, and ReminderWidget. Matches page already used `OpportunityCardSkeleton` grid -- left as-is.

### Security Review (2026-04-10)

- [x] Reviewed IMPLEMENTED_SECURITY_FIXES -- 10 fix areas confirmed deployed
- [x] Reviewed AUDIT_VALIDATION_AND_LAUNCH_PLAN -- 12 findings validated
- [x] Checked remaining items -- DEBUG guard safe, identified 23 dead bearer headers

---

## IN PROGRESS

_(nothing currently)_

---

## TODO

### Sprint 1: Make Product Work As Documented (P0 + selected P1)

- [x] **#P0.1** Move `resume_skills` from OPTIONAL_FIELDS to REQUIRED_FIELDS in `backend/agents/conversation_state.py`. DONE 2026-04-12.

- [x] **#P0.2** Update ARCHITECTURE.md and USER_FLOW.md to remove "gate bypass" language for Journey A. DONE 2026-04-12.

- [x] **#P0.3** Add retry loop in `frontend/app/app/onboarding/page.tsx` `handleVoiceDone()` to handle voice save → frontend read race condition. DONE 2026-04-12.

- [x] **#P0.4** Persist voice session summaries to Supabase. Migration + voice_agent + conversation_state updated. DONE 2026-04-12.

- [x] **#P1.4** Wire the cost tracker. Instantiated in voice_agent.py, hooks session.usage, persists on session end. DONE 2026-04-12.

- [x] **#P1.5** Sync `user_assessments` schema. Migration adds confidence+evidence; payload restored. DONE 2026-04-12.

### Sprint 2: Security & Data Integrity (P1)

- [x] **#P1.1** Added auth to `/chat/progress/{session_id}` SSE endpoint with session ownership verification. DONE 2026-04-12.

- [x] **#P1.2** Added UUID format validation on LiveKit participant identity in `voice_agent.py`. Defence in depth: if identity isn't a valid UUID, session runs as anonymous rather than saving data to a malformed user_id. DONE 2026-04-12.

- [x] **#P1.3** Removed `print()` shadowing in `backend/utils/db_auth.py`. Now routes to logger.debug. DONE 2026-04-12.

### Sprint 2-3: Shared Contract & Data Quality (P2)

- [x] **#P2.1** Created `backend/models/profile_schema.py` and `frontend/lib/profileSchema.ts`. Voice agent and `/user/profile-completeness` endpoint now both import from the single source. SCHEMA_VERSION = 2026-04-12.1. DONE 2026-04-12.

- [x] **#P2.2** Ontology normalisation added to `_normalize_fields` for target_role, current_role, target_industry, target_location. Lazy-loaded, falls back to raw value if ontology unavailable. ~300ms one-time cost on first save. DONE 2026-04-12.

### Sprint 3: Frontend State & Critical Fixes (P2 + selected P3)

- [x] **#P2.3** Created `frontend/contexts/ProfileContext.tsx` with ProfileProvider + useProfile/useProfileOptional. Wraps app/app/layout. Sidebar reads from it (no more independent fetch); ProfileModal calls refresh after save; onboarding triggers refresh after voice. Lightweight context (no SWR dep) with in-flight de-dupe. DONE 2026-04-12.

- [x] **#P2.4** Fixed useChat state: EventSource moved to useRef, unmount cleanup added, bounded message buffer (max 200, falls back to 50 on QuotaExceeded), STORAGE_KEYS exported and used in app/layout. DONE 2026-04-12.

- [x] **#P3.3** Extracted ~215 lines of duplicate company save logic into shared `useCompanySave` hook. ChatInterface and DiscoverModal now use it. DONE 2026-04-12.

- [x] **#P3.6** Removed 25 obsolete Bearer token headers across 12 frontend files. DONE 2026-04-12.

- [~] **#P3.7 REVERTED** Server-side auth middleware broke prod login flow: middleware checked `session_token` cookie which is set on the backend domain (Railway), not accessible to Next.js edge running on frontend domain (Vercel). User would loop back to /auth/login after successful Supabase auth. Removed 2026-04-12. To reinstate safely, would need to use Supabase's SSR cookie flow (@supabase/ssr), not our custom backend cookie.

- [x] **#P3.8** Replaced generic error messages with specific ones across useAuth, ChatInterface, DiscoverModal, error.tsx. Errors now include actual exception details. DONE 2026-04-12.

### Journey Verification Fixes (2026-04-14)

- [x] **#JF.1 PKCE auth flow + email confirmation → login.** Switched Supabase client to PKCE (`flowType: 'pkce'`, `detectSessionInUrl: false`). Email confirmation redirects to `/auth/login?email_confirmed=true` — code is NOT exchanged, so no auto-session. Login shows green banner, user enters creds manually. Created `/auth/callback/page.tsx` for password reset code exchange. Password reset `redirectTo` updated to `/auth/callback?next=update-password`. DONE 2026-04-14.

- [x] **#JF.2 Post-login smart routing with 3-way detection.** Login now calls `/user/profile-completeness` after auth and routes: brand-new user (8+ of 9 required fields missing) → `/app/onboarding`, incomplete → `/app/profile?incomplete=true`, complete → `/app/matches`. Explicit `returnUrl` param still honored. `frontend/app/auth/login/page.tsx` `routeAfterLogin()`. DONE 2026-04-14.

### Client Audit Fixes (2026-04-14)

- [x] **#CA.1 GDPR delete endpoint NameError.** `routes/user_routes.py:417` referenced undefined `tables_to_delete` variable in log statement -- crashed the response after deletions ran. Changed to `len(GDPR_DELETE_OPERATIONS)` (consistent with line 427). Deletions themselves were working; only the post-deletion log/return path crashed. DONE 2026-04-14.

- [x] **#CA.2 LLM match reasons silently broken.** `services/conversation/response_service.py:397-403` built `user_profile["skills"]` from `get_with_fallback("skills", [])` but downstream lookup on line 408/413 read `user_profile.get("resume_skills")` -- always None. Changed dict key + fallback field name to `resume_skills` (canonical DB column). LLM personalization for company match reasons now works. DONE 2026-04-14.

- [x] **#CA.5 Dead modal cleanup.** Deleted `frontend/components/auth/SignupModal.tsx` and `frontend/components/auth/LoginModal.tsx`. Verified zero imports across the codebase before removal. Page versions (`/auth/signup`, `/auth/login`) are canonical and have PKCE + smart routing. TS check clean. DONE 2026-04-14.

- [x] **#CA.3 DEBUG mode startup assertion.** Added defensive check at top of `main.py` `startup_event()` that refuses to boot if `DEBUG=true` AND any prod platform indicator env var is present (RAILWAY_*, RENDER, DYNO, VERCEL, FLY_APP_NAME). Prevents accidental JWT signature bypass in production. Local dev with no platform vars boots normally. DONE 2026-04-14.

- [x] **#CA.11 (partial) Duplicate definition cleanup.** Deleted dead duplicates: (1) `InitializeRequest` from `main.py:161` -- canonical lives in `routes/chat_routes.py`. (2) `ConversationPhase` enum from `models/profile.py:12` -- all **external** imports use `graph/state.py`. (3) Created `get_enrichment_cache()` singleton in `utils/enrichment_cache.py`; `main.py` and `routes/companies_routes.py` both use it now (was two separate caches with no sharing). Skipped: profile sanitizer (drift in field-filtering logic, needs careful merge); profile completeness (both unused, deferred for `profile_schema.py` refactor). DONE 2026-04-14.
  - **Follow-up fix (4a53dd0):** `ConversationPhase` removal broke `ConversationContext` at `models/profile.py:592` which used it as a Pydantic field default in the same file (import-time NameError when loading workflow). Re-imported from `graph.state`. Lesson: syntax-check (ast.parse) is not sufficient for Pydantic class-body-evaluated defaults; must actually execute the import.

- [x] **#CA.6 (partial) Profile fetch consolidation.** Migrated `app/app/profile/page.tsx` and `app/app/page.tsx` from independent `apiClient('/user/profile')` to `useProfile()` from ProfileContext. Deleted dead profile fetch in `DiscoverModal.tsx` (`userSkills` state was set but never read). Skipped: ProfileModal (4 fetches with polling — risky), onboarding (5-retry pattern — needs retry helper). DONE 2026-04-14.

- [x] **#CA.12 (partial) Industry synonyms via ontology.** Updated `services/intelligence/career_intelligence_service.py` `_industries_match()` and `services/conversation/turn_classification_service.py` industry-diff branch to lookup terms in `ontology_cache._industry_synonyms` (direct dict, no BERT) and compare canonical keys. Hardcoded variation dicts kept as fallback when ontology unavailable. Third file (`services/search/ontology_translator.py`) is a legitimate Layer 1 LinkedIn → ontology key map -- left as-is. DONE 2026-04-14.

- [x] **Admin role check deduplication.** Client audit flagged the admin gate as duplicated 4x: layout-level guard in `app/admin/layout.tsx:31-56` was correct, but 3 admin pages (`app/admin/page.tsx`, `app/admin/audit-logs/page.tsx`, `app/admin/users/page.tsx`) each independently re-fetched `/user/role` and re-checked the role. Since the layout renders children only after verification, the page-level checks were pure redundancy. Removed the duplicate role fetch + `authChecked`/`userRole` state from all 3 pages; data-fetch effects now gate on `!authLoading && session?.access_token` instead. Dropped unused `useRouter`, `debugLog`, `debugError` imports. Net: 4 fewer `/user/role` calls per admin navigation. DONE 2026-04-14.

- [x] **#CA.4 years_experience ghost field resolved by adding column.** Verified against live Supabase that `years_experience` was missing (53 columns; column absent). LLM extraction has been capturing this signal from user chat for a long time but it was silently discarded on save, and all `profile.get("years_experience")` reads returned None.
  - Created migration `backend/migrations/20260414_add_years_experience_column.sql` (INTEGER 0-50, nullable). Safe to apply live: nullable, no backfill needed.
  - Added `'years_experience'` to `upsert_user_profile` db_profile_data dict with an int-coerce branch that strips non-digits (LLM sometimes returns "5 years" as a string).
  - Added `years_experience` to `OPTIONAL_FIELDS` and `FIELD_DISPLAY_NAMES` in both `backend/models/profile_schema.py` and `frontend/lib/profileSchema.ts`. Bumped SCHEMA_VERSION to `2026-04-14.1`.
  - Removed dead matching bonus at `enrichment.py:1026` — it required `company.experience_range` which also doesn't exist in any company record. Bonus never fired.
  - Updated `CLAUDE.md` "Supabase Column Truth" to list `years_experience` and `experience_level` as real columns (both verified live); removed stale "does not exist" entries.
  - **User needs to apply the migration** (same pattern as the earlier 3). DONE 2026-04-14.

- [x] **#CA.9 (partial) Non-atomic upserts.** Replaced SELECT-then-INSERT with atomic `.upsert(payload, on_conflict="user_id")`:
  - `agents/database.py` `_sync_upsert_profile()` -- hot path (fires on every voice-turn save). Race previously allowed two concurrent saves to both insert, violating user_id UNIQUE.
  - `agents/background_assessment.py` -- fire-and-forget post-session task. Existing tests (`test_background_assessment.py`) were already asserting this call shape, so the old code was out of sync with test expectations. Also removed a misleading comment claiming `user_id` had no unique constraint (it does).
  - Deferred: `services/conversation/preference_store.py` -- requires a schema migration (partial unique index on (user_id, preference_type, value) WHERE is_active=true). Preferences are serialized per conversation turn so real-world race risk is low; will migrate together with a data cleanup to dedupe existing duplicates. DONE 2026-04-14.

- [x] **#CA.8 Unbounded memory growth -- LRU bounds on 3 worst caches.**
  - `GlobalErrorHandler.errors` (`middleware/error_handler.py`) -- was unbounded dict, grew per exception forever. Switched to OrderedDict with FIFO eviction at MAX_ERRORS=1000. Also capped `langsmith_errors` list at 500.
  - `MetricsCollector.conversation_metrics` (`core/metrics.py`) -- had `cleanup_old_metrics()` but nothing called it. Added opportunistic trigger from `track_conversation_start()` once we exceed MAX_CONVERSATION_METRICS=5000, which runs retention-based cleanup + oldest-first overflow eviction. Also capped `langsmith_traces` at 2000.
  - `EnrichmentCache.cache` (`utils/enrichment_cache.py`) -- expired entries previously stayed unless queried. Added `_evict_if_over_capacity()` called on every `set()` -- sweeps expired first, then FIFO-evicts by expiry time if still over `max_size=10_000`.
  Other 3 caches (`error_counts`, `DeprecationTracker._access_counts`, `WorkflowMonitor.execution_logs`) are naturally bounded by unique combinations or have working TTL cleanup -- left as-is. DONE 2026-04-14.

- [x] **#CA.10 (partial) Bare except triage -- Stripe webhook.** `routes/billing_routes.py` `stripe_webhook` had a broad `except Exception` that swallowed signature verification errors as generic "Invalid Stripe webhook". Now: catches downstream errors (Postgrest/HTTP/timeout) explicitly and logs the exception class name on the residual broad catch so we can see WHICH error type fired. Other 60+ broad excepts across the backend reviewed and judged acceptable (best-effort logging in non-critical paths) -- no further fixes warranted without specific bug reports. DONE 2026-04-14.

- [x] **#CA.7 embedInPage wrapper extraction.** Created `frontend/lib/embeddableModal.ts` exporting `getEmbeddableWrapperClass({ embedInPage, embedExtra, modalExtra })`. Centralises the structural conditional (`flex-1 flex flex-col min-h-0` vs `fixed inset-0 z-[100] ... animate-modalFadeIn`) while preserving per-component bg/overflow overrides. Smart bg detection avoids double-bg classes when modalExtra contains its own `bg-*`. Migrated all 9 components: ProfileModal, HelpModal, SettingsModal, DiscoverModal, UpgradePlanModal, LanguageSelector, UnifiedSettingsModal, SavedCompaniesKanban, TrackingModal. TS check clean. DONE 2026-04-14.

### Client Audit Findings (2026-04-14) -- DEFERRED / FOR REVIEW

Backend MEDIUM severity (verified, remaining):
- **#CA.9 Non-atomic upserts** (SELECT-then-INSERT race condition) in `agents/database.py`, `agents/background_assessment.py`, `services/conversation/preference_store.py`. Use proper UPSERT/`ON CONFLICT`. (M)

Frontend cleanup (verified):
- **#CA.6 Profile fetch consolidation (remaining).** ProfileModal (4 fetches, includes Akira polling) and `onboarding/page.tsx` (5-retry post-voice loop) still fetch independently. Both need extraction of a shared retry helper before migrating. Lower-priority since those fetches happen in narrow flows; the dead/duplicate fetches were already cleaned up. (M)

Backend MEDIUM severity (remaining):
- **#CA.11 (remaining) Duplicate definitions.** Profile sanitizer (`sanitize_for_frontend` vs `prepare_profile_for_frontend` -- different field-filtering behaviour, need careful merge) and profile completeness (`calculate_completeness` vs `calculate_profile_completion` -- different output formats, both currently unused). Should consolidate around `models/profile_schema.py`. (M)

False positives (NOT bugs, do not act on):
- ~~Knowledge graph maps to nonexistent columns~~ -- those are graph entity types, not DB columns. Code is correct.
- ~~CV upload duplicated in onboarding + ResumeTab~~ -- intentionally different flows (auto-save vs manual).
- ~~Admin endpoint zero auth~~ -- gated by DEBUG check, not completely open.
- ~~Signup/Login form duplication~~ -- modals are dead code, page versions are canonical.

### Client Testing Bugs (2026-04-13) -- ASSIGNED TO OTHER DEVELOPER

- [ ] **#CB.1 Profile "Next" button does not save.** `ProfileModal.tsx:509` `handleNext()` only switches tabs; never calls `handleSave()`. Users lose changes if they navigate away before clicking Save explicitly. Fix: make `handleNext` await `handleSave` before advancing tabs.

- [ ] **#CB.2 Voice agent cannot be ended after navigating.** `AkiraFloatingVoiceButton` (mounted in root `app/layout.tsx`) hides itself on excluded pages (`/app/profile`, `/app/chat`, `/app/onboarding`, etc.) by returning `null`, but `useLiveKit` keeps the WebRTC room alive. User has no UI to end the call -> burns OpenAI tokens indefinitely. Fix: when `isConnected`, always render the floating End-call button regardless of `pathname`.

- [ ] **#CB.3 Cleared profile fields do not delete.** Two-layer bug: (a) `backend/routes/user_routes.py:273` catch-all strips `""` / `[]` before DB layer sees them; (b) `backend/utils/db_auth.py:414` `upsert_user_profile` skips keys whose value `is not None`, so the cleared field's old value stays in Supabase. Skills work because they go through a different branch that converts empty to `None` explicitly. Fix: preserve empty as `None` in route, and write `NULL` for explicit-`None` values in upsert layer. **Warning:** affects every profile save call including voice agent partial saves -- needs careful testing so voice-agent field-by-field saves don't accidentally null out other fields.

### Sprint 4: UX Polish & Remaining Tech Debt (P2-P3)

- [ ] **#P2.5** Replace in-memory rate limiting with Redis-backed counter. Works across multiple workers. (M) [DEPENDS ON: Redis infrastructure]

### Sprint 5: Documentation Reconciliation (P4)

- [ ] **#P4.1** Update `docs/System/ARCHITECTURE.md`: remove/qualify "Production-Ready", fix "Full Completeness" field list, correct "10K+ synonyms" claim, update §12 voice agent to modular structure, clarify A-J vs 3-strategy relationship. (M) [DEPENDS ON: #P0.1, #P0.2]

- [ ] **#P4.2** Update `docs/System/USER_FLOW.md`: pick post-voicebot destination, fix gate bypass language, correct Journey A diagram, fix "27 fields" framing, update auth section (full pages not modals). (M) [DEPENDS ON: #P0.2]

- [ ] **#P4.3** Create `docs/System/PROFILE_SCHEMA.md` -- canonical field reference doc. (M) [DEPENDS ON: #P2.1]

### Deferred / Lower Priority

- [ ] **#P3.1** Split ProfileModal.tsx (~1,400 lines) into shell + useProfileEditor hook + profileFields config + 4 tab components. Pure modularization, no behaviour change. Deferred 2026-04-13 -- not blocking. [DEPENDS ON: #P2.3]

- [ ] **#P3.2** Split Sidebar.tsx (~1,000 lines) into Sidebar shell + AccountDropdown + ProfileCompletionBadge + AdminMenu. Deferred 2026-04-13. [DEPENDS ON: #P2.3]

- [ ] **#P2.6** Fix circular imports properly in `backend/main.py`, remove force-reload startup code. (L)

- [ ] Dark mode support across frontend
- [ ] Social login (Google, LinkedIn)
- [ ] Design token enforcement (73 hardcoded hex colors)
- [ ] Spacing scale in design tokens
- [ ] Frontend test coverage for voice components (useLiveKit, AkiraOnboarding, AudioVisualizer)
- [ ] Request ID correlation across backend middleware

---

## BLOCKERS

- **#P2.5** (Redis rate limiting) -- blocked on Redis infrastructure being provisioned.
- **#P3.7** (SSR auth middleware) -- reverted; reintroduction blocked on migrating to `@supabase/ssr` cookie flow.

---

## Active Focus

**State as of 2026-04-14:** Sprints 1-3 complete + P3.4 transitions + P3.5 skeletons + journey verification fixes deployed. All three user journeys verified against docs and fixed: email redirect (#JF.1), post-login smart routing (#JF.2).

**Remaining work:**
- **Client bugs (other dev):** #CB.1 Next-doesnt-save, #CB.2 voice-unstoppable, #CB.3 field-delete
- **Sprint 4:** #P2.5 Redis rate limiting (blocked on infra)
- **Sprint 5:** #P4.1 / #P4.2 / #P4.3 Docs reconciliation

**Deferred:** #P3.1 ProfileModal split, #P3.2 Sidebar split, #P2.6 circular imports.
