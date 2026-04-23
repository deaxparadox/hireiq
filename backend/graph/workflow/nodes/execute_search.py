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
- Uses raw_fields (same as /browse) — no sticky context in search input
- Explicit fields from THIS turn's extraction only (no accumulated anchors)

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

# Context update (post-search)
from graph.components.search.post_context import update_search_context_after_search

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


def _build_explicit_fields_from_state(state: ConversationState, thread_id: str) -> Set[str]:
    """
    Extract explicit_fields from THIS turn's extraction only.

    Sticky context (previous turns) is intentionally excluded so that
    search behaves statelessly — same as /browse.  Context memory for
    "show me more" / "what about healthcare?" is handled by the routing
    node, not here.
    """
    extraction_metadata = state.get("extraction_metadata", {})
    explicit_fields_dict = extraction_metadata.get("explicit_fields", {})

    explicit_fields: Set[str] = set()
    for field_name, is_explicit in explicit_fields_dict.items():
        if is_explicit:
            explicit_fields.add(field_name)

    logger.info(f"[{thread_id}] Explicit fields (this turn only): {explicit_fields}")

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
        # STEP 1: Build CoreSearchInput from extracted_fields (this turn only)
        # Uses raw_fields path (same as /browse) so core_search_service
        # runs its own L1 normalization — no sticky context contamination.
        # ======================================================================
        extracted_fields = state.get("extracted_fields", {})
        profile = state.get("profile", {})
        metadata = state.get("extraction_metadata", {})
        intent = metadata.get("intent", "")

        # Chat search profile: only include fields needed for SCORING,
        # not for field resolution. The normalizer resolves fields from
        # extracted_fields and search_context — NOT from profile.
        profile_for_search = {
            "id": profile.get("id"),
            "skills": profile.get("resume_skills", []),
            "languages": profile.get("working_language_pref", []),
            "career_level": profile.get("experience_level"),
            "visa_sponsorship": profile.get("visa_sponsorship"),
            "work_arrangement": profile.get("work_arrangement"),
            "target_location": profile.get("target_location"),
        }
        # target_role and target_industry are INTENTIONALLY excluded.
        # For chat, the search should find what the user ASKED for,
        # not what their profile says. If the user wants their profile
        # matches, they use the /browse (Matches) page.

        explicit_fields = _build_explicit_fields_from_state(state, thread_id)

        raw_fields = {}
        FIELD_KEYS = [
            "target_industry", "target_role", "location", "skills",
            "visa_sponsorship", "career_level", "languages", "work_arrangement",
        ]

        # "Show me more": rebuild raw_fields from previous search_context
        # so the same search runs again (minus already-shown companies).
        if intent == "get_more_results":
            from core.search_context import get_search_context
            prev_ctx = get_search_context(state)
            if not prev_ctx.is_empty():
                _ctx_map = {
                    "target_industry": prev_ctx.industry,
                    "target_role": prev_ctx.role,
                    "location": prev_ctx.location,
                    "skills": prev_ctx.skills,
                    "visa_sponsorship": prev_ctx.visa_sponsorship,
                }
                for k, v in _ctx_map.items():
                    if v:
                        raw_fields[k] = v
                logger.info(f"[{thread_id}]   get_more_results: rebuilt raw_fields from search_context: {list(raw_fields.keys())}")

        for key in FIELD_KEYS:
            val = extracted_fields.get(key)
            if val and key not in raw_fields:
                raw_fields[key] = val

        # Collect shown company IDs to exclude from re-search
        exclude_ids: Set[str] = set()
        if intent == "get_more_results":
            context = state.get("conversation_context", {})
            for c in context.get("shown_companies", []):
                cid = str(c.get("id") or c.get("company_id") or "")
                if cid:
                    exclude_ids.add(cid)
            if exclude_ids:
                logger.info(f"[{thread_id}]   get_more_results: excluding {len(exclude_ids)} shown companies")

        search_input = CoreSearchInput(
            raw_fields=raw_fields,
            explicit_fields=explicit_fields,
        )

        logger.info(f"[{thread_id}]   raw_fields (from extraction): {list(raw_fields.keys())}")
        logger.info(f"[{thread_id}]   explicit_fields: {explicit_fields}")

        # ======================================================================
        # STEP 2: Call unified search pipeline
        # L1 normalization now happens inside core_search_service (raw_fields path)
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
            thread_id=thread_id,
            exclude_ids=exclude_ids,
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

        search_ctx = SearchContext(
            industry=raw_fields.get("target_industry"),
            location=raw_fields.get("location"),
            role=raw_fields.get("target_role"),
            company_type=extracted_fields.get("target_company_type"),
            skills=raw_fields.get("skills", []),
            turn_number=state.get("turn_count", 0),
            source="execute_search"
        )

        # Always persist search context (even partial) for returning-user detection
        set_search_context(state, search_ctx)
        logger.info(f"[{thread_id}]   search_context PERSISTED: industry={search_ctx.industry}, location={search_ctx.location}")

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
