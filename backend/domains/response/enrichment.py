# backend/domains/response/enrichment.py
"""
Enhanced enrichment with intelligent insights generation and explainability

MIGRATION STATUS: ✅ MIGRATED
- Logic delegated to: services/response_service.py
- This file: wrapper that extracts state, calls service, applies results

Pattern: Node handles state mutation, service handles pure logic.
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from utils.workflow_monitor import track_node
from utils.db_auth import get_user_profile
from services.response_service import get_response_service, EnrichmentResult
from config.settings import settings
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)
error_handler = get_error_handler("enrichment")


@track_node_execution("enrichment")
async def enrich_results(state: ConversationState) -> ConversationState:
    """
    Enhanced result enrichment with intelligent insights.

    MIGRATED: Delegates to ResponseService for logic.
    This wrapper:
    1. Extracts inputs from state
    2. Fetches fresh profile from DB (for authenticated users)
    3. Calls stateless service
    4. Applies service result to state
    """
    thread_id = state.get("thread_id", "unknown")
    companies = state.get("query_results", {}).get("companies", [])

    logger.info(f"\n{'='*80}")
    logger.info(f"ENRICHMENT - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}, Companies: {len(companies)}")
    logger.info(f"{'='*80}")

    # Track enrichment execution
    track_node(thread_id, "enrichment", "started", {"companies_count": len(companies)})

    try:
        # Extract inputs from state
        profile = state.get("profile", {})
        conversation_context = state.get("conversation_context", {})
        extracted_fields = state.get("extracted_fields", {})
        query_results = state.get("query_results", {})
        normalized_fields = state.get("normalized_fields", {})
        extraction_metadata = state.get("extraction_metadata", {})
        dimensions = state.get("dimensions", {})
        active_context = state.get("active_context", {})
        semantic_analysis = state.get("semantic_analysis", {})
        trajectory = state.get("trajectory", {})

        # SECURITY FIX: Fetch fresh user profile from database for authenticated users
        user_id = state.get("user_id")
        authenticated = state.get("authenticated", False)
        fresh_db_profile = {}

        if authenticated and user_id:
            try:
                fresh_db_profile = await get_user_profile(user_id) or {}
                logger.info(f"[{thread_id}] Fetched fresh profile from database: {len(fresh_db_profile)} fields")
            except Exception as e:
                logger.warning(f"[{thread_id}] Failed to fetch user profile from database: {e}")
                fresh_db_profile = profile  # Fallback to state profile
        else:
            logger.info(f"[{thread_id}] No authentication - using conversation state profile")
            fresh_db_profile = profile

        # Call stateless service
        service = get_response_service()
        result: EnrichmentResult = await service.enrich_results(
            companies=companies,
            normalized_fields=normalized_fields,
            profile=fresh_db_profile,
            extraction_metadata=extraction_metadata,
            conversation_context=conversation_context,
            query_results=query_results,
            extracted_fields=extracted_fields,
            dimensions=dimensions,
            active_context=active_context,
            semantic_analysis=semantic_analysis,
            trajectory=trajectory,
            skip_llm_enrichment=settings.skip_llm_enrichment,
            thread_id=thread_id
        )

        # Apply service results to state
        state["enriched_results"] = result.enriched_results
        state["enrichment_completed"] = result.enrichment_completed
        state["workflow_step"] = result.workflow_step

        if result.enrichment_metadata:
            state["enrichment_metadata"] = result.enrichment_metadata

        if not result.success:
            logger.warning(f"[{thread_id}] Enrichment service returned error: {result.error_id}")

        # Log completion
        if result.enriched_results:
            top_score = result.enriched_results[0].get('relevance_score', 0) if result.enriched_results else 0
            logger.info(f"[{thread_id}] Enrichment complete - {len(result.enriched_results)} companies, top relevance: {top_score:.2f}")
        else:
            logger.info(f"[{thread_id}] Enrichment complete - no companies enriched")

        return state

    except Exception as e:
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Enrichment error: {error_id}")

        # Fallback - pass through original companies with minimal enrichment
        fallback_enriched = []
        for company in companies:
            company_copy = company.copy()
            if not company_copy.get("industry") and company_copy.get("industries"):
                industries_array = company_copy.get("industries", [])
                if industries_array:
                    company_copy["industry"] = industries_array[0]
            company_copy["match_reasons"] = ["Matches your search criteria"]
            company_copy["positioning_advice"] = []
            fallback_enriched.append(company_copy)

        state["enriched_results"] = fallback_enriched
        state["enrichment_completed"] = True
        state["workflow_step"] = "enrichment_error_fallback"

        return state
