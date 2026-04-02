# graph/nodes/enrichment/__init__.py
"""
Search result enrichment node.

Enhanced enrichment with intelligent data transformation for search results.
Adds match scoring, skill overlap, profile-based relevance, and UI-ready formatting.

Exports:
    enrich_results: Enrich search results with additional context

Service: services/response_service.py
"""

from graph.state import ConversationState, ConversationPhase
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from services.conversation.response_service import get_response_service, EnrichmentResult
import logging
from typing import Dict, List, Any

logger = logging.getLogger(__name__)
error_handler = get_error_handler("enrichment")


@track_node_execution("enrichment")
async def enrich_results(state: ConversationState) -> ConversationState:
    """
    Enhanced result enrichment with intelligent data transformation.

    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)

    Enrichment Features:
    - Match scoring based on profile relevance
    - Skill overlap calculation
    - Industry alignment analysis
    - Location preference matching
    - Company size preference matching
    - Remote work preference matching
    - Visa sponsorship highlighting
    - UI-ready formatting

    Args:
        state: Current conversation state

    Returns:
        Updated state with enriched results
    """
    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"ENRICHMENT NODE - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # Extract inputs from state
        query_results = state.get("query_results") or {}
        companies = query_results.get("companies", []) if isinstance(query_results, dict) else []
        profile = state.get("profile") or {}
        extracted_fields = state.get("extracted_fields") or {}
        normalized_fields = state.get("normalized_fields") or {}
        conversation_context = state.get("conversation_context") or {}

        # Get conversation phase (handle enum)
        conversation_phase = state.get("conversation_phase", ConversationPhase.GREETING)
        phase_value = conversation_phase.value if hasattr(conversation_phase, 'value') else str(conversation_phase)

        # Call stateless service
        service = get_response_service()
        result: EnrichmentResult = await service.enrich_results(
            companies=companies,
            profile=profile,
            extracted_fields=extracted_fields,
            normalized_fields=normalized_fields,
            conversation_context=conversation_context,
            conversation_phase=phase_value,
            thread_id=thread_id
        )

        # Apply service result to state (state mutation happens in wrapper, not service)
        if not result.success:
            logger.error(f"[{thread_id}] Enrichment service failed: {result.error_id}")
            # Fall back to raw results
            state["enriched_results"] = companies
            state["enrichment_metadata"] = {"error": result.error_id, "fallback": True}
            return state

        # Apply enriched results to state
        state["enriched_results"] = result.enriched_companies
        state["enrichment_metadata"] = {
            "total_companies": result.total_companies,
            "enrichment_applied": result.enrichment_applied,
            "match_scoring_applied": result.match_scoring_applied,
            "skill_overlap_calculated": result.skill_overlap_calculated,
            "average_match_score": result.average_match_score,
            "top_match_score": result.top_match_score,
            "processing_time": result.processing_time,
            "statistics": result.statistics
        }

        # Log enrichment results
        _log_enrichment_results(result, thread_id)

        return state

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; enrichment wrapper should degrade on expected runtime/shape errors.
        error_id = error_handler.capture_error(
            e,
            thread_id=thread_id,
            context={"stage": "enrichment"}
        )

        logger.error(f"[{thread_id}] Enrichment error: {error_id}")

        # Fallback: Use raw results
        query_results = state.get("query_results") or {}
        companies = query_results.get("companies", []) if isinstance(query_results, dict) else []
        state["enriched_results"] = companies
        state["enrichment_metadata"] = {
            "error": error_id,
            "fallback": True
        }

        return state


def _log_enrichment_results(result: EnrichmentResult, thread_id: str):
    """Log enrichment results."""
    logger.info(f"[{thread_id}] ENRICHMENT COMPLETE:")
    logger.info(f"  Total Companies: {result.total_companies}")
    logger.info(f"  Enrichment Applied: {result.enrichment_applied}")
    logger.info(f"  Match Scoring: {result.match_scoring_applied}")
    logger.info(f"  Skill Overlap: {result.skill_overlap_calculated}")

    if result.average_match_score > 0:
        logger.info(f"  Average Match Score: {result.average_match_score:.2f}")
        logger.info(f"  Top Match Score: {result.top_match_score:.2f}")

    if result.statistics:
        logger.info(f"  Statistics:")
        for key, value in result.statistics.items():
            logger.info(f"    {key}: {value}")

    logger.info(f"  Processing Time: {result.processing_time:.3f}s")


__all__ = ['enrich_results']
