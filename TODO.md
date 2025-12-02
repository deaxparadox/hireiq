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
| **Industry change not detected** | **Critical** | Turn classification checked qualifier matches BEFORE core field replacement, causing industry changes to be missed. | `turn_utils/turn_utils.py` | **✅ FIXED (2024-12-02)** |
| **Company recruiters showing up** | **Medium** | Recruiter search returned company-affiliated recruiters (internal HR) instead of external third-party recruiters | `search/recruiters.py` | **✅ FIXED (2024-12-02)** |
| **Recruiter duplication** | **Low** | Same recruiter appearing multiple times in results | `search/recruiters.py` | **✅ FIXED (2024-12-02)** |
| Server disconnects on some queries | Critical | Grounded search timeout/LLM parsing error | `search_companies.py` | Open |
| Logistics, Retail, Consulting return 0 results | Medium | No data in companies table for these industries | Database enrichment | Open |
| Slow responses (27s avg, 53s max) | Medium | Grounded search LLM calls | Caching layer needed | Open |
| Location as list bug | Medium | When location expands (e.g., "Europe" → multiple cities), downstream code expects string but gets list | `context_memory.py`, `search.py` | Open |
| Serialization warnings | Low | 6-8 fields have serialization issues in `extraction_metadata.turn_classification.signals.state_diff` | `state.py` | Open |

### 🔥 Critical Bug: Industry Change Not Detected

**Symptom:** User says "fintech startups" after searching "healthtech" → system shows healthtech companies instead of fintech

**Example Conversation:**
```
Turn 1: "healthtech companies in netherlands" → ✅ Shows healthtech
Turn 3: "companies in London" → ✅ Shows healthtech in London (preserved context)
Turn 4: "fintech startups" → ❌ Shows Lifebit, BenevolentAI (STILL HEALTHTECH!)
Turn 5: "fintech startups" (repeat) → ❌ Shows Huma, HealthHero (STILL HEALTHTECH!)
```

**Root Cause Hypothesis:**
1. **Extraction LLM fails** to recognize "fintech" as NEW industry when previous context = healthtech
2. Returns empty `target_industry` field
3. Turn classification sees no CORE_FIELD change → classifies as `refinement`
4. Context memory preserves old healthtech industry

**Fix Completed (2024-12-02):**
1. ✅ Add debug logging to extraction node
2. ✅ Create unit test to reproduce bug
3. ✅ Add fuzzy industry matching to state_diff comparison
4. ✅ Fix turn classification signal priority (core field replacement BEFORE qualifier matches)
5. ✅ Enhanced extraction prompt to emphasize industry keywords

**Files Modified:**
- `backend/graph/nodes/extraction/extraction.py` - Added debug logging + enhanced prompt
- `backend/graph/nodes/turn_utils/turn_utils.py` - Fuzzy matching + signal priority reordering
- `backend/tests/unit/test_industry_change.py` - Comprehensive regression tests (3 tests, all passing)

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
