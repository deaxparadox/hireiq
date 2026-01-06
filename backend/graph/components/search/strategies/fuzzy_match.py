# backend/graph/nodes/search/strategies/fuzzy_match.py
"""
Fuzzy Match Strategy

Fuzzy string matching with industry variations for broader recall.
Uses LLM to generate industry variations when key-based search fails.

MOVED FROM legacy.py - Phase 4 refactor
"""

from typing import Dict, List, Any
from supabase import Client
import json
import logging

from core.llm import llm
from graph.components.search.utils import (
    get_ontology_fallback_terms,
    build_text_fallback_conditions,
)

logger = logging.getLogger(__name__)

__all__ = ["supabase_fuzzy_match", "get_industry_variations"]


async def supabase_fuzzy_match(
    client: Client,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """Fuzzy match with industry variations"""

    # ═══════════════════════════════════════════════════════════════
    # PHASE 1: KEY-BASED RETRIEVAL (industry_key ONLY as hard filter)
    # Other keys are used for SCORING in Stage 2, not for filtering.
    # ═══════════════════════════════════════════════════════════════
    normalized_keys = filters.get("_normalized_keys", {})
    industry_key = normalized_keys.get("target_industry") if normalized_keys else None

    if industry_key:
        try:
            key_query = client.table("companies").select("*")

            # HARD FILTER: Only industry_key
            key_query = key_query.eq("industry_key", industry_key)

            if filters.get("company_type"):
                key_query = key_query.eq("company_type", filters["company_type"])

            # Fetch more candidates for scoring pool
            retrieval_limit = min(limit * 3, 50)
            key_query = key_query.range(offset, offset + retrieval_limit - 1)
            key_result = key_query.execute()
            key_companies = key_result.data or []

            if key_companies:
                logger.info(f"🔑 [{thread_id}] FUZZY KEY-BASED RETRIEVAL: {len(key_companies)} candidates for industry_key={industry_key}")
                return key_companies
            else:
                logger.info(f"🔑 [{thread_id}] FUZZY KEY-BASED RETRIEVAL: 0 results for industry_key={industry_key}, trying ontology text fallback")

            # ═══════════════════════════════════════════════════════════════
            # PHASE 1.5: ONTOLOGY TEXT FALLBACK (same as exact_match)
            # Key match returned 0 → DROP industry_key filter, keep location scope
            # ═══════════════════════════════════════════════════════════════
            ontology_terms = get_ontology_fallback_terms(industry_key)

            if ontology_terms:
                text_query = client.table("companies").select("*")

                # KEEP location scope
                location_key = normalized_keys.get("location")
                if location_key:
                    text_query = text_query.eq("location_key", location_key)
                elif filters.get("location"):
                    text_query = text_query.ilike("location", f"%{filters['location']}%")

                # Build OR conditions for ontology terms
                text_conditions = build_text_fallback_conditions(ontology_terms, thread_id)

                if text_conditions:
                    combined_conditions = ",".join(text_conditions)
                    text_query = text_query.or_(combined_conditions)

                    if filters.get("company_type"):
                        text_query = text_query.eq("company_type", filters["company_type"])

                    text_query = text_query.range(offset, offset + retrieval_limit - 1)
                    text_result = text_query.execute()
                    text_companies = text_result.data or []

                    if text_companies:
                        logger.info(f"📋 [{thread_id}] FUZZY ONTOLOGY FALLBACK: {len(text_companies)} companies found")
                        return text_companies
                    else:
                        logger.info(f"📋 [{thread_id}] FUZZY ONTOLOGY FALLBACK: 0 results, falling back to label search")

        except Exception as e:
            logger.warning(f"⚠️ [{thread_id}] Fuzzy key-based retrieval failed: {e}, falling back to label search")

    # ═══════════════════════════════════════════════════════════════
    # PHASE 2: LABEL-BASED FUZZY QUERY (Final Fallback)
    # ═══════════════════════════════════════════════════════════════
    companies = []

    # Support both single industry and multiple industries (cross-industry search)
    industry_terms = []
    if filters.get("industries"):
        # Multiple industries from cross-industry enrichment
        industry_terms = filters["industries"]
        logger.info(f"🔍 [{thread_id}] Cross-industry fuzzy search: {len(industry_terms)} industries")
    elif filters.get("industry"):
        # Single industry (backward compatibility)
        industry_terms = [filters["industry"]]
        logger.info(f"🔍 [{thread_id}] Single industry fuzzy search: {filters['industry']}")

    if not industry_terms:
        return []

    try:
        # Process each industry term
        for industry_term in industry_terms:
            variations = await get_industry_variations(industry_term)
            logger.info(f"🔍 [{thread_id}] Fuzzy match with {len(variations)} variations for '{industry_term}'")

            for variation in variations[:3]:
                try:
                    query = client.table("companies").select("*")
                    # REMOVED: product_or_technology_area column doesn't exist, using only industries and description
                    query = query.or_(f"industries.cs.{{{variation}}},description.ilike.%{variation}%")

                    if filters.get("location"):
                        query = query.ilike("location", f"%{filters['location']}%")

                    query = query.range(offset, offset + limit - 1)

                    result = query.execute()
                    variation_companies = result.data or []
                    companies.extend(variation_companies)

                    logger.info(f"   Industry '{industry_term}' variation '{variation}': {len(variation_companies)} companies")

                except Exception as e:
                    logger.warning(f"⚠️ [{thread_id}] Industry '{industry_term}' variation '{variation}' failed: {e}")

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Fuzzy match failed: {e}")

    return companies


async def get_industry_variations(industry: str) -> List[str]:
    """Generate industry variations using LLM"""

    try:
        prompt = f"""Generate 5 variations for the industry: "{industry}"

Example: "AI" → ["Artificial Intelligence", "Machine Learning", "Deep Learning", "AI/ML", "Neural Networks"]

Return ONLY a JSON array of variations."""

        response = await llm.ainvoke(prompt)
        content = response.content

        import re
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            variations = json.loads(json_match.group())
            return variations[:5]

    except Exception as e:
        logger.warning(f"Failed to get variations: {e}")

    return [industry]


# Backward compatibility aliases
_supabase_fuzzy_match = supabase_fuzzy_match
_get_industry_variations = get_industry_variations
