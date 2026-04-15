"""
Exact Match Strategy (Sprint 2b)

Strict-ish retrieval based on runtime translator outputs and structured location.
No dropped-column filtering.
"""

from typing import Dict, List, Any, Set
from supabase import Client
import logging

import httpx
from graph.components.search.strategies.text_search import _extract_location, _build_location_or_clause
from postgrest.exceptions import APIError as PostgrestAPIError
from services.search.ontology_translator import (
    translate_industry_to_categories,
    translate_profession_to_onet,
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
    """Exact match retrieval against runtime-translated categories and O*NET families."""
    logger.info("🔍 [%s] Exact match with runtime translator", thread_id)
    try:
        normalized_keys = filters.get("_normalized_keys", {}) or {}
        # CA (matches): see text_search.py -- filter builder uses `industry`
        # key, never sets `target_role`. Check all variants.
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

        categories = translate_industry_to_categories(industry_key) if industry_key else []
        onet_families = translate_profession_to_onet(role_key) if role_key else []

        jobs_q = client.table("jobs").select("company_id").eq("status", "open")
        if categories:
            jobs_q = jobs_q.overlaps("categories", categories)
        if onet_families:
            # CA (matches): `translate_profession_to_onet` returns SOC code
            # prefixes like '15-1252' but jobs.onet_family stores family NAMES
            # (e.g. 'Computer and Mathematical'). Query jobs.onet_code with
            # prefix match instead so the filter actually works.
            code_clauses = ",".join(
                f"onet_code.ilike.{c}%" for c in onet_families if c
            )
            if code_clauses:
                jobs_q = jobs_q.or_(code_clauses)
        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                jobs_q = jobs_q.or_(loc_clause)

        retrieval_limit = max(limit * 3, 50)
        jobs_res = jobs_q.limit(retrieval_limit * 4).execute()
        company_ids: Set[str] = {
            row.get("company_id") for row in (jobs_res.data or []) if row.get("company_id")
        }

        if not company_ids:
            logger.info("🔍 [%s] Exact match found no job-backed company ids", thread_id)
            return []

        company_q = client.table("companies").select("*").in_("id", list(company_ids))
        if filters.get("company_name"):
            company_q = company_q.ilike("name", f"%{filters['company_name']}%")
        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                company_q = company_q.or_(loc_clause)
        company_q = company_q.range(offset, offset + retrieval_limit - 1)
        result = company_q.execute()
        companies = result.data or []
        logger.info("✅ [%s] Exact match returned %s companies", thread_id, len(companies))
        return companies
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; Supabase/Postgrest calls can fail for expected transport/DB issues.
        logger.error("❌ [%s] Exact match failed: %s", thread_id, e)
        return []


# Backward compatibility alias
_supabase_exact_match = supabase_exact_match
