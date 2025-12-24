# Kanban Workflow Provenance Audit

**Date:** 2024-12-24
**Auditor:** Claude Opus (System Architect + Full-Stack Engineer)

---

## 1. Kanban Provenance Map

| Column | Stage | Data Source | Key Fields Rendered | Key Fields NOT Rendered | Source of Truth |
|--------|-------|-------------|---------------------|------------------------|-----------------|
| **1 - Interested** | Save from Chat | `saved_companies.company_data` (JSON blob) | name, industry, location, description | `match_reasons`, `positioning_advice`, `career_intelligence` | Chat enrichment → Save endpoint |
| **2 - Jobs Panel** | View Jobs button | `jobs` table (DB query) | title, description, location, requirements, `relevance_reason` | N/A (displays all returned fields) | `main.py:2645` View Jobs endpoint |
| **3 - Shortlist** | Shortlist button | `shortlisted_jobs.job_data` (JSON blob) | title, description, location, `relevance_reason` | N/A | Shortlist endpoint (stores frontend data) |
| **4 - Connect & Engage** | Generate button | LLM grounded search (Gemini) | target_connections, target_roles, strategies, events | N/A | `main.py` Connect & Engage endpoint |

---

## 2. Call Graph Diagrams

### A1) Chat → Save → Kanban Column 1

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND                                                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ChatInterface.tsx                                                            │
│  ├── handleSaveCompany() [line 151]                                          │
│  │   ├── Builds saveData = {                                                 │
│  │   │     company_data: { name, industry, location, description,            │
│  │   │                     match_reasons, relevance_score, ... }             │
│  │   │     search_context: { query, intent, filters }                        │
│  │   │     status: 'interested'                                              │
│  │   │     source: 'db' | 'llm'                                              │
│  │   │   }                                                                   │
│  │   └── POST /api/companies/save [line 221]                                 │
│  │                                                                           │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ BACKEND                                                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  main.py:946 save_company()                                                   │
│  ├── Validates company_data, search_context, source                          │
│  ├── Checks for duplicates in saved_companies                                │
│  └── INSERT INTO saved_companies:                                            │
│      {                                                                        │
│        user_id, company_id, company_data (JSON), chat_id,                    │
│        search_context (JSON), status, source, saved_at                       │
│      }                                                                        │
│                                                                               │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ DATABASE: saved_companies                                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│ company_data (JSONB) contains:                                                │
│   - name, industry, location, description, website                           │
│   - match_reasons: ["LLM-generated reason 1", "LLM-generated reason 2"]      │
│   - positioning_advice: ["Tip 1", "Tip 2"]  ← FROM ENRICHMENT                │
│   - relevance_score: 0.85                                                     │
│   - career_intelligence: { skill_gap, industry_fit, ... }                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### A2) Saved Column 1 Rendering

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND: SavedCompaniesKanban.tsx                                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  useEffect [line 718] → fetchSavedCompanies()                                │
│  ├── GET /api/companies/saved [line 111]                                     │
│  └── setCompanies(data.companies)                                            │
│                                                                               │
│  render() → <KanbanCompanyList companies={interestedCompanies} />            │
│                                                                               │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND: KanbanCompanyList.tsx                                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  RENDERS:                                                                     │
│  ├── company.company_data.name            ✅ DISPLAYED                       │
│  ├── company.company_data.industry        ✅ DISPLAYED                       │
│  ├── company.company_data.location        ✅ DISPLAYED                       │
│  ├── company.company_data.description     ✅ DISPLAYED                       │
│  ├── company.company_data.website         ✅ DISPLAYED (as link)             │
│  │                                                                            │
│  NOT RENDERED:                                                                │
│  ├── company.company_data.match_reasons   ❌ GAP - Data exists, not shown    │
│  ├── company.company_data.positioning_advice  ❌ GAP - Data exists, not shown│
│  └── company.company_data.career_intelligence ❌ GAP - Data exists, not shown│
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

### A3) View Jobs → Job Panel

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND: KanbanCompanyList.tsx                                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  "View Jobs" button [line 152-159]                                           │
│  └── onClick → onViewJobs(company) → fetchCompanyJobs(company)               │
│                                                                               │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND: SavedCompaniesKanban.tsx                                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  fetchCompanyJobs(company) [line 279-363]                                    │
│  ├── POST /api/companies/{company_name}/jobs [line 300]                      │
│  │   body: { search_context }                                                │
│  ├── Parse response.structured_jobs.jobs                                     │
│  └── setParsedJobs(jobs) → triggers KanbanJobsPanel render                   │
│                                                                               │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ BACKEND: main.py:2645 get_company_jobs_with_context()                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  1. Resolve company_id from companies table (exact → ilike fallback)         │
│  2. Query jobs table: status='open', last_seen_at > 60 days                  │
│  3. Format response:                                                          │
│     formatted_jobs.append({                                                   │
│       "title": job.title,                                                    │
│       "description": job.description,                                        │
│       "requirements": job.requirements,                                      │
│       "location": job.location,                                              │
│       "relevance_reason": "Active job from company database"  ← HARDCODED   │
│     })                                                                        │
│                                                                               │
│  ⚠️  GAP: relevance_reason is NOT personalized to user profile               │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

### A4) Job-Level "Why Matched" Logic

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ SOURCE OF TRUTH: main.py:2750                                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  formatted_jobs.append({                                                      │
│    ...                                                                        │
│    "relevance_reason": "Active job from company database"  ← LINE 2750       │
│  })                                                                           │
│                                                                               │
│  PROBLEM: This is a hardcoded string, not computed from:                      │
│  - User profile (skills, experience, target_role)                            │
│  - Job requirements                                                           │
│  - Company match_reasons                                                      │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND: KanbanJobsPanel.tsx:138-142                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  {job.relevance_reason && (                                                   │
│    <div className="bg-blue-50 border border-blue-200 rounded-md p-2">        │
│      <div className="text-xs font-medium text-blue-700 mb-1">               │
│        Why this matches your search:                                         │
│      </div>                                                                   │
│      <div className="text-xs text-blue-600">{job.relevance_reason}</div>    │
│    </div>                                                                     │
│  )}                                                                           │
│                                                                               │
│  RENDERS: "Active job from company database" (same for all jobs)             │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

### A5) Shortlist Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND: KanbanJobsPanel.tsx                                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  "+ Shortlist" button [line 108-123]                                         │
│  └── onClick → onAddToShortlist(job)                                         │
│                                                                               │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ FRONTEND: SavedCompaniesKanban.tsx                                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  addJobToShortlist(job) [line 446-523]                                       │
│  ├── Build shortlistRequest = {                                              │
│  │     job_id, job_data: { title, description, requirements,                 │
│  │                         location, relevance_reason },                     │
│  │     company_name, company_id, chat_id, search_context, source             │
│  │   }                                                                       │
│  └── POST /api/jobs/shortlist [line 497]                                     │
│                                                                               │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ BACKEND: main.py:2832 add_job_to_shortlist()                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  INSERT INTO shortlisted_jobs:                                                │
│  {                                                                            │
│    user_id, job_id, job_data (JSON), company_name, company_id,               │
│    chat_id, search_context (JSON), source                                    │
│  }                                                                            │
│                                                                               │
│  NOTE: job_data preserves relevance_reason from frontend                      │
│        (currently always "Active job from company database")                  │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. "Why Matched" Source-of-Truth Functions

| Level | Field | Source Function | File:Line | Status |
|-------|-------|-----------------|-----------|--------|
| **Company** (Chat) | `match_reasons` | `_generate_match_reasons()` | `enrichment.py:445` | ✅ Works (LLM-generated) |
| **Company** (Chat) | `positioning_advice` | `generate_positioning_advice_for_company()` | `positioning_advice_service.py` | ✅ Works (LLM-generated) |
| **Company** (Kanban Col 1) | `match_reasons` | N/A | `KanbanCompanyList.tsx` | ❌ NOT RENDERED |
| **Company** (Kanban Col 1) | `positioning_advice` | N/A | `KanbanCompanyList.tsx` | ❌ NOT RENDERED |
| **Job** (View Jobs Panel) | `relevance_reason` | HARDCODED | `main.py:2750` | ❌ NOT PERSONALIZED |
| **Job** (Shortlist Panel) | `relevance_reason` | Copied from View Jobs | `shortlisted_jobs.job_data` | ❌ Inherited hardcoded value |

---

## 4. Gaps List

### P0 - Critical (User Sees Wrong/Missing Data)

| # | Gap | Location | Impact | Effort |
|---|-----|----------|--------|--------|
| G1 | Job `relevance_reason` is hardcoded to "Active job from company database" | `main.py:2750` | User sees same generic message for ALL jobs | Medium |
| G2 | Company `match_reasons` not rendered in Kanban Column 1 | `KanbanCompanyList.tsx` | User loses context on WHY they saved a company | Low |
| G3 | Company `positioning_advice` not rendered in Kanban Column 1 | `KanbanCompanyList.tsx` | User loses actionable advice on HOW to apply | Low |

### P1 - Important (Missing Functionality)

| # | Gap | Location | Impact | Effort |
|---|-----|----------|--------|--------|
| G4 | No skill-to-job matching for View Jobs | `main.py:2645` | Jobs not personalized to user skills | High |
| G5 | No featured_job selection logic | N/A | User must manually scan all jobs | High |
| G6 | Career intelligence not displayed in Kanban | `KanbanCompanyList.tsx` | User loses skill gap / career path info | Medium |

### P2 - Nice-to-Have

| # | Gap | Location | Impact | Effort |
|---|-----|----------|--------|--------|
| G7 | No job freshness indicator | `KanbanJobsPanel.tsx` | User can't tell how recent jobs are | Low |
| G8 | No application status tracking per job | `shortlisted_jobs` table | User can't track applied/interviewing | Medium |

---

## 5. Minimal Patch Plan

### P0 Fixes (Do First)

#### Patch 1: Render match_reasons in Kanban Column 1 (G2)

**File:** `frontend/components/dashboard/KanbanCompanyList.tsx`
**Lines:** After line 122 (after location)

```tsx
{/* Match Reasons - Why You Fit */}
{company.company_data.match_reasons && company.company_data.match_reasons.length > 0 && (
  <div className="mb-2 bg-blue-50 border border-blue-200 rounded p-2">
    <div className="text-xs font-medium text-blue-700 mb-1">Why you fit:</div>
    {company.company_data.match_reasons.slice(0, 2).map((reason, idx) => (
      <div key={idx} className="text-xs text-blue-600">• {reason}</div>
    ))}
  </div>
)}
```

#### Patch 2: Render positioning_advice in Kanban Column 1 (G3)

**File:** `frontend/components/dashboard/KanbanCompanyList.tsx`
**Lines:** After match_reasons block

```tsx
{/* Positioning Advice - How to Apply */}
{company.company_data.positioning_advice && company.company_data.positioning_advice.length > 0 && (
  <div className="mb-2 bg-green-50 border border-green-200 rounded p-2">
    <div className="text-xs font-medium text-green-700 mb-1">How to position:</div>
    {company.company_data.positioning_advice.slice(0, 2).map((advice, idx) => (
      <div key={idx} className="text-xs text-green-600">• {advice}</div>
    ))}
  </div>
)}
```

#### Patch 3: Generate personalized job relevance_reason (G1)

**File:** `backend/main.py`
**Lines:** Replace line 2750

**Option A: Quick fix (use company match_reasons)**
```python
# Get match_reasons from saved company context if available
company_match_reasons = search_context.get("match_reasons", []) if search_context else []
relevance_reason = company_match_reasons[0] if company_match_reasons else "Active job from company database"

formatted_jobs.append({
    ...
    "relevance_reason": relevance_reason
})
```

**Option B: Full fix (compute job-specific relevance)**
Create new function `_compute_job_relevance()` in `main.py`:
```python
def _compute_job_relevance(job: Dict, user_profile: Dict, search_context: Dict) -> str:
    """Compute personalized relevance reason for a specific job."""
    job_title = job.get("title", "")
    user_skills = user_profile.get("skills", [])
    target_role = user_profile.get("target_role", "")

    # Simple keyword matching
    if target_role and target_role.lower() in job_title.lower():
        return f"Matches your target role: {target_role}"

    # Skill match
    job_text = f"{job_title} {job.get('requirements', '')}".lower()
    matching_skills = [s for s in user_skills if s.lower() in job_text]
    if matching_skills:
        return f"Uses your skills: {', '.join(matching_skills[:3])}"

    return "Active job from company database"
```

---

### P1 Fixes (Do After P0)

#### Patch 4: Pass user_profile to View Jobs endpoint (G4)

**Backend:** Modify `get_company_jobs_with_context()` to fetch user profile and pass to `_compute_job_relevance()`.

#### Patch 5: Add career_intelligence to Kanban Column 1 (G6)

**Frontend:** Add collapsible section showing skill gaps and recommended next steps.

---

## 6. Matches "Save" Button Analysis

The "Save" button in the Matches tab (Browse/Matches view) uses a **different code path** than the Chat save:

| Aspect | Chat Save | Matches Save |
|--------|-----------|--------------|
| **Component** | `ChatInterface.tsx` | `OpportunityCard.tsx` (in Matches panel) |
| **Data Source** | Chat enrichment (LLM-generated match_reasons) | Browse enrichment (`company_enrichment_service.py`) |
| **Endpoint** | Same: `/api/companies/save` | Same: `/api/companies/save` |
| **Data Preserved** | `match_reasons` from chat state | `match_reasons` from browse enrichment |

Both use the same backend endpoint, but the **frontend component that calls it differs**.

For Matches (Browse):
- `OpportunityCard.tsx:27-46` has `getWhyYouFit()` which extracts `opportunity.whyYouFit` or `company.match_reasons[0]`
- This is DISPLAYED in the Matches card, but when saved, the save flow is in `CompaniesPanel.tsx` or wherever the Save button handler lives

**Action needed:** Trace `OpportunityCard.tsx` Save button handler to confirm data flow.

---

## 7. Summary

| Metric | Value |
|--------|-------|
| Total Gaps Found | 8 |
| P0 (Critical) | 3 |
| P1 (Important) | 3 |
| P2 (Nice-to-Have) | 2 |
| Lines of Code to Fix P0 | ~50 |
| Files to Modify for P0 | 2 (`KanbanCompanyList.tsx`, `main.py`) |
