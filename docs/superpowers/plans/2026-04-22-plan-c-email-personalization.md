# Plan C: Fix Email Personalization + Sent Tracking (Stage 5)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Emails drafted via the Connect flow are personalized using the user's actual profile (target role, skills, achievements, experience — not JWT claims). Every sent email is logged in the Activities feed with contact name and company.

**Architecture:** `engage_routes.py` builds `user_context` from `current_user` JWT attributes which only carry name/email. Fix it to load the full `user_profiles` row from Supabase using the per-function import pattern (not module-level). Email draft service already receives `tone` and passes it to `get_prompt` — verify it actually changes the output. Add activity log after successful send in `EmailDraftPanel.tsx`. Before building the send tracking, first verify `POST /apiv1/emails/send` exists in the backend.

**Tech Stack:** FastAPI (Python), Next.js/React/TypeScript, Supabase

---

## File Map

| File | Change |
|---|---|
| `backend/routes/engage_routes.py` | Load full user profile from DB, not JWT claims |
| `backend/services/engage/email_draft_service.py` | Verify tone reaches prompt; add safe JSON parsing fallback |
| `frontend/components/engage/EmailDraftPanel.tsx` | Fix tone state race condition; log activity after send |

---

## Task 0: Verify the email send endpoint exists

**Before writing any activity logging code**, confirm the backend route exists that `EmailDraftPanel.tsx` calls.

- [ ] **Step 1: Find the send call in EmailDraftPanel.tsx**

Search for `emails/send` or `apiClient` + `send` in `frontend/components/engage/EmailDraftPanel.tsx`. Note the exact path it calls (e.g. `/api/emails/send`).

- [ ] **Step 2: Find the matching route in backend**

```bash
grep -r "emails/send\|email.*send" backend/routes/ --include="*.py" -l
```

Open the file found. Confirm the endpoint exists and accepts `to`, `subject`, `body`.

- [ ] **Step 3: If the endpoint does NOT exist**

Do not build activity logging yet. Note the missing endpoint and flag it — this is a prerequisite for Task 4. Continue with Tasks 1–3 which don't depend on it.

- [ ] **Step 4: If the endpoint exists**

Note the exact path and accepted request shape. Use that path in Task 4.

---

## Task 1: Load full user profile in email draft route

**File:** `backend/routes/engage_routes.py`

JWT only carries `id`, `email`, `full_name`. The email draft service gets generic output because it has no real context about the user's skills, experience, or target role.

- [ ] **Step 1: Find the user_context block**

Open `backend/routes/engage_routes.py`. In the `email-draft` endpoint, find:

```python
user_context = {
    "name": getattr(current_user, 'full_name', None),
    "current_role": getattr(current_user, 'current_role', None),
    "target_role": getattr(current_user, 'target_role', None),
    "skills": getattr(current_user, 'resume_skills', []) or [],
}
```

- [ ] **Step 2: Replace with full DB profile load**

Use the per-function import pattern (same as `tracking_routes.py` — import inside the function, not at the top of the file):

```python
@router.post("/email-draft")
async def generate_email_draft(
    request: EmailDraftRequest,
    current_user=Depends(require_auth),
):
    from utils.db_auth import db_auth_manager  # per-function import — project pattern

    user_id = str(current_user.id)

    # Load full profile — JWT only has name/email, not resume data
    try:
        profile_result = db_auth_manager.supabase.table("user_profiles") \
            .select(
                "resume_full_name, target_role, target_industry, target_company_type, "
                "resume_skills, resume_work_experience, quantified_achievements, "
                "professional_summary, career_priority, years_experience, experience_level"
            ) \
            .eq("user_id", user_id) \
            .single() \
            .execute()
        profile = profile_result.data or {}
    except Exception as e:
        logger.warning("Failed to load user profile for email draft: %s", e)
        profile = {}

    user_context = {
        "name": profile.get("resume_full_name") or getattr(current_user, 'full_name', ''),
        "target_role": profile.get("target_role") or "",
        "target_industry": profile.get("target_industry") or "",
        "target_company_type": profile.get("target_company_type") or "",
        "skills": profile.get("resume_skills") or [],
        "work_experience": profile.get("resume_work_experience") or [],
        "achievements": profile.get("quantified_achievements") or [],
        "professional_summary": profile.get("professional_summary") or "",
        "career_priority": profile.get("career_priority") or "",
        "years_experience": profile.get("years_experience") or 0,
        "experience_level": profile.get("experience_level") or "",
    }
    # ... rest of endpoint continues unchanged
```

- [ ] **Step 3: Test the endpoint**

Start backend. Call the email-draft endpoint. Compare generated email before and after — it must reference user's actual target role and skills, not "Dear Hiring Manager" boilerplate.

```bash
curl -X POST http://localhost:8024/apiv1/engage/email-draft \
  -H "Content-Type: application/json" \
  -H "Cookie: session_token=<token>" \
  -d '{
    "company_id": "test",
    "company_name": "Acme Corp",
    "contact_name": "Jane Smith",
    "contact_role": "VP Engineering",
    "job_title": "Senior Product Manager",
    "tone": "professional"
  }'
```

- [ ] **Step 4: Commit**

```bash
git add backend/routes/engage_routes.py
git commit -m "fix: load full user_profiles row for email draft context — replaces JWT-only claims"
```

---

## Task 2: Verify tone parameter changes email output

**File:** `backend/services/engage/email_draft_service.py`

The service accepts `tone` and passes it to `get_prompt`. Verify the prompt actually changes based on tone — if it doesn't, add tone instructions.

- [ ] **Step 1: Find get_prompt in email_draft_service.py**

It may be in `email_draft_service.py` itself or imported from a `prompt_templates.py` file. Locate it.

- [ ] **Step 2: Check if tone changes the prompt text**

Look for the tone value being used in the prompt string. If it's used: note it and move on.

If tone is NOT used in the prompt, add tone instructions:

```python
TONE_INSTRUCTIONS = {
    "professional": (
        "Write in a polished, professional tone. Direct and confident. "
        "No casual phrases. Formal but warm language."
    ),
    "warm": (
        "Write in a warm, conversational tone. Friendly and approachable. "
        "Show genuine interest in the person and company. Avoid stiff corporate language."
    ),
    "direct": (
        "Write extremely briefly — 3 sentences max. "
        "Lead with the value proposition immediately. No pleasantries."
    ),
}

def get_prompt(context: DraftContext) -> str:
    tone_instruction = TONE_INSTRUCTIONS.get(context.tone, TONE_INSTRUCTIONS["professional"])
    return f"""You are writing a cold outreach email on behalf of a job seeker.

Tone: {tone_instruction}

Sender:
- Name: {context.user_context.get('name', '')}
- Target role: {context.user_context.get('target_role', '')}
- Key skills: {', '.join(str(s) for s in (context.user_context.get('skills') or [])[:6])}
- Background: {context.user_context.get('professional_summary', '')}

Recipient:
- Name: {context.contact.get('name', '')}
- Role: {context.contact.get('role', '')}
- Company: {context.company.get('name', '')}

Job context: {(context.job or {}).get('title', 'Not specified')}

Write a personalised outreach email (max 150 words). Include:
1. A hook referencing something specific about the company or role
2. One concrete value statement based on sender's skills/experience
3. A low-pressure call to action

Return JSON with: subject_line (string), body (string).
"""
```

- [ ] **Step 3: Add safe response parsing fallback**

Find `_parse_response`. If it doesn't have a fallback for malformed LLM output, add:

```python
def _parse_response(self, content: str) -> dict:
    try:
        cleaned = content.strip()
        if cleaned.startswith("```"):
            parts = cleaned.split("```")
            cleaned = parts[1] if len(parts) > 1 else cleaned
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        return json.loads(cleaned.strip())
    except (json.JSONDecodeError, IndexError, ValueError):
        pass

    # Fallback: treat entire content as body
    return {
        "subject_line": "Following up on an opportunity",
        "body": content.strip(),
    }
```

- [ ] **Step 4: Commit**

```bash
git add backend/services/engage/email_draft_service.py
git commit -m "fix: wire tone to prompt instructions; add safe JSON parsing fallback in email_draft_service"
```

---

## Task 3: Fix tone state race condition in EmailDraftPanel

**File:** `frontend/components/engage/EmailDraftPanel.tsx`

`handleToneChange` calls `generateDraft(newTone)` before the `tone` React state has updated. If generation fails and the user retries, the stale tone value is used.

- [ ] **Step 1: Find handleToneChange**

Search for `handleToneChange` in `EmailDraftPanel.tsx`.

- [ ] **Step 2: Add a ref to track current tone**

At the top of the component:

```typescript
const currentToneRef = useRef<Tone>(tone);
```

- [ ] **Step 3: Update handleToneChange to set ref before state**

```typescript
const handleToneChange = useCallback((newTone: Tone) => {
  if (newTone === tone) return;
  currentToneRef.current = newTone;  // set ref immediately — state update is async
  setSendSuccess(false);             // reset stale send state
  setSendError(null);
  setTone(newTone);
  const newCacheKey = getCacheKey(companyId, companyName, contactId, jobId, newTone);
  const cached = loadFromCache(newCacheKey);
  if (cached) {
    applyCachedData(cached);
  } else {
    generateDraft(newTone);
  }
}, [tone, companyId, companyName, contactId, jobId, generateDraft, getCacheKey, loadFromCache, applyCachedData]);
```

- [ ] **Step 4: Also reset sendSuccess at the top of generateDraft**

In `generateDraft`, add at the very start:

```typescript
setSendSuccess(false);
setSendError(null);
```

- [ ] **Step 5: Commit**

```bash
git add frontend/components/engage/EmailDraftPanel.tsx
git commit -m "fix: use ref to track current tone — prevents stale state race on draft regeneration"
```

---

## Task 4: Log email_sent activity after successful send

**File:** `frontend/components/engage/EmailDraftPanel.tsx`

**Prerequisite:** Task 0 confirmed the send endpoint exists. If it doesn't, skip this task and flag the missing endpoint.

- [ ] **Step 1: Find the send handler**

Search for `emails/send` in `EmailDraftPanel.tsx`. Find where the response is handled on success.

- [ ] **Step 2: Add activity log after send succeeds**

```typescript
// After setSendSuccess(true):

// Fire-and-forget — company_name in metadata, not top-level
apiClient('/api/tracking/activities', {
  method: 'POST',
  body: JSON.stringify({
    activity_type: 'email_sent',
    company_id: companyId,
    metadata: {
      company_name: companyName ?? '',
      contact_name: contactName ?? '',
      contact_email: contactEmail ?? '',
      subject_line: subject ?? '',
      job_id: jobId ?? null,
    },
  }),
}).catch(e => debugError('email_sent activity log failed:', e));

- [ ] **Step 3: Verify in browser**

Send a test email from the Connect panel. Open the Activities tab. Should see "Sent email to [Contact] at [Company]" with timestamp.

- [ ] **Step 4: Commit**

```bash
git add frontend/components/engage/EmailDraftPanel.tsx
git commit -m "feat: log email_sent activity after successful send in EmailDraftPanel"
```

---

## End-to-end verification

- [ ] Open a saved company → Connect tab → see suggested contacts
- [ ] Click a contact → email draft appears
- [ ] Email body references user's actual target role and skills (not "Dear Hiring Manager" boilerplate)
- [ ] Toggle tone Professional → Warm → email style visibly changes
- [ ] Send email → Activities tab → "Sent email to [Contact] at [Company]" with timestamp
- [ ] Regenerate draft after sending → "Sent!" button resets correctly
