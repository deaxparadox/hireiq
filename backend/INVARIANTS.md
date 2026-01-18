# System Invariants

> This document is the authoritative contract for the Career Advisor system.
> Any code that violates these invariants is a bug.

---

## 1. Table Responsibilities

### `companies` table
| What it stores | What it MUST NOT store |
|----------------|------------------------|
| Immutable company facts (name, location, industry) | Fit, tier, relevance scores |
| Lookup accelerators (industry_key, location_key) | User-specific evaluation |

**Why ontology keys exist here**: Fast industry/location filtering via indexed lookup.
NOT to imply fit, adjacency, or tiering.

### `jobs` table
| What it stores | What it MUST NOT store |
|----------------|------------------------|
| Job facts (title, skills, location) | User-specific evaluation |
| Company foreign key | Tier classification |

### `user_profiles` table
| What it stores | What it MUST NOT store |
|----------------|------------------------|
| Who the user is (role, skills, preferences) | Inferred intelligence |
| Facts for filtering (language, location) | Tier membership |

**Fact fields** (used in hard filtering): `working_language_pref`, `target_location`
**Preference fields** (used in scoring): `target_role`, `resume_skills`
**Display fields** (not used in logic): Everything else

---

## 2. Where Tier A/B/C May Exist

> **Tier A/B/C exists ONLY in the response layer, AFTER search + filtering + classification.**

```
Database (facts only)
    ↓
Search (retrieval)
    ↓
Filtering (remove impossible)
    ↓
Classification (role match, skills match, neither)
    ↓
Tiering (A/B/C assignment) ← HERE AND ONLY HERE
    ↓
Response (UI cards or conversational)
```

**INVARIANT**: If tier logic is leaking into database schema, ingestion, or search queries — that's a bug.

---

## 3. How /browse and /chat Differ

| Aspect | /browse | /chat |
|--------|---------|-------|
| How search starts | Profile-driven + UI filters | Query-driven (NLU extraction) |
| Explicit detection | "Did they click?" | "Did word appear in message?" |
| Filtering | **SAME** | **SAME** |
| Classification | **SAME** | **SAME** |
| Tiering | **SAME** | **SAME** |
| Discovery | **SAME** | **SAME** |
| Response format | UI cards | Conversational |

**INVARIANT**: The backend flow MUST be identical after search input.
If tiering produces different results for the same constraints, that's a bug.

---

## 4. Field Classification (Core vs Legacy)

### Ontology Keys
| Key | Status | Reason |
|-----|--------|--------|
| `industry_key` | ✅ CORE | Indexed, populated, actively queried for retrieval |
| `location_key` | ✅ CORE | Indexed, populated, actively queried for retrieval |
| `career_level_key` | ❌ DEPRECATED | 100% NULL, no population mechanism |
| `profession_keys` | ❌ DEPRECATED | 100% NULL, no population mechanism |
| `language_keys` | ⚠️ SECONDARY | Scoring bonus only (+0.06), fallback to `working_languages` |
| `skill_ids` | ⚠️ SECONDARY | Scoring bonus only (+0.06), primary matching is job-level |

### Language/Skills Matching (Actual Flow)
```
User Profile Field          → Primary Match Target        → Secondary Accelerator
--------------------------------------------------------------------------------
working_language_pref       → companies.working_languages → companies.language_keys (+0.06)
resume_skills               → jobs.required_skills        → companies.skill_ids (+0.06)
```

**INVARIANT**: Primary matching paths MUST work even if secondary accelerators are NULL.

### Companies Table Columns
| Column | Status | Reason |
|--------|--------|--------|
| `id, name, industry, industries, location` | ✅ CORE | Actively used |
| `company_type, employee_count, description` | ✅ CORE | Actively used |
| `product_or_technology_area` | ❌ LEGACY | Never populated |
| `required_skills` | ❌ LEGACY | Skills come from jobs |
| `gics_code` | ❌ LEGACY | Replaced by industry_key |
| `tags, data_source, confidence_score, last_verified` | ❌ LEGACY | Unused |

---

## 5. Layer Boundaries (Guardrails)

| Layer | May Read | MUST NOT Do |
|-------|----------|-------------|
| **Filtering** | `working_language_pref`, `target_location` | Read skills, roles |
| **Search** | Database directly (companies, jobs, ontology keys) | Assign tier labels |
| **Tiering** | Companies + jobs passed FROM search | Query database directly for retrieval |
| **Discovery** | Companies, jobs (to expand) | Remove jobs from results |

**INVARIANT**:
- Search handles retrieval. Tiering receives data, never fetches it.
- Discovery may ADD options, never REMOVE jobs.

---

## 6. Explicit Anti-Patterns (Never Do These)

> These rules help future LLMs and new engineers avoid common mistakes.

| Anti-Pattern | Why It's Wrong |
|--------------|----------------|
| Store tier, fit, or relevance in database | Tier is a VIEW-level concept, not storage |
| Filter jobs inside tiering | Filtering happens BEFORE tiering |
| Score jobs inside filtering | Filtering is binary (include/exclude), not scored |
| Infer facts from missing data | Missing data = unknown, not false |
| Let Discovery remove results | Discovery ADDS options, never subtracts |
| Use ontology keys to imply fit | Keys are for lookup speed, not matching logic |
| Hardcode tier thresholds in DB queries | Tier thresholds belong in tiering service |

**If you catch yourself doing any of these, stop and reconsider.**

---

## 7. Known Issues (Audit Findings)

| Issue | Location | Impact |
|-------|----------|--------|
| Jobs table has `working_languages` in test fixtures but NOT fetched in queries | `company_tiering_service.py:884` | Job-level language filtering incomplete |
| Jobs table has `visa_sponsorship` in test fixtures but NOT fetched | `company_tiering_service.py:884` | Visa filtering may be incomplete |
| Jobs table has `work_arrangement` in test fixtures but NOT fetched | `company_tiering_service.py:884` | Work arrangement filtering may be incomplete |
| Two skills matching implementations can diverge | `job_matching_service.py` vs `company_tiering_service.py` | Potential inconsistency |
| `jobs.required_skills` contains PredictLeads Keywords (tags), not parsed skills | `job_mapper.py` | Skills matching is approximate, not ontology-based |
| `jobs.language` now ingested from PredictLeads | `job_mapper.py` | Filtering can use job-level language (fallback: company.working_language) |
| `jobs.description` persisted but NOT used | `job_mapper.py` | For future skills extraction; not used in tiering/scoring yet |

**Action**: Verify jobs table schema in Supabase and update queries if fields exist.

---

## 8. Signal Quality (Data Limitations)

Understanding data limitations is critical for setting expectations.

### Skills Matching - APPROXIMATE

| Field | Source | Reality |
|-------|--------|---------|
| `jobs.required_skills` | PredictLeads "Keywords" | Tags like "Internship", "Remote", NOT real skills |
| `companies.skill_ids` | Backfill from ontology | ~40% populated, used for scoring bonus only |

**Implication**: Skill matching is approximate. A job tagged "Python" in Keywords is a weak signal compared to parsing "3+ years Python experience" from a job description.

### Language Filtering - TWO LEVELS

| Level | Field | Used For | Population |
|-------|-------|----------|------------|
| **Job-level** | `jobs.language` | Hard filtering | ~99% after re-ingestion |
| **Company-level** | `companies.working_language` | Scoring bonus | ~95% populated |

**Current behavior**:
- If `job.language` is NULL → job is FLAGGED, not removed
- `company.working_language` is used in `job_matching_service` for scoring, NOT filtering
- No automatic fallback from job to company level

### Future Enrichment Columns - 100% NULL

These columns exist but have NO data source yet:

```
tech_stack, visa_sponsorship, work_env_type, culture_keywords,
perks, diversity_inclusion, review_scores, salary_ranges,
recent_layoffs, career_page_urls
```

**Source**: Planned for crawl4ai enrichment (not implemented).

### Deprecated Columns - WILL NEVER BE POPULATED

| Column | Reason |
|--------|--------|
| `career_level_key` | No data source exists |
| `profession_keys` | No data source exists |

---

## 9. Tier Definitions (Reference)

| Tier | Criteria | Example Label |
|------|----------|---------------|
| **A** | DB company + ≥1 role-matching job | "3 jobs for QA Engineers" |
| **B** | DB company + skills-matching jobs (no role match) | "5 jobs using Python, Selenium" |
| **C** | LLM company OR DB company with 0 jobs | "Unverified company" or "No active listings" |

**Tier assignment happens in**: `services/tiering/company_tiering_service.py:compute_company_tiers()`

---

*Document created: 2026-01-17*
*Last updated: 2026-01-18 (v3 - added Signal Quality section, fixed jobs query)*
