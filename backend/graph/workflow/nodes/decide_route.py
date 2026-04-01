# backend/graph/nodes_v3/decide_route.py
"""
Composite Node 3: DECIDE ROUTE

Determine next action based on turn classification + context.

Merges: semantic_parser + action_inference + reference_resolver + hybrid_routing
LLM: None (95% deterministic), Gemini Flash fallback (5% ambiguous)

Orchestration Only - thin wrapper that calls services.

Architecture (2025-01-04):
- SemanticAnalysisService: Pattern matching, dimension detection (services/semantic_analysis_service.py)
- ActionInferenceService: Trajectory-based action inference (services/action_inference_service.py)
- ReferenceResolutionService: Company reference resolution (services/reference_resolution_service.py)
- RoutingService: Final hybrid routing decisions (services/routing_service.py)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# Service imports (stateless business logic)
from services.conversation.routing_service import get_routing_service
from services.conversation.semantic_analysis_service import get_semantic_analysis_service
from services.conversation.action_inference_service import get_action_inference_service
from services.conversation.reference_resolution_service import get_reference_resolution_service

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

        # Extract common state values
        current_message = state.get("current_message", "")
        conversation_context = state.get("conversation_context", {}) or {}
        extracted_fields = state.get("extracted_fields", {}) or {}
        normalized_fields = state.get("normalized_fields", {}) or {}
        extraction_metadata = state.get("extraction_metadata", {}) or {}
        messages = state.get("messages", []) or []
        profile = state.get("profile", {}) or {}
        trajectory = state.get("trajectory", {}) or {}
        active_context = state.get("active_context", {}) or {}
        search_context = state.get("search_context", {}) or {}
        shown_companies = conversation_context.get("shown_companies", []) or []

        # =====================================================================
        # Phase 1: Semantic Analysis
        # =====================================================================
        logger.info(f"[{thread_id}]   Phase 1: Semantic analysis")
        semantic_service = get_semantic_analysis_service()
        semantic_result = await semantic_service.analyze(
            current_message=current_message,
            extracted_fields=extracted_fields,
            conversation_context=conversation_context,
            messages=messages,
            thread_id=thread_id
        )

        # Convert result to dict for state storage
        semantic_analysis = {
            "success": semantic_result.success,
            "query": semantic_result.query,
            "normalized_query": semantic_result.normalized_query,
            "patterns": semantic_result.patterns,
            "dimensions": semantic_result.dimensions,
            "context_analysis": semantic_result.context_analysis,
            "references": semantic_result.references,
            "action_signals": semantic_result.action_signals,
            "confidence_factors": semantic_result.confidence_factors,
        }

        suggested = semantic_result.action_signals.get("suggested_action", "unknown")
        logger.info(f"[{thread_id}]   Semantic suggestion: {suggested}")

        # =====================================================================
        # Phase 2: Action Inference
        # =====================================================================
        logger.info(f"[{thread_id}]   Phase 2: Action inference")
        action_service = get_action_inference_service()
        action_result = await action_service.infer_action(
            current_message=current_message,
            trajectory=trajectory,
            active_context=active_context,
            semantic_analysis=semantic_analysis,
            conversation_context=conversation_context,
            extracted_fields=extracted_fields,
            extraction_metadata=extraction_metadata,
            thread_id=thread_id
        )

        # Convert result to dict for state storage
        action_inference = {
            "success": action_result.success,
            "final_decision": {
                "action": action_result.inferred_action,
                "confidence": action_result.confidence,
                "reasoning": action_result.reasoning,
            },
            "alternatives": action_result.alternatives,
            "action_scores": action_result.action_scores,
            "context_factors": action_result.context_factors,
            "analysis_quality": action_result.analysis_quality,
        }

        inferred = action_result.inferred_action
        logger.info(f"[{thread_id}]   Inferred action: {inferred}")

        # =====================================================================
        # Phase 3: Reference Resolution
        # =====================================================================
        logger.info(f"[{thread_id}]   Phase 3: Reference resolution")
        reference_service = get_reference_resolution_service()
        reference_result = await reference_service.resolve_references(
            current_message=current_message,
            shown_companies=shown_companies,
            thread_id=thread_id
        )

        # Convert result to dict for state storage
        reference_resolution = {
            "success": reference_result.success,
            "has_references": reference_result.has_references,
            "resolved_companies": reference_result.resolved_companies,
            "resolution_methods": reference_result.resolution_methods,
            "overall_confidence": reference_result.overall_confidence,
            "total_resolved": reference_result.total_resolved,
        }

        has_refs = reference_result.has_references
        logger.info(f"[{thread_id}]   Has references: {has_refs}")

        # =====================================================================
        # Phase 4: Hybrid Routing Decision
        # =====================================================================
        logger.info(f"[{thread_id}]   Phase 4: Hybrid routing")
        routing_service = get_routing_service()
        routing_result = await routing_service.decide_route(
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
            search_context=search_context,
            thread_id=thread_id
        )

        # =====================================================================
        # Update State with Results
        # =====================================================================

        # Store intermediate results
        state["semantic_analysis"] = semantic_analysis
        state["action_inference"] = action_inference
        state["reference_resolution"] = reference_resolution

        # Store final routing decision
        state["routing_decision"] = {
            "route": routing_result.route,
            "method": routing_result.method,
            "confidence": routing_result.confidence,
            "reasoning": routing_result.reasoning,
            "alternatives": routing_result.alternatives,
            "all_scores": routing_result.all_scores,
            "adjustments": routing_result.adjustments,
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

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; decide_route should only fall back on expected transport/state errors.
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
        state["semantic_analysis"] = state.get("semantic_analysis", {})
        state["action_inference"] = state.get("action_inference", {})
        state["reference_resolution"] = state.get("reference_resolution", {})
        return state
