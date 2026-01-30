# Complete Flow Audit: "AI companies in London"

## 1. Extraction (Stage 2)

**File:** `backend/graph/nodes/extraction/extraction.py`

### What Fields Are Extracted

For "AI companies in London", the LLM extraction produces:

```python
extracted_fields = {
    "target_industry": "AI",       # From "AI" keyword detection
    "location": "London"           # From location detection
}
```

### `explicit_fields` Output

The `detect_explicit_fields()` function at `extraction_postprocess.py:89-129` determines which fields were explicitly mentioned vs inferred:

```python
explicit_fields = {
    "target_industry": True,  # "AI" appears in message
    "location": True          # "London" appears in message
}
```

**How it works:**
- Checks if extracted value (or synonym) appears in the message
- Uses ontology lookup for canonical synonyms
- Industry indicator phrases: "companies in X", "X industry", "X sector"
- Location indicator phrases: "in X", "at X", "located in X"

**Key outputs stored in state:**
- `state["extracted_fields"]` = extracted entities
- `state["extraction_metadata"]["explicit_fields"]` = explicitness flags
- `state["raw_extractions"]` = raw detected terms for normalization

---

## 2. Normalization (Stage 3 - After `constraint_strength` Removal)

**File:** `backend/graph/nodes/normalization/normalization.py`

### What Is Produced Now

#### `normalized_keys`
```python
normalized_keys = {
    "target_industry": "artificial_intelligence",  # Ontology key
    "location": "GB_LDN"                          # Region key
}
```

#### `normalized_fields` (Canonical Display Names)
```python
normalized_fields = {
    "target_industry": "Artificial Intelligence",  # Display name
    "location": "London"                           # Display name
}
```

### Sticky Context / Anchors

**How they are updated (Phase 3 + Phase 4b):**

```python
# normalization.py:869-878
sticky_context = {
    "location": "London",
    "industry": "Artificial Intelligence",
    "last_updated_turn": 1,
    "explicit_when_set": {
        "location": True,   # AC2 compliance - tracks explicitness at anchor time
        "industry": True
    },
    "normalized_keys": {
        "target_industry": "artificial_intelligence",
        "location": "GB_LDN"
    }
}
```

**AC2 Compliance (lines 75-161):**
- `explicit_when_set` is ONLY updated when the anchor VALUE changes
- If value unchanged, original explicitness is PRESERVED across turns
- `update_sticky_context()` helper enforces this invariant

**For multi-turn conversations:**
- Phase 3 (lines 756-891): Inherits `location` and `industry` from sticky_context if not mentioned in current turn
- Phase 4 (lines 896-977): Syncs `normalized_keys` with inherited values
- Phase 4b (lines 984-1079): Final anchor enforcement - locks cannot be bypassed

### Are Ontology Synonyms/Keywords Still Available?

**YES** - they are retrieved via `get_ontology_fallback_terms()` in `legacy.py:201-284`:

```python
# legacy.py:201-284
def get_ontology_fallback_terms(industry_key: str) -> List[str]:
    """Get synonyms + keywords from ontology for fallback text search."""
    cache = get_ontology_cache()
    entry = cache.get_full_entry(industry_key, "industry")

    terms = []
    terms.extend(entry.get("synonyms", []))      # ["AI", "ML", "artificial intelligence"]
    terms.extend(entry.get("keywords", []))      # ["neural networks", "deep learning"]
    terms.append(entry.get("canonical_name", ""))

    # Also gets synonyms+keywords from subcategories
    for child in industries_with_parent(industry_key):
        terms.extend(child.get("synonyms", []))
        terms.extend(child.get("keywords", []))

    return unique_terms[:MAX_FALLBACK_TERMS]  # Capped at 15
```

**How passed forward:**
- Called directly in `_supabase_text_search()` and `_supabase_exact_match()`
- Not stored in state - computed on-demand from ontology cache

---

## 3. Search Execution (Stage 5 - `_supabase_text_search`)

**File:** `backend/graph/nodes/search/legacy.py:911-1023`

### Hard Filters Applied

| Field | Type | Coverage | Logic |
|-------|------|----------|-------|
| `location_key` | ALWAYS HARD | ~100% | `query.eq("location_key", location_key)` |
| `company_name` | ALWAYS HARD | N/A | `query.ilike("name", f"%{company_name}%")` |
| `company_type` | ALWAYS HARD | 91% | `query.eq("company_type", company_type)` |
| `working_language` | ALWAYS HARD | 96.8% | `query.contains("working_languages", [lang])` |

**Configured in `field_coverage.py:28-33`:**
```python
ALWAYS_HARD_FIELDS: Set[str] = {
    "location_key",
    "company_name",
    "company_type",
    "working_language",
}
```

### Dynamic Hard Filters (via `field_coverage.py`)

| Field | Condition | Current Status |
|-------|-----------|----------------|
| `work_env_type` | `can_hard_filter("work_env_type")` | Soft (coverage < 50%) |
| `visa_sponsorship` | `can_hard_filter("visa_sponsorship")` | Soft (coverage < 50%) |

```python
# legacy.py:977-992
if work_env_type:
    if can_hard_filter("work_env_type"):
        query = query.eq("work_env_type", work_env_type)
    else:
        logger.info(f"work_env_type={work_env_type} → soft boost (sparse)")
```

### How Industry Is Handled (Primary Recall Mechanism)

**Industry is ALWAYS soft** - uses ontology text search at `legacy.py:994-1007`:

```python
# legacy.py:999-1007
industry_key = normalized_keys.get("target_industry")
if industry_key:
    ontology_terms = get_ontology_fallback_terms(industry_key)
    if ontology_terms:
        text_conditions = _build_text_fallback_conditions(ontology_terms, thread_id)
        if text_conditions:
            combined_conditions = ",".join(text_conditions)
            query = query.or_(combined_conditions)  # OR across all terms
```

**Text conditions built (`legacy.py:301-337`):**
```python
# For each ontology term:
conditions.append(f"industries.cs.{{{escaped}}}")  # Array containment
conditions.append(f"description.ilike.%{escaped}%")  # Description match
conditions.append(f"name.ilike.%{escaped}%")  # Company name match
```

**For "AI companies in London":**
- Terms used: `["AI", "Artificial Intelligence", "machine learning", "deep learning", "neural networks", ...]`
- Search: `industries.cs.{AI} OR description.ilike.%AI% OR name.ilike.%AI% OR ...`

### Sparse Fields (Soft Boost Only)

| Field | Why Soft | Handling |
|-------|----------|----------|
| `work_env_type` | < 50% populated | Scoring boost only |
| `visa_sponsorship` | < 50% populated | Scoring boost only |
| `tech_stack` | Partial coverage | Scoring boost only |

Configured in `field_coverage.py:37-45`:
```python
DYNAMIC_FIELDS: Set[str] = {
    "work_env_type",
    "visa_sponsorship",
    "tech_stack",
}
```

---

## 4. Scoring (Phase 4 - `_calculate_key_based_bonus`)

**File:** `backend/graph/nodes/search/scoring.py:241-409`

### How `explicit_fields` Is Used (Replaces `constraint_strength`)

```python
# scoring.py:241-246
def _calculate_key_based_bonus(
    company: Dict[str, Any],
    normalized_keys: Optional[Dict[str, Any]] = None,
    explicit_fields: Optional[Dict[str, bool]] = None,  # NEW - replaces constraint_strength
    constraint_modifiers: Optional[Dict[str, str]] = None  # Legacy support
) -> Dict[str, float]:
```

**Explicit mention = 1.5x boost multiplier:**

```python
# scoring.py:307-318 (Industry example)
industry_key = normalized_keys.get("target_industry")
if industry_key and company.get("industry_key") == industry_key:
    bonuses["industry_key_bonus"] = 0.20  # Base
    if is_explicit("target_industry") or is_explicit("industry"):
        bonuses["industry_explicit_boost"] = 0.10  # +50% for explicit
        # Total: 0.30 when explicit
```

### Boosts Applied

| Field | Base Bonus | Explicit Boost | Max Total |
|-------|------------|----------------|-----------|
| `industry_key` | +0.20 | +0.10 | 0.30 |
| `location_key` | +0.12 | +0.06 | 0.18 |
| `career_level_key` | +0.10 | +0.05 | 0.15 |
| `profession_keys` | +0.08 | +0.04 | 0.12 |
| `language_keys` | +0.06 | +0.03 | 0.09 |
| `skill_ids` | +0.06 | +0.03 | 0.09 |

**Total possible key bonus: 0.93** (all fields match + explicit)

### `get_boost_weight()` from `field_coverage.py`

```python
# field_coverage.py:172-195
def get_boost_weight(field: str, is_explicit: bool = False) -> float:
    coverage = _coverage_cache.get(field, 0)

    if coverage < 20:
        # Very sparse - strong boost to acknowledge user intent
        return 0.25 if is_explicit else 0.15  # SPARSE_EXPLICIT_BOOST / SPARSE_IMPLICIT_BOOST
    elif coverage < 50:
        # Medium coverage
        return 0.15  # MEDIUM_COVERAGE_BOOST
    else:
        # Filterable field - still give match bonus
        return 0.10  # FILTERABLE_BOOST
```

---

## 5. Job Tiering & Matching (`_score_jobs_by_context`)

**File:** `backend/services/job_matching_service.py:605-763`

### New Logic with Regression Fix

**Key insight (lines 605-640):**
> STRUCTURAL PRINCIPLE: What the user explicitly asked for becomes a Tier A criterion.

### For "AI companies in London" (Industry-Focused, No Role/Skills/Level)

```python
# job_matching_service.py:674-677
has_role_criteria = bool(target_role or career_level or user_skills_set)
is_industry_focused = bool(target_industry) and not has_role_criteria

# job_matching_service.py:686-693 - THE TIER A REGRESSION FIX
if is_industry_focused:
    logger.info(f"Industry-focused query - all {len(jobs)} jobs are relevant (Tier A fix)")
    for job in jobs:
        job["_match_score"] = 2  # Auto-match score >= 2 threshold
        job["_match_reasons"] = [f"role at {target_industry} company"]
    return jobs  # ALL jobs at matching companies = Tier A
```

**Result:** All jobs at AI companies in London get **Tier A** because user asked specifically for that industry.

### For "Senior Python roles in AI companies" (Detailed Matching)

```python
# job_matching_service.py:695-760
for job in jobs:
    score = 0
    reasons = []

    # 1. Role match (+2)
    if target_role and target_role_lower in job_title:
        score += 2
        reasons.append("role match")

    # 2. Career level (+1)
    if career_level and _is_level_compatible(career_level, job_level):
        score += 1
        reasons.append("level match")

    # 3. Skills (+2 for 2+, +1 for 1)
    overlap = len(user_skills_set & job_skills_set)
    if overlap >= 2:
        score += 2
    elif overlap >= 1:
        score += 1

    # Job matches if score >= 2
    if score >= 2:
        matching_jobs.append(job)
```

### For "Visa Sponsorship Companies"

```python
# job_matching_service.py:741-745
if visa_required and job.get("visa_sponsorship"):
    # 2 points if visa was explicit focus, 1 point otherwise
    score += 2 if is_visa_focused else 1
    reasons.append("visa sponsorship")
```

**If user says "companies with visa sponsorship":**
- `is_visa_focused = True`
- Jobs with visa get +2 points → meets threshold → **Tier A**

---

## 6. Overall Flow Integrity

### Is Sticky Context Across Turns Still Functional?

**YES** - verified in normalization.py:

| Phase | Function | What It Does |
|-------|----------|--------------|
| Phase 3 (756-891) | Inheritance | Inherits industry/location if not mentioned |
| Phase 4 (896-977) | Key sync | Syncs normalized_keys with inherited values |
| Phase 4b (984-1079) | Anchor enforcement | Final invariant - locked anchors cannot be bypassed |

**Multi-turn example:**
- Turn 1: "AI companies in London" → sticky: `{industry: "AI", location: "London"}`
- Turn 2: "only startups please" → inherits `industry` and `location`, adds `company_type: "startup"`

### Are Display Names Still Canonical and Consistent?

**YES** - normalized_fields always contains ontology-validated canonical names:
```python
normalized_fields = {
    "target_industry": "Artificial Intelligence",  # From ontology canonical_name
    "location": "London"  # From location ontology
}
```

### Is LLM Fallback Still Triggered Only When DB Results Are Low?

**YES** - controlled in `execute_search.py:215-246`:
```python
MIN_RESULTS = 10

if tier_ab:
    final_companies = tier_ab[:MIN_RESULTS]
    if len(final_companies) < MIN_RESULTS and tier_c:
        needed = MIN_RESULTS - len(final_companies)
        final_companies.extend(tier_c[:needed])  # Supplement with LLM
elif tier_c:
    final_companies = tier_c[:MIN_RESULTS]  # DB empty - fallback only
```

### Unintended Side Effects from Removing `constraint_strength`

**None detected.** The simplification actually improves the system:

| Before (constraint_strength) | After (explicit_fields) |
|------------------------------|-------------------------|
| Complex MUST/PREFER/PENDING_RETRIEVAL_CHECK | Simple True/False |
| Needed coverage checks to promote PENDING→MUST | Uses field_coverage.py for filtering |
| Industry required safety cache | Industry always soft (text search) |
| Job tiering checked constraint strength | Job tiering checks query_context directly |

---

## 7. Summary Table

| Component | Key Inputs | Key Outputs | Status |
|-----------|------------|-------------|--------|
| **Extraction** | User message, ontology cache | `extracted_fields`, `explicit_fields`, `raw_extractions` | Same |
| **Normalization** | extracted_fields, ontology cache | `normalized_keys`, `normalized_fields`, `sticky_context.explicit_when_set` | **Better** (AC2 compliance, constraint_strength removed) |
| **Search Filters** | normalized_keys, field_coverage | Hard: location_key/company_type/working_language/company_name; Soft: industry (ontology text search) | **Better** (data-aware dynamic filters) |
| **Scoring** | explicit_fields, normalized_keys, coverage cache | `bonuses` dict with base + explicit boosts | **Better** (simplified, 1.5x explicit boost) |
| **Tiering** | query_context, jobs | Tier A/B/C with reasons | **Better** (regression fix for industry-focused queries) |
| **Multi-turn Context** | sticky_context, normalized_keys | Preserved industry/location/explicit_when_set | Same |

---

## Verdict

**The refactor is safe, complete, and an improvement:**

1. **constraint_strength fully removed** - no remnants in normalization or search
2. **explicit_fields provides equivalent functionality** with simpler logic
3. **Data-aware filtering working** via field_coverage.py
4. **Tier A regression fixed** - industry-focused queries now get Tier A
5. **Sticky context preserved** - multi-turn conversations work correctly
6. **Ontology integration intact** - synonyms/keywords used for text search fallback
7. **No breaking changes** - all existing patterns continue to work

---

## 8. Connect & Engage (Post-Save Flow)

**File:** `backend/services/contacts/contact_service.py`

### When User Clicks "Connect & Engage"

After saving a company and moving it to "Connect & Engage" column:

```python
# Input from frontend
{
    "company_id": "uuid-123",
    "company_name": "DeepMind",
    "website": "https://deepmind.com"
}
```

### Step 1: Domain Extraction

```python
# contact_service.py - extract domain from website
website = "https://deepmind.com/careers"
domain = "deepmind.com"  # Stripped protocol, path, www
```

### Step 2: Contact Discovery (Waterfall)

**File:** `backend/services/contacts/providers/`

| Provider | Priority | What It Returns |
|----------|----------|-----------------|
| Prospeo | 1st | Email, name, title, LinkedIn |
| Apollo | 2nd (fallback) | Email, name, title, company info |

```python
# Waterfall logic
for provider in [ProspeoProvider(), ApolloProvider()]:
    contacts = await provider.search_by_domain(domain)
    if contacts:
        return contacts  # Stop at first success
return []
```

### Step 3: Job Signal Extraction

**File:** `backend/services/contacts/job_signals.py`

Scans company's job descriptions for targeting signals:

```python
# job_signals.py
signals = extract_job_signals(company_id)
# Output:
{
    "hiring_teams": ["Engineering", "Research"],
    "tech_stack": ["Python", "TensorFlow"],
    "growth_areas": ["AI Safety", "Multimodal"]
}
```

### Step 4: Contact Enrichment

```python
# Final contact output
{
    "name": "Jane Smith",
    "title": "Engineering Manager",
    "email": "jane@deepmind.com",
    "linkedin": "linkedin.com/in/janesmith",
    "relevance": "high",  # Based on job signals
    "targeting_reason": "Hiring for AI Safety team"
}
```

### Step 5: Email Draft Generation

**File:** `backend/services/engage/email_service.py`

```python
# Input
user_profile + company_context + contact_info

# LLM generates personalized draft
{
    "subject": "Re: AI Safety roles at DeepMind",
    "body": "Hi Jane, I noticed DeepMind is expanding the AI Safety team..."
}
```

### Provider Architecture

| Class | Role | API |
|-------|------|-----|
| `BaseContactProvider` | Abstract interface | `search_by_domain()`, `enrich()` |
| `ProspeoProvider` | Primary | Prospeo API |
| `ApolloProvider` | Fallback | Apollo API |

---

*Audit Date: 2024-12-30, Updated: 2026-01-24*
