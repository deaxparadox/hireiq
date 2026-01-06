# graph/nodes/turn_utils/__init__.py
"""
SHIM: This module re-exports from services/turn_classification_service.py
Implementation moved from: backend/domains/conversation/turn_classification.py
"""

from services.conversation.turn_classification_service import (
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
    get_preserve_fields,
)

__all__ = [
    # Configuration constants
    'USE_TURN_LLM_FALLBACK',
    'MAX_LLM_CALLS_PER_TURN',
    # Functions
    'get_turn_telemetry',
    'reset_turn_telemetry',
    'compute_search_field_diff',
    'detect_reference_patterns',
    'resolve_positional_reference',
    'classify_turn_structural',
    'should_preserve_context',
    'should_preserve_shown_companies',
    'is_refinement',
    'is_continuation',
    'is_new_search',
    'is_clarification_answer',
    'is_greeting',
    'is_profile_share',
    'get_turn_type',
    'get_target_company_id',
    'get_target_company_name',
    'was_llm_fallback_used',
    'was_ambiguous',
    'is_ambiguous',
    'llm_classify_turn',
    'classify_turn_with_fallback',
    'get_preserve_fields',
]
