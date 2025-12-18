# backend/graph/nodes_v3/generate_response.py
"""
Composite Node 7: GENERATE RESPONSE

Generate NL response + panel_data + telemetry.

Merges: enrichment + response_generation + feedback
LLM: Gemini Flash (for response generation)

Orchestration Only - thin wrapper that calls domain functions.

Logic previously in:
- graph/nodes/enrichment.py -> domains/response (enrich_results)
- graph/nodes/response.py -> domains/response (generate_contextual_response)
- graph/nodes/feedback.py -> domains/response (process_feedback)
"""

from graph.state import ConversationState, ConversationPhase
from langchain_core.messages import AIMessage
from typing import Dict, Any
import logging

# Phase 4: Import from domains/ (re-exports from original locations)
from domains.response import enrich_results, generate_contextual_response, process_feedback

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
        query_results = state.get("query_results", {})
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

        if needs_enrichment:
            if existing_enriched:
                logger.info(f"[{thread_id}]   Re-enriching: companies changed ({len(existing_enriched)} -> {len(companies)})")
                # Clear stale enriched results before re-enriching
                state["enriched_results"] = []
            logger.info(f"[{thread_id}]   Enriching {len(companies)} companies")
            state = await enrich_results(state)
            enriched = state.get("enriched_results", [])
            logger.info(f"[{thread_id}]   Enriched: {len(enriched)} companies")

        # Step 2: Generate response (LLM call)
        state = await generate_contextual_response(state)

        response = state.get("response", "")
        logger.info(f"[{thread_id}]   Response: {len(response)} chars")

        # Step 3: Process feedback and metrics
        context = state.get("conversation_context", {})
        phase = context.get("conversation_phase", ConversationPhase.GREETING)
        phase_name = phase.value if hasattr(phase, 'value') else str(phase)

        state = await process_feedback(state)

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

    except Exception as e:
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
