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

- [ ] **#P0.1** Move `resume_skills` from OPTIONAL_FIELDS to REQUIRED_FIELDS in `backend/agents/conversation_state.py`. Fixes Journey A failure mode. (S)

- [ ] **#P0.2** Update ARCHITECTURE.md and USER_FLOW.md to remove "gate bypass" language for Journey A. Gate is enforced -- docs should say so. (S) [DEPENDS ON: #P0.1]

- [ ] **#P0.3** Add retry loop in `frontend/app/app/onboarding/page.tsx` `handleVoiceDone()` to handle voice save → frontend read race condition. (S)

- [ ] **#P0.4** Persist voice session summaries to Supabase. Create `voice_session_summaries` table, update `voice_agent.py` to write summary after session, update `conversation_state.load_session_summaries()` to query it. Activates RETURNING mode. (M)

- [ ] **#P1.4** Wire the cost tracker. Instantiate `SessionCostTracker` in `voice_agent.py`, hook into OpenAI Realtime token/audio events, call `create_session_row()` at start and `finalize_and_persist()` at end. (M)

- [ ] **#P1.5** Sync `user_assessments` schema. Add `confidence` and `evidence` columns via migration, restore fields in `background_assessment.py` payload. (S)

### Sprint 2: Security & Data Integrity (P1)

- [ ] **#P1.1** Add authentication to `/chat/progress/{session_id}` SSE endpoint in `backend/routes/chat_routes.py`. Verify session_id belongs to current_user. (S)

- [ ] **#P1.2** Validate LiveKit participant identity matches JWT sub in `voice_agent.py` `_wait_for_participant()`. Prevents saving to wrong user_id. (M)

- [ ] **#P1.3** Remove `print()` shadowing in `backend/utils/db_auth.py` line 31. Replace with proper `logger.debug()` calls. (S)

### Sprint 2-3: Shared Contract & Data Quality (P2)

- [ ] **#P2.1** Create `backend/models/profile_schema.py` with canonical REQUIRED_FOR_MATCHES, REQUIRED_FOR_FULL_PROFILE, OPTIONAL_FIELDS lists. Update frontend, backend endpoint, voice agent to all import from this single source. (M) [DEPENDS ON: #P0.1]

- [ ] **#P2.2** Add ontology normalisation to voice agent save path. `backend/agents/agent_tools.py` `_normalize_fields()` should normalise target_role, target_industry, target_location through ontology cache like the main backend does. (M)

### Sprint 3: Frontend State & Critical Fixes (P2 + selected P3)

- [ ] **#P2.3** Consolidate 3 profile states into single `useProfile` hook backed by SWR. Update useChat, AppShellContext, Sidebar to use it. (L)

- [ ] **#P2.4** Fix `useChat.ts` state management: move module-level `progressEventSource` to useRef, add bounded message buffer (max 200), centralise storage keys. (M)

- [ ] **#P3.3** Extract duplicate company save logic from ChatInterface.tsx and DiscoverModal.tsx into shared `useCompanySave` hook. (S)

- [ ] **#P3.6** Remove 23 obsolete Bearer token headers across 13 frontend files. apiClient already strips them. (S)

- [ ] **#P3.7** Add `frontend/middleware.ts` for server-side auth routing. Redirects unauthenticated users before render (no flash). (S)

- [ ] **#P3.8** Replace generic error messages ("Something went wrong", "An unexpected error occurred") with specific, actionable ones. Touches ChatInterface, DiscoverModal, error.tsx, useAuth. (M)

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

Starting with Sprint 1 fixes in priority order: #P0.1 → #P0.2 → #P0.3 → #P0.4 → #P1.4 → #P1.5
