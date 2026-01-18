# Database Alignment Analysis

**Date**: 2026-01-18
**Purpose**: Comprehensive analysis of Supabase schema vs ingestion vs backend usage

---

## Executive Summary

| Issue | Severity | Status |
|-------|----------|--------|
| Jobs `language` column exists but NOT fetched in queries | **CRITICAL** | Fix needed |
| Jobs `description` column exists but NOT fetched | **LOW** | Expected (future use) |
| Companies `working_language` vs Jobs `language` duplication | **MEDIUM** | By design (different semantics) |
| 10 crawl4ai columns are 100% NULL | **LOW** | Expected (future enrichment) |
| Jobs query missing salary, employment_type | **MEDIUM** | May affect future features |

---

## Part 1: JOBS Table Analysis

### Current Schema (19 columns)

| Column | Source | Populated? | Fetched in Tiering? | Used in Filtering? |
|--------|--------|------------|---------------------|-------------------|
| `id` | System | ✅ Yes | ✅ Yes | ✅ Yes |
| `company_id` | PredictLeads | ✅ Yes | ✅ Yes | No |
| `title` | PredictLeads | ✅ Yes | ✅ Yes | ✅ Yes |
| `location` | PredictLeads | ✅ Yes | ✅ Yes | ✅ Yes |
| `seniority` | PredictLeads | ✅ Yes | ✅ Yes | ✅ Yes (as level) |
| `required_skills` | PredictLeads Keywords | ✅ Yes | ✅ Yes | No |
| `status` | PredictLeads | ✅ Yes | ✅ Yes | No |
| `posted_at` | PredictLeads | ✅ Yes | ✅ Yes | No |
| `last_seen_at` | PredictLeads | ✅ Yes | ✅ Yes | No |
| `source` | Derived | ✅ Yes | No | No |
| `source_url` | PredictLeads | ✅ Yes | No | No |
| `employment_type` | PredictLeads | ✅ Yes | ❌ **No** | No |
| `salary_min` | PredictLeads | ✅ Yes | ❌ **No** | ✅ Yes (model has it) |
| `salary_max` | PredictLeads | ✅ Yes | ❌ **No** | ✅ Yes (model has it) |
| `currency` | PredictLeads | ✅ Yes | ❌ **No** | No |
| `confidence_scores` | Derived | ✅ Yes | No | No |
| `data_sources` | Derived | ✅ Yes | No | No |
| **`language`** | PredictLeads | ⚠️ **NULL** (not yet ingested) | ❌ **No** | ✅ Yes (model has it) |
| **`description`** | PredictLeads | ⚠️ **NULL** (not yet ingested) | ❌ **No** | No |

### Critical Finding: Jobs Query Gap

**File**: `services/tiering/company_tiering_service.py:889-890`

```python
result = self.supabase.table('jobs').select(
    'id, company_id, title, required_skills, seniority, location, status, posted_at, last_seen_at'
)
```

**Missing columns that ARE used by filtering**:
- `language` - Filter model expects this, but query doesn't fetch it
- `salary_min`, `salary_max` - Filter model has these fields

**Result**: All jobs get `LANGUAGE_UNKNOWN` flag because `job.language` is always None.

---

## Part 2: COMPANIES Table Analysis

### Current Schema (36 columns)

| Column | Source | Populated? | Used in Search/Tiering? | Notes |
|--------|--------|------------|------------------------|-------|
| **Core Identity** |
| `id` | System | ✅ Yes | ✅ Yes | Primary key |
| `name` | PredictLeads | ✅ Yes | ✅ Yes | Display |
| `website` | PredictLeads | ✅ Yes | ✅ Yes | Lookup key |
| `description` | PredictLeads | ✅ Yes | ✅ Yes | Display |
| `location` | PredictLeads | ✅ Yes | ✅ Yes | Filtering |
| `industries` | PredictLeads | ✅ Yes | ✅ Yes | Array |
| `company_type` | PredictLeads | ✅ Yes | ✅ Yes | Display |
| `employee_count` | PredictLeads | ✅ Yes | ✅ Yes | Display |
| `founded` | PredictLeads | ✅ Yes | Display | |
| `funding_status` | PredictLeads | ✅ Yes | Display | JSON |
| `revenue_band` | PredictLeads | ✅ Yes | Display | |
| `logo_url` | PredictLeads | ✅ Yes | Display | |
| `active_job_count` | PredictLeads | ✅ Yes | ✅ Yes | Tier logic |
| `working_language` | PredictLeads | ✅ Yes | ✅ Yes | **Company-level language** |
| **Ontology Keys** |
| `industry_key` | Backfill | ✅ ~95% | ✅ Yes | Search index |
| `location_key` | Backfill | ✅ ~85% | ✅ Yes | Search index |
| `skill_ids` | Backfill | ✅ ~40% | Scoring bonus | +0.06 |
| `language_keys` | Backfill | ⚠️ Low | Scoring bonus | +0.06 |
| `career_level_key` | None | ❌ **100% NULL** | No | DEPRECATED |
| `profession_keys` | None | ❌ **100% NULL** | No | DEPRECATED |
| **Crawl4AI (Future)** |
| `tech_stack` | crawl4ai | ❌ **NULL** | Future | |
| `visa_sponsorship` | crawl4ai | ❌ **NULL** | Future | |
| `work_env_type` | crawl4ai | ❌ **NULL** | Future | |
| `culture_keywords` | crawl4ai | ❌ **NULL** | Future | |
| `perks` | crawl4ai | ❌ **NULL** | Future | |
| `diversity_inclusion` | crawl4ai | ❌ **NULL** | Future | |
| `review_scores` | crawl4ai | ❌ **NULL** | Future | |
| `salary_ranges` | crawl4ai | ❌ **NULL** | Future | |
| `recent_layoffs` | crawl4ai | ❌ **NULL** | Future | |
| `career_page_urls` | crawl4ai | ❌ **NULL** | Future | |
| **Legacy** |
| `required_skills` | LLM-seeded | ⚠️ Some | ❌ Not used | Skills on jobs now |
| `skills_signal_strength` | Derived | ⚠️ Some | No | |
| **Metadata** |
| `confidence_scores` | Derived | ✅ Yes | No | |
| `data_sources` | Derived | ✅ Yes | No | |
| `created_at` | System | ✅ Yes | No | |
| `updated_at` | System | ✅ Yes | No | |

---

## Part 3: Language Field Analysis

### The Duplication Question

| Field | Table | Source | Semantics | Used Where |
|-------|-------|--------|-----------|------------|
| `working_language` | companies | PredictLeads | Company's working language(s) | Search scoring, browse |
| `language` | jobs | PredictLeads | Job-specific language requirement | Filtering (not working yet) |

**These are NOT duplicates** - they have different semantics:
- Company language = "This company operates in English"
- Job language = "This specific job requires Dutch"

A German company might have English as working language but post jobs requiring German.

### Current State (Broken)

```
User wants: English jobs
Company has: working_language = ["English"]  ← Used by job_matching_service
Job has: language = NULL (not fetched)       ← Filter model expects this

Result: Company-level filtering works, job-level filtering is broken
```

### After Re-ingestion + Query Fix

```
User wants: English jobs
Company has: working_language = ["English"]  ← Company-level match
Job has: language = "English"                ← Job-level match (if fetched)

Result: Both levels can be used
```

---

## Part 4: What Will Be Populated After Re-ingestion

### Jobs Table

| Column | Current | After Re-ingestion |
|--------|---------|-------------------|
| `language` | 100% NULL | ~99% populated |
| `description` | 100% NULL | ~99% populated |
| All other columns | Populated | Same |

### Companies Table

| Column | Current | After Re-ingestion |
|--------|---------|-------------------|
| All PredictLeads columns | Populated | Same |
| `career_level_key` | 100% NULL | **Still NULL** (no source) |
| `profession_keys` | 100% NULL | **Still NULL** (no source) |
| crawl4ai columns | 100% NULL | **Still NULL** (needs crawl4ai) |

---

## Part 5: Required Fixes

### Fix 1: Update Jobs Query (CRITICAL)

**File**: `services/tiering/company_tiering_service.py:889-890`

```python
# CURRENT (broken)
result = self.supabase.table('jobs').select(
    'id, company_id, title, required_skills, seniority, location, status, posted_at, last_seen_at'
)

# SHOULD BE
result = self.supabase.table('jobs').select(
    'id, company_id, title, required_skills, seniority, location, status, posted_at, last_seen_at, language, salary_min, salary_max'
)
```

### Fix 2: Re-ingest PredictLeads Data

```bash
cd /Users/amritabhui/Desktop/company-enrichment-tool
source venv/bin/activate
python scripts/ingest_predictleads_xlsx.py "/Users/amritabhui/Downloads/PredictLeads_EnrichedReport_19.12.2025.xlsx"
```

---

## Part 6: Columns That Will NEVER Be Populated from PredictLeads

These require different data sources:

| Column | Required Source | Notes |
|--------|----------------|-------|
| `career_level_key` | None exists | DEPRECATED - consider removal |
| `profession_keys` | None exists | DEPRECATED - consider removal |
| `tech_stack` | crawl4ai | Scrape from careers page |
| `visa_sponsorship` | crawl4ai | Scrape from careers page |
| `work_env_type` | crawl4ai | Scrape from careers page |
| `culture_keywords` | crawl4ai | Scrape from careers page |
| `perks` | crawl4ai | Scrape from careers page |
| `diversity_inclusion` | crawl4ai | Scrape from careers page |
| `review_scores` | crawl4ai | Glassdoor/Indeed APIs |
| `salary_ranges` | crawl4ai | Levels.fyi/Glassdoor |
| `recent_layoffs` | crawl4ai | News APIs |
| `career_page_urls` | crawl4ai | Discovered during scrape |

---

## Part 7: /browse and /chat Alignment Check

### Both Endpoints Use Same Path

```
/browse → browse_service.py → execute_core_search() → company_tiering_service.py
/chat → workflow nodes → execute_core_search() → company_tiering_service.py
```

### Filtering Behavior

| Step | What Happens | Status |
|------|--------------|--------|
| Company search | Finds companies by industry_key, location_key | ✅ Works |
| Job fetch | Gets jobs for companies | ✅ Works |
| Language filter | Checks job.language | ⚠️ **Always NULL** (query doesn't fetch) |
| Level filter | Checks job.seniority | ✅ Works |
| Location filter | Checks job.location | ✅ Works |
| Tier assignment | Based on job matches | ✅ Works |

---

## Summary: Action Items

| Priority | Action | Owner |
|----------|--------|-------|
| **P0** | Update jobs query to fetch `language, salary_min, salary_max` | Backend |
| **P1** | Re-ingest PredictLeads data with new job_mapper.py | Ingestion |
| **P2** | Verify population rates after ingestion | QA |
| **P3** | Implement crawl4ai for future enrichment columns | Future |
| **P3** | Consider deprecating `career_level_key`, `profession_keys` | Cleanup |

---

*Analysis generated: 2026-01-18*
