# Turn Classification System

This document describes the turn classification architecture for multi-turn conversation handling in the career advisor bot.

## Architecture Overview

Turn classification is the **SINGLE SOURCE OF TRUTH** for determining how to handle each conversation turn. It is implemented in `turn_utils.py` and should be the only place where turn type decisions are made.

### Design Principles

1. **State-based detection over string matching** - Use field presence/absence and state diffs
2. **Structural signals over heuristics** - Prefer deterministic methods
3. **Single source of truth** - All nodes read from `turn_classification`
4. **Language-agnostic where possible** - Field diffs work regardless of language
5. **LLM as fallback, not primary** - Cost and latency optimization

## Hybrid Classification Architecture

The classification system uses a hybrid approach with multiple signal sources:

```
┌─────────────────────────────────────────────────────────────────┐
│                    TURN CLASSIFICATION                           │
├─────────────────────────────────────────────────────────────────┤
│  1. STATE DIFF (Primary)      ~70% of classifications           │
│     - Compares previous_search with extracted_fields            │
│     - Detects: additive refinement, core replacement            │
│                                                                 │
│  2. POSITIONAL RESOLVER       ~10% of classifications           │
│     - Resolves "the second one" to actual company ID            │
│     - Deterministic regex-based index mapping                   │
│                                                                 │
│  3. REFERENCE PATTERNS        ~15% of classifications           │
│     - Pattern matching for "which ones", "any of those", etc.   │
│     - Fallback when state diff is ambiguous                     │
│                                                                 │
│  4. LLM FALLBACK              ~5% of classifications            │
│     - Only for truly ambiguous cases                            │
│     - Costs ~100-200 tokens, ~200-400ms latency                 │
└─────────────────────────────────────────────────────────────────┘
```

## Turn Types

| Turn Type | Description | preserve_context | preserve_shown |
|-----------|-------------|------------------|----------------|
| `new_search` | Fresh search with new/different core criteria | False | False |
| `refinement` | Adding constraints to existing search | True | True |
| `continuation` | Requesting more of the same results | True | True |
| `clarification_answer` | Responding to bot's question | True | True |
| `profile_share` | Sharing personal info without search intent | True | True |
| `greeting` | Social interaction | True | True |
| `other` | Unclassified | False | False |

## Node Ownership

| Node | Role |
|------|------|
| `extraction.py` | **WRITES** `turn_classification` to `extraction_metadata` |
| `context_memory.py` | **READS** `turn_classification`, uses helper functions |
| `hybrid_routing.py` | **READS** `turn_type` for routing decisions |
| Other nodes | **READS** via helper functions only |

## API Usage

### For Other Nodes (Consumers)

Other nodes should **ONLY** use helper functions to query turn classification:

```python
from graph.nodes.turn_utils import (
    is_refinement,
    is_continuation,
    is_new_search,
    is_clarification_answer,
    should_preserve_context,
    should_preserve_shown_companies,
    get_target_company_id,
    get_turn_type,
    was_llm_fallback_used,
)

# Read turn_classification from state
turn_classification = state["extraction_metadata"]["turn_classification"]

# Use helper functions
if is_refinement(turn_classification):
    # Handle refinement...
    pass

if should_preserve_context(turn_classification):
    merged_search = merge_with_previous(...)
```

### What NOT to Do

```python
# ❌ BANNED - Do not do this in other nodes:
if "which ones" in message.lower():
    is_refinement = True

# ❌ BANNED - Do not import pattern constants:
from graph.nodes.turn_utils import REFERENCE_FILTER_PATTERNS
```

## Configuration

Environment variables to control LLM fallback behavior:

| Variable | Default | Description |
|----------|---------|-------------|
| `USE_TURN_LLM_FALLBACK` | `"true"` | Enable/disable LLM fallback for ambiguous cases |
| `MAX_LLM_CALLS_PER_TURN` | `3` | Maximum LLM calls per turn (budget guard) |

## Telemetry

Turn classification exposes telemetry for monitoring:

```python
from graph.nodes.turn_utils import get_turn_telemetry, reset_turn_telemetry

telemetry = get_turn_telemetry()
# Returns:
# {
#     "turn_classifications_total": 150,
#     "turn_llm_fallback_invocations": 8,
#     "turn_llm_fallback_latency_ms_sum": 2450.0,
#     "turn_ambiguous_detections": 10,
# }

# Calculate LLM fallback rate:
fallback_rate = telemetry["turn_llm_fallback_invocations"] / telemetry["turn_classifications_total"]
# Target: < 5%

# Calculate average LLM latency:
avg_latency = telemetry["turn_llm_fallback_latency_ms_sum"] / telemetry["turn_llm_fallback_invocations"]
```

## Helper Functions Reference

### Classification Functions

| Function | Returns | Description |
|----------|---------|-------------|
| `classify_turn_structural(...)` | `Dict` | Synchronous deterministic classification |
| `classify_turn_with_fallback(...)` | `Dict` | Async with LLM fallback for ambiguous |

### Boolean Helpers

| Function | Returns | Description |
|----------|---------|-------------|
| `is_refinement(tc)` | `bool` | True if turn_type == "refinement" |
| `is_continuation(tc)` | `bool` | True if turn_type == "continuation" |
| `is_new_search(tc)` | `bool` | True if turn_type == "new_search" |
| `is_clarification_answer(tc)` | `bool` | True if turn_type == "clarification_answer" |
| `is_greeting(tc)` | `bool` | True if turn_type == "greeting" |
| `is_profile_share(tc)` | `bool` | True if turn_type == "profile_share" |
| `should_preserve_context(tc)` | `bool` | True if context should be merged |
| `should_preserve_shown_companies(tc)` | `bool` | True if shown companies preserved |
| `was_llm_fallback_used(tc)` | `bool` | True if LLM was invoked |
| `was_ambiguous(tc)` | `bool` | True if turn was ambiguous |

### Getter Helpers

| Function | Returns | Description |
|----------|---------|-------------|
| `get_turn_type(tc)` | `str` | The turn type string |
| `get_target_company_id(tc)` | `Optional[str]` | Company ID if positional resolved |
| `get_target_company_name(tc)` | `Optional[str]` | Company name if positional resolved |

## Pattern Categories (Internal)

These patterns are internal implementation details. **Do not import or use directly.**

| Category | Purpose | Example |
|----------|---------|---------|
| `REFERENCE_FILTER_PATTERNS` | Detect refinement | "which ones", "any of those" |
| `SUBSET_FROM_PREVIOUS_PATTERNS` | Detect subset filtering | "out of these", "from the list" |
| `EXCLUSION_PATTERNS` | Detect exclusion | "but not", "except for" |
| `PREFERENCE_PATTERNS` | Detect re-ordering | "sort by", "show the best" |
| `POSITIONAL_REFERENCE_PATTERNS` | Detect position refs | "the first company", "#2" |
| `CONTINUATION_PATTERNS` | Detect continuation | "show me more", "what else" |
| `GREETING_PATTERNS` | Detect greetings | "hello", "thanks" |
| `REFINEMENT_QUALIFIERS` | Secondary signals | "only", "just", "filter" |

## Contract Tests

The contract test suite ensures architectural boundaries are enforced:

1. **No pattern imports** - Other modules cannot import pattern constants
2. **No direct string matching** - Other modules cannot match turn patterns directly
3. **Required exports** - All helper functions must be exported
4. **Telemetry** - Telemetry functions must work correctly

Run contract tests:
```bash
pytest tests/unit/test_turn_utils_contract.py -v
```

## Ambiguity Detection

The `is_ambiguous()` function determines if LLM fallback is needed:

**NOT ambiguous (use deterministic):**
- Short messages (≤3 words)
- Non-search intents (greeting, share_info)
- No prior context
- Clear reference patterns detected
- Clear state diff signals

**Ambiguous (may need LLM):**
- Search intent with context but no clear signals
- Long message (>3 words) with nuance
- Example: "fintech Amsterdam" after "show me AI companies"

## Performance Targets

| Metric | Target |
|--------|--------|
| LLM fallback rate | < 5% |
| Average LLM latency | < 400ms |
| Deterministic classification latency | < 10ms |
| Classification accuracy | > 95% |

## Changelog

- **2025-12-01**: Initial hybrid architecture with LLM fallback
- **2025-12-01**: Added telemetry counters and latency tracking
- **2025-12-01**: Added per-turn LLM budget guard
- **2025-12-01**: Created contract tests for architectural boundaries
