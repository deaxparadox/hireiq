# Plan A: Fix Activity Tracking (Stage 5)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every user action (save, status change, email sent, doc downloaded) is correctly logged and displayed in the Activities feed with company name, action label, and timestamp.

**Architecture:** Fix the fire-and-forget error in `usePipelineState.ts` so activity logs don't silently fail. Add company-name enrichment to the tracking backend query. The ActivityTimeline label map already exists (11 types) — no rebuild needed, just verify.

**Tech Stack:** FastAPI (Python), Next.js/React/TypeScript, Supabase

---

## File Map

| File | Change |
|---|---|
| `frontend/hooks/usePipelineState.ts` | Decouple activity log from status update; add "Applied" click → log |
| `backend/routes/tracking_routes.py` | Enrich activity records with company name via saved_companies lookup |
| `frontend/components/tracking/ActivityTimeline.tsx` | Verify existing labels are correct — do not rebuild |
| `frontend/components/tracking/TrackingModal.tsx` | Verify reminders render correctly — type already defined |

---

## Task 1: Decouple activity logging from status update

**File:** `frontend/hooks/usePipelineState.ts`

The activity log is inside the same try/catch as the status update (~line 383–405). If the log call throws, the catch block rolls back the status UI even though the status update already succeeded.

- [ ] **Step 1: Find the status update block**

Search for `company_status_changed` in `usePipelineState.ts`. The block looks like:

```typescript
try {
  await apiClient(`/api/companies/saved/${companyId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status: newStatus }),
  });

  await apiClient('/api/tracking/activities', {
    method: 'POST',
    body: JSON.stringify({
      activity_type: 'company_status_changed',
      company_id: companyId,
      metadata: { old_status: oldStatus, new_status: newStatus, company_name: '...' },
    }),
  });
} catch (err) {
  debugError('Failed to update status:', err);
  setCompanies(prev => prev.map(c =>
    c.id === companyId ? { ...c, status: oldStatus } : c
  ));
  return false;
}
```

- [ ] **Step 2: Split into two blocks**

Replace with:

```typescript
// Block 1: Status update — blocking, rollback on failure
try {
  await apiClient(`/api/companies/saved/${companyId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status: newStatus }),
  });
} catch (err) {
  debugError('Failed to update status:', err);
  setCompanies(prev => prev.map(c =>
    c.id === companyId ? { ...c, status: oldStatus } : c
  ));
  return false;
}

// Block 2: Activity log — fire-and-forget, never rolls back UX
// NOTE: company_name goes in metadata, not top-level (backend schema only accepts activity_type, company_id, metadata)
apiClient('/api/tracking/activities', {
  method: 'POST',
  body: JSON.stringify({
    activity_type: 'company_status_changed',
    company_id: companyId,
    metadata: {
      old_status: oldStatus,
      new_status: newStatus,
      company_name: companies.find(c => c.id === companyId)?.company_data?.name ?? '',
    },
  }),
}).catch(e => debugError('Activity log failed (non-critical):', e));
```

- [ ] **Step 3: Verify in browser**

Run `cd frontend && npm run dev`. Change a company's status. DevTools → Network tab. Confirm:
- `PATCH .../status` returns 200
- `POST .../tracking/activities` fires separately — even if it fails, UI does not flicker

- [ ] **Step 4: Commit**

```bash
git add frontend/hooks/usePipelineState.ts
git commit -m "fix: decouple activity log from status update — fire-and-forget prevents rollback on log failure"
```

---

## Task 2: Log activity when "Apply & Track" is clicked

**File:** `frontend/hooks/usePipelineState.ts`

When "Apply & Track" is clicked, status auto-changes to `applied` (Task 1 logs the status change). But there is no separate log for the apply action itself. Search for `handleApplyTrack` or `apply` in `usePipelineState.ts` — around line 493–534, you will find the handler. It does NOT log an `applied` activity.

- [ ] **Step 1: Find the apply handler**

Look for where `status` is set to `'applied'` and an external URL opens. Note the variable names for `companyId`, `jobId`, `jobTitle`.

- [ ] **Step 2: Add apply activity log**

After the status change call, add:

```typescript
// Fire-and-forget — log the apply action with job context
// company_name in metadata, not top-level
apiClient('/api/tracking/activities', {
  method: 'POST',
  body: JSON.stringify({
    activity_type: 'applied',
    company_id: companyId,
    job_id: jobId ?? null,
    metadata: {
      company_name: company?.company_data?.name ?? '',
      job_title: jobTitle ?? null,
      applied_via: 'external_link',
    },
  }),
}).catch(e => debugError('Apply activity log failed:', e));
```

- [ ] **Step 3: Commit**

```bash
git add frontend/hooks/usePipelineState.ts
git commit -m "feat: log applied activity when user clicks Apply & Track"
```

---

## Task 3: Enrich activities with company name on backend

**File:** `backend/routes/tracking_routes.py`

The `GET /apiv1/tracking/activities` endpoint returns raw rows. `company_name` is stored in `metadata` (frontend puts it there per Tasks 1 and 2), but older rows may not have it. Enrich by building a lookup from `saved_companies`.

- [ ] **Step 1: Find `format_activity_for_response` in tracking_routes.py**

It will be a small helper that converts a DB row dict to the API response shape.

- [ ] **Step 2: Update to pull company_name from metadata or lookup**

```python
def format_activity_for_response(activity: dict, company_lookup: dict = None) -> dict:
    company_lookup = company_lookup or {}
    company_id = activity.get("company_id")

    # Priority: metadata.company_name > lookup dict > empty string
    meta = activity.get("metadata") or {}
    company_name = (
        meta.get("company_name")
        or company_lookup.get(str(company_id), "")
    )

    return {
        "id": activity.get("id"),
        "activity_type": activity.get("activity_type"),
        "company_id": company_id,
        "company_name": company_name,
        "metadata": meta,
        "created_at": activity.get("created_at"),
    }
```

- [ ] **Step 3: Build company lookup in the list endpoint**

In the `GET /apiv1/tracking/activities` handler, after fetching rows:

```python
activities_rows = result.data or []

# Collect unique company_ids that don't already have company_name in metadata
company_ids = list({
    str(row["company_id"])
    for row in activities_rows
    if row.get("company_id") and not (row.get("metadata") or {}).get("company_name")
})

company_lookup = {}
if company_ids:
    saved = db_auth_manager.supabase.table("saved_companies") \
        .select("company_id, company_data") \
        .in_("company_id", company_ids) \
        .eq("user_id", user_id) \
        .execute()
    for row in (saved.data or []):
        cid = str(row.get("company_id") or "")
        name = (row.get("company_data") or {}).get("name", "")
        if cid and name:
            company_lookup[cid] = name

formatted = [format_activity_for_response(r, company_lookup) for r in activities_rows]
```

- [ ] **Step 4: Apply the same lookup in the summary endpoint**

In `GET /apiv1/tracking/summary`, apply the same pattern for `recent_activities`.

- [ ] **Step 5: Commit**

```bash
git add backend/routes/tracking_routes.py
git commit -m "feat: enrich activity records with company name via saved_companies lookup"
```

---

## Task 4: Verify ActivityTimeline labels (do not rebuild)

**File:** `frontend/components/tracking/ActivityTimeline.tsx`

The `ACTIVITY_CONFIGS` map already exists with 11 types including `email_sent`. This task is a verification pass only.

- [ ] **Step 1: Open ActivityTimeline.tsx and find ACTIVITY_CONFIGS**

Confirm the map handles at minimum: `company_saved`, `company_status_changed`, `applied`, `email_sent`, `reminder_set`, `reminder_completed`.

- [ ] **Step 2: Check each label reads naturally**

For `company_status_changed`, confirm it shows the `new_status` from metadata in a readable format (e.g., "Moved to Applied" not "company_status_changed → applied").

- [ ] **Step 3: If any label is missing or unreadable, fix only that entry**

Do not refactor the whole map. Example fix for one missing entry:

```typescript
document_downloaded: {
  icon: Download,
  label: (meta) => `Downloaded ${meta.doc_type ?? 'document'} for ${meta.company_name ?? 'company'}`,
  color: 'text-blue-500',
},
```

- [ ] **Step 4: Commit only if changes were needed**

```bash
git add frontend/components/tracking/ActivityTimeline.tsx
git commit -m "fix: add document_downloaded activity label to timeline"
```

---

## Task 5: Verify reminders render in TrackingModal (do not rebuild)

**File:** `frontend/components/tracking/TrackingModal.tsx`

The `TrackingSummary` TypeScript interface already includes `upcoming_reminders: Reminder[]`. This task is a verification pass only.

- [ ] **Step 1: Run the frontend and open the Tracking modal**

Navigate to the shortlist/pipeline view. Open the Tracking modal. Switch to the Reminders tab.

- [ ] **Step 2: Create a test reminder via the widget**

Fill in a reminder with a future date. Save it.

- [ ] **Step 3: Confirm it appears**

If it appears: done, no code change needed.
If it does not appear: read the Reminders tab render in TrackingModal.tsx. Look for `summary?.upcoming_reminders` — if missing the optional chain, add it:

```typescript
const reminders = summary?.upcoming_reminders ?? [];
```

- [ ] **Step 4: Commit only if a change was needed**

```bash
git add frontend/components/tracking/TrackingModal.tsx
git commit -m "fix: guard upcoming_reminders null in TrackingModal"
```

---

## End-to-end verification

- [ ] Change a company status → Activities tab → shows "Moved [Company] to Applied" with timestamp
- [ ] Click "Apply & Track" → Activities tab → shows "Applied to [Job Title] at [Company]"
- [ ] Create a reminder → Reminders tab → appears in list
- [ ] All activity items show a real company name, not blank or an ID
