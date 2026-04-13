# Trajectry Fixes Plan

**Date:** 2026-04-11
**Based on:** `DOCUMENTATION_DRIFT_REPORT.md`, `SYSTEM_REALITY_CHECK.md`, `VOICE_AGENT_VALIDATION_REPORT.md`
**Scope:** Complete prioritised fix list for the Trajectry career platform across frontend, backend, voice agent, and documentation.

---

## How This Document Is Organised

Fixes are grouped by **priority tier**, not by layer. A single fix may touch multiple layers (frontend + backend + voice agent). Each fix includes:

- **What:** The specific change
- **Why:** The user-facing impact
- **Where:** Exact files and line numbers
- **How:** Implementation approach
- **Effort:** Rough sizing (S / M / L)
- **Depends on:** Other fixes that must come first

**Tiers:**
- **P0 -- Blocking:** User-visible bugs that break the product promise
- **P1 -- Critical:** Security, data integrity, or operational gaps
- **P2 -- Important:** Significant quality or reliability issues
- **P3 -- Quality:** Code health, maintainability, tech debt

---

## Tier 0: Blocking User-Visible Bugs (Fix First)

### P0.1 -- Align `resume_skills` as required across all layers

**What:** Move `resume_skills` from `OPTIONAL_FIELDS` to `REQUIRED_FIELDS` in the voice agent's conversation state.

**Why:** Journey A (new user flow) fails when the CV parse misses skills. The voice agent then doesn't collect them either (because they're optional), and the frontend gate blocks the user from matches. Result: user completes the full onboarding and lands on "profile incomplete" instead of matches.

**Where:**
- `backend/agents/conversation_state.py` lines 35-55

**How:**
```python
REQUIRED_FIELDS = [
    "resume_full_name",
    "resume_email",
    "current_role",
    "target_role",
    "target_industry",
    "target_location",
    "remote_preference",
    "deal_breakers",
    "resume_skills",  # ADD THIS
]

OPTIONAL_FIELDS = [
    "target_company_type",
    "availability_to_start",
    "visa_sponsorship_required",
    "working_language_pref",
    "min_salary_fulltime",
    "target_salary",
    "career_priority",
    # remove resume_skills from here
]
```

**Effort:** S (single line change, but needs testing across journeys)

**Depends on:** None

---

### P0.2 -- Fix Journey A gate bypass (pick one: implement or document)

**What:** Either implement the documented gate bypass for Journey A, OR update the documentation to say the gate is enforced.

**Why:** The docs promise "go straight to matches after voicebot". The code enforces the gate. Users expect the documented behaviour.

**Two options:**

**Option A (implement the bypass):**
```typescript
// frontend/lib/profileJourney.ts
export function getPostVoiceRoute(profile: ProfileLike): string {
  // Journey A always goes to matches per docs
  return '/app/matches';
}
```

Risk: if voice session fails to populate gate fields, user hits matches page which then redirects them back to profile incomplete. Loop risk.

**Option B (update docs):**
Remove "GATE BYPASSED" language from `docs/System/USER_FLOW.md` lines 42-44 and `docs/System/ARCHITECTURE.md` lines 64-67.

**Recommendation:** **Option B.** The current code behaviour (enforce the gate) is safer. P0.1 reduces the failure rate by ensuring `resume_skills` is collected. Combined, this delivers the documented experience without a risky bypass.

**Where:**
- `frontend/lib/profileJourney.ts` lines 49-51 (if Option A)
- `docs/System/USER_FLOW.md` lines 42-44, 121-125 (if Option B)
- `docs/System/ARCHITECTURE.md` lines 64-67 (if Option B)

**Effort:** S

**Depends on:** P0.1

---

### P0.3 -- Fix voice save → frontend read race condition

**What:** Prevent the frontend from reading a stale profile immediately after voice session ends.

**Why:** The voice agent saves asynchronously via `run_in_executor`. The frontend detects disconnect and immediately calls `GET /user/profile`. There's a ~100-500ms window where the read returns old data and the user gets routed incorrectly.

**Where:**
- `frontend/app/app/onboarding/page.tsx` line 119-134 (handleVoiceDone)

**How:**
Add a retry loop with polling:
```typescript
const handleVoiceDone = async () => {
  const maxRetries = 5;
  const retryDelayMs = 500;

  for (let i = 0; i < maxRetries; i++) {
    const data = await apiClient('/user/profile', ...);
    const profile = data.profile || {};

    if (canProceedToMatches(profile)) {
      router.replace('/app/matches');
      return;
    }

    if (i < maxRetries - 1) {
      await new Promise(resolve => setTimeout(resolve, retryDelayMs));
    }
  }

  // After retries, use current state
  router.replace(getPostVoiceRoute(lastProfile));
};
```

**Effort:** S

**Depends on:** None

---

### P0.4 -- Persist voice session summaries so RETURNING mode works

**What:** Write session summaries to a Supabase table so `load_session_summaries()` can retrieve them, activating RETURNING mode for users with prior voice sessions.

**Why:** RETURNING mode currently never activates. Every user is classified as NEW or CV_PREFILL because `LongTermMemory.get_recent_session_summaries()` always returns empty. The voice agent generates summaries but only writes them to log files.

**Where:**
- `backend/agents/voice_agent.py` lines 239-277 (`_generate_session_summary`)
- Need new Supabase migration: `voice_session_summaries` table

**How:**

1. Create migration:
```sql
CREATE TABLE voice_session_summaries (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  session_id TEXT NOT NULL,
  summary TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_voice_summaries_user_created
  ON voice_session_summaries(user_id, created_at DESC);

ALTER TABLE voice_session_summaries ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users read own summaries" ON voice_session_summaries
  FOR SELECT USING (auth.uid() = user_id);
```

2. Write summary in voice agent:
```python
# backend/agents/voice_agent.py
from agents.database import supabase_client

supabase_client.table("voice_session_summaries").insert({
    "user_id": user_id,
    "session_id": session_id,
    "summary": summary_text,
}).execute()
```

3. Update `load_session_summaries` in `conversation_state.py` to query this table instead of LongTermMemory.

**Effort:** M

**Depends on:** None

---

## Tier 1: Security & Data Integrity

### P1.1 -- Add auth to SSE progress endpoint

**What:** Require authentication on `/chat/progress/{session_id}`.

**Why:** Currently anyone can subscribe to any session_id and receive real-time workflow events. This leaks what the system is doing for any user.

**Where:**
- `backend/routes/chat_routes.py` -- the progress SSE endpoint

**How:**
Add `Depends(require_auth)` to the endpoint. Verify `session_id` belongs to `current_user.id` before subscribing.

**Effort:** S

**Depends on:** None

---

### P1.2 -- Validate LiveKit identity against JWT sub

**What:** Verify that the LiveKit room participant identity matches the authenticated user_id before the voice agent trusts it.

**Why:** Voice agent reads `user_id = participant.identity` and saves profile data to that user_id. If an attacker creates a room with a different identity string, the voice agent would save to the wrong user.

**Where:**
- `backend/routes/livekit_routes.py` (token endpoint -- already correct)
- `backend/agents/voice_agent.py` `_wait_for_participant` (line ~90-110)

**How:**
The LiveKit token is already scoped to a specific identity set by the backend. But the voice agent should verify the identity via LiveKit's JWT claims rather than trusting the client-provided value directly.

**Effort:** M

**Depends on:** None

---

### P1.3 -- Remove `db_auth.py` print shadowing

**What:** Remove the global `print()` override in `backend/utils/db_auth.py` that disables all debug output.

**Why:** The most critical module for auth and database access has no debug visibility. If something goes wrong in production, there's no way to diagnose it.

**Where:**
- `backend/utils/db_auth.py` line 31

**How:**
Replace print() shadowing with proper logger calls. Use `logger.debug()` for verbose info that was previously suppressed.

**Effort:** S

**Depends on:** None

---

### P1.4 -- Wire the cost tracker

**What:** Instantiate `SessionCostTracker` in `voice_agent.py` and hook it into OpenAI Realtime token/audio events.

**Why:** The class exists with complete pricing math but is never used. The $1/day budget gate queries `voice_cost_usd` which is always null. Budget gates are theatre.

**Where:**
- `backend/agents/voice_agent.py` -- add tracker instantiation
- `backend/agents/cost_tracker.py` -- already has the class, needs event hooks

**How:**
1. At session start, create tracker instance
2. Call `await tracker.create_session_row()`
3. Hook into OpenAI Realtime events to call `add_input_tokens`, `add_output_tokens`, `add_audio_seconds`
4. At session end, call `await tracker.finalize_and_persist()`

**Effort:** M

**Depends on:** None

---

### P1.5 -- Sync `confidence` / `evidence` schema for user_assessments

**What:** Either add the `confidence` and `evidence` columns to `user_assessments` or document that they're intentionally not persisted.

**Why:** Background assessment was failing with "Could not find the 'confidence' column" earlier today. We worked around it by removing those fields from the payload, but assessment data quality is now lower.

**Where:**
- Live Supabase schema for `user_assessments` table
- `backend/agents/background_assessment.py` lines 120-148

**How:**
Add columns via migration:
```sql
ALTER TABLE user_assessments
ADD COLUMN IF NOT EXISTS confidence TEXT,
ADD COLUMN IF NOT EXISTS evidence JSONB;
```

Then restore `confidence` and `evidence` fields in the assessment payload.

**Effort:** S

**Depends on:** None

---

## Tier 2: Significant Quality Issues

### P2.1 -- Create a shared profile schema contract

**What:** One file (or document) that defines required/optional fields, canonical names, and validation rules. All three layers reference it.

**Why:** Currently there are four different answers to "which fields are required?":
- Frontend gate: 2 fields
- Backend endpoint: 2 fields
- Voice agent: 8 fields (soon 9 after P0.1)
- DB function: 20 fields

This is the root cause of Journey A failures and field mismatches.

**Where:**
- New file: `backend/models/profile_schema.py` (or similar)
- Update all consumers to import from it

**How:**

```python
# backend/models/profile_schema.py

REQUIRED_FOR_MATCHES = ["target_role", "resume_skills"]  # The hard gate

REQUIRED_FOR_FULL_PROFILE = [  # What "complete" means
    "resume_full_name",
    "resume_email",
    "current_role",
    "target_role",
    "target_industry",
    "target_location",
    "remote_preference",
    "deal_breakers",
    "resume_skills",
]

OPTIONAL_FIELDS = [
    "target_company_type",
    "availability_to_start",
    "visa_sponsorship_required",
    "working_language_pref",
    "min_salary_fulltime",
    "target_salary",
    "career_priority",
]

# Field name translations for DB compatibility
DB_COLUMN_MAPPING = {
    "current_role": "user_role",  # frontend/voice field → DB column
    "remote_preference": "work_preferences",
    # ...
}
```

Frontend should export similar TypeScript constants. Either generate from Python or maintain via a sync script with a test.

**Effort:** M

**Depends on:** P0.1 (should happen together)

---

### P2.2 -- Normalise voice agent input through ontology

**What:** When the voice agent saves `target_role`, `target_industry`, `target_location`, normalise these through the ontology cache the same way the frontend backend does.

**Why:** The search pipeline expects ontology-normalised keys. The frontend runs values through ontology before saving. The voice agent saves raw strings. Result: voice-saved data may not match what the search pipeline expects.

**Where:**
- `backend/agents/agent_tools.py` `_normalize_fields` function
- Should call into `core/ontology_cache.py` normalisation

**How:**
Before saving to DB, call the same ontology normalisation the main backend uses.

**Effort:** M

**Depends on:** None

---

### P2.3 -- Consolidate the three profile states in frontend

**What:** Replace the three separate profile states (useChat, AppShellContext, Sidebar) with a single `useProfile` hook backed by SWR or React Query.

**Why:** Profile data currently lives in three places that can diverge. If the voice agent saves data, the sidebar still shows old values until the page refreshes.

**Where:**
- New: `frontend/hooks/useProfile.ts`
- Update: `hooks/useChat.ts`, `contexts/AppShellContext.tsx`, `components/sidebar/Sidebar.tsx`

**How:**
```typescript
import useSWR from 'swr';

export function useProfile() {
  const { data, mutate } = useSWR('/user/profile', apiClient);
  return {
    profile: data?.profile || {},
    refresh: mutate,
  };
}
```

All components call this hook. When voice session ends or user saves, call `refresh()`.

**Effort:** L (touches many components)

**Depends on:** None

---

### P2.4 -- Fix useChat.ts state management

**What:** Move the module-level `EventSource` to a useRef, add bounded buffer for messages, centralise storage cleanup.

**Why:** Current implementation has a module-level mutable variable that leaks across component instances, unbounded sessionStorage growth, and message ID collisions.

**Where:**
- `frontend/hooks/useChat.ts` line 16, 46, 62, 215, 385-387

**How:**
1. Move `progressEventSource` into `useRef`
2. Add proper cleanup in useEffect return
3. Add max message count (e.g., last 200) to prevent unbounded growth
4. Create `useChatStorage` helper to centralise all localStorage/sessionStorage keys

**Effort:** M

**Depends on:** None

---

### P2.5 -- Add distributed rate limiting

**What:** Replace in-memory rate limiting with Redis-backed or similar.

**Why:** Current implementation is per-process. Doesn't work across multiple workers. Rate limit bypass by hitting different workers.

**Where:**
- `backend/middleware/rate_limit.py`

**How:**
Use `slowapi` with Redis backend, or implement a simple Redis-based counter.

**Effort:** M

**Depends on:** Redis infrastructure

---

### P2.6 -- Remove or harden the startup force-reload

**What:** Fix the circular import problem properly instead of reloading modules at startup.

**Why:** `main.py` force-reloads 5 modules on every startup with a comment saying "do not remove if it breaks". This is fragile band-aid code.

**Where:**
- `backend/main.py` lines 13-30

**How:**
1. Identify the actual circular dependency
2. Refactor to break the cycle (dependency injection, lazy imports, interface segregation)
3. Remove the reload calls

**Effort:** L (requires understanding the import graph)

**Depends on:** None

---

## Tier 3: Code Quality & Tech Debt

### P3.1 -- Split ProfileModal.tsx

**What:** Break the 1,400-line ProfileModal into 5-6 smaller components.

**Why:** Single component with 27 fields across 5 tabs, 6 refs, polling logic, file uploads, toast notifications. Hard to test, hard to maintain.

**Where:**
- `frontend/components/profile/ProfileModal.tsx`

**How:**
- `ProfileModal.tsx` -- shell (<200 lines)
- `tabs/EssentialTab.tsx`
- `tabs/PreferencesTab.tsx`
- `tabs/ResumeTab.tsx`
- `tabs/PersonaTab.tsx`
- `tabs/PrivateTab.tsx`
- `hooks/useProfileEditor.ts` -- extract state management

**Effort:** L

**Depends on:** P2.3 (useProfile hook would help)

---

### P3.2 -- Split Sidebar.tsx

**What:** Break the 1,000-line Sidebar into focused components.

**Why:** Single component handling navigation, auth state, profile fetching, admin logic, and account dropdown. Too many responsibilities.

**Where:**
- `frontend/components/sidebar/Sidebar.tsx`

**How:**
- `Sidebar.tsx` -- shell with nav items only
- `AccountDropdown.tsx` -- the user menu
- `ProfileCompletionBadge.tsx` -- the percentage display
- `AdminMenu.tsx` -- admin-only actions

**Effort:** M

**Depends on:** P2.3

---

### P3.3 -- Extract duplicate company save logic

**What:** Same company save logic exists in `ChatInterface.tsx` and `DiscoverModal.tsx`. Extract to a shared hook.

**Where:**
- `frontend/components/chat/ChatInterface.tsx` lines 295-342
- `frontend/components/settings/DiscoverModal.tsx` lines 182-226

**How:**
```typescript
// frontend/hooks/useCompanySave.ts
export function useCompanySave() {
  // shared logic
}
```

**Effort:** S

**Depends on:** None

---

### P3.4 -- Add page transition animations

**What:** Implement basic route transitions (200-300ms fade) instead of hard cuts.

**Why:** Frontend feels jarring compared to Magnet.me. Every route change is an instant swap with no visual feedback.

**Where:**
- `frontend/app/layout.tsx` or `frontend/app/app/layout.tsx`

**How:**
Use Framer Motion's `AnimatePresence` with `motion.div` wrapping each route's content. Or use CSS transitions on layout shells.

**Effort:** M

**Depends on:** None

---

### P3.5 -- Add skeleton loading screens

**What:** Replace spinners with content-shaped skeletons during data fetches.

**Why:** Users see generic spinners everywhere. Skeletons give a sense of what's loading and feel faster.

**Where:**
- Matches page, Profile page, Pipeline page, all list views

**How:**
Create shared `<Skeleton />` component. Replace `<Spinner />` usages with appropriate skeletons.

**Effort:** M

**Depends on:** None

---

### P3.6 -- Clean up dead bearer token code

**What:** Remove 23 obsolete `Authorization: Bearer ${token}` header passes in frontend files.

**Why:** After the April 10 security fix, `apiClient` strips these headers anyway. Dead code is misleading.

**Where:** 13 frontend files, 23 occurrences (listed in earlier analysis)

**How:** Remove the headers from each call site. Let `apiClient` handle auth via cookies.

**Effort:** S

**Depends on:** None

---

### P3.7 -- Add Next.js middleware.ts for auth

**What:** Add server-side auth middleware instead of client-side layout guards.

**Why:** Currently protected pages render briefly before client-side auth check redirects. Flash of unauthorized content.

**Where:**
- New file: `frontend/middleware.ts`

**How:**
```typescript
import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

export function middleware(request: NextRequest) {
  const sessionToken = request.cookies.get('session_token');

  if (request.nextUrl.pathname.startsWith('/app') && !sessionToken) {
    return NextResponse.redirect(new URL('/auth/login', request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ['/app/:path*', '/admin/:path*'],
};
```

**Effort:** S

**Depends on:** None

---

### P3.8 -- Replace generic error messages

**What:** Replace "Something went wrong" and "An unexpected error occurred" with specific, actionable messages.

**Why:** Users get no information about what failed. Makes debugging impossible.

**Where:**
- `frontend/components/chat/ChatInterface.tsx` line 369
- `frontend/components/settings/DiscoverModal.tsx` line 250
- `frontend/app/error.tsx`
- `frontend/app/global-error.tsx`
- `frontend/hooks/useAuth.ts` catch blocks

**How:**
Pass through `ApiError.message` from backend. Add error context (what operation failed). Use toast with retry button.

**Effort:** M

**Depends on:** None

---

## Tier 4: Documentation Fixes

### P4.1 -- Reconcile ARCHITECTURE.md with reality

**What:** Update the architecture doc to reflect what the code actually does.

**Changes needed:**
1. Remove "Production-Ready" from header (line 3) or qualify it
2. Update "FULL COMPLETENESS" field list to include `resume_skills` (line 68-71)
3. Correct "10K+ synonyms" to actual count (~3K) (line 567)
4. Update §12 Voice Agent System to reflect new modular structure (3 tools, 9 files)
5. Clarify §8.5 A-J pipeline as conceptual; §3.4 3-strategy cascade as actual execution
6. Document that post-voice tasks (persona, LMR) run via backend trigger, not in voice worker

**Where:** `docs/System/ARCHITECTURE.md`

**Effort:** M

**Depends on:** P0.1, P0.2

---

### P4.2 -- Reconcile USER_FLOW.md with reality

**What:** Update the user flow doc to match implementation.

**Changes needed:**
1. Clarify post-voicebot destination (pick /app/matches and update line 676)
2. Remove "gate bypassed" language or add "gate populated" clarification (lines 121-125)
3. Update Journey A diagram to reflect actual flow (gate enforced, redirects to profile if incomplete)
4. Fix "27 fields" framing -- distinguish gate vs soft completeness vs optional
5. Update auth section (line 258) to reflect full-page auth (not modals)

**Where:** `docs/System/USER_FLOW.md`

**Effort:** M

**Depends on:** P0.2

---

### P4.3 -- Write a field schema document

**What:** One document that lists every profile field, its canonical name, whether it's required/optional, what layer populates it, and any DB name translation.

**Where:** New file: `docs/System/PROFILE_SCHEMA.md`

**Effort:** M

**Depends on:** P2.1 (should share the same contract)

---

## Recommended Execution Order

### Sprint 1 (1-2 weeks) -- Make the Product Work As Documented

1. **P0.1** Align `resume_skills` as required (S)
2. **P0.2** Fix Journey A -- pick doc update or bypass (S)
3. **P0.3** Fix voice save → frontend read race (S)
4. **P0.4** Persist session summaries (M)
5. **P1.4** Wire cost tracker (M)
6. **P1.5** Sync user_assessments schema (S)

Outcome: Journey A works reliably. RETURNING mode activates. Cost tracking operational.

### Sprint 2 (2 weeks) -- Security & Integrity

7. **P1.1** Add SSE endpoint auth (S)
8. **P1.2** Validate LiveKit identity (M)
9. **P1.3** Remove print shadowing (S)
10. **P2.1** Shared profile schema contract (M)
11. **P2.2** Ontology normalisation in voice agent (M)

Outcome: Security holes closed. Single source of truth for fields. Data quality consistent.

### Sprint 3 (2 weeks) -- Frontend Tech Debt

12. **P2.3** Consolidate profile states (L)
13. **P2.4** Fix useChat state management (M)
14. **P3.3** Extract company save logic (S)
15. **P3.6** Dead bearer token cleanup (S)
16. **P3.7** Next.js middleware.ts (S)
17. **P3.8** Replace generic error messages (M)

Outcome: Frontend maintainable again. No profile state divergence. Auth flow cleaner.

### Sprint 4 (2 weeks) -- UX Polish & Remaining Tech Debt

18. **P3.1** Split ProfileModal (L)
19. **P3.2** Split Sidebar (M)
20. **P3.4** Page transition animations (M)
21. **P3.5** Skeleton loading screens (M)
22. **P2.5** Distributed rate limiting (M)

### Sprint 5 (1 week) -- Documentation Reconciliation

23. **P4.1** Update ARCHITECTURE.md (M)
24. **P4.2** Update USER_FLOW.md (M)
25. **P4.3** Write PROFILE_SCHEMA.md (M)

### Deferred / As-Needed

- **P2.6** Fix circular imports properly (L) -- only when team has bandwidth

---

## Quick Reference: What Fixes What

| User-visible issue | Fix |
|--------------------|-----|
| Voice session ends with "profile incomplete" | P0.1 + P0.3 |
| Agent never recognises returning users | P0.4 |
| Auth failures during voice onboarding | P0.3 |
| Page flickers before redirect | P3.7 |
| "Something went wrong" with no info | P3.8 |
| Navigation feels jarring | P3.4 |
| Loading spinners everywhere | P3.5 |
| Sidebar shows old profile data | P2.3 |
| Voice costs not visible | P1.4 |

| Operational issue | Fix |
|-------------------|-----|
| Can't debug auth issues in production | P1.3 |
| Rate limiting bypass across workers | P2.5 |
| SSE endpoint leaks data | P1.1 |
| Voice agent could save to wrong user | P1.2 |
| Search returns poor results from voice-saved data | P2.2 |

| Code maintenance issue | Fix |
|------------------------|-----|
| ProfileModal hard to modify | P3.1 |
| Adding fields requires 3+ places | P2.1 + P4.3 |
| Sidebar changes break unrelated features | P3.2 |
| useChat.ts bugs from state leaks | P2.4 |
| Circular import band-aid | P2.6 |

---

## Estimated Total Effort

- **Sprint 1:** ~5 days
- **Sprint 2:** ~8 days
- **Sprint 3:** ~10 days
- **Sprint 4:** ~14 days
- **Sprint 5:** ~4 days

**Total: approximately 6-7 weeks** of engineering work to address all identified issues.

**Minimum viable path** (just P0 + P1): approximately 2-3 weeks. This closes the critical bugs and security gaps without doing the bigger refactoring work.
