# Engineering TODO

> **Last Updated:** 2025-12-01

---

## ✅ COMPLETED: Backend Architecture Refactor P0+P1 (2025-12-01)

**Goal:** Make the architecture so tight that it never needs fundamental changes.

### P0 - Critical (Foundation) ✅ ALL COMPLETE

| Task | Description | Status | Files Changed |
|------|-------------|--------|---------------|
| **P0-1** | Thread-safe singleton initialization | ✅ Done | `memory.py`, `store.py` |
| **P0-2** | Turn classification as single source of truth | ✅ Done | `turn_utils.py`, `context_memory.py` |
| **P0-3** | Field mappings for search context | ✅ Done | `turn_utils.py` |

### P1 - High Value ✅ ALL COMPLETE

| Task | Description | Status | Files Changed |
|------|-------------|--------|---------------|
| **P1-1** | Strict state validation in workflow | ✅ Done | `workflow_refactored.py` |
| **P1-2** | Remove CircularBuffer (non-serializable) | ✅ Done | `state.py` |
| **P1-3** | Batch fuzzy queries (N+1 → 1) | ✅ Done | `strategies/fuzzy.py` |
| **P1-4** | Pass raw_user_term to LLM search | ✅ Done | `legacy.py` (already implemented) |

### Test Results

- **Unit Tests**: 74/74 passed ✅
- **Core E2E Tests**: 4/4 functional behavior validated ✅
  - Refinement context merging: Working
  - Reference filtering: Working
  - Positional reference: Working
  - Clarification handling: Working

### Architectural Improvements Achieved

1. **Clean separation**: Extraction → raw terms, Normalization → canonical forms
2. **Single source of truth**: `turn_type` from extraction drives all context decisions
3. **Thread safety**: Proper double-check locking pattern for async singletons
4. **Performance**: N+1 queries eliminated in fuzzy search
5. **State integrity**: Strict validation catches undeclared fields before data loss

### Known Issues (Pre-existing, Not Blocking)

1. **Location as list bug**: When location expands (e.g., "Europe" → multiple cities), downstream code expects string but gets list. Causes `'list' object has no attribute 'lower'` error.

2. **Serialization warnings**: 6-8 fields have serialization issues in `extraction_metadata.turn_classification.signals.state_diff`. These are structural state tracking fields.

---

## ✅ COMPLETED: Ontology Specificity Preservation - Intent-Aware Search (2025-11-30)

**Commits:**
- `9be3205` - Quick fix for routing + TODO.md documentation
- `bfd90b4` - Phase 1: Intent-aware prompts in llm_fallback.py
- `e8c2cfc` - Phases 2-4: Post-retrieval filtering, tests, telemetry

**Problem Solved:** "Find semiconductor companies" returned Dell, Lenovo, Cisco instead of TSMC, Intel, AMD.

**What Was Before (The Bug):**
- User typed: "semiconductor"
- Ontology mapped to: "Computer & Electronic Product Manufacturing" (parent category)
- Grounded search prompt used canonical form: "Find 10 companies for: Computer & Electronic Product Manufacturing"
- Result: Dell, Lenovo, Cisco (correct for parent category, WRONG for user intent)

**What Is Now (The Fix - ChatGPT/Claude-Inspired):**
- Phase 1: Intent-aware prompts distinguish PRODUCERS from USERS of a technology
- Phase 2: Post-retrieval verification filter (`intent_filter.py`) removes companies that USE vs PRODUCE
- Phase 3: 23 automated tests for concept accuracy regression prevention
- Phase 4: Telemetry logging tracks concept drift with severity-based alerting

**Files Created:**
- `backend/graph/nodes/search/processing/intent_filter.py` - Post-retrieval verification
- `backend/tests/integration/test_concept_accuracy.py` - 23 regression tests

**Files Modified:**
- `backend/graph/nodes/search/strategies/llm_fallback.py` - Intent-aware prompt builder
- `backend/graph/nodes/search/legacy.py` - Integration of raw_user_term and filter_by_intent
- `backend/graph/nodes/search/processing/__init__.py` - Export new functions
- `backend/core/metrics.py` - Added `track_concept_accuracy()` telemetry

**Test Results:**
- Before: Dell, Lenovo, Cisco
- After: Intel, NVIDIA, Qualcomm, Broadcom, Micron, Texas Instruments
- All 23 concept accuracy tests pass

**Detailed Documentation:** See "Ontology Specificity Preservation" section below (preserved for reference).

---

## FIXED: Industry-Only Search Routing (2025-11-30)

**Issue Found:** Queries like "Find semiconductor companies" (industry only, no location) were incorrectly routing to clarification asking "What industry are you interested in?" even though an industry WAS specified.

**Root Cause:** The `_validate_decision()` function in `hybrid_routing.py` was checking `extracted_fields["target_industry"]`, but the LLM extraction was NOT extracting the industry from simple queries. When no extracted fields were found, routing forced clarification.

**Fixes Applied:**
1. **hybrid_routing.py** (lines 650-663): Added fallback keyword detection in `_validate_decision()` that checks the raw message for industry keywords before forcing clarification. This allows searches to proceed when obvious industry terms are present in the query.

2. **extraction.py**: Fixed `validate_extraction()` function's ontology synonym validation. The `get_synonyms_for_term()` call was failing silently, causing industry terms like "semiconductor" to not be recognized during extraction. Fixed the synonym lookup to properly check the ontology cache.

**Test Results (after fix):**
| Query | Companies | Recruiters | Status |
|-------|-----------|------------|--------|
| "Find semiconductor companies" | 6 | 5 | ✅ Works |
| "Show me semiconductor companies in Netherlands" | 6 | 1 | ✅ Works |
| "Find AI companies" | - | - | ✅ Works |
| "Show me fintech companies" | - | - | ✅ Works |

**Files Changed:**
- `backend/graph/nodes/hybrid_routing.py` - Fallback keyword detection in routing validation
- `backend/graph/nodes/extraction.py` - Fixed ontology synonym validation in `validate_extraction()`

**Lesson Learned:** When industry-only queries route to clarification, check both LLM extraction AND routing validation logic.

---

## ✅ COMPLETED: Work-Arrangement Filter Fix (2025-12-01)

**Problem:** "Show me fintech companies" → "only remote ones" would lose fintech context.

**Root Cause:** LLM extracts "remote" as `{location: 'remote'}` instead of `{remote: True}`. Since `location` is a CORE_FIELD, this incorrectly triggered `new_search` instead of `refinement`.

**Solution:** Added work-arrangement detection in `turn_utils.py`:
1. Added `WORK_ARRANGEMENT_VALUES` set: `{"remote", "hybrid", "on-site", "onsite", "wfh", "work from home"}`
2. Modified `compute_search_field_diff()` to detect when location is set to a work-arrangement value
3. Added `location_is_work_arrangement` flag to state_diff output
4. Modified Signal C in `classify_turn_structural()` to return `refinement` for work-arrangement cases

**Files Changed:**
- `backend/graph/nodes/turn_utils.py` - Core fix
- `backend/tests/conftest.py` - Test infrastructure
- `backend/tests/helpers/conversation_runner.py` - Test harness
- `backend/pytest.ini` - Test configuration

**Test Results:**
- Turn 1: `new_search` ✓
- Turn 2: `refinement (additive) - +{'work_arrangement'}` ✓
- `preserve_context: True` ✓
- Industry preserved: `Financial Technology` ✓

---

## ✅ COMPLETED: Multi-Turn Context Handling Refactor (2025-11-30)

**Problem:** Context was being lost between turns. "Show me fintech companies" followed by "which ones are in Amsterdam?" would lose the fintech context.

**Root Cause:** Turn classification logic was duplicated between `extraction.py` and `context_memory.py`, leading to inconsistent decisions about when to preserve vs replace context.

**Solution:** Created centralized `turn_utils.py` as SINGLE SOURCE OF TRUTH for turn classification.

**Files Created:**
- `backend/graph/nodes/turn_utils.py` - Centralized turn classification

**Files Modified:**
- `backend/graph/nodes/extraction.py` - Now calls `classify_turn_structural()` and writes to `extraction_metadata`
- `backend/graph/nodes/context_memory.py` - Now READS `turn_classification` instead of duplicating logic

**Pattern Groups Added:**
| Group | Count | Examples |
|-------|-------|----------|
| `REFERENCE_FILTER_PATTERNS` | 30+ | "which ones", "those in", "only the", " too", " also" |
| `SUBSET_FROM_PREVIOUS_PATTERNS` | 9 | "out of these", "from the list" |
| `EXCLUSION_PATTERNS` | 9 | "but not", "except for", "without" |
| `PREFERENCE_PATTERNS` | 9 | "sort by", "prioritize", "show the best" |
| `POSITIONAL_REFERENCE_PATTERNS` | 13 | "number 1", "#2", "the last one" |
| `CONTINUATION_PATTERNS` | 20+ | "show me more", "tell me about", "the second one" |

**Test Results:**
- 35/35 pattern detection tests pass
- Multi-turn context preserved correctly
- Clarification answer detection fixed

**Architecture Principle:** Extraction WRITES, Context Memory READS - no duplicate logic.

---

## Quick Wins (Low Hanging Fruit)

These can be fixed quickly with minimal effort:

| Task | Description | Effort | Impact |
|------|-------------|--------|--------|
| **Add grounded search timeout** | Wrap grounded search in try/except with 60s timeout to prevent server disconnects | 30min | High - fixes crashes |
| ~~**Fix pronoun reference in context_memory**~~ | ✅ DONE via turn_utils.py - context now preserved across turns | - | - |
| **Add missing industry data** | Add Logistics, Retail, Consulting companies to Supabase | 2h | Medium - more coverage |
| **Cache grounded search results** | Store grounded search results in Redis/memory for 24h | 2h | Medium - faster responses |

---

## Bugs Found in Testing (2025-11-29)

| Issue | Severity | Root Cause | Fix Location | Status |
|-------|----------|------------|--------------|--------|
| Server disconnects on some queries | Critical | Grounded search timeout/LLM parsing error | `search_companies.py` | Open |
| ~~"Show me companies in that sector" asks for clarification~~ | ~~High~~ | ~~Pronoun not resolved from previous turn~~ | ~~`context_memory.py`~~ | ✅ FIXED via turn_utils.py |
| Logistics, Retail, Consulting return 0 results | Medium | No data in companies table for these industries | Database enrichment | Open |
| Slow responses (27s avg, 53s max) | Medium | Grounded search LLM calls | Caching layer needed | Open |

---

## P0 - Critical Features

### ✅ COMPLETED: Ontology Specificity Preservation (2025-11-30)

> **Status:** COMPLETED - See "COMPLETED: Ontology Specificity Preservation" section at top of file.

### 🔴 [ARCHIVED REFERENCE] Ontology Specificity Preservation - Original Documentation (2025-11-30)

**Problem Discovered:** "Find semiconductor companies" returns Dell, Lenovo, Cisco (computer hardware) instead of TSMC, Intel, AMD (actual semiconductor manufacturers).

**Root Cause:** The ontology maps "semiconductor" → parent category "Computer & Electronic Product Manufacturing" which includes sibling concepts like computer hardware. The grounded search prompt uses the canonical form instead of the user's raw term.

**Evidence:**
- User types: "semiconductor"
- Ontology maps to: "Computer & Electronic Product Manufacturing"
- Grounded search prompt: "Find 10 real companies for: Computer & Electronic Product Manufacturing"
- Result: Dell, Lenovo, Cisco (correct for parent category, wrong for user intent)

**File:** `backend/graph/nodes/search/strategies/llm_fallback.py` (line 91)

#### Solution Architecture (ChatGPT/Claude-Inspired)

**Principle:** Don't just swap canonical for raw term. Use **intent-aware query understanding** like ChatGPT and Claude do.

**Key Insight:** ChatGPT/Claude don't blindly use raw terms OR canonical forms. They:
1. Understand the user's **intent** behind the query
2. **Reformulate** the search to be more precise
3. **Filter results** post-retrieval based on original intent
4. Distinguish between companies that **produce** vs **use** a technology

##### Phase 1: Intent-Aware Query Reformulation

**The Problem with Naive Approaches:**
- Raw term only: "chips" could mean Frito-Lay or Intel
- Canonical only: "Computer Manufacturing" includes Dell (wrong)
- Both are too broad or too narrow

**The Solution: Intent-Clarified Prompts**

| User Query | Naive Prompt (WRONG) | Intent-Aware Prompt (CORRECT) |
|------------|---------------------|------------------------------|
| "semiconductor companies" | "Find semiconductor companies" | "Find companies whose PRIMARY business is designing or manufacturing semiconductors/chips, NOT companies that merely use semiconductors in their products" |
| "AI companies" | "Find AI companies" | "Find companies whose PRIMARY business is artificial intelligence/machine learning, NOT traditional software companies that added AI features" |
| "fintech companies" | "Find fintech companies" | "Find companies whose PRIMARY business is financial technology, NOT traditional banks with mobile apps" |

**Implementation in `llm_fallback.py`:**

```python
# Current (WRONG):
prompt = f"Find {limit} real companies for: {industry}"

# Intent-Aware (CORRECT):
def build_intent_aware_prompt(raw_term: str, limit: int) -> str:
    """Build a prompt that distinguishes producers from users of a technology."""
    return f"""Find {limit} real companies whose PRIMARY BUSINESS is {raw_term}.

CRITICAL DISTINCTION:
- ✅ INCLUDE: Companies that PRODUCE/CREATE/MANUFACTURE {raw_term} as their core business
- ❌ EXCLUDE: Companies that merely USE/CONSUME {raw_term} in their products

Examples for "{raw_term}":
- If searching "semiconductor": Include TSMC, Intel, AMD (chip makers). Exclude Dell, Lenovo (chip users).
- If searching "AI": Include OpenAI, Anthropic, DeepMind (AI creators). Exclude Salesforce, Adobe (AI users).
- If searching "fintech": Include Stripe, Adyen (payment infra). Exclude Chase, Wells Fargo (traditional banks).

Return companies where {raw_term} is their IDENTITY, not just a feature they use."""
```

##### Phase 2: Three-Stage Search Pipeline

```
┌─────────────────────────────────────────────────────────────────────┐
│                    INTENT-AWARE SEARCH PIPELINE                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Stage 1: Query Understanding (NEW)                                  │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ Input: "Find semiconductor companies"                        │    │
│  │ Output: {                                                    │    │
│  │   "raw_term": "semiconductor",                               │    │
│  │   "intent": "find_producers",  // vs "find_users"            │    │
│  │   "business_type": "manufacturer",                           │    │
│  │   "exclusion_hints": ["computer hardware", "consumer tech"]  │    │
│  │ }                                                            │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                              ↓                                       │
│  Stage 2: Intent-Aware Retrieval                                     │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ • Database search with raw_term + synonyms                   │    │
│  │ • Grounded search with intent-clarified prompt               │    │
│  │ • Retrieve 50-100 candidates (over-fetch for filtering)      │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                              ↓                                       │
│  Stage 3: Intent-Based Filtering (NEW - Critical)                    │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │ For each candidate, ask LLM:                                 │    │
│  │ "Is {company}'s PRIMARY business {raw_term}, or do they      │    │
│  │  merely USE {raw_term}?"                                     │    │
│  │                                                              │    │
│  │ Filter out companies that are "users" not "producers"        │    │
│  │ Return top 10 verified matches                               │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

##### Phase 3: Post-Retrieval Verification

**File to create:** `backend/graph/nodes/search/processing/intent_filter.py`

```python
async def filter_by_intent(
    companies: List[Dict],
    raw_term: str,
    intent: str = "find_producers"
) -> List[Dict]:
    """
    Filter search results to match user's actual intent.

    This is what ChatGPT/Claude do - they verify results before showing.
    """
    verification_prompt = f"""
    For each company, determine if their PRIMARY business is {raw_term}.

    Company: {{company_name}}
    Description: {{company_description}}

    Question: Is {raw_term} this company's PRIMARY business, or do they merely USE it?

    Answer with:
    - "PRIMARY" if {raw_term} is their core identity (e.g., TSMC for semiconductors)
    - "USER" if they just use {raw_term} (e.g., Dell uses semiconductors but makes computers)
    - "UNCLEAR" if not enough information
    """

    verified = []
    for company in companies:
        result = await llm.ainvoke(verification_prompt.format(
            company_name=company["name"],
            company_description=company.get("description", "")
        ))
        if "PRIMARY" in result:
            company["intent_match"] = "primary"
            company["intent_confidence"] = 0.95
            verified.append(company)
        elif "UNCLEAR" in result:
            company["intent_match"] = "unclear"
            company["intent_confidence"] = 0.5
            verified.append(company)  # Include but rank lower

    return verified

##### Phase 4: Ontology-Aware Ranking

Add to `ranking/scoring.py`:

```python
def calculate_intent_match_score(company: Dict, raw_term: str) -> float:
    """
    Score based on how well company matches user's INTENT, not just keywords.

    Factors:
    1. Is raw_term in company name? (+0.3)
    2. Is raw_term their primary business? (+0.5 from intent_filter)
    3. Do they produce or consume the technology? (+0.2 for producers)
    """
    score = 0.0

    # Name match bonus
    if raw_term.lower() in company.get("name", "").lower():
        score += 0.3

    # Intent match from verification
    intent_match = company.get("intent_match", "unclear")
    if intent_match == "primary":
        score += 0.5
    elif intent_match == "unclear":
        score += 0.2
    # "user" gets no bonus

    # Producer vs consumer
    if company.get("business_type") == "manufacturer":
        score += 0.2

    return min(score, 1.0)
```

#### Automated Tests: Concept Mismatch Detection

**File to create:** `tests/integration/test_concept_accuracy.py`

```python
"""
Test that search results match user's SPECIFIC concept, not just parent category.
Catches the "Dell-for-semiconductor" class of bugs.
"""

CONCEPT_ACCURACY_TESTS = [
    {
        "query": "Find semiconductor companies",
        "expected_concepts": ["semiconductor", "chips", "wafer", "foundry", "fab"],
        "unexpected_concepts": ["computer hardware", "laptop", "desktop", "PC"],
        "expected_companies": ["TSMC", "Intel", "AMD", "NVIDIA", "Samsung Semiconductor"],
        "unexpected_companies": ["Dell", "Lenovo", "HP", "Cisco", "Apple"]
    },
    {
        "query": "Find fintech companies",
        "expected_concepts": ["payment", "banking", "financial technology"],
        "unexpected_concepts": ["traditional bank", "insurance"],
        "expected_companies": ["Stripe", "Adyen", "Revolut"],
        "unexpected_companies": ["ING", "ABN AMRO", "Deutsche Bank"]
    },
    {
        "query": "Find AI companies",
        "expected_concepts": ["artificial intelligence", "machine learning", "deep learning"],
        "unexpected_concepts": ["software consulting", "IT services"],
        "expected_companies": ["OpenAI", "Anthropic", "DeepMind"],
        "unexpected_companies": ["Accenture", "Infosys", "TCS"]
    }
]

async def test_concept_distribution_in_top_k(query: str, test_case: dict):
    """
    For each search query, verify that top-k results match user's specific concept.

    Success criteria:
    - >70% of results contain expected_concepts in description/industry
    - <20% of results contain unexpected_concepts
    - At least 2 expected_companies appear (if in our database)
    - 0 unexpected_companies appear
    """
    results = await search(query)

    expected_matches = count_concept_matches(results, test_case["expected_concepts"])
    unexpected_matches = count_concept_matches(results, test_case["unexpected_concepts"])

    assert expected_matches / len(results) > 0.7, f"Only {expected_matches}/{len(results)} match expected concepts"
    assert unexpected_matches / len(results) < 0.2, f"Too many unexpected matches: {unexpected_matches}/{len(results)}"
```

#### Telemetry: Concept Drift Detection

**File to modify:** `backend/graph/nodes/search/strategies/llm_fallback.py`

Add logging for production monitoring:

```python
# Log for concept drift detection
logger.info(json.dumps({
    "event": "grounded_search_telemetry",
    "thread_id": thread_id,
    "user_term": raw_term,
    "canonical_form": industry,
    "ontology_path": ontology_path,
    "results_count": len(companies),
    "result_industries": [c.get("industry") for c in companies[:5]],
    "concept_match_rate": calculate_concept_match_rate(companies, raw_term),
    "timestamp": datetime.now().isoformat()
}))
```

**Alerting rules:**
- Alert if `concept_match_rate < 0.5` for any query
- Alert if `user_term != canonical_form` AND `concept_match_rate < 0.7`
- Weekly report: Top 10 queries with lowest concept match rates

#### Implementation Priority (Revised) - STATUS UPDATE 2025-11-30

| Phase | Task | Effort | Impact | Status |
|-------|------|--------|--------|--------|
| 1 | **Intent-aware prompt** in `llm_fallback.py` | 2h | High - immediate fix for Dell/Lenovo issue | ✅ DONE |
| 2 | **Post-retrieval verification** (`intent_filter.py`) | 4h | High - catches false positives like ChatGPT/Claude | ✅ DONE |
| 3 | Add concept accuracy tests | 3h | High - prevents regression | ✅ DONE (23 tests) |
| 4 | Add telemetry logging | 2h | Medium - production monitoring | ✅ DONE |
| 5 | Intent-match scoring in ranking | 3h | Medium - ranking improvement | 🔲 FUTURE |
| 6 | Query understanding stage (optional) | 6h | Low - prompt engineering handles most cases | 🔲 FUTURE |

**Quick Win (Phase 1):** Just updating the grounded search prompt to include "PRIMARY business" and producer/user distinction will fix 80% of cases. ✅ IMPLEMENTED

#### References

- [LangChain Semantic Search Blog](https://blog.langchain.com/semantic-search-for-langgraph-memory/) - 40-60% improvement with semantic search
- [Wikipedia: Faceted Search](https://en.wikipedia.org/wiki/Faceted_search) - Never collapse specific to general
- [Algolia: Query Expansion](https://www.algolia.com/blog/ai/query-expansion-best-practices/) - Weighted synonym expansion

---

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
| Retrieval quality grading | Add LLM step to grade search result relevance | 4h |
| Web search fallback | When local search fails, fall back to web search | 4h |
| Events search (real-time) | Use SERP + Grounded Search for career events | 4h |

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

## Completed Work (Reference)

- ✅ Architecture refactor Phases 1-5
- ✅ Fix ontology synonyms flow
- ✅ Break up search.py into modular files
- ✅ Message summarization
- ✅ LangGraph Store for long-term memory
- ✅ Memory types (semantic/episodic/procedural)
- ✅ Fix fragile List/Dict access patterns
- ✅ Recruiters MVP (working in chat)
- ✅ Comprehensive system testing (2025-11-29)
- ✅ Consolidated search modules into `graph/nodes/search/` directory (2025-11-30)
- ✅ Created parallel search orchestrator (companies + recruiters)
- ✅ Researched recommendation system best practices
- ✅ **Intent-Aware Search Implementation (2025-11-30)** - ChatGPT/Claude-inspired
  - Intent-aware prompts in `llm_fallback.py`
  - Post-retrieval verification (`intent_filter.py`)
  - 23 concept accuracy regression tests
  - Telemetry logging for concept drift detection

---

## ✅ COMPLETED: Search Architecture Refactor - Milestone 1 (2025-11-30)

**Commit:** `93f0350` - "refactor: modularize search into strategies/processing/ranking (Milestone 1)"

**Goal:** Modularize `legacy.py` (3401 lines) into clean, testable modules. Then add recommendation enhancements.

### MILESTONE 1: Legacy Refactor + Cleanup ✅ COMPLETED

#### 1.1 Extract Search Strategies ✅
| Step | File | Functions | Status |
|------|------|-----------|--------|
| 1 | `strategies/__init__.py` | Directory setup | ✅ |
| 2 | `strategies/exact.py` | `supabase_exact_match` | ✅ |
| 3 | `strategies/fuzzy.py` | `supabase_fuzzy_match` | ✅ |
| 4 | `strategies/semantic.py` | `supabase_semantic_search` | ✅ |
| 5 | `strategies/broad.py` | `supabase_broad_search` | ✅ |
| 6 | `strategies/llm_fallback.py` | `llm_generate_companies` | ✅ |

#### 1.2 Extract Processing Modules ✅
| Step | File | Functions | Status |
|------|------|-----------|--------|
| 7 | `processing/__init__.py` | Directory setup | ✅ |
| 8 | `strategies/filters.py` | `apply_location_filter`, `apply_enriched_filters` | ✅ |
| 9 | `processing/dedup.py` | `deduplicate_companies`, `normalize_company_name`, `apply_exclusions` | ✅ |
| 10 | `strategies/helpers.py` | `get_industry_variations`, `generate_semantic_keywords` | ✅ |

#### 1.3 Extract Ranking Module ✅
| Step | File | Functions | Status |
|------|------|-----------|--------|
| 11 | `ranking/__init__.py` | Re-exports from scoring.py | ✅ |
| 12-15 | `scoring.py` (existing) | All scoring/ranking functions already extracted | ✅ |

#### 1.4 Cleanup ✅
| Step | Task | Status |
|------|------|--------|
| 16 | Remove `recruiters_legacy.py` (duplicate) | ✅ |
| 17 | Integrate `events.py` into orchestrator | Deferred - events.py exists as separate module |
| 18 | Delete `search_original_backup.py` | N/A - file doesn't exist |
| 19 | Update all imports in `legacy.py` | ✅ |
| 20 | Test full pipeline | ✅ |
| 21 | **COMMIT: Milestone 1** | ✅ Committed |

### Test Results (Post-Milestone 1) - CORRECTED

| Category | Query | Result |
|----------|-------|--------|
| ✅ Semiconductor | "Find semiconductor companies" | 8 companies, 1 recruiter |
| ✅ Semiconductor + Location | "Show me semiconductor companies in Netherlands" | 5 companies, 1 recruiter |
| ✅ AI + Location | "Find AI companies in Germany" | 8 companies |
| ✅ Fintech + Location | "Show me fintech companies in Amsterdam" | 9 companies, 2 recruiters |
| ✅ Tech + Location | "Find tech companies in Europe" | 7 companies, 5 recruiters |
| ✅ Job search | "I'm looking for semiconductor jobs in Netherlands" | 7 companies, 1 recruiter |
| ✅ AI startups | "Show me AI startups in Berlin" | 10 companies |

### Known Issue: Server Stability Under Load

**Issue:** Server disconnects when processing multiple rapid sequential API requests.

**Symptoms:** "Server disconnected" errors in automated test suites.

**Root Cause:** Connection pooling or request handling under concurrent load.

**Fix Location:** `backend/main.py` - Add rate limiting or improve connection handling.

**Status:** Low priority - doesn't affect normal user usage (single requests work fine).

### Routing Verification - CORRECTED (2025-11-30)

**Original Claim (Incorrect):** Semiconductor/AI queries were routing to clarification.

**Actual Finding:** After proper testing on `main` branch, all industry queries work correctly:

| Query | Result |
|-------|--------|
| "Find semiconductor companies" | ✅ 8 companies, 1 recruiter |
| "Show me semiconductor companies in Netherlands" | ✅ 5 companies, 1 recruiter |
| "Find AI companies in Germany" | ✅ 8 companies |
| "Show me fintech companies in Amsterdam" | ✅ 9 companies, 2 recruiters |

**Why Initial Tests Failed:**
- Server disconnections under rapid sequential API calls
- NOT routing issues

**Conclusion:** The Milestone 1 refactor works correctly. No routing regressions.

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

## Test Results (2025-11-29)

**Overall: 66.7% pass rate (8/12 tests)**

### What's Working:
- Healthcare search: 9 companies, 5 recruiters
- Renewable Energy search: 5 companies
- Recruiter search: Healthcare (5), Fintech (2)
- Workflow: All 15 nodes executing correctly
- Ontology: 9,204 synonyms loaded

### Performance:
- Average response: 27s
- Fastest: 1.6s (no grounded search)
- Slowest: 53s (with grounded search)

### Industries Tested:
| Industry | Companies | Status |
|----------|-----------|--------|
| Healthcare | 9 | ✅ |
| Renewable Energy | 5 | ✅ |
| Fintech | - | ❌ Server error |
| Logistics | 0 | ⚠️ No data |
| Retail | - | ❌ Server error |
| Consulting | 0 | ⚠️ No data |

---

## Quick Links

| Resource | Location |
|----------|----------|
| Architecture | `ARCHITECTURE.md` |
| LangGraph workflow | `backend/graph/CLAUDE.md` |
| Entity normalization | `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md` |
