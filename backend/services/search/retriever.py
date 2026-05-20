"""
Layer 2: retrieve() — Pure database retrieval from NormalizedContext.

Three parallel paths:
  A. Ontology-translated: industry keys → PL categories, role → O*NET codes → jobs → companies
  B. Raw industry ILIKE: raw_industry → companies.industry ILIKE
  C. Raw role ILIKE: raw_role → jobs.title ILIKE → companies

All paths share location filtering and company_name filtering.
Results are deduped by company id and blacklist-filtered.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from config.settings import settings
from services.search.normalized_context import NormalizedContext
from services.search.ontology_translator import (
    translate_industry_to_categories,
    translate_profession_to_onet,
    translate_user_industry_phrase_to_categories,
)
from graph.components.search.strategies.text_search import _build_location_or_clause
from graph.components.search.utils import get_supabase_client

logger = logging.getLogger(__name__)


# ── helpers ───────────────────────────────────────────────────────


def _sanitize_ilike(term: str) -> str:
    """Strip chars that break PostgREST ILIKE filters."""
    if not term:
        return ""
    return term.replace("%", "").replace("(", "").replace(")", "").replace(",", "")


def _build_category_set(ctx: NormalizedContext) -> List[str]:
    """
    Merge PL categories from:
    - normalized_keys["target_industry"] via translate_industry_to_categories
    - expanded_industry_terms via translate_user_industry_phrase_to_categories
    - transferable_industries via translate_user_industry_phrase_to_categories
    """
    cats: List[str] = []
    seen: Set[str] = set()

    _industry_keys = ctx.normalized_keys.get("target_industry_keys") or (
        [ctx.normalized_keys["target_industry"]] if ctx.normalized_keys.get("target_industry") else []
    )
    for industry_key in _industry_keys:
        source1 = translate_industry_to_categories(str(industry_key))
        for c in source1:
            if c not in seen:
                seen.add(c)
                cats.append(c)

    for term in ctx.expanded_industry_terms:
        source2 = translate_user_industry_phrase_to_categories(term)
        for c in source2:
            if c not in seen:
                seen.add(c)
                cats.append(c)

    for term in ctx.transferable_industries:
        source3 = translate_user_industry_phrase_to_categories(term)
        for c in source3:
            if c not in seen:
                seen.add(c)
                cats.append(c)

    logger.debug("[%s] CATEGORIES: %d total (industry_keys=%s, expanded=%d, transferable=%d)",
                 ctx.thread_id, len(cats), _industry_keys,
                 len(ctx.expanded_industry_terms), len(ctx.transferable_industries))
    return cats


def _build_onet_set(ctx: NormalizedContext) -> List[str]:
    """Translate role key → O*NET code prefixes."""
    role_key = ctx.normalized_keys.get("target_role") or ctx.normalized_keys.get("current_role")
    if not role_key:
        return []
    return translate_profession_to_onet(str(role_key))


_NON_GEOGRAPHIC = frozenset({
    "flexible", "hybrid", "remote", "onsite", "on-site", "on site",
    "worldwide", "anywhere", "global",
})


def _is_non_geographic_location(loc: str) -> bool:
    """Return True if value is a work-arrangement preference, not a place."""
    lower = loc.lower().strip()
    if lower in _NON_GEOGRAPHIC:
        return True
    if any(phrase in lower for phrase in ("open to", "flexible", "various location")):
        return True
    parts = [p.strip().lower() for p in lower.split(",") if p.strip()]
    if parts and all(p in _NON_GEOGRAPHIC or "open to" in p for p in parts):
        return True
    return False


def _resolve_location(ctx: NormalizedContext) -> str:
    """Extract a single location string from context, skipping work-arrangement values."""
    loc = ctx.location.value if ctx.location.is_set else ctx.raw_location
    if isinstance(loc, list):
        loc = ", ".join(str(v).strip() for v in loc if str(v).strip()) if loc else None
    loc_str = str(loc).strip() if loc else ""
    if loc_str and _is_non_geographic_location(loc_str):
        logger.info("[%s] Skipping non-geographic location: %r", ctx.thread_id, loc_str)
        return ""
    return loc_str


def _dedupe_by_id(companies: List[Dict]) -> List[Dict]:
    """Deduplicate company dicts by id, preserving first occurrence."""
    seen: Set[str] = set()
    result: List[Dict] = []
    for c in companies:
        cid = str(c.get("id") or c.get("company_id") or "")
        if not cid or cid in seen:
            continue
        seen.add(cid)
        result.append(c)
    return result


def _parse_deal_breaker_exclusions(deal_breakers: Any) -> List[str]:
    """Extract industry exclusion terms from deal_breakers for SQL NOT ILIKE filtering.

    Strips negation prefixes and returns up to 5 sanitized terms.
    Generic work-mode terms (remote, hybrid, overtime) are skipped to avoid
    over-restricting the industry filter.
    """
    if not deal_breakers:
        return []
    if isinstance(deal_breakers, str):
        deal_breakers = [deal_breakers]
    if not isinstance(deal_breakers, list):
        return []

    _SKIP = {"no", "not", "remote", "hybrid", "onsite", "office", "travel", "overtime",
             "hours", "commute", "relocation", "equity", "none"}
    terms: List[str] = []
    seen: Set[str] = set()

    for db in deal_breakers:
        if not db or not isinstance(db, str):
            continue
        clean = db.strip().lower()
        for prefix in ("no ", "not ", "avoid ", "exclude ", "without ", "no-"):
            if clean.startswith(prefix):
                clean = clean[len(prefix):].strip()
                break
        if len(clean) < 4 or any(c.isdigit() for c in clean) or clean in _SKIP:
            continue
        safe = _sanitize_ilike(clean)
        if safe and safe.lower() not in seen:
            seen.add(safe.lower())
            terms.append(safe)

    return terms[:5]


def _parse_work_mode_exclusions(deal_breakers: Any) -> List[str]:
    """Extract work-mode exclusion terms from deal_breakers for SQL NOT ILIKE on employment_type.

    Returns values that map to jobs.employment_type (e.g. "remote", "hybrid", "onsite").
    Only activates when explicitly negated: "no remote", "no hybrid", "no onsite".
    """
    if not deal_breakers:
        return []
    if isinstance(deal_breakers, str):
        deal_breakers = [deal_breakers]
    if not isinstance(deal_breakers, list):
        return []

    _WORK_MODE_MAP: Dict[str, str] = {
        "remote": "remote",
        "hybrid": "hybrid",
        "onsite": "onsite",
        "on-site": "onsite",
        "in-office": "onsite",
        "in office": "onsite",
        "office": "onsite",
    }
    exclusions: List[str] = []
    seen: Set[str] = set()

    for db in deal_breakers:
        if not db or not isinstance(db, str):
            continue
        clean = db.strip().lower()
        # Only apply if explicitly negated
        for prefix in ("no ", "not ", "avoid ", "exclude ", "no-"):
            if clean.startswith(prefix):
                rest = clean[len(prefix):].strip()
                mapped = _WORK_MODE_MAP.get(rest)
                if mapped and mapped not in seen:
                    seen.add(mapped)
                    exclusions.append(mapped)
                break

    return exclusions


def _build_industry_terms(ctx: NormalizedContext, cap: int = 7) -> List[str]:
    """Build industry ILIKE terms from raw, canonical, and ontology sources."""
    from core.ontology_cache import get_ontology_cache

    terms: List[str] = []
    seen: Set[str] = set()

    def _add(t: str) -> None:
        s = t.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            terms.append(s)

    if ctx.raw_industry:
        for p in ctx.raw_industry.split(","):
            _add(p)
    if ctx.industry and ctx.industry.is_set and ctx.industry.value:
        for p in str(ctx.industry.value).split(","):
            _add(p)
    ind_key = ctx.normalized_keys.get("target_industry")
    if ind_key:
        cache = get_ontology_cache()
        if cache:
            for dbt in cache.get_db_label_terms(str(ind_key), "industry", limit=7):
                _add(dbt)
    return terms[:cap]


def _apply_job_query_filters(
    query: Any,
    cutoff: Optional[str] = None,
    lang: Optional[str] = None,
    excluded_work_modes: Optional[List[str]] = None,
) -> Any:
    """Apply shared freshness/language/work-mode filters to a jobs query."""
    if cutoff:
        query = query.gte("last_seen_at", cutoff)
    if lang:
        from services.filtering.constants import LANGUAGE_ALIASES
        lang_parts = [p.strip() for p in lang.split(",") if p.strip()]
        lang_clauses: list = []
        for lp in lang_parts:
            safe_lp = _sanitize_ilike(lp)
            if not safe_lp:
                continue
            lang_clauses.append(f"language.ilike.%{safe_lp}%")
            lp_lower = safe_lp.lower()
            for code, mapped in LANGUAGE_ALIASES.items():
                if mapped == lp_lower:
                    lang_clauses.append(f"language.eq.{code}")
        if lang_clauses:
            lang_clauses.extend(["language.is.null", "language.eq."])
            query = query.or_(",".join(lang_clauses))
    for wm in (excluded_work_modes or []):
        query = query.not_.ilike("employment_type", f"%{wm}%")
    return query


def _apply_common_filters(
    companies: List[Dict],
    industry_terms: Optional[List[str]] = None,
    excluded_industry_terms: Optional[List[str]] = None,
    exclude_ids: Optional[Set[str]] = None,
    thread_id: str = "",
    path_label: str = "",
) -> List[Dict]:
    """Post-retrieval safety net applied to all path results."""
    if not companies:
        return companies
    pre = len(companies)

    if exclude_ids:
        companies = [
            c for c in companies
            if str(c.get("id") or c.get("company_id") or "") not in exclude_ids
        ]

    if industry_terms:
        def _matches(c: Dict) -> bool:
            ind = (c.get("industry") or "").lower()
            if not ind:
                return False
            return any(t.lower() in ind for t in industry_terms)
        companies = [c for c in companies if _matches(c)]

    if excluded_industry_terms:
        def _not_excluded(c: Dict) -> bool:
            ind = (c.get("industry") or "").lower()
            if not ind:
                return True
            return not any(t.lower() in ind for t in excluded_industry_terms)
        companies = [c for c in companies if _not_excluded(c)]

    removed = pre - len(companies)
    if removed:
        logger.info("[%s] common_filters(%s): %d -> %d (-%d)", thread_id, path_label, pre, len(companies), removed)
    return companies


# ── parallel retrieval paths ──────────────────────────────────────


async def _path_a_jobs_backed(
    client: Any,
    categories: List[str],
    onet_codes: List[str],
    location: str,
    company_name: Optional[str],
    cap: int,
    thread_id: str,
    cutoff: Optional[str] = None,
    industry_terms: Optional[List[str]] = None,
    lang: Optional[str] = None,
    excluded_industry_terms: Optional[List[str]] = None,
    excluded_work_modes: Optional[List[str]] = None,
) -> List[Dict]:
    """
    Path A: ontology-translated job matching.
    categories → jobs.overlaps + onet_code.ilike → company_ids → companies.
    """
    if not categories and not onet_codes:
        return []

    try:
        # Freshness gate restored after migration 031 added the
        # idx_jobs_status_last_seen composite index. The earlier comment
        # ("status='open' already guarantees freshness; skip date cutoff
        # to avoid full-table scans") was wrong on both counts:
        # PredictLeads keeps re-crawling evergreen listings (so 'open' +
        # posted_at from 2013 is real), and the index now covers the
        # status+last_seen_at predicate without a seq scan.
        query = client.table("jobs").select("company_id").eq("status", "open")
        query = _apply_job_query_filters(query, cutoff=cutoff, lang=lang, excluded_work_modes=excluded_work_modes)

        if categories:
            query = query.overlaps("categories", categories)
        if onet_codes:
            code_clauses = ",".join(f"onet_code.ilike.{c}%" for c in onet_codes if c)
            if code_clauses:
                query = query.or_(code_clauses)
        # Location filter skipped on jobs — location_data JSONB scan causes timeouts
        # on 90k rows. Companies table is filtered by location after joining.

        result = await query.limit(cap).execute()
        company_ids = {
            row.get("company_id")
            for row in (result.data or [])
            if row.get("company_id")
        }

        if not company_ids:
            logger.info("[%s] Path A: no matching jobs", thread_id)
            return []

        cq = client.table("companies").select("*")
        cq = cq.in_("id", list(company_ids))
        if company_name:
            cq = cq.ilike("name", f"%{_sanitize_ilike(company_name)}%")
        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                cq = cq.or_(loc_clause)
        # When industry terms are available, filter companies by industry to
        # prevent category contamination (PL categories are job functions like
        # "software_development", not company industries — they match broadly).
        if industry_terms:
            ind_clauses = ",".join(
                f"industry.ilike.%{_sanitize_ilike(t)}%"
                for t in industry_terms
                if _sanitize_ilike(t)
            )
            if ind_clauses:
                cq = cq.or_(ind_clauses)
        # Deal-breaker hard exclusion: drop companies whose industry matches a user exclusion term.
        for exc_term in (excluded_industry_terms or []):
            cq = cq.not_.ilike("industry", f"%{exc_term}%")

        cresult = await cq.limit(cap).execute()
        companies = cresult.data or []
        companies = _apply_common_filters(companies, industry_terms=industry_terms, excluded_industry_terms=excluded_industry_terms, thread_id=thread_id, path_label="A")
        logger.info("[%s] Path A: %d companies (cats=%d, onet=%d, ind_filter=%d, exc=%d)", thread_id, len(companies), len(categories), len(onet_codes), len(industry_terms or []), len(excluded_industry_terms or []))
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Path A failed: %s", thread_id, e)
        return []


async def _path_b_industry_ilike(
    client: Any,
    ctx: NormalizedContext,
    location: str,
    company_name: Optional[str],
    cap: int,
    thread_id: str,
    excluded_industry_terms: Optional[List[str]] = None,
) -> List[Dict]:
    """
    Path B: industry ILIKE using three sources (no tokenization):
      1. raw_industry (user's exact words)
      2. ctx.industry.value (canonical name from Layer 1)
      3. get_db_label_terms(key, "industry") (ontology's DB-matching terms)
    """
    from core.ontology_cache import get_ontology_cache

    terms: List[str] = []
    seen: Set[str] = set()

    def _add(t: str) -> None:
        safe = _sanitize_ilike(t.strip())
        if safe and safe.lower() not in seen:
            seen.add(safe.lower())
            terms.append(safe)

    if ctx.raw_industry:
        for part in ctx.raw_industry.split(","):
            _add(part)

    if ctx.industry and ctx.industry.is_set and ctx.industry.value:
        for part in str(ctx.industry.value).split(","):
            _add(part)

    _b_industry_keys = ctx.normalized_keys.get("target_industry_keys") or (
        [ctx.normalized_keys["target_industry"]] if ctx.normalized_keys.get("target_industry") else []
    )
    cache = get_ontology_cache() if _b_industry_keys else None
    if _b_industry_keys and cache:
        for _bik in _b_industry_keys:
            for db_term in cache.get_db_label_terms(str(_bik), "industry", limit=7):
                _add(db_term)

    # Synonym fallback: only when precise terms (raw + canonical + db_labels)
    # produce fewer than 3 ILIKE options (e.g. AI, Fintech).
    # Skip short synonyms (<4 chars) — "ai", "ml", "PR" match too broadly in ILIKE.
    if len(terms) < 3 and cache and ctx.raw_industry:
        for syn in cache.get_synonyms_for_term(ctx.raw_industry, "industry"):
            if len(syn.strip()) >= 4:
                _add(syn)

    logger.info(f"PATH B TERMS ({len(terms)}): {terms}")
    if not terms:
        return []

    # Cap at 7 terms to prevent statement timeout on 18K+ companies table.
    # Terms are ordered by specificity: raw → canonical → db_labels → synonyms.
    # (9+ terms caused timeout; 7 is safe while keeping key labels like "Financial Services")
    if len(terms) > 7:
        logger.info("[%s] Path B: capping ILIKE terms %d → 7: dropped %s", thread_id, len(terms), terms[7:])
        terms = terms[:7]

    try:
        query = client.table("companies").select("*")
        ilike_clauses = ",".join(f"industry.ilike.%{t}%" for t in terms)
        query = query.or_(ilike_clauses)
        if company_name:
            query = query.ilike("name", f"%{_sanitize_ilike(company_name)}%")
        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                query = query.or_(loc_clause)
        for exc_term in (excluded_industry_terms or []):
            query = query.not_.ilike("industry", f"%{exc_term}%")

        result = await query.limit(cap).execute()
        companies = result.data or []

        # Only return companies that have at least 1 open job.
        # PostgREST silently caps results at 1000 rows, so batch the
        # lookup to avoid missing companies whose IDs fall outside the
        # first 1000 returned rows.
        if companies:
            cids = [str(c["id"]) for c in companies if c.get("id")]
            if cids:
                try:
                    has_jobs: Set[str] = set()
                    _BATCH = 100
                    for i in range(0, len(cids), _BATCH):
                        chunk = cids[i : i + _BATCH]
                        jr = await client.table("jobs").select("company_id").in_(
                            "company_id", chunk
                        ).eq("status", "open").limit(1000).execute()
                        has_jobs.update(str(r["company_id"]) for r in (jr.data or []) if r.get("company_id"))
                    pre = len(companies)
                    companies = [c for c in companies if str(c.get("id")) in has_jobs]
                    if pre != len(companies):
                        logger.info("[%s] Path B job-existence: %d → %d", thread_id, pre, len(companies))
                except (PostgrestAPIError, httpx.HTTPError, TimeoutError) as e:
                    logger.warning("[%s] Path B job check failed (keeping all): %s", thread_id, e)

        companies = _apply_common_filters(companies, excluded_industry_terms=excluded_industry_terms, thread_id=thread_id, path_label="B")
        logger.info(f"PATH B RESULT: {len(companies)} companies")
        logger.info("[%s] Path B: %d companies (%d ilike terms: %s)", thread_id, len(companies), len(terms), terms[:5])
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Path B failed: %s", thread_id, e)
        return []


async def _path_c_job_title_ilike(
    client: Any,
    raw_role: Optional[str],
    location: str,
    company_name: Optional[str],
    cap: int,
    thread_id: str,
    cutoff: Optional[str] = None,
    lang: Optional[str] = None,
    excluded_industry_terms: Optional[List[str]] = None,
    excluded_work_modes: Optional[List[str]] = None,
    industry_terms: Optional[List[str]] = None,
) -> List[Dict]:
    """
    Path C: raw role string → jobs.title ILIKE → company_ids → companies.
    Catches job titles by raw text when ontology mapping misses.
    """
    if not raw_role:
        return []

    # Split comma-separated roles into individual ILIKE terms
    role_parts = [_sanitize_ilike(p.strip()) for p in raw_role.split(",") if p.strip()]
    role_parts = [p for p in role_parts if p]
    if not role_parts:
        return []

    try:
        # Freshness gate restored after migration 031 added the
        # idx_jobs_status_last_seen composite index. See _path_a_jobs_backed
        # above for the rationale — same fix, same index covers both paths.
        jq = client.table("jobs").select("company_id").eq("status", "open")
        jq = _apply_job_query_filters(jq, cutoff=cutoff, lang=lang, excluded_work_modes=excluded_work_modes)
        if len(role_parts) == 1:
            jq = jq.ilike("title", f"%{role_parts[0]}%")
        else:
            role_clauses = ",".join(f"title.ilike.%{p}%" for p in role_parts)
            jq = jq.or_(role_clauses)
        # Location filter skipped on jobs — location_data JSONB scan causes timeouts
        # on 90k rows. Companies table is filtered by location after joining.

        jresult = await jq.limit(cap).execute()
        company_ids = {
            row.get("company_id")
            for row in (jresult.data or [])
            if row.get("company_id")
        }

        if not company_ids:
            logger.info("[%s] Path C: no matching jobs for role %r", thread_id, raw_role)
            return []

        cq = client.table("companies").select("*")
        cq = cq.in_("id", list(company_ids))
        if company_name:
            cq = cq.ilike("name", f"%{_sanitize_ilike(company_name)}%")
        if location:
            loc_clause = _build_location_or_clause(location)
            if loc_clause:
                cq = cq.or_(loc_clause)
        if industry_terms:
            ind_clauses = ",".join(
                f"industry.ilike.%{_sanitize_ilike(t)}%"
                for t in industry_terms
                if _sanitize_ilike(t)
            )
            if ind_clauses:
                cq = cq.or_(ind_clauses)
        for exc_term in (excluded_industry_terms or []):
            cq = cq.not_.ilike("industry", f"%{exc_term}%")

        cresult = await cq.limit(cap).execute()
        companies = cresult.data or []
        companies = _apply_common_filters(companies, industry_terms=industry_terms, excluded_industry_terms=excluded_industry_terms, thread_id=thread_id, path_label="C")
        logger.info("[%s] Path C: %d companies (raw_role=%r, ind_filter=%d, exc=%d)", thread_id, len(companies), raw_role, len(industry_terms or []), len(excluded_industry_terms or []))
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Path C failed: %s", thread_id, e)
        return []


# ── blacklist ─────────────────────────────────────────────────────


async def _fetch_blacklist(client: Any, thread_id: str) -> Set[str]:
    """Fetch globally blacklisted company IDs (best-effort)."""
    try:
        result = await client.table("company_blacklist").select("company_id").execute()
        ids = {
            str(row.get("company_id"))
            for row in (result.data or [])
            if row.get("company_id")
        }
        if ids:
            logger.info("[%s] Blacklist: %d companies", thread_id, len(ids))
        return ids
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.warning("[%s] Blacklist fetch failed: %s", thread_id, e)
        return set()


# ── main entry point ──────────────────────────────────────────────


async def retrieve(ctx: NormalizedContext, limit: int = 200, exclude_ids: Optional[Set[str]] = None) -> List[Dict]:
    """
    Layer 2: Pure database retrieval from NormalizedContext.

    Runs three parallel paths (ontology jobs, raw industry, raw role),
    deduplicates by company id, applies blacklist, excludes already-shown
    companies (for "show me more"), and caps at limit.

    Returns raw company dicts (no scoring, no tiering).
    """
    thread_id = ctx.thread_id

    client, client_error = await get_supabase_client()
    if not client:
        logger.error("[%s] retrieve: Supabase unavailable: %s", thread_id, client_error)
        return []

    categories = _build_category_set(ctx)
    onet_codes = _build_onet_set(ctx)
    location = _resolve_location(ctx)
    company_name_val = ctx.company_name.value if ctx.company_name.is_set else None
    cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.max_job_age_days)).isoformat()

    # Language filter for SQL jobs query (moved from ranker to retriever)
    lang_filter = (ctx.working_language.value or "").strip() if ctx.working_language and ctx.working_language.value else ""

    # Deal-breaker hard exclusion terms for companies SQL query
    db_raw = ctx.deal_breakers.value if ctx.deal_breakers and ctx.deal_breakers.is_set else []
    excluded_industry_terms = _parse_deal_breaker_exclusions(db_raw)
    if excluded_industry_terms:
        logger.info("[%s] Deal-breaker industry exclusions: %s", thread_id, excluded_industry_terms)

    # Deal-breaker work-mode exclusions for jobs SQL query (employment_type filter)
    excluded_work_modes = _parse_work_mode_exclusions(db_raw)
    if excluded_work_modes:
        logger.info("[%s] Deal-breaker work-mode exclusions: %s", thread_id, excluded_work_modes)

    # Profile role should influence tiering (Layer 3), not narrow retrieval.
    # Only use onet_codes in Path A when role was explicitly mentioned.
    _ef = ctx.explicit_fields or set()
    onet_for_path_a = onet_codes if "target_role" in _ef else []

    cap = max(limit * 3, 300)

    industry_terms = _build_industry_terms(ctx, cap=7)

    logger.info(
        "[%s] retrieve: cats=%d onet=%d (path_a=%d) loc=%r raw_ind=%r raw_role=%r company=%r ind_filter=%s lang=%r exc=%s",
        thread_id, len(categories), len(onet_codes), len(onet_for_path_a), location,
        ctx.raw_industry, ctx.raw_role, company_name_val, industry_terms,
        lang_filter or None, excluded_industry_terms,
    )

    async def _run_paths(loc: str) -> List[Dict]:
        """Run all 3 retrieval paths with given location and return deduped results."""
        pa, pb, pc = await asyncio.gather(
            _path_a_jobs_backed(client, categories, onet_for_path_a, loc, company_name_val, cap, thread_id, cutoff=cutoff, industry_terms=industry_terms, lang=lang_filter or None, excluded_industry_terms=excluded_industry_terms, excluded_work_modes=excluded_work_modes or None),
            _path_b_industry_ilike(client, ctx, loc, company_name_val, cap, thread_id, excluded_industry_terms=excluded_industry_terms),
            _path_c_job_title_ilike(client, ctx.raw_role, loc, company_name_val, cap, thread_id, cutoff=cutoff, lang=lang_filter or None, excluded_industry_terms=excluded_industry_terms, excluded_work_modes=excluded_work_modes or None, industry_terms=industry_terms),
            return_exceptions=True,
        )
        paths = []
        for label, result in [("A", pa), ("B", pb), ("C", pc)]:
            if isinstance(result, BaseException):
                logger.error("[%s] Path %s exception: %s", thread_id, label, result)
                paths.append([])
            else:
                paths.append(result)
        ef = ctx.explicit_fields or set()
        if "target_role" in ef and ctx.raw_role:
            merged = list(paths[2]) + list(paths[0]) + list(paths[1])
        else:
            merged = list(paths[0]) + list(paths[1]) + list(paths[2])
        return _dedupe_by_id(merged)

    # Run paths + blacklist in parallel
    deduped, blacklist_ids = await asyncio.gather(
        _run_paths(location),
        _fetch_blacklist(client, thread_id),
        return_exceptions=True,
    )
    if isinstance(deduped, BaseException):
        logger.error("[%s] _run_paths exception: %s", thread_id, deduped)
        deduped = []
    if isinstance(blacklist_ids, BaseException):
        logger.error("[%s] Blacklist exception: %s", thread_id, blacklist_ids)
        blacklist_ids = set()

    # Location fallback: if location filter killed all results, retry without it.
    if not deduped and location:
        logger.info("[%s] retrieve: 0 results with location=%r, retrying without location filter", thread_id, location)
        deduped = await _run_paths("")

    # Blacklist exclusion
    if blacklist_ids:
        pre_count = len(deduped)
        deduped = [
            c for c in deduped
            if str(c.get("id") or c.get("company_id") or "") not in blacklist_ids
        ]
        if pre_count != len(deduped):
            logger.info("[%s] Blacklist excluded %d companies", thread_id, pre_count - len(deduped))

    # Exclude already-shown companies ("show me more" pagination)
    if exclude_ids:
        pre_exclude = len(deduped)
        deduped = [
            c for c in deduped
            if str(c.get("id") or c.get("company_id") or "") not in exclude_ids
        ]
        logger.info("[%s] Excluded %d already-shown companies", thread_id, pre_exclude - len(deduped))

    # Cap at caller's limit — L3 scoring + quality floor handle precision filtering
    result = deduped[:limit]
    logger.info(
        "[%s] retrieve: %d deduped → %d after blacklist/exclude → %d capped (limit=%d)",
        thread_id, len(deduped), len(deduped), len(result), limit,
    )
    return result
