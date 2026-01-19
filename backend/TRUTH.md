# TRUTH.md - What Actually Works vs What Doesn't

**Generated: 2026-01-19**
**Purpose: Single source of truth for /browse and /chat tiering pipeline**

---

## Database Schema Reality

### user_profiles Table

| Field | Type | Example Value | Used By |
|-------|------|---------------|---------|
| `target_role` | str | "Machine Learning Engineer" | Tier A matching |
| `target_location` | str | "London" | Location filtering |
| `target_industry` | str | "Technology" | Industry filtering |
| `resume_skills` | list | ["Quality"] | Tier B matching |
| `working_language_pref` | str | "English" | Language filtering |
| `visa_sponsorship_required` | str | "no" | **NOT USED** |
| `min_salary_fulltime` | int | 83997 | **NOT USED** |
| `target_company_type` | str | "startup" | **NOT USED** |
| `current_role` | str | "Software Engineer" | Profile fallback for target_role |

### Fields That DON'T EXIST (but code references)

| Code Expects | Reality |
|--------------|---------|
| `skills` | Use `resume_skills` instead |
| `location` | Use `target_location` instead |
| `career_level` | **DOESN'T EXIST** - field is NULL in all profiles |
| `career_level_key` | **DOESN'T EXIST** |
| `target_country` | **DOESN'T EXIST** |

### companies Table

| Field | Contains |
|-------|----------|
| `location` | Company HQ location |
| `location_key` | Ontology-mapped location |
| `required_skills` | PredictLeads Keywords (NOT real skills!) |
| `skill_ids` | Ontology-mapped skill IDs |
| `industry` | Company industry |
| `industry_key` | Ontology-mapped industry |
| `working_language` | Company working language |

### jobs Table

| Field | Contains |
|-------|----------|
| `title` | Job title |
| `location` | Job location |
| `required_skills` | PredictLeads Keywords (NOT real skills!) |
| `seniority` | Job level |
| `language` | Job language requirement |
| `salary_min` / `salary_max` | Salary range |

---

## What Actually Works

### Tier A (Role Match) - WORKS

| Step | Status | Details |
|------|--------|---------|
| Load target_role from profile | ✅ | `user_profile.get("target_role")` |
| Match against job titles | ✅ | Uses ontology for fuzzy matching |
| Count role matches | ✅ | `role_match_job_count` |
| Display badge | ✅ | "1 job for Machine Learning Engineer" |

### Tier B (Skills Match) - NOW FIXED

| Step | Status | Details |
|------|--------|---------|
| Load skills from profile | ✅ FIXED | Now uses `resume_skills` (was broken: looked for `skills`) |
| Match against job required_skills | ⚠️ | `required_skills` contains PredictLeads Keywords, NOT real skills |
| Count skills matches | ✅ | `skills_match_job_count` |
| Display badge | ✅ | "3 jobs using Python" |

**WARNING**: Skills matching compares user's `resume_skills` against job's `required_skills`, but job `required_skills` contains PredictLeads Keywords (tags like "Internship", "Python") NOT parsed skills from job descriptions.

### Tier C (No Match) - WORKS

| Step | Status | Details |
|------|--------|---------|
| No role or skills match | ✅ | Falls through to Tier C |
| Display badge | ✅ | "No active listings" or "Hiring, different roles" |

---

## Intentionally Removed Features

### Level Filtering - REMOVED

**Reason**: `career_level` field doesn't exist in `user_profiles`. Not needed for MVP.

### Country Filtering - REMOVED

**Reason**: `target_country` field doesn't exist in `user_profiles`. Not needed for MVP.

---

## What Is NOT IMPLEMENTED (Future Features)

### 1. Visa Filtering - NOT IMPLEMENTED

**Problem**: `visa_sponsorship_required` exists in profile but is never used.

**Result**: Users who need visa sponsorship see all jobs, including those that don't sponsor.

### 4. Salary Filtering - NOT IMPLEMENTED

**Problem**: `min_salary_fulltime` exists in profile, jobs have `salary_min`/`salary_max`, but no filtering exists.

**Result**: Users with salary requirements see all jobs regardless of pay.

### 5. Company Type Filtering - NOT IMPLEMENTED

**Problem**: `target_company_type` exists in profile but is never used.

**Result**: Users who want "startup" see enterprise companies too.

---

## Field Mapping Reference

### Correct Mappings (Use These)

| Purpose | Profile Field | Code Should Use |
|---------|---------------|-----------------|
| User's target role | `target_role` | `profile.get("target_role")` |
| User's target location | `target_location` | `profile.get("target_location")` |
| User's target industry | `target_industry` | `profile.get("target_industry")` |
| User's skills | `resume_skills` | `profile.get("resume_skills")` |
| User's language | `working_language_pref` | `profile.get("working_language_pref")` |

### Wrong Mappings (Don't Use These)

| Code Uses | Should Use Instead |
|-----------|-------------------|
| `profile.get("skills")` | `profile.get("resume_skills")` |
| `profile.get("location")` | `profile.get("target_location")` |
| `profile.get("career_level")` | **FIELD DOESN'T EXIST** |
| `profile.get("career_level_key")` | **FIELD DOESN'T EXIST** |
| `profile.get("target_country")` | **FIELD DOESN'T EXIST** |

---

## /browse Endpoint Flow (Actual)

```
1. Frontend: GET /api/companies/browse?limit=10&enrich=true
   - Auth header: Bearer <JWT>
   - Optional: &industry=X, &sort=Y, &search=Z

2. Backend: Load profile from database
   - Uses: target_role, target_location, target_industry, resume_skills, working_language_pref

3. Company Retrieval
   - Filter by: industry_key, location_key (if specified)
   - Returns: ~20 companies

4. Job Fetching
   - Fetch jobs for companies (limit 1000)
   - Fields: id, company_id, title, required_skills, seniority, location, language

5. Fact Filtering (PARTIALLY WORKING)
   - Language: ✅ Filters jobs by working_language_pref
   - Level: ❌ BROKEN - career_level doesn't exist
   - Location: ✅ Filters onsite jobs by target_location

6. Tiering
   - Tier A: Job title matches target_role (ontology fuzzy match)
   - Tier B: Job required_skills overlap with resume_skills (2+ matches)
   - Tier C: No matches

7. Response
   - Companies sorted: Tier A first, then B, then C
   - Each company has: tier, tier_reason, role_match_job_count, skills_match_job_count
```

---

## /chat Endpoint Flow (Actual)

Same as /browse, but:
1. Profile loaded from checkpoint state (NOW FIXED: loads fresh from DB)
2. Query can override profile fields (explicit > profile fallback)
3. Intent extraction determines if search is needed

---

## Files Modified in This Session

| File | Change |
|------|--------|
| `services/tiering/company_tiering_service.py:1072-1075` | Fixed `skills` → `resume_skills`, `location` → `target_location` |
| `services/search/core_search_service.py:198-205` | Fixed `skills` → `resume_skills` |
| `services/search/job_matching_service.py` | Fixed all `skills` → `resume_skills` |
| `services/conversation/response_service.py:409-417` | Fixed `skills` → `resume_skills` |
| `routes/chat_routes.py:391-403` | Added fresh profile load from DB |

---

## What Needs to Be Done

### Future Features (When Needed)

1. **Visa filtering**: Filter jobs based on `visa_sponsorship_required`
2. **Salary filtering**: Filter jobs based on `min_salary_fulltime` vs `job.salary_min`
3. **Company type filtering**: Filter companies based on `target_company_type`

### Documentation Notes

1. `job.required_skills` is PredictLeads Keywords (tags), NOT real parsed skills
2. Level filtering and country filtering intentionally removed (not needed for MVP)

---

## Test Commands

### Verify profile field names:
```bash
cd backend && source venv/bin/activate
python -c "
from supabase import create_client
import os
from dotenv import load_dotenv
load_dotenv()
client = create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_ROLE_KEY'))
result = client.table('user_profiles').select('*').limit(1).execute()
print([k for k in result.data[0].keys() if result.data[0][k]])
"
```

### Verify tiering works:
```bash
cd backend && source venv/bin/activate
python -c "
import asyncio
from services.search.core_search_service import execute_core_search, CoreSearchInput

async def test():
    result = await execute_core_search(
        search_input=CoreSearchInput(raw_fields={'target_industry': 'technology'}),
        mode='browse',
        user_profile={'target_role': 'Machine Learning Engineer', 'resume_skills': ['Python'], 'target_location': 'London'},
        limit=5,
        thread_id='test'
    )
    for c in result.companies:
        print(f\"{c['name']}: Tier {c['tier']} - {c['tier_reason']}\")

asyncio.run(test())
"
```
