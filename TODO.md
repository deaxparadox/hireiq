# Engineering TODO

> **Last Updated:** 2025-11-30

---

## Quick Wins (Low Hanging Fruit)

These can be fixed quickly with minimal effort:

| Task | Description | Effort | Impact |
|------|-------------|--------|--------|
| **Add grounded search timeout** | Wrap grounded search in try/except with 60s timeout to prevent server disconnects | 30min | High - fixes crashes |
| **Fix pronoun reference in context_memory** | Pass previous `target_industry` to next turn so "that sector" resolves | 1-2h | High - fixes context |
| **Add missing industry data** | Add Logistics, Retail, Consulting companies to Supabase | 2h | Medium - more coverage |
| **Cache grounded search results** | Store grounded search results in Redis/memory for 24h | 2h | Medium - faster responses |

---

## Bugs Found in Testing (2025-11-29)

| Issue | Severity | Root Cause | Fix Location |
|-------|----------|------------|--------------|
| Server disconnects on some queries | Critical | Grounded search timeout/LLM parsing error | `search_companies.py` |
| "Show me companies in that sector" asks for clarification | High | Pronoun not resolved from previous turn | `context_memory.py` or `hybrid_routing.py` |
| Logistics, Retail, Consulting return 0 results | Medium | No data in companies table for these industries | Database enrichment |
| Slow responses (27s avg, 53s max) | Medium | Grounded search LLM calls | Caching layer needed |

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
| Retrieval quality grading | Add LLM step to grade search result relevance | 4h |
| Web search fallback | When local search fails, fall back to web search | 4h |
| Events search (real-time) | Use SERP + Grounded Search for career events | 4h |

---

## P2 - Medium Priority

| Task | Description | Effort |
|------|-------------|--------|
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

---

## IN PROGRESS: Search Architecture Refactor (2025-11-30)

**Goal:** Modularize `legacy.py` (3401 lines) into clean, testable modules. Then add recommendation enhancements.

### MILESTONE 1: Legacy Refactor + Cleanup (Commit Point)

#### 1.1 Extract Search Strategies
| Step | File | Functions | Status |
|------|------|-----------|--------|
| 1 | `strategies/__init__.py` | Directory setup | [x] |
| 2 | `strategies/exact.py` | `supabase_exact_match` | [x] |
| 3 | `strategies/fuzzy.py` | `supabase_fuzzy_match` | [x] |
| 4 | `strategies/semantic.py` | `supabase_semantic_search` | [x] |
| 5 | `strategies/broad.py` | `supabase_broad_search` | [x] |
| 6 | `strategies/llm_fallback.py` | `llm_generate_companies` | [x] |

#### 1.2 Extract Processing Modules
| Step | File | Functions | Status |
|------|------|-----------|--------|
| 7 | `processing/__init__.py` | Directory setup | [x] |
| 8 | `strategies/filters.py` | `apply_location_filter`, `apply_enriched_filters` | [x] |
| 9 | `processing/dedup.py` | `deduplicate_companies`, `normalize_company_name`, `apply_exclusions` | [x] |
| 10 | `strategies/helpers.py` | `get_industry_variations`, `generate_semantic_keywords` | [x] |

#### 1.3 Extract Ranking Module
| Step | File | Functions | Status |
|------|------|-----------|--------|
| 11 | `ranking/__init__.py` | Re-exports from scoring.py | [x] |
| 12-15 | `scoring.py` (existing) | All scoring/ranking functions already extracted | [x] |

#### 1.4 Cleanup
| Step | Task | Status |
|------|------|--------|
| 16 | Remove `recruiters_legacy.py` (duplicate) | [x] |
| 17 | Integrate `events.py` into orchestrator | [~] Deferred - events.py exists as separate module |
| 18 | Delete `search_original_backup.py` | N/A - file doesn't exist |
| 19 | Update all imports in `legacy.py` | [x] |
| 20 | Test full pipeline | [x] |
| 21 | **COMMIT: Milestone 1** | [ ] READY TO COMMIT |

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
