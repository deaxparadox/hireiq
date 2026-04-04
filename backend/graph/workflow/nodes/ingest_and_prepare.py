# backend/graph/nodes_v3/ingest_and_prepare.py
"""
Composite Node 1: INGEST AND PREPARE

Entry point - user identification and state initialization.

Merges: check_user + clear_turn_state
LLM: None

Orchestration Only - thin wrapper that calls services.

Architecture (2025-01-04):
- UserService: Stateless user management (services/user_service.py)
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# Service imports (stateless business logic)
from services.user.user_service import get_user_service

# Import metrics and error handling
from core.metrics import metrics_collector
from middleware.error_handler import global_error_handler

# Import workflow monitor for SSE
from utils.workflow_monitor import track_node

logger = logging.getLogger(__name__)


async def ingest_and_prepare_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 1: Entry point - user identification and state initialization.

    Flow:
    1. Start workflow tracking
    2. Check if returning user, load profile
    3. Clear turn-scoped state fields
    4. Return state with routing hint (greeting vs process)

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with user info and cleared turn state
    """
    thread_id = state.get("thread_id", "unknown")

    # Track node start if tracker provided
    if node_tracker:
        node_tracker.start_workflow(thread_id)
        node_tracker.track_node_start("ingest_and_prepare", thread_id)

    try:
        logger.info(f"[{thread_id}] INGEST_AND_PREPARE: Starting")

        # Story 14: load cross-session semantic facts + recent session summaries
        uid = state.get("user_id")
        if uid:
            try:
                from graph.store import get_user_memory

                memory = await get_user_memory(uid)
                if memory:
                    state["user_fact_sheet"] = await memory.get_all_semantic()
                    state["previous_sessions"] = await memory.get_recent_session_summaries(limit=3)
                else:
                    state["user_fact_sheet"] = {}
                    state["previous_sessions"] = []
            except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as mem_err:
                # TD1-2: Avoid blind exception handling; long-term memory is optional and should degrade on expected dependency/shape errors.
                logger.warning(f"[{thread_id}] Long-term memory load skipped: {mem_err}")
                state["user_fact_sheet"] = {}
                state["previous_sessions"] = []

            # CI-2: Load active user preferences from database
            try:
                from utils.db_auth import db_auth_manager
                
                prefs_result = db_auth_manager.supabase.table("user_preferences").select(
                    "preference_type, category, value, sentiment, company_id, reason"
                ).eq("user_id", uid).eq("is_active", True).execute()
                
                state["user_preferences"] = prefs_result.data or []
                if prefs_result.data:
                    logger.info(f"[{thread_id}] CI-2: Loaded {len(prefs_result.data)} active preference(s)")
            except Exception as pref_err:
                logger.warning(f"[{thread_id}] Preference loading skipped: {pref_err}")
                state["user_preferences"] = []
        else:
            state["user_fact_sheet"] = {}
            state["previous_sessions"] = []
            state["user_preferences"] = []

        # Get user service
        user_service = get_user_service()

        # Step 1: Check user status via UserService
        metrics_collector.track_conversation_start(thread_id)
        user_result = await user_service.check_user_status(
            current_message=state.get("current_message", ""),
            profile=state.get("profile", {}),
            messages=state.get("messages", []),
            conversation_context=state.get("conversation_context", {}),
            thread_id=thread_id,
            # Pass canonical search_context (v6.0) for returning user detection
            search_context=state.get("search_context")
        )

        # Update state with user status results
        state["is_returning_user"] = user_result.is_returning_user
        if user_result.user_greeting:
            state["user_greeting"] = user_result.user_greeting

        # Step 2: Check if we should skip to greeting response
        if user_result.skip_to_response:
            logger.info(f"[{thread_id}] INGEST_AND_PREPARE: User greeting detected, skipping to response")
            state["_skip_to_response"] = True
            if node_tracker:
                node_tracker.track_node_end("ingest_and_prepare", True, thread_id, state)
            return state

        # Step 3: Clear turn-scoped state via UserService
        clear_result = await user_service.clear_turn_state(
            routing_decision=state.get("routing_decision", {}),
            extraction_metadata=state.get("extraction_metadata", {}),
            enriched_results=state.get("enriched_results", []),
            query_results=state.get("query_results"),
            panel_data=state.get("panel_data"),
            response=state.get("response", ""),
            clarification_needed=state.get("clarification_needed"),
            thread_id=thread_id
        )

        # Apply cleared state
        if not clear_result.state_preserved:
            state["enriched_results"] = clear_result.enriched_results
            state["query_results"] = clear_result.query_results
            state["panel_data"] = clear_result.panel_data
            state["response"] = clear_result.response
            state["clarification_needed"] = clear_result.clarification_needed
            if clear_result.fields_cleared:
                logger.info(f"[{thread_id}] Cleared: {', '.join(clear_result.fields_cleared)}")
        else:
            logger.info(f"[{thread_id}] Preserved search state ({clear_result.preserve_reason})")

        state["_skip_to_response"] = False
        logger.info(f"[{thread_id}] INGEST_AND_PREPARE: Complete")

        if node_tracker:
            node_tracker.track_node_end("ingest_and_prepare", True, thread_id, state)

        return state

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ingest_and_prepare should only fall back on expected transport/state errors.
        error_id = global_error_handler.capture_error(
            e, node_name="ingest_and_prepare", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] INGEST_AND_PREPARE FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("ingest_and_prepare", False, thread_id)

        # Graceful fallback
        state["is_returning_user"] = False
        state["_skip_to_response"] = False
        return state
