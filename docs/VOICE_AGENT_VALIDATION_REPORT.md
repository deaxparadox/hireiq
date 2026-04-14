# Voice Agent & User Flow Validation Report

Date: 2026-04-11
Validated Against: `docs/System/ARCHITECTURE.md` (v8.3) and `docs/System/USER_FLOW.md` (v8.0)

## Method

Five parallel deep-dives traced every claim in the architecture and user flow docs against the actual codebase. Checked: the three user journeys (A/B/C), session modes, profile fields, gate check logic, post-auth routing, navigation, assessment scoring, cost tracking, transcript logging, frontend integration, sidebar structure, profile completeness semantics, and the full data flow end-to-end.

---

## 1. CRITICAL BUGS (Must Fix)

### 1.1 `deal_breakers` and `resume_skills` missing from save_profile_fields signature

**Files:** `backend/agents/agent_tools.py` lines 256-273, `backend/agents/conversation_state.py` lines 35-44

**Problem:** `deal_breakers` is listed as a REQUIRED field in `conversation_state.py` and the prompts tell the agent to collect it. `resume_skills` is in the OPTIONAL list. But `save_profile_fields()` function signature has these as `str` parameters (lines 271-272) which get parsed as comma-separated strings (lines 306-309). However, the parsing code IS present -- the issue is that the LLM may pass them as list arguments which the function signature doesn't accept as `list[str]`.

**Evidence from session logs:** In the test session (voice-1775904452384), the agent asked about deal-breakers but the session hit the wall clock before saving them. The save path hasn't been tested for these list fields.

**Impact:** If the LLM calls `save_profile_fields(deal_breakers=["no night shifts"])` instead of `save_profile_fields(deal_breakers="no night shifts")`, the call may fail. The function accepts `str` and splits by comma, but OpenAI function calling may pass a list.

**Fix needed:** Change `deal_breakers` and `resume_skills` parameters to accept both `str` and `list` types, or document that they must be comma-separated strings.

---

### 1.2 Session summaries not persisted to database

**Files:** `backend/agents/voice_agent.py` lines 239-277, `backend/agents/conversation_state.py` lines 172-188

**Problem:** Session summary is generated via OpenAI after each voice session, but it's only written to the log files (`.jsonl` + `.log`). It is NOT persisted to any database table or LongTermMemory store.

Meanwhile, `conversation_state.py` line 181 tries to load prior session summaries via `LongTermMemory.get_recent_session_summaries()` for RETURNING users. Since nothing writes to this store from the voice agent, RETURNING mode never activates -- even after multiple voice sessions.

**Evidence from logs:** Every session shows `mode=CV_PREFILL` even for users who have had prior voice sessions, because the InMemoryStore returns empty and `session_summaries` is always `[]`.

**Impact:** RETURNING user flow is completely broken. Users are always treated as CV_PREFILL or NEW.

**Fix needed:** Either:
- Write session summary to LongTermMemory store (requires importing graph.store -- heavy)
- Write to a lightweight Supabase table and load from there instead of LongTermMemory
- Store summaries in user_profiles as a JSON column

---

### 1.3 Cost tracker never instantiated

**Files:** `backend/agents/cost_tracker.py` (complete module), `backend/agents/voice_agent.py` (no reference)

**Problem:** `SessionCostTracker` class exists with methods for tracking input/output tokens, audio seconds, and estimated cost. But `voice_agent.py` never imports, creates, or calls it. The `create_session_row()` method is also never called.

The daily budget gate (`check_user_daily_budget()` in `livekit_routes.py` line 80) queries `conversation_sessions.voice_cost_usd`, which is always null because cost tracking never runs. The budget gate therefore never blocks anyone.

**Impact:** No cost visibility. Budget gates are useless. Cannot measure per-session or per-user voice spend.

**Fix needed:** Instantiate `SessionCostTracker` in `voice_agent.py`, hook into OpenAI Realtime token usage events, and call `finalize_and_persist()` at session end.

---

## 2. DOCUMENTATION MISMATCHES (Docs Say X, Code Does Y)

### 2.1 Gate check: docs say "bypassed for Journey A", code enforces it

**Docs:** ARCHITECTURE.md line 64-66 and USER_FLOW.md lines 121-126 say:
> "Journey A bypasses this gate: after the voicebot finishes, the user goes straight to /app/matches regardless of field state. CV parse + voicebot are assumed to have populated both required fields."

**Code:** `frontend/lib/profileJourney.ts` lines 20-22:
```typescript
export function canProceedToMatches(profile): boolean {
  return hasNonEmptyValue(profile.target_role) && hasNonEmptyValue(profile.resume_skills);
}
```
`frontend/app/app/onboarding/page.tsx` line 129 calls `getPostVoiceRoute()` which enforces this gate for ALL journeys including Journey A.

**Reality:** The gate is ALWAYS enforced. If the voice agent doesn't save `target_role` or CV parse doesn't produce `resume_skills`, the user goes to `/app/profile?incomplete=true`, not `/app/matches`.

**Impact:** Docs are wrong, code is correct. This is safer behaviour but should be documented.

---

### 2.2 Post-voice tasks: docs show running in voice agent, code defers them

**Docs:** ARCHITECTURE.md §12 shows post_voice_tasks (persona generation, LMR) running as background tasks after the voice session ends.

**Code:** `voice_agent.py` lines 233-236:
```python
# NOTE: post_voice_tasks (persona, LMR) intentionally NOT run here.
# They import core.llm -> ontology_cache -> knowledge_graph (10+ sec, 800MB).
```

**Reality:** Persona and LMR generation are NOT run in the voice worker. They were deferred to the main backend to avoid 10+ second initialisation and 800MB memory overhead. But there's no documented mechanism for when/how the main backend triggers them.

**Impact:** After voice onboarding, persona_summary_json may be null until the user triggers it through another path (e.g., profile page load). Matches may lack persona-based scoring initially.

---

### 2.3 Architecture §12 references old monolithic voice_agent.py

**Docs:** ARCHITECTURE.md §12 describes a single `voice_agent.py` with inline prompt constants, `insert_user_information()` and `update_profile_fields()` tools, and embedded session handling.

**Code:** Voice agent is now modular:
```
voice_agent.py          (thin orchestrator, ~385 lines)
conversation_state.py   (runtime state tracker)
agent_tools.py          (3 tools: get_profile_status, save_profile_fields, get_platform_info)
prompts.py              (dynamic prompt builder)
greeting.py             (adaptive greetings)
transcript_handler.py   (dedup + extraction)
session_logger.py       (dual-stream logging)
```

**Impact:** Architecture doc is stale. Anyone reading §12 will not understand the current implementation.

---

### 2.4 USER_FLOW.md says "27 fields", voice agent handles 16

**Docs:** USER_FLOW.md Stage 2 lists 27 fields across categories (Essential, Priorities, Resume, Power Skills).

**Code:** Voice agent tracks 8 required + 8 optional = 16 fields. Missing from voice path:
- Priority scales (purpose_culture, dei, career_growth, work_life_balance, tech_stack, location_priority) -- 6 fields at 1-5 scale
- Power skills (communication_style, teamwork_leadership, adaptability_creativity, personality_type) -- 4 fields
- professional_summary -- 1 field (system-generated)

**Reality:** These 11 fields are only collectible via ProfileModal form. This is by design -- voice can't easily collect 1-5 scale ratings -- but USER_FLOW.md doesn't make this distinction.

---

## 3. WORKING CORRECTLY (Validated)

### 3.1 Session modes (NEW, CV_PREFILL, RETURNING)

`conversation_state.py` lines 106-119 correctly implements:
- **RETURNING:** requires prior voice session summaries + profile (not just CV data)
- **CV_PREFILL:** has resume data but no voice session history
- **NEW:** everything else

This fixes the old agent's bug where CV-upload users were misclassified as RETURNING.

**Status:** CORRECT (but RETURNING never triggers due to bug 1.2)

### 3.2 Confirmation loop

Prompts enforce "I heard [value] -- is that right?" before every save. Session logs prove this works: user corrected email from gmail.com to mailinator.com, agent re-confirmed.

**Status:** CORRECT

### 3.3 Profile field validation and normalisation

`agent_tools.py` lines 82-125 normalise remote_preference (14 aliases), availability_to_start (12 aliases), and fix location/remote confusion. Validators check email format, string lengths, salary ranges.

**Status:** CORRECT

### 3.4 Frontend integration

Frontend voice flow is completely unaffected by the backend rebuild:
- Same LiveKit token endpoint (`/livekit/token`)
- Same profile table (`user_profiles`)
- Same disconnect detection (wasConnected state)
- Same post-voice routing (`getPostVoiceRoute()`)

**Status:** CORRECT -- no frontend changes needed

### 3.5 Token generation endpoint

`livekit_routes.py` lines 64-146:
- Requires authentication
- Rate-limited (5/min)
- Budget gate check
- Uses authenticated user_id as LiveKit identity
- 15-minute TTL
- Minimum grants (no metadata update, no data publish)

**Status:** CORRECT

### 3.6 CV upload integration

`frontend/app/app/onboarding/page.tsx` Step 1:
- Mandatory CV upload (no skip)
- Gemini parse via `/user/upload-resume`
- Auto-save via `/user/apply-resume-merge`
- Populates resume_skills, resume_work_experience, resume_education, raw_cv_text

**Status:** CORRECT

### 3.7 Greeting logic

`greeting.py` generates contextual greetings per session mode:
- NEW: "Welcome to Trajectry! I'm Akira..."
- CV_PREFILL: "I've had a look at your CV -- I can see you're a {current_role}..."
- RETURNING: "Welcome back, {first_name}! Last time we discussed {target_role}..."

**Status:** CORRECT

### 3.8 Transcript logging

Dual-stream logging working correctly:
- System JSONL: structured events with session ID, timestamps, tool calls
- Conversation log: human-readable transcript with timestamps, [SAVED: ...] markers

**Status:** CORRECT

### 3.9 Farewell detection and disconnect

`voice_agent.py` lines 349-361: detects farewell phrases in agent output after profile_saved=True, waits 2s for TTS to finish, then disconnects room.

**Status:** CORRECT

### 3.10 Wall clock watchdog with verbal warning

`voice_agent.py` lines 134-193: 60s before cap, agent speaks a wrap-up message ("We're running short on time..."), waits for TTS, then disconnects.

**Status:** CORRECT

### 3.11 Background assessment (8 dimensions)

`background_assessment.py` scores on 8 dimensions (communication_clarity through overall_credibility) using GPT-4o-mini. Uses select-then-insert/update to avoid ON CONFLICT issues.

**Status:** CORRECT (code works, but see 4.1 below for table existence concern)

### 3.12 Async database access

`database.py` wraps sync Supabase calls in `asyncio.run_in_executor()` to avoid blocking the audio pipeline.

**Status:** CORRECT

---

## 4. UNKNOWN / NEEDS VERIFICATION

### 4.1 user_assessments table existence

Background assessment writes to `user_assessments` table. No CREATE TABLE migration found in the repo. RLS is configured for it in `016_rls_enforcement.sql`. Table may exist in live Supabase but not in repo.

**Previous session logs show:** `BACKGROUND_ASSESSMENT: failed for user=5844bbd7: {'message': "Could not find the 'confidence' column"` -- this means the TABLE EXISTS but some columns don't match. The `confidence` column was removed from code but may still be referenced.

**Verdict:** Table exists. Column schema may be stale.

### 4.2 LongTermMemory store persistence

`conversation_state.py` loads session summaries via `graph.store.LongTermMemory`. The store logs `Using InMemoryStore - long-term memory won't persist across restarts`. This means session summaries are lost on every voice worker restart.

**Verdict:** InMemoryStore is the default in dev. Production may use a persistent store. But even if persistent, the voice agent doesn't write summaries to it (bug 1.2).

### 4.3 Tiering service usage of assessment scores

`services/tiering/company_tiering_service.py` reads `overall_credibility` from user_assessments. If assessment table has data, it's used in match scoring. If not, tiering uses fallback defaults.

**Verdict:** Assessment scores DO affect matching when present. They're just often not present due to table column mismatches.

---

## 5. SUMMARY TABLE

| # | Item | Status | Severity | Details |
|---|------|--------|----------|---------|
| 1.1 | deal_breakers/resume_skills save | Bug | CRITICAL | Function accepts str, LLM may pass list |
| 1.2 | Session summaries not persisted | Bug | CRITICAL | RETURNING mode never activates |
| 1.3 | Cost tracker not instantiated | Bug | CRITICAL | No cost visibility, budget gate useless |
| 2.1 | Gate "bypassed" in docs | Doc mismatch | MEDIUM | Code enforces gate (correct), docs wrong |
| 2.2 | Post-voice tasks deferred | Doc mismatch | MEDIUM | Persona/LMR not run, not documented |
| 2.3 | Architecture §12 stale | Doc mismatch | LOW | References old monolithic structure |
| 2.4 | 27 fields vs 16 in voice | Doc mismatch | LOW | By design but not documented |
| 3.1-3.12 | 12 items validated | Working | -- | Session modes, confirmation, validation, frontend, etc. |
| 4.1 | user_assessments table | Needs verify | MEDIUM | Table exists, column schema may be stale |
| 4.2 | LongTermMemory persistence | Needs verify | MEDIUM | InMemoryStore in dev, persistent in prod? |
| 4.3 | Assessment in tiering | Needs verify | LOW | Used when present, fallback when not |

---

## 6. RECOMMENDED FIX ORDER

### Immediate (blocks correct operation)
1. **Fix deal_breakers/resume_skills save** -- ensure function handles both str and list types
2. **Fix session summary persistence** -- write to Supabase or a lightweight store so RETURNING mode works
3. **Wire cost tracker** -- instantiate in voice_agent.py, hook to events

### Next (documentation accuracy)
4. **Update ARCHITECTURE.md §12** -- reflect modular structure, 3 tools, new prompt system
5. **Update USER_FLOW.md** -- clarify gate is enforced (not bypassed), voice collects 16 not 27 fields
6. **Document post-voice tasks deferral** -- explain why persona/LMR don't run in voice worker

### Verify (need live DB access)
7. **Check user_assessments columns** -- verify all 8 dimension columns exist
8. **Check LongTermMemory store in prod** -- verify whether persistent store is configured
9. **Test deal_breakers end-to-end** -- run a voice session that collects deal-breakers and verify save

---

## 7. USER FLOW VALIDATION (Journey A / B / C)

### 7.1 Journey A: New User (Signup → CV → Voicebot → Matches)

| Step | USER_FLOW.md Says | Code Does | Status |
|------|-------------------|-----------|--------|
| Landing [Personalize] | Opens SignupModal overlay | Links to `/auth/signup` page | **DIVERGE** -- separate page, not modal overlay |
| Signup | Email + password | Full form at `/auth/signup` | CORRECT |
| Email confirm | Supabase verification | Supabase verification | CORRECT |
| CV upload | Mandatory, no skip | Mandatory, button disabled until success | CORRECT |
| Voicebot | CV_PREFILL mode | AkiraOnboarding component | CORRECT |
| Post-voicebot | GATE BYPASSED → `/app/matches` | Gate ENFORCED via `getPostVoiceRoute()` | **CRITICAL BUG** |

**Critical Bug: Gate is NOT bypassed for Journey A.**

USER_FLOW.md lines 42-44 says: _"GO STRAIGHT TO MATCHES. Do NOT show profile form after CV + voicebot. All data already collected."_

But `frontend/lib/profileJourney.ts` line 49-51:
```typescript
export function getPostVoiceRoute(profile: ProfileLike): string {
  return canProceedToMatches(profile) ? '/app/matches' : '/app/profile?incomplete=true';
}
```

This still checks `target_role` + `resume_skills`. If the voicebot session ends without populating both, the user gets redirected to `/app/profile?incomplete=true` instead of `/app/matches`.

### 7.2 Journey B: Returning Complete User (Login → Matches)

| Step | USER_FLOW.md Says | Code Does | Status |
|------|-------------------|-----------|--------|
| Landing [Personalize] | Opens LoginModal | Links to `/auth/login` page | DIVERGE (minor -- same endpoint) |
| Login | Email + password | Full form at `/auth/login` | CORRECT |
| Gate check | target_role + resume_skills present | `getAppEntryRoute()` checks via `canProceedToMatches()` | CORRECT |
| Route | `/app/matches` | `/app/matches` | CORRECT |

**Status: Working correctly.**

### 7.3 Journey C: Returning Incomplete User (Login → Profile → Matches)

| Step | USER_FLOW.md Says | Code Does | Status |
|------|-------------------|-----------|--------|
| Login | Email + password | Full form at `/auth/login` | CORRECT |
| Gate check | target_role OR resume_skills missing | `canProceedToMatches()` returns false | CORRECT |
| Route | `/app/profile?incomplete=true` | `/app/profile?incomplete=true` | CORRECT |
| RED fields | target_role and/or resume_skills highlighted | `highlightRequired` flag passed to ProfileModal | CORRECT (logic present) |
| Voicebot | NOT launched | `startWithVoice={!isIncomplete}` = false | CORRECT |
| After save | `/app/matches` | ProfileModal redirects via `canProfileProceedToMatches()` | CORRECT |

**Status: Working correctly.**

### 7.4 Sidebar and App Shell

| Item | USER_FLOW.md Says | Code Does | Status |
|------|-------------------|-----------|--------|
| Matches | `/app/matches` | Sidebar button → `/app/matches` | CORRECT |
| Explore | `/app/chat` | Sidebar button → `/app/chat` | CORRECT |
| Shortlist | `/app/pipeline` | Sidebar link → `/app/pipeline` (SavedCompaniesKanban) | CORRECT |
| Tracking | `/app/tracking` | Sidebar link → `/app/tracking` (TrackingModal) | CORRECT |
| Profile | `/app/profile` | Sidebar link → `/app/profile` (ProfileModal) | CORRECT |
| Mobile | Overlay sidebar | Toggle in header, overlay on mobile | CORRECT |
| Account | Dropdown menu | Settings, Language, Admin, Logout, Delete | CORRECT |

### 7.5 Post-Matches Flow

| Item | USER_FLOW.md Says | Code Does | Status |
|------|-------------------|-----------|--------|
| Save company | Bookmark icon → saved_companies | `apiClient('/api/companies/save')` | CORRECT |
| Pipeline | 3-column kanban (Prospects / Connect / Engage) | SavedCompaniesKanban at `/app/pipeline` | CORRECT |
| Tracking | 3-tab (Overview / Activities / Reminders) | TrackingModal at `/app/tracking` | CORRECT |

---

## 8. PROFILE COMPLETENESS MISMATCH

### 8.1 The Core Problem: Three Different "Required" Definitions

| Component | What it considers "required" | Where |
|-----------|------------------------------|-------|
| **Frontend gate** | `target_role` + `resume_skills` (2 fields) | `profileJourney.ts:20-22` |
| **Backend gate endpoint** | `target_role` + `resume_skills` (2 fields) | `user_routes.py:146-190` |
| **Voice agent** | 8 fields (name, email, role, target_role, industry, location, remote_pref, deal_breakers) | `conversation_state.py:35-44` |

**`resume_skills` is in the voice agent's OPTIONAL list (line 55), not REQUIRED.**

This means:
1. Voice agent can report `is_profile_complete() = True` with all 8 required fields collected
2. But the frontend gate still fails because `resume_skills` is missing
3. User gets sent to `/app/profile?incomplete=true` after a "successful" voice session

### 8.2 The Broken Path

```
CV Upload → resume_skills populated from Gemini parse ✓
         → Voicebot starts in CV_PREFILL mode
         → Agent collects target_role, industry, location, etc.
         → Agent's is_profile_complete() = True (all 8 REQUIRED_FIELDS done)
         → Session ends, frontend fetches profile
         → canProceedToMatches() checks target_role ✓ AND resume_skills ✓
         → IF CV parse worked, resume_skills exists → /app/matches ✓
         → IF CV parse missed skills → /app/profile?incomplete=true ✗
```

The path works IF the CV parse correctly extracts `resume_skills`. But if it doesn't, the voice agent doesn't collect them either (they're optional), and the user is stuck.

### 8.3 Fix

Move `resume_skills` from `OPTIONAL_FIELDS` to `REQUIRED_FIELDS` in `conversation_state.py`. This way:
- If CV parse populated skills → voice agent skips it (already present)
- If CV parse missed skills → voice agent asks for them (now required)
- Gate check always passes after a complete voice session

---

## 9. FULL ISSUE LIST (Updated)

| # | Item | Category | Severity | Status |
|---|------|----------|----------|--------|
| **1.1** | deal_breakers/resume_skills save type | Voice agent bug | CRITICAL | Open |
| **1.2** | Session summaries not persisted | Voice agent bug | CRITICAL | Open |
| **1.3** | Cost tracker not instantiated | Voice agent bug | CRITICAL | Open |
| **7.1** | Journey A gate NOT bypassed | User flow bug | CRITICAL | Open |
| **8.1** | resume_skills in OPTIONAL not REQUIRED | Completeness mismatch | HIGH | Open |
| **7.1b** | SignupModal overlay not implemented | UX divergence | LOW | Open |
| 2.1 | Gate "bypassed" in docs vs enforced | Doc mismatch | MEDIUM | Open |
| 2.2 | Post-voice tasks deferred | Doc mismatch | MEDIUM | Open |
| 2.3 | Architecture §12 stale | Doc mismatch | LOW | Open |
| 2.4 | 27 fields vs 16 in voice | Doc mismatch | LOW | Open |
| 3.1-3.12 | 12 items validated as working | Working | -- | Done |
| 4.1 | user_assessments columns | Needs verify | MEDIUM | Open |
| 4.2 | LongTermMemory persistence | Needs verify | MEDIUM | Open |
| 4.3 | Assessment in tiering | Needs verify | LOW | Open |
