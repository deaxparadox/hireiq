# PredictLeads → Supabase Data Reconciliation Report

**Date**: 2026-01-17
**Source**: `PredictLeads_EnrichedReport_19.12.2025.xlsx`
**Sample Size**: 100 rows per sheet
**Ingestion Code**: `/Users/amritabhui/Desktop/company-enrichment-tool/src/providers/predictleads_xlsx/`

---

## Executive Summary

This audit reconciles PredictLeads Excel data against what exists in Supabase, tracing through the actual ingestion pipeline to identify gaps.

### Critical Findings

| Finding | Severity | Impact |
|---------|----------|--------|
| `Job Language` available but NOT in data model | **CRITICAL** | Language filtering falls back to company-level |
| `Description` NOT used for skills extraction | **HIGH** | `required_skills` contains Keywords tags, not real skills |
| `Technology Detections` sheet ignored | **MEDIUM** | `tech_stack` not populated from PredictLeads |
| `O*NET` occupation codes dropped | **MEDIUM** | Standardized role taxonomy unavailable |

---

## Part 1: Excel Structure

### Sheets in PredictLeads Excel (9 total)

| Sheet | Columns | Ingested? | Notes |
|-------|---------|-----------|-------|
| Report | 3 | NO | Summary sheet |
| Companies | 21 | YES (fallback) | Basic company data |
| Extended Companies | 43 | **YES** | Primary company source |
| Job Openings | 21 | **YES** | Primary job source |
| News Events | 19 | NO | Ignored |
| Financing Events | 11 | NO | Ignored |
| Technology Detections | 16 | NO | **Gap** - could populate tech_stack |
| Connections | 16 | NO | Ignored |
| Similar Companies | 10 | NO | Could enable discovery |

---

## Part 2: Job Openings Reconciliation

### Excel Columns (21 total)

| # | Excel Column | Classification | Mapped To | Used In App | Notes |
|---|--------------|----------------|-----------|-------------|-------|
| 1 | Website Domain | COMPANY_FACT | company_id (lookup) | Tiering | Maps to company FK |
| 2 | Ticker | COMPANY_FACT | - | - | 99% NULL, dropped |
| 3 | Job Opening Title | JOB_FACT | `title` | Tiering (ROLE) | Critical |
| 4 | Job Opening URL | JOB_FACT | `source_url` | Display | Mapped |
| 5 | First Seen At | JOB_FACT | `posted_at` | Display | Mapped |
| 6 | Last Seen At | JOB_FACT | `last_seen_at` | Filtering | Mapped |
| 7 | Location | JOB_FACT | `location` | Filtering | Critical |
| 8 | Location Data | JOB_FACT | (fallback for location) | - | JSON structure dropped |
| 9 | Category | JOB_FACT | - | - | **DROPPED** - could help role matching |
| 10 | Seniority | JOB_FACT | `seniority` | Filtering | Mapped |
| 11 | Keywords | JOB_FACT | `required_skills` | Tiering (SKILLS) | **MISNAMED** - not actual skills |
| 12 | Description | JOB_FACT | - | - | **DROPPED** - critical gap |
| 13 | Salary | JOB_FACT | (fallback) | Display | String format |
| 14 | Salary Data | JOB_FACT | `salary_min`, `salary_max`, `currency` | Future filtering | Parsed from JSON |
| 15 | Contract Types | JOB_FACT | `employment_type` | Display | Mapped |
| 16 | Job Status | JOB_FACT | `status` | Filtering | Mapped |
| 17 | Job Language | JOB_FACT | - | - | **NOT IN MODEL** - critical gap |
| 18 | Job Last Processed At | METADATA | - | - | Correctly dropped |
| 19 | O*NET Code | JOB_FACT | - | - | **DROPPED** - occupation code |
| 20 | O*NET Family | JOB_FACT | - | - | **DROPPED** - occupation family |
| 21 | O*NET Occupation Name | JOB_FACT | - | - | **DROPPED** - occupation title |

### Supabase Jobs Table (17 columns)

```
company_id, confidence_scores, currency, data_sources, employment_type, id,
last_seen_at, location, posted_at, required_skills, salary_max, salary_min,
seniority, source, source_url, status, title
```

### Jobs Gap Analysis

| Gap Type | Column | Impact |
|----------|--------|--------|
| **IN EXCEL, NOT IN SUPABASE** | `Job Language` | Filtering relies on company-level fallback |
| **IN EXCEL, NOT IN SUPABASE** | `Category` | Could assist role matching |
| **IN EXCEL, NOT IN SUPABASE** | `Description` | No actual skills extraction possible |
| **IN EXCEL, NOT IN SUPABASE** | `O*NET Code/Family/Name` | Standardized occupation taxonomy lost |
| **IN EXCEL, NOT IN SUPABASE** | `Location Data` (structured) | Only string location stored |
| **IN SUPABASE, MISUSED** | `required_skills` | Contains Keywords tags, not real skills |

---

## Part 3: Companies Reconciliation

### Excel Columns (Extended Companies - 43 total)

| # | Excel Column | Classification | Mapped To | Used In App | Notes |
|---|--------------|----------------|-----------|-------------|-------|
| 1 | Website Domain | COMPANY_FACT | `website` | Lookup key | Primary identifier |
| 2 | Company Name | COMPANY_FACT | `name` | Display | Mapped |
| 3 | Friendly Company Name | DERIVED | - | - | Dropped |
| 4 | Redirects to Website Domain | METADATA | - | - | Correctly dropped |
| 5 | Meta Title | COMPANY_FACT | - | - | Dropped |
| 6 | Meta Description | COMPANY_FACT | - | - | Dropped |
| 7 | Description | COMPANY_FACT | `description` | Display | Mapped |
| 8 | Description Short | DERIVED | - | - | Dropped |
| 9 | Country | COMPANY_FACT | (in location) | Filtering | Embedded |
| 10 | Location Data | COMPANY_FACT | `location` | Filtering | String only |
| 11 | Ticker | COMPANY_FACT | - | - | Dropped |
| 12 | Language | COMPANY_FACT | `working_language` | **Filtering** | Critical |
| 13 | Parent Company Domain | COMPANY_FACT | - | - | **Dropped** - discovery gap |
| 14 | Subsidiary Company Domains | COMPANY_FACT | - | - | **Dropped** - discovery gap |
| 15 | Lookalike Company Domains | DERIVED | - | - | **Dropped** - discovery gap |
| 16 | LinkedIn Associated Members | COMPANY_FACT | - | - | Dropped |
| 17 | LinkedIn Logo | COMPANY_FACT | `logo_url` | Display | Mapped |
| 18 | LinkedIn Slogan | COMPANY_FACT | - | - | Dropped |
| 19 | LinkedIn Description | COMPANY_FACT | - | - | Uses general description |
| 20 | LinkedIn URL | COMPANY_FACT | - | - | Could be in career_page_urls |
| 21 | Employees Min | COMPANY_FACT | `employee_count` | Future | Range collapsed |
| 22 | Employees Max | COMPANY_FACT | `employee_count` | Future | Range collapsed |
| 23 | Employees Sources | METADATA | - | - | Correctly dropped |
| 24 | LinkedIn Industry | COMPANY_FACT | `industries`, `industry_key` | Filtering | Mapped |
| 25 | LinkedIn Company Type | COMPANY_FACT | `company_type` | Display | Mapped |
| 26 | LinkedIn Headquarters | COMPANY_FACT | `location` | Filtering | Mapped |
| 27 | LinkedIn Founded | COMPANY_FACT | `founded` | Display | Mapped |
| 28 | LinkedIn Funding Price | COMPANY_FACT | - | - | See funding_status |
| 29 | LinkedIn Funding Last Round Date | COMPANY_FACT | - | - | Dropped |
| 30 | LinkedIn Funding Last Round Stage | COMPANY_FACT | `funding_status` | Display | Simplified |
| 31 | LinkedIn Crunchbase URL | METADATA | - | - | Correctly dropped |
| 32 | LinkedIn Ticker | COMPANY_FACT | - | - | Duplicate |
| 33 | LinkedIn Specialties | COMPANY_FACT | - | - | Could map to skills |
| 34 | LinkedIn Stats | METADATA | - | - | Correctly dropped |
| 35 | NAICS Codes | COMPANY_FACT | - | - | **Dropped** - standardized codes |
| 36 | Revenue range | COMPANY_FACT | `revenue_band` | Display | Mapped |
| 37 | Revenue range data | COMPANY_FACT | - | - | Structured range dropped |
| 38 | Job Openings (count) | DERIVED | `active_job_count` | Display | Mapped |
| 39 | Technology Detections (count) | DERIVED | - | - | Count only |
| 40 | News Events (count) | DERIVED | - | - | Count only |
| 41 | Connections (count) | DERIVED | - | - | Count only |
| 42 | Financing Events (count) | DERIVED | - | - | Count only |
| 43 | Similar Companies (count) | DERIVED | - | - | Count only |

### Supabase Companies Table (36 columns)

```
active_job_count, career_level_key, career_page_urls, company_type, confidence_scores,
created_at, culture_keywords, data_sources, description, diversity_inclusion,
employee_count, founded, funding_status, id, industries, industry_key, language_keys,
location, location_key, logo_url, name, perks, profession_keys, recent_layoffs,
required_skills, revenue_band, review_scores, salary_ranges, skill_ids,
skills_signal_strength, tech_stack, updated_at, visa_sponsorship, website,
work_env_type, working_language
```

### Companies Gap Analysis

| Gap Type | Column | Impact |
|----------|--------|--------|
| **IN EXCEL, NOT IN SUPABASE** | `NAICS Codes` | Standardized industry codes lost |
| **IN EXCEL, NOT IN SUPABASE** | `Parent Company Domain` | Discovery feature gap |
| **IN EXCEL, NOT IN SUPABASE** | `Subsidiary Company Domains` | Discovery feature gap |
| **IN EXCEL, NOT IN SUPABASE** | `Lookalike Company Domains` | Discovery feature gap |
| **IN EXCEL, NOT IN SUPABASE** | `LinkedIn Specialties` | Could enhance skills matching |
| **IN SUPABASE, NO SOURCE** | `career_level_key` | 100% NULL - no PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `profession_keys` | 100% NULL - no PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `visa_sponsorship` | No PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `work_env_type` | No PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `diversity_inclusion` | No PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `perks` | No PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `culture_keywords` | No PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `recent_layoffs` | No PredictLeads source |
| **IN SUPABASE, NO SOURCE** | `tech_stack` | Technology Detections sheet NOT read |

---

## Part 4: Ingestion Pipeline Analysis

### Source Code Location
```
/Users/amritabhui/Desktop/company-enrichment-tool/src/providers/predictleads_xlsx/
├── __init__.py
├── company_mapper.py   # Maps Excel → CanonicalCompany
├── ingestion.py        # Orchestrates sheet reading
└── job_mapper.py       # Maps Excel → CanonicalJob
```

### Sheets Read During Ingestion

| Sheet | Read? | Handler |
|-------|-------|---------|
| Extended Companies | YES | `ingestion.py:165` |
| Companies | YES (fallback) | `ingestion.py:163` |
| Job Openings | YES | `ingestion.py:293` |
| Technology Detections | **NO** | Not referenced |
| News Events | **NO** | Not referenced |
| Financing Events | **NO** | Not referenced |
| Connections | **NO** | Not referenced |
| Similar Companies | **NO** | Not referenced |

### CanonicalJob Model (what fields exist)

```python
# From canonical_job.py - NO language field!
class CanonicalJob(BaseModel):
    id: Optional[UUID] = None
    company_id: UUID
    title: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    seniority: Optional[str] = None
    required_skills: Optional[list[str]] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    currency: str = "USD"
    source: str
    source_url: str
    posted_at: Optional[datetime] = None
    status: str = "open"
    last_seen_at: datetime
    # NO language field - by design!
```

### Critical Code: Skills Extraction

```python
# job_mapper.py:276-295
def _extract_skills(self, row: dict) -> Optional[list[str]]:
    """Extract required skills from Keywords field."""
    keywords = self._clean_str(row.get("Keywords"))  # NOT Description!
    ...
```

**Result**: `required_skills` contains PredictLeads Keywords (e.g., "Internship"), NOT actual job skills extracted from Description.

---

## Part 5: Answers to Open Questions

| Question | Answer | Evidence |
|----------|--------|----------|
| Is Job Language intentionally dropped or accidentally? | **INTENTIONALLY** - CanonicalJob model has no language field | `canonical_job.py` - no language field in model |
| Is Description for jobs ever extracted? | **NO** - Skills come from Keywords only | `job_mapper.py:278` - `row.get("Keywords")` |
| Are Technology Detections used to populate tech_stack? | **NO** - Sheet is never read | `ingestion.py` only reads Companies and Job Openings |

---

## Part 6: Visual Summary

```
PredictLeads Excel                    Supabase
═══════════════════                   ═══════════════════

SHEETS READ:
├─ Extended Companies ──────────────► companies table
├─ Job Openings ────────────────────► jobs table

SHEETS IGNORED:
├─ Technology Detections ❌          (tech_stack NOT populated)
├─ News Events ❌
├─ Financing Events ❌
├─ Connections ❌
├─ Similar Companies ❌

JOB FIELDS:
├─ Keywords ────────────────────────► required_skills (MISNAMED!)
├─ Description ❌                    (NOT USED - actual skills lost)
├─ Job Language ❌                   (NOT IN MODEL - filtering broken)
├─ O*NET codes ❌                    (NOT MAPPED - taxonomy lost)
```

---

## Part 7: Recommendations (Read-Only - No Changes Proposed)

This section documents observations only. No schema or code changes are proposed per the audit constraints.

### High Priority Observations

1. **Job Language Gap**: The field exists in Excel with 99% population rate but is not captured. This forces filtering to fall back to company-level `working_language`.

2. **Skills Misuse**: The `required_skills` field contains PredictLeads Keywords tags (often just "Internship"), not actual skills from job descriptions.

3. **Technology Data Unused**: 16 columns of technology detection data are available but the sheet is never read during ingestion.

### Medium Priority Observations

1. **O*NET Taxonomy Lost**: Standardized occupation codes (O*NET Code, Family, Occupation Name) are available but dropped.

2. **NAICS Codes Lost**: Standardized industry codes are available but dropped.

3. **Discovery Data Lost**: Parent/Subsidiary/Lookalike company domains could enable discovery features.

---

*Document generated: 2026-01-17*
*Audit type: Read-only reconciliation*
