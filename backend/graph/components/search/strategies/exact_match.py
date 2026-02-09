# backend/graph/nodes/search/strategies/exact_match.py
"""
Exact Match Strategy

Field-based exact matching with DATA-AWARE FILTERING.

Uses normalized keys for precise matching:
- location_key
- company_type
- working_language

With dynamic coverage-based filtering:
- work_env_type (when coverage > 50%)
- visa_sponsorship (when coverage > 50%)

MOVED FROM legacy.py - Phase 4 refactor
"""

from typing import Dict, List, Any
from supabase import Client
import logging

from core.field_coverage import can_hard_filter
from graph.components.search.utils import (
    get_ontology_fallback_terms,
    escape_supabase_term,
    build_text_fallback_conditions,
)
from graph.components.search.filters import (
    apply_location_filter,
    apply_enriched_filters,
)

logger = logging.getLogger(__name__)

__all__ = ["supabase_exact_match"]


async def supabase_exact_match(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """Enhanced exact match search with multi-field coverage and dual term search"""

    logger.info(f"🔍 [{thread_id}] Enhanced exact match search with offset={offset}, limit={limit}")
    logger.info(f"🔍 [{thread_id}] Filters: {filters}")

    try:
        # ═══════════════════════════════════════════════════════════════
        # SIMPLIFIED SEARCH (2024-12-30): DATA-AWARE FILTERING
        # - constraint_strength REMOVED - using field_coverage.py instead
        # - Hard filters: location_key, company_type, working_language (always)
        # - Dynamic filters: work_env_type, visa_sponsorship (when coverage > 50%)
        # - Soft: industry (ontology text search), other fields (scoring boosts)
        # ═══════════════════════════════════════════════════════════════
        normalized_keys = filters.get("_normalized_keys", {})
        explicit_fields = filters.get("_explicit_fields", {})

        logger.info(f"🔍 [{thread_id}] SIMPLIFIED SEARCH with data-aware filtering")
        logger.info(f"[{thread_id}] normalized_keys: {list(normalized_keys.keys())}")
        logger.info(f"[{thread_id}] explicit_fields: {list(explicit_fields.keys()) if explicit_fields else 'None'}")

        # Build query with DATA-AWARE hard filters
        key_query = client.table("companies").select("*")
        applied_filters = []

        # ═══════════════════════════════════════════════════════════════
        # ALWAYS-SAFE HARD FILTERS (high coverage, reliable)
        # ═══════════════════════════════════════════════════════════════

        # Location (always hard, ~100% populated)
        location_key = normalized_keys.get("location")
        if location_key:
            key_query = key_query.eq("location_key", location_key)
            applied_filters.append(f"location_key={location_key}")

        # Company type (91% coverage, always safe)
        company_type = normalized_keys.get("company_type") or filters.get("company_type")
        if company_type:
            key_query = key_query.eq("company_type", company_type)
            applied_filters.append(f"company_type={company_type}")

        # Working language (96.8% coverage, critical for Europe)
        working_language = normalized_keys.get("working_language") or filters.get("working_language")
        if working_language:
            key_query = key_query.contains("working_languages", [working_language])
            applied_filters.append(f"working_language={working_language}")

        # Company name (when specified)
        if filters.get("company_name"):
            key_query = key_query.ilike("name", f"%{filters['company_name']}%")
            applied_filters.append(f"name~={filters['company_name']}")

        # ═══════════════════════════════════════════════════════════════
        # DYNAMIC HARD FILTERS (coverage-based)
        # ═══════════════════════════════════════════════════════════════

        work_env_type = filters.get("work_env_type") or normalized_keys.get("work_env_type")
        if work_env_type and can_hard_filter("work_env_type"):
            key_query = key_query.eq("work_env_type", work_env_type)
            applied_filters.append(f"work_env_type={work_env_type}")

        visa_sponsorship = filters.get("visa_sponsorship") or normalized_keys.get("visa_sponsorship")
        if visa_sponsorship and can_hard_filter("visa_sponsorship"):
            key_query = key_query.eq("visa_sponsorship", visa_sponsorship)
            applied_filters.append(f"visa_sponsorship={visa_sponsorship}")

        # ═══════════════════════════════════════════════════════════════
        # INDUSTRY: Use hierarchy expansion if available, else soft text search
        # ═══════════════════════════════════════════════════════════════
        industry_key = normalized_keys.get("target_industry")
        # Check for expanded industry terms from hierarchy expansion (Week 2 feature)
        industry_expanded = (
            filters.get("target_industry_expanded") or
            normalized_keys.get("target_industry_expanded")
        )

        if industry_expanded and isinstance(industry_expanded, list) and len(industry_expanded) > 1:
            # Use .in_() operator for multiple industry keys from hierarchy expansion
            key_query = key_query.in_("industry_key", industry_expanded)
            applied_filters.append(f"industry_key IN ({len(industry_expanded)} terms)")
            logger.info(
                f"🔑 [{thread_id}] INDUSTRY HIERARCHY EXPANSION: industry_key IN {industry_expanded[:5]}"
                f"{'...' if len(industry_expanded) > 5 else ''} ({len(industry_expanded)} total terms)"
            )
        elif industry_key:
            logger.info(f"📊 [{thread_id}] Industry '{industry_key}' → soft (ontology text search)")

        logger.info(f"🔑 [{thread_id}] DATA-AWARE hard filters: {applied_filters}")

        # Execute key-based query if we have filters
        has_any_filter = len(applied_filters) > 0
        if has_any_filter:

            # Apply other non-key filters that make sense at retrieval time
            if filters.get("company_type"):
                key_query = key_query.eq("company_type", filters["company_type"])
            if filters.get("company_name"):
                key_query = key_query.ilike("name", f"%{filters['company_name']}%")

            key_query = apply_enriched_filters(key_query, filters, thread_id)
            # Fetch more candidates for scoring pool (limit * 3)
            retrieval_limit = min(limit * 3, 50)
            key_query = key_query.range(offset, offset + retrieval_limit - 1)

            key_result = key_query.execute()
            key_companies = key_result.data or []

            if key_companies:
                logger.info(f"🔑 [{thread_id}] KEY-BASED RETRIEVAL: {len(key_companies)} candidates for industry_key={industry_key}")
                return key_companies
            else:
                logger.info(f"🔑 [{thread_id}] KEY-BASED RETRIEVAL: 0 results for industry_key={industry_key}, trying ontology text fallback")

            # ═══════════════════════════════════════════════════════════════
            # PHASE 1.5: ONTOLOGY TEXT FALLBACK
            # Key match returned 0 → DROP industry_key filter, keep location scope
            # Search for ontology terms (synonyms + keywords) in text fields
            # ═══════════════════════════════════════════════════════════════
            ontology_terms = get_ontology_fallback_terms(industry_key)

            if ontology_terms:
                text_query = client.table("companies").select("*")

                # KEEP location scope (don't broaden to entire DB)
                location_key = normalized_keys.get("location")
                if location_key:
                    text_query = text_query.eq("location_key", location_key)
                    logger.info(f"📋 [{thread_id}] ONTOLOGY FALLBACK: keeping location_key={location_key}")
                elif filters.get("location"):
                    # Fallback to ilike if no location_key
                    text_query = apply_location_filter(text_query, filters["location"], thread_id)

                # Build OR conditions for ontology terms
                text_conditions = build_text_fallback_conditions(ontology_terms, thread_id)

                if text_conditions:
                    combined_conditions = ",".join(text_conditions)
                    text_query = text_query.or_(combined_conditions)

                    # Apply other non-industry filters
                    if filters.get("company_type"):
                        text_query = text_query.eq("company_type", filters["company_type"])

                    text_query = apply_enriched_filters(text_query, filters, thread_id)
                    text_query = text_query.range(offset, offset + retrieval_limit - 1)

                    text_result = text_query.execute()
                    text_companies = text_result.data or []

                    if text_companies:
                        logger.info(f"📋 [{thread_id}] ONTOLOGY TEXT FALLBACK: {len(text_companies)} companies found via ontology terms")
                        return text_companies
                    else:
                        logger.info(f"📋 [{thread_id}] ONTOLOGY TEXT FALLBACK: 0 results, falling back to label search")

        # ═══════════════════════════════════════════════════════════════
        # PHASE 2: LABEL-BASED QUERY (Final Fallback)
        # Use existing ilike/containment logic when keys don't return results
        # ═══════════════════════════════════════════════════════════════
        query = client.table("companies").select("*")

        # Support both single industry and multiple industries (cross-industry search)
        industry_terms = []
        if filters.get("industries"):
            # Multiple industries from cross-industry enrichment
            industry_terms = filters["industries"]
            logger.info(f"🔍 [{thread_id}] Cross-industry search: {len(industry_terms)} industries")
        elif filters.get("industry"):
            # Single industry (backward compatibility)
            industry_terms = [filters["industry"]]
            logger.info(f"🔍 [{thread_id}] Single industry search: {filters['industry']}")

        if industry_terms:
            all_industry_conditions = []

            # Process each industry term (supports multiple industries for cross-industry search)
            for industry_term in industry_terms:
                original_term = filters.get("original_industry", industry_term)

                industry_conditions = []

                # Search in primary fields
                primary_fields = ["name", "description"]
                for field in primary_fields:
                    industry_conditions.append(f"{field}.ilike.%{industry_term}%")
                    if original_term != industry_term:
                        industry_conditions.append(f"{field}.ilike.%{original_term}%")

                def add_flexible_industry_search(term: str):
                    industry_conditions.append(f"industries.cs.{{{term}}}")

                    # STRICT MODE: Skip keyword expansion that broadens search
                    if filters.get("strict_industry"):
                        return

                    keywords = []
                    if "&" in term:
                        parts = [p.strip() for p in term.split("&")]
                        keywords.extend(parts)

                    # ONTOLOGY-DRIVEN KEYWORD EXPANSION (replaces hardcoded keywords)
                    # Get synonyms and keywords from ontology for this term
                    # This ensures search vocabulary stays in sync with ontology
                    ontology_keywords = get_ontology_fallback_terms(term)
                    if ontology_keywords:
                        # Cap expansion to prevent query explosion (top 5 terms)
                        keywords.extend(ontology_keywords[:5])

                    for keyword in keywords:
                        escaped = escape_supabase_term(keyword.strip())
                        if escaped:
                            industry_conditions.append(f"industries.cs.{{{escaped}}}")

                add_flexible_industry_search(industry_term)
                if original_term != industry_term:
                    add_flexible_industry_search(original_term)

                # Add this industry's conditions to the overall list
                all_industry_conditions.extend(industry_conditions)

            # Combine all industry conditions with OR logic
            combined_industry_query = ",".join(all_industry_conditions)
            logger.info(f"🔍 [{thread_id}] Multi-industry query ({len(industry_terms)} industries): {combined_industry_query[:200]}...")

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

        logger.info(f"✅ [{thread_id}] Enhanced exact match returned {len(companies)} companies")
        return companies

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Enhanced exact match failed: {e}")
        return []


# Backward compatibility alias
_supabase_exact_match = supabase_exact_match
