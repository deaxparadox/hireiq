# TODO Tracker

> Session tracker for ongoing work. Tasks flow: **TODO** -> **IN PROGRESS** -> **DONE**
> Blockers noted inline with `[BLOCKED BY: #task]`

---

## DONE

### Voice Agent Rebuild (2026-04-11)

- [x] **Audit voice agent** — Read all 30 session logs, identified 3% success rate, 15 critical issues across audio/transcription/conversation/state/save layers
- [x] **Competitive analysis vs magnet.me** — Full comparison doc saved at `docs/COMPETITIVE_ANALYSIS_VS_MAGNET_ME.md`
- [x] **Design plan** — Created `docs/VOICE_AGENT_REBUILD_PLAN.md` with modular architecture, 8 modules, 4 phases
- [x] **Phase 1: Foundation modules**
  - [x] `session_logger.py` — Dual-stream logging (system JSONL + conversation log)
  - [x] `conversation_state.py` — Runtime state tracker, SessionMode enum, field tracking
  - [x] `prompts.py` — Dynamic prompt builder, removed hallucination rules, added confirmation/clarification
  - [x] `greeting.py` — Adaptive greetings (NEW / CV_PREFILL / RETURNING)
  - [x] `transcript_handler.py` — LiveKit event extraction + dedup
- [x] **Phase 2: Tools + DB**
  - [x] `agent_tools.py` — 3 tools (get_profile_status, save_profile_fields, get_platform_info)
  - [x] `database.py` — Added async wrappers (run_in_executor)
- [x] **Phase 3: Orchestrator**
  - [x] `voice_agent.py` — Rewritten as thin orchestrator (~385 lines, was 1585)
  - [x] `cost_tracker.py` — Added create_session_row
- [x] **Fix: Remove confidence/evidence columns** from background_assessment (don't exist in user_assessments)
- [x] **Fix: Post-session tasks killing process** — Replaced heavy imports (ontology/knowledge graph) with lightweight OpenAI-only approach, added 15s timeout
- [x] **Fix: DB column errors** — Removed voice_session_summaries dependency, summary goes to log files
- [x] **Fix: Complete profile objective** — Added COMPLETE_PROFILE_OBJECTIVE prompt for users with all required fields
- [x] **Fix: background_assessment ON CONFLICT** — Changed upsert to select-then-insert/update
- [x] **Fix: Post-session timeout** — Split assessment/summary with 12s individual timeouts, 30s outer
- [x] **Fix: success=False despite saved fields** — Session success = any fields collected OR profile complete
- [x] **Fix: Unclear audio prompt** — Strengthened to "MOST IMPORTANT RULE", explicit about foreign language chars
- [x] **Fix: save_profile_fields validation** — Only validate saved fields, not entire profile (was failing with "Invalid email format" on non-email saves)
- [x] **Fix: Wall clock too short** — Increased NEW user cap 5min->8min, RETURN 4min->5min, agent now speaks wrap-up before disconnect
- [x] **Enhancement: Natural reactions** — Agent now uses "Oh nice!", "Ah interesting", etc. instead of being robotic

### Security Fixes Review (2026-04-11)

- [x] **Reviewed IMPLEMENTED_SECURITY_FIXES_2026-04-10.md** — 10 fix areas confirmed deployed
- [x] **Reviewed AUDIT_VALIDATION_AND_LAUNCH_PLAN.md** — 12 findings validated
- [x] **Checked remaining items** — DEBUG=false safe (startup guard), 23 dead bearer headers, stale admin-guard import, RLS migration applied

---

## IN PROGRESS

_(nothing currently)_

---

## TODO

### Voice Agent — Critical Bugs (from validation report)

- [ ] **#V1 Fix deal_breakers/resume_skills save** — Function accepts str, LLM may pass list. Ensure both types handled. deal_breakers is REQUIRED field that agent can't reliably save.
- [ ] **#V2 Fix session summary persistence** — Summaries only go to log files, never to DB/store. RETURNING mode never activates because session_summaries is always empty. Need lightweight Supabase persistence.
- [ ] **#V3 Wire cost tracker** — SessionCostTracker exists but is never instantiated in voice_agent.py. No cost visibility, budget gate ($1/day) is useless.

### Voice Agent — Remaining Polish

- [ ] **Test with fresh user (no profile)** — Verify full NEW user flow end-to-end: greeting, 8 fields collected, confirmation loop, goodbye, clean exit
- [ ] **Test returning user with session memory** — Verify RETURNING mode triggers after #V2 is fixed
- [ ] **Verify user_assessments table columns** — Table exists but column schema may be stale (confidence/evidence removed from code but may still exist in DB)

### Voice Agent — Documentation Fixes

- [ ] **Update ARCHITECTURE.md §12** — Currently references old monolithic structure. Need to document modular architecture, 3 tools, dynamic prompts, session logger
- [ ] **Update USER_FLOW.md** — Fix: gate is enforced not bypassed for Journey A. Clarify voice collects 16 fields not 27 (11 are form-only by design)
- [ ] **Document post-voice tasks deferral** — Persona/LMR not run in voice worker (too heavy). Need to explain where they run instead

### Voice Agent — Known Gaps

- [ ] **Session memory persistence** — InMemoryStore doesn't persist across restarts. Blocked until #V2 is fixed. [BLOCKED BY: #V2]
- [ ] **Post-voice tasks (persona, LMR)** — Currently skipped in voice worker to avoid heavy imports. Need a mechanism to trigger these from the main backend after voice session
- [ ] **Cost tracker accumulators** — Need to hook into RealtimeModel events. [BLOCKED BY: #V3]
- [ ] **Frontend voice tests** — Zero test coverage for useLiveKit, AkiraOnboarding, AudioVisualizer, FluidOrb

### Frontend — From Competitive Analysis

- [ ] **Page transition animations** — Zero route transitions, pages swap with hard cuts
- [ ] **Next.js middleware.ts** — No auth middleware, pages flash unauthorized content
- [ ] **Replace generic error messages** — "Something went wrong" in 3+ locations, need specific messages
- [ ] **Skeleton loading screens** — All loading states are spinners, no content placeholders
- [ ] **Consolidate profile state** — 3 separate profile states that diverge (useChat, AppShell, Sidebar)
- [ ] **API caching** — No SWR/react-query, every page re-fetches
- [ ] **Dead bearer token cleanup** — 23 occurrences across 13 frontend files
- [ ] **Design token enforcement** — 73 hardcoded hex colors bypass the token system
- [ ] **Spacing scale** — No spacing tokens defined, ad-hoc padding/margins everywhere
- [ ] **Dark mode** — Not implemented
- [ ] **Social login** — Email/password only, no Google/LinkedIn

---

## BLOCKERS

- **RETURNING voice mode** blocked by #V2 (session summary persistence)
- **Cost tracker accumulators** blocked by #V3 (tracker not instantiated)
- **Post-voice persona/LMR** blocked by heavy backend imports in voice worker — needs API endpoint or background job trigger
