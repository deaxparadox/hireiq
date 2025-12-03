# Search Architecture - Filter Logic

## Postgrest OR/AND Query Behavior

**Key Insight:** Chaining `.or_()` calls in Supabase/Postgrest creates AND relationships between groups.

```python
# CORRECT: Single .or_() call for OR within a group
query.or_("name.ilike.%fintech%,description.ilike.%fintech%,industries.cs.{Financial Technology}")
→ name LIKE fintech OR description LIKE fintech OR industries CONTAINS fintech ✅

# CORRECT: Chained .or_() calls for AND between groups
query.or_("industries.cs.{Financial Technology}").or_("location.ilike.%Amsterdam%")
→ (industries group) AND (location group) ✅

# INCORRECT: Multiple values with commas/spaces break Postgrest
query.or_("location.ilike.%Amsterdam%2C+Netherlands%")
→ PGRST100 parsing error ❌
```

## Current Filter Architecture

### Industry Filter
**Pattern:** Single `.or_()` with all industry conditions
```python
all_conditions = []
for industry in industries:
    all_conditions.append(f"name.ilike.%{industry}%")
    all_conditions.append(f"description.ilike.%{industry}%")
    all_conditions.append(f"industries.cs.{{{industry}}}")
query = query.or_(",".join(all_conditions))
```
**Result:** `(ind1_name OR ind1_desc OR ind1_array OR ind2_name OR ...)` ✅

### Location Filter
**Pattern:** Separate `.or_()` call (creates AND with industries)
```python
# Multi-location
all_conditions = []
for loc in locations:
    city = loc.split(",")[0].strip()  # Extract city name only
    all_conditions.append(f"location.ilike.%{city}%")
query = query.or_(",".join(all_conditions))
```
**Result:** `(industries group) AND (loc1 OR loc2 OR loc3)` ✅

**Bug Fixed (2024-12-03):** Was using `Amsterdam%2C+Netherlands` which broke Postgrest. Now uses just `Amsterdam`.

### Tech Stack Filter
**Pattern:** Separate `.or_()` call in `apply_enriched_filters()`
```python
tech_conditions = [f"tech_stack.cs.{{{tech}}}" for tech in tech_list]
query = query.or_(",".join(tech_conditions))
```
**Result:** `(industries) AND (locations) AND (tech1 OR tech2)` ✅

**Note:** No URL encoding needed for tech stack (no commas/spaces in tech names)

### Other Filters
**Pattern:** Direct equality/comparison (creates AND)
```python
query = query.eq("company_type", "startup")
query = query.gte("employee_count", 50)
query = query.ilike("work_env_type", "%remote%")
```
**Result:** All create AND conditions ✅

## Filter Combinations

### Example 1: "fintech companies in Amsterdam"
```
Industry: fintech → Financial Technology
Location: Amsterdam → [Amsterdam, Haarlem, Almere]

Query:
.or_("name.ilike.%fintech%,description.ilike.%fintech%,industries.cs.{Financial Technology}")
.or_("location.ilike.%Amsterdam%,location.ilike.%Haarlem%,location.ilike.%Almere%")

Result: (fintech conditions) AND (Amsterdam OR Haarlem OR Almere)
```

### Example 2: "remote fintech or healthtech companies"
```
Industries: [fintech, healthtech]
Work env: remote

Query:
.or_("name.ilike.%fintech%,...,name.ilike.%healthtech%,...")
.ilike("work_env_type", "%remote%")

Result: (fintech OR healthtech conditions) AND (remote)
```

### Example 3: "startups using Python or Java"
```
Company type: startup
Tech stack: [Python, Java]

Query:
.eq("company_type", "startup")
.or_("tech_stack.cs.{Python},tech_stack.cs.{Java}")

Result: (startup) AND (Python OR Java)
```

## Common Pitfalls

### ❌ WRONG: URL encoding commas in OR queries
```python
# This breaks Postgrest parser
loc = "Amsterdam, Netherlands"
encoded = loc.replace(",", "%2C")
query.or_(f"location.ilike.%{encoded}%")
→ PGRST100 parsing error
```

### ✅ CORRECT: Extract city names or use simple strings
```python
city = loc.split(",")[0]  # "Amsterdam"
query.or_(f"location.ilike.%{city}%")
→ Works perfectly
```

### ❌ WRONG: Creating separate .or_() for each value
```python
for loc in locations:
    query = query.or_(f"location.ilike.%{loc}%")
→ Creates: loc1 AND loc2 AND loc3 (wrong!)
```

### ✅ CORRECT: Combine conditions, single .or_()
```python
conditions = [f"location.ilike.%{loc}%" for loc in locations]
query = query.or_(",".join(conditions))
→ Creates: loc1 OR loc2 OR loc3 (correct!)
```

## Testing Checklist

- [ ] Single industry, single location → 4+ results
- [ ] Single industry, multiple locations → Results from all locations
- [ ] Multiple industries, single location → Results from all industries
- [ ] Industry + location + tech_stack → All filters applied (AND)
- [ ] Locations with commas (e.g., "Amsterdam, Netherlands") → No parsing errors
- [ ] Empty/None filters → No errors, returns all companies

## References

- Postgrest Documentation: https://postgrest.org/en/stable/references/api/tables_views.html
- Supabase Python Client: https://supabase.com/docs/reference/python/select
- Bug Report: SEARCH_FINDINGS_2024-12-03.md
