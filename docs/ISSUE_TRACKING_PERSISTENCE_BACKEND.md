# Issue: Applied Job Tracking Data Can Be Lost Silently (Backend)

**Severity:** Medium — data loss possible on network failure; affects refresh persistence  
**Owner:** Backend  
**Related frontend issue:** `ISSUE_TRACKING_PERSISTENCE_FRONTEND.md`

---

## Background

When a user clicks "Apply & Track":
1. `PATCH /api/companies/saved/{id}/status` — sets `saved_companies.status = 'applied'` (company-level, reliable)
2. `POST /api/tracking/activities` — logs `activity_type: 'applied'` with `job_id` (job-level, fire-and-forget)

Only the `activities` record contains the specific `job_id` that was applied to. The `saved_companies` table tracks application status at company level only — there is no `job_id` column on `saved_companies`.

---

## Issue 1: Activity log is fire-and-forget — job_id can be permanently lost

**File:** `frontend/hooks/usePipelineState.ts:575-588`

```typescript
// Fire-and-forget — log the apply action with job context
apiClient('/api/tracking/activities', {
  method: 'POST',
  body: JSON.stringify({
    activity_type: 'applied',
    job_id: job.db_job_id || null,   // ← the only place job_id is persisted
    ...
  }),
}).catch(e => debugError('Apply activity log failed:', e));  // ← silently swallowed
```

If this POST fails (network blip, server error, rate limit), the `job_id` is never stored anywhere. After page refresh, `GET /api/tracking/activities?activity_type=applied` returns no record for this job — the badge disappears permanently even though the company correctly shows `status: 'applied'`.

### Fix

Store `applied_job_id` (the specific job that was applied to) directly on the `saved_companies` row. This piggybacks on the already-reliable `PATCH /api/companies/saved/{id}/status` call, so it cannot be lost independently.

**Migration — add column:**
```sql
ALTER TABLE saved_companies
  ADD COLUMN IF NOT EXISTS applied_job_id UUID REFERENCES jobs(id) ON DELETE SET NULL;
```

**Update the status endpoint** (`backend/routes/companies_routes.py` — the PATCH handler):
```python
# Accept optional applied_job_id in the request body
# When status == 'applied', store it on the row
update_data = {"status": new_status, "applied_at": datetime.utcnow().isoformat()}
if new_status == "applied" and request.applied_job_id:
    update_data["applied_job_id"] = str(request.applied_job_id)
```

**Update `GET /api/companies/saved`** to include `applied_job_id` in the response so the frontend can hydrate `appliedJobs` without a second round-trip to the activities table.

---

## Issue 2: No single endpoint returns applied job IDs for a user

The frontend needs to know, on page load, which specific job IDs the user has applied to. Currently this requires:

```
GET /api/tracking/activities?activity_type=applied
```

This endpoint exists (`tracking_routes.py:146`) and works. However:
- It returns full activity objects (all fields) — heavier than needed
- It requires parsing on the frontend to extract just the `job_id` values
- If activity logging failed (Issue 1), this list is incomplete

### Fix (after Issue 1 is resolved)

Return `applied_job_id` inside the `GET /api/companies/saved` response. Each `SavedCompany` object gains:

```json
{
  "id": "...",
  "status": "applied",
  "applied_job_id": "uuid-of-the-specific-job",
  ...
}
```

The frontend can then rebuild `appliedJobs` from saved companies alone — no second API call needed.

---

## Issue 3: `GET /api/tracking/activities` returns all activity fields when only `job_id` is needed

Minor efficiency issue — the endpoint fetches `*` from activities when the frontend only needs `job_id` values.

### Fix

Accept a `fields` parameter or add a dedicated slim endpoint:

```
GET /api/tracking/applied-jobs
```

Returns:
```json
{ "job_ids": ["uuid1", "uuid2"] }
```

This is low priority — acceptable to solve Issues 1 and 2 first.

---

## Summary — Priority Order

| # | Issue | Impact | Fix |
|---|-------|--------|-----|
| 1 | `applied_job_id` not stored reliably (fire-and-forget) | High — permanent data loss on network fail | Add `applied_job_id` column to `saved_companies`; write it in the PATCH handler |
| 2 | No per-company `applied_job_id` in the saved companies response | Medium — forces second API call on page load | Include `applied_job_id` in `GET /api/companies/saved` response |
| 3 | Activities endpoint over-fetches | Low — minor perf | Add slim `/api/tracking/applied-jobs` endpoint |

---

## Files to Change

| File | Change |
|------|--------|
| `database/` (new migration) | `ALTER TABLE saved_companies ADD COLUMN applied_job_id UUID` |
| `backend/routes/companies_routes.py` | Accept + write `applied_job_id` in PATCH status handler |
| `backend/models/` (SavedCompany schema) | Add `applied_job_id: Optional[UUID]` field |
| `backend/routes/companies_routes.py` | Include `applied_job_id` in GET saved companies response |
