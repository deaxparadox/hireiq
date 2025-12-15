# backend/domains/conversation/__init__.py
"""
Conversation Domain - Turn Understanding + Routing

Contains logic previously in:
- graph/nodes/turn_utils/ -> turn_classification.py
- graph/nodes/semantic_parser/ -> semantic_analysis.py
- graph/nodes/action_inference/ -> action_inference.py
- graph/nodes/reference_resolver/ -> reference_resolution.py
- graph/nodes/hybrid_routing/ -> routing.py
- graph/nodes/context_memory/ -> context_memory.py
- graph/nodes/context_filter/ -> context_filter.py
- graph/nodes/user_check/ -> user_identity.py
- graph/nodes/state_lifecycle/ -> state_lifecycle.py

Phase 5: Implementations now live here directly.
Old graph/nodes/*/ locations contain shims that re-export from here.
"""

# Turn classification (from turn_utils/)
from domains.conversation.turn_classification import (
    # Configuration constants
    USE_TURN_LLM_FALLBACK,
    MAX_LLM_CALLS_PER_TURN,
    # Core classification
    classify_turn_structural,
    classify_turn_with_fallback,
    llm_classify_turn,
    # Type checkers
    is_refinement,
    is_new_search,
    is_continuation,
    is_clarification_answer,
    is_greeting,
    is_profile_share,
    # Context preservation
    should_preserve_context,
    should_preserve_shown_companies,
    get_turn_type,
    # Telemetry
    get_turn_telemetry,
    reset_turn_telemetry,
    # Reference handling
    detect_reference_patterns,
    resolve_positional_reference,
    get_target_company_id,
    get_target_company_name,
    # Utilities
    compute_search_field_diff,
    was_llm_fallback_used,
    was_ambiguous,
    is_ambiguous,
)

# Semantic analysis (from semantic_parser/)
from domains.conversation.semantic_analysis import (
    analyze_semantic_context,
    get_semantic_parser,
)

# Action inference (from action_inference/)
from domains.conversation.action_inference import (
    infer_action_from_trajectory,
)

# Reference resolution (from reference_resolver/)
from domains.conversation.reference_resolution import (
    resolve_references,
    get_referenced_companies,
    has_company_references,
    get_reference_confidence,
)

# Routing (from hybrid_routing/)
from domains.conversation.routing import (
    hybrid_intelligent_routing,
)

# Context memory (from context_memory/)
from domains.conversation.context_memory import (
    update_context_memory,
)

# Context filtering (from context_filter/)
from domains.conversation.context_filter import (
    filter_shown_companies,
    has_filterable_context,
)

# User identity (from user_check/)
from domains.conversation.user_identity import (
    check_user_status,
)

# State lifecycle (from state_lifecycle/)
from domains.conversation.state_lifecycle import (
    clear_turn_state,
    get_turn_scoped_summary,
)

__all__ = [
    # Turn classification - Configuration
    "USE_TURN_LLM_FALLBACK",
    "MAX_LLM_CALLS_PER_TURN",
    # Turn classification - Core
    "classify_turn_structural",
    "classify_turn_with_fallback",
    "llm_classify_turn",
    # Turn classification - Type checkers
    "is_refinement",
    "is_new_search",
    "is_continuation",
    "is_clarification_answer",
    "is_greeting",
    "is_profile_share",
    # Turn classification - Context preservation
    "should_preserve_context",
    "should_preserve_shown_companies",
    "get_turn_type",
    # Turn classification - Telemetry
    "get_turn_telemetry",
    "reset_turn_telemetry",
    # Turn classification - Reference handling
    "detect_reference_patterns",
    "resolve_positional_reference",
    "get_target_company_id",
    "get_target_company_name",
    # Turn classification - Utilities
    "compute_search_field_diff",
    "was_llm_fallback_used",
    "was_ambiguous",
    "is_ambiguous",
    # Semantic analysis
    "analyze_semantic_context",
    "get_semantic_parser",
    # Action inference
    "infer_action_from_trajectory",
    # Reference resolution
    "resolve_references",
    "get_referenced_companies",
    "has_company_references",
    "get_reference_confidence",
    # Routing
    "hybrid_intelligent_routing",
    # Context memory
    "update_context_memory",
    # Context filtering
    "filter_shown_companies",
    "has_filterable_context",
    # User identity
    "check_user_status",
    # State lifecycle
    "clear_turn_state",
    "get_turn_scoped_summary",
]
