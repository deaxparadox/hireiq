# backend/domains/conversation/__init__.py
"""
Conversation Domain - Turn Understanding + Routing

MIGRATION STATUS:
- user_identity.py: ✅ MIGRATED - delegates to services/user_service.py
- state_lifecycle.py: ✅ MIGRATED - delegates to services/user_service.py
- reference_resolution.py: ✅ MIGRATED - delegates to services/reference_resolution_service.py
- context_filter.py: ✅ MIGRATED - delegates to services/filter_service.py
- routing.py: ✅ MIGRATED - delegates to services/routing_service.py
- context_memory.py: delegates to services/context_memory_service.py
- action_inference.py: ✅ MIGRATED - delegates to services/action_inference_service.py
- semantic_analysis.py: ✅ MIGRATED - delegates to services/semantic_analysis_service.py

Pending migration (logic still here):
- turn_classification.py: complex, 800+ lines

Current: nodes_v3 → services → domains (some services delegate here)
Target: nodes_v3 → services (services contain logic, domains deleted)

Phase 5: Implementations live here.
Phase 6: Logic migrating to services/ (in progress)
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
    # Re-export constants for backward compatibility
    ROUTING_WEIGHTS,
    CONFIDENCE_CALIBRATION,
    ENHANCED_ROUTE_MAPPING,
    ACTION_ROUTE_MAP,
    FALLBACK_ROUTING_RULES,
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
    "ROUTING_WEIGHTS",
    "CONFIDENCE_CALIBRATION",
    "ENHANCED_ROUTE_MAPPING",
    "ACTION_ROUTE_MAP",
    "FALLBACK_ROUTING_RULES",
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
