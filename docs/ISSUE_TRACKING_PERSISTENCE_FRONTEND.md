# Issue: Applied Job State Lost After Page Refresh (Frontend)

**Severity:** High — core tracking feature appears broken to users  
**Owner:** Frontend  
**Related backend issue:** `ISSUE_TRACKING_PERSISTENCE_BACKEND.md`

---

## Symptom

After clicking "Apply & Track" on a job, the job card correctly shows:
- Green "✓ ACTIVE APPLICATION" badge
- "Track" button (instead of "Apply & Track")
- Green card background

After page refresh (or closing and reopening the modal), all of this reverts:
- Badge disappears
- Button reverts to "Apply & Track"
- Card background returns to white

The backend data IS intact — the company's `status` is `'applied'` and an activity record with `activity_type: 'applied'` and the `job_id` was created. The problem is entirely in how (or rather, whether) the frontend reads this data back.

---

## Root Cause

### `appliedJobs` is ephemeral state — never hydrated on load

**File:** `frontend/hooks/usePipelineState.ts:86`

```typescript
const [appliedJobs, setAppliedJobs] = useState<Set<string>>(new Set());
```

This Set is initialized empty every time the component mounts. It is only populated:
- When the user clicks "Apply & Track" in the current session (`usePipelineState.ts:573`)
- On rollback after a failed status change (`usePipelineState.ts:564`)

It is **never** populated from the backend on page load.

### `fetchSavedCompanies()` ignores the `status` field it already receives

**File:** `frontend/hooks/usePipelineState.ts:107-128`

```typescript
const fetchSavedCompanies = async () => {
  const data = await apiClient<{ data?: SavedCompany[] }>('/api/companies/saved', {
    method: 'GET',
  });
  setCompanies(data.data || []);   // ← companies arrive with status='applied'
  // ✗ no code rebuilds appliedJobs from this data
};
```

The fetched companies already include `status: 'applied'` for applied companies, but this field is only used to render the kanban column badge — it is never used to rebuild `appliedJobs`.

### `isApplied` is derived from the empty Set

**File:** `frontend/components/opportunities/OpportunityJobsSection.tsx:224`

```typescript
<InlineJobCard
  isApplied={appliedJobs.has(job.id)}   // always false after refresh
  ...
/>
```

---

## Fix

After `fetchSavedCompanies()` completes, call `GET /api/tracking/activities?activity_type=applied` to fetch all applied activity records, extract their `job_id` values, and rebuild `appliedJobs`.

The backend endpoint already exists and supports filtering (`tracking_routes.py:150, 177-178`).

### Step 1 — Add `fetchAppliedJobIds()` in `usePipelineState.ts`

```typescript
const fetchAppliedJobIds = async (): Promise<Set<string>> => {
  try {
    const data = await apiClient<{ data?: { job_id: string | null }[] }>(
      '/api/tracking/activities?activity_type=applied',
      { method: 'GET' }
    );
    const ids = new Set<string>();
    (data.data || []).forEach(activity => {
      if (activity.job_id) ids.add(activity.job_id);
    });
    return ids;
  } catch (err) {
    debugError('Failed to fetch applied job IDs:', err);
    return new Set();
  }
};
```

### Step 2 — Call it inside `fetchSavedCompanies()` (after line 120)

```typescript
const fetchSavedCompanies = async () => {
  // ... existing fetch ...
  setCompanies(data.data || []);
  
  // Hydrate applied job state from persisted activities
  const restoredAppliedJobs = await fetchAppliedJobIds();
  setAppliedJobs(restoredAppliedJobs);
};
```

### Step 3 — Update `appliedJobs` to use `db_job_id` instead of `job.id`

The activities table stores `db_job_id` (the Supabase UUID). The Set must use the same identifier.

In `handleApplyTrack` (`usePipelineState.ts:573`), change:
```typescript
// Before
setAppliedJobs(prev => new Set([...prev, job.id]));

// After
setAppliedJobs(prev => new Set([...prev, job.db_job_id ?? job.id]));
```

In `OpportunityJobsSection.tsx:224`, change:
```typescript
// Before
isApplied={appliedJobs.has(job.id)}

// After
isApplied={appliedJobs.has(job.db_job_id ?? job.id)}
```

---

## Files to Change

| File | Line | Change |
|------|------|--------|
| `frontend/hooks/usePipelineState.ts` | 107–128 | Add `fetchAppliedJobIds()` call after setCompanies |
| `frontend/hooks/usePipelineState.ts` | 573 | Store `db_job_id` in Set, not `job.id` |
| `frontend/components/opportunities/OpportunityJobsSection.tsx` | 224 | Compare `job.db_job_id` with Set |

---

## Testing

1. Click "Apply & Track" on a job — badge appears ✓
2. Refresh the page — badge should still appear ✓
3. Close and reopen the shortlist modal — badge should still appear ✓
4. Apply to one job at a company with multiple jobs — only that job shows the badge, not all jobs ✓
