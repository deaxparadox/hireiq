# backend/services/search/industry_expansion.py
"""
Industry Hierarchy Expansion Service

Expands user-requested industries to include related subcategories.
Uses OntologyCache.get_db_label_terms() for parent→child traversal.

Example:
  "Healthcare" → ["Healthcare", "Biotechnology", "Medical Devices", "Pharmaceuticals"]

Architecture Notes:
- Memoization: Uses lru_cache to avoid repeated ontology lookups
- Pure functions: No side effects, deterministic output
- Single responsibility: Only handles industry expansion, nothing else

Feature Flag: INDUSTRY_HIERARCHY_EXPANSION (default: True)
"""

from typing import List, Set
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)


@lru_cache(maxsize=256)
def expand_industry_terms(industry_key: str) -> List[str]:
    """
    Expand a single industry key to include all child industries.

    Uses memoization to avoid repeated ontology lookups.
    Returns list of db_label terms for Supabase query.

    Args:
        industry_key: Normalized industry key (e.g., "healthcare", "finance_insurance")

    Returns:
        List of canonical names suitable for DB queries.
        Includes the original industry plus all subcategories.

    Example:
        >>> expand_industry_terms("healthcare")
        ["Healthcare", "Biotechnology", "Medical Devices", "Pharmaceuticals", ...]
    """
    # Lazy import to avoid circular dependencies at module load time
    from core.ontology_cache import get_ontology_cache

    try:
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            logger.warning(f"Ontology cache not loaded, returning key as-is: {industry_key}")
            return [industry_key]

        # get_db_label_terms returns canonical names for the key + children/parent
        terms = cache.get_db_label_terms(industry_key, taxonomy_type="industry")

        if terms:
            logger.debug(f"Industry expansion: '{industry_key}' → {len(terms)} terms")
            return terms
        else:
            # Fallback: return the key itself (may work if DB uses keys)
            logger.debug(f"No expansion found for '{industry_key}', using as-is")
            return [industry_key]

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology expansion is best-effort.
        logger.error(f"Error expanding industry '{industry_key}': {e}")
        return [industry_key]


def expand_industries_for_search(
    industry_keys: List[str],
    include_parents: bool = True
) -> List[str]:
    """
    Expand multiple industry keys for search.

    Deduplicates and combines expansions from multiple input keys.

    Args:
        industry_keys: List of normalized industry keys (e.g., ["healthcare", "biotech"])
        include_parents: Whether to include parent terms (default True)
                        Note: get_db_label_terms already includes parents, this is for API clarity

    Returns:
        Deduplicated list of all matching db_label terms (canonical names)

    Example:
        >>> expand_industries_for_search(["healthcare"])
        ["Healthcare", "Biotechnology", "Medical Devices", "Pharmaceuticals", ...]
    """
    if not industry_keys:
        return []

    all_terms: Set[str] = set()

    for key in industry_keys:
        if not key:
            continue

        # Normalize key: lowercase, strip whitespace
        normalized_key = key.lower().strip()

        expanded = expand_industry_terms(normalized_key)
        all_terms.update(expanded)

    result = list(all_terms)
    logger.info(f"Industry expansion: {industry_keys} → {len(result)} total terms")

    return result


def clear_expansion_cache() -> None:
    """
    Clear the memoization cache.

    Useful for testing or when ontology data changes.
    """
    expand_industry_terms.cache_clear()
    logger.info("Industry expansion cache cleared")
