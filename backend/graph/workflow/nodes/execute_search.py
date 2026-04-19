# backend/graph/nodes_v3/execute_search.py
"""
Composite Node 4: EXECUTE SEARCH

Multi-strategy search cascade + context update + tiering.

Merges: search + post_search_context + tiering
LLM: Gemini Flash (grounded search fallback)

Orchestration Only - thin wrapper that calls domain functions.

UPDATED (2025-01-05): Unified Pipeline with /browse
- Now uses SAME tiering logic as /browse via job_matching_service.py
- Passes explicit_fields for HARD MUST filtering (visa, career_level, etc.)
- Explicit fields extracted from extraction_metadata + sticky_context.explicit_when_set

Tiering (2024-12-24, updated 2025-01-05):
- Applies Tier A/B/C to companies AFTER search, BEFORE context update
- Tier A = has matching jobs (score >= 2) AFTER hard MUST filtering
- Tier B = has jobs but none match
- Tier C = no jobs or company not in DB
- Uses services/job_matching_service.py (SAME as /browse)

HARD MUST Filtering (2025-01-05):
- If visa is EXPLICIT and user wants visa → jobs without visa are EXCLUDED
- If career_level is EXPLICIT → incompatible level jobs are EXCLUDED
- This ensures explicit constraints are enforced, not just scored

DB-First Policy (2024-12-26):
- Chat: query-driven → DB A/B first; if DB < N, supplement with LLM Tier C
- Matches: profile-driven → strict industry → DB A/B only
- Save/heart button is DISABLED for Tier C companies

Unified Pipeline Guarantee:
> Both /chat and /browse use the identical retrieval, scoring, boosting, and sorting pipeline.
> Differences between modes are limited to input shaping and post-processing.
> No forked ranking logic exists.
"""

from graph.state import ConversationState
from typing import Dict, Any, Set
import asyncio
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# UNIFIED SEARCH: Single source of truth for both /chat and /browse
from services.search.core_search_service import execute_core_search, CoreSearchInput
# Story 7: pass only Candidate + SearchBrief to search (never PrivateFactSheet)
from models.profile import get_candidate_and_brief_from_profile

# Context update (post-search)
from graph.components.search.post_context import update_search_context_after_search

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


def _build_explicit_fields_from_state(state: ConversationState, thread_id: str) -> Set[str]:
    """
    Extract explicit_fields from conversation state.

    Sources:
    1. extraction_metadata.explicit_fields - what user said THIS turn
    2. sticky_context.explicit_when_set - anchored fields from previous turns

    Returns:
        Set of field names that are explicitly set (MUST constraints for tiering)
    """
    extraction_metadata = state.get("extraction_metadata", {})
    active_context = state.get("active_context", {})
    sticky_context = active_context.get("sticky_context", {})

    # Get explicit fields from extraction (this turn's explicit mentions)
    explicit_fields_dict = extraction_metadata.get("explicit_fields", {})
    # Get anchored explicit fields (from previous turns, but were explicit when set)
    explicit_when_set = sticky_context.get("explicit_when_set", {})

    # Build explicit_fields set: fields that are True in either source
    explicit_fields: Set[str] = set()
    for field_name, is_explicit in explicit_fields_dict.items():
        if is_explicit:
            explicit_fields.add(field_name)
    for field_name, is_explicit in explicit_when_set.items():
        if is_explicit:
            explicit_fields.add(field_name)

    logger.info(f"[{thread_id}] 🎯 Explicit fields: {explicit_fields}")
    logger.info(f"[{thread_id}]   - From extraction (this turn): {[k for k,v in explicit_fields_dict.items() if v]}")
    logger.info(f"[{thread_id}]   - From anchor (previous turns): {[k for k,v in explicit_when_set.items() if v]}")

    return explicit_fields


async def execute_search_node(
    state: ConversationState,
    node_tracker: Any = None
) -> ConversationState:
    """
    Composite Node 4: Multi-strategy search cascade + context update.

    Flow:
    1. Execute multi-strategy search (exact, fuzzy, semantic, grounded)
    2. Update conversation_context["shown_companies"]
    3. Always proceed to enrichment

    Args:
        state: Current conversation state
        node_tracker: Optional NodeTracker instance for execution tracking

    Returns:
        Updated state with search results and updated context
    """
    thread_id = state.get("thread_id", "unknown")

    if node_tracker:
        node_tracker.track_node_start("execute_search", thread_id)

    try:
        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Using unified core_search_service")

        # ======================================================================
        # STEP 1: Build CoreSearchInput from conversation state
        # /chat path uses pre-normalized fields from extract_and_normalize node
        # ======================================================================
        normalized_fields = state.get("normalized_fields", {})
        normalized_keys = dict(state.get("normalized_keys", {}) or {})
        # Story 4: location keys are no longer part of search contract.
        normalized_keys.pop("location", None)
        profile = state.get("profile", {})
        # Story 7: search/tiering receive only Candidate + SearchBrief (never PrivateFactSheet)
        profile_for_search = get_candidate_and_brief_from_profile(profile)

        # Extract explicit_fields from state (MUST constraints for tiering)
        explicit_fields = _build_explicit_fields_from_state(state, thread_id)

        # Build search input
        search_input = CoreSearchInput(
            normalized_fields=normalized_fields,
            normalized_keys=normalized_keys,
            explicit_fields=explicit_fields
        )

        logger.info(f"[{thread_id}]   Normalized fields: {list(normalized_fields.keys())}")
        logger.info(f"[{thread_id}]   Normalized keys: {list(normalized_keys.keys())}")

        # ======================================================================
        # STEP 1.5: Layer 1 — produce NormalizedContext (non-breaking)
        # Runs alongside old code; stored on state for future layers.
        # ======================================================================
        try:
            from services.search.normalizer import normalize as l1_normalize

            normalized_context = await l1_normalize(
                mode="chat",
                normalized_fields=normalized_fields,
                normalized_keys=normalized_keys,
                extracted_fields=state.get("extracted_fields", {}),
                extraction_metadata=state.get("extraction_metadata", {}),
                normalization_metadata=state.get("normalization_metadata", {}),
                raw_extractions=state.get("raw_extractions", []),
                user_profile=profile_for_search,
                explicit_fields=explicit_fields,
                thread_id=thread_id,
            )
            state["normalized_context"] = normalized_context
            search_input.normalized_context = normalized_context
            logger.info(f"[{thread_id}]   L1 NormalizedContext: industry={normalized_context.industry.value}, role={normalized_context.role.value}")
        except Exception as e:
            logger.warning(f"[{thread_id}]   L1 normalize() failed (non-breaking): {e}")

        # ======================================================================
        # STEP 2: Call unified search pipeline
        # SAME function as /browse - single source of truth
        # Profile fallback merge happens inside core_search_service
        # CI-2: Pass user_preferences for scoring adjustments
        # ======================================================================
        result = await execute_core_search(
            search_input=search_input,
            mode="chat",
            user_profile=profile_for_search,
            user_preferences=state.get("user_preferences", []),  # CI-2: For preference-based exclusions
            limit=10,
            thread_id=thread_id
        )

        # ======================================================================
        # STEP 3: Update state with search results
        # ======================================================================
        if result.success:
            # Store tiered companies in query_results
            # TRANSPARENCY (GPT 5.2): Include profile_fallback metadata
            state["query_results"] = {
                "companies": result.companies,
                "success": True,
                "apply_now_distribution": result.apply_now_distribution,
                "retrieval_metadata": result.retrieval_metadata,
                # Profile fallback transparency (GPT 5.2)
                "profile_fallback_used": result.profile_fallback_used,
                "profile_fallback_fields": result.profile_fallback_fields
            }
            ad = result.apply_now_distribution
            logger.info(
                f"[{thread_id}]   Search complete: {len(result.companies)} companies "
                f"(role_match={ad.get('role_match', 0)}, skills_match={ad.get('skills_match', 0)})"
            )
            if result.profile_fallback_used:
                logger.info(f"[{thread_id}]   Profile fallback used for: {result.profile_fallback_fields}")
        else:
            state["query_results"] = {
                "companies": [],
                "success": False,
                "error": result.error
            }
            logger.error(f"[{thread_id}]   Search failed: {result.error}")

        # ======================================================================
        # STEP 4: PERSIST search_context for returning user detection
        # CRITICAL: This ensures search parameters survive browser close/reopen
        # Must happen AFTER search completes, using actual search parameters
        # ======================================================================
        from core.search_context import SearchContext, set_search_context

        # Build SearchContext from the normalized fields that were used for search
        search_ctx = SearchContext(
            industry=normalized_fields.get("target_industry"),
            location=normalized_fields.get("location"),
            role=normalized_fields.get("current_role"),
            company_type=normalized_fields.get("target_company_type"),
            skills=normalized_fields.get("target_skills", []),
            turn_number=state.get("turn_count", 0),
            source="execute_search"
        )

        # Only persist if we have meaningful search parameters
        if search_ctx.industry or search_ctx.location or search_ctx.role:
            set_search_context(state, search_ctx)
            logger.info(f"[{thread_id}]   ✅ search_context PERSISTED: industry={search_ctx.industry}, location={search_ctx.location}")

        # ======================================================================
        # STEP 5: Update context with shown companies
        # ======================================================================
        state = await update_search_context_after_search(state)

        context = state.get("conversation_context", {})
        shown = len(context.get("shown_companies", []))
        logger.info(f"[{thread_id}]   Context updated: {shown} shown_companies")

        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Complete")

        if node_tracker:
            node_tracker.track_node_end("execute_search", True, thread_id, state)

        return state

    except (PostgrestAPIError, httpx.HTTPError, asyncio.TimeoutError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; execute_search should only fall back on expected DB/transport/state errors.
        error_id = global_error_handler.capture_error(
            e, node_name="execute_search", thread_id=thread_id
        )
        logger.error(f"[{thread_id}] EXECUTE_SEARCH FAILED: {error_id} - {e}")

        if node_tracker:
            node_tracker.track_node_end("execute_search", False, thread_id)

        # Empty search results
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "success": False
        }
        return state
