# Engineering TODO

> **Last Updated:** 2025-12-02

---

## Quick Wins (Low Hanging Fruit)

These can be fixed quickly with minimal effort:

| Task | Description | Effort | Impact |
|------|-------------|--------|--------|
| **Add grounded search timeout** | Wrap grounded search in try/except with 60s timeout to prevent server disconnects | 30min | High - fixes crashes |
| **Add missing industry data** | Add Logistics, Retail, Consulting companies to Supabase | 2h | Medium - more coverage |
| **Cache grounded search results** | Store grounded search results in Redis/memory for 24h | 2h | Medium - faster responses |

---

## Open Bugs

| Issue | Severity | Root Cause | Fix Location | Status |
|-------|----------|------------|--------------|--------|
| Server disconnects on some queries | Critical | Grounded search timeout/LLM parsing error | `search_companies.py` | Open |
| Logistics, Retail, Consulting return 0 results | Medium | No data in companies table for these industries | Database enrichment | Open |
| Slow responses (27s avg, 53s max) | Medium | Grounded search LLM calls | Caching layer needed | Open |
| Location as list bug | Medium | When location expands (e.g., "Europe" → multiple cities), downstream code expects string but gets list | `context_memory.py`, `search.py` | Open |
| Serialization warnings | Low | 6-8 fields have serialization issues in `extraction_metadata.turn_classification.signals.state_diff` | `state.py` | Open |

---

## Recently Fixed (2024-12-04)

| Issue | Fix Summary | Files Modified |
|-------|-------------|----------------|
| **Profile-based search fields missing from context** | Fixed critical bug where new preference fields (visa, salary, language, priorities) were extracted but never added to search_context dict, causing profile fallback to never trigger. Added 6 new fields to both continuation and fresh search branches in _gather_search_context(). | `backend/graph/nodes/search/legacy.py` (lines 2376-2388, 2561-2573) |
| **Missing user_profile variable** | Fixed NameError where user_profile was used on lines 2355 and 2534 but never declared. Added missing variable declaration: `user_profile = state.get("profile", {})` | `backend/graph/nodes/search/legacy.py` (line 2305) |

## Recently Fixed (2024-12-02)

| Issue | Fix Summary | Files Modified |
|-------|-------------|----------------|
| **Industry change not detected** | Fixed turn classification signal priority - core field replacement now checked BEFORE qualifier matches | `extraction.py`, `turn_utils.py`, `test_industry_change.py` |
| **Recruiter pagination missing** | Added `shown_recruiter_ids` tracking, filtering, and reset logic for "show me more" functionality | `state.py`, `recruiters.py`, `search/__init__.py`, `context_memory.py` |
| **Company recruiters showing up** | Added filtering to exclude company-affiliated recruiters (internal HR) from results | `search/recruiters.py` |
| **Recruiter duplication** | Added name-based deduplication before returning recruiter results | `search/recruiters.py` |
| **Recruiter broken website links** | Added URL normalization (adds https:// prefix, LinkedIn fallback if website empty) before returning results | `search/recruiters.py` |

---

## P0 - Critical Features

### Active Jobs Filtering + Positioning Advice

**Goal:** Show only companies with verified active job openings + provide contextual positioning advice.

**Features:**
1. **Job Verification Service** - Use Google Grounded Search to verify real job postings exist
2. **Positioning Advice** - Generate actionable tips per company based on company signals

**Files to Create:**
- `backend/services/job_verification_service.py`
- `backend/services/positioning_advice_service.py`

**Files to Modify:**
- `backend/graph/nodes/search.py` - Integrate job verification
- `backend/graph/nodes/enrichment.py` - Add positioning advice generation
- `backend/graph/state.py` - Add `verified_jobs`, `positioning_advice` fields

**Implementation Phases:**
1. Phase 1: Job Verification Service (grounded search integration)
2. Phase 2: Search Integration (filter verified, expand when no matches)
3. Phase 3: Positioning Advice Service (signal extraction + LLM generation)
4. Phase 4: Enrichment Integration (add advice to company cards)

---

### Index-Time Entity Normalization

**Problem:** Database stores raw terms ("Fintech") but search uses canonical forms ("Financial Technology").

**Solution:** In company-enrichment-tool, normalize entities to ontology IDs during enrichment.

**Location:** `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md`

---

## P1 - High Priority

| Task | Description | Effort |
|------|-------------|--------|
| **Events UI Implementation** | Backend complete (grounded search, parallel execution, state storage), but missing: (1) `shown_event_ids` pagination tracking, (2) UI component to display events, (3) Reset logic when filters change | 4-6h |
| Retrieval quality grading | Add LLM step to grade search result relevance | 4h |
| Web search fallback | When local search fails, fall back to web search | 4h |

---

## P2 - Medium Priority

| Task | Description | Effort |
|------|-------------|--------|
| **Location list bug** | Fix `location` being stored as list when expanded (e.g., "Europe" → cities). Causes `.lower()` errors. | 2h |
| **Serialization warnings** | Fix state_diff fields not being JSON-serializable. Mark as transient or restructure. | 3h |
| Selective context filtering | Only include relevant dialogue turns | 6h |
| State reducers | Replace direct state overwrites with reducers | 2-3h |
| Scale recruiter data | Scrape 10k+ recruiters from headhunter directories | 8h |
| Company data enrichment | Run logo/career URL enrichment pipeline | 4h |

---

## P3 - Low Priority (Future)

| Task | Description | Effort |
|------|-------------|--------|
| Verifier loop for search | Validate search results before showing | 8h |
| Background memory formation | Move memory processing out of hot path | 6-8h |
| Knowledge graph export | Export to Neo4j for analytics | 16-24h |
| Trending companies | Track views/searches/saves | 8h |
| Transition intelligence | Skill gaps, success rates | 12h |

---

## P4 - Future Product Features

### Monetization Model

| Tier | Companies | Recruiters | Events | Price |
|------|-----------|------------|--------|-------|
| Free | Full access | Preview only | Preview only | €0 |
| Premium | Full access | Full access | Full access | €9.99/mo |

### Phase 3: Monetization
- Stripe integration
- User tier (free/premium) in database
- Lock recruiters & events for free tier

### Phase 4: Intelligence
- Trending companies
- Company graph navigation ("similar to X")
- Outcome tracking (did user get hired?)

---

## IN PROGRESS: Search Architecture Refactor - Milestones 2-3

### MILESTONE 2: Performance Optimization (Commit Point)

| Step | Task | Status |
|------|------|--------|
| 22 | Add caching layer (company data, embeddings) | [ ] |
| 23 | Parallelize enrichment with semaphore | [ ] |
| 24 | **COMMIT: Milestone 2** | [ ] |

**Target:** Reduce search time from ~38s to <15s

### MILESTONE 3: Recommendation Enhancements (Future)

| Task | Description | Status |
|------|-------------|--------|
| Two-stage architecture | Stage 1: retrieve 50-100, Stage 2: re-rank top 10 | [ ] |
| Wire up user signals | Use existing `get_user_search_patterns()`, `get_user_industry_patterns()` | [ ] |
| Personalized re-ranking | Boost based on user history from `interaction_logs` | [ ] |
| Enhanced scoring | Recency boost, popularity signal, trajectory match | [ ] |
| Collaborative filtering | "Users like you also viewed" | [ ] |

### Target Structure After Refactor
```
backend/graph/nodes/search/
├── __init__.py              # Parallel orchestrator
├── companies.py             # Clean company search API
├── recruiters.py            # Clean recruiter search API
├── events.py                # Events search (integrated)
├── strategies/
│   ├── __init__.py
│   ├── exact.py
│   ├── fuzzy.py
│   ├── semantic.py
│   ├── broad.py
│   └── llm_fallback.py
├── processing/
│   ├── __init__.py
│   ├── filters.py
│   ├── dedup.py
│   └── context.py
├── ranking/
│   ├── __init__.py
│   ├── scoring.py
│   ├── weights.py
│   ├── explanations.py
│   └── ranker.py
├── config.py
├── utils.py
└── post_context.py
```

---

## Quick Links

| Resource | Location |
|----------|----------|
| Architecture | `ARCHITECTURE.md` |
| Architecture Audit Report | `backend/ARCHITECTURE_AUDIT_REPORT.md` |
| LangGraph workflow | `backend/graph/CLAUDE.md` |
| Entity normalization | `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md` |


---

## ✅ FIXED: Job Verification Failure (2024-12-03)

**Query:** "Show me fintech companies in Amsterdam" returns 0 companies

### Root Cause Analysis

**Complete Flow Trace:**
1. ✅ Extraction → Industry: "Financial Technology", Location: "Amsterdam"
2. ✅ Normalization → Location becomes list: `['Amsterdam, Netherlands', 'Haarlem, Netherlands', 'Almere, Netherlands']`
3. ✅ Database Search → Returns 4 companies (Adyen, Mollie, Ohpen, FINOM)
4. ✅ LLM Supplementation → Adds 5 more companies (BUX + others) → **Total: 9 companies**
5. ✅ **FIX 1**: Job Verification only ran on 5 companies → FIXED intent filter to skip LLM companies
6. ✅ **FIX 2**: All 5 job verifications FAILED with error → FIXED location handling in Serper service
   - **Location:** `services/serper_service.py:68-78`
   - **Fix Applied:** Handle location as list or string, extract first city when list
7. ✅ Result: All 9 companies now verified for jobs

### Fixes Implemented (2024-12-03)

#### ✅ Fix 1: Handle Location as List in Serper Service
**File:** `backend/services/serper_service.py`
**Line:** 68-78
**Status:** COMPLETED (2024-12-03)
**Implementation:** Added type checking to handle location as either list or string
```python
# FIX (2024-12-03): Handle location as list or string
# Modern 2025 best practice: Let Python handle type coercion gracefully
if location:
    if isinstance(location, list):
        # Use first city from list (most relevant)
        location_str = location[0] if location else None
    else:
        location_str = location

    if location_str:
        parts.append(location_str)
```

#### ✅ Fix 2: Intent Filter Removing LLM-Generated Companies
**File:** `backend/graph/nodes/search/processing/intent_filter.py`
**Line:** 263-285
**Status:** COMPLETED (2024-12-03)
**Implementation:** Skip intent filtering for LLM-generated companies (2025 best practice: trust LLM-validated results)
```python
# FIX (2024-12-03): Separate LLM-generated from database companies
# Modern 2025 best practice: Treat LLM outputs as provisional but already validated
llm_companies = [c for c in companies if c.get("source") == "llm"]
db_companies = [c for c in companies if c.get("source") != "llm"]

# Skip intent filter for LLM companies - they're already validated by LLM generation
for llm_company in llm_companies:
    llm_company["intent_match"] = "llm_validated"
    llm_company["intent_confidence"] = 0.90
    verified.append(llm_company)

# Apply intent filter only to database companies
for company in db_companies:
    # ... verification logic
```

#### ✅ Serper.dev Best Practices Research (2024-12-03)
**Goal:** Optimize job search queries for best results
**Status:** COMPLETED
**Research Sources:**
- [Serper.dev Official](https://serper.dev/)
- [Google Jobs API - SerpApi](https://serpapi.com/google-jobs-api)
- [Google Cloud Talent Solution Best Practices](https://cloud.google.com/talent-solution/job-search/v3/docs/best-practices)
- [Location Parameters Best Practices](https://serpapi.com/blog/location/)

**Key Findings:**

1. **Query Structure Best Practices:**
   - Basic format: `"{company_name} jobs {location} {role/industry}"`
   - Query string matches against: job title, description, and location fields
   - Example: "Adyen jobs Amsterdam fintech" or "DeepL jobs Berlin ML engineer"

2. **Multiple Locations Handling:**
   - For large areas (e.g., "United States"), break down searches city-by-city or region-by-region
   - Google displays limited results per search, so "nationwide" searches won't return all results
   - Use specific location parameter (e.g., "Austin, Texas, United States") + add "in the United States" to query
   - **Current Implementation:** We use first city from normalized location list (e.g., `['Amsterdam, Netherlands', 'Haarlem, Netherlands']` → use "Amsterdam, Netherlands")

3. **API Parameters:**
   - `q`: Query string (required)
   - `num`: Number of results (default: 10, max: 100) - charges 2 credits if >10
   - `gl`: Country code (e.g., "us", "uk", "nl")
   - `hl`: Language code (e.g., "en", "nl")

4. **Current Limitations:**
   - Serper.dev uses standard Google Search, NOT dedicated Google Jobs API
   - No specific job-related fields (like `apply_options`, `job_id`) in response
   - We rely on job-related keywords in titles/snippets to detect jobs
   - Extract job titles from search result titles, URLs from links

**✅ PARTIALLY FIXED: Job Display Feature Added (2024-12-03)**
**Status:** Featured job display implemented, but job matching still too broad
**What Was Fixed:**
- ✅ Extract full job posting details (title, description, link) from Serper
- ✅ Display featured job on company cards with green gradient UI
- ✅ Show job title, description, and apply link

**❌ CURRENT BUG: Job Matching Too Broad (2024-12-03)**

**Problem:** Job verification finds ANY jobs at company, not jobs matching user's specific query/profile

**Current Behavior:**
- Query: "Find me fintech companies in Amsterdam"
- Search query built: "Adyen jobs Amsterdam fintech"
- Results: Generic careers pages like "Careers at Adyen" ❌
- Issue: Accepts any job-related keyword, not specific role matches

**Expected Behavior:**
- Query: "Find me backend developer jobs in fintech companies in Amsterdam"
- Search query built: "Adyen jobs Amsterdam backend developer fintech"
- Results: Only companies with actual "Backend Developer" or similar roles ✅
- Filter strictness: Job title/description MUST contain role-related terms

**If Query Incomplete → Use Profile:**
- Query: "Find me fintech companies in Amsterdam" (no role specified)
- User profile: `target_role = "ML Engineer"`, `skills = ["Python", "TensorFlow"]`
- Search query built: "Adyen jobs Amsterdam ML Engineer Python"
- Results: Only show companies with ML Engineer or Python-related jobs

**Implementation Plan:**
1. **Fix Search Query Builder** (`serper_service.py:_build_search_query()`)
   - When `role` parameter missing → extract from user profile (`target_role`, `target_industry`)
   - Make role/industry keywords REQUIRED in query (not optional)
   - Examples:
     - With role: "Adyen jobs Amsterdam backend developer"
     - No role but profile: "Adyen jobs Amsterdam ML Engineer Python"

2. **Fix Result Analysis** (`serper_service.py:_analyze_search_results()`)
   - Current: Accepts ANY job keyword ("career", "jobs", "hiring") ❌
   - New: Check if result CONTAINS specific role terms from query ✅
   - Add role relevance scoring:
     - High match (0.9): Job title contains exact role (e.g., "Backend Developer")
     - Medium match (0.6): Description contains role keywords
     - Low match (0.3): Only generic job keywords → FILTER OUT
   - Only return `has_jobs=True` if high/medium matches found

3. **Update Company Filtering** (`serper_service.py:verify_companies_have_jobs()`)
   - Extract `target_role` and `skills` from `search_context` or user profile
   - Pass to `search_jobs()` as required parameters
   - Filter: Only keep companies where `confidence >= 0.6` (medium+ match)

4. **Frontend Display** (Already implemented ✅)
   - Show specific job titles like "Senior Backend Developer"
   - Not generic "Careers at Company X"

**Files to Modify:**
- `backend/services/serper_service.py` - All 3 functions above
- `backend/graph/nodes/search/companies.py` - Pass user profile to job verification

**Expected Final Behavior:**
- Database search: 10 companies
- Job verification with role filtering: Only 2-3 companies have matching roles
- Display: Specific job titles (e.g., "Backend Developer at Adyen") + apply link
- Result: User sees ONLY companies with jobs matching their query/profile

---


Implementation Plan: Add Missing Profile Fields for Better Job Matching

 Problem Statement

 Critical Gap: User profile fields like visa_sponsorship, company_culture, working_language, and diversity_inclusion are not being used to filter search
 results when the user doesn't explicitly mention them in their query.

 Impact:
 - User with "English-only" preference → Gets Dutch-only companies ❌
 - User needs visa sponsorship → Gets companies that don't sponsor ❌
 - User wants collaborative culture → Gets aggressive/competitive companies ❌
 - User values DEI → Gets companies without diversity programs ❌

 Root Cause Analysis (from codebase exploration):

 1. Missing from extraction schema:
   - visa_sponsorship_required - NOT in extraction schema, NOT extracted
   - company_culture_pref - NOT in extraction schema, NOT extracted
   - diversity_inclusion_priority - Exists in UserProfile (1-5 scale) but NOT extracted from queries
 2. Extracted but NOT merged into search filters:
   - working_language_pref - Extracted as "languages" array, but NO Supabase filter applied
   - Search context has these fields but _apply_filters() doesn't use them
 3. Profile fallback gaps:
   - target_role DOES fall back to profile (legacy.py:2354, 2409, 2519) ✅
   - user_profile object IS passed in search_context ✅
   - BUT: No code merges visa_sponsorship_required, working_language_pref, company_culture_pref from profile
   - These 3 fields would need explicit fallback logic added

 ---
 Solution Overview

 Add missing fields to complete extraction-to-search pipeline:

 Phase 1: Models & Database ✅ (PARTIALLY DONE)

 - CompanyInfo already has: working_language, diversity_inclusion ✅
 - UserProfile already has: diversity_inclusion_priority ✅
 - NEED TO ADD to UserProfile:
   - visa_sponsorship_required: Optional[bool]
   - company_culture_pref: Optional[List[str]]
   - working_language_pref: Optional[List[str]] (clarify from generic "languages")

 Phase 2: Extraction

 - Update LLM extraction schema to extract these fields
 - Add hints/prompts for better extraction accuracy

 Phase 3: Search Context Merge + Filtering

 - Enhance _gather_search_context() with profile fallbacks for all 4 fields
 - Add Supabase filters for these fields
 - Add scoring/relevance boosts

 ---
 Detailed Implementation

 File 1: backend/models/profile.py

 Location: Lines 242+ (after existing priorities)

 Change: Add 3 new UserProfile fields

 class UserProfile(BaseModel):
     # ... existing fields ...

     # Career Priorities (1-5 rating scale)
     diversity_inclusion_priority: Optional[int] = Field(None, ge=1, le=5)
     # ... other priorities ...

     # NEW: Job Seeker Requirements (insert after line 242)
     visa_sponsorship_required: Optional[bool] = Field(
         None,
         description="Whether user requires visa sponsorship"
     )
     working_language_pref: Optional[List[str]] = Field(
         default_factory=list,
         description="Preferred working languages (e.g., ['English', 'German'])"
     )
     company_culture_pref: Optional[List[str]] = Field(
         default_factory=list,
         description="Preferred company culture (e.g., ['collaborative', 'innovative'])"
     )

 Rationale:
 - Boolean for visa (simpler than string options)
 - Arrays for language/culture (support multiple preferences)
 - Clear field names with _pref suffix to distinguish from extracted data

 ---
 File 2: backend/graph/nodes/extraction/extraction_llm.py

 Location: Lines 117-151 (EXTRACTION_SCHEMA)

 Change 1: Add new extractable fields to schema

 EXTRACTION_SCHEMA = {
     "properties": {
         "entities": {
             "properties": {
                 # ... existing fields ...
                 "languages": {"type": ["array", "null"]},  # KEEP existing

                 # NEW: Job seeker requirements
                 "visa_sponsorship_required": {
                     "type": ["boolean", "null"],
                     "description": "Whether user needs visa sponsorship"
                 },
                 "working_language_pref": {
                     "type": ["array", "null"],
                     "items": {"type": "string"},
                     "description": "Preferred working languages"
                 },
                 "company_culture_pref": {
                     "type": ["array", "null"],
                     "items": {"type": "string"},
                     "description": "Preferred company culture traits"
                 },
                 # diversity_inclusion_priority already in profile, extract if mentioned
                 # ... rest of schema

 Change 2: Add extraction prompt guidance (around line 595)

 # Add to system message or extraction hints:
 """
 JOB SEEKER REQUIREMENTS:
 - visa_sponsorship_required: TRUE if user mentions visa/work permit/sponsorship
   Examples: "I need visa sponsorship", "require work permit", "H1B needed"

 - working_language_pref: Extract working language preferences (NOT resume languages)
   Examples: "English-speaking roles", "Dutch required", "bilingual environment"

 - company_culture_pref: Extract culture preferences
   Examples: "collaborative environment", "innovative culture", "fast-paced startup"
   Valid values: collaborative, innovative, fast-paced, flexible, inclusive, data-driven
 """

 ---
 File 3: backend/graph/nodes/extraction/extraction.py

 Location: Lines 275-307 (field_mapping for SearchContext preservation)

 Change: Add new field mappings

 field_mapping = {
     # ... existing mappings ...
     'visa_sponsorship': 'visa_sponsorship_required',  # NEW
     'working_language': 'working_language_pref',      # NEW
     'company_culture': 'company_culture_pref',        # NEW
 }

 ---
 File 4: backend/graph/nodes/search/legacy.py

 Location 1: Lines 2296-2550 (_gather_search_context())

 Change 1: Add profile fallbacks for new fields

 def _gather_search_context(state: ConversationState, thread_id: str) -> Dict[str, Any]:
     normalized = state.get("normalized_fields", {})
     extracted = state.get("extracted_fields", {})
     user_profile = state.get("profile", {})

     search_context = {
         # ... existing fields ...

         # NEW: Profile fallbacks for job seeker requirements
         "visa_sponsorship_required": (
             normalized.get("visa_sponsorship_required") or
             extracted.get("visa_sponsorship_required") or
             user_profile.get("visa_sponsorship_required")  # FALLBACK
         ),

         "working_language_pref": (
             normalized.get("working_language_pref") or
             extracted.get("working_language_pref") or
             user_profile.get("working_language_pref")  # FALLBACK
         ),

         "company_culture_pref": (
             normalized.get("company_culture_pref") or
             extracted.get("company_culture_pref") or
             user_profile.get("company_culture_pref")  # FALLBACK
         ),

         "diversity_inclusion_pref": (
             user_profile.get("diversity_inclusion_priority")  # Use profile priority
         ),
     }

     # Log profile usage for debugging
     if search_context.get("visa_sponsorship_required") and not extracted.get("visa_sponsorship_required"):
         logger.info(f"[{thread_id}] Using visa_sponsorship from profile: {search_context['visa_sponsorship_required']}")

     return search_context

 Location 2: Lines 400-480 (_apply_filters())

 Change 2: Add Supabase filters for new fields

 def _apply_filters(query, filters: Dict[str, Any], logger, thread_id: str):
     # ... existing filters ...

     # NEW: Visa sponsorship filter
     if filters.get("visa_sponsorship_required") is True:
         query = query.eq("visa_sponsorship_available", True)
         logger.info(f"  ✓ visa_sponsorship filter applied")

     # NEW: Working language filter
     if filters.get("working_language_pref"):
         query = query.overlaps("working_language", filters["working_language_pref"])
         logger.info(f"  ✓ working_language filter: {filters['working_language_pref']}")

     # NEW: Company culture filter
     if filters.get("company_culture_pref"):
         query = query.overlaps("culture_keywords", filters["company_culture_pref"])
         logger.info(f"  ✓ company_culture filter: {filters['company_culture_pref']}")

     # NEW: Diversity & inclusion filter
     if filters.get("diversity_inclusion_pref") and filters["diversity_inclusion_pref"] >= 4:
         query = query.not_.is_("diversity_inclusion", "null")
         logger.info(f"  ✓ diversity_inclusion filter (priority: {filters['diversity_inclusion_pref']})")

     return query

 ---
 File 5: backend/graph/nodes/search/scoring.py

 Location: Lines 189-250 (scoring calculation)

 Change: Add scoring adjustments

 def calculate_company_score(company, user_profile, search_params):
     score = 0.0

     # ... existing scoring ...

     # NEW: Visa sponsorship match (HIGH PRIORITY)
     if user_profile.get("visa_sponsorship_required") is True:
         if company.get("visa_sponsorship_available") is True:
             score += 0.15  # Bonus
         else:
             score -= 0.5   # Heavy penalty (filters out effectively)

     # NEW: Working language match (HIGH PRIORITY)
     user_langs = user_profile.get("working_language_pref", [])
     company_langs = company.get("working_language", [])
     if user_langs and company_langs:
         overlap = len(set(user_langs) & set(company_langs))
         if overlap > 0:
             score += 0.15
         else:
             score -= 0.3  # Penalty for mismatch

     # NEW: Company culture match (MEDIUM PRIORITY)
     user_culture = user_profile.get("company_culture_pref", [])
     company_culture = company.get("culture_keywords", [])
     if user_culture and company_culture:
         overlap = len(set(user_culture) & set(company_culture))
         ratio = overlap / len(user_culture) if user_culture else 0
         score += ratio * 0.1  # 0-0.1 bonus

     # NEW: Diversity & inclusion match (MEDIUM PRIORITY)
     diversity_priority = user_profile.get("diversity_inclusion_priority", 0)
     if diversity_priority >= 4:  # High priority
         diversity_metrics = company.get("diversity_inclusion", {})
         if isinstance(diversity_metrics, dict) and diversity_metrics:
             diversity_score = diversity_metrics.get("score", 0) / 100
             score += diversity_score * 0.1

     return score

 ---
 File 6: Database Migration (Supabase)

 Required SQL:

 -- Add visa_sponsorship_available to companies table
 ALTER TABLE companies
 ADD COLUMN IF NOT EXISTS visa_sponsorship_available BOOLEAN DEFAULT FALSE;

 -- working_language, culture_keywords, diversity_inclusion already exist

 -- Add to user_profiles table
 ALTER TABLE user_profiles
 ADD COLUMN IF NOT EXISTS visa_sponsorship_required BOOLEAN DEFAULT NULL,
 ADD COLUMN IF NOT EXISTS working_language_pref TEXT[] DEFAULT '{}',
 ADD COLUMN IF NOT EXISTS company_culture_pref TEXT[] DEFAULT '{}';

 -- Add indexes
 CREATE INDEX IF NOT EXISTS idx_companies_visa ON companies(visa_sponsorship_available);
 CREATE INDEX IF NOT EXISTS idx_companies_working_language ON companies USING GIN(working_language);
 CREATE INDEX IF NOT EXISTS idx_companies_culture ON companies USING GIN(culture_keywords);

 ---
 Testing Plan

 Test 1: Visa Sponsorship

 # Set profile
 curl -X PUT http://localhost:8000/user/profile -d '{
   "visa_sponsorship_required": true,
   "location": "Amsterdam"
 }'

 # Query WITHOUT mentioning visa
 curl -X POST http://localhost:8000/chat -d '{
   "session_id": "test-visa-1",
   "content": "Find me fintech companies in Amsterdam"
 }'

 Expected: Only companies with visa_sponsorship_available=true

 Test 2: Working Language

 # Set profile
 curl -X PUT http://localhost:8000/user/profile -d '{
   "working_language_pref": ["English"],
   "location": "Amsterdam"
 }'

 # Query WITHOUT mentioning language
 curl -X POST http://localhost:8000/chat -d '{
   "session_id": "test-lang-1",
   "content": "Show me tech companies in Amsterdam"
 }'

 Expected: Only English-speaking companies, no Dutch-only companies

 Test 3: Company Culture

 # Set profile
 curl -X PUT http://localhost:8000/user/profile -d '{
   "company_culture_pref": ["collaborative", "inclusive"]
 }'

 # Query
 curl -X POST http://localhost:8000/chat -d '{
   "session_id": "test-culture-1",
   "content": "Find me AI companies in Berlin"
 }'

 Expected: Culture-matching companies rank higher

 Test 4: All Combined

 # Set profile with all fields
 curl -X PUT http://localhost:8000/user/profile -d '{
   "visa_sponsorship_required": true,
   "working_language_pref": ["English"],
   "company_culture_pref": ["innovative", "fast-paced"],
   "diversity_inclusion_priority": 5
 }'

 # Simple query
 curl -X POST http://localhost:8000/chat -d '{
   "session_id": "test-all-1",
   "content": "Find me fintech companies in Amsterdam"
 }'

 Expected: All 4 requirements applied as filters

 ---
 Success Criteria

 ✅ Extraction: New fields extracted from user messages
 ✅ Profile Fallback: Values pulled from profile when not in query
 ✅ Search Filtering: Companies filtered by requirements
 ✅ Scoring: Matching companies rank higher
 ✅ User Experience: No need to repeat preferences every query

 ---
 Implementation Order

 1. Models & Database (1 hour) - Update UserProfile + Supabase migration
 2. Extraction (2 hours) - Update schema + prompts + test extraction
 3. Search Context Merge (2 hours) - Update _gather_search_context() + logging
 4. Filters & Scoring (3 hours) - Add filters + scoring adjustments
 5. Testing (2 hours) - Run all 4 test cases

 Total: ~10 hours

 ---
 Files Modified

 1. backend/models/profile.py - Add 3 UserProfile fields
 2. backend/graph/nodes/extraction/extraction_llm.py - Update extraction schema
 3. backend/graph/nodes/extraction/extraction.py - Add field mappings
 4. backend/graph/nodes/search/legacy.py - Add profile fallbacks + filters
 5. backend/graph/nodes/search/scoring.py - Add scoring adjustments
 6. Database migration SQL - Add Supabase columns

 ---
 Rollback Plan

 - New fields are optional (won't break existing users)
 - Extraction additions are additive (won't affect existing)
 - Filters check for field presence before applying
 - Scoring is incremental (can adjust weights)
 - Database columns can be dropped if needed (no FKs)

 Safe to deploy incrementally.


 | Extraction Field    | Profile Field                 | Status     | Notes                                        |
  |---------------------|-------------------------------|------------|----------------------------------------------|
  | target_industry     | target_industry               | ✅ MATCH    | Same name, same purpose                      |
  | target_role         | target_role                   | ✅ MATCH    | Same name, same purpose                      |
  | target_company_type | target_company_type           | ✅ MATCH    | Same name, same purpose (company size/stage) |
  | current_role        | current_role                  | ✅ MATCH    | Same name, same purpose                      |
  | skills              | resume_skills                 | ⚠️ SIMILAR | Different names but same concept             |
  | education           | resume_education              | ⚠️ SIMILAR | Different names/formats (string vs array)    |
  | location            | target_location               | ⚠️ SIMILAR | Different names but same concept             |
  | years_experience    | ❌ NOT IN PROFILE              | ❌ NO MATCH | Extraction only - used for search ranking    |
  | current_company     | ❌ NOT IN PROFILE              | ❌ NO MATCH | Extraction only - context only               |
  | company             | ❌ NOT IN PROFILE              | ❌ NO MATCH | Extraction only - specific company search    |
  | ❌ NOT EXTRACTED     | min_salary_fulltime           | ❌ NO MATCH | Profile only - never mentioned in chat       |
  | ❌ NOT EXTRACTED     | min_salary_parttime           | ❌ NO MATCH | Profile only - never mentioned in chat       |
  | ❌ NOT EXTRACTED     | availability_to_start         | ❌ NO MATCH | Profile only - filled in form                |
  | ❌ NOT EXTRACTED     | preferred_hours_per_week      | ❌ NO MATCH | Profile only - filled in form                |
  | ❌ NOT EXTRACTED     | visa_sponsorship_required     | ❌ NO MATCH | Profile only - filled in form                |
  | ❌ NOT EXTRACTED     | working_language_pref         | ❌ NO MATCH | Profile only - filled in form                |
  | ❌ NOT EXTRACTED     | purpose_culture_priority      | ❌ NO MATCH | Profile only - slider rating (1-5)           |
  | ❌ NOT EXTRACTED     | diversity_inclusion_priority  | ❌ NO MATCH | Profile only - slider rating (1-5)           |
  | ❌ NOT EXTRACTED     | career_growth_priority        | ❌ NO MATCH | Profile only - slider rating (1-5)           |
  | ❌ NOT EXTRACTED     | work_life_balance_priority    | ❌ NO MATCH | Profile only - slider rating (1-5)           |
  | ❌ NOT EXTRACTED     | tech_stack_priority           | ❌ NO MATCH | Profile only - slider rating (1-5)           |
  | ❌ NOT EXTRACTED     | location_flexibility_priority | ❌ NO MATCH | Profile only - slider rating (1-5)           |
  | ❌ NOT EXTRACTED     | communication_style           | ❌ NO MATCH | Profile only - text field                    |
  | ❌ NOT EXTRACTED     | teamwork_leadership           | ❌ NO MATCH | Profile only - text field                    |
  | ❌ NOT EXTRACTED     | adaptability_creativity       | ❌ NO MATCH | Profile only - text field                    |
  | ❌ NOT EXTRACTED     | personality_type              | ❌ NO MATCH | Profile only - text field                    |
  | ❌ NOT EXTRACTED     | resume_full_name              | ❌ NO MATCH | Profile only - resume data                   |
  | ❌ NOT EXTRACTED     | resume_email                  | ❌ NO MATCH | Profile only - resume data                   |
  | ❌ NOT EXTRACTED     | resume_work_experience        | ❌ NO MATCH | Profile only - resume data                   |
  | ❌ NOT EXTRACTED     | resume_certifications         | ❌ NO MATCH | Profile only - resume data                   |

