# graph/nodes/semantic_parser/__init__.py
"""
Enhanced semantic parser with inline semantic logic and modular architecture.

Combines dimension detection, pattern matching, and contextual understanding
to analyze user messages and provide rich semantic signals for routing.

Exports:
    analyze_semantic_context: Main semantic analysis function
    get_semantic_parser: Get singleton semantic parser instance

Service: services/semantic_analysis_service.py
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.conversation.semantic_analysis_service import (
    get_semantic_analysis_service,
    SemanticAnalysisResult,
    SemanticAnalysisService
)
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)
error_handler = get_error_handler("semantic_parser")


# =============================================================================
# SEMANTIC PARSER SINGLETON (for backward compatibility)
# =============================================================================

class SemanticParser:
    """
    Backward-compatible SemanticParser that delegates to service.

    This class wraps the SemanticAnalysisService for compatibility
    with existing code that expects a SemanticParser class.
    """

    def __init__(self):
        self._service = get_semantic_analysis_service()
        logger.info("SemanticParser initialized (delegates to SemanticAnalysisService)")

    def analyze(self, state: ConversationState) -> Dict[str, Any]:
        """
        Analyze state and return results dict.

        Note: This is a sync wrapper - the actual service method is async,
        but we call it through the node function which handles async.
        """
        import asyncio

        # Extract inputs from state
        current_message = state.get("current_message", "")
        extracted_fields = state.get("extracted_fields", {})
        conversation_context = state.get("conversation_context", {})
        messages = state.get("messages", [])
        thread_id = state.get("thread_id", "unknown")

        # Run async service method
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If already in async context, create task
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                result = pool.submit(
                    asyncio.run,
                    self._service.analyze(
                        current_message=current_message,
                        extracted_fields=extracted_fields,
                        conversation_context=conversation_context,
                        messages=messages,
                        thread_id=thread_id
                    )
                ).result()
        else:
            result = asyncio.run(
                self._service.analyze(
                    current_message=current_message,
                    extracted_fields=extracted_fields,
                    conversation_context=conversation_context,
                    messages=messages,
                    thread_id=thread_id
                )
            )

        # Convert result to dict for compatibility
        return {
            "query": result.query,
            "normalized_query": result.normalized_query,
            "timestamp": result.analysis_timestamp,
            "patterns": result.patterns,
            "dimensions": result.dimensions,
            "context": result.context_analysis,
            "references": result.references,
            "action_signals": result.action_signals,
            "confidence_factors": result.confidence_factors,
            "error": result.error_id,
            "fallback": result.fallback
        }


# Global semantic parser instance
_semantic_parser = None


def get_semantic_parser() -> SemanticParser:
    """Get singleton semantic parser instance."""
    global _semantic_parser
    if _semantic_parser is None:
        _semantic_parser = SemanticParser()
    return _semantic_parser


# =============================================================================
# MAIN NODE FUNCTION
# =============================================================================

@track_node_execution("semantic_parser")
async def analyze_semantic_context(state: ConversationState) -> ConversationState:
    """
    Enhanced semantic analysis with inline processing and modular architecture.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Args:
        state: Current conversation state

    Returns:
        Updated state with semantic analysis results
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"SEMANTIC PARSER - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Log entry state
        current_search_entry = (state.get("conversation_context") or {}).get("current_search", {})
        logger.debug(f"SEMANTIC_PARSER ENTRY: current_search = {current_search_entry}")

        # Extract inputs from state
        current_message = state.get("current_message", "")
        extracted_fields = state.get("extracted_fields") or {}
        conversation_context = state.get("conversation_context") or {}
        messages = state.get("messages") or []

        # Call stateless service
        service = get_semantic_analysis_service()
        result: SemanticAnalysisResult = await service.analyze(
            current_message=current_message,
            extracted_fields=extracted_fields,
            conversation_context=conversation_context,
            messages=messages,
            thread_id=thread_id
        )

        # Apply service result to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Semantic analysis service failed: {result.error_id}")
            state["semantic_analysis"] = {
                "query": result.query,
                "error": result.error_id,
                "fallback": True,
                "action_signals": {"confidence": 0.0, "suggested_action": "search"}
            }
            return state

        # Build semantic_analysis state dict
        state["semantic_analysis"] = {
            "query": result.query,
            "normalized_query": result.normalized_query,
            "timestamp": result.analysis_timestamp,
            "patterns": result.patterns,
            "dimensions": result.dimensions,
            "context": result.context_analysis,
            "references": result.references,
            "action_signals": result.action_signals,
            "confidence_factors": result.confidence_factors
        }

        # Log analysis results
        _log_semantic_analysis(state["semantic_analysis"], thread_id)

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; semantic parsing should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "semantic_parser", "message": state.get("current_message", "")}
        )

        logger.error(f"[{thread_id}] Semantic parser error: {error_id}")

        # Minimal fallback analysis
        state["semantic_analysis"] = {
            "query": state.get("current_message", ""),
            "error": error_id,
            "fallback": True,
            "action_signals": {"confidence": 0.0, "suggested_action": "search"}
        }

        return state


def _log_semantic_analysis(analysis: Dict[str, Any], thread_id: str):
    """Log semantic analysis results."""
    logger.info(f"[{thread_id}] SEMANTIC ANALYSIS COMPLETE:")
    logger.info(f"  Query: {analysis.get('query', 'N/A')}")
    logger.info(f"  Normalized: {analysis.get('normalized_query', 'N/A')}")

    # Pattern results
    patterns = analysis.get("patterns", {})
    strongest = patterns.get("strongest_signal")
    if strongest:
        logger.info(f"  Strongest Pattern: {strongest.get('subcategory', 'N/A')} "
                   f"(confidence: {strongest.get('confidence', 0):.3f})")

    # Dimension results
    dimensions = analysis.get("dimensions", {})
    dim_count = dimensions.get("dimension_count", 0)
    if dim_count > 0:
        logger.info(f"  Dimensions Detected: {dim_count}")
        detected = dimensions.get("detected_dimensions", {})
        for dim_name, dim_data in detected.items():
            logger.info(f"    - {dim_name}: {dim_data.get('confidence', 0):.3f}")

    # Action signals
    action_signals = analysis.get("action_signals", {})
    logger.info(f"  Suggested Action: {action_signals.get('suggested_action', 'N/A')} "
               f"(confidence: {action_signals.get('confidence', 0):.3f})")

    # Overall confidence
    confidence_factors = analysis.get("confidence_factors", {})
    overall_confidence = confidence_factors.get("overall_confidence", 0)
    logger.info(f"  Overall Confidence: {overall_confidence:.3f}")

    # Context analysis
    context = analysis.get("context", {})
    logger.info(f"  Context Richness: {context.get('context_richness', 0):.3f}")
    logger.info(f"  Conversation Phase: {context.get('conversation_phase', 'unknown')}")


__all__ = ['analyze_semantic_context', 'get_semantic_parser']
