# Scoring Simplification - Phase 1 Execution Summary

**Executed:** December 2024
**Status:** Phase 1 Complete

---

## Phase 1: Phantom Field Removal - COMPLETED

### Phantom Fields Deleted (14 fields)

These fields were removed from the codebase as they were never populated in the database:

| # | Field Name | Removed From | Reason |
|---|------------|--------------|--------|
| 1 | `engineering_culture` | models/profile.py (comment only) | Never populated in DB |
| 2 | `functions` | - | Never populated in DB |
| 3 | `career_growth` (text field) | - | Never populated in DB |
| 4 | `skills_fingerprint` | models/profile.py (comment only) | Never populated in DB |
| 5 | `hiring_urgency_indicators` | company_display_service.py, grounded_job_service.py, serper_service.py | Never populated in DB |
| 6 | `overall_sentiment` | company_display_service.py, explainability_service.py, legacy.py | Never populated in DB |
| 7 | `unique_value_props` | company_display_service.py | Never populated in DB |
| 8 | `competitor_intel` | models/profile.py (comment only) | Never populated in DB |
| 9 | `market_position` | company_display_service.py | Never populated in DB |
| 10 | `recent_job_postings` | check_job_data.py (utility script) | Never populated in DB |
| 11 | `headcount_growth_rate` | COMPLETE_WORKFLOW_FLOW.md (doc only) | Never populated in DB |
| 12 | `posting_frequency_30d` | company_display_service.py | Never populated in DB |
| 13 | `layoff_risk_score` | legacy.py (filter removed) | Never populated in DB |
| 14 | `hiring_intent_score` | company_display_service.py, legacy.py (filter removed) | Never populated in DB |
| 15 | `compensation_competitiveness_score` | company_display_service.py | Never populated in DB |

---

## Fields Renamed (2 fields)

| Old Name | New Name | Status | Notes |
|----------|----------|--------|-------|
| `relocation_support` | `visa_sponsorship` | Code updated, DB pending | See "Database Migration Required" below |
| `revenue_growth_rate` | `revenue_band` | Code updated, DB pending | See "Database Migration Required" below |

---

## Database Migration Required

The code now uses the NEW column names. When migrating the database, rename:

| Old Column | New Column | Migration SQL |
|------------|------------|---------------|
| `relocation_support` | `visa_sponsorship` | `ALTER TABLE companies RENAME COLUMN relocation_support TO visa_sponsorship;` |
| `revenue_growth_rate` | `revenue_band` | `ALTER TABLE companies RENAME COLUMN revenue_growth_rate TO revenue_band;` |

**Note:** Until DB migration, queries filtering by `visa_sponsorship` column will not work since the DB column is still named `relocation_support`.

---

## Files Modified in Phase 1

### 1. `backend/services/company_display_service.py`
**Removed:**
- `hiring_urgency_indicators` read (line ~100)
- `market_position` display (line ~345)
- `posting_frequency_30d` display (line ~354)
- `hiring_intent_score` display (line ~358)
- `compensation_competitiveness_score` display (line ~363)
- `overall_sentiment` display (line ~415)
- `unique_value_props` display (line ~453)

**Renamed (no backwards compat):**
- `revenue_growth_rate` -> `revenue_band` (line ~366)

### 2. `backend/services/explainability_service.py`
**Removed:**
- `overall_sentiment` logic (line ~270)

**Renamed (no backwards compat):**
- `relocation_support` -> `visa_sponsorship` (line ~209)
- `revenue_growth_rate` -> `revenue_band` (line ~241)

### 3. `backend/graph/nodes/search/legacy.py`
**Removed:**
- `hiring_intent_score` filter (line ~430)
- `layoff_risk_score` filter (line ~437)
- `overall_sentiment` filter (line ~445)

**Renamed (no backwards compat):**
- `relocation_support` -> `visa_sponsorship` (line ~654)
- `revenue_growth_rate` -> `revenue_band` (line ~688)

### 4. `backend/graph/nodes/search/scoring.py`
**Renamed (no backwards compat):**
- `relocation_support` -> `visa_sponsorship` (line ~164)
- `revenue_growth_rate` -> `revenue_band` (line ~198)

### 5. `backend/services/grounded_job_service.py`
**Removed:**
- `hiring_urgency_indicators` write (line ~216)

### 6. `backend/services/serper_service.py`
**Removed:**
- `hiring_urgency_indicators` write (line ~646)

### 7. `backend/graph/nodes/search/strategies/filters.py`
**Note:** Still uses `relocation_support` for database query - update when DB is migrated

---

## LLM Prompt Verification

The `LLM_GENERATION_BASE_PROMPT` in `backend/graph/nodes/search/config.py` was verified to be clean.

**Fields requested by LLM (correct):**
- name, description, website, founded
- industries, location, company_type, employee_count
- work_env_type, working_language, culture_keywords, perks
- visa_sponsorship (renamed correctly)
- tech_stack, active_job_count

**Phantom fields NOT in prompt (correct):**
- engineering_culture, functions, career_growth, skills_fingerprint
- hiring_urgency_indicators, overall_sentiment, unique_value_props
- competitor_intel, market_position, recent_job_postings
- headcount_growth_rate, posting_freq_30d, layoff_risk_score
- revenue_growth_rate

---

## Next Steps

### Phase 2: Simplify Scoring Logic (Not Yet Started)
- Replace 14-dimension system with simple scoring based on real data
- Files to modify: `scoring.py`, `config.py`
- See `docs/SCORING_SIMPLIFICATION_PLAN.md` for details

### Phase 3: Remove Scoring Infrastructure (Optional)
- Evaluate if scoring adds value
- Potentially delete `scoring.py`, `ranking/` directory
- See `docs/SCORING_SIMPLIFICATION_PLAN.md` for details

### Database Migration (After All Phases)
- Rename column: `relocation_support` -> `visa_sponsorship`
- Rename column: `revenue_growth_rate` -> `revenue_band`
- Delete 19 phantom columns listed in SCORING_SIMPLIFICATION_PLAN.md
- Update `filters.py` line 178 after migration

---

## Testing Checklist

- [ ] Server starts without errors
- [ ] `/health` endpoint returns healthy
- [ ] `/chat` endpoint returns companies without phantom fields
- [ ] `/api/companies/browse` endpoint works
- [ ] Company cards display correctly in frontend
- [ ] No errors in server logs related to missing fields

---

*This document tracks the execution of the Scoring Simplification Plan Phase 1.*
