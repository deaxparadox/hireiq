# backend/services/search/industry_expansion.py
"""
Industry & Profession Expansion Service

Two functions:
  expand_industry_terms() — legacy, expands industry key via get_db_label_terms()
  expand_for_search()     — unified expansion for industry + profession,
                            uses synonyms/canonical names from ontology

expand_for_search() is the primary function used by the retriever (L2) and ranker (L3).
"""

from typing import List, Set, Tuple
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
    expand_for_search.cache_clear()
    logger.info("Industry expansion cache cleared")


@lru_cache(maxsize=512)
def expand_for_search(key: str, taxonomy_type: str, cap: int = 25) -> Tuple[str, ...]:
    """
    Unified expansion for retriever ILIKE queries.

    Returns a tuple (for lru_cache hashability) of DB-matchable terms.
    Skips terms < 4 chars to prevent broad ILIKE on "AI", "EV", "PR".

    Industry expansion priority:
      1. Entry canonical
      2. Parent canonical
      3. Entry db_labels (what's actually stored in the DB: LinkedIn/PredictLeads labels)
      4. Parent db_labels
      5. Entry synonyms
      6. Sibling canonicals + db_labels (other children of same parent)
      7. Children canonicals + db_labels (for parent-level entries)

    Profession: canonical + synonyms + db_labels
    Location: canonical + synonyms + db_labels (via hierarchy)
    """
    from core.ontology_cache import get_ontology_cache

    try:
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            return (key,) if key else ()

        terms: List[str] = []
        seen: Set[str] = set()

        def _add(t: str) -> None:
            s = t.strip()
            if s and len(s) >= 4 and s.lower() not in seen:
                seen.add(s.lower())
                terms.append(s)

        if taxonomy_type == "industry":
            entry, parent_entry = cache._find_industry_entry_with_parent(key)
            resolved_key = key

            # Fallback: if key is raw text (not an ontology key), resolve it
            if not entry:
                resolved = cache.lookup_term(key.replace("_", " "), "industry")
                if resolved and resolved.get("key"):
                    resolved_key = resolved["key"]
                    entry, parent_entry = cache._find_industry_entry_with_parent(resolved_key)

            if not entry:
                _add(key.replace("_", " ").title())
                return tuple(terms)

            industries = cache.industry_taxonomy.get("industries", {})
            parent_key = entry.get("parent_industry")

            # Broad parent (>10 children) = sibling/parent terms are noise.
            _BROAD_THRESHOLD = 10
            is_broad = False
            if parent_key:
                num_children = sum(
                    1 for e in industries.values()
                    if e.get("parent_industry") == parent_key
                )
                is_broad = num_children > _BROAD_THRESHOLD

            # 1. Entry canonical (highest priority)
            canonical = entry.get("canonical_name")
            if canonical:
                _add(canonical)

            # 2. Parent canonical — skip if broad parent
            if parent_entry and not is_broad:
                parent_canonical = parent_entry.get("canonical_name")
                if parent_canonical:
                    _add(parent_canonical)

            # 3. Entry db_labels — actual DB values (LinkedIn/PredictLeads tags)
            for lb in entry.get("db_labels", []):
                _add(lb)

            # 4. Parent db_labels — skip if broad parent
            if parent_entry and not is_broad:
                for lb in parent_entry.get("db_labels", []):
                    _add(lb)

            # 5. Entry synonyms
            for syn in entry.get("synonyms", []):
                _add(syn)

            # 6. Sibling canonicals + db_labels — skip if broad parent
            if parent_key and not is_broad:
                for sib_key, sib_entry in industries.items():
                    if sib_entry.get("parent_industry") == parent_key and sib_key != resolved_key:
                        sib_canonical = sib_entry.get("canonical_name")
                        if sib_canonical:
                            _add(sib_canonical)
                        for lb in sib_entry.get("db_labels", []):
                            _add(lb)

            # 7. Children canonicals + db_labels (for parent-level entries)
            if not parent_key:
                for child_key, child_entry in industries.items():
                    if child_entry.get("parent_industry") == resolved_key:
                        child_canonical = child_entry.get("canonical_name")
                        if child_canonical:
                            _add(child_canonical)
                        for lb in child_entry.get("db_labels", []):
                            _add(lb)

        elif taxonomy_type == "profession":
            professions = cache.profession_taxonomy.get("professions", {})
            entry = professions.get(key)  # direct key lookup first

            if not entry:
                result = cache.lookup_term(key.replace("_", " "), "profession")
                if result and result.get("key"):
                    entry = professions.get(result["key"])

            if entry:
                canonical = entry.get("canonical_name")
                if canonical:
                    _add(canonical)
                for lb in entry.get("db_labels", []):
                    _add(lb)
                for syn in entry.get("synonyms", []):
                    _add(syn)
            else:
                _add(key.replace("_", " ").title())

        elif taxonomy_type == "location":
            result = cache.lookup_term(key.replace("_", " "), "location")
            resolved_key = key
            if result and result.get("key"):
                resolved_key = result["key"]
                canonical = result.get("canonical")
                if canonical:
                    _add(canonical)
                for syn in result.get("synonyms", []):
                    _add(syn)

            entry, db_labels = cache._find_location_entry_with_db_labels(resolved_key)
            for lb in db_labels:
                _add(lb)

        return tuple(terms[:cap])

    except Exception:  # noqa: BLE001 — expansion is best-effort
        logger.warning("expand_for_search failed for key=%s type=%s", key, taxonomy_type)
        return (key,) if key else ()
