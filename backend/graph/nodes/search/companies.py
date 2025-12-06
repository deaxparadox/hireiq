# backend/graph/nodes/search/companies.py
"""
Company Search Module

Handles Supabase-based company searches with multi-strategy execution:
- Exact match
- Fuzzy search
- Semantic search
- LLM-generated fallback
- Optional job verification (Serper.dev)

This module wraps the existing search_legacy.py functions for clean separation.
"""

import logging
from typing import Dict, Any, List

from graph.state import ConversationState
from config.settings import settings

logger = logging.getLogger(__name__)

# Import from the existing search_legacy.py
from graph.nodes.search.legacy import (
    # Context gathering
    _gather_search_context as gather_search_context,
    _build_search_parameters as build_search_parameters,
    # Multi-strategy search execution
    _execute_multi_strategy_search_simplified,
    _post_process_search_results,
    # Utility functions
    _test_database_connection,
    _log_search_context,
    _log_search_completion,
)


async def search_companies(
    state: ConversationState,
    search_context: Dict[str, Any],
    search_params: Dict[str, Any],
    thread_id: str
) -> Dict[str, Any]:
    """
    Execute company search using multi-strategy approach.

    This is the main entry point for company search, called by the
    parallel_search_node orchestrator.

    Args:
        state: Current conversation state
        search_context: Gathered search context
        search_params: Built search parameters
        thread_id: Thread ID for logging

    Returns:
        Dict with companies list and metadata
    """
    logger.info(f"[{thread_id}] Executing company search")

    try:
        # Test database connection
        database_status = await _test_database_connection(thread_id)

        # Log context for debugging
        _log_search_context(search_context, thread_id)

        # Execute multi-strategy search
        search_results = await _execute_multi_strategy_search_simplified(
            search_params, search_context, thread_id, database_status, state
        )

        # Post-process results
        processed_results = await _post_process_search_results(
            search_results, search_params, search_context, thread_id
        )

        companies = processed_results.get("companies", [])
        logger.info(f"[{thread_id}] Company search complete: {len(companies)} companies")

        # Optional: Verify which companies have active job openings
        # BUG FIX: Check BOTH enable_job_verification AND enable_grounded_job_verification flags
        # When both are False, skip verification entirely and return all companies
        if settings.enable_job_verification and settings.enable_grounded_job_verification and companies:
            logger.info(f"[{thread_id}] Job verification enabled - verifying {len(companies)} companies")

            try:
                # Use grounded search pipeline (fetches real job pages)
                from services.grounded_job_service import grounded_job_service

                # Verify jobs for all found companies
                companies_with_jobs = await grounded_job_service.verify_companies_have_jobs(
                    companies=companies,
                    search_context=search_context,
                    thread_id=thread_id
                )

                # If too few companies have jobs, we might want to expand the search
                # For now, we just return what we found and log a warning
                if len(companies_with_jobs) < settings.min_companies_with_jobs:
                    logger.warning(
                        f"[{thread_id}] Only {len(companies_with_jobs)}/{len(companies)} companies "
                        f"have matching jobs (threshold: {settings.min_companies_with_jobs}). "
                        f"Consider expanding search or relaxing filters."
                    )

                # Update processed results with job-verified companies
                processed_results["companies"] = companies_with_jobs
                processed_results["job_verification_applied"] = True
                processed_results["original_company_count"] = len(companies)
                processed_results["verified_company_count"] = len(companies_with_jobs)

                logger.info(
                    f"[{thread_id}] Job verification complete: "
                    f"{len(companies_with_jobs)}/{len(companies)} companies have matching jobs"
                )

            except Exception as job_error:
                # Job verification is optional - don't fail the entire search if it errors
                logger.error(f"[{thread_id}] Job verification failed: {job_error}", exc_info=True)
                logger.warning(f"[{thread_id}] Continuing without job verification")
                # Return original results without job filtering
                processed_results["job_verification_applied"] = False
                processed_results["job_verification_error"] = str(job_error)
        else:
            # Job verification not enabled or no companies to verify
            if not settings.enable_job_verification:
                logger.info(f"[{thread_id}] Job verification disabled (ENABLE_JOB_VERIFICATION=False)")
            elif not settings.enable_grounded_job_verification:
                logger.info(f"[{thread_id}] Grounded job verification disabled (ENABLE_GROUNDED_JOB_VERIFICATION=False)")
            processed_results["job_verification_applied"] = False

        return processed_results

    except Exception as e:
        logger.error(f"[{thread_id}] Company search error: {e}", exc_info=True)
        return {
            "companies": [],
            "success": False,
            "error": str(e)
        }


__all__ = [
    "search_companies",
    "gather_search_context",
    "build_search_parameters",
]
