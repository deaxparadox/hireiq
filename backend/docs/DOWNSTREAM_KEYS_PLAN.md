# Downstream Nodes: Key-Based Lookup Implementation Plan

**Status**: Draft - Pending Review
**Date**: 2025-12-20
**Author**: System Architect

---

## Executive Summary

We built `normalized_keys` (ontology node keys) but downstream nodes still use string matching. This plan implements key-based lookups **without breaking existing behavior** and **without inventing new relationships**.

### Key Constraint (from GPT 5.2)

> "Don't build a new `get_related_industries()` unless you already have the data model for it."

We **DO** have:
- `profession_to_industries.json` (P→I edges with `to_key`)
- `industry_to_professions.json` (I→P edges)
- `industries.json` with keys and canonical names

We **DON'T** have:
- Industry-to-industry relationships (siblings, parents)
- So we won't build "related industries" expansion

---

## Current Data Model

### Companies Table (Supabase)

```
companies
├── id (uuid)
├── name (text)
├── industries (text[])      ← Array of display names, NOT keys
├── location (text)
├── description (text)
└── ... other fields
```

**Critical Finding**: No `industry_key` column exists. Companies store `industries` as display name strings (e.g., `["Financial Technology", "Banking"]`).

### Ontology Structure

```
industries.json
├── finance_insurance (KEY)
│   ├── canonical_name: "Finance & Insurance"
│   ├── synonyms: ["fintech", "financial services", "banking"]
│   └── subcategories:
│       ├── fintech (KEY) → "Financial Technology"
│       └── banking (KEY) → "Banking & Credit"

profession_to_industries.json
├── software_developers (KEY)
│   └── industry_distribution:
│       ├── primary: [{ to_key: "information", to_name: "Information" }]
│       └── secondary: [{ to_key: "finance_insurance", ... }]
```

---

## Implementation Strategy

### Why Not Direct Key Matching?

Companies table lacks `industry_key`. Options:
1. **Add column + backfill** (DB migration) - invasive, requires mapping existing data
2. **Key → Canonical → String search** - non-invasive, immediate value

We choose **Option 2** for Phase 1 (no DB changes).

---

## Phase 1A: Search Uses Keys (No Expansion)

**Goal**: If `normalized_keys["target_industry"]` exists, use it for more reliable matching.

### Critical Insight (GPT 5.2)

> Searching only canonical name will **miss** companies with synonyms stored.
>
> Example: Key `finance_insurance` → canonical "Finance & Insurance"
> But company has `industries: ["Financial Technology"]` → **MISS**

**Corrected Pattern**: `key` → `[canonical + parent/subcategory canonicals]` (NO synonyms) → search with OR

**What to include** (per GPT 5.2 final review):
1. Matched entry canonical name
2. Parent canonical (if key is a subcategory)
3. Subcategory canonicals (if key is a parent)

**What NOT to include**:
- ❌ Synonyms (they're for normalization input matching, not DB label search)
- ❌ `.title()` transformed strings (creates fake labels that don't exist in DB)
- ❌ Made-up variations

**Why**: Synonyms like `"financial services"` don't become `"Investment Banking"` via title-casing. DB labels are specific industry tags, not transformed synonyms.

### Visual Flow

```
User: "banking companies"
  ↓
Extraction: raw_extractions = [{term: "banking", type: "industry"}]
  ↓
Normalization: normalized_keys["target_industry"] = "finance_insurance"  ← KEY
  ↓
Search Strategy (Phase 1A):
  ↓
  industry_key = "finance_insurance"
  ↓
  ontology_cache.get_db_label_terms(industry_key)
  ↓
  Returns ONLY canonical names (no synonyms, no .title()):
    1. "Finance & Insurance"                    ← matched entry canonical
    2. "Credit Intermediation & Related..."     ← subcategory canonical
    3. "Securities, Commodity Contracts..."     ← subcategory canonical
    4. "Insurance Carriers & Related..."        ← subcategory canonical
    5. "Financial Technology"                   ← subcategory canonical ✅ MATCHES DB
    6. "Funds, Trusts & Other..."               ← subcategory canonical
  ↓
  Query: industries.cs.{"Finance & Insurance"} OR
         industries.cs.{"Credit Intermediation..."} OR
         industries.cs.{"Financial Technology"} OR ...
  ↓
  ✅ Finds companies with "Financial Technology" (subcategory canonical matches DB label)
  ❌ Won't find "Investment Banking" unless it's a subcategory canonical (honest limitation)
```

### Honest Limitation

This approach will NOT find companies tagged with:
- `"Investment Banking"` (if not a subcategory canonical)
- `"Cloud Security"` (if not a subcategory canonical)
- Other specific DB labels not in ontology canonicals

**That's OK**: We're improving recall via existing ontology structure, not inventing fake matches.

### File Changes

#### 1. `backend/core/ontology_cache.py`

Add helper method to get **DB-matchable terms** (canonicals only, NO synonyms):

```python
def get_db_label_terms(self, key: str, taxonomy_type: str = "industry", limit: int = 15) -> List[str]:
    """
    Get DB-matchable terms for an ontology key.

    Returns ONLY canonical names that could appear in DB labels.
    NO synonyms, NO .title() transformations.

    Args:
        key: Ontology key (e.g., "finance_insurance")
        taxonomy_type: "industry", "profession", "education"
        limit: Max terms to return (default 15)

    Returns:
        List of canonical names, e.g., ["Finance & Insurance", "Financial Technology", ...]
    """
    terms = []

    if taxonomy_type == "industry":
        entry, parent_entry = self._find_industry_entry_with_parent(key)
        if entry:
            # 1. Matched entry canonical
            canonical = entry.get("canonical_name")
            if canonical:
                terms.append(canonical)

            # 2. Subcategory canonicals (if this is a parent)
            subcats = entry.get("subcategories", {})
            for subcat in subcats.values():
                subcat_canonical = subcat.get("canonical_name")
                if subcat_canonical:
                    terms.append(subcat_canonical)

            # 3. Parent canonical (if this is a subcategory)
            if parent_entry:
                parent_canonical = parent_entry.get("canonical_name")
                if parent_canonical:
                    terms.append(parent_canonical)

            # NO SYNONYMS - they're for normalization, not DB search

    elif taxonomy_type == "profession":
        entry = self.professions.get(key)
        if entry:
            canonical = entry.get("canonical_name")
            if canonical:
                terms.append(canonical)
            # NO SYNONYMS

    # Dedupe while preserving order
    seen = set()
    unique = []
    for t in terms:
        t_lower = t.lower()
        if t_lower not in seen:
            seen.add(t_lower)
            unique.append(t)
    return unique[:limit]

def _find_industry_entry_with_parent(self, key: str) -> Tuple[Optional[Dict], Optional[Dict]]:
    """
    Find industry entry by key, return (entry, parent_entry).

    Returns:
        (entry, None) if top-level industry
        (entry, parent) if subcategory
        (None, None) if not found
    """
    # Check top-level
    if key in self.industries:
        return self.industries[key], None
    # Check subcategories
    for parent_key, parent in self.industries.items():
        subcats = parent.get("subcategories", {})
        if key in subcats:
            return subcats[key], parent
    return None, None
```

### Why NO Synonyms?

| Source | Example | Will Match DB? |
|--------|---------|----------------|
| Subcategory canonical | `"Financial Technology"` | ✅ Yes (exact match) |
| Parent canonical | `"Finance & Insurance"` | ✅ Yes (broad bucket) |
| Synonym `.title()` | `"Banking"` → `"Banking"` | ❌ Probably not (DB has `"Investment Banking"`) |
| Raw synonym | `"fintech"` | ❌ No (case mismatch) |

**Key insight**: Synonyms belong in normalization (input matching). Only canonicals belong in DB search.

#### 2. `backend/graph/nodes/search/strategies/exact.py`

Before building industry conditions, check for key:

```python
async def execute_exact_strategy(supabase, filters: dict, state: dict, thread_id: str):
    # NEW: Check for normalized_keys first
    normalized_keys = state.get("normalized_keys", {})
    industry_key = normalized_keys.get("target_industry")

    industry_terms = []

    if industry_key:
        # Key exists - get DB-matchable canonical names
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        db_labels = cache.get_db_label_terms(industry_key, "industry", limit=15)
        if db_labels:
            industry_terms = db_labels
            logger.info(f"[{thread_id}] Key-based search: {industry_key} → {len(db_labels)} canonicals")

    # Fallback to existing string-based approach
    if not industry_terms:
        if filters.get("industries"):
            industry_terms = filters["industries"]
        elif filters.get("industry"):
            industry_terms = [filters["industry"]]

    # Build OR conditions for all terms
    for term in industry_terms:
        or_conditions.append(f"industries.cs.{{{term}}}")

    # ... rest of existing logic unchanged
```

**Key difference**: `get_db_label_terms()` returns ONLY canonicals — no synonyms, no fake `.title()` strings.

#### 3. Same pattern for `semantic.py`, `fuzzy.py`

Add the same key-first check at the top of each strategy.

### Integration Tests (Realistic Assertions per GPT 5.2)

**Problem with naive consistency test**: `assert all(r == results[0])` will fail because:
- DB tags are messy and multi-valued
- Different canonicals may have different coverage

**Better approaches**:

#### Option A: Monotonic Improvement Test
```python
def test_key_based_search_superset_of_string_search():
    """Key-based search should find at least as many companies as string search."""
    query = "fintech companies"

    # Old behavior (string-based)
    old_results = run_search_string_only(query)

    # New behavior (key-based)
    new_results = run_search_with_keys(query)

    old_names = set(r["name"] for r in old_results)
    new_names = set(r["name"] for r in new_results)

    # Key-based should be superset (finds at least same companies)
    assert old_names.issubset(new_names), (
        f"Key-based search should find all companies that string search finds. "
        f"Missing: {old_names - new_names}"
    )
```

#### Option B: Fixture-Based Test (Recommended)
```python
@pytest.fixture
def seed_fixture_companies(supabase):
    """Seed 2 fixture companies for testing."""
    companies = [
        {"name": "FinTech Corp", "industries": ["Financial Technology"]},
        {"name": "BankTech Inc", "industries": ["Banking & Credit"]},
    ]
    # Insert into DB
    for c in companies:
        supabase.table("companies").insert(c).execute()
    yield companies
    # Cleanup
    for c in companies:
        supabase.table("companies").delete().eq("name", c["name"]).execute()

def test_key_search_finds_subcategory_tagged_companies(seed_fixture_companies):
    """Query 'banking' should find both companies via finance_insurance key."""
    result = run_search("banking companies")
    names = [c["name"] for c in result["companies"]]

    # Both should be found (both are subcategories of finance_insurance)
    assert "FinTech Corp" in names, "Should find 'Financial Technology' tagged company"
    assert "BankTech Inc" in names, "Should find 'Banking & Credit' tagged company"
```

**Why fixture-based is better**: Deterministic, proves the pipeline improvement, doesn't require identical sets across phrasing.

### Definition of Done (Phase 1A)

- [ ] `ontology_cache.get_db_label_terms(key)` implemented (returns canonicals ONLY)
- [ ] `ontology_cache._find_industry_entry_with_parent(key)` helper implemented
- [ ] `exact.py` checks `normalized_keys` first, uses DB label terms
- [ ] `semantic.py` checks `normalized_keys` first, uses DB label terms
- [ ] `fuzzy.py` checks `normalized_keys` first, uses DB label terms
- [ ] If key missing/None, falls back to current string behavior
- [ ] Unit test: `get_db_label_terms()` returns correct canonicals
- [ ] Integration test: fixture-based test proving subcategory discovery
- [ ] **Documented limitation**: Only matches DB labels present as canonicals (parent/subcategories). No synonym-based label expansion. "Investment Banking" won't be found via "banking" unless it's an ontology canonical.

---

## Phase 1B: P→I Graph Walk for Profession-Based Expansion

**Goal**: If user mentions their profession, use existing P→I edges to find relevant industries.

**When to use**: User says "I'm a software engineer looking for companies" (no industry mentioned).

### File Changes

#### 1. `backend/graph/nodes/search/strategies/profession_based.py` (NEW)

```python
"""
Profession-based industry expansion using P→I graph walk.

Uses existing profession_to_industries.json edges.
Only used when:
- User has a profession (current_role)
- No explicit industry requested
"""

from services.career_graph_service import CareerGraphService

async def get_industries_for_profession(
    profession_key: str,
    limit: int = 5
) -> List[str]:
    """
    Get top industries for a profession using existing P→I mappings.

    Returns canonical industry names (for string search compatibility).
    """
    service = CareerGraphService()
    industries = service.get_industries(profession_key, limit=limit)

    # Return canonical names for search compatibility
    return [ind.to_name for ind in industries]
```

#### 2. Wire into search orchestration

In `backend/graph/nodes/search/legacy.py` or wherever search is orchestrated:

```python
# If no industry but we have profession, use P→I walk
normalized_keys = state.get("normalized_keys", {})
profession_key = normalized_keys.get("current_role")
industry_key = normalized_keys.get("target_industry")

if not industry_key and profession_key:
    # No industry requested, but we know their profession
    from graph.nodes.search.strategies.profession_based import get_industries_for_profession
    suggested_industries = await get_industries_for_profession(profession_key, limit=3)
    if suggested_industries:
        filters["industries"] = suggested_industries
        logger.info(f"[{thread_id}] P→I expansion: {profession_key} → {suggested_industries}")
```

### Definition of Done (Phase 1B)

- [ ] `get_industries_for_profession()` uses existing CareerGraphService
- [ ] Only triggers when profession exists but no industry requested
- [ ] Returns canonical names (compatible with current string search)
- [ ] Integration test: "software engineer looking for companies" returns tech/finance companies

---

## Phase 2: Context Filter Uses Keys

**Goal**: When filtering shown companies, use keys for more reliable matching.

**Priority**: Medium (after Phase 1 proves value)

### Current Behavior

```python
# context_filter.py
criteria["location"] = normalized_fields.get("location")  # String
# Filters: company.location == criteria["location"]
```

### Proposed Change

```python
# Check keys first
normalized_keys = state.get("normalized_keys", {})
location_key = normalized_keys.get("location")

if location_key:
    # Get canonical + known aliases
    cache = get_ontology_cache()
    locations_to_match = cache.get_location_variants(location_key)
    # locations_to_match = ["Netherlands", "Amsterdam", "Rotterdam"]
else:
    # Fallback to string
    locations_to_match = [normalized_fields.get("location")]
```

### Files to Change

- `backend/graph/nodes/context_filter/context_filter.py`

### Definition of Done (Phase 2)

- [ ] Location filtering uses keys when available
- [ ] Industry filtering uses keys when available
- [ ] Falls back to string matching when keys unavailable

---

## Phase 3: Routing & Enrichment (Lower Priority)

### 3A: Routing Uses Key Confidence

**Opportunity**: Route to clarification if key lookup failed.

```python
# hybrid_routing.py
normalized_keys = state.get("normalized_keys", {})
industry_key = normalized_keys.get("target_industry")

if normalized_fields.get("target_industry") and industry_key is None:
    # User mentioned industry but we couldn't map it
    # Consider asking for clarification
    confidence_penalty = 0.2
```

### 3B: Enrichment Uses Keys for Skill Context

**Opportunity**: Fetch required skills from profession key.

```python
# enrichment.py
profession_key = normalized_keys.get("current_role")
if profession_key:
    skills = skill_profession_mappings.get(profession_key, {}).get("core_skills", [])
    # Use in match explanation
```

### Definition of Done (Phase 3)

- [ ] Routing considers key lookup success/failure
- [ ] Enrichment uses profession key for skill context
- [ ] No breaking changes to existing behavior

---

## What We Are NOT Doing

| Proposed by Claude | Why Not |
|-------------------|---------|
| `get_related_industries()` | No industry-to-industry relationship data |
| Industry siblings/parents | No hierarchy edges exist |
| Add `industry_key` to companies table | Requires DB migration + backfill |

We only use **existing edges** from our ontology files.

---

## Risk Mitigation

### Backward Compatibility

Every change includes fallback:
```python
if key_exists:
    use_key_based_approach()
else:
    use_existing_string_approach()  # Current behavior
```

### Testing Strategy

| Test Type | Purpose |
|-----------|---------|
| Unit | `get_db_label_terms()` returns correct canonicals |
| Integration | Key-based search returns same results as synonym search |
| Regression | Existing string-based queries still work |

### Rollback Plan

All changes are additive. To rollback:
1. Remove key-first checks in search strategies
2. Existing string-based logic continues working

---

## Logging for Improvement Data

When key lookup provides value, log it:

```python
if industry_key and canonical:
    logger.info(
        f"[{thread_id}] KEY_MATCH: "
        f"key={industry_key} canonical='{canonical}' "
        f"input='{original_input}'"
    )
```

When key lookup fails (for future ontology improvements):

```python
if normalized_fields.get("target_industry") and not industry_key:
    logger.info(
        f"[{thread_id}] KEY_MISS: "
        f"value='{normalized_fields.get('target_industry')}' "
        f"no ontology key found"
    )
```

---

## Summary: Minimal Patch Path

Per GPT 5.2's recommendation:

1. **Phase 1A**: Key → Canonical Name → String Search (no DB changes)
2. **Phase 1B**: P→I graph walk using existing edges (no new relationships)
3. **Phase 2**: Context filter uses keys (same pattern)
4. **Phase 3**: Routing/Enrichment (lower priority)

**Total files to modify (Phase 1A)**: 4 files
- `ontology_cache.py` (add `get_db_label_terms` + `_find_industry_entry_with_parent` helper)
- `exact.py` (add key-first check)
- `semantic.py` (add key-first check)
- `fuzzy.py` (add key-first check)

**No breaking changes. No DB migrations. Immediate value.**
