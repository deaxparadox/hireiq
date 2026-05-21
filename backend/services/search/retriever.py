"""
Layer 2: retrieve() — Pure database retrieval from NormalizedContext.

Five parallel semantic channels:
  A. Role channel:      role expansion → jobs.title/onet_occupation ILIKE → companies
  B. Industry channel:  industry expansion → companies.industry ILIKE
  C. Geography channel: location → companies location filter
  D. LMR channel:       persona-recommended industries → companies
  E. Skills channel:    user skills → jobs.extracted_skills overlaps → companies

Phase 1: 5 channels in parallel
Phase 2: Merge + dedup + blacklist → hard cap (200 companies)
Phase 3: Batch-fetch open jobs for capped set (SQL filters: freshness, language, work-mode)
Phase 4: Attach jobs + compute aggregates per company

Returns companies with _jobs, _open_job_count, _most_recent_job_seen_at attached.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from config.search_config import TIERING_MAX_JOBS_PER_COMPANY
from config.settings import settings
from services.search.normalized_context import NormalizedContext
from services.search.industry_expansion import expand_for_search
from graph.components.search.strategies.text_search import _build_location_or_clause
from graph.components.search.utils import get_supabase_client

logger = logging.getLogger(__name__)


# ── helpers ───────────────────────────────────────────────────────


def _sanitize_ilike(term: str) -> str:
    """Strip chars that break PostgREST ILIKE filters."""
    if not term:
        return ""
    return term.replace("%", "").replace("(", "").replace(")", "").replace(",", "")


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


def _parse_work_mode_exclusions(deal_breakers: Any) -> List[str]:
    """Extract work-mode exclusion terms from deal_breakers for SQL NOT ILIKE on employment_type."""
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
        for prefix in ("no ", "not ", "avoid ", "exclude ", "no-"):
            if clean.startswith(prefix):
                rest = clean[len(prefix):].strip()
                mapped = _WORK_MODE_MAP.get(rest)
                if mapped and mapped not in seen:
                    seen.add(mapped)
                    exclusions.append(mapped)
                break

    return exclusions


def _work_mode_exclusions(pref: Optional[str]) -> List[str]:
    """Map user's remote_preference to work arrangement exclusions."""
    if not pref:
        return []
    pref_lower = str(pref).strip().lower()
    if pref_lower == "remote":
        return ["onsite"]
    if pref_lower == "onsite":
        return ["remote"]
    return []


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


def _build_role_terms(ctx: NormalizedContext) -> List[str]:
    """Build role ILIKE terms from raw_role + profession expansion."""
    terms: List[str] = []
    seen: Set[str] = set()

    def _add(t: str) -> None:
        safe = _sanitize_ilike(t.strip())
        if safe and safe.lower() not in seen:
            seen.add(safe.lower())
            terms.append(safe)

    if ctx.raw_role:
        for part in ctx.raw_role.split(","):
            _add(part)

    profession_key = ctx.normalized_keys.get("target_role")
    if profession_key:
        for t in expand_for_search(str(profession_key), "profession"):
            _add(t)

    return terms[:10]


def _build_industry_terms(ctx: NormalizedContext, cap: int = 7) -> List[str]:
    """Build industry ILIKE terms from raw, canonical, and ontology expansion."""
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
        for t in expand_for_search(str(ind_key), "industry"):
            _add(t)

    return terms[:cap]


# ── semantic channels ────────────────────────────────────────────


async def _channel_a_role(
    client: Any,
    role_terms: List[str],
    cap: int,
    thread_id: str,
    cutoff: Optional[str] = None,
    lang: Optional[str] = None,
    excluded_work_modes: Optional[List[str]] = None,
) -> List[Dict]:
    """
    Channel A — Role: find companies with open jobs matching user's role family.
    No location or industry filter — pure role signal.
    """
    if not role_terms:
        return []

    try:
        jq = client.table("jobs").select("company_id").eq("status", "open")
        jq = _apply_job_query_filters(jq, cutoff=cutoff, lang=lang, excluded_work_modes=excluded_work_modes)

        clauses = []
        for t in role_terms:
            clauses.append(f"title.ilike.%{t}%")
            clauses.append(f"onet_occupation.ilike.%{t}%")
        jq = jq.or_(",".join(clauses))

        jresult = await jq.limit(cap).execute()
        company_ids = list({
            row.get("company_id")
            for row in (jresult.data or [])
            if row.get("company_id")
        })

        if not company_ids:
            logger.info("[%s] Channel A: no matching jobs for role terms %s", thread_id, role_terms[:3])
            return []

        cq = client.table("companies").select("*").in_("id", company_ids[:cap])
        cresult = await cq.limit(cap).execute()
        companies = cresult.data or []

        logger.info("[%s] Channel A (role): %d companies from %d job matches (terms=%s)",
                    thread_id, len(companies), len(company_ids), role_terms[:3])
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Channel A failed: %s", thread_id, e)
        return []


async def _channel_b_industry(
    client: Any,
    industry_terms: List[str],
    company_type: Optional[str],
    excluded_industry_terms: Optional[List[str]],
    cap: int,
    thread_id: str,
) -> List[Dict]:
    """
    Channel B — Industry: find companies whose industry matches user's target.
    No location filter — pure industry signal.
    Post-filters for open-jobs existence.
    """
    if not industry_terms:
        return []

    try:
        query = client.table("companies").select("*")
        ilike_clauses = ",".join(f"industry.ilike.%{_sanitize_ilike(t)}%" for t in industry_terms if _sanitize_ilike(t))
        if not ilike_clauses:
            return []
        query = query.or_(ilike_clauses)

        if company_type:
            safe_ct = _sanitize_ilike(company_type)
            if safe_ct:
                query = query.ilike("company_type", f"%{safe_ct}%")

        for exc_term in (excluded_industry_terms or []):
            query = query.not_.ilike("industry", f"%{exc_term}%")

        result = await query.limit(cap).execute()
        companies = result.data or []

        # Post-filter: open-jobs existence check (batch)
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
                        logger.info("[%s] Channel B job-existence: %d -> %d", thread_id, pre, len(companies))
                except (PostgrestAPIError, httpx.HTTPError, TimeoutError) as e:
                    logger.warning("[%s] Channel B job check failed (keeping all): %s", thread_id, e)

        logger.info("[%s] Channel B (industry): %d companies (terms=%s)",
                    thread_id, len(companies), industry_terms[:3])
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Channel B failed: %s", thread_id, e)
        return []


async def _channel_c_geography(
    client: Any,
    location: str,
    location_key: Optional[str],
    cap: int,
    thread_id: str,
) -> List[Dict]:
    """
    Channel C — Geography: find companies near user's location.
    No industry or role filter — pure geography signal.
    Post-filters for open-jobs existence.
    """
    if not location:
        return []

    try:
        query = client.table("companies").select("*")
        loc_clause = _build_location_or_clause(location)
        if not loc_clause:
            return []
        query = query.or_(loc_clause)

        # Expand with ontology location labels for nearby cities
        if location_key:
            try:
                from core.ontology_cache import get_ontology_cache
                cache = get_ontology_cache()
                if cache:
                    db_labels = cache.get_db_label_terms(str(location_key), "location", limit=20)
                    if db_labels:
                        extra_clauses = ",".join(
                            f"location.ilike.%{_sanitize_ilike(lb)}%"
                            for lb in db_labels
                            if _sanitize_ilike(lb)
                        )
                        if extra_clauses:
                            query = query.or_(extra_clauses)
            except Exception:  # noqa: BLE001 — location expansion is best-effort
                pass

        result = await query.limit(cap).execute()
        companies = result.data or []

        # Post-filter: open-jobs existence check (batch)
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
                        logger.info("[%s] Channel C job-existence: %d -> %d", thread_id, pre, len(companies))
                except (PostgrestAPIError, httpx.HTTPError, TimeoutError) as e:
                    logger.warning("[%s] Channel C job check failed (keeping all): %s", thread_id, e)

        logger.info("[%s] Channel C (geography): %d companies (loc=%r)",
                    thread_id, len(companies), location[:30])
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Channel C failed: %s", thread_id, e)
        return []


async def _channel_d_lmr(
    client: Any,
    lmr_industries: List[str],
    cap: int,
    thread_id: str,
) -> List[Dict]:
    """
    Channel D — LMR: find companies in persona-recommended industries.
    Takes LMR industry list from user_profile's labor_market_research.recommended_industries.
    Returns empty list when user has no LMR data (no persona assessment).
    """
    if not lmr_industries:
        return []

    try:
        # Expand LMR industries via ontology (same as Channel B)
        all_terms: List[str] = []
        seen: Set[str] = set()
        for ind in lmr_industries:
            ind_stripped = ind.strip()
            if not ind_stripped:
                continue
            for t in expand_for_search(ind_stripped, "industry"):
                t_lower = t.strip().lower()
                if t_lower and t_lower not in seen:
                    seen.add(t_lower)
                    all_terms.append(t.strip())
            # Also add the raw term
            if ind_stripped.lower() not in seen:
                seen.add(ind_stripped.lower())
                all_terms.append(ind_stripped)

        if not all_terms:
            return []

        ilike_clauses = ",".join(
            f"industry.ilike.%{_sanitize_ilike(t)}%"
            for t in all_terms[:15]
            if _sanitize_ilike(t)
        )
        if not ilike_clauses:
            return []

        query = client.table("companies").select("*").or_(ilike_clauses)
        result = await query.limit(cap).execute()
        companies = result.data or []

        logger.info("[%s] Channel D (LMR): %d companies from %d industry terms",
                    thread_id, len(companies), len(all_terms))
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Channel D failed: %s", thread_id, e)
        return []


async def _channel_e_skills(
    client: Any,
    user_skills: List[str],
    cap: int,
    thread_id: str,
    cutoff: Optional[str] = None,
) -> List[Dict]:
    """
    Channel E — Skills: find companies with open jobs whose extracted_skills overlap user's skills.
    Expands each skill via ontology synonyms. Uses PostgREST overlaps operator.
    """
    if not user_skills:
        return []

    try:
        # Expand skills via ontology
        expanded: List[str] = []
        seen: Set[str] = set()
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            if cache:
                for skill in user_skills[:10]:
                    for syn in cache.get_synonyms_for_term(skill.strip(), "skill"):
                        syn_lower = str(syn).strip().lower()
                        if syn_lower and syn_lower not in seen:
                            seen.add(syn_lower)
                            expanded.append(str(syn).strip())
        except Exception:  # noqa: BLE001
            pass

        # Fallback: use raw skills if expansion failed
        if not expanded:
            expanded = [s.strip() for s in user_skills if s.strip()]

        if not expanded:
            return []

        # Query jobs with overlapping skills
        jq = client.table("jobs").select("company_id").eq("status", "open")
        if cutoff:
            jq = jq.gte("last_seen_at", cutoff)
        jq = jq.overlaps("extracted_skills", expanded[:20])

        jresult = await jq.limit(cap).execute()
        company_ids = list({
            row.get("company_id")
            for row in (jresult.data or [])
            if row.get("company_id")
        })

        if not company_ids:
            logger.info("[%s] Channel E: no matching jobs for skills %s", thread_id, user_skills[:3])
            return []

        cq = client.table("companies").select("*").in_("id", company_ids[:cap])
        cresult = await cq.limit(cap).execute()
        companies = cresult.data or []

        logger.info("[%s] Channel E (skills): %d companies from %d job matches (skills=%s)",
                    thread_id, len(companies), len(company_ids), user_skills[:3])
        return companies

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.error("[%s] Channel E failed: %s", thread_id, e)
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


# ── batch job fetch (Phase 3 + 4) ────────────────────────────────

_JOB_SELECT = (
    "id, company_id, title, description, seniority, location, location_data, status, "
    "posted_at, last_seen_at, first_seen_at, language, salary_min, salary_max, "
    "salary_min_usd, salary_max_usd, salary_time_unit, employment_type, "
    "categories, tags, extracted_skills, onet_code, onet_family, "
    "onet_occupation, source_url, visa_sponsorship"
)


async def _batch_fetch_jobs(
    client: Any,
    companies: List[Dict],
    cutoff: str,
    thread_id: str,
    lang: Optional[str] = None,
    excluded_work_modes: Optional[List[str]] = None,
) -> Dict[str, List[Dict]]:
    """Batch-fetch open jobs for a set of companies. Returns {company_id: [jobs]}."""
    company_ids = [
        str(c.get("id") or c.get("company_id"))
        for c in companies
        if c.get("id") or c.get("company_id")
    ]
    if not company_ids:
        return {}

    jobs_by_company: Dict[str, List[Dict]] = {}

    try:
        _BATCH = 50
        for i in range(0, len(company_ids), _BATCH):
            chunk = company_ids[i : i + _BATCH]
            jq = client.table("jobs").select(_JOB_SELECT).in_(
                "company_id", chunk
            ).eq("status", "open").gte("last_seen_at", cutoff)
            jq = _apply_job_query_filters(jq, lang=lang, excluded_work_modes=excluded_work_modes)
            result = await jq.limit(1000).execute()

            for job in (result.data or []):
                cid = str(job.get("company_id", ""))
                if cid not in jobs_by_company:
                    jobs_by_company[cid] = []
                if len(jobs_by_company[cid]) < TIERING_MAX_JOBS_PER_COMPANY:
                    jobs_by_company[cid].append(job)

        # Re-fetch for companies that got 0 jobs due to PostgREST row limits
        _missing = [cid for cid in company_ids if cid not in jobs_by_company]
        if _missing:
            for cid in _missing:
                jq = client.table("jobs").select(_JOB_SELECT).eq(
                    "company_id", cid
                ).eq("status", "open").gte("last_seen_at", cutoff)
                jq = _apply_job_query_filters(jq, lang=lang, excluded_work_modes=excluded_work_modes)
                _r = await jq.limit(TIERING_MAX_JOBS_PER_COMPANY).execute()
                if _r.data:
                    jobs_by_company[cid] = list(_r.data[:TIERING_MAX_JOBS_PER_COMPANY])
            logger.info("[%s] Re-fetched jobs for %d companies missing from batches", thread_id, len(_missing))

        logger.info(
            "[%s] Fetched %d jobs for %d/%d companies",
            thread_id, sum(len(v) for v in jobs_by_company.values()),
            len(jobs_by_company), len(company_ids),
        )
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.warning("[%s] Batch job fetch failed: %s", thread_id, e)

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

    Phase 1: 5 parallel channels (Role, Industry, Geography, LMR, Skills)
    Phase 2: Merge + dedup + blacklist + cap at 200
    Phase 3: Batch-fetch open jobs with SQL filters (freshness, language, work-mode)
    Phase 4: Attach jobs + compute aggregates per company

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
    industry_terms = _build_industry_terms(ctx, cap=7)
    location = _resolve_location(ctx)
    company_name_val = ctx.company_name.value if ctx.company_name.is_set else None
    cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.max_job_age_days)).isoformat()

    # Language filter
    lang_filter = (ctx.working_language.value or "").strip() if ctx.working_language and ctx.working_language.value else ""

    # Deal-breaker exclusions
    db_raw = ctx.deal_breakers.value if ctx.deal_breakers and ctx.deal_breakers.is_set else []
    excluded_industry_terms = _parse_deal_breaker_exclusions(db_raw)
    excluded_work_modes_db = _parse_work_mode_exclusions(db_raw)

    # Work-mode exclusions from user_profile.remote_preference
    work_mode_pref = user_profile.get("remote_preference") or ""
    excluded_work_modes_pref = _work_mode_exclusions(work_mode_pref)
    # Merge both sources
    all_excluded_work_modes = list(set(excluded_work_modes_db + excluded_work_modes_pref))

    if excluded_industry_terms:
        logger.info("[%s] Deal-breaker industry exclusions: %s", thread_id, excluded_industry_terms)
    if all_excluded_work_modes:
        logger.info("[%s] Work-mode exclusions: %s", thread_id, all_excluded_work_modes)

    # Company type for Channel B
    company_type_val = ctx.company_type.value if ctx.company_type and ctx.company_type.is_set else None

    # Location key for Channel C expansion
    location_key = ctx.normalized_keys.get("target_location") or ctx.normalized_keys.get("location")

    # LMR industries for Channel D
    lmr_industries = ctx.cached_lmr_industries or []
    if not lmr_industries:
        lmr_blob = user_profile.get("labor_market_research") or {}
        if isinstance(lmr_blob, dict):
            lmr_industries = lmr_blob.get("recommended_industries") or []

    # User skills for Channel E
    user_skills = user_profile.get("resume_skills") or []
    if isinstance(user_skills, str):
        user_skills = [user_skills]

    cap = max(limit * 3, 300)

    logger.info(
        "[%s] retrieve: role_terms=%s ind_terms=%s loc=%r lmr=%d skills=%d",
        thread_id, role_terms[:3], industry_terms[:3], location,
        len(lmr_industries), len(user_skills),
    )

    async def _run_channels(loc: str) -> List[Dict]:
        """Run all 5 channels with given location and return deduped results."""
        ch_a, ch_b, ch_c, ch_d, ch_e = await asyncio.gather(
            _channel_a_role(
                client, role_terms, min(cap, 200), thread_id,
                cutoff=cutoff, lang=lang_filter or None,
                excluded_work_modes=all_excluded_work_modes or None,
            ),
            _channel_b_industry(
                client, industry_terms, company_type_val,
                excluded_industry_terms, min(cap, 200), thread_id,
            ),
            _channel_c_geography(
                client, loc, location_key, min(cap, 300), thread_id,
            ),
            _channel_d_lmr(
                client, lmr_industries, 200, thread_id,
            ),
            _channel_e_skills(
                client, user_skills, 200, thread_id, cutoff=cutoff,
            ),
            return_exceptions=True,
        )

        channels = []
        for label, result in [("A", ch_a), ("B", ch_b), ("C", ch_c), ("D", ch_d), ("E", ch_e)]:
            if isinstance(result, BaseException):
                logger.error("[%s] Channel %s exception: %s", thread_id, label, result)
                channels.append([])
            else:
                channels.append(result)

        # Priority merge: if role was explicit, A first; otherwise B first
        ef = ctx.explicit_fields or set()
        if "target_role" in ef:
            merged = channels[0] + channels[4] + channels[1] + channels[2] + channels[3]
        else:
            merged = channels[1] + channels[0] + channels[4] + channels[2] + channels[3]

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
    deduped, blacklist_ids = await asyncio.gather(
        _run_channels(location),
        _fetch_blacklist(client, thread_id),
        return_exceptions=True,
    )
    if isinstance(deduped, BaseException):
        logger.error("[%s] _run_channels exception: %s", thread_id, deduped)
        deduped = []
    if isinstance(blacklist_ids, BaseException):
        logger.error("[%s] Blacklist exception: %s", thread_id, blacklist_ids)
        blacklist_ids = set()

    # Location fallback: if location filter killed all results, retry without it
    if not deduped and location:
        logger.info("[%s] retrieve: 0 results with location=%r, retrying without location filter", thread_id, location)
        deduped = await _run_channels("")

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
    capped = deduped[:200]

    # Phase 3: Batch-fetch open jobs with SQL filters
    jobs_by_company = await _batch_fetch_jobs(
        client, capped, cutoff, thread_id,
        lang=lang_filter or None,
        excluded_work_modes=all_excluded_work_modes or None,
    )

    # Phase 4: Attach jobs + compute aggregates
    for company in capped:
        cid = str(company.get("id") or company.get("company_id") or "")
        jobs = jobs_by_company.get(cid, [])
        company["_jobs"] = jobs
        company["_open_job_count"] = len(jobs)
        company["_most_recent_job_seen_at"] = (
            max((j["last_seen_at"] for j in jobs if j.get("last_seen_at")), default=None)
        )

    # Cap at caller's limit
    result = capped[:limit]
    logger.info(
        "[%s] retrieve: %d deduped -> %d capped -> %d final (limit=%d, jobs_attached=%d)",
        thread_id, len(deduped), len(capped), len(result), limit,
        sum(1 for c in result if c.get("_jobs")),
    )
    return result
