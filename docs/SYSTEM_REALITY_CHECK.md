# System Reality Check: Architecture, Implementation & Cross-Connectivity

Date: 2026-04-11
Author: Independent deep-dive analysis, not based on existing docs

## What This Document Is

An honest, code-level assessment of the entire Trajectry system. Not what the docs claim. Not what the sprint plans say. What the code actually does, where it's good, where it's broken, and where the three layers (frontend, backend, voice agent) don't agree with each other.

---

## Part 1: The Backend (Honest Assessment)

### Overall Verdict: Competent Architecture, Production Shortcuts

The backend is well-structured. FastAPI + LangGraph + Gemini is a solid stack. The 7-node workflow is clean (refactored from 16). The search pipeline works. Auth is RS256 with JWKS. The ontology system is real.

But there are production shortcuts everywhere that the architecture docs don't mention.

### What's Actually Good

**The LangGraph workflow** (7 nodes) is the best-architected part of the backend. Clear separation: ingest → extract → route → search/filter/clarify → respond. The routing logic is ~95% deterministic (only falls to LLM when ambiguous). This is correct -- LLM routing is expensive and unpredictable.

**The search pipeline** is genuinely unified. Both `/chat` and `/browse` routes into the same `execute_core_search()` function. Three SQL strategies with early termination. LLM fallback only when DB returns < 2 results. This is pragmatic and avoids the common mistake of over-relying on LLM for everything.

**The auth middleware** does RS256 JWKS verification with 24h cache and auto-refresh on signature failure. Request-scoped Supabase clients enforce RLS per user. The three-tier privilege model (request-scoped > anon > service-role) is correct.

**The ontology cache** loads 13 JSON files (~3K entries after flattening, NOT 10K+ as the architecture doc claims) with bidirectional synonym lookup, cross-domain mappings (P→I, E→P, S→P), and recursive subcategory expansion. This is real and it works.

### What's Actually Bad

**The startup sequence force-reloads 5 modules** to avoid circular imports. `main.py` lines 13-30 literally call `importlib.reload()` on search, routing, workflow, and tiering modules. The comment says "do not remove if it breaks". This is a bandage over a dependency design problem.

**The SSE progress endpoint (`/chat/progress/{session_id}`) has no authentication.** Anyone can subscribe to any session_id and receive real-time workflow node events. This leaks what the system is doing for any user.

**`db_auth.py` disables all `print()` output globally.** There's a print-shadowing function that suppresses all debug prints in this critical module. This was done to clean up noisy logs but it makes the most important module impossible to debug in production.

**Rate limiting is in-memory only** (200 req/min per IP, dict with asyncio.Lock). Doesn't work across multiple workers. Doesn't survive restarts. The rate limit was lowered from 5000 to 200 after an incident (comment says "SEC-9"), which suggests it was reactionary rather than designed.

**No request ID correlation.** Middleware stack has 7 layers but no distributed tracing. If a request fails midway through search → tiering → enrichment, there's no way to trace it across services.

### Where Docs Lie

| Doc Claim | Reality |
|-----------|---------|
| "10K+ synonyms" in ontology | ~3K entries after flattening |
| "A-J pipeline" in search | 3-strategy cascade (text, exact, fuzzy) + LLM fallback |
| "Production-Ready" in architecture header | Multiple auth holes, no distributed rate limiting, force-reload at startup |

---

## Part 2: The Frontend (Honest Assessment)

### Overall Verdict: Working Prototype That Became Production

The frontend works. Users can sign up, upload CVs, talk to Akira, browse matches, save companies, track pipeline. The UI looks decent with the design token system.

But the code quality tells a story of rapid feature development without refactoring. Every feature was added as fast as possible, and the accumulated shortcuts are now significant.

### What's Actually Good

**`profileJourney.ts`** is the cleanest code in the frontend. Pure functions, fully typed, clear gate logic. This is what the rest of the codebase should look like.

**`apiClient.ts`** is solid. Single source of truth for all API calls, proper error class, content-type handling, credential management. No complaints.

**The auth integration** (Supabase + backend httpOnly cookie sync) is well-implemented. `useAuth.ts` properly subscribes to auth state changes, syncs the JWT to the backend, and cleans up on unmount.

**Virtualized message list** in ChatInterface uses react-virtuoso, which means chat doesn't slow down with long conversations. Good performance decision.

### What's Actually Bad

**`useChat.ts` is the most dangerous file in the frontend.** 463 lines with:
- A module-level mutable `EventSource` variable (line 16) that leaks connections
- Unbounded sessionStorage growth (every message appended, never cleaned)
- Message IDs that start at 1 on every mount (collision risk with restored sessions)
- A "30-minute TTL" that's only checked client-side and doesn't actually clear data
- SSE cleanup that runs in a `finally` block but may not execute if the component unmounts mid-stream

**`ProfileModal.tsx` is 1,400+ lines in a single component.** It manages 5 tabs, 27 fields, file uploads, voice onboarding, completion percentages, polling intervals, and toast notifications. It has 6 refs tracking different concerns. This should be 5-6 separate components.

**`Sidebar.tsx` is 1,000+ lines** handling navigation, auth state, profile fetching, admin logic, role checking, and account dropdowns. Too many responsibilities. The profile completion calculation uses `TOTAL_FIELDS = 27` as a hardcoded magic number that must stay in sync with `profileJourney.ts`.

**Three separate profile states exist simultaneously:**
1. `useChat` hook holds `profile` (extracted from conversation)
2. `AppShellContext` holds `profile` (from layout)
3. `Sidebar` fetches `databaseProfile` independently

These can and do diverge. If the voice agent saves data, the sidebar still shows old values until the page is refreshed.

**56 localStorage/sessionStorage calls scattered across the codebase** with no centralized cleanup strategy. Keys like `career_advisor_session`, `chat_session_state`, `chat_messages`, `chat_artifacts`, `force_new_chat`, `user-settings` are managed individually by each component.

**No tests for core logic.** `useChat`, `useAuth`, ChatInterface, ProfileModal, Sidebar -- zero test coverage on the most complex and fragile code.

### Code Quality Scores

| Area | Score | Reason |
|------|-------|--------|
| Type safety | 5/10 | 45+ uses of `any`, `Record<string, unknown>` everywhere |
| State management | 4/10 | Leaky storage, redundant copies, poor sync |
| Error handling | 5/10 | Inconsistent: some toast, some silent, some debugError only |
| Performance | 7/10 | Virtualization good, but storage bloat and re-renders |
| Code organization | 4/10 | God components (1400-line ProfileModal, 1000-line Sidebar) |
| Testing | 2/10 | Only profileJourney and apiClient have tests |
| Maintainability | 4/10 | High coupling, duplication, hidden dependencies |

---

## Part 3: The Voice Agent (Honest Assessment)

### Overall Verdict: Rebuilt and Functional, But Missing Pieces

The voice agent was rebuilt today from a 1,585-line monolith with a 3% success rate to a modular architecture that actually works. Session 2 (user `04c590b9`) had a genuinely good conversation -- 4 fields confirmed and saved, email corrected, questions answered.

### What's Actually Good Now

**Confirmation loop works.** "I heard Java Developer -- is that right?" → "Yes" → saved. User corrected email from gmail to mailinator, agent re-confirmed. This alone is a massive improvement over the old agent that silently saved hallucinated values.

**`get_profile_status` tool works.** User asked "what information do you have?" → agent called the tool → answered accurately. This was impossible before.

**Modular architecture is clean.** 9 files with clear responsibilities instead of one 1,585-line monolith. Each module can be tested and modified independently.

**Dual-stream logging works.** System JSONL for metrics + conversation log for debugging. Both tagged with session ID. This gives real visibility into what happened.

### What's Still Broken

**RETURNING mode never activates.** Session summaries are generated but only written to log files, not persisted to any database or memory store. `load_session_summaries()` always returns empty. Every user is treated as NEW or CV_PREFILL regardless of how many times they've called.

**Cost tracker is dead code.** `SessionCostTracker` class exists with complete pricing math but is never instantiated in `voice_agent.py`. The daily budget gate (`$1/day`) queries `voice_cost_usd` which is always null. The gate never blocks anyone.

**`resume_skills` is optional in the voice agent but required by the matches gate.** The voice agent's REQUIRED_FIELDS list doesn't include `resume_skills`. If the CV parse misses skills and the voice agent doesn't collect them (because they're optional), the user can't reach `/app/matches`.

---

## Part 4: Cross-Connectivity (Where The Three Layers Disagree)

This is where the real problems are. Each layer works reasonably well in isolation. But they don't agree on fundamental things.

### 4.1 Three Different Definitions of "Required"

| Component | What it requires | Fields |
|-----------|-----------------|--------|
| Frontend gate | 2 fields | `target_role`, `resume_skills` |
| Backend completeness endpoint | 2 fields | `target_role`, `resume_skills` |
| Voice agent REQUIRED_FIELDS | 8 fields | name, email, current_role, target_role, industry, location, remote_pref, deal_breakers |
| Database completeness function | 20 fields | Everything including power skills, priorities, timezone |

These are four different answers to the question "when is the profile complete?" Nobody coordinated.

The voice agent can report `is_profile_complete() = True` while the frontend gate still blocks the user because `resume_skills` wasn't collected.

### 4.2 Two Completely Different Save Paths

**Frontend save path:**
```
ProfileModal → PUT /user/profile → user_routes.py → sync_profile_to_database()
→ validates, cleans, normalizes via ontology → Supabase (user-scoped RLS)
```

**Voice agent save path:**
```
save_profile_fields() → _normalize_fields() → async_upsert_profile()
→ basic validation only → Supabase (service-role, bypasses RLS)
```

The frontend path validates through ontology normalization (converting "ML Engineer" to the canonical profession key). The voice agent saves raw strings. The matches page then tries to match against ontology-normalized data. **Raw voice-saved data may not match what the search pipeline expects.**

### 4.3 Field Name Confusion

The database has `user_role`. The frontend sends `current_role`. The voice agent saves `current_role`. The backend has a translation layer that converts between them. But the voice agent saves directly to Supabase, bypassing this translation. If the translation fails or the column name changes, data goes to the wrong place silently.

Similarly: `work_preferences` in the database vs `remote_preference` in frontend and voice agent. `career_priority` (single field) in voice agent vs 6 separate priority columns (1-5 scale each) in the database.

### 4.4 The Journey A Gate Bypass That Doesn't Exist

USER_FLOW.md line 42 says:
> "GO STRAIGHT TO MATCHES. Do NOT show profile form after CV + voicebot. All data already collected."

The code does NOT do this. After the voicebot, `getPostVoiceRoute()` still checks `canProceedToMatches()` which requires `target_role` AND `resume_skills`. If the voice session ends without collecting both (perfectly possible since `resume_skills` is optional in the voice agent), the user gets sent to `/app/profile?incomplete=true`.

The docs describe a gate bypass. The code enforces the gate. Neither is wrong on its own -- but they contradict each other, and the voice agent's field requirements don't align with what the gate checks.

### 4.5 Race Condition: Voice Save → Frontend Read

The voice agent saves to Supabase asynchronously via `run_in_executor()`. The frontend detects the disconnect and immediately calls `GET /user/profile` to decide where to route. If the async save hasn't completed, the frontend gets stale data and may route incorrectly.

This isn't theoretical -- in testing, the voice session ends and the frontend reads profile within ~100ms. The DB write takes 200-500ms through the executor. There's a real window where the read happens before the write completes.

### 4.6 LiveKit Identity Not Validated Against JWT

The token endpoint (`/livekit/token`) uses `current_user.id` from the JWT as the LiveKit identity. The voice agent reads this identity from the room participant. But there's no verification that the LiveKit participant identity matches the JWT `sub` claim. If someone creates a room with a different identity string, the voice agent would save profile data to the wrong user_id.

---

## Part 5: What Can Be Improved (Prioritised)

### Tier 1: Breaking Issues (fix before any new features)

1. **Align field requirements across all three layers.** Create a single `PROFILE_SCHEMA.py` that defines required/optional fields, and have frontend, backend, and voice agent all import from it (or at minimum document the contract in one place).

2. **Move `resume_skills` to REQUIRED in voice agent.** The matches gate needs it. The voice agent should collect it if CV parse missed it.

3. **Fix the voice save → frontend read race condition.** Either:
   - Make the voice agent save synchronous (await the DB write before disconnect)
   - Add a retry/poll loop in the frontend's `handleVoiceDone` (try 3 times with 500ms delay)

4. **Persist session summaries for RETURNING mode.** Write to a simple Supabase table (session_id, user_id, summary_text, created_at) instead of trying to use LongTermMemory/InMemoryStore.

5. **Wire the cost tracker.** Instantiate `SessionCostTracker`, hook into OpenAI Realtime events, and call `finalize_and_persist()`. Otherwise the $1/day budget gate is theatre.

### Tier 2: Security & Reliability

6. **Add auth to the SSE endpoint** (`/chat/progress/{session_id}`). Currently anyone can subscribe to any session and see workflow events.

7. **Validate LiveKit identity against JWT sub.** The voice agent should verify the room participant identity matches the authenticated user.

8. **Fix db_auth.py print shadowing.** Remove the global print() override. Use logger levels instead.

9. **Replace force-reload startup with proper dependency injection.** The circular import band-aid in main.py will break eventually.

10. **Add distributed rate limiting** (Redis or similar). In-memory dict doesn't work across workers.

### Tier 3: Code Quality

11. **Split ProfileModal.tsx** into 5 tab components (~280 lines each instead of 1,400).

12. **Split Sidebar.tsx** into NavSidebar + AccountDropdown + ProfileBadge (~330 lines each instead of 1,000).

13. **Fix useChat.ts state management.** Move EventSource to useRef, add circular buffer for messages, centralize storage keys.

14. **Consolidate the three profile states** (useChat, AppShellContext, Sidebar) into a single `useProfile` context with SWR/react-query for caching and automatic revalidation.

15. **Add ontology normalization to the voice agent save path.** Currently voice saves raw strings while the search pipeline expects ontology-normalized keys.

### Tier 4: Documentation

16. **Update ARCHITECTURE.md §12** to reflect the new modular voice agent.

17. **Fix USER_FLOW.md Journey A** -- either implement the gate bypass or document that the gate is enforced.

18. **Correct the "10K+ synonyms" claim** -- actual is ~3K entries.

19. **Document the two save paths** (frontend vs voice) and their different validation/normalization behavior.

20. **Document the field name translations** (current_role ↔ user_role, remote_preference ↔ work_preferences, etc.).

---

## Part 6: My Genuine Opinion

### The Architecture Docs

The architecture docs are **aspirational, not descriptive.** They describe what the system should be, not what it is. The "Production-Ready" label in the header, the "10K+ synonyms" claim, the "A-J pipeline" that's actually 3 strategies, the "gate bypass" that doesn't exist -- these are marketing-level descriptions of engineering-level systems.

The docs are well-written and comprehensive in structure. But they need a pass to align with reality. Currently they're more likely to mislead a new developer than help them.

### The Backend

The backend is the strongest part of the system. The LangGraph workflow, search pipeline, and ontology system are genuinely well-engineered. The auth is correct. The service layer is clean.

But it has the feel of a system where the architecture was done by a strong engineer and the feature work was done at startup speed. The core is solid; the edges are rough. The force-reload at startup, the public SSE endpoint, the print shadowing -- these are the kind of shortcuts that happen when you're shipping fast and planning to fix later.

**Rating: 7/10** -- good bones, needs operational hardening.

### The Frontend

The frontend is the weakest part of the system. Not because it doesn't work -- it does. But because the technical debt is highest here. God components, leaky state management, no tests on critical paths, scattered storage, redundant data copies.

The core routing logic (`profileJourney.ts`) and API client are excellent. Everything built on top of them is progressively rougher. The pattern is clear: the foundation was designed well, then features were piled on without maintaining the same standard.

**Rating: 5/10** -- works but fragile, needs significant refactoring before scaling.

### The Voice Agent

The voice agent went from 3% success rate to genuinely working conversations in one session. The modular architecture is clean, the confirmation loop works, the logging is good.

But it's missing critical pieces: session persistence for RETURNING mode, cost tracking, field alignment with the gate check. And it saves data through a completely different path than the frontend (service-role bypass, no ontology normalization), which creates data quality inconsistency.

**Rating: 6/10** -- good rebuild, needs the gaps closed.

### The Cross-Connectivity

This is the real problem. Each layer was built somewhat independently:
- The frontend was built against one set of field requirements
- The backend was built against another
- The voice agent was built against a third
- The database schema is yet another

Nobody sat down and said "here are the 16 fields, here's what's required, here's the canonical name for each, here's the validation for each, and all three layers will use this contract." Instead, each layer invented its own version.

The result is a system that mostly works because the happy path happens to align. But any edge case -- CV parse misses skills, voice agent doesn't collect a field, user disconnects mid-save -- exposes the misalignment.

**The single highest-impact improvement would be a shared field contract** -- one file (or one doc) that all three layers reference. Not three separate lists that have to be manually kept in sync.

---

## Summary Table

| System Area | Quality | Biggest Risk | Biggest Strength |
|------------|---------|--------------|------------------|
| Backend architecture | 7/10 | Force-reload startup, public SSE | LangGraph workflow, search pipeline |
| Backend auth | 8/10 | No token revocation | RS256 JWKS, RLS enforcement |
| Backend search | 8/10 | Early termination may miss results | Unified pipeline, ontology expansion |
| Frontend routing | 8/10 | Hardcoded field lists | Clean pure functions |
| Frontend state | 4/10 | 3 profile states, leaky storage | Auth integration |
| Frontend components | 4/10 | God components (1400+ lines) | Virtualized chat |
| Voice agent core | 7/10 | resume_skills optional, no RETURNING | Confirmation loop, modular design |
| Voice agent ops | 3/10 | Cost tracker dead, session memory dead | Dual-stream logging |
| Cross-connectivity | 3/10 | 4 different "required" definitions | All layers hit same DB |
| Documentation | 5/10 | Claims don't match code | Structure is comprehensive |
