# Plan D: Contacts UI Polish + Matches Caching + 3-Day Follow-up Loop

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** (1) Contacts cards look polished using real design tokens, not hardcoded values. (2) Matches panel doesn't re-fetch on every open — cached locally and invalidated on profile change. (3) After an email is sent, a 3-day follow-up timer starts. If no reply, user is prompted to follow up or try a different contact.

**Architecture:**
- Contacts UI: audit the contact card component for inline styles and hardcoded colours, replace with design tokens from `styles/tokens.css`.
- Matches caching: cache the matches API response in sessionStorage keyed by user profile hash. Invalidate when `ProfileContext` detects a profile change.
- Follow-up loop: store sent email records with a `follow_up_due_at` timestamp in the `activities` or `reminders` table. A background check on page load surfaces overdue follow-ups as a notification/reminder in the UI.

**Tech Stack:** Next.js/React/TypeScript, FastAPI, Supabase, Tailwind CSS v4

---

## File Map

| File | Change |
|---|---|
| `frontend/components/contacts/ContactCard.tsx` | Replace inline styles + hardcoded colours with design tokens |
| `frontend/components/contacts/ContactSearch.tsx` | Same audit |
| `frontend/hooks/useSavedCompanyIds.ts` | Read — understand current matches fetch pattern |
| `frontend/app/matches/page.tsx` or equivalent | Add sessionStorage cache with profile-hash invalidation |
| `backend/routes/tracking_routes.py` | Add `follow_up_due_at` field to activity creation |
| `frontend/components/tracking/ReminderWidget.tsx` | Surface overdue follow-ups as prompt in UI |
| `frontend/hooks/usePipelineState.ts` | Create follow-up reminder after email sent |

---

## Task 1: Audit and fix contacts UI (remove hardcoded values)

**Files:** `frontend/components/contacts/ContactCard.tsx`, `frontend/components/contacts/ContactSearch.tsx`

Ritesh described these as "wipe coded" — hardcoded colours, inline styles, pixel values that don't match the rest of the app.

- [ ] **Step 1: Open ContactCard.tsx and search for violations**

```bash
grep -n "style=\|#[0-9a-fA-F]\{3,6\}\|px-[0-9]\|text-\[#" frontend/components/contacts/ContactCard.tsx
```

List every violation found.

- [ ] **Step 2: Replace each violation**

Rules (from CLAUDE.md):
- Never use `style=` or `style={{` — use Tailwind classes
- Never hardcode hex colours — use design tokens (`text-muted-foreground`, `bg-card`, `text-primary`, etc.)
- Never use arbitrary Tailwind values for things that have a token (`text-[#6B7280]` → `text-muted-foreground`)

Example fixes:

```tsx
// BEFORE
<div style={{ color: '#6B7280', fontSize: '14px', padding: '8px 12px' }}>

// AFTER
<div className="text-muted-foreground text-sm px-3 py-2">
```

```tsx
// BEFORE
<span style={{ backgroundColor: '#2589C9', borderRadius: '4px' }}>

// AFTER
<span className="bg-accent rounded">
```

Reference all available tokens in `frontend/styles/tokens.css`. Key ones:
- `text-primary` / `text-muted-foreground` / `text-foreground`
- `bg-card` / `bg-background` / `bg-accent`
- `border-border`
- `rounded` / `rounded-md` / `rounded-lg` (mapped to `--radius-md`, `--radius-lg`)

- [ ] **Step 3: Repeat for ContactSearch.tsx**

```bash
grep -n "style=\|#[0-9a-fA-F]\{3,6\}\|text-\[#" frontend/components/contacts/ContactSearch.tsx
```

Fix all violations.

- [ ] **Step 4: Visual check in browser**

Open a company card → Contacts tab. Confirm cards look consistent with the rest of the app (same font, same card background, same border style).

- [ ] **Step 5: Commit**

```bash
git add frontend/components/contacts/
git commit -m "fix: replace hardcoded colours and inline styles in contact cards with design tokens"
```

---

## Task 2: Cache matches API response in sessionStorage

**Goal:** Matches panel must not re-fetch from the API every time it opens. Cache the response keyed by profile hash. Invalidate only when the profile changes.

- [ ] **Step 1: Find where matches are fetched**

Search for the matches API call:

```bash
grep -rn "matches\|/api/companies/matches" frontend/ --include="*.ts" --include="*.tsx" | grep -v node_modules
```

Note the file and line where `GET /api/companies/matches` (or equivalent) is called. It will be in a hook or a page component.

- [ ] **Step 2: Add a profile-hash helper**

In the same file where matches are fetched, add:

```typescript
function getProfileHash(profile: Record<string, unknown>): string {
  // Hash key fields that affect matches — if these change, invalidate cache
  const key = [
    profile?.target_role,
    profile?.target_industry,
    profile?.target_location,
    profile?.remote_preference,
    profile?.experience_level,
  ].join('|');
  // Simple non-crypto hash — enough to detect changes
  let hash = 0;
  for (let i = 0; i < key.length; i++) {
    hash = ((hash << 5) - hash) + key.charCodeAt(i);
    hash |= 0;
  }
  return String(hash);
}

const MATCHES_CACHE_KEY = 'matches_cache';
const MATCHES_HASH_KEY = 'matches_profile_hash';
```

- [ ] **Step 3: Read from cache before fetching**

In the matches fetch function, before the API call:

```typescript
const { profile } = useProfile();  // from ProfileContext

const fetchMatches = useCallback(async (forceRefresh = false) => {
  const currentHash = getProfileHash(profile ?? {});

  if (!forceRefresh) {
    const cachedHash = sessionStorage.getItem(MATCHES_HASH_KEY);
    const cachedData = sessionStorage.getItem(MATCHES_CACHE_KEY);

    if (cachedHash === currentHash && cachedData) {
      try {
        setMatches(JSON.parse(cachedData));
        return;
      } catch {
        // cache corrupt, fall through to fetch
      }
    }
  }

  // Cache miss or forced refresh — fetch from API
  setLoading(true);
  try {
    const result = await apiClient<{ data: CompanyInfo[] }>('/api/companies/matches', {});
    const companies = result?.data ?? [];
    setMatches(companies);

    // Save to cache
    sessionStorage.setItem(MATCHES_CACHE_KEY, JSON.stringify(companies));
    sessionStorage.setItem(MATCHES_HASH_KEY, currentHash);
  } catch (err) {
    debugError('Failed to fetch matches:', err);
  } finally {
    setLoading(false);
  }
}, [profile]);
```

- [ ] **Step 4: Add a manual refresh button**

In the matches UI, add a small refresh icon button so users can force a re-fetch:

```tsx
<button
  onClick={() => fetchMatches(true)}
  className="text-muted-foreground hover:text-foreground transition-colors"
  title="Refresh matches"
>
  <RefreshCw size={16} />
</button>
```

- [ ] **Step 5: Verify caching works**

Open matches panel — note network request fires. Close and re-open — no network request should fire (check DevTools Network tab). Change a profile field → re-open matches → network request fires again (cache invalidated).

- [ ] **Step 6: Commit**

```bash
git add frontend/
git commit -m "feat: cache matches in sessionStorage keyed by profile hash — no re-fetch on panel reopen"
```

---

## Task 3: Store follow-up due date when email is sent

**Files:** `backend/routes/tracking_routes.py`, `frontend/components/engage/EmailDraftPanel.tsx`

When an email is sent, create a follow-up reminder automatically set 3 days out. This is the trigger for the follow-up loop.

- [ ] **Step 1: Verify reminders table schema**

Check that `reminders` table has: `user_id`, `company_id`, `contact_id`, `due_at`, `status`, `metadata`. If any are missing, note them — but do not alter the table in this plan (schema changes need to be done separately via migration).

Run in Supabase dashboard or check existing reminder creation code:
```sql
SELECT column_name, data_type FROM information_schema.columns
WHERE table_name = 'reminders';
```

- [ ] **Step 2: Create a follow-up reminder after email send in the frontend**

In `EmailDraftPanel.tsx`, after the email send succeeds (same place as Task 4 in Plan C), create a reminder:

```typescript
// After send success — create 3-day follow-up reminder
const followUpDate = new Date();
followUpDate.setDate(followUpDate.getDate() + 3);

apiClient('/api/tracking/reminders', {
  method: 'POST',
  body: JSON.stringify({
    company_id: companyId,
    reminder_type: 'follow_up_email',
    due_at: followUpDate.toISOString(),
    title: `Follow up with ${contactName ?? 'contact'} at ${companyName ?? 'company'}`,
    metadata: {
      company_name: companyName ?? '',
      contact_name: contactName ?? '',
      contact_id: contactId ?? null,
      original_subject: subject ?? '',
      follow_up_number: 1,  // 1 = first follow-up, 2 = second, etc.
    },
  }),
}).catch(e => debugError('Follow-up reminder creation failed:', e));
```

- [ ] **Step 3: Commit**

```bash
git add frontend/components/engage/EmailDraftPanel.tsx
git commit -m "feat: auto-create 3-day follow-up reminder after email is sent"
```

---

## Task 4: Surface overdue follow-up reminders in the UI

**File:** `frontend/components/tracking/ReminderWidget.tsx`

The ReminderWidget already shows overdue vs upcoming reminders. Follow-up reminders created in Task 3 will appear here automatically (they go into the same `reminders` table). This task is about making the follow-up reminder look distinct and actionable — not just a generic reminder.

- [ ] **Step 1: Check how reminder_type is used in ReminderWidget**

Search for `reminder_type` in `ReminderWidget.tsx`. If it's not used for display, add it.

- [ ] **Step 2: Add a distinct visual treatment for follow_up_email type**

In the reminder list render, add a badge or icon for follow-up type:

```tsx
{reminder.metadata?.follow_up_number && (
  <span className="text-xs text-accent font-medium">
    Follow-up #{reminder.metadata.follow_up_number}
  </span>
)}
```

- [ ] **Step 3: Add "Find another contact" action for overdue follow-ups**

For overdue reminders of type `follow_up_email`, show an additional action button:

```tsx
{isOverdue && reminder.reminder_type === 'follow_up_email' && (
  <button
    className="text-xs text-muted-foreground hover:text-foreground underline"
    onClick={() => onFindNextContact?.(reminder.company_id)}
  >
    Try a different contact
  </button>
)}
```

Wire `onFindNextContact` to open the Contacts panel for that company.

- [ ] **Step 4: Commit**

```bash
git add frontend/components/tracking/ReminderWidget.tsx
git commit -m "feat: distinct UI treatment for email follow-up reminders with 'try different contact' action"
```

---

## Task 5: Send follow-up email from reminder

**File:** `frontend/components/tracking/ReminderWidget.tsx` or `EmailDraftPanel.tsx`

When user clicks "Complete" on a follow-up reminder, they should be taken directly to a pre-filled email draft for the same contact. This closes the loop.

- [ ] **Step 1: Add "Send follow-up" button on follow-up reminders**

In the reminder card, alongside "Complete" and "Snooze", add:

```tsx
{reminder.reminder_type === 'follow_up_email' && (
  <button
    className="text-xs text-accent hover:text-accent-hover font-medium"
    onClick={() => onSendFollowUp?.(reminder)}
  >
    Send follow-up
  </button>
)}
```

- [ ] **Step 2: Wire onSendFollowUp to open EmailDraftPanel with pre-filled context**

In the parent component (likely `TrackingModal` or `Sidebar`):

```typescript
const handleSendFollowUp = (reminder: Reminder) => {
  setEngageContext({
    companyId: reminder.company_id,
    companyName: reminder.metadata?.company_name ?? '',
    contactId: reminder.metadata?.contact_id ?? null,
    contactName: reminder.metadata?.contact_name ?? '',
    prefillSubject: `Re: ${reminder.metadata?.original_subject ?? ''}`,
    isFollowUp: true,
    followUpNumber: (reminder.metadata?.follow_up_number ?? 1) + 1,
  });
  // open the email draft panel
  setEngagePanelOpen(true);
};
```

- [ ] **Step 3: In EmailDraftPanel, detect follow-up mode and adjust prompt**

If `isFollowUp` is true, add a note to the prompt or pre-fill the subject with "Following up:":

```typescript
// In generateDraft, if isFollowUp:
const body = isFollowUp
  ? `I wanted to follow up on my previous message regarding...`
  : '';  // let LLM generate fresh
```

- [ ] **Step 4: After follow-up sent, auto-increment follow_up_number in new reminder**

When a follow-up email is sent, repeat Task 3's reminder creation with `follow_up_number + 1`. Cap at 2 — after the second unanswered follow-up, the reminder should suggest moving on (no third follow-up created automatically).

```typescript
if (followUpNumber < 2) {
  // Create next follow-up reminder with incremented number
  // same code as Task 3, but follow_up_number = followUpNumber + 1
} else {
  // Surface "move on" suggestion instead of another follow-up
  // Just log it, don't create another reminder
}
```

- [ ] **Step 5: Commit**

```bash
git add frontend/components/tracking/ReminderWidget.tsx frontend/components/engage/EmailDraftPanel.tsx
git commit -m "feat: send follow-up email directly from reminder; auto-create next follow-up reminder; cap at 2"
```

---

## End-to-end verification

- [ ] Open Contacts panel on a shortlisted company — cards look polished, consistent with rest of app, no hardcoded colours visible
- [ ] Open matches panel — network request fires once. Close and reopen — no network request (DevTools confirms)
- [ ] Change target role in profile → reopen matches → network request fires (cache invalidated)
- [ ] Send email to a contact → check Reminders tab → a "Follow up with [Contact] at [Company]" reminder appears with a 3-day due date
- [ ] Wait for or manually set reminder to overdue → reminder shows "Follow-up #1" badge + "Try a different contact" link
- [ ] Click "Send follow-up" → EmailDraftPanel opens pre-filled for the same contact
- [ ] Send the follow-up → a "Follow-up #2" reminder is created
- [ ] Send the second follow-up → no third reminder is created; "move on" is suggested
