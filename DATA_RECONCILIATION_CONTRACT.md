# Data Reconciliation Contract

**Date**: 2026-01-17
**Purpose**: Align PredictLeads Excel → Supabase Ingestion → Backend Usage

---

## JOBS TABLE

| Supabase Field | Source | PredictLeads Column | Ingested? | Used in Code? | Status |
|----------------|--------|---------------------|-----------|---------------|--------|
| `id` | Derived | (auto-generated UUID) | YES | YES | ✅ REQUIRED |
| `company_id` | PredictLeads | `Website Domain` → lookup | YES | YES | ✅ REQUIRED |
| `title` | PredictLeads | `Job Opening Title` | YES | YES | ✅ REQUIRED |
| `location` | PredictLeads | `Location` | YES | YES | ✅ REQUIRED |
| `seniority` | PredictLeads | `Seniority` | YES | YES | ✅ REQUIRED |
| `required_skills` | PredictLeads | `Keywords` (MISNAMED) | YES | YES | ✅ REQUIRED - fix source |
| `employment_type` | PredictLeads | `Contract Types` | YES | NO | ⚠️ OPTIONAL |
| `salary_min` | PredictLeads | `Salary Data` (parsed) | YES | NO | ⚠️ OPTIONAL |
| `salary_max` | PredictLeads | `Salary Data` (parsed) | YES | NO | ⚠️ OPTIONAL |
| `currency` | PredictLeads | `Salary Data` (parsed) | YES | NO | ⚠️ OPTIONAL |
| `source` | Derived | hardcoded "predictleads" | YES | YES | ✅ REQUIRED |
| `source_url` | PredictLeads | `Job Opening URL` | YES | NO | ⚠️ OPTIONAL |
| `posted_at` | PredictLeads | `First Seen At` | YES | NO | ⚠️ OPTIONAL |
| `last_seen_at` | PredictLeads | `Last Seen At` | YES | NO | ⚠️ OPTIONAL |
| `status` | PredictLeads | `Job Status` | YES | YES | ✅ REQUIRED |
| `confidence_scores` | Derived | (computed during ingestion) | YES | NO | ⚠️ OPTIONAL |
| `data_sources` | Derived | (computed during ingestion) | YES | NO | ⚠️ OPTIONAL |

### Jobs: NOT INGESTED from PredictLeads (available in Excel)

| PredictLeads Column | Why Not Ingested | Impact |
|---------------------|------------------|--------|
| `Job Language` | No field in CanonicalJob model | Filtering falls back to company-level |
| `Description` | Not mapped | No real skills extraction |
| `Category` | Not mapped | Could help role matching |
| `O*NET Code` | Not mapped | Occupation taxonomy lost |
| `O*NET Family` | Not mapped | Occupation taxonomy lost |
| `O*NET Occupation Name` | Not mapped | Occupation taxonomy lost |

---

## COMPANIES TABLE

| Supabase Field | Source | PredictLeads Column | Ingested? | Used in Code? | Status |
|----------------|--------|---------------------|-----------|---------------|--------|
| `id` | Derived | (auto-generated UUID) | YES | YES | ✅ REQUIRED |
| `name` | PredictLeads | `Company Name` | YES | YES | ✅ REQUIRED |
| `website` | PredictLeads | `Website Domain` | YES | YES | ✅ REQUIRED |
| `description` | PredictLeads | `Description` | YES | YES | ✅ REQUIRED |
| `location` | PredictLeads | `LinkedIn Headquarters` | YES | YES | ✅ REQUIRED |
| `industries` | PredictLeads | `LinkedIn Industry` | YES | YES | ✅ REQUIRED |
| `employee_count` | PredictLeads | `Employees Min/Max` | YES | YES | ✅ REQUIRED |
| `company_type` | PredictLeads | `LinkedIn Company Type` | YES | YES | ✅ REQUIRED |
| `founded` | PredictLeads | `LinkedIn Founded` | YES | YES | ⚠️ OPTIONAL |
| `working_language` | PredictLeads | `Language` | YES | YES | ✅ REQUIRED |
| `logo_url` | PredictLeads | `LinkedIn Logo` | YES | NO | ⚠️ OPTIONAL |
| `funding_status` | PredictLeads | `LinkedIn Funding Last Round Stage` | YES | NO | ⚠️ OPTIONAL |
| `revenue_band` | PredictLeads | `Revenue range` | YES | NO | ⚠️ OPTIONAL |
| `active_job_count` | PredictLeads | `Job Openings` (count) | YES | YES | ✅ REQUIRED |
| `industry_key` | Manual | (added for search indexing) | N/A | YES | ✅ REQUIRED - backfill |
| `location_key` | Manual | (added for search indexing) | N/A | YES | ✅ REQUIRED - backfill |
| `career_level_key` | Manual | (added for search indexing) | N/A | YES | ❌ 100% NULL - no source |
| `profession_keys` | Manual | (added for search indexing) | N/A | YES | ❌ 100% NULL - no source |
| `language_keys` | Manual | (added for search indexing) | N/A | YES | ⚠️ OPTIONAL - scoring bonus |
| `skill_ids` | Manual | (added for search indexing) | N/A | YES | ⚠️ OPTIONAL - scoring bonus |
| `tech_stack` | crawl4ai | (future enrichment) | NO | YES | ⚠️ FUTURE |
| `visa_sponsorship` | crawl4ai | (future enrichment) | NO | YES | ⚠️ FUTURE |
| `work_env_type` | crawl4ai | (future enrichment) | NO | YES | ⚠️ FUTURE |
| `culture_keywords` | crawl4ai | (future enrichment) | NO | NO | ⚠️ FUTURE |
| `perks` | crawl4ai | (future enrichment) | NO | YES | ⚠️ FUTURE |
| `diversity_inclusion` | crawl4ai | (future enrichment) | NO | NO | ⚠️ FUTURE |
| `review_scores` | crawl4ai | (future enrichment) | NO | YES | ⚠️ FUTURE |
| `salary_ranges` | crawl4ai | (future enrichment) | NO | NO | ⚠️ FUTURE |
| `recent_layoffs` | crawl4ai | (future enrichment) | NO | NO | ⚠️ FUTURE |
| `career_page_urls` | crawl4ai | (future enrichment) | NO | NO | ⚠️ FUTURE |
| `required_skills` | LLM-seeded | (legacy - skills on jobs now) | N/A | NO | ❌ LEGACY |
| `skills_signal_strength` | Derived | (computed) | N/A | NO | ⚠️ OPTIONAL |
| `confidence_scores` | Derived | (computed during ingestion) | YES | NO | ⚠️ OPTIONAL |
| `data_sources` | Derived | (computed during ingestion) | YES | NO | ⚠️ OPTIONAL |
| `created_at` | Derived | (auto timestamp) | YES | NO | ⚠️ OPTIONAL |
| `updated_at` | Derived | (auto timestamp) | YES | NO | ⚠️ OPTIONAL |

### Companies: NOT INGESTED from PredictLeads (available in Excel)

| PredictLeads Column | Why Not Ingested | Could Populate |
|---------------------|------------------|----------------|
| `NAICS Codes` | Not mapped | `industry_key` backfill |
| `Parent Company Domain` | Not mapped | Discovery feature |
| `Subsidiary Company Domains` | Not mapped | Discovery feature |
| `LinkedIn Specialties` | Not mapped | `skill_ids` backfill |
| `Technology Detections` (sheet) | Sheet not read | `tech_stack` |

---

## INGESTION FIX LIST (Minimal)

### Priority 1: Fix Misaligned Fields

| Fix | File | Change |
|-----|------|--------|
| `required_skills` source clarity | `job_mapper.py` | Document that Keywords ≠ skills, or rename field |

### Priority 2: Add Missing REQUIRED Fields (if feasible)

| Field | Source Available | Ingestion Change |
|-------|------------------|------------------|
| `industry_key` | `NAICS Codes` in Excel | Map during company ingestion |
| `location_key` | `Location Data` JSON | Parse country/region during ingestion |

### Priority 3: Future Enrichment Boundary

These fields have NO PredictLeads source. Must come from crawl4ai or other APIs:

```
tech_stack, visa_sponsorship, work_env_type, culture_keywords,
perks, diversity_inclusion, review_scores, salary_ranges,
recent_layoffs, career_page_urls
```

---

## SOURCE BOUNDARIES

### PredictLeads Provides:
- Company identity: name, website, description, location, industry
- Company metrics: employee_count, founded, funding, revenue
- Job listings: title, location, seniority, salary, status
- Working language (company-level only)

### PredictLeads Does NOT Provide:
- Job-level language (available in Excel, not ingested)
- Real skills from job descriptions (Description column ignored)
- Tech stack details (Technology Detections sheet ignored)
- Visa sponsorship, work arrangement, culture data

### Manual/Derived Fields:
- `industry_key`, `location_key` - search indexing (need backfill)
- `career_level_key`, `profession_keys` - 100% NULL, no source exists
- `language_keys`, `skill_ids` - scoring accelerators

### Future Enrichment (crawl4ai):
- Tech stack, visa, remote policy, culture, perks, reviews

---

## ACTIONS SUMMARY

| Action | Type | Priority |
|--------|------|----------|
| Document that `required_skills` = PredictLeads Keywords | Documentation | P1 |
| Decide: ingest `Job Language` or accept company-level fallback | Decision | P1 |
| Decide: ingest `Description` for real skills extraction | Decision | P2 |
| Backfill `industry_key` from NAICS Codes | Ingestion | P2 |
| Backfill `location_key` from Location Data JSON | Ingestion | P2 |
| Read Technology Detections sheet for `tech_stack` | Ingestion | P3 |
| Remove or document `career_level_key`, `profession_keys` as unused | Cleanup | P3 |

---

*Contract generated: 2026-01-17*
