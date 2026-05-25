# backend/graph/nodes/search/strategies/text_search.py
"""
Text Search Strategy (Sprint 2b)

Post-schema-migration strategy:
- Uses jobs.categories + jobs.onet_family for domain matching
- Uses companies.location_data / jobs.location_data for structured location matching
- Avoids dropped columns (industry_key, location_key, company_type, etc.)
"""

from typing import Dict, List, Any, Set
import logging

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from services.search.ontology_translator import (
    translate_industry_to_categories,
    translate_profession_to_onet,
)
from utils.sql import escape_ilike

logger = logging.getLogger(__name__)

__all__ = ["supabase_text_search"]


def _extract_location(filters: Dict[str, Any], normalized_keys: Dict[str, Any]) -> str:
    for source in (filters, normalized_keys):
        loc = source.get("target_location") or source.get("location")
        if isinstance(loc, list):
            loc = loc[0] if loc else None
        if loc and isinstance(loc, str):
            return loc.strip()
    return ""


def _parse_location_parts(location: str) -> Dict[str, str]:
    """
    Split a normalized location string into its structured parts.

    Location-schema normalization expands a country like "Netherlands" into
    ["Amsterdam, Netherlands", "Rotterdam, Netherlands", ...] -- each entry
    is "<city>, <country>". Previously we plugged the whole string into both
    the city filter and the country filter, producing nonsense like
    `location_data.cs.[{"country":"Amsterdam, Netherlands"}]`. Worse, the
    embedded comma broke PostgREST's OR-list parser (the comma is its list
    delimiter) and every query returned 400 Bad Request.

    Returns a dict with the most specific part we can safely use.
    """
    if not location:
        return {"city": "", "country": "", "fallback": ""}
    parts = [p.strip() for p in location.split(",") if p.strip()]
    if len(parts) >= 2:
        # "<city>, <country>"  (e.g. "Amsterdam, Netherlands")
        return {"city": parts[0], "country": parts[-1], "fallback": parts[-1]}
    if len(parts) == 1:
        # bare name; could be city or country -- use as text fallback
        return {"city": "", "country": parts[0], "fallback": parts[0]}
    return {"city": "", "country": "", "fallback": ""}


def _build_location_or_clause(location: str) -> str:
    """
    Build a PostgREST `.or_()` clause for a location filter that is safe
    against embedded commas. Returns "" if location is unusable.

    Handles both "city, country" ("Amsterdam, Netherlands") and
    "country, country" ("Netherlands, Belgium") by generating ilike fallbacks
    for every comma-separated part, not just the last one.
    """
    raw_parts = [p.strip() for p in location.split(",") if p.strip()]
    parts = _parse_location_parts(location)
    terms: List[str] = []
    if parts["city"]:
        terms.append(f'location_data.cs.[{{"city":"{parts["city"]}"}}]')
    if parts["country"]:
        terms.append(f'location_data.cs.[{{"country":"{parts["country"]}"}}]')
    # Generate ilike for ALL comma-separated parts so that "Netherlands, Belgium"
    # matches companies in Netherlands as well as Belgium, not just Belgium.
    seen: set = set()
    for p in raw_parts:
        term = f"location.ilike.%{escape_ilike(p)}%"
        if term not in seen:
            seen.add(term)
            terms.append(term)
    return ",".join(terms)


async def _job_company_ids(
    client: Any,
    categories: List[str],
    onet_families: List[str],
    location: str,
    cap: int,
) -> Set[str]:
    query = client.table("jobs").select("company_id").eq("status", "open")

    if categories:
        query = query.overlaps("categories", categories)
    if onet_families:
        # See exact_match.py: translator returns SOC code prefixes; DB
        # stores family NAMES in onet_family and full codes in onet_code.
        code_clauses = ",".join(
            f"onet_code.ilike.{c}%" for c in onet_families if c
        )
        if code_clauses:
            query = query.or_(code_clauses)
    if location:
        loc_clause = _build_location_or_clause(location)
        if loc_clause:
            query = query.or_(loc_clause)

    result = await query.limit(cap).execute()
    return {row.get("company_id") for row in (result.data or []) if row.get("company_id")}


async def supabase_text_search(
    client: Any,
    filters: Dict,
    limit: int,
    offset: int,
    thread_id: str
) -> List[Dict]:
    """Primary text search using runtime ontology translator + jobs join path."""
    logger.info("🔍 [%s] TEXT SEARCH (runtime translator + jobs join)", thread_id)
    try:
        normalized_keys = filters.get("_normalized_keys", {}) or {}

        # CA (matches): build_search_parameters writes `industry` (not
        # `target_industry`) and doesn't write `target_role` at all, so the
        # old reads were always None in practice. Try every variant before
        # giving up.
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
        company_name = filters.get("company_name")
        location = _extract_location(filters, normalized_keys)

        categories = translate_industry_to_categories(industry_key) if industry_key else []
        onet_families = translate_profession_to_onet(role_key) if role_key else []

        retrieval_limit = max(limit * 5, 150)
        company_ids = await _job_company_ids(
            client=client,
            categories=categories,
            onet_families=onet_families,
            location=location,
            cap=retrieval_limit * 5,
        )

        query = client.table("companies").select("*")
        raw_user_term = filters.get("_raw_user_term")
        or_clauses = []
        if company_ids:
            ids_csv = ",".join(company_ids)
            or_clauses.append(f"id.in.({ids_csv})")
        if raw_user_term:
            safe_term = escape_ilike(raw_user_term).replace("(", "").replace(")", "").replace(",", "")
            or_clauses.append(f"industry.ilike.%{safe_term}%")
        if or_clauses:
            query = query.or_(",".join(or_clauses))
        elif not company_name and not location:
            return []

        if company_name:
            query = query.ilike("name", f"%{escape_ilike(company_name)}%")

        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                query = query.or_(loc_clause)

        query = query.range(offset, offset + retrieval_limit - 1)
        result = await query.execute()
        companies = result.data or []
        logger.info("✅ [%s] TEXT SEARCH: %s companies", thread_id, len(companies))
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; Supabase/Postgrest calls can fail for expected transport/DB issues.
        logger.error("❌ [%s] Text search failed: %s", thread_id, e)
        return []


_supabase_text_search = supabase_text_search
