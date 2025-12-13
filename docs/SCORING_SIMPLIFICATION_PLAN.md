# Scoring System Simplification Plan

**Created:** December 2024
**Status:** Planned
**Priority:** Medium (Technical Debt)

---

## Executive Summary

The 14-dimension scoring system is sophisticated infrastructure built on phantom data. Most enriched fields don't exist in the database, causing the system to fall back to simple text heuristics 90% of the time. This plan outlines a phased approach to simplify the architecture.

---

## Current State Analysis

### The Problem

| Reality | Impact |
|---------|--------|
| 14 scoring dimensions defined | ~1,200 lines of complex code |
| Most enriched fields don't exist in Supabase | Scoring falls back to heuristics |
| LLM generates fields on-the-fly | Data is transient, never stored |
| Elaborate math on empty fields | False sense of sophistication |

### What Actually Exists in Database (Adyen Example)

```
FIELD                      EXISTS?    USED BY SCORING?
─────────────────────────────────────────────────────
tech_stack                 ✅ YES     tech_stack dimension
perks                      ✅ YES     work_life_balance
work_env_type              ✅ YES     location_flexibility
review_scores              ✅ YES     Multiple dimensions
founded                    ✅ YES     company_stability
industry                   ✅ YES     industry_alignment
location                   ✅ YES     location_flexibility
description                ✅ YES     Text heuristics
company_type               ✅ YES     Various
salary_summary             ✅ YES     compensation_package
```

### What Doesn't Exist (But Scoring Expects)

```
engineering_culture        ❌ NO
functions                  ❌ NO
career_growth              ❌ NO
skills_fingerprint         ❌ NO
recent_job_postings        ❌ NO
market_position            ❌ NO
overall_sentiment          ❌ NO
layoff_risk_score          ❌ NO
headcount_growth_rate      ❌ NO
posting_freq_30d           ❌ NO
competitor_intel           ❌ NO
hiring_urgency_indicators  ❌ NO
unique_value_props         ❌ NO
flexibility                ❌ NO
relocation_support         ❌ NO
revenue_growth_rate        ❌ NO
```

### What's Actually Ranking Results Today

1. **Supabase query order** - Which companies match filters
2. **LLM's inherent relevance** - Grounded search ordering
3. **Simple text matching** - "fintech" in description
4. **Source bonus** - DB results prioritized over LLM results

---

## Phased Simplification Plan

### Phase 1: Clean LLM Prompt (Quick Win)

**Goal:** Stop generating phantom fields that are never used

**Files to modify:**
- `backend/graph/nodes/search/config.py` (LLM_GENERATION_BASE_PROMPT)

**Fields to remove from LLM prompt:**
```
- engineering_culture
- functions
- career_growth (text field)
- skills_fingerprint
- hiring_urgency_indicators
- overall_sentiment
- unique_value_props
- competitor_intel
- market_position
- recent_job_postings
- headcount_growth_rate
- posting_freq_30d
- layoff_risk_score
- revenue_growth_rate
```

**Fields to keep in LLM prompt:**
```
- name, description, website, founded
- industries, location, company_type, employee_count
- tech_stack, perks, work_env_type
- working_language, culture_keywords
- relocation_support (rename to visa_sponsorship)
- active_job_count
- required_skills (for job matching)
```

**Estimated effort:** 1-2 hours

---

### Phase 2: Simplify Scoring Logic

**Goal:** Replace 14-dimension system with honest scoring based on real data

**Files to modify:**
- `backend/graph/nodes/search/scoring.py` (~800 lines → ~100 lines)
- `backend/graph/nodes/search/config.py` (DIMENSION_SCORING_CONFIG)

**New simple scoring:**

```python
def calculate_simple_score(company: Dict, profile: Dict) -> float:
    """Score based on fields that actually exist"""
    score = 0.5  # base

    # Industry match (real data)
    if matches_industry(company.get("industry"), profile.get("target_industry")):
        score += 0.25

    # Location match (real data)
    if matches_location(company.get("location"), profile.get("preferred_location")):
        score += 0.15

    # Tech stack overlap (real data)
    if has_tech_overlap(company.get("tech_stack", []), profile.get("skills", [])):
        score += 0.15

    # Has review scores (quality signal)
    if company.get("review_scores"):
        avg_score = average_review_score(company["review_scores"])
        score += min(avg_score / 5.0, 1.0) * 0.1

    # Work environment preference match
    if matches_work_env(company.get("work_env_type"), profile.get("work_preference")):
        score += 0.1

    # Company maturity (founded year)
    if company.get("founded"):
        age_bonus = calculate_age_bonus(company["founded"], profile)
        score += age_bonus * 0.05

    return min(score, 1.0)
```

**What gets deleted:**
- `DIMENSION_SCORING_WEIGHTS` (14 weights)
- `DIMENSION_SCORING_CONFIG` (~230 lines)
- `calculate_enriched_score()` (~220 lines)
- `calculate_dimension_alignment()` (~270 lines)
- `adjust_weights_by_priorities()` (~50 lines)

**What gets kept:**
- `determine_match_quality()` - Simple threshold function
- `generate_score_explanation()` - Simplified version

**Estimated effort:** 4-6 hours

---

### Phase 3: Remove Scoring Infrastructure (Optional)

**Goal:** If scoring adds no value, remove it entirely

**Consider if:**
- LLM grounded search ordering is sufficient
- Users don't notice/care about ranking
- Maintenance burden exceeds benefit

**Alternative approach:**
- Trust LLM's inherent relevance ordering
- Use simple filters (industry, location, work_env)
- Let enrichment node add match reasons via LLM

**Files to potentially delete:**
- `backend/graph/nodes/search/scoring.py`
- `backend/graph/nodes/search/ranking/` directory
- Parts of `backend/services/explainability_service.py`

**Estimated effort:** 2-3 hours

---

## Database Column Cleanup

### Complete List: 19 Columns to Remove

These columns are either:
- Phantom fields (generated by LLM but never stored)
- Require external enrichment services that don't exist
- Redundant with other fields

| # | Column | Category | Reason |
|---|--------|----------|--------|
| 1 | `req_skills` | Redundant | Duplicate of tech_stack |
| 2 | `engineering_culture` | Phantom | Never populated in DB |
| 3 | `functions` | Phantom | Never populated in DB |
| 4 | `career_growth` | Phantom | Never populated in DB |
| 5 | `hiring_trends` | Phantom | Never populated in DB |
| 6 | `hiring_process` | Phantom | Never populated in DB |
| 7 | `market_position` | Phantom | Never populated in DB |
| 8 | `recent_job_postings` | Phantom | Never populated in DB |
| 9 | `overall_sentiment` | Phantom | Never populated in DB |
| 10 | `competitor_intel` | Phantom | Never populated in DB |
| 11 | `unique_value_props` | Phantom | Never populated in DB |
| 12 | `headcount_growth_rate` | Phantom | Never populated in DB |
| 13 | `layoff_risk_score` | External | Requires news/sentiment service |
| 14 | `posting_frequency_30d` | External | Requires job board scraping |
| 15 | `hiring_urgency_indicators` | External | Requires job velocity analysis |
| 16 | `hiring_intent_score` | External | Requires hiring signal aggregation |
| 17 | `compensation_competitiveness_score` | External | Requires salary benchmarking |
| 18 | `skills_fingerprint` | External | Requires skills extraction pipeline |
| 19 | `employee_benefits` | Redundant | JSONB complexity not leveraged; `perks` covers same use case |

### Columns to Rename

| Current Name | New Name | Reason |
|--------------|----------|--------|
| `relocation_support` | `visa_sponsorship` | More accurate term |
| `revenue_growth_rate` | `revenue_band` | More useful as categorical band than precise rate |

### Columns to Keep (Core Data Model)

```sql
-- Identity
id, name, description, website, founded

-- Classification
industry, location, company_type, size

-- Actual enriched data (verified exists)
tech_stack
perks
work_env_type
review_scores
salary_summary
funding_type
working_language
culture_keywords
active_job_count
visa_sponsorship     -- renamed from relocation_support
revenue_band         -- renamed from revenue_growth_rate
```

---

## Migration Checklist

### Phase 1 Checklist
- [ ] Backup current LLM prompt template
- [ ] Remove phantom fields from `LLM_GENERATION_BASE_PROMPT`
- [ ] Test grounded search still works
- [ ] Verify response structure unchanged for frontend

### Phase 2 Checklist
- [ ] Create `scoring_simple.py` with new logic
- [ ] Add feature flag to switch between old/new scoring
- [ ] A/B test if possible
- [ ] Remove old scoring code
- [ ] Update explainability service

### Phase 3 Checklist
- [ ] Measure if scoring adds value
- [ ] Document decision to keep or remove
- [ ] If removing, update all consumers
- [ ] Clean up related tests

---

## Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| Ranking quality degrades | Current ranking is already heuristic-based; unlikely to notice |
| Match explanations less detailed | LLM enrichment can provide match reasons directly |
| User priority preferences break | Not working today anyway (no data to adjust) |
| Frontend expects certain fields | Audit frontend field usage first |

---

## Success Metrics

| Metric | Current | Target |
|--------|---------|--------|
| Scoring code lines | ~1,200 | ~100 |
| Scoring execution time | ~50ms | ~5ms |
| Fields in LLM prompt | ~25 | ~12 |
| Developer comprehension time | High | Low |

---

## References

- Scoring implementation: `backend/graph/nodes/search/scoring.py`
- Scoring config: `backend/graph/nodes/search/config.py`
- Ranking function: `backend/graph/nodes/search/legacy.py:_rank_companies()`
- Explainability: `backend/services/explainability_service.py`

---

*This plan reflects the reality that sophisticated infrastructure without data is just complexity.*
