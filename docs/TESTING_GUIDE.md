# Testing Guide -- Voice Agent + Cross-Layer Fixes

**Date:** 2026-04-12
**Branch:** `fix/voice-chatbot`
**Covers:** All P0, P1, P2, and P3 fixes shipped this session

---

## Pre-test Setup

### 1. Apply the 3 migrations on Supabase first

Open the Supabase SQL editor and run these in order. Some fixes can't fully validate without them:

```
backend/migrations/20260412_create_voice_session_summaries.sql
backend/migrations/20260412_add_assessment_confidence_evidence.sql
backend/database/020_add_voice_session_columns.sql
```

### 2. Start everything

```bash
# Backend
cd backend && source ../venv/career-advisor/bin/activate
python main.py

# Frontend (separate terminal)
cd frontend && npm run dev

# Voice agent (separate terminal)
cd backend && python agents/voice_agent.py dev
```

---

## Test 1: Voice Agent -- Full New User Flow

**Covers:** P0.1, P0.2, P0.3, P0.4, P1.4, P2.2

### Setup
Create a brand-new account in the frontend (use an email you haven't used before).

### Steps
1. Sign up → confirm email → land on `/app/onboarding`
2. Upload a CV (PDF or DOCX, < 5MB)
3. Click "Continue to Akira" → start voice call
4. Have a normal conversation. Akira should ask about target role, industry, location, deal-breakers, **and skills if your CV didn't have them**

### What to watch in the voice agent terminal

```
VOICE [voice-...] session_start user_id=<uuid> participant_found=True   # P1.2 UUID validated
VOICE [voice-...] profile_loaded mode=CV_PREFILL fields_present=N fields_missing_required=M
VOICE [voice-...] tool_called tool=save_profile_fields fields=['target_role'] result=success
VOICE [voice-...] tool_called tool=save_profile_fields fields=['resume_skills'] result=success   # P0.1 working
VOICE [voice-...] cost_persisted cost_usd=X tokens_in=N tokens_out=N audio_sec=N    # P1.4 working
VOICE_COST: persisted 1 row(s) for session=...   # P1.4 + migration 020 working
VOICE [voice-...] session_summary_persisted table=voice_session_summaries   # P0.4 working
VOICE [voice-...] background_task_completed task=assessment   # P1.5 working
process exiting reason="room disconnected"   # Clean exit, no SIGKILL
```

### What to watch in the conversation log

`backend/logs/voice_sessions/*-conversation.log`:

- Look for `[SAVED: target_role=Software Engineer]` -- should reflect the **canonical** ontology value (e.g. "Software Developer" if you said "Java Developer" -- that's P2.2)
- Look for `[SAVED: resume_skills=...]` -- should appear if CV parse missed skills

### What to watch in the frontend

After voice ends, you should land on `/app/matches` (P0.3 race condition fix -- the retry loop handles the async save delay).

**NOT** `/app/profile?incomplete=true` -- that was the Journey A bug.

### SQL checks after the session

```sql
SELECT user_id, summary, fields_collected, created_at
FROM voice_session_summaries ORDER BY created_at DESC LIMIT 1;
-- Should show your session

SELECT thread_id, voice_cost_usd, voice_tokens_in, voice_tokens_out
FROM conversation_sessions WHERE thread_id LIKE 'voice-%' ORDER BY started_at DESC LIMIT 1;
-- voice_cost_usd should be > 0 (P1.4 + migration 020)

SELECT user_id, confidence, communication_clarity, evidence
FROM user_assessments WHERE user_id = '<your-user-id>';
-- confidence should be 'high|medium|low', evidence should be JSON (P1.5)
```

---

## Test 2: Voice Agent -- Returning User

**Covers:** P0.4

### Steps
1. Using the same account from Test 1, start a SECOND voice session
2. Watch the agent terminal

### What to watch

```
VOICE [voice-...] profile_loaded mode=RETURNING fields_present=N fields_missing_required=0
                                  ^^^^^^^^^ Should be RETURNING now
                                            (was always CV_PREFILL or NEW before)
```

The agent should greet you with: *"Welcome back, [name]! Last time we discussed [topic]..."* -- proving session summaries persisted (P0.4).

---

## Test 3: Cross-Layer Field Alignment

**Covers:** P0.1, P2.1, P2.2

### Steps
1. With a fresh account, complete voice onboarding
2. Note what role/industry you said
3. Open `/app/profile` -- check the Goal tab and Resume tab

### What to verify

- `target_role` field shows the **ontology-normalised name** (P2.2)
- `resume_skills` is populated even if you didn't mention them in voice (P0.1 -- voice agent now requires it)
- The "Profile completion" badge in the sidebar shows the same percentage as what you'd compute from required fields (P2.1 single source of truth)

### SQL check

```sql
SELECT target_role, target_industry, target_location, resume_skills, deal_breakers
FROM user_profiles WHERE user_id = '<your-user-id>';
```

All should be non-null.

---

## Test 4: SSE Endpoint Auth

**Covers:** P1.1

### Steps from your terminal

```bash
# Should return 401 (was previously 200)
curl -i http://localhost:8000/apiv1/chat/progress/voice-test-12345

# Try someone else's session_id (replace with a real-looking one)
curl -i -H "Cookie: session_token=<your-cookie>" \
  http://localhost:8000/apiv1/chat/progress/some-other-users-session
# Should return 403 (was previously 200)
```

---

## Test 5: Frontend Auth Middleware

**Covers:** P3.7

### Steps
1. **Without logging in**, paste `http://localhost:3000/app/matches` into your browser
2. Watch what happens

### Behaviour comparison

**Before P3.7:** Page would render briefly, then JavaScript would notice no session and redirect (visible flash).

**After P3.7:** Immediate redirect to `/auth/login?returnUrl=%2Fapp%2Fmatches` with NO flash.

Same test with `/admin` -- same behaviour.

---

## Test 6: Race Condition Fix

**Covers:** P0.3

Hard to deliberately trigger, but you can simulate by:

1. Throttling your network in browser DevTools (Network tab → "Slow 3G")
2. Completing a voice session
3. Watching the network panel: you should see up to 5 calls to `/user/profile` with 500ms gaps until the gate passes

In the frontend console:
```
P0.3: The voice agent saves to Supabase asynchronously...
```
(Just the comment, but the retry loop is active.)

---

## Test 7: Profile State Consolidation

**Covers:** P2.3

### Steps
1. Open `/app/profile`
2. Watch the **sidebar profile completion badge** (top-right of sidebar)
3. Edit a field (e.g. add deal-breakers if missing) and click Save
4. Watch the badge

### Behaviour comparison

**Before P2.3:** Badge stayed stale until page reload.

**After P2.3:** Badge updates immediately after save (ProfileModal calls `profileCtx.refresh()` → Sidebar's `useProfile()` re-renders).

### Same test
Complete voice onboarding → land on `/app/matches` → check the sidebar badge -- should reflect the new fields without reload.

---

## Test 8: Generic Error Messages Replaced

**Covers:** P3.8

### Save-failure test
1. Stop your backend server
2. In the frontend, try to save a company from `/app/matches`
3. The toast should now say something specific like `Could not save company: Failed to fetch` (P3.8)

**Before P3.8:** Toast said `An unexpected error occurred. Please try again.`

### Auth-failure test
Try logging in with a definitely-wrong password.

**Before:** Generic "An unexpected error occurred during login"
**After:** Should pass through Supabase's actual message (e.g. "Invalid login credentials")

---

## Test 9: Bearer Token Cleanup

**Covers:** P3.6

Smoke test only -- should be invisible to users.

1. Open browser DevTools → Network tab
2. Trigger any authenticated action
3. Check that requests to `/user/profile`, `/api/companies/*`, `/admin/*`:
   - Send the `session_token` cookie ✓
   - Do **NOT** send `Authorization: Bearer ...` header ✓ (would be stripped anyway, but now not even attempted)

---

## Test 10: useChat Memory Leak Fix

**Covers:** P2.4

### Manual test for bounded buffer
1. Have a long chat conversation (>200 messages)
2. Open DevTools → Application → Session Storage
3. Look at `chat_session_state`

**After P2.4:** The `messages` array should max out at 200 entries with `truncated: true` flag.

### SSE disconnect test
1. Open DevTools → Network → filter for "EventStream"
2. Send a chat message -- should see SSE connection open
3. Navigate away from `/app/chat` to a different page
4. Connection should close immediately (was previously left dangling)

---

## What Will Tell You Something's Broken

| Symptom | Likely cause |
|---------|--------------|
| `VOICE_COST: update matched 0 rows` warning | Migration 020 not applied |
| Voice session summary fails to persist | Migration `20260412_create_voice_session_summaries` not applied |
| Background assessment fails with "could not find column" | Migration `20260412_add_assessment_confidence_evidence` not applied |
| New user lands on `/app/profile?incomplete=true` after voice | CV parse missed skills AND voice agent didn't collect them -- voice prompt may need tuning |
| Sidebar badge shows old data after save | ProfileProvider may not be wrapping the layout correctly -- check browser console |
| Voice session marked CV_PREFILL on a returning user | Session summary persistence is failing -- check `voice_session_summaries` table |

---

## Quick Sanity Checklist

Run through these in order -- if any fails, the next ones aren't worth testing:

1. Migrations applied (check Supabase columns exist)
2. Voice agent starts without errors
3. Backend starts without errors
4. Frontend builds and runs (`npm run dev` shouldn't error)
5. Can sign up + reach `/app`
6. Voice session connects and you can hear Akira
7. Voice session ends and you reach `/app/matches` (not `/app/profile?incomplete=true`)
8. Sidebar badge updates after save
9. `/apiv1/chat/progress/foo` returns 401 without auth

The most important single test is **Test 1 (full new user flow)** -- that exercises about 8 of the fixes in one go.

---

## Fix-to-Test Reference

| Fix ID | What it does | Where to verify |
|--------|-------------|-----------------|
| P0.1 | resume_skills required by voice agent | Test 1, Test 3 |
| P0.2 | Docs match code re: gate enforcement | Read docs (no live test) |
| P0.3 | Voice save → frontend read race fixed | Test 1, Test 6 |
| P0.4 | Session summaries persisted, RETURNING mode works | Test 2 |
| P1.1 | SSE endpoint requires auth | Test 4 |
| P1.2 | LiveKit identity validated as UUID | Test 1 (terminal log) |
| P1.3 | db_auth print shadowing routes to logger | Backend log shows `db_auth legacy print` at DEBUG level |
| P1.4 | Cost tracker wired and persisting | Test 1 (SQL check) |
| P1.5 | user_assessments confidence/evidence columns | Test 1 (SQL check) |
| P2.1 | Shared profile schema | Test 3 |
| P2.2 | Ontology normalisation in voice save | Test 1, Test 3 |
| P2.3 | Single profile state across frontend | Test 7 |
| P2.4 | useChat bounded buffer + EventSource cleanup | Test 10 |
| P3.3 | useCompanySave shared hook | Save a company from chat AND from /app/matches -- both work identically |
| P3.6 | Dead Bearer headers removed | Test 9 |
| P3.7 | Server-side auth middleware | Test 5 |
| P3.8 | Specific error messages | Test 8 |
