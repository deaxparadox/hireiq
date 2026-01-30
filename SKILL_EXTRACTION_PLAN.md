# Skill Extraction Pipeline Plan

**Date**: 2026-01-18
**Status**: PLAN ONLY – Do not implement until approved
**Scope**: Define the contract for extracting real skills from job descriptions

---

## Problem Statement

Current state:

```
jobs.required_skills = PredictLeads "Keywords" column
                     = Tags like "Internship", "Remote", "Entry Level"
                     ≠ Real skills
```

This causes:
- Weak skill-matching signals
- False positives (tag "Python" ≠ skill "Python")
- Low confidence in skill-based Tier B assignments

---

## Architecture Principle

This plan follows the separation of concerns now established in the system:

```
Ingestion     → Persistence of truth (what exists)
Enrichment    → Intelligence layer (what it means)  ← THIS PLAN
Tiering       → Classification (how to rank)
Search/Chat   → Orchestration (how to present)
```

Skill extraction is an **enrichment** concern. It:
- Does NOT block ingestion
- Does NOT pollute tiering logic
- Introduces a clean, async layer with a clear deprecation path

---

## 1. Source of Truth

### New Field: `extracted_skills`

| Aspect | Definition |
|--------|------------|
| **Table** | `jobs` |
| **Field** | `extracted_skills` |
| **Type** | `JSONB` |
| **Source** | Parsed from `jobs.description` via LLM |
| **Replaces** | `required_skills` (eventually) |

### Schema

```sql
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS extracted_skills JSONB;

COMMENT ON COLUMN jobs.extracted_skills IS 'LLM-extracted skills from job description. Replaces required_skills (Keywords tags).';
```

### Structure

```json
{
  "skills": [
    {"id": "SK001", "name": "Python", "confidence": 0.95, "context": "3+ years Python experience"},
    {"id": "SK042", "name": "PostgreSQL", "confidence": 0.88, "context": "SQL databases including PostgreSQL"}
  ],
  "extraction_version": "v1",
  "extracted_at": "2026-01-18T12:00:00Z",
  "model": "gemini-2.0-flash",
  "description_hash": "abc123..."
}
```

### Why JSONB (not array)?

1. Per-skill confidence scores
2. Context retention for audit/debugging
3. Versioning for re-extraction
4. Atomic updates

---

## 2. Timing: Async Enrichment Job

### NOT During Ingestion

```
WRONG:
  Excel → job_mapper.py → extract skills → insert to DB
  (Blocks ingestion, slow, expensive)

RIGHT:
  Excel → job_mapper.py → insert to DB (description stored)
  ...later...
  Async job → read description → extract skills → update DB
```

### Enrichment Job Contract

| Aspect | Definition |
|--------|------------|
| **Trigger** | Cron (daily) or on-demand |
| **Scope** | `extracted_skills IS NULL AND description IS NOT NULL` |
| **Batch size** | 100 jobs per run |
| **Idempotency** | `description_hash` prevents rework |
| **Rate limits** | Obey LLM API quotas |

### Extraction Priority

| Priority | Criteria | Reason |
|----------|----------|--------|
| 1 | Jobs at companies with `active_job_count > 10` | High visibility |
| 2 | Jobs posted in last 90 days | More relevant |
| 3 | Remaining jobs | Backfill |

### Job Location

```
/backend/scripts/enrich_job_skills.py       -- Standalone script
/backend/services/enrichment/               -- Future service directory
```

**Explicitly NOT in**:
- `company-enrichment-tool` (that's for ingestion)
- `company_tiering_service.py` (that's for classification)

---

## 3. Output Contract: Ontology-Normalized Skills

All extracted skills MUST map to the existing skill ontology.

### Flow

```
Description → LLM extraction → raw skills → ontology mapping → stored skills
```

Example:

```
Job Description: "Looking for someone with 3+ years Python and Django experience"
                              ↓
                    LLM Extraction (raw)
                              ↓
                 ["Python", "Django", "3+ years experience"]
                              ↓
                    Ontology Mapping
                              ↓
                 [{"id": "SK001", "name": "Python", "confidence": 0.95},
                  {"id": "SK042", "name": "Django", "confidence": 0.92}]
                              ↓
                    (Discard "3+ years experience" - not a skill)
```

### Unmapped Skills

**Decision**: Discard initially (cleaner contract).

Skills that don't map to ontology are not stored. This ensures:
- Consistent skill IDs across all jobs
- No orphan skills polluting matching
- Clear signal when ontology needs expansion

---

## 4. Deprecation Path: `required_skills` → `extracted_skills`

### Phase 1: Parallel (No Logic Change)

```
required_skills: Still populated from Keywords
extracted_skills: New field, being populated async

Tiering uses: required_skills (unchanged)
```

**Duration**: Until `extracted_skills` reaches 80%+ coverage

### Phase 2: Shadow Mode

```
required_skills: Still exists
extracted_skills: 80%+ populated

Tiering uses: required_skills
Tiering ALSO computes: what would happen with extracted_skills
Logs: comparison metrics
```

**Duration**: 2 weeks of shadow comparison

### Phase 3: Switchover

```
Tiering uses: extracted_skills (primary)
Fallback: required_skills (if extracted_skills is NULL)
Feature flag: ENABLE_EXTRACTED_SKILLS=true
```

**Migration code**:

```python
# In company_tiering_service.py
if settings.ENABLE_EXTRACTED_SKILLS:
    skills_data = job.get("extracted_skills", {})
    job_skills = [s["id"] for s in skills_data.get("skills", [])]
    if not job_skills:
        # Fallback to legacy Keywords tags
        job_skills = job.get("required_skills") or []
        logger.info(f"Fallback to required_skills for job {job['id']}")
else:
    job_skills = job.get("required_skills") or []
```

### Phase 4: Cleanup

```
required_skills: Renamed to keywords_tags (or dropped)
extracted_skills: Becomes the primary skill source
Feature flag: Removed (extracted_skills is default)
```

---

## 5. Rollback Plan

### Triggers for Rollback

| Metric | Threshold | Action |
|--------|-----------|--------|
| Tier B precision | Drops >10% vs baseline | Disable feature flag |
| Skill match rate | Drops >15% | Investigate, possibly rollback |
| User complaints | Spike in "wrong matches" | Disable feature flag |

### Rollback Procedure

1. Set `ENABLE_EXTRACTED_SKILLS=false`
2. Tiering immediately falls back to `required_skills`
3. No data loss (both fields coexist)
4. Investigate root cause before re-enabling

### Monitoring Period

- 7 days of monitoring after Phase 3 switchover
- Daily metrics comparison vs Keywords baseline
- Only remove fallback after stability confirmed

---

## 6. Failure Modes

| Scenario | Handling |
|----------|----------|
| Confidence < 0.7 | Discard skill |
| Description missing | Skip job, leave `extracted_skills` NULL |
| No ontology matches | Store empty result with `"error": "no_ontology_matches"` |
| LLM failure | Retry 3x with backoff, then defer to next run |
| Ontology change | Re-extract via `extraction_version` comparison |

---

## 7. LLM Prompt Contract

### Input

```
Job Title: {title}
Job Description: {description}

Extract technical skills, tools, and technologies mentioned in this job description.
Return ONLY skills that are explicitly required or preferred.
Do NOT include:
- Soft skills (communication, teamwork)
- Years of experience
- Education requirements
- Company benefits

Return as JSON array: ["skill1", "skill2", ...]
```

### Output Parsing

```python
raw_skills = llm_response  # ["Python", "Django", "REST APIs"]
mapped_skills = []

for skill_name in raw_skills:
    match = ontology.fuzzy_match(skill_name)
    if match and match.confidence >= 0.7:
        mapped_skills.append({
            "id": match.skill_id,
            "name": match.canonical_name,
            "confidence": match.confidence,
            "context": extract_context(description, skill_name)
        })
```

---

## 8. Cost Estimate

```
Jobs to process:     ~50,000
Tokens per job:      ~500 (description + prompt + response)
Total tokens:        ~25M tokens

Gemini 2.0 Flash pricing: ~$0.075 per 1M input tokens
Estimated cost:      ~$2 total

Conclusion: Cost is negligible
```

---

## 9. Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Coverage | ≥80% jobs have `extracted_skills` | `COUNT(extracted_skills IS NOT NULL) / COUNT(*)` |
| Precision | ≥90% extracted skills are valid | Manual audit of 100 random jobs |
| Ontology hit rate | ≥70% LLM extractions map to ontology | Logged during extraction |
| Tier B quality | Measurable improvement vs Keywords | A/B comparison in shadow mode |

---

## 10. Files Affected (When Implemented)

| File | Change |
|------|--------|
| `backend/migrations/003_add_extracted_skills.sql` | **CREATE** - Add column |
| `backend/scripts/enrich_job_skills.py` | **CREATE** - Async enrichment script |
| `backend/services/enrichment/__init__.py` | **CREATE** - Enrichment service |
| `backend/services/tiering/company_tiering_service.py` | **MODIFY** - Use extracted_skills |
| `backend/config/settings.py` | **MODIFY** - Add feature flag |
| `backend/INVARIANTS.md` | **MODIFY** - Document new field |

---

## 11. Out of Scope

- Real-time extraction during chat
- Skill adjacency/synonym expansion
- Resume skill extraction (different pipeline)
- Company-level skill aggregation (derived from jobs)

---

## 12. Decision Points (Confirmed)

| Question | Decision |
|----------|----------|
| Store unmapped skills? | No - discard |
| Confidence threshold? | 0.7 |
| Re-extract on ontology change? | Yes (via version field) |
| Batch size? | 100 |
| Extraction priority? | High-traffic companies first |

---

## Summary

This plan:
1. ✅ Does NOT contaminate ingestion
2. ✅ Does NOT pollute tiering logic
3. ✅ Introduces clean async enrichment
4. ✅ Has clear deprecation path
5. ✅ Has rollback safety
6. ✅ Has measurable success criteria

**Next step**: Approve plan, then implement Phase 1 (add column + enrichment script).

---

*Plan created: 2026-01-18*
*Status: Awaiting approval before implementation*
