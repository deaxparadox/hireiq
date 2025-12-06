# backend/graph/nodes/search/__init__.py
"""
Parallel Search Orchestrator

Executes company, recruiter, and event searches in parallel using asyncio.gather.
This module provides:
- Clean separation of search types into dedicated modules
- Parallel execution for improved performance (~40% faster)
- Unified result merging and state updates
- Intent-based search selection

Architecture:
    hybrid_routing → parallel_search_node
                          │
           ┌──────────────┼──────────────┐
           ▼              ▼              ▼
    search_companies  search_recruiters  search_events
           │              │              │
           └──────────────┼──────────────┘
                          ▼
                   merge_results → state
"""

import asyncio
import logging
import time
from typing import Dict, Any, List

from graph.state import ConversationState
from core.metrics import track_node_execution

logger = logging.getLogger(__name__)

# Import individual search modules
from graph.nodes.search.companies import (
    search_companies,
    gather_search_context,
    build_search_parameters,
)
from graph.nodes.search.recruiters import (
    search_recruiters,
    extract_industries_for_recruiter_search,
)
from graph.nodes.search.events import (
    search_events,
)


# ============================================
# PARALLEL SEARCH ORCHESTRATOR
# ============================================

@track_node_execution("parallel_search")
async def parallel_search_node(state: ConversationState) -> ConversationState:
    """
    Execute all relevant searches in parallel based on intent.

    This is the main entry point for the search node in the workflow.
    It determines which searches to run based on the extraction/routing
    and executes them concurrently using asyncio.gather.

    Args:
        state: Current conversation state

    Returns:
        Updated state with search results (companies, recruiters, events)
    """
    thread_id = state.get("thread_id", "unknown")
    search_start_time = time.time()

    logger.info(f"\n{'='*80}")
    logger.info(f"PARALLEL SEARCH ORCHESTRATOR")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    try:
        # CRITICAL FIX: Fetch fresh profile from database for authenticated users
        # This ensures search parameter fallbacks use current database values (not stale state)
        user_id = state.get("user_id")
        authenticated = state.get("authenticated", False)

        if authenticated and user_id:
            try:
                from utils.db_auth import get_user_profile
                fresh_profile = await get_user_profile(user_id)
                if fresh_profile:
                    state["profile"] = fresh_profile
                    logger.info(f"[{thread_id}] 🔄 Refreshed profile from database: {len(fresh_profile)} fields")
                    logger.info(f"[{thread_id}] 📍 Profile target_location: {fresh_profile.get('target_location')}")
                else:
                    logger.warning(f"[{thread_id}] ⚠️ No profile found in database for user {user_id}")
            except Exception as e:
                logger.warning(f"[{thread_id}] ⚠️ Failed to fetch fresh profile: {e}")
        else:
            logger.info(f"[{thread_id}] 👤 No authentication - using conversation state profile")

        # Determine which searches to execute based on state
        search_flags = _determine_search_flags(state)

        logger.info(f"[{thread_id}] Search flags: {search_flags}")

        # Gather context for searches
        search_context = gather_search_context(state)
        search_params = build_search_parameters(search_context, state, thread_id)

        # Build list of search tasks based on flags
        tasks = []
        task_names = []

        if search_flags.get("search_companies", True):
            tasks.append(_execute_company_search(state, search_context, search_params, thread_id))
            task_names.append("companies")

        if search_flags.get("search_recruiters", True):
            tasks.append(_execute_recruiter_search(state, search_context, thread_id))
            task_names.append("recruiters")

        if search_flags.get("search_events", False):
            tasks.append(_execute_event_search(state, search_context, thread_id))
            task_names.append("events")

        if not tasks:
            logger.warning(f"[{thread_id}] No search tasks to execute")
            return state

        # Execute all searches in parallel
        logger.info(f"[{thread_id}] Executing {len(tasks)} searches in parallel: {task_names}")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        merged_results = _merge_search_results(results, task_names, thread_id)

        # Update state with merged results
        _update_state_with_results(state, merged_results, search_params, thread_id)

        # Log completion
        search_time = time.time() - search_start_time
        logger.info(f"[{thread_id}] Parallel search completed in {search_time:.2f}s")
        logger.info(f"[{thread_id}] Results: {len(merged_results.get('companies', []))} companies, "
                   f"{len(merged_results.get('recruiters', []))} recruiters, "
                   f"{len(merged_results.get('events', []))} events")

        state["search_completed"] = True
        state["workflow_step"] = "search_complete"

        return state

    except Exception as e:
        logger.error(f"[{thread_id}] Parallel search error: {e}", exc_info=True)
        state["query_results"] = {
            "companies": [],
            "recruiters": [],
            "events": [],
            "error": str(e),
            "source": "error"
        }
        return state


def _determine_search_flags(state: ConversationState) -> Dict[str, bool]:
    """
    Determine which searches to execute based on state and intent.

    Returns dict with:
    - search_companies: bool (default True)
    - search_recruiters: bool (default True for company searches)
    - search_events: bool (default False, enabled for event-related queries)
    """
    extracted = state.get("extracted_fields", {})
    intent = extracted.get("intent", "search_companies")
    user_message = state.get("current_message", "").lower()

    flags = {
        "search_companies": True,
        "search_recruiters": True,
        "search_events": False,
    }

    # Check for event-related keywords
    event_keywords = ["event", "conference", "meetup", "networking", "career fair",
                     "job fair", "workshop", "seminar", "webinar"]
    if any(kw in user_message for kw in event_keywords):
        flags["search_events"] = True

    # If specifically asking for recruiters only
    if "recruiter" in user_message and "compan" not in user_message:
        flags["search_companies"] = False

    # If specifically asking for events only
    if any(kw in user_message for kw in ["find events", "show events", "upcoming events"]):
        flags["search_companies"] = False
        flags["search_recruiters"] = False
        flags["search_events"] = True

    return flags


async def _execute_company_search(
    state: ConversationState,
    search_context: Dict[str, Any],
    search_params: Dict[str, Any],
    thread_id: str
) -> Dict[str, Any]:
    """Execute company search and return results."""
    try:
        result = await search_companies(state, search_context, search_params, thread_id)
        return {"type": "companies", "data": result}
    except Exception as e:
        logger.error(f"[{thread_id}] Company search failed: {e}")
        return {"type": "companies", "data": [], "error": str(e)}


async def _execute_recruiter_search(
    state: ConversationState,
    search_context: Dict[str, Any],
    thread_id: str
) -> Dict[str, Any]:
    """Execute recruiter search and return results."""
    try:
        industries = extract_industries_for_recruiter_search(search_context, state, thread_id)

        # Get location from profile
        profile = state.get("profile", {})
        countries = _infer_countries_from_profile(profile)

        # Get already-shown recruiter IDs for pagination
        exclude_ids = state.get("shown_recruiter_ids", []) or []

        logger.debug(f"[{thread_id}] Recruiter search - excluding {len(exclude_ids)} already-shown recruiters")

        result = await search_recruiters(
            industries=industries,
            countries=countries,
            limit=5,
            exclude_ids=exclude_ids
        )
        return {"type": "recruiters", "data": result}
    except Exception as e:
        logger.error(f"[{thread_id}] Recruiter search failed: {e}")
        return {"type": "recruiters", "data": [], "error": str(e)}


async def _execute_event_search(
    state: ConversationState,
    search_context: Dict[str, Any],
    thread_id: str
) -> Dict[str, Any]:
    """Execute event search using Grounded Search and return results."""
    try:
        result = await search_events(state, search_context, thread_id)
        return {"type": "events", "data": result}
    except Exception as e:
        logger.error(f"[{thread_id}] Event search failed: {e}")
        return {"type": "events", "data": [], "error": str(e)}


def _infer_countries_from_profile(profile: Dict[str, Any]) -> List[str]:
    """Infer countries to search based on user profile location."""
    user_location = profile.get("location", "").lower()

    if not user_location:
        return ["Netherlands"]  # Default

    if any(term in user_location for term in ["us", "usa", "united states", "america"]):
        return ["United States", "USA"]
    elif any(term in user_location for term in ["uk", "united kingdom", "england", "london"]):
        return ["United Kingdom", "UK"]
    elif any(term in user_location for term in ["germany", "berlin", "munich"]):
        return ["Germany"]
    elif any(term in user_location for term in ["netherlands", "amsterdam", "dutch"]):
        return ["Netherlands"]
    else:
        return ["Netherlands"]  # Default fallback


def _merge_search_results(
    results: List[Any],
    task_names: List[str],
    thread_id: str
) -> Dict[str, Any]:
    """
    Merge results from parallel searches into a unified structure.

    Handles exceptions that may have been returned by asyncio.gather.
    """
    merged = {
        "companies": [],
        "recruiters": [],
        "events": [],
        "success": True,
        "errors": [],
        "job_verification_applied": False  # Default to False
    }

    for i, result in enumerate(results):
        task_name = task_names[i] if i < len(task_names) else f"task_{i}"

        if isinstance(result, Exception):
            logger.error(f"[{thread_id}] Search task '{task_name}' raised exception: {result}")
            merged["errors"].append(f"{task_name}: {str(result)}")
            continue

        if isinstance(result, dict):
            result_type = result.get("type", task_name)
            data = result.get("data", [])

            if result_type == "companies":
                if isinstance(data, dict):
                    merged["companies"] = data.get("companies", [])
                    # Preserve job verification metadata from company search
                    if data.get("job_verification_applied"):
                        merged["job_verification_applied"] = True
                        merged["original_company_count"] = data.get("original_company_count", 0)
                        merged["verified_company_count"] = data.get("verified_company_count", 0)
                else:
                    merged["companies"] = data if isinstance(data, list) else []
            elif result_type == "recruiters":
                merged["recruiters"] = data if isinstance(data, list) else []
            elif result_type == "events":
                merged["events"] = data if isinstance(data, list) else []

            if result.get("error"):
                merged["errors"].append(f"{result_type}: {result['error']}")

    merged["success"] = len(merged["errors"]) == 0

    return merged


def _update_state_with_results(
    state: ConversationState,
    results: Dict[str, Any],
    search_params: Dict[str, Any],
    thread_id: str
) -> None:
    """Update conversation state with search results."""

    # Update query_results
    state["query_results"] = {
        "companies": results.get("companies", []),
        "recruiters": results.get("recruiters", []),
        "events": results.get("events", []),
        "success": results.get("success", True),
        "search_params": search_params,
        "source": "parallel_search"
    }

    # Update shown_companies for reference resolution
    companies = results.get("companies", [])
    if companies:
        state["shown_companies"] = [
            {"name": c.get("name", ""), "id": c.get("id", "")}
            for c in companies[:10]
        ]

    # Update shown_recruiter_ids for pagination (accumulate IDs)
    recruiters = results.get("recruiters", [])
    if recruiters:
        existing_ids = state.get("shown_recruiter_ids", []) or []
        new_ids = [str(r.get("id")) for r in recruiters if r.get("id")]
        state["shown_recruiter_ids"] = existing_ids + new_ids
        logger.debug(f"[{thread_id}] Accumulated {len(new_ids)} new recruiter IDs, total: {len(state['shown_recruiter_ids'])}")

    # Update job verification status in state
    state["job_verification_applied"] = results.get("job_verification_applied", False)

    # Update conversation context with search metadata
    context = state.get("conversation_context", {})
    context["last_search"] = {
        "companies_count": len(results.get("companies", [])),
        "recruiters_count": len(results.get("recruiters", [])),
        "events_count": len(results.get("events", [])),
        "params": search_params,
        "job_verification_applied": results.get("job_verification_applied", False),
    }

    # Add job verification stats if applicable
    if results.get("job_verification_applied"):
        context["last_search"]["original_company_count"] = results.get("original_company_count", 0)
        context["last_search"]["verified_company_count"] = results.get("verified_company_count", 0)

    state["conversation_context"] = context

    logger.info(f"[{thread_id}] State updated with search results")


# ============================================
# BACKWARD COMPATIBILITY - Legacy node function
# ============================================
# This allows the existing workflow to use the new module without changes

async def search_companies_supabase(state: ConversationState) -> ConversationState:
    """
    Legacy entry point for backward compatibility with existing workflow.

    This wraps the new parallel_search_node to maintain compatibility
    with workflow_refactored.py which imports search_companies_supabase.
    """
    return await parallel_search_node(state)


# ============================================
# EXPORTS
# ============================================

__all__ = [
    # Main orchestrator
    "parallel_search_node",
    # Legacy compatibility
    "search_companies_supabase",
    # Individual search functions
    "search_companies",
    "search_recruiters",
    "search_events",
    # Context helpers
    "gather_search_context",
    "build_search_parameters",
    "extract_industries_for_recruiter_search",
]
