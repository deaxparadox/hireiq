# backend/graph/nodes_v3/execute_search.py
"""
Composite Node 4: EXECUTE SEARCH

Multi-strategy search cascade + context update + tiering.

Merges: search + post_search_context + tiering
LLM: Gemini Flash (grounded search fallback)

Orchestration Only - thin wrapper that calls domain functions.

Logic previously in:
- graph/nodes/search/ -> domains/search (FACADE - implementation not moved)
- graph/nodes/search/post_context.py -> domains/search (update_search_context_after_search)

Tiering (added 2024-12-24):
- Applies Tier A/B/C to companies AFTER search, BEFORE context update
- Ensures tiered companies are in state BEFORE response generation
- Uses services/company_tiering_service.py (single shared contract)

DB-First Policy (added 2024-12-26):
- Chat: query-driven → DB A/B first; if DB < N, supplement with LLM Tier C; if DB empty, Tier C only.
- Matches: profile-driven → strict industry → DB A/B only; Tier C only if DB empty.
- Save/heart button is DISABLED for Tier C companies (only verified companies can be saved).

Note: Search is the largest subsystem and is NOT physically moved in this refactor.
domains/search/ is a thin facade re-exporting from graph/nodes/search/.
"""

from graph.state import ConversationState
from typing import Dict, Any
import logging

# Phase 4: Import from domains/ (facade re-exports from original locations)
from domains.search import search_companies_supabase, update_search_context_after_search

# Import tiering service (single shared contract)
from services.company_tiering_service import compute_company_tiers, MatchingContext

# Import error handling
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)


async def _apply_tiering(
    state: ConversationState,
    companies: list,
    thread_id: str
) -> list:
    """
    Apply Tier A/B/C to companies using the shared tiering service.

    This is the ONLY place chat-derived companies get tiered.
    Uses origin="chat" since this is in the chat search pipeline.

    Args:
        state: Current conversation state
        companies: List of companies from search
        thread_id: Thread ID for logging

    Returns:
        List of tiered companies (A -> B -> C order)
    """
    try:
        # Build matching context for tiering (origin="chat" for chat pipeline)
        context = state.get("conversation_context", {})
        profile = state.get("profile", {})
        search_context = context.get("search_context", {})

        matching_context: MatchingContext = {
            "origin": "chat",
            "query": search_context.get("query", state.get("current_message", "")),
            "intent": search_context.get("intent"),
            "filters": search_context.get("filters", {}),
            "user_profile": profile
        }

        # Compute tiers using the shared service (same as browse endpoint)
        tiered_companies = await compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            max_companies=10  # Chat panel limit
        )

        # Log tier distribution
        tier_a = sum(1 for c in tiered_companies if c.get("tier") == "A")
        tier_b = sum(1 for c in tiered_companies if c.get("tier") == "B")
        tier_c = sum(1 for c in tiered_companies if c.get("tier") == "C")
        logger.info(f"[{thread_id}] Tier distribution: A={tier_a}, B={tier_b}, C={tier_c}")

        # ======================================================================
        # POST-TIERING INVARIANT CHECK: company_id → never tier=C or source=llm
        # ======================================================================
        for company in tiered_companies:
            cid = company.get("company_id") or company.get("id")
            if cid:
                # INVARIANT: DB company cannot have source=llm or tier=C
                if company.get("source") == "llm":
                    logger.error(
                        f"[{thread_id}] 🚨 INVARIANT VIOLATION: DB company {company.get('name')} "
                        f"has source='llm' (expected 'db')"
                    )
                    assert False, f"INVARIANT VIOLATION: DB company {company.get('name')} has source='llm'"

                if company.get("tier") == "C":
                    logger.error(
                        f"[{thread_id}] 🚨 INVARIANT VIOLATION: DB company {company.get('name')} "
                        f"has tier='C' (expected 'A' or 'B')"
                    )
                    assert False, f"INVARIANT VIOLATION: DB company {company.get('name')} has tier='C'"

                logger.info(
                    f"[{thread_id}] ✅ TIERING INVARIANT: {company.get('name')} "
                    f"tier={company.get('tier')}, source={company.get('source')}, id={cid}"
                )

        return tiered_companies

    except Exception as e:
        logger.error(f"[{thread_id}] Tiering failed: {e}, returning untiered companies")
        # Fallback: Add default tier fields to avoid breaking downstream
        for c in companies:
            if "tier" not in c:
                c["tier"] = "C" if not (c.get("id") or c.get("company_id")) else "B"
                c["is_verified"] = bool(c.get("id") or c.get("company_id"))
                c["has_matching_jobs"] = False
                c["matching_job_count"] = 0
                c["source"] = "db" if c.get("id") or c.get("company_id") else "llm"
                c["origin"] = "chat"
        return companies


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
        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Running search strategies")

        # Step 1: Execute search (call existing function)
        state = await search_companies_supabase(state)

        query_results = state.get("query_results", {})
        companies = query_results.get("companies", [])
        logger.info(f"[{thread_id}]   Search found: {len(companies)} companies")

        # Step 2: Apply Tier A/B/C to companies (BEFORE context update)
        # This ensures tiered companies are in state for all downstream consumers:
        # - response generation (panel_data)
        # - saved companies flow
        # Uses the SAME tiering service as /api/companies/browse (single contract)
        if companies:
            tiered_companies = await _apply_tiering(state, companies, thread_id)

            # ======================================================================
            # DB-FIRST: Prioritize Tier A/B (DB-backed), supplement with Tier C
            # ======================================================================
            MIN_RESULTS = 10

            # Separate by tier (already ordered A -> B -> C from tiering service)
            tier_ab = [c for c in tiered_companies if c.get("tier") in ("A", "B")]
            tier_c = [c for c in tiered_companies if c.get("tier") == "C"]

            if tier_ab:
                # DB has matches - use Tier A/B first
                final_companies = tier_ab[:MIN_RESULTS]

                # If we need more, supplement with Tier C (LLM exploration)
                if len(final_companies) < MIN_RESULTS and tier_c:
                    needed = MIN_RESULTS - len(final_companies)
                    final_companies.extend(tier_c[:needed])
                    logger.info(
                        f"[{thread_id}] 🎯 DB-FIRST: {len(tier_ab)} Tier A/B + "
                        f"{min(needed, len(tier_c))} Tier C supplement"
                    )
                else:
                    logger.info(
                        f"[{thread_id}] 🎯 DB-FIRST: {len(final_companies)} Tier A/B "
                        f"(skipped {len(tier_c)} Tier C)"
                    )
            elif tier_c:
                # DB empty - fallback to Tier C only
                final_companies = tier_c[:MIN_RESULTS]
                logger.warning(
                    f"[{thread_id}] ⚠️ DB empty, using {len(final_companies)} Tier C fallback"
                )
            else:
                final_companies = []

            # Update query_results with final ordered companies
            state["query_results"]["companies"] = final_companies
            logger.info(f"[{thread_id}]   Tiering applied: {len(final_companies)} companies")

        # Step 3: Update context with search results (call existing function)
        state = await update_search_context_after_search(state)

        context = state.get("conversation_context", {})
        shown = len(context.get("shown_companies", []))
        logger.info(f"[{thread_id}]   Context updated: {shown} shown_companies")

        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Complete")

        if node_tracker:
            node_tracker.track_node_end("execute_search", True, thread_id, state)

        return state

    except Exception as e:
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
