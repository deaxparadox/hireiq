# Documentation Drift Report

**Date:** 2026-04-11
**Documents Audited:**
- `docs/System/ARCHITECTURE.md` (v8.3, dated 2026-04-09)
- `docs/System/USER_FLOW.md` (v8.0, dated 2026-04-09)
- `docs/System/SEARCH_PIPELINE_EXPLAINED.md`

**Purpose:** This report identifies where the provided documentation contradicts itself, where it contradicts the current implementation, and where two documents disagree with each other. Every claim in this report cites a specific file and line number so it can be independently verified.

---

## Executive Summary

The documentation contains significant drift across three areas:

1. **Internal contradictions** -- the same document makes contradictory claims in different sections
2. **Cross-document contradictions** -- ARCHITECTURE.md and USER_FLOW.md say different things
3. **Implementation drift** -- the code has diverged from both documents

The root cause appears to be that the documents were written at different points, partially updated, and never re-reconciled. Neither document can be relied upon as a single source of truth today.

The system still functions because the happy path happens to align, but any edge case (a voice session that misses a field, a race condition between voice save and frontend read, a CV parse that misses skills) exposes the inconsistencies.

---

## 1. Internal Contradictions Within ARCHITECTURE.md

### 1.1 "Matches Gate" vs "Full Completeness" definitions are incompatible

**Location:** ARCHITECTURE.md lines 64-71

**Claim 1 (line 64):**
> MINIMUM FOR MATCHES: `target_role` + `resume_skills` (both non-empty)

**Claim 2 (lines 68-71):**
> FULL COMPLETENESS: 9 fields (resume_full_name, resume_email, target_role, target_industry, target_location, current_role, availability_to_start, visa_sponsorship_required, working_language_pref)

**The problem:** `resume_skills` is required to enter matches but is not in the 9-field "full completeness" list. A user can have a profile that the document itself defines as "fully complete" and still be blocked from matches. This is logically impossible -- a profile cannot be fully complete while missing a required field.

**Impact:** Developers implementing profile completion UI cannot tell which definition to use. The sidebar completion percentage, the matches gate, and any "complete your profile" prompts will all diverge.

---

### 1.2 "A-J pipeline" and "3-strategy cascade" describe the same system differently

**Location:** ARCHITECTURE.md sections 2.5.3 and 8.5 vs 3.4

**Claim 1 (line 61, 419-434):**
> Unified Search Pipeline (Blocks A–J)
> A. Normalize
> B. Profile Fallback Merge
> C. Expand (ontology synonyms)
> D. Retrieve (3 SQL strategies)
> E. Post-Process
> F. Graph Ranking (P→I walks)
> G. Blacklist
> H. Tiering + 8-component Scoring
> I. Filter (hard + soft)
> J. Limit + Return

**Claim 2 (lines 518-537):**
> Search Cascade (3 SQL Strategies)
> Strategy 1: text_search (weight 1.0, 5s timeout)
> Strategy 2: exact_match (weight 0.9, 5s timeout)
> Strategy 3: fuzzy_match (weight 0.7, 7s timeout)

**The problem:** The same section describes a 10-block pipeline and a 3-strategy cascade without clarifying that blocks A-J are a conceptual model and the actual execution is the 3-strategy cascade nested inside block D. A developer reading §8.5 expects 10 ordered steps. A developer reading §3.4 expects 3 strategies. The relationship isn't documented.

---

### 1.3 "Production-Ready" claim contradicts later admissions

**Location:** ARCHITECTURE.md line 3 vs §16

**Claim 1 (line 3):**
> Status: Production-Ready

**Claim 2 (§16 Architecture Evolution, M2a/M2b Roadmap):**
> [M2a/M2b lists features still pending including employer-side, production readiness items, and security hardening]

**The problem:** The document's own roadmap section lists items required for production that aren't complete. "Production-Ready" should either be removed from the header or the roadmap items should be reframed as post-launch improvements.

---

### 1.4 "10K+ synonyms" claim doesn't match the actual data

**Location:** ARCHITECTURE.md line 567 and multiple other references

**Claim:**
> TOTAL SYNONYM LOOKUPS: 10,313

**Reality (from inspecting the JSON files):**
- `ontologies/` directory: 252KB total across 13 files
- After recursive flattening: approximately 3,000 entries
- The "10,313" number appears to be a lookup map size including cross-domain mappings counted multiple times

**Impact:** Marketing statement in a technical document. The system is still useful, but a developer expecting to find 10,313 distinct synonyms will be disappointed.

---

## 2. Internal Contradictions Within USER_FLOW.md

### 2.1 Post-voicebot destination: `/app/chat` vs `/app/matches`

**Location:** USER_FLOW.md lines 42 vs 676

**Claim 1 (line 42, Journey A diagram):**
> /app/matches ◄── GO STRAIGHT TO MATCHES
>                  Do NOT show profile form after CV + voicebot.

**Claim 2 (line 676, Voice Onboarding section):**
> Voice conversation (AkiraOnboarding + AudioVisualizer)
>   └── Voice agent extracts profile fields
>        ↓
>   Profile fields saved to Supabase (user_profiles)
>        ↓
>   User redirected to /app/chat with populated profile

**The problem:** The two sections disagree on where the user goes after the voice session. One says matches, one says chat. The frontend code does neither reliably -- it calls `getPostVoiceRoute()` which can send the user to `/app/matches` OR `/app/profile?incomplete=true` depending on whether gate fields are populated.

---

### 2.2 Journey A: "gate bypassed" vs "gate populated"

**Location:** USER_FLOW.md lines 121-125 vs line 107

**Claim 1 (lines 121-125, "The Gate" box):**
> Journey A bypasses this gate: after the voicebot finishes, the user goes straight to /app/matches regardless of field state.

**Claim 2 (line 107, Journey Matrix):**
> Journey A Required Before Matches: CV upload (mandatory) + voicebot

**The problem:** "Bypassing a gate" and "requiring CV + voicebot" describe two different mechanisms. If the gate is bypassed, CV/voicebot are not required for access. If CV/voicebot are required, they're part of the gate, not a bypass.

The document confuses "the user is routed around the gate check" with "the gate check always passes because prior steps populated the fields." These are different guarantees with different failure modes.

---

### 2.3 Profile described as "27 fields" but gate requires only 2

**Location:** USER_FLOW.md lines 155, 281 vs 753-755

**Claim 1 (line 155):**
> Profile --→ /app/profile Profile editor (27 fields)

**Claim 2 (line 281):**
> 27 Fields Across Categories

**Claim 3 (line 755):**
> These two fields are the hard gate for Matches. Anything else missing is soft.

**The problem:** The profile is framed as a 27-field structure, but 25 of those fields are soft. A developer reading "27 fields" assumes equal weight. A user seeing a "1/27 fields filled" progress bar would assume they need all 27. The document doesn't clearly distinguish between hard gate fields, soft completeness fields, and entirely optional fields.

---

## 3. Contradictions Between ARCHITECTURE.md and USER_FLOW.md

### 3.1 Different "required" field sets

**ARCHITECTURE.md line 68-71:**
> FULL COMPLETENESS: 9 fields: resume_full_name, resume_email, target_role, target_industry, target_location, current_role, availability_to_start, visa_sponsorship_required, working_language_pref

**USER_FLOW.md line 281-288:**
> 27 Fields Across Categories
> Essential (8): Target role, industry, location, company type, salary, availability, visa, language
> Priorities (6): 1-5 scale ratings
> Resume (7): Name, email, education, work experience, skills, certifications
> Power Skills (4): Communication, teamwork, adaptability, personality

**The problem:** Two different breakdowns of the profile fields. ARCHITECTURE.md's 9 "essential" fields partially overlap with USER_FLOW.md's 8 "essential" fields but each has items the other doesn't. `company_type` appears in USER_FLOW's essential list but not ARCHITECTURE's. `resume_full_name`, `resume_email`, and `current_role` appear in ARCHITECTURE's essential list but are categorized differently in USER_FLOW (Resume category).

---

### 3.2 `resume_skills` presence in required fields

**ARCHITECTURE.md** treats `resume_skills` as:
- **Required for matches gate** (line 64)
- **NOT in the 9-field "full completeness" list** (lines 68-71)

**USER_FLOW.md** treats `resume_skills` as:
- **Required for matches gate** (line 58, 78, 117-118)
- **Part of the Resume category** (line 285)
- **A gate field** in the Gate Fields section (line 753)

**The problem:** ARCHITECTURE.md is inconsistent with itself on whether `resume_skills` is in the completeness definition. USER_FLOW.md is more consistent but doesn't align with ARCHITECTURE.md's 9-field list. A developer cross-referencing these documents will see `resume_skills` as required in one place, absent in another, and categorised differently across both.

---

### 3.3 Voice agent description

**ARCHITECTURE.md §12 (lines 1919+):**
Describes a voice agent with specific tools (`insert_user_information`, `update_profile_fields`) and inline prompt constants.

**USER_FLOW.md line 279:**
> Voice (optional): Talk to Akira (LiveKit voice agent) for conversational profile building

**The problem:** The two documents describe the voice agent at different levels of detail, and neither matches the current implementation (which now has 3 tools: `get_profile_status`, `save_profile_fields`, `get_platform_info`).

Additionally, ARCHITECTURE.md §12 describes persona generation and LMR as post-voice tasks running inside the voice agent. The code actually defers these to the main backend because they require heavy dependencies (ontology cache, knowledge graph) that take 10+ seconds to load.

---

## 4. Documentation vs Implementation Drift

### 4.1 The gate bypass that doesn't exist

**Documented (USER_FLOW.md line 121-125, ARCHITECTURE.md line 64-67):**
> Journey A bypasses this gate: after the voicebot finishes, the user goes straight to /app/matches regardless of field state. CV parse + voicebot are assumed to have populated both gate fields.

**Implemented (`frontend/lib/profileJourney.ts` lines 49-51):**
```typescript
export function getPostVoiceRoute(profile: ProfileLike): string {
  return canProceedToMatches(profile) ? '/app/matches' : '/app/profile?incomplete=true';
}
```

**Reality:** The gate is enforced for all journeys including Journey A. If the voice session ends without `target_role` AND `resume_skills` populated, the user is routed to `/app/profile?incomplete=true`, not `/app/matches`.

The code is arguably safer behavior than the documented bypass. But the documentation promises one thing and the code delivers another.

---

### 4.2 Voice agent's REQUIRED fields don't align with the gate

**Documented gate (both docs):**
> target_role + resume_skills

**Voice agent REQUIRED_FIELDS (`backend/agents/conversation_state.py` lines 35-44):**
```python
REQUIRED_FIELDS = [
    "resume_full_name", "resume_email", "current_role", "target_role",
    "target_industry", "target_location", "remote_preference", "deal_breakers",
]
```

**Voice agent OPTIONAL_FIELDS (lines 46-55):**
> resume_skills is here

**The problem:** The voice agent considers `resume_skills` optional. But the gate requires it. If the voice agent marks the profile "complete" based on its 8 REQUIRED_FIELDS, and `resume_skills` wasn't populated by CV parse, the user is still blocked from matches.

---

### 4.3 "Production-Ready" while multiple security/reliability gaps exist

**Documented (ARCHITECTURE.md line 3):**
> Status: Production-Ready

**Implemented (code inspection):**
- `/chat/progress/{session_id}` SSE endpoint has no authentication -- anyone can subscribe to any session
- `db_auth.py` disables all `print()` output globally, making the critical auth module impossible to debug
- Rate limiting is in-memory per-process, doesn't work across multiple workers
- Startup force-reloads 5 modules to paper over circular imports
- No request ID correlation across middleware layers
- JWT auth has no token revocation mechanism (logout doesn't invalidate tokens)

---

### 4.4 Post-voice persona and LMR generation

**Documented (ARCHITECTURE.md §12):**
Persona summary and Labor Market Research are listed as post-voice tasks running inside the voice agent worker.

**Implemented (`backend/agents/voice_agent.py` lines 233-236):**
```python
# NOTE: post_voice_tasks (persona, LMR) intentionally NOT run here.
# They import core.llm -> ontology_cache -> knowledge_graph (10+ sec, 800MB).
# Those tasks will run when the user next accesses their profile via the main backend.
```

**Reality:** These tasks do not run in the voice worker. The code comment says they'll run on next profile access via the main backend, but there's no documented mechanism for how that trigger works. Users may see empty persona data until some later action triggers generation.

---

### 4.5 Session summaries and RETURNING mode

**Documented:**
Returning users see context from prior voice sessions. ARCHITECTURE.md describes this as a feature. USER_FLOW.md describes Journey B and C which depend on prior sessions.

**Implemented:**
- `backend/agents/voice_agent.py` generates a session summary via OpenAI after each session
- The summary is written to the log files only (`.jsonl` + `.log`)
- It is NOT persisted to any database table or memory store
- `backend/agents/conversation_state.py` loads session summaries via `LongTermMemory` but the voice agent never writes to this store
- Result: every user is classified as NEW or CV_PREFILL regardless of prior sessions; RETURNING mode never activates

---

### 4.6 Ontology size: "10K+ synonyms" claim

**Documented (ARCHITECTURE.md line 567):**
> TOTAL SYNONYM LOOKUPS: 10,313

**Implemented (inspection of `ontologies/` directory):**
- Total: 252KB across 13 JSON files
- After flattening: approximately 3,000 entries
- The 10,313 figure appears to count cross-domain mappings multiple times (e.g., an industry may appear in profession_to_industries.json, industry_to_professions.json, and education_to_industries.json)

---

## 5. Summary Matrix

| # | Issue | ARCHITECTURE.md | USER_FLOW.md | Implementation | Severity |
|---|-------|-----------------|--------------|----------------|----------|
| 1.1 | Matches gate vs Full completeness | `resume_skills` missing from 9-field list | Consistent with gate | Gate enforced | HIGH |
| 1.2 | A-J pipeline vs 3-strategy cascade | Both present, relationship unclear | Not covered | 3 strategies in 1 block | LOW |
| 1.3 | "Production-Ready" claim | Line 3 | Not applicable | Multiple gaps | MEDIUM |
| 1.4 | 10K+ synonyms claim | Line 567 | Not applicable | ~3K entries | LOW |
| 2.1 | Post-voicebot destination | Not specified | /app/chat vs /app/matches | Neither, depends on gate | HIGH |
| 2.2 | Journey A bypass vs populated | Both phrasings used | Both phrasings used | Gate enforced | HIGH |
| 2.3 | 27 fields framing | Not specified | Misleading | 2 gate + 7 soft + 18 optional | MEDIUM |
| 3.1 | 9-field vs 27-field breakdowns | 9 essential | 27 across 4 categories | Each layer has own set | HIGH |
| 3.2 | `resume_skills` required | Inconsistent within | Consistent (required) | Optional in voice, required in gate | HIGH |
| 3.3 | Voice agent description | Old tools listed | Vague | 3 new tools | MEDIUM |
| 4.1 | Gate bypass for Journey A | Documented | Documented | Not implemented | HIGH |
| 4.2 | Voice REQUIRED vs gate | 9-field list | Gate = 2 fields | 8-field REQUIRED, gate not in it | CRITICAL |
| 4.3 | Production-ready vs gaps | Documented | Not applicable | Multiple security gaps | MEDIUM |
| 4.4 | Post-voice tasks | Run in voice agent | Not specified | Deferred to main backend | MEDIUM |
| 4.5 | RETURNING mode | Documented | Documented | Never activates | HIGH |
| 4.6 | Ontology size | 10K+ | Not specified | ~3K | LOW |

---

## 6. The Field Contract Problem

The single most important consequence of this drift is that **no document establishes a canonical field contract**.

The documents define at least three different field sets:

**ARCHITECTURE.md's "Full Completeness" (9 fields):**
resume_full_name, resume_email, target_role, target_industry, target_location, current_role, availability_to_start, visa_sponsorship_required, working_language_pref

**USER_FLOW.md's "Essential" category (8 fields):**
target_role, target_industry, target_location, target_company_type, salary, availability, visa, language

**Voice agent's REQUIRED_FIELDS (8 fields):**
resume_full_name, resume_email, current_role, target_role, target_industry, target_location, remote_preference, deal_breakers

**Matches gate (2 fields):**
target_role, resume_skills

None of these four lists are identical. Four separate answers to "which fields must be present for a valid profile?"

The code has inherited this confusion:
- Frontend gate: 2 fields
- Backend `/user/profile-completeness` endpoint: 2 fields
- Voice agent REQUIRED_FIELDS: 8 fields
- Database `calculate_profile_completeness()` function: 20 fields

None agree with the documentation, and the documentation doesn't agree with itself.

---

## 7. Recommended Actions

### For the documentation
1. Reconcile ARCHITECTURE.md's "Full Completeness" list with USER_FLOW.md's field categories
2. Clarify the status of `resume_skills` (is it required or not?)
3. Remove "Production-Ready" from the header or reframe the roadmap items as pre-launch requirements
4. Pick one destination for post-voicebot (matches OR chat) and update both documents
5. Clarify "gate bypass" vs "gate populated" -- they are different mechanisms
6. Update §12 voice agent description to match current implementation
7. Correct the "10K+ synonyms" figure to the actual flattened entry count

### For the implementation
1. Align the voice agent's REQUIRED_FIELDS with the matches gate (add `resume_skills`)
2. Implement either the documented gate bypass for Journey A or document that the gate is enforced
3. Persist session summaries so RETURNING mode actually activates
4. Wire post-voice tasks (persona, LMR) to a trigger mechanism from the main backend
5. Add auth to the SSE progress endpoint

### For future maintenance
1. Define a single `ProfileSchema` (e.g., a shared Python module or a design document) that all three layers reference
2. Add documentation tests that verify claims against code (e.g., check that `resume_skills` is in REQUIRED_FIELDS if the docs say it's required)
3. Version the documents and require reconciliation reviews when implementation changes

---

## 8. The Three User Journeys -- Documentation vs Implementation

This section traces each of the three user journeys documented in USER_FLOW.md step by step and compares them to the actual code behaviour.

---

### Journey A: New User (Landing → Signup → CV → Voicebot → Matches)

#### What USER_FLOW.md says (lines 17-44)
```
Landing → click [Personalize]
  → Sign up modal (email + password)
  → Confirm email (Supabase verification)
  → CV UPLOAD (MANDATORY, no skip button)
  → VOICEBOT (Akira, CV_PREFILL mode / Path B)
  → /app/matches (GO STRAIGHT TO MATCHES -- Do NOT show profile form)
```

#### What the code actually does

| Step | Doc Says | Code Does | Status |
|------|----------|-----------|--------|
| Click [Personalize] | Opens SignupModal overlay | Navigates to `/auth/signup` page | **DIVERGE** -- separate page, not modal |
| Signup form | Email + password | Email + password at `/auth/signup` | CORRECT (different location) |
| Email confirmation | Supabase verification | Supabase verification | CORRECT |
| Post-signup routing | → `/app/onboarding` | Goes through `/app` router → `getAppEntryRoute()` → `/app/onboarding` if no profile | CORRECT |
| CV upload step | Mandatory, no skip | Button disabled until upload succeeds | CORRECT |
| CV parse | Gemini parses to user_profiles (resume_*) | POST `/user/upload-resume` → Gemini → auto-save via `/user/apply-resume-merge` | CORRECT |
| Voicebot mode | CV_PREFILL (Path B) | `determine_session_mode()` returns CV_PREFILL when resume data exists but no prior sessions | CORRECT |
| Voicebot fields collected | target_role, salary, preferences (mentioned vaguely) | 8 REQUIRED_FIELDS that do NOT include resume_skills | **MISMATCH** |
| Post-voicebot destination | `/app/matches` (GATE BYPASSED) | `getPostVoiceRoute()` enforces gate → `/app/matches` OR `/app/profile?incomplete=true` | **CRITICAL BUG** |
| Profile form after onboarding | "Do NOT show profile form. All data already collected." | Profile form SHOWN if gate fails | **CRITICAL BUG** |

#### Critical failure mode

If the CV parse misses `resume_skills` (e.g., the CV has unconventional formatting or Gemini extraction fails on skill detection), the voice agent will not collect `resume_skills` either (it's in OPTIONAL_FIELDS, line 46-55 of `conversation_state.py`). The session ends "successfully" from the voice agent's perspective. Then:

1. Frontend calls `GET /user/profile`
2. `getPostVoiceRoute(profile)` checks `canProceedToMatches(profile)`
3. `profile.target_role` exists (voice agent collected it)
4. `profile.resume_skills` is empty (neither CV nor voice populated it)
5. User redirected to `/app/profile?incomplete=true`

The documented "go straight to matches" never happens. The user gets the profile form with RED fields, exactly like Journey C.

#### Severity
**CRITICAL.** Journey A is the new-user flow. This is the first experience. A user who completes the full onboarding (signup, email confirm, CV upload, 5-minute voice session) expects to land on matches. Instead they land on a "your profile is incomplete" page. This is confusing and contradicts the marketing promise of a voice-first onboarding experience.

---

### Journey B: Returning Complete User (Landing → Login → Matches)

#### What USER_FLOW.md says (lines 48-64)
```
Landing → click [Personalize]
  → Login modal (email + password)
  → Gate check:
      target_role present? YES
      resume_skills present? YES
  → /app/matches (no profile screen, no voicebot)
```

#### What the code actually does

| Step | Doc Says | Code Does | Status |
|------|----------|-----------|--------|
| Click [Personalize] | Opens LoginModal overlay | Navigates to `/auth/login` page | DIVERGE (minor) |
| Login form | Email + password | Full form at `/auth/login` | CORRECT |
| Post-login routing | → `/app` → gate check | Through `/app/page.tsx` → `getAppEntryRoute()` | CORRECT |
| Gate check | target_role + resume_skills present | `canProceedToMatches()` checks exactly these two | CORRECT |
| Destination if gate passes | `/app/matches` | `/app/matches` | CORRECT |
| Profile screen | Not shown | Not shown | CORRECT |
| Voicebot | Not triggered | Not triggered | CORRECT |

#### Double-gating verified

The matches page has its own gate check at `/frontend/app/app/matches/page.tsx` line 27-41:
```typescript
const data = await apiClient('/user/profile-completeness', ...);
if (!data.can_proceed_to_matches) {
  router.replace('/app/profile?incomplete=true');
}
```

This means even if the routing logic misses, the page itself enforces the gate. Good defensive coding.

#### Severity
**WORKING CORRECTLY.** Journey B is solid. Only cosmetic difference: login is a full page instead of a modal overlay.

---

### Journey C: Returning Incomplete User (Landing → Login → Profile → Matches)

#### What USER_FLOW.md says (lines 66-100)
```
Landing → click [Personalize]
  → Login modal (email + password)
  → Gate check:
      target_role present? AND resume_skills present?
      NO -- one or both missing
  → /app/profile?incomplete=true
      Show profile form
      Highlight missing fields in RED:
        target_role (Goal tab) -- if missing
        resume_skills (Resume tab) -- if missing
      Do NOT launch voicebot
  → User fills red fields and saves
  → /app/matches

NOTE: This user already uploaded CV + spoke to Akira previously.
The data was lost because Akira didn't capture correctly, CV parsing
missed skills, or the user manually deleted the fields.
```

#### What the code actually does

| Step | Doc Says | Code Does | Status |
|------|----------|-----------|--------|
| Click [Personalize] | Opens LoginModal | Navigates to `/auth/login` | DIVERGE (minor) |
| Login | Email + password | Full form | CORRECT |
| Gate check fails | target_role OR resume_skills missing | `canProceedToMatches()` returns false | CORRECT |
| Redirect | `/app/profile?incomplete=true` | `/app/profile?incomplete=true` | CORRECT |
| Query param read | `?incomplete=true` triggers form mode | Line 20: `const isIncompleteParam = searchParams.get('incomplete') === 'true'` | CORRECT |
| RED field highlighting | Missing fields in RED | Passes `highlightRequired={isIncomplete}` to ProfileModal | CORRECT (logic present) |
| Voicebot | Do NOT launch | `startWithVoice={!isIncomplete}` = false | CORRECT |
| After save and complete | → `/app/matches` | ProfileModal calls `canProfileProceedToMatches()`, then `router.push('/app/matches')` | CORRECT |

#### Interesting observation

The doc explicitly acknowledges that Journey C exists because of data loss in Journey A: "The data was lost because Akira didn't capture correctly, CV parsing missed skills, or the user manually deleted the fields."

This is an admission that Journey A is unreliable. Rather than fixing Journey A, Journey C exists as a recovery path. The client should know that the system has a documented failure mode it's designed around.

#### Severity
**WORKING CORRECTLY.** Journey C is the best-implemented journey in the system. But its existence is a symptom -- the system needs a recovery path because Journey A doesn't reliably populate the gate fields.

---

### Comparative Severity Across Journeys

| Journey | Status | Impact on User |
|---------|--------|----------------|
| **A (New User)** | **BROKEN on edge cases** | First-time user may complete full onboarding and still hit "incomplete profile" page. Confusing. |
| **B (Returning Complete)** | Working correctly | Returning users with complete profiles go straight to matches as expected. |
| **C (Returning Incomplete)** | Working correctly (but its existence indicates Journey A fragility) | Users with missing data are properly routed to fix it. |

---

### Root Cause of Journey A Failure

The Journey A failure traces to a single misalignment:

1. The **gate** requires `target_role` AND `resume_skills` (2 fields)
2. The **voice agent** requires 8 fields that DO NOT include `resume_skills`
3. The **CV parser** may or may not populate `resume_skills` depending on CV formatting

If step 3 fails silently, step 2 won't catch it (not in REQUIRED_FIELDS), and step 1 will block the user.

The fix is simple: **move `resume_skills` from OPTIONAL_FIELDS to REQUIRED_FIELDS in `backend/agents/conversation_state.py`**. The voice agent will then ensure skills are collected (either already present from CV, or asked during voice session) before marking the profile "complete".

---

### Additional Journey Observations

#### The landing page UX divergence (applies to all journeys)

**Docs say:** Login and Signup open as modals overlaid on the landing page.
**Code does:** Login and Signup are separate full pages at `/auth/login` and `/auth/signup`.

This is mentioned in USER_FLOW.md line 258:
> Landing page shows auth modals as overlays (not separate page navigation)

But the actual implementation uses full pages. This affects the "feel" of the product -- modal overlays are typical for modern SaaS, full pages feel older. The current implementation is functional but less polished than documented.

#### The "27 fields" profile expectation (applies to Journeys A and C)

**Docs say:** Profile has 27 fields across 4 categories.
**Code does:** ProfileModal has 20 fields. Voice agent collects 16.

Users seeing "1/27 fields filled" in the completion badge will think they have 26 fields to go. The actual number of collectable fields is lower. This isn't a bug but it's misleading.

#### The post-onboarding loop (applies to all journeys after first entry)

**Docs describe** (USER_FLOW.md lines 1767+) a post-onboarding loop where users browse matches → save companies → find contacts → send outreach → track activities. This loop exists and works.

**But** the docs don't specify how users re-enter the voice agent post-onboarding. The `AkiraFloatingVoiceButton` appears on certain authenticated pages but not others, and the criteria aren't documented. Users may not know they can have additional voice sessions.

---

## 9. Closing Note

This report does not assess blame. Documentation drift is a universal problem in fast-moving products -- specs are written early, implementation evolves, docs partially catch up, and eventually the two diverge without anyone noticing.

What matters now is choosing which version is correct (the docs or the code) and aligning the other. For production readiness, the path of least risk is usually: accept what the code does, update the docs to match, then plan intentional changes rather than discovering them as bugs.

The issues listed here are fixable. The system works despite the drift because the happy path aligns. But for a client relying on these documents as the specification of the system they've paid for, this level of drift is a material concern that should be addressed before the next sprint of work begins on top of it.

### Priority Recommendations

Before the next sprint of work:

1. **Fix Journey A** by either implementing the documented gate bypass OR moving `resume_skills` to REQUIRED_FIELDS in the voice agent. Pick one and ship it.
2. **Pick a post-voicebot destination** (matches OR chat) and update both documents to match.
3. **Reconcile the field definitions** -- one canonical list, referenced by all documents and all code.
4. **Remove or qualify the "Production-Ready" claim** in ARCHITECTURE.md header.
5. **Document the Journey A failure mode** if it's intentional, or fix it if it isn't.
