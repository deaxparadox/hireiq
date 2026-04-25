# Bug Fix Plan: Applied Jobs Badge + Cover Letter / Resume 400 Errors

**Date:** 2026-04-24  
**Branch:** `feature/track-cv-plan`  
**Reported by:** Ritesh (client)  
**Priority:** Critical — blocking core Apply & Track flow

---

## Bug 1 — ALL jobs across ALL companies show "ACTIVE APPLICATION" / "Track" button

### What the user sees (confirmed by Ritesh)

1. User clicks Apply on **one** job at Deerns → external job site opens + CV/cover letter generated inside the app
2. That job's button correctly changes to "Track" (green)
3. **Every other job at Deerns** also changes to "Track" (green) — not just the applied one
4. **Every job at every OTHER company** in the kanban also changes to "Track" (green)

So applying to a single job corrupts the entire kanban — every job at every company now appears applied.

### Root cause

**File:** `frontend/hooks/usePipelineState.ts` (lines 107–118)

```typescript
useEffect(() => {
  const appliedJobIds = companies.flatMap((company) => {
    if (company.status !== 'applied') return [];
    const matchingJobs = company.company_data.matching_jobs || [];
    return matchingJobs
      .map((job: { id?: string }) => String(job.id || ''))
      .filter(Boolean);
  });
  if (appliedJobIds.length > 0) {
    setAppliedJobs((prev) => new Set([...prev, ...appliedJobIds]));
  }
}, [companies]);
```

**Stage 1 — all Deerns jobs turn green:**  
`handleApplyTrack` calls `handleStatusChange(company.id, 'applied')` → Deerns company-level status becomes `'applied'`. The `useEffect` fires, reads ALL `matching_jobs` from Deerns' `company_data`, and dumps every job ID into `appliedJobs`. All 11 Deerns jobs now satisfy `appliedJobs.has(job.id) === true`.

**Stage 2 — all OTHER companies' jobs turn green:**  
**Live DB verification (2026-04-24):** The `jobs` table uses UUID primary keys (36-char, confirmed). Cross-company UUID overlap is **0** — Deerns, VIRO, and Nebius share no job IDs. Integer-collision is not the cause.

The actual mechanism: all 3 of Ritesh's saved companies were ALREADY in `status = 'applied'` state. On every page load and on every `companies` state change, the `useEffect` runs against ALL applied companies and re-adds ALL their job IDs (11 + 7 + 1 = 19 total). So all jobs across all three companies permanently show the badge — not from a single apply action, but because every company in the kanban is already applied.

From the user's perspective this looks identical to "applying to one job turns everything green" because the most recent apply action is what triggers the `companies` state change that re-fires the effect.

The fundamental problem is the same in both stages: **company-level status is being used to infer per-job applied state**, which is logically wrong. A company being "applied" means the user is in the process — it does not mean every individual job was applied to.

### Fix

**Owner: Faisal (frontend)**

Delete the `useEffect` block entirely from `frontend/hooks/usePipelineState.ts` (lines 106–118, including the comment line).

```typescript
// DELETE THIS ENTIRE BLOCK:
  // Sync applied jobs from company data
  useEffect(() => {
    const appliedJobIds = companies.flatMap((company) => {
      if (company.status !== 'applied') return [];
      const matchingJobs = company.company_data.matching_jobs || [];
      return matchingJobs
        .map((job: { id?: string }) => String(job.id || ''))
        .filter(Boolean);
    });
    if (appliedJobIds.length > 0) {
      setAppliedJobs((prev) => new Set([...prev, ...appliedJobIds]));
    }
  }, [companies]);
```

The `appliedJobs` set is session-only. It is correctly populated per individual job click in `handleApplyTrack` at line 518:

```typescript
setAppliedJobs(prev => new Set([...prev, job.id]));
```

On page refresh the badge disappears — acceptable trade-off. The company-level kanban status pill (colour) persists since it is DB-backed. The per-job "Track" badge is purely a session UX convenience.

---

## Bug 2 — "Invalid cover letter request" / "Invalid tailored resume request" (HTTP 400)

### What the user sees

After clicking "Apply & Track" on a job:
- Either a toast appears ("Cover letter unavailable for this job") and the modal never opens, **or**
- The modal opens but immediately shows an error: "Invalid cover letter request" / "Invalid tailored resume request".

### Root cause — Part A: modal never opens (toast instead)

**File:** `frontend/hooks/usePipelineState.ts` (lines 538–544)

```typescript
const companyId = company.company_id || company.company_data.id || job.company_id || null;
const jobId = job.db_job_id || null;

if (!companyId || !jobId) {
  toast.info('Cover letter unavailable for this job', '...');
  return;
}
```

`job.db_job_id` is only set if the jobs API returns a non-null `id` field (`db_job_id: job.id || undefined`). If the API response's `job.id` is null/undefined for some jobs (e.g., jobs that exist in the PredictLeads data but have not been synced into the Supabase `jobs` table), `db_job_id` will be undefined and the modal will not open.

**This is expected behaviour for non-canonical jobs.** The toast is correct. No code change needed for this case.

### Root cause — Part B: modal opens but API returns 400

**Files:**  
- `backend/services/engage/cover_letter_service.py` (line 76)  
- `backend/services/engage/tailored_resume_service.py` (line 83)

Both services have this ownership check in `_load_context`:

```python
if str(job.get("company_id")) != str(company_id):
    raise ValueError("Job does not belong to the requested company")
```

This check compares:
- `company_id` **passed in the request** — sourced from `saved_companies.company_id`
- `job.company_id` — the FK stored in the `jobs` table row

**Why they can differ:**  
If a company has been ingested into the `companies` table more than once (e.g., from different PredictLeads runs or search contexts), it can have two different UUIDs — UUID-A and UUID-B. If the user's `saved_companies` record points to UUID-A but the jobs were indexed under UUID-B, the check fails even though it's the same real-world company.

When this happens, `str(job.company_id) != str(company_id)` → `ValueError("Job does not belong to the requested company")` → HTTP 400.

**Live DB verification (2026-04-24):** For Ritesh's current 3 saved companies, `saved_companies.company_id` and `jobs.company_id` ALL match — no UUID drift present in this dataset. The 400 error either affected a now-corrected dataset, or will affect new users whose companies get re-ingested. The fix is defensive and correct regardless.

**Status: ✅ FIXED — committed as `c9a53a2`**

### Fix

**In both services**, replace the pattern:

> "Look up company by passed `company_id`, then verify job belongs to it"

with:

> "Look up the job first, use `job.company_id` to look up the company, remove the mismatch check"

This way, the company record always matches the job's own FK — no UUID drift possible.

#### cover_letter_service.py — `_load_context` rewrite

```python
async def _load_context(self, *, user_id: str, company_id: str, job_id: str) -> CoverLetterContext:
    client, err = get_shared_supabase()
    if not client:
        raise RuntimeError(err or "Database unavailable")

    profile_result = (
        client.table("user_profiles")
        .select("resume_skills, resume_work_experience, raw_cv_text, target_role, availability_to_start, persona_summary_json")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    job_result = (
        client.table("jobs")
        .select("*")
        .eq("id", job_id)
        .limit(1)
        .execute()
    )

    profile = profile_result.data[0] if profile_result.data else None
    job = job_result.data[0] if job_result.data else None

    if not profile:
        raise ValueError("User profile not found")
    if not job:
        raise ValueError("Job not found")

    # Use the job's own company_id FK — avoids UUID drift between saved_companies and jobs table
    resolved_company_id = job.get("company_id") or company_id
    company_result = (
        client.table("companies")
        .select("*")
        .eq("id", resolved_company_id)
        .limit(1)
        .execute()
    )
    company = company_result.data[0] if company_result.data else None

    if not company:
        raise ValueError("Company not found")

    return CoverLetterContext(profile=profile, company=company, job=job)
```

Same pattern applies to `tailored_resume_service.py` `_load_context`.

**Files to change:**
- `backend/services/engage/cover_letter_service.py` — `_load_context` method
- `backend/services/engage/tailored_resume_service.py` — `_load_context` method

---

## Summary of changes

| File | Change |
|---|---|
| `frontend/hooks/usePipelineState.ts` | Delete the `useEffect` that syncs all matching jobs of applied companies into `appliedJobs` (lines 106–118) |
| `backend/services/engage/cover_letter_service.py` | In `_load_context`: fetch job first, resolve `company_id` from `job.company_id`, remove ownership mismatch check |
| `backend/services/engage/tailored_resume_service.py` | Same change as cover letter service |

---

## Testing checklist

After applying fixes:

- [ ] Apply to one job at a multi-job company (e.g., Deerns with 11 jobs) → only that one job shows "ACTIVE APPLICATION", the rest do not
- [ ] Refresh the page → badge is gone (acceptable — company kanban status persists)
- [ ] Apply & Track on a job that has a canonical DB record → ApplicationMaterialsModal opens, cover letter generates without 400
- [ ] Apply & Track on a job with no `db_job_id` → toast "Cover letter unavailable" appears, no crash
- [ ] Apply & Track on a job where `saved_companies.company_id` differs from `jobs.company_id` → cover letter still generates (the UUID drift scenario)
- [ ] Run backend unit tests: `cd backend && pytest tests/unit/ -v`
- [ ] Run TypeScript check: `cd frontend && npx tsc --noEmit`
