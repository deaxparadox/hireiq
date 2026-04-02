"""
Data-aware field coverage for dynamic hard filtering.

Fields with coverage >= threshold become hard filters.
Fields below threshold become scoring boosts.

This module enables the system to automatically adapt as data gets enriched:
- Today: sparse fields (visa, remote) → soft boosts
- After enrichment: populated fields (>50%) → hard filters

No code changes needed when enrichment completes.
"""

import time
import logging
from typing import Dict, Optional, Set

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
logger = logging.getLogger(__name__)

# ============================================================================
# CONFIGURATION
# ============================================================================

COVERAGE_THRESHOLD = 50  # % populated to allow hard filter

# Fields always safe regardless of coverage (high population %)
# location_key: ~100%, company_type: 91%, working_language: 96.8%
ALWAYS_HARD_FIELDS: Set[str] = {
    "location_key",
    "company_name",
    "company_type",
    "working_language",
}

# Fields that can become hard filters when enriched
# Only include fields you WILL enrich - keep conservative
DYNAMIC_FIELDS: Set[str] = {
    "work_env_type",      # Remote/hybrid/onsite
    "visa_sponsorship",   # Sponsor international hires
    "tech_stack",         # Technology stack (partial coverage)
    # Future (add when enrichment pipeline ready):
    # "culture_keywords",
    # "diversity_inclusion",
    # "perks",
}

# Scoring boost weights based on coverage
SPARSE_EXPLICIT_BOOST = 0.25   # User mentioned + sparse (<20%)
SPARSE_IMPLICIT_BOOST = 0.15   # Not mentioned but matches
MEDIUM_COVERAGE_BOOST = 0.15   # 20-50% coverage
FILTERABLE_BOOST = 0.10        # >50% coverage (still give match bonus)

# Response templates for sparse fields (proactive, not apologetic)
SPARSE_FIELD_RESPONSES: Dict[str, str] = {
    "work_env_type": "I'm prioritizing companies known for {value} work arrangements — here are the strongest matches based on current data.",
    "visa_sponsorship": "Many international candidates look for visa sponsorship. Here are companies known to support it, prioritized by current openings.",
    "culture_keywords": "Company culture matters! I've boosted companies with strong culture signals — more detailed data coming soon.",
    "tech_stack": "I've prioritized companies using {value} — results are ranked by relevance and active opportunities.",
}

# ============================================================================
# CACHE STATE
# ============================================================================

_coverage_cache: Dict[str, float] = {}
_cache_timestamp: float = 0
CACHE_TTL = 3600  # 1 hour


# ============================================================================
# CORE FUNCTIONS
# ============================================================================

async def refresh_coverage_cache(client) -> Dict[str, float]:
    """
    Query DB for field coverage percentages.

    Call on app startup + hourly (or on first search if cache stale).

    Args:
        client: Supabase client instance

    Returns:
        Dict mapping field names to coverage percentages
    """
    global _coverage_cache, _cache_timestamp

    try:
        # Get total company count
        total_result = client.table("companies").select("id", count="exact").execute()
        total_count = total_result.count if total_result.count else 1

        coverage = {}
        for field in DYNAMIC_FIELDS:
            try:
                # Count non-null values for this field
                populated_result = client.table("companies").select(
                    "id", count="exact"
                ).not_.is_(field, "null").execute()

                populated_count = populated_result.count if populated_result.count else 0
                coverage[field] = (populated_count / total_count) * 100

                logger.info(
                    f"Field coverage: {field} = {coverage[field]:.1f}% "
                    f"({populated_count}/{total_count})"
                )
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as field_err:
                # TD1-2: Avoid blind exception handling; coverage query can fail for expected transport/DB issues.
                logger.warning(f"Failed to get coverage for {field}: {field_err}")
                coverage[field] = 0  # Safe default

        _coverage_cache = coverage
        _cache_timestamp = time.time()

        logger.info(f"Coverage cache refreshed: {coverage}")
        return coverage

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; refresh can fail for expected transport/DB issues.
        logger.error(f"Failed to refresh coverage cache: {e}")
        # Don't clear existing cache on failure
        return _coverage_cache


async def ensure_cache_fresh(client) -> None:
    """
    Ensure coverage cache is fresh, refresh if stale.

    Call before search operations.
    """
    if time.time() - _cache_timestamp > CACHE_TTL:
        try:
            await refresh_coverage_cache(client)
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; cache refresh is best-effort.
            logger.warning(f"Cache refresh failed: {e}")
            # Fallback: treat all dynamic fields as soft boost (never crash)


def can_hard_filter(field: str) -> bool:
    """
    Check if field can be used as hard filter.

    Args:
        field: Field name to check

    Returns:
        True if field is safe to use as hard filter (eq/contains in query)
    """
    # Always-safe fields (high coverage, tested)
    if field in ALWAYS_HARD_FIELDS:
        return True

    # Dynamic fields require coverage check
    if field not in DYNAMIC_FIELDS:
        return False

    # If cache failed/empty, default to soft boost (safe)
    if not _coverage_cache:
        logger.debug(f"Coverage cache empty, {field} → soft boost")
        return False

    coverage = _coverage_cache.get(field, 0)
    can_filter = coverage >= COVERAGE_THRESHOLD

    logger.debug(
        f"can_hard_filter({field}): coverage={coverage:.1f}%, "
        f"threshold={COVERAGE_THRESHOLD}%, result={can_filter}"
    )

    return can_filter


def get_boost_weight(field: str, is_explicit: bool = False) -> float:
    """
    Get scoring boost weight for field based on coverage.

    Higher boost for explicitly mentioned but unfilterable fields.

    Args:
        field: Field name
        is_explicit: Whether user explicitly mentioned this field

    Returns:
        Boost weight (0.10 - 0.25)
    """
    coverage = _coverage_cache.get(field, 0)

    if coverage < 20:
        # Very sparse - strong boost to acknowledge user intent
        return SPARSE_EXPLICIT_BOOST if is_explicit else SPARSE_IMPLICIT_BOOST
    elif coverage < COVERAGE_THRESHOLD:
        # Medium coverage - moderate boost
        return MEDIUM_COVERAGE_BOOST
    else:
        # Filterable field - still give match bonus
        return FILTERABLE_BOOST


def get_sparse_field_response(field: str, value: str) -> Optional[str]:
    """
    Get acknowledgment response for sparse field.

    Use when user mentions a field we can't hard filter.

    Args:
        field: Field name
        value: User's requested value

    Returns:
        Response template with value filled in, or None if no template
    """
    template = SPARSE_FIELD_RESPONSES.get(field)
    if template:
        return template.format(value=value)
    return None


def is_sparse_field(field: str) -> bool:
    """
    Check if field is currently sparse (< threshold coverage).

    Use to decide whether to show acknowledgment.
    """
    if field in ALWAYS_HARD_FIELDS:
        return False

    coverage = _coverage_cache.get(field, 0)
    return coverage < COVERAGE_THRESHOLD


def get_coverage_stats() -> Dict[str, float]:
    """
    Get current coverage statistics for debugging.

    Returns:
        Dict with field coverages and cache age
    """
    cache_age = time.time() - _cache_timestamp if _cache_timestamp else float('inf')
    return {
        "coverages": dict(_coverage_cache),
        "cache_age_seconds": cache_age,
        "cache_fresh": cache_age < CACHE_TTL,
        "always_hard": list(ALWAYS_HARD_FIELDS),
        "dynamic_fields": list(DYNAMIC_FIELDS),
        "threshold": COVERAGE_THRESHOLD,
    }
