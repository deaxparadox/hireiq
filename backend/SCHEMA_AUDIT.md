# SCHEMA_AUDIT.md - user_profiles Field Mapping Audit

**Generated: 2026-01-19**
**Purpose: Single source of truth for field names across DB, Frontend, and Backend**

---

## 1. Database Schema (Actual Supabase Columns)

Queried from `user_profiles` table:

| Column Name | Type | Populated? | Description |
|-------------|------|------------|-------------|
| `id` | str | YES | Profile UUID |
| `user_id` | str | YES | User UUID (FK) |
| `created_at` | str | YES | Timestamp |
| `updated_at` | str | YES | Timestamp |
| `last_active` | str | YES | Timestamp |
| `last_sync` | str | YES | Timestamp |
| `sync_version` | int | YES | Version number |
| `role` | str | YES | User role (user/admin) |
| `profile_completeness` | float | YES | Completion percentage |
| **Career Goal Fields** |
| `target_role` | str | YES | Target job title |
| `target_industry` | str | YES | Target industry |
| `target_company_type` | str | 1/2 | Preferred company type |
| `target_location` | str | YES | Preferred work location |
| `current_role` | str | YES | Current job title |
| **Compensation Fields** |
| `min_salary_fulltime` | int | 1/2 | Min salary (full-time) |
| `min_salary_parttime` | int | NO | Min salary (part-time) |
| **Availability Fields** |
| `availability_to_start` | str | 1/2 | When can start |
| `preferred_hours_per_week` | int | 1/2 | Hours per week |
| **Requirements Fields** |
| `visa_sponsorship_required` | str | 1/2 | Needs visa sponsorship |
| `working_language_pref` | str | YES | Preferred work language |
| **Career Priorities (1-5)** |
| `purpose_culture_priority` | str | 1/2 | Purpose & culture |
| `diversity_inclusion_priority` | str | 1/2 | D&I importance |
| `career_growth_priority` | str | 1/2 | Growth importance |
| `work_life_balance_priority` | str | 1/2 | WLB importance |
| `tech_stack_priority` | str | 1/2 | Tech stack importance |
| `location_flexibility_priority` | str | 1/2 | Location flexibility |
| **Soft Skills** |
| `communication_style` | str | 1/2 | Communication approach |
| `teamwork_leadership` | str | 1/2 | Team/leadership style |
| `adaptability_creativity` | str | 1/2 | Adaptability traits |
| `personality_type` | str | 1/2 | Personality type |
| **Resume Fields** |
| `resume_full_name` | str | 1/2 | Full name from resume |
| `resume_email` | str | 1/2 | Email from resume |
| `resume_education` | list | 1/2 | Education history |
| `resume_work_experience` | list | NO | Work experience |
| `resume_skills` | list | 1/2 | Skills from resume |
| `resume_certifications` | list | NO | Certifications |
| **Unused/Empty** |
| `confidence_scores` | dict | NO | Never populated |

---

## 2. Frontend ProfileData Interface

From `frontend/types/index.ts`:

```typescript
export interface ProfileData {
  // Career Goal fields - MATCH DB
  target_role?: string;
  target_industry?: string;
  target_company_type?: string;
  target_location?: string;

  // Compensation fields - MATCH DB
  min_salary_fulltime?: number | string;
  min_salary_parttime?: number | string;

  // Availability fields - MATCH DB
  availability_to_start?: string;
  preferred_hours_per_week?: number | string;

  // Requirements fields - MATCH DB
  visa_sponsorship_required?: string;
  working_language_pref?: string;

  // Career Priorities - MATCH DB
  purpose_culture_priority?: number;
  diversity_inclusion_priority?: number;
  career_growth_priority?: number;
  work_life_balance_priority?: number;
  tech_stack_priority?: number;
  location_flexibility_priority?: number;

  // Soft Skills - MATCH DB
  communication_style?: string;
  teamwork_leadership?: string;
  adaptability_creativity?: string;
  personality_type?: string;

  // Resume fields - MATCH DB
  current_role?: string;
  resume_full_name?: string;
  resume_email?: string;
  resume_education?: string;
  resume_work_experience?: string;
  resume_skills?: string;  // Note: DB stores as list, frontend as string
  resume_certifications?: string;
}
```

**Frontend ↔ Database Alignment: GOOD**

---

## 3. Backend Field Usage

### Fields Used in /browse Flow

| Location | Field Used | DB Column | Status |
|----------|------------|-----------|--------|
| `companies_routes.py:479` | `profile.get("target_industry")` | `target_industry` | ✅ CORRECT |
| `companies_routes.py:486` | `profile.get("target_location")` | `target_location` | ✅ CORRECT |
| `companies_routes.py:487` | `profile.get("target_company_type")` | `target_company_type` | ✅ CORRECT |
| `companies_routes.py:488` | `profile.get("target_role")` | `target_role` | ✅ CORRECT |
| `companies_routes.py:490` | `profile.get("career_level")` | **DOESN'T EXIST** | ⚠️ Returns None |
| `companies_routes.py:491` | `profile.get("working_languages")` | **DOESN'T EXIST** | ⚠️ Returns None |
| `companies_routes.py:493` | `profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `core_search_service.py:184` | `profile.get("target_role")` | `target_role` | ✅ CORRECT |
| `core_search_service.py:192` | `profile.get("profession")` | **DOESN'T EXIST** | ⚠️ Returns None |
| `core_search_service.py:201` | `profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `core_search_service.py:209` | `profile.get("career_level")` | **DOESN'T EXIST** | ⚠️ Returns None |

### Fields Used in /chat Flow

| Location | Field Used | DB Column | Status |
|----------|------------|-----------|--------|
| `context.py:301` | `user_profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `context.py:380` | `user_profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `context.py:429` | `user_profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `context.py:508` | `user_profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `utils.py:159` | `profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `enrichment.py:525-527` | `profile_field_map` mapping | Correct mapping | ✅ CORRECT |

### Fields Used in Tiering

| Location | Field Used | DB Column | Status |
|----------|------------|-----------|--------|
| `company_tiering_service.py:632` | `user_profile.get("target_role")` | `target_role` | ✅ CORRECT |
| `company_tiering_service.py:680` | `user_profile.get("working_language_pref")` | `working_language_pref` | ✅ CORRECT |
| `company_tiering_service.py:681` | `user_profile.get("target_location")` | `target_location` | ✅ CORRECT |
| `company_tiering_service.py:1071` | `user_profile.get("target_role")` | `target_role` | ✅ CORRECT |
| `company_tiering_service.py:1073` | `user_profile.get("resume_skills")` | `resume_skills` | ✅ CORRECT |
| `company_tiering_service.py:1075` | `user_profile.get("target_location")` | `target_location` | ✅ CORRECT |

---

## 4. Fields That DON'T EXIST in Database

Code references these but they return `None`:

| Code References | Reality | Impact |
|-----------------|---------|--------|
| `career_level` | **DOESN'T EXIST** | Level filtering disabled (OK) |
| `career_level_key` | **DOESN'T EXIST** | Level filtering disabled (OK) |
| `target_country` | **DOESN'T EXIST** | Country filtering disabled (OK) |
| `working_languages` | **DOESN'T EXIST** | Uses `working_language_pref` instead |
| `profession` | **DOESN'T EXIST** | Falls through to None |
| `skills` | **DOESN'T EXIST** | Fixed: Use `resume_skills` |
| `location` | **DOESN'T EXIST** | Fixed: Use `target_location` |

---

## 5. Correct Field Mappings (Canonical Reference)

### For User Skills
```python
# CORRECT
profile.get("resume_skills")

# WRONG - field doesn't exist
profile.get("skills")
```

### For User Location
```python
# CORRECT
profile.get("target_location")

# WRONG - field doesn't exist
profile.get("location")
```

### For User Language
```python
# CORRECT
profile.get("working_language_pref")

# WRONG - field doesn't exist
profile.get("working_languages")
profile.get("language")
```

### For User Level
```python
# FIELD DOESN'T EXIST - Level filtering intentionally removed
# profile.get("career_level")  # Returns None
```

---

## 6. Fields Used in Tiering (Critical Path)

These are the fields that **ACTUALLY MATTER** for `/browse` and `/chat` tiering:

| Field | DB Column | Used For |
|-------|-----------|----------|
| `target_role` | `user_profiles.target_role` | Tier A: Role matching |
| `resume_skills` | `user_profiles.resume_skills` | Tier B: Skills matching |
| `target_location` | `user_profiles.target_location` | Location filtering |
| `working_language_pref` | `user_profiles.working_language_pref` | Language filtering |
| `target_industry` | `user_profiles.target_industry` | Industry filtering |

---

## 7. Verification Queries

### Check actual profile data:
```bash
cd backend && source venv/bin/activate
python -c "
from supabase import create_client
import os
from dotenv import load_dotenv
load_dotenv()
client = create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_ROLE_KEY'))
result = client.table('user_profiles').select('target_role, resume_skills, target_location, working_language_pref, target_industry').limit(2).execute()
for p in result.data:
    print(p)
"
```

### Check field used in tiering:
```bash
grep -r "user_profile.get\|profile.get" backend/services/tiering/ | grep -v ".pyc"
```

---

## 8. Summary

### ✅ WORKING (Correctly Mapped)
- `target_role` → Tier A role matching
- `resume_skills` → Tier B skills matching
- `target_location` → Location filtering
- `working_language_pref` → Language filtering
- `target_industry` → Industry filtering
- `target_company_type` → Company type filtering (future)

### ⚠️ HARMLESS (Return None, No Impact)
- `career_level` → Level filtering disabled
- `profession` → Not used in tiering
- `working_languages` → Falls back to working_language_pref

### ✅ FRONTEND ↔ DB ALIGNMENT
All fields in ProfileModal.tsx match database column names exactly.

---

*Generated: 2026-01-19*
*Audit Status: COMPLETE*
