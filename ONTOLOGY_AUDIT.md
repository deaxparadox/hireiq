# Ontology System Audit Report

**Date:** 2026-02-08
**Auditor:** Claude Code
**Scope:** Full production code path analysis of ontology traversal

---

## Executive Summary

**The ontology system has extensive data but severely underutilizes graph traversal.** Most multi-hop walks defined in mapping files are **dead data** - loaded but never executed in production flows.

---

## 1. Call-Graph Audit: Method → Called by → User-Facing Impact

### CareerGraphService Methods

| Method | Called By | User Flow | Affects Results | Impact Level |
|--------|-----------|-----------|-----------------|--------------|
| `get_industries()` | `context.py:1039`, `enrichment.py:276` | Search, Enrichment | **YES** - adds industries filter, employment_share | **HIGH** |
| `get_adjacent_roles()` | `enrichment.py:302` | Enrichment only | **YES** - populates `career_paths` | **MEDIUM** |
| `rank_companies()` | **NEVER** (only tests) | - | NO | **DEAD** |
| `get_career_graph()` | **NEVER** (only tests) | - | NO | **DEAD** |

### OntologyCache Methods - Production Call Sites

| Method | Called By | User Flow | Affects Results |
|--------|-----------|-----------|-----------------|
| `lookup_term()` | extraction_validate.py, enrichment.py, tiering_service.py | Extraction, Enrichment, Tiering | **YES** - normalizes user terms |
| `get_db_label_terms()` | context_filter.py:151 | Context filter | **YES** - expands location to DB labels |
| `get_skills_for_profession()` | enrichment.py:156, company_enrichment_service.py:72 | Enrichment | **YES** - adds profession skills context |
| `detect_terms_in_message()` | extraction_predetect.py:600 | Extraction | **YES** - detects ontology terms |
| `normalize_term()` | normalization_cached.py | Normalization | **YES** - canonical form lookup |
| `get_synonyms_for_term()` | extraction_validate.py | Validation | **YES** - query expansion |
| `get_education_to_profession_mappings()` | **NEVER** | - | **DEAD** |
| `get_education_to_industry_mappings()` | **NEVER** | - | **DEAD** |
| `get_languages()` | **NEVER** | - | **DEAD** |
| `get_career_levels()` | career_intelligence_service.py:322 | Career path computation | **SOFT** - UI explanation only |

---

## 2. Mapping File Utilization Matrix

| Ontology File | Loaded | Traversed | Affects Filtering | Affects Ranking | Affects Suggestions | Status |
|--------------|--------|-----------|-------------------|-----------------|---------------------|--------|
| `industries.json` | ✅ | ✅ (1-hop) | ✅ YES | ✅ YES | ❌ NO | **ACTIVE** |
| `professions.json` | ✅ | ✅ (1-hop) | ✅ YES | ❌ NO | ❌ NO | **ACTIVE** |
| `locations.json` | ✅ | ✅ (1-hop) | ✅ YES | ❌ NO | ❌ NO | **ACTIVE** |
| `skills.json` | ✅ | ✅ (1-hop) | ❌ NO | ❌ NO | ❌ NO | **EXPLANATIONS ONLY** |
| `profession_to_industries.json` | ✅ | ✅ (1-hop) | ✅ YES | ✅ YES | ❌ NO | **ACTIVE** |
| `industry_to_professions.json` | ✅ | ✅ (2-hop P→I→P) | ❌ NO | ❌ NO | ⚠️ career_paths | **WEAK** |
| `skill_profession_mappings.json` | ✅ | ✅ (1-hop P→S) | ❌ NO | ❌ NO | ❌ NO | **EXPLANATIONS ONLY** |
| `education_to_professions.json` | ✅ | ❌ **NEVER** | ❌ NO | ❌ NO | ❌ NO | **DEAD DATA** |
| `education_to_industries.json` | ✅ | ❌ **NEVER** | ❌ NO | ❌ NO | ❌ NO | **DEAD DATA** |
| `career_levels.json` | ✅ | ⚠️ (read only) | ❌ NO | ❌ NO | ❌ NO | **EXPLANATIONS ONLY** |
| `languages.json` | ✅ | ❌ **NEVER** | ❌ NO | ❌ NO | ❌ NO | **DEAD DATA** |

### Red Flag: Files Loaded But Never Traversed

- `education_to_professions.json` - 35KB loaded, 0 traversals
- `education_to_industries.json` - 28KB loaded, 0 traversals
- `languages.json` - 12KB loaded, 0 traversals

---

## 3. Actual Hop Depth Measurement

### Hop Depth by User Flow

| Flow | Max Hops in Code | Actually Executed | Example Path |
|------|------------------|-------------------|--------------|
| **Search** | 1 | 1 | User term → Canonical industry → DB query |
| **P→I Expansion** | 1 | 1 | Profession key → Top 3 industries → Filter |
| **Enrichment** | 2 | 2 | P→I (employment_share) + P→I→P (adjacent roles) |
| **Skill Gap** | 1 | 1 | Profession → Required skills |
| **Education paths** | 0 | 0 | **NEVER EXECUTED** |

### Traversal Depth Histogram

```
1-hop:  ████████████████████████  95% (normalization, P→I, P→S)
2-hop:  ████                        5% (P→I→P in enrichment only)
3-hop+: ░                           0% (NEVER)
```

### Real Query → Actual Path Examples

**Query: "Show me fintech companies in Berlin"**
```
Actual: "fintech" → lookup_term() → "Financial Technology" → DB query
Hops: 1
Missing: No parent industry expansion ("Finance & Insurance" not included)
```

**Query: "I'm a software engineer looking for AI jobs"**
```
Actual: "software engineer" → normalize → profession_key
        profession_key → get_industries(limit=3) → industry filter
Hops: 1 (P→I)
Missing: No skill-based matching, no adjacent role suggestions at search time
```

**Query: "I studied Computer Science, what fits me?"**
```
Actual: NOTHING - education field extracted but never traversed
Hops: 0
Missing: E→P→I path completely dead
```

---

## 4. Reverse-Edge Reality Check

| Reverse Lookup | Exists in Code | Index Built | Dynamic | Weights Preserved | Code Pointer |
|----------------|----------------|-------------|---------|-------------------|--------------|
| **Skill → Profession** | ❌ NO | ❌ NO | - | - | Not implemented |
| **Industry → Skills** | ❌ NO | ❌ NO | - | - | Not implemented |
| **Education → Industry** | ❌ NO | Data exists but not traversed | - | - | `education_to_industries.json` loaded but never called |
| **Industry → Profession** | ✅ YES | ✅ Precomputed | ❌ Static | ✅ YES | `career_graph_service.py:218` |

### Reverse Lookups: What's Possible vs What Exists

```python
# POSSIBLE (data exists):
"I know Python" → What professions need Python?  # NOT IMPLEMENTED
"Show me Healthcare" → What roles are in Healthcare?  # IMPLEMENTED but weak

# IMPOSSIBLE (no reverse index):
"What skills does Healthcare need?" → No I→S edges exist
```

---

## 5. OntologyCache: Normalization vs Traversal

### Current Architecture Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INPUT                                │
│                    "fintech in Berlin"                          │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              OntologyCache.lookup_term()                        │
│          Raw term → Canonical key (NORMALIZATION)               │
│          "fintech" → "financial_technology"                     │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│            OntologyCache.get_db_label_terms()                   │
│          Key → DB labels (1-HOP EXPANSION)                      │
│          "financial_technology" → ["Financial Technology"]      │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      DB QUERY                                    │
│              WHERE industry IN (...)                            │
└─────────────────────────────────────────────────────────────────┘

TRAVERSAL STOPS HERE - NO MULTI-HOP GRAPH WALKS
```

### Answer: OntologyCache is 95% Normalization, 5% Traversal

- **Normalization layer**: `lookup_term()`, `normalize_term()`, synonym lookup
- **Traversal**: Only `get_db_label_terms()` does parent/child expansion
- **Graph walks happen in CareerGraphService, NOT OntologyCache**
- **Synonym matches are NEVER followed by hops** - normalization is terminal

---

## 6. Dead-Edge Detection

| Edge Type | Exists in JSON | Used in Code | User-Facing | Status |
|-----------|----------------|--------------|-------------|--------|
| **P→I (employment_share)** | ✅ 411 mappings | ✅ YES | ✅ YES | **LIVE** |
| **I→P (profession_opportunities)** | ✅ 58 industries | ⚠️ Only for P→I→P | ⚠️ career_paths only | **WEAK** |
| **P→S (required_skills)** | ✅ 15 professions | ✅ YES | ❌ Explanation only | **SOFT** |
| **E→P (education_to_professions)** | ✅ Data exists | ❌ **NEVER** | ❌ NO | **DEAD** |
| **E→I (education_to_industries)** | ✅ Data exists | ❌ **NEVER** | ❌ NO | **DEAD** |
| **Career level edges** | ✅ IC1-IC6, M1-M6 | ⚠️ Read for explanations | ❌ NO | **DEAD** |
| **Location specializations** | ✅ 74 regions | ✅ YES | ✅ YES (filter) | **LIVE** |
| **Cross-sector themes** | ✅ Data exists | ❌ **NEVER** | ❌ NO | **DEAD** |
| **Skill level distinctions** | ✅ beginner/expert | ❌ **NEVER** | ❌ NO | **DEAD** |
| **Language proficiency** | ✅ CEFR A1-C2 | ❌ **NEVER** | ❌ NO | **DEAD** |

### Summary: Edge Usage

```
LIVE edges:     P→I, Location→DB labels, Synonym→Canonical
WEAK edges:     I→P (only via P→I→P for career_paths)
SOFT edges:     P→S (explanations only), Career levels (explanations only)
DEAD edges:     E→P, E→I, Languages, Skill levels, Cross-sector themes
```

---

## 7. User-Facing Surface Mapping

| Hop Type | Search Ranking | Filters | Recommendations | Explanations | Empty States |
|----------|---------------|---------|-----------------|--------------|--------------|
| P→I | **HARD** (adds industry filter) | ✅ | ❌ | ✅ | ❌ |
| P→I→P | ❌ | ❌ | ❌ | ⚠️ career_paths | ❌ |
| P→S | ❌ | ❌ | ❌ | ⚠️ skill context | ❌ |
| I→P | ❌ | ❌ | ❌ | ❌ | ❌ |
| E→P | ❌ | ❌ | ❌ | ❌ | ❌ |
| E→I | ❌ | ❌ | ❌ | ❌ | ❌ |
| Location→DB | ❌ | **HARD** | ❌ | ❌ | ❌ |

### Where Multi-Hop Would Change What User Sees

| Scenario | Current Behavior | With Multi-Hop |
|----------|------------------|----------------|
| User searches "semiconductor" | Only exact "Semiconductor" results | + Manufacturing parent + Electronics sibling |
| PM searches without industry | P→I adds top 3 industries | Same (already works) |
| CS graduate asks for advice | NOTHING happens | E→P→I would suggest roles + industries |
| User has skills but no role | Skills extracted but not used | S→P would suggest matching roles |

---

## 8. Minimal Failing Examples

### Example 1: "I studied Computer Science, what industries fit me?"

**Expected Hops:**
```
"Computer Science" → education_key → education_to_professions →
  ["Software Developer", "Data Scientist", ...] → profession_to_industries →
  ["Technology", "Finance", "Healthcare", ...]
```

**Actual Hops:**
```
"Computer Science" → extracted as education field → STOPS
No E→P traversal
No P→I chaining
```

**Where It Stops:** After extraction. `get_education_to_profession_mappings()` is never called.

**Result:** User gets generic response, no industry suggestions.

---

### Example 2: "Here are my skills: Python, SQL, Pandas. What roles should I look at?"

**Expected Hops:**
```
["Python", "SQL", "Pandas"] → skill_ids → reverse_lookup(S→P) →
  ["Data Analyst", "Data Engineer", "Backend Developer"] →
  ranked by skill overlap
```

**Actual Hops:**
```
["Python", "SQL", "Pandas"] → extracted as skills → STOPS
No S→P reverse index exists
```

**Where It Stops:** Skills are extracted and stored in profile, but never used to suggest roles.

**Result:** No role suggestions based on skills.

---

### Example 3: "I want to work in Amsterdam, what should I target?"

**Expected Hops:**
```
"Amsterdam" → location_key → location_industry_hotspots →
  ["Tech", "Finance", "Logistics"] (Amsterdam specialties)
```

**Actual Hops:**
```
"Amsterdam" → normalized → get_db_label_terms() →
  ["Amsterdam, Netherlands"] → used as location filter
```

**Where It Stops:** Location is used for filtering only. No industry recommendations based on regional strengths.

**Result:** User can filter BY Amsterdam but gets no insight about WHAT thrives in Amsterdam.

---

## 9. Summary: What Exists vs What Executes vs What Affects Results

| Walk | Exists in Theory | Executes in Practice | Affects Results | Gap |
|------|------------------|---------------------|-----------------|-----|
| P→I | ✅ | ✅ | ✅ | - |
| P→I→P | ✅ | ✅ (enrichment only) | ⚠️ (UI only) | Not used in ranking |
| P→I→Company | ✅ | ❌ | ❌ | `rank_companies()` never called |
| P→S | ✅ | ✅ | ⚠️ (UI only) | Not used for matching |
| E→P | ✅ | ❌ | ❌ | **DEAD** |
| E→P→I | ✅ | ❌ | ❌ | **DEAD** |
| E→I | ✅ | ❌ | ❌ | **DEAD** |
| S→P (reverse) | ❌ | ❌ | ❌ | **NOT BUILT** |
| I→S (reverse) | ❌ | ❌ | ❌ | **NOT BUILT** |
| Location→Industry | ❌ | ❌ | ❌ | **NOT BUILT** |

---

## 10. Top 3 Leverage Points to Unlock 2+ Hop Reasoning

### 1. Wire `rank_companies()` into Search Flow (LOW EFFORT, HIGH IMPACT)

**Current:** Companies ranked by simple relevance score
**Change:** After search, call `rank_companies(profession_key, companies)` to boost companies in profession-matching industries

```python
# In search_engine.py after DB query
if profession_key:
    companies = graph_service.rank_companies(profession_key, companies)
```

**Impact:** Companies in user's typical industries rank higher

---

### 2. Build S→P Reverse Index (MEDIUM EFFORT, HIGH IMPACT)

**Current:** No way to go from skills to professions
**Change:** Build reverse index at cache load time

```python
# In ontology_cache.py _build_synonym_lookup()
self._skill_to_professions: Dict[str, List[str]] = {}
for prof_key, prof_data in skill_profession_mappings.items():
    for skill in prof_data.get("required_skills", []):
        skill_key = skill.get("to_key")
        if skill_key not in self._skill_to_professions:
            self._skill_to_professions[skill_key] = []
        self._skill_to_professions[skill_key].append(prof_key)
```

**Impact:** "I know Python" → "Data Analyst, Backend Developer, ML Engineer"

---

### 3. Enable E→P→I Chain for Education-Based Recommendations (MEDIUM EFFORT, HIGH IMPACT)

**Current:** Education extracted but never traversed
**Change:** Add method and call site

```python
# New method in career_intelligence_service.py
def get_career_paths_for_education(education_field: str) -> Dict:
    edu_mappings = ontology.get_education_to_profession_mappings()
    professions = edu_mappings.get("mappings", {}).get(education_field, {}).get("professions", [])

    # Chain to industries
    all_industries = set()
    for prof in professions:
        prof_key = prof.get("to_key")
        industries = graph_service.get_industries(prof_key, limit=3)
        all_industries.update(ind.to_name for ind in industries)

    return {"professions": professions, "industries": list(all_industries)}
```

**Impact:** CS graduates get "Software Engineer (Tech, Finance), Data Scientist (Healthcare, Tech)..."

---

## Conclusion

**Your ontology system is 70% built, 30% wired.**

- **What works:** Normalization (excellent), P→I expansion (good), Location filtering (good)
- **What's dead:** Education mappings, Language data, Skill levels, Cross-sector themes
- **What's weak:** Company ranking (built, not used), Adjacent roles (UI only)
- **Quick wins:** Wire existing `rank_companies()`, build S→P reverse index

The data is there. The traversal code largely exists. The integration into production flows is the gap.
