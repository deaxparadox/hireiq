# Workflow Nodes

## Execution Order

```
START
  │
  ▼
┌─────────────┐
│ user_check  │  Check if returning user, handle greetings
└─────────────┘
  │
  ▼
┌────────────────┐
│ state_lifecycle│  Clear turn-specific state (clear_turn_state)
└────────────────┘
  │
  ▼
┌─────────────┐
│ extraction  │  Extract intent & entities from user input (LLM)
└─────────────┘
  │
  ▼
┌───────────────┐
│ normalization │  Normalize extracted fields to canonical forms
└───────────────┘
  │
  ▼
┌────────────────┐
│ context_memory │  Update conversation context, persist state
└────────────────┘
  │
  ▼
┌─────────────────┐
│ semantic_parser │  Analyze query semantics using embeddings
└─────────────────┘
  │
  ▼
┌──────────────────┐
│ action_inference │  Infer action from conversation trajectory
└──────────────────┘
  │
  ▼
┌────────────────────┐
│ reference_resolver │  Resolve "this one", "the first" etc.
└────────────────────┘
  │
  ▼
┌────────────────┐
│ hybrid_routing │  Route to search/clarification/response
└────────────────┘
  │
  ├──► search ──► post_search_context ──► enrichment ──┐
  │                                                     │
  ├──► clarification ─────────────────────────────────►├──► response ──► feedback ──► END
  │                                                     │
  └──► (direct to response) ──────────────────────────►┘
```

## Directory → Node Mapping

| Directory | Node Name | Purpose |
|-----------|-----------|---------|
| `user_check/` | check_user | Identify new/returning users |
| `state_lifecycle/` | clear_turn_state | Reset per-turn state |
| `extraction/` | extraction | LLM entity extraction |
| `normalization/` | normalization | Canonical form conversion |
| `context_memory/` | context_memory | Conversation state management |
| `semantic_parser/` | semantic_parser | Query embedding analysis |
| `action_inference/` | action_inference | Trajectory-based decisions |
| `reference_resolver/` | reference_resolver | Pronoun/reference resolution |
| `hybrid_routing/` | hybrid_routing | Multi-factor routing |
| `search/` | search, post_search_context | Company search + context update |
| `clarification/` | clarification | Generate clarification requests |
| `enrichment/` | enrichment | Enrich search results |
| `response/` | response_generation | Generate final response |
| `feedback/` | feedback | Process completion metrics |
| `context_filter/` | context_filter | Filter existing results |
| `profile_management/` | (removed) | Was: profile updates |
| `turn_utils/` | (utility) | Turn classification helpers |

## Adding a New Node

1. Create directory: `nodes/my_node/`
2. Create `my_node.py` with async function
3. Create `__init__.py` that exports the function
4. Add to `workflow_refactored.py`:
   - `workflow.add_node("my_node", my_node_func)`
   - `workflow.add_edge("previous_node", "my_node")`
