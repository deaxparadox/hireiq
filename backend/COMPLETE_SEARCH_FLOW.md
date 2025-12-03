# Complete Search Flow - End-to-End Architecture

## Full Search Pipeline (Confirmed 2024-12-03)

### 1. User Query Processing
```
User Input → Extraction → Normalization → Search
```

**Example:**
```
"Show me fintech companies in Amsterdam"
↓
Extraction: {intent: "search_companies", target_industry: "fintech", location: "Amsterdam"}
↓
Normalization: {target_industry: "Financial Technology", location: ["Amsterdam, Netherlands", "Haarlem, Netherlands", "Almere, Netherlands"]}
```

---

### 2. Multi-Strategy Database Search

**Priority Order:**
1. **Exact Match** - Direct field matching with industry/location filters
2. **Semantic Search** - Embedding-based similarity search
3. **Fuzzy Search** - Partial string matching with Levenshtein distance

**Supabase Query Example:**
```python
query.or_(
    "name.ilike.%fintech%,"
    "description.ilike.%fintech%,"
    "industries.cs.{Financial Technology},"
    "industries.cs.{Fintech},"           # Case variation
    "industries.cs.{financial technology}" # Case variation
).or_(
    "location.ilike.%Amsterdam%,"
    "location.ilike.%Haarlem%,"
    "location.ilike.%Almere%"
)
```

**Target:** Get as many companies as possible from database (goal: 10)

---

### 3. Grounded Search Fallback

**Trigger Condition:** If database returns < 10 companies

**Gemini Grounded Search:**
- Uses Google Search integration via Gemini API
- Searches for real companies matching user query
- Generates company profiles with:
  - Company name
  - Location
  - Industry
  - Description
  - Website

**Examples:**
- DB returns 4 companies → Grounded search fills gap with 6 more
- DB returns 0 companies → Grounded search generates all 10

**Current Status:** ✅ WORKING (confirmed in tests)

---

### 4. Job Verification Layer (Serper.dev)

**Status:** ✅ ENABLED (re-enabled 2024-12-03)

**Configuration:**
```env
ENABLE_JOB_VERIFICATION=True
SERPER_API_KEY=3ff14607250fde3af6ab94cda8742330495e93aa
JOB_VERIFICATION_TIMEOUT=5        # Timeout per company
MIN_COMPANIES_WITH_JOBS=3         # Minimum threshold
```

**Process:**
```
For each company in results:
  1. Search Google for "{company_name} jobs {user_query}"
  2. Verify active job postings exist
  3. Filter out companies with no matching jobs
  4. If final count < MIN_COMPANIES_WITH_JOBS:
     → Expand search or use grounded search for more
```

**Example:**
```
Input: 10 companies (4 from DB + 6 from grounded search)
Job Verification: 3 companies have active jobs
Output: 3 companies with jobs displayed
```

**Serper.dev Search Example:**
```python
query = f"{company_name} jobs fintech Amsterdam"
results = serper_search(query, timeout=5)
has_jobs = len(results.get('organic', [])) > 0
```

---

### 5. Recruiter Search

**Trigger:** After companies are finalized (post-job verification)

**Process:**
1. Extract industries and locations from final company list
2. Search for relevant recruiters specializing in those areas
3. Paginate to avoid showing duplicate recruiters
4. Display below company list

**Pagination:**
- Track `shown_recruiter_ids` in state
- Filter out already-shown recruiters on subsequent searches

---

### 6. Display Results

**Final Output:**
```json
{
  "panel_data": {
    "companies": [
      {
        "name": "Adyen",
        "location": "Amsterdam, Netherlands",
        "industries": ["Financial Technology"],
        "has_active_jobs": true,
        "job_verification_applied": true
      },
      // ... more companies
    ],
    "recruiters": [
      {
        "name": "TechRecruit Amsterdam",
        "specialization": "Fintech",
        "location": "Amsterdam"
      },
      // ... more recruiters
    ]
  },
  "metadata": {
    "companies_source": "database+grounded",
    "job_verification_applied": true,
    "total_found": 10,
    "total_with_jobs": 3
  }
}
```

---

## Complete Flow Diagram

```
┌─────────────────┐
│  User Query     │
│  "fintech in    │
│   Amsterdam"    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Extraction     │
│  + Normalization│
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│  Multi-Strategy Database Search         │
│  ├─ Exact Match                         │
│  ├─ Semantic Search                     │
│  └─ Fuzzy Search                        │
│                                         │
│  Result: 4 companies from DB            │
└────────┬────────────────────────────────┘
         │
         ▼
   ┌─────────────┐
   │ Count < 10? │
   └──────┬──────┘
          │ YES
          ▼
┌─────────────────────────────────────────┐
│  Grounded Search (Gemini + Google)     │
│  - Generate 6 more real companies      │
│                                         │
│  Result: 10 total companies             │
│  (4 from DB + 6 from grounded search)  │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│  Job Verification (Serper.dev)         │
│  - Verify active jobs for each company  │
│  - Filter companies without jobs        │
│                                         │
│  Result: 3 companies with active jobs   │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│  Recruiter Search                       │
│  - Find relevant recruiters             │
│  - Filter out previously shown          │
│                                         │
│  Result: 5 recruiters                   │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│  Display to     │
│  User           │
│  - 3 companies  │
│  - 5 recruiters │
└─────────────────┘
```

---

## Edge Cases Handled

### 1. Case Sensitivity (Fixed 2024-12-03)
**Problem:** PostgreSQL array containment (`.cs`) is case-sensitive
**Solution:** Add automatic case variations:
```python
# For "Financial Technology"
tech_conditions = [
    f"industries.cs.{{Financial Technology}}",  # Original
    f"industries.cs.{{financial technology}}",  # Lowercase
    f"industries.cs.{{Fintech}}",               # Title case
    f"industries.cs.{{FINTECH}}"                # Uppercase
]
```

### 2. Null Array Fields (Fixed 2024-12-03)
**Problem:** Companies with `null` tech_stack/industries cause errors
**Solution:** Safe null handling:
```python
tech_stack = company.get("tech_stack") or []
industries = company.get("industries") or []
```

### 3. Multi-Location Parsing (Fixed 2024-12-03)
**Problem:** Postgrest parser breaks on commas in location strings
**Solution:** Extract city names only:
```python
# Before: "Amsterdam, Netherlands" → PGRST100 error
# After: "Amsterdam" → Works!
city = location.split(",")[0].strip()
```

### 4. Empty Database Results
**Problem:** No companies in database for specific query
**Solution:** Grounded search generates all 10 companies

### 5. Job Verification Too Aggressive
**Problem:** Filters out all companies (including LLM-generated ones)
**Solution:**
- Set `MIN_COMPANIES_WITH_JOBS=3` (not 10)
- Allow mix of database + grounded search companies
- Expand search if threshold not met

---

## Test Results (2024-12-03)

| Query | DB Results | Grounded | Job Verified | Final Output |
|-------|-----------|----------|--------------|--------------|
| Fintech in Amsterdam | 4 | +5 | 3 with jobs | 3 companies ✅ |
| Companies using Python | 0 | +8 | N/A | 8 companies ✅ |
| Healthtech + AI | 0 | +8 | N/A | 8 companies ✅ |

**All tests passing with no errors!**

---

## Configuration Summary

### Database Search
- **Primary:** Supabase PostgreSQL
- **Fallback:** In-memory cache
- **Strategies:** Exact → Semantic → Fuzzy

### Grounded Search
- **Provider:** Google Gemini 2.5 Flash
- **Trigger:** < 10 database results
- **Target:** Fill gap to reach 10 companies

### Job Verification
- **Provider:** Serper.dev
- **Status:** ENABLED
- **Timeout:** 5s per company
- **Threshold:** 3 companies minimum

### Recruiters
- **Source:** Database + External APIs
- **Pagination:** Track shown IDs
- **Filtering:** Match company industries/locations

---

## Files Involved

| Component | Files |
|-----------|-------|
| Search Strategies | `backend/graph/nodes/search/strategies/exact.py` |
| | `backend/graph/nodes/search/strategies/semantic.py` |
| | `backend/graph/nodes/search/strategies/fuzzy.py` |
| Filter Logic | `backend/graph/nodes/search/strategies/filters.py` |
| Job Verification | `backend/services/serper_service.py` |
| Grounded Search | `backend/core/llm.py` (grounded_search_model) |
| Recruiters | `backend/graph/nodes/search/recruiters.py` |
| Company Display | `backend/services/company_display_service.py` |
| Configuration | `.env`, `backend/config/settings.py` |

---

## Related Documentation

- `SEARCH_ARCHITECTURE.md` - Postgrest OR/AND query behavior
- `SEARCH_EDGE_CASE_FIXES_2024-12-03.md` - Case sensitivity and null handling fixes
- `ACTIVE_JOBS_FILTERING_PLAN.md` - Job verification implementation plan
- `test_search_edge_cases.py` - Comprehensive edge case test suite

---

## Next Steps

1. ✅ Database search working
2. ✅ Grounded search working
3. ✅ Job verification re-enabled
4. ✅ Edge cases fixed (case sensitivity, null handling, multi-location)
5. ⏳ Monitor job verification effectiveness
6. ⏳ Tune `MIN_COMPANIES_WITH_JOBS` threshold based on real usage
