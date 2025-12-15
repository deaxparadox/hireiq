# backend/domains/conversation/__init__.py
"""
Conversation Domain - Turn Understanding + Routing

Re-exports from existing graph/nodes/* locations.
After migration, implementations will live here directly.

Contains:
- Turn classification (turn_utils)
- Semantic analysis (semantic_parser)
- Action inference (action_inference)
- Reference resolution (reference_resolver)
- Routing (hybrid_routing)
- Context memory (context_memory)
- Context filtering (context_filter)
- User identity (user_check)
- State lifecycle (state_lifecycle)
"""

# Re-export from existing locations (Phase 3 - bridge layer)
# These imports will be updated in Phase 5 when files are moved

# Turn classification
from graph.nodes.turn_utils.turn_utils import (
    classify_turn_structural,
    classify_turn_with_fallback,
    is_refinement,
    is_new_search,
    is_continuation,
    should_preserve_context,
    should_preserve_shown_companies,
    get_turn_type,
)

# Semantic analysis
from graph.nodes.semantic_parser import (
    analyze_semantic_context,
)

# Action inference
from graph.nodes.action_inference import (
    infer_action_from_trajectory,
)

# Reference resolution
from graph.nodes.reference_resolver import (
    resolve_references,
)

# Routing
from graph.nodes.hybrid_routing import (
    hybrid_intelligent_routing,
)

# Context memory
from graph.nodes.context_memory import (
    update_context_memory,
)

# Context filtering
from graph.nodes.context_filter import (
    filter_shown_companies,
)

# User identity
from graph.nodes.user_check import (
    check_user_status,
)

# State lifecycle
from graph.nodes.state_lifecycle import (
    clear_turn_state,
)

__all__ = [
    # Turn classification
    "classify_turn_structural",
    "classify_turn_with_fallback",
    "is_refinement",
    "is_new_search",
    "is_continuation",
    "should_preserve_context",
    "should_preserve_shown_companies",
    "get_turn_type",
    # Semantic analysis
    "analyze_semantic_context",
    # Action inference
    "infer_action_from_trajectory",
    # Reference resolution
    "resolve_references",
    # Routing
    "hybrid_intelligent_routing",
    # Context memory
    "update_context_memory",
    # Context filtering
    "filter_shown_companies",
    # User identity
    "check_user_status",
    # State lifecycle
    "clear_turn_state",
]
