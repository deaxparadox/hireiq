# backend/graph/nodes/search/strategies/fuzzy_match.py
"""
Fuzzy Match Strategy

Broader recall strategy using LLM-generated industry variations, then mapping
those terms to PredictLeads categories through runtime translator.

MOVED FROM legacy.py - Phase 4 refactor
"""

from typing import Dict, List, Any, Set
from supabase import Client
import json
import logging

from graph.components.search.strategies.text_search import _extract_location, _build_location_or_clause

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from core.llm import llm
from services.search.ontology_translator import (
    translate_industry_to_categories,
    translate_profession_to_onet,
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
    """Fuzzy match using variation -> category translation and jobs-backed retrieval."""
    normalized_keys = filters.get("_normalized_keys", {}) or {}
    # CA (matches): see text_search.py. Role / industry reads need multiple
    # key fallbacks because build_search_parameters uses `industry` and
    # never sets `target_role`.
    industry_key = (
        normalized_keys.get("target_industry")
        or filters.get("target_industry")
        or filters.get("industry")
    )
    role_key = (
        normalized_keys.get("target_role")
        or filters.get("target_role")
        or filters.get("role")
        or filters.get("current_role")
    )
    location = _extract_location(filters, normalized_keys)

    try:
        base_industry = industry_key or filters.get("industry") or filters.get("target_industry")
        if not base_industry:
            return []

        variations = await get_industry_variations(base_industry)
        candidate_categories: Set[str] = set()
        for term in [base_industry, *variations[:5]]:
            for cat in translate_industry_to_categories(term):
                candidate_categories.add(cat)

        onet_families = translate_profession_to_onet(role_key) if role_key else []
        retrieval_limit = min(limit * 3, 80)

        jobs_q = client.table("jobs").select("company_id").eq("status", "open")
        if candidate_categories:
            jobs_q = jobs_q.overlaps("categories", list(candidate_categories))
        if onet_families:
            # See exact_match.py: translator returns SOC code prefixes; DB
            # stores family NAMES in onet_family and full codes in onet_code.
            code_clauses = ",".join(
                f"onet_code.ilike.{c}%" for c in onet_families if c
            )
            if code_clauses:
                jobs_q = jobs_q.or_(code_clauses)
        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                jobs_q = jobs_q.or_(loc_clause)

        jobs_res = jobs_q.limit(retrieval_limit * 4).execute()
        company_ids: Set[str] = {
            row.get("company_id") for row in (jobs_res.data or []) if row.get("company_id")
        }
        if not company_ids:
            return []

        company_q = client.table("companies").select("*").in_("id", list(company_ids))
        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                company_q = company_q.or_(loc_clause)
        company_q = company_q.range(offset, offset + retrieval_limit - 1)
        result = company_q.execute()
        companies = result.data or []
        logger.info("✅ [%s] Fuzzy match returned %s companies", thread_id, len(companies))
        return companies
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; Supabase/Postgrest calls can fail for expected transport/DB issues.
        logger.error(f"❌ [{thread_id}] Fuzzy match failed: {e}")
        return []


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

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, json.JSONDecodeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; variation generation is best-effort.
        logger.warning(f"Failed to get variations: {e}")

    return [industry]


# Backward compatibility aliases
_supabase_fuzzy_match = supabase_fuzzy_match
_get_industry_variations = get_industry_variations
