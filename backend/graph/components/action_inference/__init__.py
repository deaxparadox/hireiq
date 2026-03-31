# graph/nodes/action_inference/__init__.py
"""
Action inference node for trajectory-based decision making.

Analyzes conversation trajectory and context to infer optimal user action.
Uses trajectory patterns, semantic signals, and context state to predict
what action the user most likely wants to perform.

Exports:
    infer_action_from_trajectory: Infer optimal action based on trajectory

Service: services/action_inference_service.py
"""

from graph.state import ConversationState, ActionType, initialize_trajectory, initialize_active_context
from graph.state import update_trajectory, get_context_summary
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.conversation.action_inference_service import get_action_inference_service, ActionInferenceResult
import logging
from typing import Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)
error_handler = get_error_handler("action_inference")


@track_node_execution("action_inference")
async def infer_action_from_trajectory(state: ConversationState) -> ConversationState:
    """
    Infer optimal action based on conversation trajectory and context.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Args:
        state: Current conversation state

    Returns:
        Updated state with action inference results
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"ACTION INFERENCE - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Initialize trajectory and active context if needed
        if not state.get("trajectory"):
            state["trajectory"] = initialize_trajectory()

        if not state.get("active_context"):
            state["active_context"] = initialize_active_context()

        # Update trajectory with current interaction
        extraction_metadata = _safe_dict_get(state, "extraction_metadata", {})
        current_intent = extraction_metadata.get("intent", "unclear") if isinstance(extraction_metadata, dict) else "unclear"
        current_entities = _safe_dict_get(state, "extracted_fields", {})
        current_confidence = extraction_metadata.get("confidence", 0.0) if isinstance(extraction_metadata, dict) else 0.0

        state["trajectory"] = update_trajectory(
            state["trajectory"],
            action=state.get("next_action", "unknown"),
            intent=current_intent,
            entities=current_entities,
            confidence=current_confidence
        )

        # Extract inputs from state
        trajectory = state.get("trajectory") or {}
        active_context = state.get("active_context") or {}
        semantic_analysis = state.get("semantic_analysis") or {}
        conversation_context = state.get("conversation_context") or {}
        extracted_fields = state.get("extracted_fields") or {}

        # Call stateless service
        service = get_action_inference_service()
        result: ActionInferenceResult = await service.infer_action(
            current_message=state.get("current_message", ""),
            trajectory=trajectory,
            active_context=active_context,
            semantic_analysis=semantic_analysis,
            conversation_context=conversation_context,
            extracted_fields=extracted_fields,
            extraction_metadata=extraction_metadata,
            thread_id=thread_id
        )

        # Apply service result to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Action inference service failed: {result.error_id}")
            state["action_inference"] = {
                "error": result.error_id,
                "fallback_action": result.inferred_action,
                "confidence": result.confidence
            }
            state["next_action"] = result.inferred_action
            return state

        # Build action_inference state dict
        state["action_inference"] = {
            "analysis": {
                "action_scores": result.action_scores,
                "context_factors": result.context_factors
            },
            "final_decision": {
                "action": result.inferred_action,
                "confidence": result.confidence,
                "reasoning": result.reasoning,
                "alternatives": result.alternatives
            },
            "inference_metadata": {
                "processing_time": result.inference_timestamp,
                "confidence_level": result.confidence_level,
                "context_summary": get_context_summary(state),
                "analysis_quality": result.analysis_quality
            }
        }

        # Update routing fields based on inference
        state["next_action"] = result.inferred_action
        state["routing_confidence"] = max(state.get("routing_confidence", 0.0), result.confidence)

        # Update active context with inferred action
        state["active_context"]["pending_action"] = result.inferred_action
        state["active_context"]["action_confidence"] = result.confidence
        state["active_context"]["inference_reasoning"] = result.reasoning

        # Log final inference result
        _log_inference_result(result, thread_id)

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; action inference wrapper should degrade on expected runtime/shape errors.
        current_message = state.get("current_message", "")
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "action_inference", "message": current_message}
        )

        logger.error(f"[{thread_id}] Action inference error: {error_id}")

        # Fallback to basic routing
        fallback_action = _determine_fallback_action(state, thread_id)

        state["action_inference"] = {
            "error": error_id,
            "fallback_action": fallback_action,
            "confidence": 0.3
        }
        state["next_action"] = fallback_action

        return state


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _safe_dict_get(state: Dict, key: str, default: Any = None) -> Any:
    """Safely get a dict value, handling None and non-dict types."""
    if state is None or not isinstance(state, dict):
        return default if default is not None else {}
    value = state.get(key, default)
    if default is None:
        return value
    if isinstance(default, dict) and not isinstance(value, dict):
        return default
    if isinstance(default, list) and not isinstance(value, list):
        return default
    return value


def _determine_fallback_action(state: ConversationState, thread_id: str) -> str:
    """Determine fallback action when inference fails."""
    # Check semantic analysis first
    semantic_analysis = _safe_dict_get(state, "semantic_analysis", {})
    if semantic_analysis:
        action_signals = _safe_dict_get(semantic_analysis, "action_signals", {}) if isinstance(semantic_analysis, dict) else {}
        suggested_action = action_signals.get("suggested_action") if isinstance(action_signals, dict) else None
        if suggested_action and suggested_action != "unclear":
            return str(suggested_action)

    # Check if we have companies shown
    active_context = _safe_dict_get(state, "active_context", {})
    shown_companies = active_context.get("shown_companies", []) if isinstance(active_context, dict) else []
    if isinstance(shown_companies, list) and len(shown_companies) > 0:
        return ActionType.CONTINUE.value

    return ActionType.SEARCH.value


def _log_inference_result(result: ActionInferenceResult, thread_id: str):
    """Log final inference result."""
    logger.info(f"\n{'='*60}")
    logger.info(f"ACTION INFERENCE RESULT")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Inferred Action: {result.inferred_action}")
    logger.info(f"Confidence: {result.confidence:.3f}")
    logger.info(f"Confidence Level: {result.confidence_level}")
    logger.info(f"Reasoning: {', '.join(result.reasoning)}")

    if result.alternatives:
        alt_strs = [f"{a.get('action', '?')}:{a.get('confidence', 0):.2f}" for a in result.alternatives[:2]]
        logger.info(f"Top Alternatives: {', '.join(alt_strs)}")

    logger.info(f"Analysis Quality: {result.analysis_quality}")
    logger.info(f"{'='*60}\n")


__all__ = ['infer_action_from_trajectory']
