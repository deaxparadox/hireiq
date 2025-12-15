# backend/graph/nodes_v3/decide_route.py
"""
Composite Node 3: DECIDE ROUTE

Determine next action based on turn classification + context.

Merges: semantic_parser + action_inference + reference_resolver + hybrid_routing
LLM: None (95% deterministic), Gemini Flash fallback (5% ambiguous)

Orchestration Only - calls existing functions from graph/nodes/*
(Will migrate to domains/conversation/* in Phase 4)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Import existing node functions (preserved logic)
# Phase 1-3: Import from graph/nodes/*
# Phase 4+: Will import from domains/conversation/*
from graph.nodes.semantic_parser import analyze_semantic_context
from graph.nodes.action_inference import infer_action_from_trajectory
from graph.nodes.reference_resolver import resolve_references
from graph.nodes.hybrid_routing import hybrid_intelligent_routing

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

        # Step 1: Semantic analysis (pattern matching, no LLM)
        state = await analyze_semantic_context(state)

        semantic = state.get("semantic_analysis", {})
        suggested = semantic.get("action_signals", {}).get("suggested_action", "unknown")
        logger.info(f"[{thread_id}]   Semantic suggestion: {suggested}")

        # Step 2: Action inference (trajectory analysis, no LLM)
        state = await infer_action_from_trajectory(state)

        action_inference = state.get("action_inference", {})
        inferred = action_inference.get("final_decision", {}).get("action", "unknown")
        logger.info(f"[{thread_id}]   Inferred action: {inferred}")

        # Step 3: Reference resolution (positional references, optional embeddings)
        state = await resolve_references(state)

        ref_resolution = state.get("reference_resolution", {})
        has_refs = ref_resolution.get("has_references", False)
        logger.info(f"[{thread_id}]   Has references: {has_refs}")

        # Step 4: Hybrid routing decision (weighted factors, optional LLM fallback)
        state = await hybrid_intelligent_routing(state)

        routing = state.get("routing_decision", {})
        route = routing.get("route", "response_generation")
        confidence = routing.get("confidence", 0.0)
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
