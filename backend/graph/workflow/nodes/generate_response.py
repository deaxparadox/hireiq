# backend/graph/nodes_v3/generate_response.py
"""
Composite Node 7: GENERATE RESPONSE

Generate NL response + panel_data + telemetry.

Merges: enrichment + response_generation + feedback
LLM: Gemini Flash (for response generation)

Orchestration Only - thin wrapper that calls services.

Architecture (2025-01-04):
- ResponseService: Stateless response generation (services/response_service.py)
"""

from graph.state import ConversationState, ConversationPhase
from langchain_core.messages import AIMessage
from typing import Dict, Any
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# Service imports (stateless business logic)
from services.conversation.response_service import get_response_service

# Import metrics
from core.metrics import metrics_collector

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


async def generate_response_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 7: Generate NL response + panel_data + telemetry.

    Flow:
    1. Enrich results if we have companies (adds match reasons)
    2. Generate contextual response (LLM call)
    3. Process feedback and metrics

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with response and panel_data
    """
    thread_id = state.get("thread_id", "unknown")

    if node_tracker:
        node_tracker.track_node_start("generate_response", thread_id)

    try:
        logger.info(f"[{thread_id}] GENERATE_RESPONSE: Starting")

        # Step 1: Enrich results if we have companies from search
        query_results = state.get("query_results") or {}
        companies = query_results.get("companies", [])
        existing_enriched = state.get("enriched_results", [])

        # FIX: Check if companies have CHANGED (not just if enriched_results exists)
        # When force_fresh_search=True, we have NEW companies that need enrichment
        context = state.get("conversation_context", {})
        force_fresh_search = context.get("force_fresh_search", False)

        # Detect if companies changed by comparing names
        existing_names = {c.get("name", "") for c in existing_enriched} if existing_enriched else set()
        current_names = {c.get("name", "") for c in companies} if companies else set()
        companies_changed = existing_names != current_names

        needs_enrichment = companies and (
            not existing_enriched or          # No previous enrichment
            force_fresh_search or             # Force fresh search flag
            companies_changed                 # Company list changed
        )

        # Get response service
        response_service = get_response_service()

        if needs_enrichment:
            if existing_enriched:
                logger.info(f"[{thread_id}]   Re-enriching: companies changed ({len(existing_enriched)} -> {len(companies)})")
                state["enriched_results"] = []
            logger.info(f"[{thread_id}]   Enriching {len(companies)} companies")

            # Step 1: Enrich results via ResponseService
            enrich_result = await response_service.enrich_results(
                companies=companies,
                normalized_fields=state.get("normalized_fields", {}),
                profile=state.get("profile", {}),
                extraction_metadata=state.get("extraction_metadata", {}),
                conversation_context=state.get("conversation_context", {}),
                query_results=query_results,
                extracted_fields=state.get("extracted_fields", {}),
                dimensions=state.get("dimensions", {}),
                active_context=state.get("active_context", {}),
                semantic_analysis=state.get("semantic_analysis", {}),
                trajectory=state.get("trajectory", {}),
                thread_id=thread_id
            )
            state["enriched_results"] = enrich_result.enriched_results
            state["enrichment_metadata"] = enrich_result.enrichment_metadata
            enriched = enrich_result.enriched_results
            logger.info(f"[{thread_id}]   Enriched: {len(enriched)} companies")

        # Step 2: Generate response via ResponseService (LLM call)
        # Pass user_greeting if set by ingest_and_prepare (for initialization)
        response_result = await response_service.generate_response(
            enriched_results=state.get("enriched_results", []),
            extraction_metadata=state.get("extraction_metadata", {}),
            conversation_context=state.get("conversation_context", {}),
            normalized_fields=state.get("normalized_fields", {}),
            profile=state.get("profile", {}),
            current_message=state.get("current_message", ""),
            messages=state.get("messages", []),
            query_results=state.get("query_results") or {},
            user_greeting=state.get("user_greeting"),  # Pre-set greeting for initialization
            user_fact_sheet=state.get("user_fact_sheet"),
            previous_sessions=state.get("previous_sessions"),
            thread_id=thread_id,
            search_context=state.get("search_context"),
        )
        state["response"] = response_result.response
        state["response_type"] = response_result.response_type
        state["panel_data"] = response_result.panel_data
        # TRANSPARENCY (GPT 5.2): Include profile fallback info in metadata
        query_results = state.get("query_results") or {}
        state["response_metadata"] = {
            "success": response_result.success,
            "processing_time": response_result.processing_time,
            "llm_calls": response_result.llm_calls,
            # Profile fallback transparency (GPT 5.2)
            "profile_fallback_used": query_results.get("profile_fallback_used", False),
            "profile_fallback_fields": query_results.get("profile_fallback_fields", []),
        }

        response = state.get("response", "")
        logger.info(f"[{thread_id}]   Response: {len(response)} chars")

        # Step 3: Process feedback via ResponseService
        context = state.get("conversation_context", {})
        phase = context.get("conversation_phase", ConversationPhase.GREETING)
        phase_name = phase.value if hasattr(phase, 'value') else str(phase)

        feedback_result = await response_service.process_feedback(
            response=state.get("response", ""),
            response_type=state.get("response_type", "generated"),
            messages=state.get("messages", []),
            profile=state.get("profile", {}),
            conversation_context=state.get("conversation_context", {}),
            extraction_metadata=state.get("extraction_metadata", {}),
            query_results=state.get("query_results") or {},
            enriched_results=state.get("enriched_results", []),
            conversation_phase=phase_name,
            routing_confidence=(state.get("routing_decision") or {}).get("confidence", 0.5),
            normalization_metadata=state.get("normalization_metadata", {}),
            thread_id=thread_id
        )

        # Story 14: persist normalized facts + episodic session summary (throttled)
        try:
            from graph.store import (
                maybe_persist_session_summary_episode,
                persist_normalized_fields_semantic,
            )

            ctx = state.get("conversation_context") or {}
            turn_for_memory = int(state.get("turn_count") or ctx.get("turn_count") or 0)
            msgs_for_summary = (
                feedback_result.messages_updated
                if getattr(feedback_result, "success", False) and feedback_result.messages_updated
                else list(state.get("messages", []))
            )
            await persist_normalized_fields_semantic(
                state.get("user_id"),
                state.get("normalized_fields") or {},
            )
            await maybe_persist_session_summary_episode(
                state.get("user_id"),
                thread_id,
                msgs_for_summary,
                turn_for_memory,
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as mem_err:
            # TD1-2: Memory persist is best-effort; suppress expected transport/state errors.
            logger.warning(f"[{thread_id}] Long-term memory persist skipped: {mem_err}")

        # Track metrics
        if node_tracker:
            nodes_executed = node_tracker.execution_order.copy()
        else:
            nodes_executed = []

        success = bool(state.get("response"))
        metrics_collector.track_conversation_turn(thread_id, success, phase_name, nodes_executed)

        # Get execution summary if tracker available
        if node_tracker:
            node_tracker.get_execution_summary(thread_id)

        logger.info(f"[{thread_id}] GENERATE_RESPONSE: Complete")

        if node_tracker:
            node_tracker.track_node_end("generate_response", True, thread_id, state)

        return state

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; generate_response should only fall back on expected transport/state errors.
        error_id = global_error_handler.capture_error(
            e, node_name="generate_response", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] GENERATE_RESPONSE FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("generate_response", False, thread_id)

        # Guaranteed fallback response
        state["response"] = "I'm here to help you discover great companies and opportunities! What would you like to explore?"
        state["response_type"] = "error_fallback"

        # Ensure messages are updated
        if state.get("response"):
            messages = state.get("messages", [])
            messages.append(AIMessage(content=state["response"]))
            state["messages"] = messages

        return state
