# Search Filter Bug Fix - Industry Priority

## Problem Summary

**Symptom**: When refining a search by adding company_type (e.g., "Only startups please"), the grounded search returns companies from the company_type industry instead of preserving the original industry filter.

**Example**:
- Turn 1: "Show me fintech companies in Amsterdam" → ✅ Returns fintech companies
- Turn 2: "Only the remote friendly ones" → ✅ Still returns fintech companies
- Turn 3: "Show me more" → ✅ Still returns fintech companies
- Turn 4: "Only startups please" → ❌ Returns "Startup Studios / Venture Building" instead of "Fintech startups"

## Root Cause

The grounded search function `generate_companies_with_grounding()` is being called with `search_term` set to the **company_type** ("startups") instead of the **industry** ("Financial Technology") when both filters are present.

### Evidence from Logs:

```
Turn 1-3: requesting 10 companies for 'Financial Technology' ✅
Turn 4: requesting 10 companies for 'startups' ❌
```

The prompt on line 1727 in `legacy.py` uses this search_term:

```python
prompt = f"""Find {limit} real companies whose PRIMARY BUSINESS is {search_term}{location_text}.
```

When `search_term="startups"`, the prompt becomes:
> "Find 10 real companies whose PRIMARY BUSINESS is startups in Amsterdam"

This searches for "startup ecosystem" companies (venture studios, accelerators) instead of "fintech companies that are startups".

## Solution: Filter Priority Hierarchy

The grounded search should follow this priority when constructing the `search_term`:

### Priority 1: Industry (if present)
If `industry` filter exists, it should ALWAYS be the primary search term.

### Priority 2: Role (if no industry)
If only `role` is specified, use that as the search term.

### Priority 3: Company Type (only if no industry or role)
Only use `company_type` as primary search term if it's the ONLY filter.

### Example Logic:

```python
def _determine_primary_search_term(filters):
    """
    Determine the primary business focus for grounded search prompt.

    Priority:
    1. Industry - what companies DO (Financial Technology, Semiconductor, AI)
    2. Role - what professionals they HIRE (Software Engineer, Product Designer)
    3. Company Type - their STRUCTURE (startup, enterprise)

    Examples:
    - filters={industry:"fintech", company_type:"startup"} → "fintech" (not "startups")
    - filters={role:"designer", location:"Amsterdam"} → "designer" (no industry given)
    - filters={company_type:"startup", location:"SF"} → "startups" (only filter)
    """
    if filters.get("industry"):
        return filters["industry"]
    elif filters.get("role"):
        return filters["role"]
    elif filters.get("company_type"):
        return filters["company_type"]
    else:
        return "companies"  # Fallback
```

## Implementation Steps

### Step 1: Add Filter Priority Function

Add the `_determine_primary_search_term()` helper function to `legacy.py`.

### Step 2: Update Grounded Search Calls

Wherever `generate_companies_with_grounding()` is called, replace:

**Before**:
```python
# Wrong - passes company_type as search_term
results = generate_companies_with_grounding(
    search_term=filters.get("company_type", "startups"),  # ❌ Wrong priority
    location=filters.get("location"),
    ...
)
```

**After**:
```python
# Correct - determines search_term with proper priority
primary_term = _determine_primary_search_term(filters)
results = generate_companies_with_grounding(
    search_term=primary_term,  # ✅ Industry takes priority
    location=filters.get("location"),
    ...
)
```

### Step 3: Update Prompt to Handle Multiple Filters

The grounded search prompt should mention secondary filters as CONSTRAINTS, not primary business focus:

**Before**:
```
Find 10 real companies whose PRIMARY BUSINESS is startups in Amsterdam.
```

**After**:
```
Find 10 real companies whose PRIMARY BUSINESS is Financial Technology in Amsterdam.

ADDITIONAL CONSTRAINTS:
- Company type: startup
- Remote friendly: yes

The companies MUST be in the Financial Technology industry AND meet these additional criteria.
```

### Step 4: Post-Filtering for Validation

After grounded search returns results, validate that companies match ALL filters:

```python
def _validate_search_results(companies, filters):
    """Filter out companies that don't match required filters."""
    validated = []

    for company in companies:
        # Check industry match
        if filters.get("industry"):
            if not _industry_matches(company.get("industry"), filters["industry"]):
                logger.warning(f"Filtered out {company['name']}: industry mismatch")
                continue

        # Check other filters...
        validated.append(company)

    return validated
```

## Testing Strategy

### Unit Test:
```python
def test_filter_priority_determination():
    # Case 1: Industry + company_type
    assert _determine_primary_search_term({
        "industry": "Financial Technology",
        "company_type": "startup"
    }) == "Financial Technology"

    # Case 2: Role only
    assert _determine_primary_search_term({
        "role": "Product Designer"
    }) == "Product Designer"

    # Case 3: Company type only
    assert _determine_primary_search_term({
        "company_type": "startup"
    }) == "startup"
```

### Integration Test:
```python
def test_grounded_search_respects_industry_filter():
    filters = {
        "industry": "Financial Technology",
        "company_type": "startup",
        "location": "Amsterdam"
    }

    results = search_companies_supabase(..., filters)

    # All results MUST be fintech companies
    for company in results:
        assert "fintech" in company["industry"].lower() or \
               "financial" in company["industry"].lower()
```

### Golden Journey Test:
The existing `test_golden_fintech_amsterdam_multi_turn` should pass after this fix, specifically:
- Turn 4: "Only startups please" should return fintech startups, not venture studios

## Expected Outcome

After this fix:

```
Turn 1: "Show me fintech companies in Amsterdam"
→ Grounded search: "Financial Technology" ✅
→ Results: Stripe, Adyen, Revolut

Turn 4: "Only startups please"
→ Grounded search: "Financial Technology" ✅ (NOT "startups")
→ Additional filter: company_type=startup
→ Results: Early-stage fintech companies (Plaid, Mercury), NOT venture studios
```

## Files to Modify

1. `backend/graph/nodes/search/legacy.py`
   - Add `_determine_primary_search_term()` helper
   - Update all calls to `generate_companies_with_grounding()`
   - Add result validation filter
   - Update prompt template to include secondary constraints

2. `backend/test_golden_journeys.py`
   - Already has test coverage - should pass after fix

## Success Criteria

✅ Turn 4 of golden journey test passes
✅ Grounded search uses correct primary term (industry > role > company_type)
✅ Post-filtering validates results match ALL filters
✅ No regression in existing search behavior
