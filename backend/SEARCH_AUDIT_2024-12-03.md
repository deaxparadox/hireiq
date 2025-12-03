# Search System Audit - December 3, 2024

## Issue
User searches for "fintech companies in Amsterdam" → Returns 0 companies
Direct Supabase query returns 4 companies

## Database Verification

**Companies in database:**
- Adyen (Amsterdam, Netherlands) - [Financial Technology]
- PayFlow Netherlands (Amsterdam, Netherlands) - [Financial Technology, Payments]
- CryptoVault Amsterdam (Amsterdam, Netherlands) - [Financial Technology, Cryptocurrency]
- FinanceAI Solutions (Amsterdam, Netherlands) - [Financial Technology, Artificial Intelligence]

**Total fintech companies in Amsterdam: 4**

## Test Results

### Test 1: Raw term "fintech"
```python
client.table('companies').select('*').or_('industries.cs.{fintech},description.ilike.%fintech%').execute()
```
**Result:** 1 company (TechRecruit London - false positive)

###Test 2: Normalized term "Financial Technology"
```python
client.table('companies').select('*').or_('industries.cs.{Financial Technology},description.ilike.%Financial Technology%').execute()
```
**Result:** 5 companies (Monzo, Revolut, Adyen, PayFlow, CryptoVault)

### Test 3: Financial Technology + Amsterdam (chained .or_() - creates AND)
```python
query = client.table('companies').select('*')
query = query.or_('industries.cs.{Financial Technology},description.ilike.%Financial Technology%')
query = query.ilike('location', '%Amsterdam%')
result = query.execute()
```
**Result:** 4 companies ✅ CORRECT

### Test 4: Multi-location with chained .or_()
```python
query = client.table('companies').select('*')
query = query.or_('industries.cs.{Financial Technology},description.ilike.%Financial Technology%')
query = query.or_('location.ilike.%Amsterdam%,location.ilike.%Haarlem%,location.ilike.%Almere%')
result = query.execute()
```
**Result:** 4 companies ✅ ALSO WORKS!

## Findings

1. **Normalization works:** "fintech" → "Financial Technology" ✅
2. **Database has data:** 4 fintech companies in Amsterdam ✅
3. **Single location filter works:** Returns 4 companies ✅
4. **Multi-location filter works:** Returns 4 companies ✅
5. **Chaining .or_() twice creates AND logic:** This is CORRECT for our use case ✅

## Root Cause

**The Supabase queries are working correctly!**

The issue must be in one of these areas:
1. **Extraction:** LLM not extracting "fintech" or "Amsterdam" correctly
2. **Normalization:** Converting to wrong terms or wrong format
3. **Filter Building:** Not passing the correct filters to search strategies
4. **Search Strategy Selection:** Not running exact/fuzzy/semantic search
5. **Early Termination:** Search terminating early before trying all strategies

## Next Steps

1. Add comprehensive logging to trace:
   - What does extraction output? (`extracted_fields`, `raw_extractions`)
   - What does normalization output? (`normalized_fields`)
   - What filters are built? (`search_params["filters"]`)
   - Which search strategy is executed?
   - What results does each strategy return?

2. Check if `raw_extractions` includes "fintech" and "Amsterdam"
3. Check if `normalized_fields` includes "Financial Technology" and location list
4. Check if search strategies are receiving correct filters
5. Check if location expansion is causing issues

## Hypothesis

The most likely issue is **location expansion**:
- User says "Amsterdam"
- System expands to `["Amsterdam, Netherlands", "Haarlem, Netherlands", "Almere, Netherlands"]`
- Search looks for exact match of "Amsterdam, Netherlands" but user said just "Amsterdam"
- ILIKE should handle this with `%Amsterdam%` pattern, but maybe the filter isn't being applied?

Alternative hypothesis:
- Search strategy is not being executed at all
- Routing is bypassing search
- Results are being filtered out post-search

## Action Items

- [x] Add debug logging to extraction node
- [x] Add debug logging to normalization node
- [x] Add debug logging to search parameter building
- [x] Add debug logging to each search strategy
- [x] Test with actual API call and trace full execution path
- [x] Check if location expansion is the issue

## RESOLUTION (2024-12-03)

**Root cause identified:**
1. Database search returns 0 due to multi-location Postgrest parsing issues
2. LLM fallback generates 9 companies successfully
3. Job verification (Serper) filters all 9 out because 0 have active jobs
4. Result: 0 companies shown to user

**Solution:** See `SEARCH_FINDINGS_2024-12-03.md` for detailed recommendations

**Key Insights:**
- Search system IS working (LLM generates 9 relevant companies)
- Job verification is too aggressive (should be additive, not subtractive)
- Location expansion breaks database search
- Multiple fallback layers make debugging hard
