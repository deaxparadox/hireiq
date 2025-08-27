# Contextual Routing Architecture Evolution

## Overview

This document outlines the evolution from intent-based routing to dynamic context interpretation in our LangGraph-powered career advisor bot. The goal is to leverage conversation state and history rather than endlessly adding granular intents.

---

## Original Playbook: Dynamic Context Interpretation

### 1. Core Principle: Make State the Heartbeat

Every node should consume and update a single, rich conversation state object. This state tracks not just extracted entities, but the full unfolding dialogue trajectory—including previous queries, panel data, shown companies, recent actions, and even inferred user goals.

**Goal**: Your state is not a static snapshot—it's a living thread that captures what's happened, what's shown, and what's relevant now.

### 2. Dialogue Action Inference, Not Intent Enumeration

Move away from mapping one user utterance to one intent. Instead, design your nodes to infer user goals by examining the trajectory.

**How:**
When a message arrives, examine:
- The last N user actions ("show me companies", "filter", "tell me more")
- Current state of shown_companies, active_filters, search history
- Semantic similarity: Is the user referring to something shown, or asking something new?

Build an "Action Decider" node or logic block that uses these signals to classify the requested operation (filter, refine, resume, search) without relying solely on an intent label.

**Practical example:**
If shown_companies is present, and message references company size, run filter logic automatically—skip intent mapping.

### 3. Hierarchical State Representation

Represent state as a structured, nested object:
- user_profile
- search_history
- shown_companies
- active_filters
- pending_action (inferred: filter, refine, new search, clarification)

Each node updates only its relevant state branch, and downstream nodes reference unified state for decision-making.

### 4. Semantic Parsing and Relevance Scoring

Implement a semantic parser node to analyze the user's query in the context of state. Use embedding similarity (e.g., with Gemini or a lightweight model) to detect references to previous results, filters, or entities—assign scores to user queries for likely relevance to the current panel/results.

**Goal:**
If a query is semantically similar to a previous search/filter, treat it as a refinement or filter. If not, treat as a new search.

### 5. Flexible Routing via State Inspection

Your routing node should:
- Inspect current state (search_history, shown_companies, active_filters)
- Use semantic parser outputs
- Route actions dynamically:
  - Filter/refine if reference to existing state
  - Search if new topic or context change
  - Clarify if ambiguity detected (low semantic match/confidence)

No hardcoded "intent == X" checks; instead, logic draws from semantic and state signals.

### 6. Panel-Aware Response and Feedback

Response node should always check:
- If relevant results are displayed in the panel (shown_companies)
- If message refers to those results (via semantic scores)

Provide feedback leveraging previous context ("I've filtered your results for firms in Asia with 50-200 staff…")

### 7. Continuous Context Auditing

Periodically audit conversation logs to ensure state correctly tracks what's shown/refined/filtered. Use analytics to inform improvements, not brute-force new intents.

### 8. Practical LangGraph Node Update

Move away from:
> extraction → intent mapping → routing

Move toward:
> extraction → semantic parsing → state update → action inference based on state trajectory → routing

### 9. Test with Real Multi-Turn Scenarios

Build test conversations where users filter, refine, and reference previous companies repeatedly. Ensure pipeline maintains context, interprets references, and never loses "memory" of the current panel state.

### 10. Iterate and Analyze

Use metrics from feedback node to analyze missteps and where context loss still occurs. Tweak state representation and parsing—not just node boundaries or hardcoded intents.

---

## Critical Assessment

After analyzing the current codebase against this playbook:

### ✅ Strong Agreements

1. **State as Heartbeat** - Already partially implemented! The `ConversationState` is comprehensive, but needs the hierarchical structure proposed.

2. **Semantic Parsing** - This is a missing piece. The current system relies too heavily on intent enumeration from Gemini rather than semantic understanding.

3. **Panel-Aware Response** - Already have `panel_data` in state but it's underutilized. The proposal would make this central.

4. **Continuous Context Auditing** - The current `context_memory.py` has some of this but lacks the trajectory analysis proposed.

### ⚠️ Critical Gaps & Concerns

1. **Over-Reliance on Semantic Similarity Alone**
   - Pure semantic matching can fail on domain-specific queries
   - "Show me unicorns" vs "Show me startups with $1B+ valuation" - semantically different but same intent
   - **Improvement**: Hybrid approach - semantic similarity + structured entity detection + state trajectory

2. **Performance Overhead**
   - The proposal adds significant computational cost per request
   - Embedding generation for every query + state inspection + trajectory analysis
   - **Improvement**: Cache embeddings, use lightweight models for initial classification, heavy models only when needed

3. **State Explosion Risk**
   - Rich state without proper pruning leads to memory bloat
   - Current code already shows this issue (`_optimize_context_memory` function exists for a reason)
   - **Improvement**: Implement sliding window for state with decay factors for older interactions

4. **Debugging Complexity**
   - Pure contextual routing makes debugging harder than intent-based
   - No clear audit trail of why a particular route was chosen
   - **Improvement**: Maintain both intent labels AND context scores for observability

---

## Enhanced Architecture Proposal

Building on the original playbook with pragmatic improvements:

```python
# Hierarchical State with Bounded Context Windows
ConversationState = {
    "core": {  # Persistent throughout conversation
        "thread_id", "user_id", "profile"
    },
    "trajectory": {  # Sliding window of last N turns
        "actions": CircularBuffer(10),  # Last 10 user actions
        "intents": CircularBuffer(10),  # Last 10 detected intents
        "entities": CircularBuffer(10),  # Last 10 entity sets
    },
    "active_context": {  # Current working memory
        "shown_companies": List[Company],
        "active_filters": Dict,
        "pending_action": ActionType,
        "search_params": Dict
    },
    "semantic_cache": {  # Performance optimization
        "query_embeddings": LRUCache(20),
        "reference_embeddings": Dict  # Pre-computed for shown items
    }
}
```

---

## Migration Plan: Intent-Based to Contextual Routing

### Phase 1: Foundation (Week 1)
**Goal**: Add contextual awareness while keeping intent system as fallback

1. **Create Semantic Parser Module** (`backend/graph/nodes/semantic_parser.py`)
   - Implement lightweight semantic similarity using sentence-transformers
   - Cache embeddings for performance
   - Return both semantic scores AND traditional intent

2. **Enhance State Structure** (`backend/graph/state.py`)
   - Add hierarchical state organization
   - Implement trajectory tracking with circular buffers
   - Add semantic_cache for performance

3. **Create Action Inference Node** (`backend/graph/nodes/action_inference.py`)
   - Analyze trajectory: last N actions, shown_companies, active_filters
   - Compute action scores based on state inspection
   - Initially use as supplementary signal to intent

### Phase 2: Hybrid Routing (Week 2)
**Goal**: Combine intent + context for routing decisions

1. **Update Routing Node** (`backend/graph/nodes/routing.py`)
   - Replace intent-only routing with weighted decision:
     - 40% intent confidence
     - 30% semantic similarity
     - 30% state trajectory analysis
   - Keep intent labels for debugging/observability

2. **Implement Reference Resolution** (`backend/graph/nodes/reference_resolver.py`)
   - Detect references to shown companies/results
   - Handle "this", "that", "the third one" type queries
   - Update state with resolved references

3. **Add Context-Aware Filters** (`backend/graph/nodes/filter_manager.py`)
   - Auto-detect filter operations from semantic analysis
   - Apply filters to shown_companies without re-searching
   - Maintain filter stack in state

### Phase 3: Full Contextual (Week 3)
**Goal**: Context-first routing with intent as backup

1. **Refactor Extraction Node**
   - Focus on entity extraction only
   - Remove intent detection responsibility
   - Let downstream nodes infer intent from entities + context

2. **Implement State-Based Action Decider**
   - Primary routing based on state trajectory
   - Use intent only when confidence is very high
   - Add explain() method for debugging

3. **Create Feedback Loop**
   - Track routing accuracy
   - Adjust weights based on user satisfaction
   - A/B test contextual vs intent routing

---

## Implementation Details

### New Files to Create:
- `backend/graph/nodes/semantic_parser.py` - Semantic analysis
- `backend/graph/nodes/action_inference.py` - Trajectory-based inference  
- `backend/graph/nodes/reference_resolver.py` - Reference resolution
- `backend/graph/nodes/filter_manager.py` - Context-aware filtering
- `backend/core/embeddings.py` - Embedding generation/caching

### Files to Modify:
- `backend/graph/state.py` - Add hierarchical state
- `backend/graph/nodes/routing.py` - Hybrid routing logic
- `backend/graph/nodes/extraction.py` - Remove intent, focus on entities
- `backend/graph/workflow_refactored.py` - Add new nodes to workflow

### Testing Strategy:
- Create test scenarios with multi-turn conversations
- Measure routing accuracy: contextual vs intent-based
- Performance benchmarks for semantic operations
- A/B test with real users if possible

---

## Success Metrics

- Reduce "unclear" intent classification by 50%
- Handle reference queries ("show me more like this") with 90% accuracy
- Maintain < 500ms routing decision time
- Reduce conversation loops by 40%

---

## Conclusion

This evolutionary approach maintains system stability while progressively adding contextual intelligence. The key insight is that **context should be the primary signal, with intent detection as a valuable but supplementary tool** rather than the sole routing mechanism.

The proposed architecture addresses the limitations of pure intent-based systems while avoiding the pitfalls of pure semantic matching by using a hybrid, trajectory-aware approach.