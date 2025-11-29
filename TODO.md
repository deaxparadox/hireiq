# Engineering TODO

> **Last Updated:** 2025-11-29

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

---

## Quick Links

| Resource | Location |
|----------|----------|
| Architecture | `ARCHITECTURE.md` |
| LangGraph workflow | `backend/graph/CLAUDE.md` |
| Entity normalization | `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md` |
