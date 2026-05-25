"""
Layer 2: retrieve() — Pure database retrieval from NormalizedContext.

Industry-first retrieval with 3 parallel channels:
  A. Industry channel:   industry expansion → companies.industry ILIKE
  B. LMR channel:        persona-recommended industries → companies
  C. KG-adjacent channel: industry→INDUSTRY_ADJACENT KG edges → companies

Phase 1: 3 channels in parallel
Phase 2: Merge + dedup + blacklist + LOCATION HARD FILTER + cap (200 companies)
Phase 3: Two parallel job-fetch paths (role-match + skill-match)
Phase 4: Attach deduped jobs + compute aggregates per company

Returns companies with _jobs, _open_job_count, _most_recent_job_seen_at attached.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from config.search_config import TIERING_MAX_JOBS_PER_COMPANY
from config.settings import settings
from core.knowledge_graph import get_knowledge_graph, EdgeType
from core.ontology_cache import get_ontology_cache
from services.search.normalized_context import NormalizedContext
from services.search.industry_expansion import expand_for_search
from graph.components.search.utils import get_supabase_client
from utils.sql import escape_ilike

logger = logging.getLogger(__name__)


# ── helpers ───────────────────────────────────────────────────────


def _sanitize_ilike(term: str) -> str:
    """Escape ILIKE wildcards and strip PostgREST syntax chars.

    Uses escape_ilike() to backslash-escape %, _, and \\ (ILIKE wildcards),
    then strips (, ), and , which break PostgREST .or_() filter syntax.
    """
    if not term:
        return ""
    escaped = escape_ilike(term)
    return escaped.replace("(", "").replace(")", "").replace(",", "")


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
    """Extract industry exclusion terms from deal_breakers for SQL NOT ILIKE filtering."""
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



def _apply_job_query_filters(
    query: Any,
    cutoff: Optional[str] = None,
    lang: Optional[str] = None,
) -> Any:
    """Apply shared freshness/language filters to a jobs query.

    Work-mode filtering removed: jobs table has no work_arrangement column.
    employment_type holds contract types (full time, contract, intern), not
    onsite/remote/hybrid. 69% of jobs have NULL employment_type, so any
    NOT ILIKE filter on it silently drops the majority of results.
    """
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


def _build_role_terms(ctx: NormalizedContext) -> List[str]:
    """Build role ILIKE terms from raw_role + profession expansion.

    Min-length gate (4 chars) prevents short abbreviations from wildcard ILIKE
    matches — same rationale as _build_industry_terms.
    """
    _MIN_ILIKE_LEN = 4
    terms: List[str] = []
    seen: Set[str] = set()

    def _add(t: str) -> None:
        safe = _sanitize_ilike(t.strip())
        if safe and len(safe) >= _MIN_ILIKE_LEN and safe.lower() not in seen:
            seen.add(safe.lower())
            terms.append(safe)

    if ctx.raw_role:
        for part in ctx.raw_role.split(","):
            _add(part)

    role_keys = ctx.normalized_keys.get("target_role_keys") or []
    if not role_keys:
        single = ctx.normalized_keys.get("target_role")
        if single:
            role_keys = [single]
    for rk in role_keys:
        for t in expand_for_search(str(rk), "profession"):
            _add(t)

    return terms[:10 * max(len(role_keys), 1)]


def _build_industry_terms(ctx: NormalizedContext) -> List[str]:
    """Build industry ILIKE terms from raw, canonical, and ontology expansion.

    No artificial cap — expand_for_search returns all valid terms including
    canonical, parent, db_labels, synonyms, siblings, and children.

    Min-length gate (4 chars) prevents short abbreviations like "EV", "AI", "IT"
    from producing wildcard ILIKE matches on unrelated industries (e.g. %EV%
    matching "Events", "Beverages", "Development").  The expanded terms from
    expand_for_search() already enforce this threshold.
    """
    _MIN_ILIKE_LEN = 4
    terms: List[str] = []
    seen: Set[str] = set()

    def _add(t: str) -> None:
        s = t.strip()
        if s and len(s) >= _MIN_ILIKE_LEN and s.lower() not in seen:
            seen.add(s.lower())
            terms.append(s)

    if ctx.raw_industry:
        for p in ctx.raw_industry.split(","):
            _add(p)
    if ctx.industry and ctx.industry.is_set and ctx.industry.value:
        for p in str(ctx.industry.value).split(","):
            _add(p)

    ind_keys = ctx.normalized_keys.get("target_industry_keys") or []
    if not ind_keys:
        single = ctx.normalized_keys.get("target_industry")
        if single:
            ind_keys = [single]
    for ind_key in ind_keys:
        for t in expand_for_search(str(ind_key), "industry"):
            _add(t)

    return terms


# ── semantic channels ────────────────────────────────────────────


async def _channel_a_industry(
    client: Any,
    industry_terms: List[str],
    company_type: Optional[str],
    excluded_industry_terms: Optional[List[str]],
    cap: int,
    thread_id: str,
) -> List[Dict]:
    """
    Channel A — Industry: find companies whose industry matches user's target.
    No location filter — pure industry signal. Job attachment happens in Phase 3.

    NOTE: company_type param is accepted but NOT used as a hard filter.
    User's target_company_type stores preference labels ("Startups", "Scale-ups")
    that don't match the DB column values ("Privately Held", "Public Company").
    Company type preference is applied as a soft signal in the ranker instead.
    """
    if not industry_terms:
        return []

    try:
        query = client.table("companies").select("*")
        ilike_clauses = ",".join(f"industry.ilike.%{_sanitize_ilike(t)}%" for t in industry_terms if _sanitize_ilike(t))
        if not ilike_clauses:
            return []
        query = query.or_(ilike_clauses)

        for exc_term in (excluded_industry_terms or []):
            safe_exc = _sanitize_ilike(exc_term)
            if safe_exc:
                query = query.not_.ilike("industry", f"%{safe_exc}%")

        result = await query.limit(cap).execute()
        companies = result.data or []

        logger.info("[%s] Channel A (industry): %d companies (terms=%s)",
                    thread_id, len(companies), industry_terms[:3])
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Channel A failed: %s", thread_id, e)
        return []


async def _channel_b_lmr(
    client: Any,
    lmr_industries: List[str],
    cap: int,
    thread_id: str,
) -> List[Dict]:
    """
    Channel B — LMR: find companies in persona-recommended industries.
    Takes LMR industry list from user_profile's labor_market_research.recommended_industries.
    Returns empty list when user has no LMR data (no persona assessment).

    Queries each LMR industry separately with a proportional cap so every
    recommended industry gets fair representation (previously "Technology"
    consumed all 200 slots).
    """
    if not lmr_industries:
        return []

    valid = [ind.strip() for ind in lmr_industries if ind.strip()]
    if not valid:
        return []

    per_ind_cap = max(cap // len(valid), 30)

    try:
        all_companies: List[Dict] = []
        seen_ids: Set[str] = set()

        for ind in valid:
            terms: List[str] = []
            seen_terms: Set[str] = set()
            for t in expand_for_search(ind, "industry"):
                tl = t.strip().lower()
                if tl and tl not in seen_terms:
                    seen_terms.add(tl)
                    terms.append(t.strip())
            if ind.lower() not in seen_terms:
                terms.append(ind)

            ilike_clauses = ",".join(
                f"industry.ilike.%{_sanitize_ilike(t)}%"
                for t in terms
                if _sanitize_ilike(t)
            )
            if not ilike_clauses:
                continue

            result = await client.table("companies").select("*").or_(ilike_clauses).limit(per_ind_cap).execute()
            for c in (result.data or []):
                cid = str(c.get("id") or "")
                if cid and cid not in seen_ids:
                    seen_ids.add(cid)
                    all_companies.append(c)

        logger.info("[%s] Channel B (LMR): %d companies from %d LMR industries",
                    thread_id, len(all_companies), len(valid))
        return all_companies[:cap]

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Channel B failed: %s", thread_id, e)
        return []


async def _channel_c_kg_adjacent(
    client: Any,
    target_industry_keys: List[str],
    excluded_industry_terms: Optional[List[str]],
    cap: int,
    thread_id: str,
) -> List[Dict]:
    """
    Channel C — KG-adjacent: find companies in industries adjacent to the user's
    target industry via knowledge graph INDUSTRY_ADJACENT edges.
    """
    if not target_industry_keys:
        return []

    try:
        kg = get_knowledge_graph()
        industry_keys: Set[str] = set()
        for ik in target_industry_keys:
            edges = kg.get_neighbors(f"industry:{ik}", edge_type=EdgeType.INDUSTRY_ADJACENT, min_weight=0.3, limit=10)
            for edge in edges:
                if ":" in edge.dst:
                    industry_keys.add(edge.dst.split(":", 1)[1])

        if not industry_keys:
            logger.info("[%s] Channel C: no KG adjacent industries for %s", thread_id, target_industry_keys[:3])
            return []

        # Expand each industry key to ILIKE terms
        all_terms: List[str] = []
        seen: Set[str] = set()
        for ik in industry_keys:
            for t in expand_for_search(ik, "industry"):
                tl = t.strip().lower()
                if tl and tl not in seen:
                    seen.add(tl)
                    all_terms.append(t.strip())

        if not all_terms:
            return []

        ilike_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in all_terms
            if _sanitize_ilike(t)
        )
        if not ilike_clauses:
            return []

        query = client.table("companies").select("*").or_(ilike_clauses)

        for exc_term in (excluded_industry_terms or []):
            safe_exc = _sanitize_ilike(exc_term)
            if safe_exc:
                query = query.not_.ilike("industry", f"%{safe_exc}%")

        result = await query.limit(cap).execute()
        companies = result.data or []

        logger.info("[%s] Channel C (KG-adjacent): %d companies from %d KG industries (source=%s)",
                    thread_id, len(companies), len(industry_keys), target_industry_keys[:3])
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, RuntimeError) as e:
        logger.error("[%s] Channel C failed: %s", thread_id, e)
        return []


# ── location filter (Phase 2) ────────────────────────────────────


def _apply_location_filter(
    companies: List[Dict],
    location: str,
    location_keys: List[str],
    thread_id: str,
) -> List[Dict]:
    """In-memory location hard filter using expanded location terms from ontology."""
    if not companies:
        return companies

    # Build expanded location term set
    loc_terms: Set[str] = set()

    if location:
        for part in location.split(","):
            p = part.strip().lower()
            if p:
                loc_terms.add(p)

    for lk in (location_keys or []):
        for t in expand_for_search(str(lk), "location", cap=30):
            tl = t.strip().lower()
            if tl:
                loc_terms.add(tl)

    if not loc_terms:
        return companies

    def _matches_location(c: Dict) -> bool:
        # Check company["location"] string field
        comp_loc = (c.get("location") or "").lower()
        if comp_loc:
            for term in loc_terms:
                if term in comp_loc:
                    return True

        # Check company["location_data"] list-of-dicts field
        loc_data = c.get("location_data")
        if isinstance(loc_data, list):
            for entry in loc_data:
                if not isinstance(entry, dict):
                    continue
                for field in ("city", "country"):
                    val = (entry.get(field) or "").lower()
                    if val:
                        for term in loc_terms:
                            if term in val:
                                return True
        return False

    filtered = [c for c in companies if _matches_location(c)]
    logger.info("[%s] Phase 2 location filter: %d -> %d (-%d)",
                thread_id, len(companies), len(filtered), len(companies) - len(filtered))
    return filtered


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


# ── batch job fetch (Phase 3) — dual paths ───────────────────────

_JOB_SELECT = (
    "id, company_id, title, description, seniority, location, location_data, status, "
    "posted_at, last_seen_at, first_seen_at, language, salary_min, salary_max, "
    "salary_min_usd, salary_max_usd, salary_time_unit, employment_type, "
    "categories, tags, extracted_skills, onet_code, onet_family, "
    "onet_occupation, source_url"
)

_BATCH = 50
_REFETCH_BATCH = 20


async def _batch_fetch_role_jobs(
    client: Any,
    companies: List[Dict],
    role_terms: List[str],
    cutoff: str,
    thread_id: str,
    lang: Optional[str] = None,
) -> Dict[str, List[Dict]]:
    """Batch-fetch open jobs matching role terms for a set of companies."""
    company_ids = [
        str(c.get("id") or c.get("company_id"))
        for c in companies
        if c.get("id") or c.get("company_id")
    ]
    if not company_ids or not role_terms:
        return {}

    jobs_by_company: Dict[str, List[Dict]] = {}

    try:
        t_start = time.monotonic()
        n_batches = 0

        sanitized = [_sanitize_ilike(t) for t in role_terms if _sanitize_ilike(t)]
        if not sanitized:
            return {}
        role_or = ",".join(
            [f"title.ilike.%{s}%" for s in sanitized]
            + [f"onet_occupation.ilike.%{s}%" for s in sanitized]
        )

        for i in range(0, len(company_ids), _BATCH):
            chunk = company_ids[i : i + _BATCH]
            jq = client.table("jobs").select(_JOB_SELECT).in_(
                "company_id", chunk
            ).eq("status", "open")
            jq = jq.or_(role_or)
            jq = _apply_job_query_filters(jq, cutoff=cutoff, lang=lang)
            result = await jq.limit(1000).execute()
            n_batches += 1

            for job in (result.data or []):
                cid = str(job.get("company_id", ""))
                if cid not in jobs_by_company:
                    jobs_by_company[cid] = []
                if len(jobs_by_company[cid]) < TIERING_MAX_JOBS_PER_COMPANY:
                    jobs_by_company[cid].append(job)

        # Refetch missing companies
        _missing = [cid for cid in company_ids if cid not in jobs_by_company]
        n_refetch = 0
        if _missing:
            for i in range(0, len(_missing), _REFETCH_BATCH):
                chunk = _missing[i : i + _REFETCH_BATCH]
                jq = client.table("jobs").select(_JOB_SELECT).in_(
                    "company_id", chunk
                ).eq("status", "open")
                jq = jq.or_(role_or)
                jq = _apply_job_query_filters(jq, cutoff=cutoff, lang=lang)
                _r = await jq.limit(500).execute()
                n_refetch += 1
                for job in (_r.data or []):
                    cid = str(job.get("company_id", ""))
                    if cid not in jobs_by_company:
                        jobs_by_company[cid] = []
                    if len(jobs_by_company[cid]) < TIERING_MAX_JOBS_PER_COMPANY:
                        jobs_by_company[cid].append(job)

        t_end = time.monotonic()
        total_jobs = sum(len(v) for v in jobs_by_company.values())
        logger.info(
            "[%s] Phase 3 role jobs: %d jobs for %d/%d companies (%.2fs, %d+%d queries)",
            thread_id, total_jobs, len(jobs_by_company), len(company_ids),
            t_end - t_start, n_batches, n_refetch,
        )

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.warning("[%s] Role job fetch failed: %s", thread_id, e)

    return jobs_by_company


async def _batch_fetch_skill_jobs(
    client: Any,
    companies: List[Dict],
    user_skills: List[str],
    cutoff: str,
    thread_id: str,
    lang: Optional[str] = None,
) -> Dict[str, List[Dict]]:
    """Batch-fetch open jobs matching user skills for a set of companies."""
    company_ids = [
        str(c.get("id") or c.get("company_id"))
        for c in companies
        if c.get("id") or c.get("company_id")
    ]
    if not company_ids or not user_skills:
        return {}

    # Expand skills via ontology — include original + synonyms + related skills
    # Mirrors ranker's get_adjacent_skills() so retriever fetches jobs the ranker will score
    expanded: Set[str] = set()
    try:
        cache = get_ontology_cache()
        for skill in user_skills[:15]:
            s = skill.strip()
            if s:
                expanded.add(s)
            if cache:
                result = cache.lookup_term(s, "skill")
                if result:
                    canonical = result.get("canonical")
                    if canonical:
                        expanded.add(canonical)
                    for syn in result.get("synonyms", []):
                        if syn:
                            expanded.add(str(syn))
                    for rel in result.get("related_skills", []):
                        if rel:
                            expanded.add(str(rel))
    except Exception:  # noqa: BLE001
        pass

    if not expanded:
        expanded = {s.strip() for s in user_skills if s.strip()}

    if not expanded:
        return {}

    # Lowercase all terms — DB stores extracted_skills as lowercase
    skill_list = [s.lower() for s in expanded][:40]
    jobs_by_company: Dict[str, List[Dict]] = {}

    try:
        t_start = time.monotonic()
        n_batches = 0

        for i in range(0, len(company_ids), _BATCH):
            chunk = company_ids[i : i + _BATCH]
            jq = client.table("jobs").select(_JOB_SELECT).in_(
                "company_id", chunk
            ).eq("status", "open")
            jq = jq.overlaps("extracted_skills", skill_list)
            jq = _apply_job_query_filters(jq, cutoff=cutoff, lang=lang)
            result = await jq.limit(1000).execute()
            n_batches += 1

            for job in (result.data or []):
                cid = str(job.get("company_id", ""))
                if cid not in jobs_by_company:
                    jobs_by_company[cid] = []
                if len(jobs_by_company[cid]) < TIERING_MAX_JOBS_PER_COMPANY:
                    jobs_by_company[cid].append(job)

        # Refetch missing companies
        _missing = [cid for cid in company_ids if cid not in jobs_by_company]
        n_refetch = 0
        if _missing:
            for i in range(0, len(_missing), _REFETCH_BATCH):
                chunk = _missing[i : i + _REFETCH_BATCH]
                jq = client.table("jobs").select(_JOB_SELECT).in_(
                    "company_id", chunk
                ).eq("status", "open")
                jq = jq.overlaps("extracted_skills", skill_list)
                jq = _apply_job_query_filters(jq, cutoff=cutoff, lang=lang)
                _r = await jq.limit(500).execute()
                n_refetch += 1
                for job in (_r.data or []):
                    cid = str(job.get("company_id", ""))
                    if cid not in jobs_by_company:
                        jobs_by_company[cid] = []
                    if len(jobs_by_company[cid]) < TIERING_MAX_JOBS_PER_COMPANY:
                        jobs_by_company[cid].append(job)

        t_end = time.monotonic()
        total_jobs = sum(len(v) for v in jobs_by_company.values())
        logger.info(
            "[%s] Phase 3 skill jobs: %d jobs for %d/%d companies (%.2fs, %d+%d queries)",
            thread_id, total_jobs, len(jobs_by_company), len(company_ids),
            t_end - t_start, n_batches, n_refetch,
        )

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.warning("[%s] Skill job fetch failed: %s", thread_id, e)

    return jobs_by_company


# ── main entry point ──────────────────────────────────────────────


async def retrieve(
    ctx: NormalizedContext,
    limit: int = 200,
    exclude_ids: Optional[Set[str]] = None,
    user_profile: Optional[Dict] = None,
) -> List[Dict]:
    """
    Layer 2: Pure database retrieval from NormalizedContext.

    Phase 1: 3 parallel channels (Industry, LMR, KG-adjacent)
    Phase 2: Merge + dedup + blacklist + location hard filter + cap at 200
    Phase 3: Two parallel job-fetch paths (role-match + skill-match)
    Phase 4: Attach deduped jobs + compute aggregates per company

    Returns company dicts with _jobs, _open_job_count, _most_recent_job_seen_at.
    """
    thread_id = ctx.thread_id
    user_profile = user_profile or {}

    client, client_error = await get_supabase_client()
    if not client:
        logger.error("[%s] retrieve: Supabase unavailable: %s", thread_id, client_error)
        return []

    # Build terms
    role_terms = _build_role_terms(ctx)
    industry_terms = _build_industry_terms(ctx)
    location = _resolve_location(ctx)
    company_name_val = ctx.company_name.value if ctx.company_name.is_set else None
    cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.max_job_age_days)).isoformat()

    # Language filter — read directly from user profile; no profile → no filter
    _raw_lang = user_profile.get("working_language_pref") or ""
    lang_filter = _raw_lang.strip() if isinstance(_raw_lang, str) else ",".join(str(v) for v in _raw_lang if v)

    # Deal-breaker exclusions
    db_raw = ctx.deal_breakers.value if ctx.deal_breakers and ctx.deal_breakers.is_set else []
    excluded_industry_terms = _parse_deal_breaker_exclusions(db_raw)

    if excluded_industry_terms:
        logger.info("[%s] Deal-breaker industry exclusions: %s", thread_id, excluded_industry_terms)

    # Company type for Channel A
    company_type_val = ctx.company_type.value if ctx.company_type and ctx.company_type.is_set else None

    # Location keys for Phase 2 location filter
    location_keys = ctx.normalized_keys.get("target_location_keys") or []
    if not location_keys:
        single_loc = ctx.normalized_keys.get("target_location") or ctx.normalized_keys.get("location")
        if single_loc:
            location_keys = [single_loc]

    # LMR industries for Channel B
    lmr_industries = ctx.cached_lmr_industries or []
    if not lmr_industries:
        lmr_blob = user_profile.get("labor_market_research") or {}
        if isinstance(lmr_blob, dict):
            lmr_industries = lmr_blob.get("recommended_industries") or []

    # User skills for Phase 3 Path 2
    user_skills = user_profile.get("resume_skills") or []
    if isinstance(user_skills, str):
        user_skills = [user_skills]

    # Industry keys for Channel C (KG-adjacent)
    ind_keys = ctx.normalized_keys.get("target_industry_keys") or []
    if not ind_keys:
        single_ind = ctx.normalized_keys.get("target_industry")
        if single_ind:
            ind_keys = [single_ind]

    logger.info(
        "[%s] retrieve: role_terms=%s ind_terms=%s loc=%r lmr=%d skills=%d ind_keys=%s",
        thread_id, role_terms[:3], industry_terms[:3], location,
        len(lmr_industries), len(user_skills), ind_keys[:3],
    )

    async def _run_channels() -> List[Dict]:
        """Run all 3 industry-first channels and return deduped results."""
        ch_a, ch_b, ch_c = await asyncio.gather(
            _channel_a_industry(
                client, industry_terms, company_type_val,
                excluded_industry_terms, limit, thread_id,
            ),
            _channel_b_lmr(
                client, lmr_industries, limit, thread_id,
            ),
            _channel_c_kg_adjacent(
                client, ind_keys,
                excluded_industry_terms, limit, thread_id,
            ),
            return_exceptions=True,
        )

        channels = []
        for label, result in [("A", ch_a), ("B", ch_b), ("C", ch_c)]:
            if isinstance(result, BaseException):
                logger.error("[%s] Channel %s exception: %s", thread_id, label, result)
                channels.append([])
            else:
                for c in result:
                    c.setdefault("_source_channel", label)
                channels.append(result)

        # Priority: user's industry first, then LMR, then KG-adjacent
        merged = channels[0] + channels[1] + channels[2]

        # Company name filter (applied across all channels)
        if company_name_val:
            safe_name = company_name_val.lower()
            merged = [c for c in merged if safe_name in (c.get("name") or "").lower()]

        # Deal-breaker exclusion across all channels
        merged = _apply_common_filters(
            merged,
            excluded_industry_terms=excluded_industry_terms,
            thread_id=thread_id,
            path_label="merge",
        )

        return _dedupe_by_id(merged)

    # Phase 1+2: Run channels + blacklist in parallel
    t_phase1 = time.monotonic()
    deduped, blacklist_ids = await asyncio.gather(
        _run_channels(),
        _fetch_blacklist(client, thread_id),
        return_exceptions=True,
    )
    if isinstance(deduped, BaseException):
        logger.error("[%s] _run_channels exception: %s", thread_id, deduped)
        deduped = []
    if isinstance(blacklist_ids, BaseException):
        logger.error("[%s] Blacklist exception: %s", thread_id, blacklist_ids)
        blacklist_ids = set()

    # Phase 2: Location hard filter (expanded via ontology)
    if location or location_keys:
        pre_loc = len(deduped)
        deduped = _apply_location_filter(deduped, location, location_keys, thread_id)
        logger.info("[%s] Phase 2 location filter: %d -> %d", thread_id, pre_loc, len(deduped))

    # Location fallback: if location filter killed all results, retry without
    if not deduped and (location or location_keys):
        logger.info("[%s] 0 results after location filter, retrying without", thread_id)
        deduped = await _run_channels()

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

    # Hard cap before job fetch (Phase 2 cap)
    capped = deduped[:limit]
    t_phase2 = time.monotonic()
    logger.info(
        "[%s] Phase 1+2: %.2fs (%d deduped -> %d capped)",
        thread_id, t_phase2 - t_phase1, len(deduped), len(capped),
    )

    # Phase 3: Dual-path job fetch (role + skill in parallel)
    role_jobs, skill_jobs = await asyncio.gather(
        _batch_fetch_role_jobs(
            client, capped, role_terms, cutoff, thread_id,
            lang=lang_filter or None,
        ),
        _batch_fetch_skill_jobs(
            client, capped, user_skills, cutoff, thread_id,
            lang=lang_filter or None,
        ),
    )

    t_phase3 = time.monotonic()
    logger.info("[%s] Phase 3 (dual job fetch): %.2fs", thread_id, t_phase3 - t_phase2)

    # Phase 4: Merge + attach deduped jobs + compute aggregates
    # Tag provenance so downstream (ranker, frontend) can distinguish source
    for company in capped:
        cid = str(company.get("id") or company.get("company_id") or "")
        r_jobs = role_jobs.get(cid, [])
        s_jobs = skill_jobs.get(cid, [])
        r_jids = {str(j.get("id", "")) for j in r_jobs}
        # Dedup by job ID (same job may match both role and skill)
        seen_jids: Set[str] = set()
        merged_jobs: List[Dict] = []
        for j in r_jobs:
            jid = str(j.get("id", ""))
            if jid and jid not in seen_jids:
                seen_jids.add(jid)
                j["_role_match"] = True
                j["_skill_match"] = jid in {str(sj.get("id", "")) for sj in s_jobs}
                merged_jobs.append(j)
        for j in s_jobs:
            jid = str(j.get("id", ""))
            if jid and jid not in seen_jids:
                seen_jids.add(jid)
                j["_role_match"] = False
                j["_skill_match"] = True
                merged_jobs.append(j)
        company["_jobs"] = merged_jobs
        company["_open_job_count"] = len(merged_jobs)
        company["_most_recent_job_seen_at"] = (
            max((j["last_seen_at"] for j in merged_jobs if j.get("last_seen_at")), default=None)
        )

    # Cap at caller's limit
    result = capped[:limit]
    t_end = time.monotonic()
    logger.info(
        "[%s] retrieve: %d deduped -> %d capped -> %d final (limit=%d, jobs_attached=%d) total=%.2fs",
        thread_id, len(deduped), len(capped), len(result), limit,
        sum(1 for c in result if c.get("_jobs")),
        t_end - t_phase1,
    )
    return result
