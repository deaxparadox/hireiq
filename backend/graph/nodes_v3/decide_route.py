# backend/graph/nodes_v3/decide_route.py
"""
Composite Node 3: DECIDE ROUTE

Determine next action based on turn classification + context.

Merges: semantic_parser + action_inference + reference_resolver + hybrid_routing
LLM: None (95% deterministic), Gemini Flash fallback (5% ambiguous)

Orchestration Only - thin wrapper that calls services.

Architecture (2025-01-04):
- RoutingService: Stateless routing decisions (services/routing_service.py)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Service imports (stateless business logic)
from services.routing_service import get_routing_service

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


async def decide_route_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 3: Determine next action based on turn classification + context.

    Flow:
    1. Analyze semantic patterns in message (pattern matching, no LLM)
    2. Infer action from conversation trajectory (no LLM)
    3. Resolve any company references ("the second one") (optional embeddings)
    4. Make final routing decision using hybrid factors (optional LLM fallback)

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with routing_decision
    """
    thread_id = state.get("thread_id", "unknown")

    if node_tracker:
        node_tracker.track_node_start("decide_route", thread_id)

    try:
        logger.info(f"[{thread_id}] DECIDE_ROUTE: Analyzing routing factors")

        # Get routing service
        routing_service = get_routing_service()

        # Get conversation context for shown_companies
        conversation_context = state.get("conversation_context", {})
        shown_companies = conversation_context.get("shown_companies", [])

        # Make routing decision via RoutingService (runs all 4 phases)
        routing_result = await routing_service.decide_route(
            current_message=state.get("current_message", ""),
            extraction_metadata=state.get("extraction_metadata", {}),
            conversation_context=conversation_context,
            normalized_fields=state.get("normalized_fields", {}),
            extracted_fields=state.get("extracted_fields", {}),
            shown_companies=shown_companies,
            messages=state.get("messages", []),
            profile=state.get("profile", {}),
            query_results=state.get("query_results", {}),
            thread_id=thread_id
        )

        # Update state with intermediate results
        state["semantic_analysis"] = routing_result.semantic_analysis
        state["action_inference"] = routing_result.action_inference
        state["reference_resolution"] = routing_result.reference_resolution

        # Log intermediate steps
        suggested = routing_result.semantic_analysis.get("action_signals", {}).get("suggested_action", "unknown")
        logger.info(f"[{thread_id}]   Semantic suggestion: {suggested}")

        inferred = routing_result.action_inference.get("final_decision", {}).get("action", "unknown")
        logger.info(f"[{thread_id}]   Inferred action: {inferred}")

        has_refs = routing_result.reference_resolution.get("has_references", False)
        logger.info(f"[{thread_id}]   Has references: {has_refs}")

        # Update state with final routing decision
        state["routing_decision"] = {
            "route": routing_result.route,
            "method": routing_result.method,
            "confidence": routing_result.confidence,
            "contributing_factors": routing_result.contributing_factors,
        }
        state["next_action"] = routing_result.route
        state["routing_confidence"] = routing_result.confidence

        route = routing_result.route
        confidence = routing_result.confidence
        logger.info(f"[{thread_id}]   Final route: {route} (confidence: {confidence:.3f})")

        logger.info(f"[{thread_id}] DECIDE_ROUTE: Complete")

        if node_tracker:
            node_tracker.track_node_end("decide_route", True, thread_id, state)

        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="decide_route", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] DECIDE_ROUTE FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("decide_route", False, thread_id)

        # Safe fallback routing
        state["next_action"] = "response_generation"
        state["routing_confidence"] = 0.2
        state["routing_decision"] = {
            "route": "response_generation",
            "method": "error_fallback",
            "error_id": error_id,
            "confidence": 0.2
        }
        return state
