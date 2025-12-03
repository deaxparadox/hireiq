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


Summary: ROOT CAUSE FOUND! 🎯

  The Bug: Line 58-59 in filters.py

  encoded_loc = loc.replace(",", "%2C").replace(" ", "+")
  or_conditions.append(f"location.ilike.%{encoded_loc}%")

  The Problem:
  - Location = "Amsterdam, Netherlands"
  - After encoding: "Amsterdam%2C+Netherlands"
  - Final filter: "location.ilike.%Amsterdam%2C+Netherlands%"
  - Postgrest parser BREAKS because the encoded comma %2C in the middle of the .ilike.%value% pattern confuses the parser!

  The Fix:
  For multi-location searches with .or_(), we should:
  1. Option A (Simple): Use only the first part before the comma (just "Amsterdam")
  2. Option B (Better): Don't use .or_() for multi-location - use multiple .ilike() combined differently
  3. Option C (Best): Escape the location strings properly for Postgrest OR syntax
