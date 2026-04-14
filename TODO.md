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

### Sprint 4: UX Polish & Remaining Tech Debt (P2-P3)

- [ ] **#P3.1** Split ProfileModal.tsx (1,400 lines) into shell + 5 tab components + useProfileEditor hook. (L) [DEPENDS ON: #P2.3]

- [ ] **#P3.2** Split Sidebar.tsx (1,000 lines) into Sidebar shell + AccountDropdown + ProfileCompletionBadge + AdminMenu. (M) [DEPENDS ON: #P2.3]

- [ ] **#P3.4** Add page transition animations (200-300ms fade) between routes. Use Framer Motion AnimatePresence. (M)

- [ ] **#P3.5** Replace spinners with skeleton loading screens on Matches, Profile, Pipeline pages. (M)

- [ ] **#P2.5** Replace in-memory rate limiting with Redis-backed counter. Works across multiple workers. (M) [DEPENDS ON: Redis infrastructure]

### Sprint 5: Documentation Reconciliation (P4)

- [ ] **#P4.1** Update `docs/System/ARCHITECTURE.md`: remove/qualify "Production-Ready", fix "Full Completeness" field list, correct "10K+ synonyms" claim, update §12 voice agent to modular structure, clarify A-J vs 3-strategy relationship. (M) [DEPENDS ON: #P0.1, #P0.2]

- [ ] **#P4.2** Update `docs/System/USER_FLOW.md`: pick post-voicebot destination, fix gate bypass language, correct Journey A diagram, fix "27 fields" framing, update auth section (full pages not modals). (M) [DEPENDS ON: #P0.2]

- [ ] **#P4.3** Create `docs/System/PROFILE_SCHEMA.md` -- canonical field reference doc. (M) [DEPENDS ON: #P2.1]

### Deferred / Lower Priority

- [ ] **#P2.6** Fix circular imports properly in `backend/main.py`, remove force-reload startup code. (L)

- [ ] Dark mode support across frontend
- [ ] Social login (Google, LinkedIn)
- [ ] Design token enforcement (73 hardcoded hex colors)
- [ ] Spacing scale in design tokens
- [ ] Frontend test coverage for voice components (useLiveKit, AkiraOnboarding, AudioVisualizer)
- [ ] Request ID correlation across backend middleware

---

## BLOCKERS

- **#P0.4** (session summary persistence) blocks RETURNING voice mode from activating
- **#P2.1** (shared schema) is the key unlock for many downstream alignment issues
- **#P2.3** (consolidated profile state) blocks split of ProfileModal and Sidebar

---

## Active Focus

Sprint 1 + selected Sprint 2 P1 fixes COMPLETE (2026-04-12). Remaining: test end-to-end, then proceed to Sprint 2-3 (P1.2 identity validation, P2.1 shared schema, P2.2 ontology normalisation, frontend refactors).
