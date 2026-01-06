# backend/graph/nodes/search/processing/dedup.py
"""
Deduplication and Exclusion Module

Functions for removing duplicate companies and applying exclusions:
- normalize_company_name: Aggressive normalization for dedup
- deduplicate_companies: Remove duplicates based on normalized name
- apply_exclusions: Filter out already shown companies

EXTRACTED FROM: legacy.py (functions: _normalize_company_name, _deduplicate_companies, _apply_exclusions)
"""

import re
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


def _safe_lower(value) -> str:
    """Safely convert value to lowercase string"""
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(str(item) for item in value).lower().strip()
    return str(value).lower().strip()


def normalize_company_name(name: str) -> str:
    """
    Aggressively normalize company name for duplicate detection.

    Removes:
    - Common suffixes (Inc, Ltd, LLC, Corp, etc.)
    - Special characters
    - Extra whitespace

    Example:
        "Acme Technologies, Inc." → "acme"

    Args:
        name: Raw company name

    Returns:
        Normalized company name for comparison
    """
    if not name:
        return ""

    normalized = _safe_lower(name)

    # Remove common company suffixes
    suffixes = [
        "inc", "inc.", "corp", "corp.", "ltd", "ltd.", "llc", "llc.",
        "company", "co", "co.", "corporation", "incorporated", "limited",
        "technologies", "tech", "systems", "solutions", "services",
        "group", "holdings", "enterprises", "international", "intl",
        "b.v.", "bv", "gmbh", "ag", "n.v.", "nv", "s.a.", "sa"
    ]

    for suffix in suffixes:
        if normalized.endswith(f" {suffix}"):
            normalized = normalized[:-len(f" {suffix}")]
        elif normalized.endswith(suffix) and len(normalized) > len(suffix):
            # Only remove if there's content before the suffix
            normalized = normalized[:-len(suffix)]

    # Remove special characters, keep only alphanumeric and spaces
    normalized = re.sub(r'[^a-z0-9\s]', '', normalized)

    # Collapse multiple spaces to single space
    normalized = re.sub(r'\s+', ' ', normalized).strip()

    return normalized


def deduplicate_companies(companies: List[Dict], thread_id: str) -> List[Dict]:
    """
    Remove duplicate companies based on aggressive name normalization.

    Uses normalize_company_name to detect duplicates even with
    slight variations in company name formatting.

    Args:
        companies: List of company dictionaries
        thread_id: Thread ID for logging

    Returns:
        Deduplicated list of companies (first occurrence kept)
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
            logger.debug(f"[{thread_id}] Duplicate detected: '{name}' → normalized: '{normalized_name}'")

    if duplicates_found:
        logger.info(f"[{thread_id}] Deduplication removed {len(duplicates_found)} duplicates: {duplicates_found}")

    logger.info(f"[{thread_id}] Deduplication: {len(companies)} → {len(deduplicated)}")
    return deduplicated


def apply_exclusions(
    companies: List[Dict],
    exclusions: List[str],
    thread_id: str
) -> List[Dict]:
    """
    Apply exclusions to filter out already shown companies.

    Prevents showing the same company multiple times in a conversation.
    Uses fuzzy matching to catch variations.

    Args:
        companies: List of company dictionaries
        exclusions: List of company names to exclude
        thread_id: Thread ID for logging

    Returns:
        Filtered list with exclusions removed
    """
    if not exclusions or not companies:
        return companies

    # Build normalized exclusion set
    normalized_exclusions = set()
    for name in exclusions:
        if name:
            clean = _safe_lower(name)
            normalized_exclusions.add(clean)
            # Also add versions without common suffixes
            for suffix in [" inc", " ltd", " llc", " corp", " b.v.", " gmbh", " ag"]:
                if clean.endswith(suffix):
                    normalized_exclusions.add(clean[:-len(suffix)].strip())

    filtered = []
    excluded_count = 0

    for company in companies:
        company_name = _safe_lower(company.get("name", ""))
        if not company_name:
            continue

        should_exclude = False
        for exclusion in normalized_exclusions:
            # Check for substring match in either direction
            if exclusion in company_name or company_name in exclusion:
                should_exclude = True
                excluded_count += 1
                logger.debug(f"[{thread_id}] Excluding: {company_name}")
                break

        if not should_exclude:
            filtered.append(company)

    logger.info(f"[{thread_id}] Exclusions: {excluded_count} removed, {len(filtered)} remaining")
    return filtered


__all__ = ["deduplicate_companies", "apply_exclusions", "normalize_company_name"]
