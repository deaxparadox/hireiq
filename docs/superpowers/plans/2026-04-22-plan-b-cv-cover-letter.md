# Plan B: Fix CV / Cover Letter Generation (Stage 5)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Users can click "Apply" on a company card, get a tailored cover letter generated in 2-4s, review/edit/download it, and have it cached so it doesn't regenerate on the next visit.

**Architecture:** `CoverLetterService` exists at `backend/services/engage/cover_letter_service.py` with method `generate_cover_letter(user_id, company_id, job_id, tone)` — it loads company and job data from DB internally. No dicts need to be passed. The endpoint is missing from `engage_routes.py`. On the frontend, `ApplicationMaterialsModal.tsx` exists and is triggered by `applicationModalContext` — but it calls through `frontend/lib/applicationMaterialsApi.ts` which must be read first to know what endpoint path it uses.

**Tech Stack:** FastAPI (Python), Next.js/React/TypeScript, Supabase

---

## File Map

| File | Change |
|---|---|
| `frontend/lib/applicationMaterialsApi.ts` | Read first — verify what endpoint it currently calls |
| `backend/routes/engage_routes.py` | Add `POST /cover-letter` endpoint |
| `backend/services/engage/cover_letter_service.py` | Fix skills overlap substring bug |
| `frontend/hooks/usePipelineState.ts` | Wire application modal to real endpoint; add sessionStorage cache |
| `frontend/components/tracking/` | Log `document_downloaded` activity on download |

---

## Task 0: Read applicationMaterialsApi.ts before touching anything

**File:** `frontend/lib/applicationMaterialsApi.ts`

This file is the API layer that `ApplicationMaterialsModal.tsx` calls. Before writing any new endpoint, you must know what path this file already uses — otherwise you build the endpoint at the wrong URL.

- [ ] **Step 1: Open and read `frontend/lib/applicationMaterialsApi.ts` in full**

Find:
- What endpoint path does it call for cover letter generation? (e.g. `/api/engage/cover-letter` or `/api/portfolio/cover-letter`)
- What request body shape does it send?
- What response shape does it expect?

- [ ] **Step 2: Note the exact path**

Write it down — the backend endpoint in Task 1 must match this path exactly. If the file calls `/api/engage/cover-letter`, the backend route must be at `/apiv1/engage/cover-letter` (the `/apiv1` prefix is added by the router in `main.py`).

- [ ] **Step 3: If the path is wrong or the file doesn't exist**

Check `ApplicationMaterialsModal.tsx` directly for the fetch call. Note whatever path it uses. The backend endpoint must match.

---

## Task 1: Expose cover letter endpoint in engage_routes.py

**File:** `backend/routes/engage_routes.py`

The `CoverLetterService` is built but has no route. The actual method signature (verified from codebase) is:

```python
async def generate_cover_letter(
    self,
    *,
    user_id: str,
    company_id: str,
    job_id: str,
    tone: str,
    section_key: Optional[str] = None,
    feedback: str = "",
) -> Dict[str, Any]
```

It loads company and job data from the database internally — **do not pass company_data or job_data dicts**.

- [ ] **Step 1: Add the request model at the top of engage_routes.py**

```python
class CoverLetterRequest(BaseModel):
    company_id: str
    job_id: str
    tone: str = "professional"
    section_key: Optional[str] = None
    feedback: str = ""
```

- [ ] **Step 2: Add the endpoint**

Use the path you found in Task 0. If `applicationMaterialsApi.ts` calls `/api/engage/cover-letter`, add:

```python
@router.post("/cover-letter")
async def generate_cover_letter(
    request: CoverLetterRequest,
    current_user=Depends(require_auth),
):
    """Generate a tailored cover letter for a specific job."""
    user_id = str(current_user.id)

    try:
        service = CoverLetterService()
        result = await service.generate_cover_letter(
            user_id=user_id,
            company_id=request.company_id,
            job_id=request.job_id,
            tone=request.tone,
            section_key=request.section_key,
            feedback=request.feedback,
        )
        return {"data": result}
    except Exception as e:
        logger.error("Cover letter generation failed for user=%s: %s", user_id[:8], e)
        raise HTTPException(status_code=500, detail="Cover letter generation failed")
```

- [ ] **Step 3: Add CoverLetterService import at the top of engage_routes.py**

```python
from services.engage.cover_letter_service import CoverLetterService
```

- [ ] **Step 4: Verify the router prefix in main.py**

Open `backend/main.py`. Confirm `engage_routes` is registered with the right prefix:

```python
from routes.engage_routes import router as engage_router
app.include_router(engage_router, prefix="/apiv1/engage", tags=["engage"])
```

- [ ] **Step 5: Test the endpoint**

```bash
cd backend && source venv/bin/activate && python main.py
```

```bash
curl -X POST http://localhost:8024/apiv1/engage/cover-letter \
  -H "Content-Type: application/json" \
  -H "Cookie: session_token=<your_test_token>" \
  -d '{
    "company_id": "<a real company_id from saved_companies>",
    "job_id": "<a real job_id from jobs table>",
    "tone": "professional"
  }'
```

Expected: `{"data": {"sections": [...], "company_name": "...", "job_title": "...", ...}}`

- [ ] **Step 6: Commit**

```bash
git add backend/routes/engage_routes.py
git commit -m "feat: expose POST /apiv1/engage/cover-letter endpoint — wires CoverLetterService to API"
```

---

## Task 2: Fix skills overlap substring bug in CoverLetterService

**File:** `backend/services/engage/cover_letter_service.py`

The skills overlap function uses plain substring matching — `"Java"` matches inside `"JavaScript"`. Fix with word-boundary regex.

- [ ] **Step 1: Find the skills overlap function**

Search for `in haystack` in `cover_letter_service.py`. It will look like:

```python
matches = [skill for skill in user_skills if str(skill).strip().lower() in haystack]
```

- [ ] **Step 2: Replace with word-boundary matching**

```python
import re

def _skills_overlap(self, user_skills: list, job: dict) -> list:
    job_text_parts = [
        str(job.get("title") or ""),
        str(job.get("description") or ""),
        str(job.get("requirements") or ""),
        " ".join(str(s) for s in (job.get("required_skills") or [])),
    ]
    haystack = " ".join(job_text_parts).lower()

    matches = []
    for skill in user_skills:
        skill_str = str(skill).strip()
        if not skill_str:
            continue
        pattern = r'\b' + re.escape(skill_str.lower()) + r'\b'
        if re.search(pattern, haystack):
            matches.append(skill_str)

    # Fallback: return first 8 user skills rather than empty list
    return matches if matches else list(user_skills[:8])
```

- [ ] **Step 3: Commit**

```bash
git add backend/services/engage/cover_letter_service.py
git commit -m "fix: word-boundary regex for skills overlap — prevents Java matching JavaScript"
```

---

## Task 3: Wire frontend to real endpoint with sessionStorage cache

**File:** `frontend/hooks/usePipelineState.ts`

The `applicationModalContext` is set when "Apply & Track" is clicked — around line 529–534. Verify what component reads this context and opens the modal.

- [ ] **Step 1: Verify CoverLetterDraft.tsx or equivalent exists**

Run:
```bash
find frontend/components -name "*.tsx" | xargs grep -l "cover_letter\|coverLetter\|CoverLetter" 2>/dev/null
```

Note what component renders the cover letter output. This is what the modal shows.

- [ ] **Step 2: Add sessionStorage cache helper at top of usePipelineState.ts**

```typescript
const COVER_LETTER_CACHE_PREFIX = 'cl_cache_';

function getCoverLetterCacheKey(companyId: string, jobId: string): string {
  return `${COVER_LETTER_CACHE_PREFIX}${companyId}_${jobId}`;
}

function loadCoverLetterCache(companyId: string, jobId: string) {
  try {
    const raw = sessionStorage.getItem(getCoverLetterCacheKey(companyId, jobId));
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveCoverLetterCache(companyId: string, jobId: string, data: unknown) {
  try {
    sessionStorage.setItem(getCoverLetterCacheKey(companyId, jobId), JSON.stringify(data));
  } catch {
    // sessionStorage full — skip silently
  }
}
```

- [ ] **Step 3: Add generateApplicationMaterials function**

```typescript
const generateApplicationMaterials = useCallback(async (
  companyId: string,
  jobId: string,
) => {
  // Check cache first
  const cached = loadCoverLetterCache(companyId, jobId);
  if (cached) return cached;

  const result = await apiClient<{ data: Record<string, unknown> }>(
    '/api/engage/cover-letter',  // use the path found in Task 0
    {
      method: 'POST',
      body: JSON.stringify({ company_id: companyId, job_id: jobId, tone: 'professional' }),
    }
  );

  const materials = result?.data ?? {};
  saveCoverLetterCache(companyId, jobId, materials);
  return materials;
}, []);
```

- [ ] **Step 4: Wrap the apply handler to use this function**

In the existing apply handler (where `applicationModalContext` is set), add:

```typescript
setIsGeneratingMaterials(true);
try {
  const materials = await generateApplicationMaterials(companyId, jobId);
  setApplicationModalContext(prev => ({ ...prev, materials }));
} catch (err) {
  debugError('Failed to generate application materials:', err);
  setApplicationModalContext(prev => ({ ...prev, materialsError: true }));
} finally {
  setIsGeneratingMaterials(false);
}
```

- [ ] **Step 5: Clear context when modal closes**

Find the modal's `onClose` handler and add:

```typescript
onClose={() => {
  setApplicationModalContext(null);
  setIsGeneratingMaterials(false);
}}
```

- [ ] **Step 6: Commit**

```bash
git add frontend/hooks/usePipelineState.ts
git commit -m "feat: wire cover letter generation to API with sessionStorage cache and loading state"
```

---

## Task 4: Log document_downloaded activity when user downloads

**File:** Wherever the download button lives (ApplicationMaterialsModal or usePipelineState.ts)

- [ ] **Step 1: Find the download handler**

Search for `URL.createObjectURL` or `download` attribute in the frontend. It will be in the application materials modal component.

- [ ] **Step 2: Add activity log after download triggers**

```typescript
// Fire-and-forget — company_name in metadata, not top-level
apiClient('/api/tracking/activities', {
  method: 'POST',
  body: JSON.stringify({
    activity_type: 'document_downloaded',
    company_id: companyId,
    job_id: jobId ?? null,
    metadata: {
      company_name: companyName ?? '',
      doc_type: 'cover_letter',   // or 'resume'
      job_title: jobTitle ?? '',
    },
  }),
}).catch(e => debugError('Download activity log failed:', e));
```

- [ ] **Step 3: Verify in browser**

Click download on a cover letter. Open Activities tab. Should show "Downloaded cover letter for [Company]".

- [ ] **Step 4: Commit**

```bash
git add frontend/components frontend/hooks/usePipelineState.ts
git commit -m "feat: log document_downloaded activity when user downloads cover letter or resume"
```

---

## End-to-end verification

- [ ] Click "Apply" on a shortlisted company card with a job
- [ ] Modal opens, shows loading state for 2-4s
- [ ] Cover letter renders, contains user's actual skills/role and the specific job title
- [ ] Click Download — file saves to disk
- [ ] Click "Apply" again on the same job — modal opens instantly (no loading — from cache)
- [ ] Check Activities tab — shows "Downloaded cover letter for [Company]" with timestamp
