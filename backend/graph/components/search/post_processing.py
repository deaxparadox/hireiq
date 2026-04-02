# backend/graph/nodes/search/post_processing.py
"""
Search Results Post-Processing

MOVED FROM legacy.py - Phase 7 refactor

Functions for post-processing search results:
- filter_companies_by_type: Filter by company type constraint
- apply_exclusions: Remove already-shown companies
- deduplicate_companies: Remove duplicate companies
- normalize_company_name: Normalize company names for dedup
"""

from typing import Dict, List, Any
import logging

from graph.components.search.utils import safe_lower, safe_str

logger = logging.getLogger(__name__)

__all__ = [
    "filter_companies_by_type",
    "apply_exclusions",
    "deduplicate_companies",
    "normalize_company_name",
    # Backward compatibility
    "_filter_companies_by_type",
    "_apply_exclusions",
    "_deduplicate_companies",
    "_normalize_company_name",
]


def normalize_company_name(name: str) -> str:
    """
    Normalize company name for deduplication.

    Handles common variations like:
    - Suffix variations: Inc, Ltd, LLC, etc.
    - Spacing and capitalization
    - Common abbreviations
    """
    if not name:
        return ""

    # Convert to lowercase and strip whitespace
    normalized = safe_lower(name).strip()

    # Remove common suffixes
    suffixes = [
        " inc.", " inc", " ltd.", " ltd", " llc", " corp.", " corp",
        " b.v.", " gmbh", " ag", " plc", " sa", " nv", " co.",
        " limited", " corporation", " incorporated"
    ]
    for suffix in suffixes:
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)].strip()
            break

    # Remove special characters and extra spaces
    import re
    normalized = re.sub(r'[^\w\s]', '', normalized)
    normalized = re.sub(r'\s+', ' ', normalized).strip()

    return normalized


def filter_companies_by_type(
    companies: List[Dict],
    target_company_type: str,
    thread_id: str
) -> List[Dict]:
    """
    Filter companies to match the target company type constraint.

    MOVED FROM legacy.py - Phase 7 refactor
    """

    if not companies or not target_company_type:
        return companies

    target_type = safe_lower(target_company_type)
    filtered_companies = []

    logger.info(f"[{thread_id}] Filtering {len(companies)} companies for type '{target_type}'")

    for company in companies:
        emp_min = company.get("employees_min") or 0
        company_size = "enterprise" if emp_min > 1000 else "mid_market" if emp_min > 200 else "startup" if emp_min > 0 else ""
        company_type = safe_lower(company.get("company_type", ""))

        should_include = True

        # Exclude large public companies when searching for startups
        if target_type in ["startup", "startups"] and company_type == "public" and company_size in ["large", "enterprise"]:
            should_include = False
        # Exclude small private companies when searching for enterprises
        elif target_type in ["enterprise", "large"] and company_size in ["startup", "early-stage"] and company_type == "private":
            should_include = False

        if should_include:
            filtered_companies.append(company)
            logger.debug(f"[{thread_id}] Kept {company.get('name')}: size={company_size}, type={company_type}")
        else:
            logger.debug(f"[{thread_id}] Filtered out {company.get('name')}: size={company_size}, type={company_type}")

    logger.info(f"[{thread_id}] Company type filtering: {len(companies)} -> {len(filtered_companies)} companies")
    return filtered_companies


def apply_exclusions(
    companies: List[Dict],
    exclusions: List[str],
    thread_id: str
) -> List[Dict]:
    """
    Apply exclusions to filter out already shown companies.

    MOVED FROM legacy.py - Phase 7 refactor
    """

    if not exclusions or not companies:
        return companies

    # Build normalized exclusion set
    normalized_exclusions = set()
    for name in exclusions:
        if name:
            clean = safe_lower(name)
            normalized_exclusions.add(clean)
            # Also add variations without common suffixes
            for suffix in [" inc", " ltd", " llc", " corp", " b.v.", " gmbh", " ag"]:
                if clean.endswith(suffix):
                    normalized_exclusions.add(clean[:-len(suffix)].strip())

    filtered = []
    excluded_count = 0

    for company in companies:
        company_name = safe_lower(company.get("name", ""))
        if not company_name:
            continue

        should_exclude = False
        for exclusion in normalized_exclusions:
            if exclusion in company_name or company_name in exclusion:
                should_exclude = True
                excluded_count += 1
                logger.debug(f"[{thread_id}] Excluding: {company_name}")
                break

        if not should_exclude:
            filtered.append(company)

    logger.info(f"[{thread_id}] Exclusions: {excluded_count} removed, {len(filtered)} remaining")
    return filtered


def deduplicate_companies(companies: List[Dict], thread_id: str) -> List[Dict]:
    """
    Remove duplicate companies based on aggressive name normalization.

    MOVED FROM legacy.py - Phase 7 refactor
    """

    if not companies:
        return []

    seen_names = set()
    deduplicated = []
    duplicates_found = []

    for company in companies:
        name = company.get("name", "").strip()
        if not name:
            continue

        normalized_name = normalize_company_name(name)

        if normalized_name not in seen_names:
            seen_names.add(normalized_name)
            deduplicated.append(company)
        else:
            duplicates_found.append(name)
            logger.debug(f"[{thread_id}] Duplicate detected: '{name}' -> normalized: '{normalized_name}'")

    if duplicates_found:
        logger.info(f"[{thread_id}] Deduplication removed {len(duplicates_found)} duplicates: {duplicates_found}")

    logger.info(f"[{thread_id}] Deduplication: {len(companies)} -> {len(deduplicated)}")
    return deduplicated


# Backward compatibility aliases
_filter_companies_by_type = filter_companies_by_type
_apply_exclusions = apply_exclusions
_deduplicate_companies = deduplicate_companies
_normalize_company_name = normalize_company_name
