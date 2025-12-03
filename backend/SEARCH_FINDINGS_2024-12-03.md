# Search System Findings - December 3, 2024

## Summary

**Issue:** User searches for "fintech companies in Amsterdam" → API returns 0 companies
**Root Cause:** Database search returns 0 → LLM generates 9 companies → Job verification (Serper) returns 0 jobs → All companies filtered out

## Key Findings

### 1. Search IS Working ✅
- Extraction: Correctly extracts "fintech" → normalizes to "Financial Technology" ✅
- Database search: Returns 0 companies (see issue #2 below)
- LLM fallback: Generates 10 companies ✅
- Validation: 9 companies pass validation ✅
- **Job verification: Filters all 9 companies out** ❌

### 2. Database Search Returns 0 Companies

**Test Results:**
```python
# Direct Supabase query works:
query.or_('industries.cs.{Financial Technology},...')
query.ilike('location', '%Amsterdam%')
→ Returns 4 companies ✅

# But when location is a list:
filters = {
    'industry': 'Financial Technology',
    'location': ['Amsterdam, Netherlands', 'Haarlem, Netherlands', 'Almere, Netherlands']
}
→ Returns 0 companies ❌
```

**Why:**
- Location normalization expands "Amsterdam" to `['Amsterdam, Netherlands', 'Haarlem, Netherlands', 'Almere, Netherlands']`
- Multi-location filter uses `.or_()` which creates Postgrest parsing errors when location contains commas
- The fix (use city names only) helps but database search still returns 0

### 3. Job Verification is Too Aggressive

**Current behavior:**
```
Search found: 9 companies
Serper verification: 0/9 have jobs (0% success rate)
Result: 0 companies shown
```

**This is wrong because:**
- Job verification should be a confidence signal, not a hard filter
- Serper might be misconfigured or rate-limited
- Even if no jobs are found, we should show companies with a note

### 4. The Real Problem: Multi-Layer Failures

The system has multiple fallback layers, but they're all failing:
1. **Database search** → 0 results (multi-location bug)
2. **LLM fallback** → 9 results ✅
3. **Job verification** → Filters all 9 out ❌
4. **Result** → 0 companies shown

## Recommendations

### Immediate Fixes (P0)

1. **Disable job verification by default**
   - Set `ENABLE_JOB_VERIFICATION=False` in .env
   - Job verification should be opt-in, not default
   - Current implementation is too aggressive

2. **Fix multi-location database search**
   - Root cause: Location expansion + Postgrest parsing issues
   - Options:
     - A) Don't expand locations (keep "Amsterdam" as-is)
     - B) Use first location only for database search
     - C) Fix Postgrest query building

3. **Change job verification to be additive, not subtractive**
   - Instead of filtering companies out, add a `has_active_jobs` flag
   - Show all companies, highlight those with verified jobs
   - Don't hide companies just because Serper returns 0

### System Design Issues (P1)

1. **Location normalization is too aggressive**
   - User says "Amsterdam"
   - System expands to 3 cities
   - Database search breaks
   - **Fix:** Keep user's original input, use normalization only for suggestions

2. **Too many fallback layers**
   - Database → LLM → Verification
   - Hard to debug when multiple layers fail
   - **Fix:** Simplify or make each layer independently useful

3. **Job verification architecture**
   - Current: Filter companies by job availability
   - Better: Rank/score companies by job availability
   - Best: Show jobs alongside companies (like LinkedIn)

## What Actually Works

✅ **Extraction & Normalization:** "fintech" → "Financial Technology"
✅ **LLM Fallback:** Generates relevant companies when database fails
✅ **Single location search:** Works perfectly when location is a string
✅ **Supabase queries:** Work correctly when properly formatted

## What Doesn't Work

❌ **Multi-location database search:** Returns 0 due to Postgrest parsing
❌ **Job verification:** Too aggressive, filters everything out
❌ **Location expansion:** Breaks database search

## Action Plan

1. ✅ Revert location filter changes (technical debt)
2. [ ] Disable job verification by default
3. [ ] Fix location expansion to not break database search
4. [ ] Redesign job verification as additive feature
5. [ ] Add comprehensive integration tests for search pipeline

## Testing Commands

```bash
# Test database query directly
python -c "from supabase import create_client; from config.settings import settings; \
client = create_client(settings.supabase_url, settings.supabase_key); \
query = client.table('companies').select('name, location'); \
query = query.or_('industries.cs.{Financial Technology}'); \
query = query.ilike('location', '%Amsterdam%'); \
print(len(query.execute().data))"

# Test API
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"content":"Show me fintech companies in Amsterdam","session_id":"test"}'
```

## References

- `backend/SEARCH_AUDIT_2024-12-03.md` - Detailed technical audit
- `backend/ACTIVE_JOBS_FILTERING_PLAN.md` - Job verification implementation plan
- `backend/services/serper_service.py` - Serper integration (needs fixing)
