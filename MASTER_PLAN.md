# Master Engineering Plan: Career Advisor Bot

> **Created:** 2024-11-29
> **Last Updated:** 2024-11-29 (Session 2 - Critical Fixes Complete)
> **Status:** Active Development

---

## Executive Summary

This document consolidates all engineering work items including:
1. **Completed Architecture Refactor** (Phases 1-5)
2. **Technical Debt** from `TECHNICAL_DEBT.md`
3. **LangGraph Best Practices Gaps** (2024-2025 audit)
4. **Data Pipeline Normalization** (company-enrichment-tool)

---

## Table of Contents

1. [Completed Work](#1-completed-work)
2. [Critical Fixes (Immediate)](#2-critical-fixes-immediate)
3. [Short-Term Improvements](#3-short-term-improvements)
4. [Medium-Term Enhancements](#4-medium-term-enhancements)
5. [Long-Term Architecture](#5-long-term-architecture)
6. [Data Pipeline (company-enrichment-tool)](#6-data-pipeline-company-enrichment-tool)
7. [Implementation Priority Matrix](#7-implementation-priority-matrix)

---

## 1. Completed Work

### 1.1 Architecture Refactor (Phases 1-5) ✅

| Phase | Description | Status | Commit |
|-------|-------------|--------|--------|
| Phase 1 | Ontology Cache Completeness | ✅ DONE | `d153b00` |
| Phase 2 | Cross-Mapping Relationships | ✅ DONE | `d153b00` |
| Phase 3 | Clean Extraction (raw terms only) | ✅ DONE | `21592e2` |
| Phase 4 | Clean Normalization | ✅ DONE | `21592e2` |
| Phase 5 | State Schema Update | ✅ DONE | `21592e2` |

**Key Achievements:**
- Extraction node now outputs ONLY raw terms → `raw_extractions`
- Normalization node is the ONLY place canonical forms are created → `normalized_fields`
- State has documented field ownership in `state.py`
- Knowledge graph readiness: standard codes (NAICS, NACE, ISCO), relationships, provenance

### 1.2 Technical Debt Task 1 ✅

**Problem:** Fintech search returned 0 results (ontology mismatch)

**Fixes Applied:**
| File | Fix | Status |
|------|-----|--------|
| `normalization.py` | Fix import path | ✅ DONE |
| `state.py` | Add `normalization_metadata` field | ✅ DONE |
| `normalization.py` | Fix list index error | ✅ DONE |

### 1.3 Technical Debt Task 4.3 ✅

**Problem:** Pre-normalization in extraction node

**Fix:** Removed pre-detected merge in extraction node (Phase 3 refactor)

---

## 2. Critical Fixes (Immediate)

### 2.1 Fix normalization_metadata Structure Mismatch ✅ COMPLETED

**Priority:** P0 - CRITICAL
**Effort:** 1 hour
**Files:** `normalization.py`
**Completed:** 2024-11-29

**Problem:**
Phase 0 (`_normalize_raw_extractions`) wrote flat metadata structure, but search.py expected nested `metadata.synonyms`.

**Solution Applied:**
Updated `normalization.py:413-439` to include nested `metadata` dict:
```python
normalization_metadata[field_name] = {
    'metadata': {
        'method': 'raw_extraction_pipeline',
        'synonyms': synonyms,  # NOW FINDABLE BY search.py
        'standard_codes': standard_codes,
        ...
    },
    'synonyms_for_search': synonyms,  # Kept for backward compat
    ...
}
```

**Verification:** Tested with "show me fintech companies" - synonyms now flow correctly:
```
🔍 SYNONYMS DEBUG: synonyms=['fintech', 'financial technology', 'payments', 'digital banking', 'banking tech', 'banking technology']
```

### 2.2 Add Message Summarization ✅ COMPLETED

**Priority:** P0 - CRITICAL
**Effort:** 2-3 hours
**Files:** `feedback.py`
**Completed:** 2024-11-29

**Problem:** `messages` list grows unbounded → context window overflow

**Solution Applied:**
Added message summarization to `feedback.py`:
- `MAX_MESSAGES_BEFORE_SUMMARIZATION = 20`
- `MESSAGES_TO_KEEP_FULL = 6` (recent messages kept in full)
- `_manage_message_history()` - Triggers summarization when needed
- `_generate_message_summary()` - LLM-based summary generation
- `_generate_fallback_summary()` - Fallback if LLM fails

**How it works:**
1. After 20+ messages, oldest messages are summarized into a SystemMessage
2. Recent 6 messages kept in full for immediate context
3. Summary captures: user goals, preferences, companies discussed
4. Prevents context window overflow in long conversations

**Implementation Plan Created:** `backend/LANGGRAPH_STORE_IMPLEMENTATION.md` - Detailed plan for long-term memory with LangGraph Store

---

## 3. Short-Term Improvements

### 3.1 Break Up search.py (Technical Debt Task 2) 🟡

**Priority:** P1 - HIGH
**Effort:** 4-6 hours
**Status:** PENDING

**Current:** 3,357 lines monolith

**Target Structure:**
```
backend/graph/nodes/
├── search.py                 # Thin orchestrator (200 lines)
├── search_config.py          # Configuration (exists)
├── search_companies.py       # Company search logic
├── search_recruiters.py      # Recruiter search logic
├── search_scoring.py         # Scoring algorithms
└── search_utils.py           # Shared utilities
```

### 3.2 Complete Architecture Audit (Technical Debt Task 4) 🟡

**Priority:** P1 - HIGH
**Effort:** 4-6 hours
**Status:** PARTIALLY COMPLETE

| Sub-Task | Status |
|----------|--------|
| 4.1 State TypedDict completeness | ✅ DONE |
| 4.2 Fragile List/Dict access patterns | ⚠️ PARTIAL |
| 4.3 Extraction vs Normalization boundary | ✅ DONE |
| 4.4 Complex data flow documentation | ⏳ PENDING |
| 4.5 Silent error handling | ⚠️ PARTIAL |

### 3.3 Implement State Reducers 🟡

**Priority:** P2 - MEDIUM
**Effort:** 2-3 hours

**Current:** Direct state overwrites

**Best Practice:**
```python
def merge_context(old: Dict, new: Dict) -> Dict:
    """Reducer that intelligently merges context"""
    merged = {**old, **new}
    merged["turn_count"] = old.get("turn_count", 0) + 1
    return merged

conversation_context: Annotated[Dict, merge_context]
```

---

## 4. Medium-Term Enhancements

### 4.1 Implement LangGraph Store for Long-Term Memory 🟡

**Priority:** P1 - HIGH
**Effort:** 8-12 hours
**Reference:** [LangChain Blog - Long-Term Memory](https://blog.langchain.com/launching-long-term-memory-support-in-langgraph/)

**Current State:**
- User profile in state but no cross-thread memory
- Preferences stored in Supabase but not integrated with LangGraph

**Target Architecture:**
```python
from langgraph.store.postgres import AsyncPostgresStore

# Create store connected to Supabase
store = AsyncPostgresStore(supabase_connection)

# In workflow compilation
compiled = graph.compile(
    checkpointer=checkpointer,
    store=store  # Cross-thread memory
)

# Usage in nodes
async def update_user_memory(state, store):
    # Store user preferences across all threads
    await store.aput(
        namespace=("user", state["user_id"]),
        key="preferences",
        value={"industries": ["fintech"], "locations": ["remote"]}
    )
```

### 4.2 Separate Memory Types (Semantic/Episodic/Procedural) 🟡

**Priority:** P2 - MEDIUM
**Effort:** 12-16 hours
**Reference:** [LangMem SDK](https://langchain-ai.github.io/langmem/concepts/conceptual_guide/)

**Current State:** All memory lumped in `conversation_context` and `profile`

**Target Architecture:**

| Memory Type | Purpose | Storage | Example |
|-------------|---------|---------|---------|
| **Semantic** | Facts about user | `user_facts` namespace | "User is a software engineer" |
| **Episodic** | Past interactions | `user_episodes` namespace | "Last search for fintech, user liked remote companies" |
| **Procedural** | Learned behaviors | `user_procedures` namespace | "This user prefers startup-sized companies" |

```python
# Semantic Memory
await store.aput(("user", user_id, "semantic"), "profile", {
    "current_role": "Software Engineer",
    "skills": ["Python", "React"],
    "location": "San Francisco"
})

# Episodic Memory
await store.aput(("user", user_id, "episodic"), f"search_{timestamp}", {
    "query": "fintech companies",
    "results_liked": ["Stripe", "Plaid"],
    "filters_applied": {"remote": True}
})

# Procedural Memory
await store.aput(("user", user_id, "procedural"), "preferences", {
    "company_size": "startup",
    "work_style": "remote",
    "learned_from_episodes": ["search_123", "search_456"]
})
```

### 4.3 Background Memory Formation 🟢

**Priority:** P3 - LOW
**Effort:** 6-8 hours

**Current:** All memory processing in hot path (adds latency)

**Target:** Post-conversation reflection in background
```python
# After response generation, queue background task
background_tasks.add_task(
    extract_and_store_memories,
    conversation=state["messages"],
    user_id=state["user_id"]
)
```

---

## 5. Long-Term Architecture

### 5.1 Knowledge Graph Export

**Priority:** P3 - LOW
**Effort:** 16-24 hours

**Enabled by:** Phase 4 normalization metadata with relationships, standard codes, provenance

**Target:**
```cypher
// Neo4j Export
CREATE (i:Industry {
  canonical_name: "Financial Technology",
  naics_code: "5239",
  nace_code: "64.19",
  synonyms: ["fintech", "fin-tech"]
})

CREATE (i)-[:REQUIRES_SKILL {weight: 0.85}]->(s:Skill {name: "Python"})
CREATE (i)-[:COMMON_ROLE {weight: 0.90}]->(r:Profession {name: "Software Engineer"})
```

### 5.2 Multi-Agent Specialization

**Priority:** P4 - FUTURE
**Effort:** 40+ hours

**Current:** Single workflow with many nodes

**Target:** Supervisor pattern with specialized agents:
- Search Agent
- Profile Agent
- Recommendation Agent
- Memory Agent

---

## 6. Data Pipeline (company-enrichment-tool)

### 6.1 Index-Time Entity Normalization 🔴

**Priority:** P0 - CRITICAL
**Effort:** 8-12 hours
**Location:** `company-enrichment-tool/`

**Problem:**
Database stores raw terms ("Fintech") but search uses canonical forms ("Financial Technology")

**Solution:** Triple-layer approach:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    ENTITY NORMALIZATION STRATEGY                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Layer 1: Index-Time Normalization (company-enrichment-tool)                │
│  ─────────────────────────────────────────────────────────────              │
│  • Normalize entities to ontology IDs during enrichment                     │
│  • Store BOTH raw text AND canonical form                                   │
│  • Add ontology_id foreign key for joins                                    │
│                                                                             │
│  Layer 2: Query-Time Expansion (search.py) ✅ IMPLEMENTED                   │
│  ─────────────────────────────────────────────────────────────              │
│  • Expand search queries with synonyms from normalization_metadata          │
│  • Safety net for any entities not normalized at index time                 │
│                                                                             │
│  Layer 3: Fuzzy Matching (search.py) ✅ IMPLEMENTED                         │
│  ─────────────────────────────────────────────────────────────              │
│  • Levenshtein distance for typos                                           │
│  • Fallback for completely new terms                                        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Database Schema Change:**
```sql
-- Add to companies table
ALTER TABLE companies ADD COLUMN industry_canonical TEXT;
ALTER TABLE companies ADD COLUMN industry_ontology_id TEXT;
ALTER TABLE companies ADD COLUMN industry_raw TEXT;  -- Keep original

-- Add to recruiters table
ALTER TABLE recruiters ADD COLUMN industry_canonical TEXT;
ALTER TABLE recruiters ADD COLUMN industry_ontology_id TEXT;
ALTER TABLE recruiters ADD COLUMN industry_raw TEXT;
```

**Enrichment Pipeline Change:**
```python
# In company-enrichment-tool/src/enrichment.py

from ontology_cache import OntologyCache

def normalize_company_industry(raw_industry: str) -> dict:
    """Normalize industry during enrichment"""
    cache = OntologyCache()

    lookup = cache.lookup_term(raw_industry, "industry")

    if lookup:
        return {
            "industry_raw": raw_industry,
            "industry_canonical": lookup["canonical"],
            "industry_ontology_id": lookup["ontology_key"],
            "industry_synonyms": lookup.get("synonyms", [])
        }
    else:
        # No match - store raw, flag for review
        return {
            "industry_raw": raw_industry,
            "industry_canonical": raw_industry.title(),  # Best guess
            "industry_ontology_id": None,  # Flag: needs manual mapping
            "industry_synonyms": []
        }
```

**See:** `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md` for full implementation guide.

---

## 7. Implementation Priority Matrix

### Phase 1: Critical Fixes (This Week)

| Item | Priority | Effort | Impact |
|------|----------|--------|--------|
| 2.1 Fix normalization_metadata mismatch | P0 | 1h | Synonyms flow to search |
| 2.2 Add message summarization | P0 | 2-3h | Prevent context overflow |
| 6.1 Document entity normalization strategy | P0 | 2h | Guide for enrichment tool |

### Phase 2: Short-Term (Next 2 Weeks)

| Item | Priority | Effort | Impact |
|------|----------|--------|--------|
| 3.1 Break up search.py | P1 | 4-6h | Maintainability |
| 3.2 Complete architecture audit | P1 | 4-6h | Stability |
| 6.1 Implement index-time normalization | P1 | 8-12h | Search accuracy |

### Phase 3: Medium-Term (Next Month)

| Item | Priority | Effort | Impact |
|------|----------|--------|--------|
| 4.1 LangGraph Store for long-term memory | P1 | 8-12h | Cross-session learning |
| 4.2 Separate memory types | P2 | 12-16h | Personalization |
| 3.3 State reducers | P2 | 2-3h | Clean state management |

### Phase 4: Long-Term (Next Quarter)

| Item | Priority | Effort | Impact |
|------|----------|--------|--------|
| 4.3 Background memory formation | P3 | 6-8h | Latency reduction |
| 5.1 Knowledge graph export | P3 | 16-24h | Analytics, insights |
| 5.2 Multi-agent architecture | P4 | 40+h | Scalability |

---

## Appendix A: Current Workflow Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         CURRENT WORKFLOW (14 nodes)                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  check_user ──┬── [greeting ready] ──────────────────────► response_gen    │
│               │                                                             │
│               └── [process message] ──► clear_turn_state                   │
│                                              │                              │
│                                              ▼                              │
│                                         extraction                          │
│                                              │                              │
│                                              ▼                              │
│                                        normalization                        │
│                                              │                              │
│                                              ▼                              │
│                                       context_memory                        │
│                                              │                              │
│                                              ▼                              │
│                                       semantic_parser                       │
│                                              │                              │
│                                              ▼                              │
│                                      action_inference                       │
│                                              │                              │
│                                              ▼                              │
│                                     reference_resolver                      │
│                                              │                              │
│                                              ▼                              │
│                                       hybrid_routing                        │
│                                              │                              │
│                     ┌────────────────────────┼────────────────────────┐    │
│                     │                        │                        │    │
│                     ▼                        ▼                        ▼    │
│                  search              clarification           response_gen  │
│                     │                        │                        │    │
│                     ▼                        │                        │    │
│              post_search_context             │                        │    │
│                     │                        │                        │    │
│                     ▼                        │                        │    │
│                enrichment                    │                        │    │
│                     │                        │                        │    │
│                     └────────────────────────┴────────────────────────┘    │
│                                              │                              │
│                                              ▼                              │
│                                      response_generation                    │
│                                              │                              │
│                                              ▼                              │
│                                          feedback                           │
│                                              │                              │
│                                              ▼                              │
│                                             END                             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Appendix B: State Field Ownership

```
┌─────────────────────────┬─────────────────────────────────────────┐
│ Field                   │ Written By                              │
├─────────────────────────┼─────────────────────────────────────────┤
│ raw_extractions         │ extraction node (raw terms only)        │
│ extracted_fields        │ extraction node (LEGACY - deprecated)   │
│ extraction_metadata     │ extraction node (intent, confidence)    │
│ normalized_fields       │ normalization node (canonical forms)    │
│ normalization_metadata  │ normalization node (synonyms, codes)    │
│ conversation_context    │ context_memory node                     │
│ trajectory              │ context_memory node                     │
│ active_context          │ context_memory node                     │
│ semantic_analysis       │ semantic_parser node                    │
│ action_inference        │ action_inference node                   │
│ reference_resolution    │ reference_resolver node                 │
│ routing_decision        │ hybrid_routing node                     │
│ query_results           │ search node                             │
│ enriched_results        │ enrichment node                         │
│ response                │ response_generation node                │
│ messages                │ feedback node (appends AI message)      │
└─────────────────────────┴─────────────────────────────────────────┘
```

---

## Appendix C: References

### LangGraph Best Practices (2024-2025)
- [LangGraph Memory Overview](https://docs.langchain.com/oss/python/langgraph/memory)
- [LangMem Conceptual Guide](https://langchain-ai.github.io/langmem/concepts/conceptual_guide/)
- [Long-Term Memory Support](https://blog.langchain.com/launching-long-term-memory-support-in-langgraph/)
- [LangGraph v0.2 Checkpointers](https://blog.langchain.com/langgraph-v0-2/)
- [LangGraph & Redis Integration](https://redis.io/blog/langgraph-redis-build-smarter-ai-agents-with-memory-persistence/)

### Project Documentation
- `backend/ARCHITECTURE_REFACTOR_PLAN.md` - Phase 1-5 refactor details
- `TECHNICAL_DEBT.md` - Original technical debt tracking
- `backend/graph/CLAUDE.md` - LangGraph workflow documentation
- `company-enrichment-tool/docs/ENTITY_NORMALIZATION.md` - Data pipeline normalization

---

*This document should be updated as work progresses. Mark items as ✅ DONE when completed.*
