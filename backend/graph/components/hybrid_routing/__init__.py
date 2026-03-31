# graph/nodes/hybrid_routing/__init__.py
"""
Hybrid routing - multi-factor decision engine.

This node combines multiple decision factors to determine the optimal
route for handling a user message:
1. Traditional intent detection (30%)
2. Semantic analysis patterns (25%)
3. Action inference from trajectory (25%)
4. Current context state (20%)

Exports:
    hybrid_intelligent_routing: Main routing function
    ROUTING_WEIGHTS: Weight configuration for factors
    CONFIDENCE_CALIBRATION: Confidence calibration thresholds
    ENHANCED_ROUTE_MAPPING: Intent to route mappings
    ACTION_ROUTE_MAP: Action type to route mappings
    FALLBACK_ROUTING_RULES: Fallback rules for routing

Service: services/routing_service.py
"""

from graph.state import ConversationState, ActionType
from core.metrics import track_node_execution
from core.search_context import get_search_context
from middleware.error_handler import get_error_handler
from services.conversation.routing_service import (
    get_routing_service,
    RoutingDecisionResult,
    # Re-export constants for backward compatibility
    ROUTING_WEIGHTS,
    CONFIDENCE_CALIBRATION,
    ENHANCED_ROUTE_MAPPING,
    ACTION_ROUTE_MAP,
    FALLBACK_ROUTING_RULES,
)
from typing import Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
error_handler = get_error_handler("hybrid_routing")


# Re-export constants for backward compatibility
__all__ = [
    "hybrid_intelligent_routing",
    "ROUTING_WEIGHTS",
    "CONFIDENCE_CALIBRATION",
    "ENHANCED_ROUTE_MAPPING",
    "ACTION_ROUTE_MAP",
    "FALLBACK_ROUTING_RULES",
]


def _safe_get_dict(value: Any, default: Dict = None) -> Dict[str, Any]:
    """Safely get a dict value."""
    if value is None or not isinstance(value, dict):
        return default if default is not None else {}
    return value


@track_node_execution("hybrid_routing")
async def hybrid_intelligent_routing(state: ConversationState) -> ConversationState:
    """
    Hybrid routing that combines multiple decision factors.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Factors:
    1. Traditional intent detection (30%)
    2. Semantic analysis patterns (25%)
    3. Action inference from trajectory (25%)
    4. Current context state (20%)

    Args:
        state: Current conversation state

    Returns:
        Updated state with routing decision
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"HYBRID ROUTING - MULTI-FACTOR DECISION ENGINE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        extraction_metadata = _safe_get_dict(state.get("extraction_metadata"))
        semantic_analysis = _safe_get_dict(state.get("semantic_analysis"))
        action_inference = _safe_get_dict(state.get("action_inference"))
        conversation_context = _safe_get_dict(state.get("conversation_context"))
        extracted_fields = _safe_get_dict(state.get("extracted_fields"))
        normalized_fields = _safe_get_dict(state.get("normalized_fields"))
        active_context = _safe_get_dict(state.get("active_context"))
        trajectory = _safe_get_dict(state.get("trajectory"))
        profile = _safe_get_dict(state.get("profile"))
        current_message = state.get("current_message", "") or ""

        # Get search context as dict for service
        search_ctx = get_search_context(state)
        search_context_dict = {
            "industry": search_ctx.industry,
            "location": search_ctx.location,
            "role": search_ctx.role,
            "company_type": search_ctx.company_type,
            "company_name": search_ctx.company_name,
            "visa_sponsorship": getattr(search_ctx, "visa_sponsorship", None),
            "skills": getattr(search_ctx, "skills", None),
        }

        # Call stateless service
        service = get_routing_service()
        result: RoutingDecisionResult = await service.decide_route(
            current_message=current_message,
            extraction_metadata=extraction_metadata,
            semantic_analysis=semantic_analysis,
            action_inference=action_inference,
            conversation_context=conversation_context,
            extracted_fields=extracted_fields,
            normalized_fields=normalized_fields,
            active_context=active_context,
            trajectory=trajectory,
            profile=profile,
            search_context=search_context_dict,
            thread_id=thread_id
        )

        # Apply result to state (state mutation happens here, not in service)
        _apply_routing_result(state, result, thread_id)

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; routing wrapper should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "hybrid_routing"}
        )

        logger.error(f"[{thread_id}] Hybrid routing error: {error_id}")

        # Emergency fallback
        state["next_action"] = "response_generation"
        state["routing_confidence"] = 0.2
        state["routing_decision"] = {
            "route": "response_generation",
            "method": "error_fallback",
            "error_id": error_id,
            "confidence": 0.2
        }

        return state


def _apply_routing_result(
    state: ConversationState,
    result: RoutingDecisionResult,
    thread_id: str
) -> None:
    """
    Apply RoutingDecisionResult to state.

    Args:
        state: Conversation state to update
        result: Result from RoutingService
        thread_id: Thread ID for logging
    """
    route = result.route
    confidence = result.confidence

    # Set primary routing fields
    state["next_action"] = route
    state["routing_confidence"] = confidence

    # Enhanced routing decision metadata
    state["routing_decision"] = {
        "route": route,
        "confidence": confidence,
        "method": result.method,
        "reasoning": result.reasoning,
        "alternatives": result.alternatives,
        "all_scores": result.all_scores,
        "adjustments": result.adjustments,
        "analysis_quality": result.analysis_quality,
        "decision_timestamp": result.decision_timestamp or datetime.now().isoformat()
    }

    # Set route-specific state fields
    if route == "clarification":
        state["clarification_needed"] = "hybrid_routing_clarification"
    elif route == "response_generation":
        state["response_type"] = "contextual_response"
    elif route == "enrichment":
        state["enrichment_type"] = "reference_based"

    logger.info(f"[{thread_id}] Applied routing decision: {route} (confidence: {confidence:.3f})")
