"""
Graph Ranking Service

Applies ontology-powered ranking to search results using P→I edge weights.

This module provides a pure function interface for integrating CareerGraphService
ranking into the search pipeline. It:
1. Computes graph scores based on profession→industry relationships
2. Merges scores into company data (non-destructive)
3. Gracefully degrades if profession_key is missing or ontology lookup fails

CRITICAL: This service affects SORT ORDER only, never tier assignment.
Tier assignment (A/B/C) is controlled by CompanyTieringService.

Usage:
    from services.intelligence.graph_ranking import apply_graph_ranking

    ranked_companies = apply_graph_ranking(
        companies=retrieved_companies,
        profession_key="software_developers",
        thread_id="123"
    )

Architecture Note (CODING_STANDARDS.md compliance):
- Pure function: same input → same output
- No hidden state: all dependencies explicit
- Error handling: returns input unchanged on failure
- Structured logging: all operations logged with context
"""

import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GraphRankingResult:
    """
    Result of graph ranking operation.

    Immutable dataclass following CODING_STANDARDS.md Type Safety guidelines.
    """
    companies: List[Dict[str, Any]]
    applied: bool
    profession_key: Optional[str]
    matched_count: int
    reason: str


def apply_graph_ranking(
    companies: List[Dict[str, Any]],
    profession_key: Optional[str],
    thread_id: str = "unknown"
) -> GraphRankingResult:
    """
    Apply ontology-powered ranking to companies using P→I edge weights.

    This is a PURE FUNCTION: same inputs always produce same outputs.
    No hidden state, no side effects beyond logging.

    The graph score represents how well a company's industry aligns with
    the user's profession based on employment distribution data.

    Example:
        profession_key="software_developers"
        company.industry_key="information"
        → score=0.35 (35% of software devs work in IT)
        → why="35% of Software Developers work in Information Technology"

    Args:
        companies: List of company dicts from search retrieval.
                   Must have 'company_id', 'name' or 'company_name', and 'industry_key'.
        profession_key: Canonical profession key (e.g., "software_developers").
                        If None, returns companies unchanged.
        thread_id: For logging correlation.

    Returns:
        GraphRankingResult with:
        - companies: Input companies with graph_score and graph_why fields added
        - applied: True if ranking was applied, False if skipped
        - profession_key: The key used for ranking
        - matched_count: Number of companies that got a graph score
        - reason: Human-readable explanation of what happened

    Guarantees:
        1. Never throws - returns input unchanged on any error
        2. Never modifies tier field - ranking only affects sort order
        3. Never removes companies - all input companies are returned
        4. Idempotent - can be called multiple times safely
    """
    # Early exit if no profession key
    if not profession_key:
        logger.info(f"[{thread_id}] GRAPH_RANKING: Skipped - no profession_key provided")
        return GraphRankingResult(
            companies=companies,
            applied=False,
            profession_key=None,
            matched_count=0,
            reason="No profession_key provided"
        )

    # Early exit if no companies
    if not companies:
        logger.info(f"[{thread_id}] GRAPH_RANKING: Skipped - no companies to rank")
        return GraphRankingResult(
            companies=companies,
            applied=False,
            profession_key=profession_key,
            matched_count=0,
            reason="No companies to rank"
        )

    try:
        # Import here to avoid circular imports and allow mocking
        from services.intelligence.career_graph_service import get_career_graph_service

        graph_service = get_career_graph_service()

        # Resolve LinkedIn industry strings to ontology keys at batch level
        from services.search.ontology_translator import resolve_industry_key

        companies_for_ranking = []
        for company in companies:
            industry_key = resolve_industry_key(company.get("industry"))
            companies_for_ranking.append({
                "company_id": company.get("company_id") or company.get("id", ""),
                "company_name": company.get("name") or company.get("company_name", ""),
                "industry_key": industry_key or "",
            })

        # Call the graph service to rank companies
        ranked = graph_service.rank_companies(
            profession_key=profession_key,
            companies=companies_for_ranking,
            limit=len(companies_for_ranking)
        )

        # Build lookup: company_id → CompanyMatch
        score_lookup = {match.company_id: match for match in ranked}

        # Merge graph scores into original company dicts (non-destructive copy)
        result_companies = []
        matched_count = 0

        for company in companies:
            # Create a shallow copy to avoid mutating input
            company_copy = dict(company)

            company_id = company.get("company_id") or company.get("id", "")
            match = score_lookup.get(company_id)

            if match:
                company_copy["graph_score"] = match.score
                company_copy["graph_why"] = match.why
                matched_count += 1
            else:
                # No graph match - set defaults
                company_copy["graph_score"] = 0.0
                company_copy["graph_why"] = None

            result_companies.append(company_copy)

        logger.info(
            f"[{thread_id}] GRAPH_RANKING: Applied successfully",
            extra={
                "profession_key": profession_key,
                "total_companies": len(companies),
                "matched_count": matched_count,
                "match_rate": f"{(matched_count / len(companies) * 100):.1f}%"
            }
        )

        return GraphRankingResult(
            companies=result_companies,
            applied=True,
            profession_key=profession_key,
            matched_count=matched_count,
            reason=f"Ranked {matched_count}/{len(companies)} companies by {profession_key} industry fit"
        )

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # Non-blocking: return input unchanged on any error
        logger.warning(
            f"[{thread_id}] GRAPH_RANKING: Failed, returning companies unchanged",
            extra={"profession_key": profession_key, "error": str(e)}
        )
        return GraphRankingResult(
            companies=companies,
            applied=False,
            profession_key=profession_key,
            matched_count=0,
            reason=f"Graph ranking failed: {str(e)}"
        )


def sort_companies_by_graph_score(
    companies: List[Dict[str, Any]],
    within_tier: bool = True
) -> List[Dict[str, Any]]:
    """
    Sort companies by graph_score (optionally within each tier).

    This is a PURE FUNCTION for sorting companies after graph ranking.

    Args:
        companies: Companies with graph_score field (from apply_graph_ranking)
        within_tier: If True, sort within each tier (preserving tier order).
                     If False, sort globally by graph_score.

    Returns:
        Sorted list of companies (new list, input unchanged)

    Sort Order:
        - Primary: tier (A > B > C) if within_tier=True
        - Secondary: graph_score (descending)
        - Tertiary: original order (stable sort)
    """
    if within_tier:
        # Sort by tier first, then by graph_score within tier
        tier_order = {"A": 0, "B": 1, "C": 2}
        return sorted(
            companies,
            key=lambda c: (
                tier_order.get(c.get("tier", "C"), 2),
                -c.get("graph_score", 0.0)
            )
        )
    else:
        # Sort globally by graph_score
        return sorted(
            companies,
            key=lambda c: -c.get("graph_score", 0.0)
        )


def industry_key_from_job_categories(categories: List[str], thread_id: str = "unknown") -> str:
    """
    Sprint 3b Story 2: derive ontology-style industry key from PredictLeads job categories.

    Used by Apply Now composite (market opportunity) when company row lacks industry_key.
    Delegates to ``services.search.ontology_translator.translate_categories_to_industry``.
    """
    if not categories:
        return ""
    try:
        from services.search.ontology_translator import translate_categories_to_industry

        return translate_categories_to_industry(
            [str(c).strip().lower() for c in categories if c]
        )
    except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
        # TD1-2: Ontology translation is best-effort; suppress expected dependency/shape failures.
        logger.debug(
            "[%s] industry_key_from_job_categories failed: %s",
            thread_id,
            e,
        )
        return ""
