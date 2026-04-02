# graph/nodes/reference_resolver/__init__.py
"""
Reference resolution node for company references in conversation.

Enhanced reference resolution with semantic analysis for company references
in multi-turn conversations. Handles pronoun resolution, ordinal references,
and implicit references to previously shown companies.

Example references:
- "Tell me more about the first one"
- "What about NVIDIA?"
- "The Amsterdam ones"
- "Show me more like them"

Exports:
    resolve_references: Resolve company references in user message
    get_referenced_companies: Extract resolved company objects
    has_company_references: Check if message contains company references
    get_reference_confidence: Get overall reference resolution confidence

Service: services/reference_resolution_service.py
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.conversation.reference_resolution_service import (
    get_reference_resolution_service,
    ReferenceResolutionResult
)
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)
error_handler = get_error_handler("reference_resolver")


@track_node_execution("reference_resolver")
async def resolve_references(state: ConversationState) -> ConversationState:
    """
    Enhanced reference resolution with semantic analysis.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Args:
        state: Current conversation state

    Returns:
        Updated state with resolved references
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"REFERENCE RESOLVER - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        current_message = state.get("current_message", "")
        conversation_context = state.get("conversation_context") or {}
        shown_companies = conversation_context.get("shown_companies", [])
        extracted_fields = state.get("extracted_fields") or {}
        messages = state.get("messages") or []

        # Call stateless service
        service = get_reference_resolution_service()
        result: ReferenceResolutionResult = await service.resolve_references(
            current_message=current_message,
            shown_companies=shown_companies,
            conversation_context=conversation_context,
            extracted_fields=extracted_fields,
            messages=messages,
            thread_id=thread_id
        )

        # Apply service result to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Reference resolution service failed: {result.error_id}")
            state["reference_resolution"] = {
                "error": result.error_id,
                "has_references": False,
                "resolved_companies": [],
                "confidence": 0.0
            }
            return state

        # Build reference_resolution state dict
        state["reference_resolution"] = {
            "has_references": result.has_references,
            "reference_type": result.reference_type,
            "resolved_companies": result.resolved_companies,
            "confidence": result.confidence,
            "resolution_details": result.resolution_details,
            "ambiguous_references": result.ambiguous_references,
            "fallback_used": result.fallback_used
        }

        # Log resolution results
        _log_resolution_results(result, thread_id)

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; reference resolver wrapper should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "reference_resolver", "message": state.get("current_message", "")}
        )

        logger.error(f"[{thread_id}] Reference resolution error: {error_id}")

        # Fallback resolution
        state["reference_resolution"] = {
            "error": error_id,
            "has_references": False,
            "resolved_companies": [],
            "confidence": 0.0
        }

        return state


def get_referenced_companies(state: ConversationState) -> List[Dict[str, Any]]:
    """
    Get resolved company references from state.

    Args:
        state: Current conversation state

    Returns:
        List of resolved company objects
    """
    reference_resolution = state.get("reference_resolution", {})
    if not reference_resolution or not isinstance(reference_resolution, dict):
        return []

    return reference_resolution.get("resolved_companies", [])


def has_company_references(state: ConversationState) -> bool:
    """
    Check if the current message has company references.

    Args:
        state: Current conversation state

    Returns:
        True if message contains company references
    """
    reference_resolution = state.get("reference_resolution", {})
    if not reference_resolution or not isinstance(reference_resolution, dict):
        return False

    return reference_resolution.get("has_references", False)


def get_reference_confidence(state: ConversationState) -> float:
    """
    Get overall confidence of reference resolution.

    Args:
        state: Current conversation state

    Returns:
        Confidence score (0.0 to 1.0)
    """
    reference_resolution = state.get("reference_resolution", {})
    if not reference_resolution or not isinstance(reference_resolution, dict):
        return 0.0

    return reference_resolution.get("confidence", 0.0)


def _log_resolution_results(result: ReferenceResolutionResult, thread_id: str):
    """Log reference resolution results."""
    logger.info(f"[{thread_id}] REFERENCE RESOLUTION COMPLETE:")
    logger.info(f"  Has References: {result.has_references}")
    logger.info(f"  Reference Type: {result.reference_type}")
    logger.info(f"  Confidence: {result.confidence:.3f}")
    logger.info(f"  Resolved Count: {len(result.resolved_companies)}")

    if result.resolved_companies:
        logger.info(f"  Resolved Companies:")
        for company in result.resolved_companies[:3]:
            name = company.get("name", "Unknown")
            logger.info(f"    - {name}")

        if len(result.resolved_companies) > 3:
            logger.info(f"    ... and {len(result.resolved_companies) - 3} more")

    if result.ambiguous_references:
        logger.info(f"  Ambiguous References: {result.ambiguous_references}")

    if result.fallback_used:
        logger.info(f"  Fallback Used: {result.fallback_used}")


__all__ = [
    'resolve_references',
    'get_referenced_companies',
    'has_company_references',
    'get_reference_confidence',
]
