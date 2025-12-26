# backend/graph/nodes/search/strategies/exact.py
"""
Exact Match Search Strategy

Enhanced exact match search with multi-field coverage and dual term search.
Searches across: name, description, industries array.

EXTRACTED FROM: legacy.py (function: _supabase_exact_match)
"""

import logging
from typing import Dict, List

from supabase import Client

from graph.nodes.search.strategies.filters import (
    apply_location_filter,
    apply_enriched_filters,
    apply_industry_key_filter,
    apply_location_key_filter,
)
from graph.nodes.search.metrics import get_search_metrics
from graph.nodes.search.fallback_config import (
    is_fallback_allowed,
    log_fallback_deprecation,
)

logger = logging.getLogger(__name__)


async def supabase_exact_match(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """
    Enhanced exact match search with multi-field coverage and dual term search.

    Searches across multiple fields:
    - name: Company name (ilike)
    - description: Company description (ilike)
    - industries: Industry array (containment search)

    Supports both single industry and multiple industries for cross-industry search.

    Args:
        client: Supabase client instance
        filters: Search filters including industry, location, company_type
        limit: Maximum results to return
        offset: Pagination offset
        thread_id: Thread ID for logging

    Returns:
        List of company dictionaries matching the criteria
    """
    logger.info(f"[{thread_id}] Enhanced exact match search with offset={offset}, limit={limit}")
    logger.info(f"[{thread_id}] Filters: {filters}")

    try:
        # ═══════════════════════════════════════════════════════════════
        # PHASE 2: KEY-BASED QUERY (Most Efficient Path)
        # Direct column equality is faster than ILIKE/containment
        # Try key-based query first, fall back to label-based if needed
        # ═══════════════════════════════════════════════════════════════
        normalized_keys = filters.get("_normalized_keys", {})
        industry_key = normalized_keys.get("target_industry") if normalized_keys else None
        location_key = normalized_keys.get("location") if normalized_keys else None

        # Try key-based query first if we have keys
        if industry_key or location_key:
            key_query = client.table("companies").select("*")
            keys_applied = []

            if industry_key:
                key_query, used = apply_industry_key_filter(key_query, filters, thread_id)
                if used:
                    keys_applied.append(f"industry_key={industry_key}")

            if location_key:
                key_query, used = apply_location_key_filter(key_query, filters, thread_id)
                if used:
                    keys_applied.append(f"location_key={location_key}")

            if filters.get("company_type"):
                key_query = key_query.eq("company_type", filters["company_type"])

            if filters.get("company_name"):
                key_query = key_query.ilike("name", f"%{filters['company_name']}%")

            key_query = apply_enriched_filters(key_query, filters, thread_id)
            key_query = key_query.range(offset, offset + limit - 1)

            key_result = key_query.execute()
            key_companies = key_result.data or []

            if key_companies:
                logger.info(f"[{thread_id}] 🔑 KEY-BASED SEARCH SUCCESS: {len(key_companies)} results ({', '.join(keys_applied)})")
                get_search_metrics().record_key_success("exact", keys_applied)
                return key_companies
            else:
                logger.info(f"[{thread_id}] 🔑 KEY-BASED SEARCH: 0 results, falling back to label search")
                get_search_metrics().record_key_no_results("exact", keys_applied)

        # ═══════════════════════════════════════════════════════════════
        # FALLBACK: Label-based search (backward compatible)
        # Used when key-based returns no results or keys unavailable
        # ═══════════════════════════════════════════════════════════════

        # Check if fallback is allowed based on per-field deprecation mode
        # Industry fallback: check industry field mode
        if not is_fallback_allowed("industry"):
            industry_label = filters.get("industry") or (filters.get("industries") or [None])[0]
            log_fallback_deprecation("exact", "industry", industry_label or "unknown", "fallback_disabled", thread_id)
            logger.warning(f"[{thread_id}] EXACT: Industry fallback disabled, returning empty results")
            return []

        query = client.table("companies").select("*")

        industry_terms = []

        if industry_key:
            # Key exists - get DB-matchable canonical names from ontology
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            db_labels = cache.get_db_label_terms(industry_key, "industry", limit=15)
            if db_labels:
                industry_terms = db_labels
                logger.info(f"[{thread_id}] 📝 LABEL FALLBACK: key='{industry_key}' → {len(db_labels)} DB labels: {db_labels[:3]}...")
            else:
                logger.warning(f"[{thread_id}] 📝 LABEL FALLBACK: Key '{industry_key}' returned no DB labels, using string")

        # Fallback: Use industry strings as before (backward compatible)
        if not industry_terms:
            if filters.get("industries"):
                # Multiple industries from cross-industry enrichment
                industry_terms = filters["industries"]
                logger.info(f"[{thread_id}] Cross-industry search: {len(industry_terms)} industries")
                # Log deprecation warning for each industry term
                for term in industry_terms[:3]:  # Limit to first 3 to avoid log spam
                    log_fallback_deprecation("exact", "industry", term, "no_key", thread_id)
            elif filters.get("industry"):
                # Single industry (backward compatibility)
                industry_terms = [filters["industry"]]
                logger.info(f"[{thread_id}] Single industry search: {filters['industry']}")
                log_fallback_deprecation("exact", "industry", filters["industry"], "no_key", thread_id)

        if industry_terms:
            all_industry_conditions = []

            # ═══════════════════════════════════════════════════════════════
            # PRIORITY-BASED SEARCH (Research-backed 2024 best practices)
            # Based on: Hybrid Search (Elastic, Microsoft Azure, Salesforce)
            # Key insight: User's raw term carries MORE SPECIFIC INTENT than canonical
            # Strategy: Prioritize raw user term if available, fallback to canonical
            # ═══════════════════════════════════════════════════════════════

            # Process each industry term (supports multiple industries for cross-industry search)
            for industry_term in industry_terms:
                original_term = filters.get("original_industry", industry_term)

                industry_conditions = []

                # PRIORITY 1: Use raw user term if available (more specific intent)
                # PRIORITY 2: Use canonical term as fallback (broader coverage)
                # Avoid OR logic pollution - use single primary term with expansions
                primary_search_term = original_term if (original_term and original_term != industry_term) else industry_term

                # Search in primary fields using primary term
                primary_fields = ["name", "description"]
                for field in primary_fields:
                    industry_conditions.append(f"{field}.ilike.%{primary_search_term}%")

                # Add flexible industry array search for primary term
                def add_flexible_industry_search(term: str):
                    # Add the exact term as-is
                    industry_conditions.append(f"industries.cs.{{{term}}}")

                    # Add case variations to handle PostgreSQL case-sensitive array containment
                    # This ensures we match regardless of how the term was normalized
                    case_variations = set()
                    if term != term.title():  # e.g., "fintech" → "Fintech"
                        case_variations.add(term.title())
                    if term != term.lower():  # e.g., "Financial Technology" → "financial technology"
                        case_variations.add(term.lower())
                    if term != term.upper():  # e.g., "ai" → "AI"
                        case_variations.add(term.upper())

                    for variation in case_variations:
                        industry_conditions.append(f"industries.cs.{{{variation}}}")

                    keywords = []
                    if "&" in term:
                        parts = [p.strip() for p in term.split("&")]
                        keywords.extend(parts)

                    if "artificial intelligence" in term.lower():
                        keywords.extend(["Artificial Intelligence", "AI"])
                    if "machine learning" in term.lower():
                        keywords.extend(["Machine Learning", "ML"])
                    if "technology" in term.lower():
                        keywords.append("Technology")

                    for keyword in keywords:
                        if keyword.strip():
                            industry_conditions.append(f"industries.cs.{{{keyword.strip()}}}")

                add_flexible_industry_search(primary_search_term)

                # Add this industry's conditions to the overall list
                all_industry_conditions.extend(industry_conditions)

            # Combine all industry conditions with OR logic
            combined_industry_query = ",".join(all_industry_conditions)
            logger.info(f"[{thread_id}] Multi-industry query ({len(industry_terms)} industries): {combined_industry_query[:200]}...")

            query = query.or_(combined_industry_query)

        if filters.get("location"):
            query = apply_location_filter(query, filters["location"], thread_id)

        if filters.get("company_type"):
            query = query.eq("company_type", filters["company_type"])

        if filters.get("company_name"):
            query = query.ilike("name", f"%{filters['company_name']}%")

        # Apply enriched field filters (new Supabase schema)
        query = apply_enriched_filters(query, filters, thread_id)

        query = query.range(offset, offset + limit - 1)

        result = query.execute()
        companies = result.data or []

        logger.info(f"[{thread_id}] Enhanced exact match returned {len(companies)} companies")
        return companies

    except Exception as e:
        logger.error(f"[{thread_id}] Enhanced exact match failed: {e}")
        return []


__all__ = ["supabase_exact_match"]
