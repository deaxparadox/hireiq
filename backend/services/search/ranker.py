"""
Layer 3: rank_and_filter() — Pure computation: exclude, classify, score, sort.

Receives companies with _jobs already attached from Layer 2 (retriever).
No database calls.

Three steps per company:
  1. Exclude: remove jobs violating hard constraints (deal-breakers, career level, visa)
  2. Classify: assign bucket (Match Now / Skills Match / Watchlist) via classify_job()
  3. Score: per-bucket weighted signals -> sort
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from config.search_config import BUCKET_WEIGHTS
from services.search.normalized_context import FieldSource, NormalizedContext
from services.search.retriever import _is_non_geographic_location
from services.filtering import FactFilterService

logger = logging.getLogger(__name__)


@dataclass
class RankedResult:
    companies: List[Dict]
    metadata: Dict[str, Any] = field(default_factory=dict)


# ── helpers ───────────────────────────────────────────────────────


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _build_user_for_filtering(ctx: NormalizedContext) -> Dict[str, Any]:
    """Build minimal user dict for FactFilterService from NormalizedContext."""
    return {
        "id": "",
        "language": ctx.working_language.value if ctx.working_language else None,
        "location": ctx.location.value if ctx.location else None,
        "deal_breakers": ctx.deal_breakers.value if ctx.deal_breakers else None,
    }


def _build_search_context(ctx: NormalizedContext) -> Dict[str, Any]:
    """Build search_context adapter dict from NormalizedContext for scoring."""
    return {
        "target_role": ctx.role.value if ctx.role else None,
        "skills": ctx.skills.value if ctx.skills else None,
        "location": ctx.location.value if ctx.location else None,
        "target_location": ctx.location.value if ctx.location else None,
        "career_level": ctx.career_level.value if ctx.career_level else None,
        "target_industry": ctx.industry.value if ctx.industry else None,
        "visa_sponsorship": ctx.visa_sponsorship.value if ctx.visa_sponsorship else None,
        "work_env_type": ctx.work_env_type.value if ctx.work_env_type else None,
        "languages": ctx.working_language.value if ctx.working_language else None,
    }


def _build_user_profile(ctx: NormalizedContext) -> Dict[str, Any]:
    """Build user_profile adapter dict from NormalizedContext for scoring."""
    return {
        "user_id": ctx.user_id,
        "resume_skills": ctx.skills.value if ctx.skills else [],
        "target_location": ctx.location.value if ctx.location else None,
        "deal_breakers": ctx.deal_breakers.value if ctx.deal_breakers else [],
        "visa_sponsorship_required": ctx.visa_sponsorship.value if ctx.visa_sponsorship else None,
        "target_role": ctx.role.value if ctx.role else None,
        "target_industry": ctx.industry.value if ctx.industry else None,
        "working_language_pref": ctx.working_language.value if ctx.working_language else None,
        "remote_preference": ctx.work_env_type.value if ctx.work_env_type else None,
        "target_salary": ctx.target_salary.value if ctx.target_salary else None,
        "target_company_type": (ctx.company_type.value if ctx.company_type
                                else ctx.soft_preferences.get("company_type")),
        "career_level": ctx.career_level.value if ctx.career_level else None,
        "cached_lmr_industries": ctx.cached_lmr_industries,
        "labor_market_research": ctx.labor_market_research,
    }


# ── Signal functions (pure, no DB calls) ─────────────────────────


def _expand_skill_terms(terms: Set[str]) -> Set[str]:
    """Expand skill terms via lookup_term — includes canonical + synonyms + related_skills.

    Mirrors tiering's get_adjacent_skills() so scoring sees the same expanded set
    that classification uses. Without related_skills, a Tier B company (matched via
    adjacent skill) would score poorly on _sig_skill_overlap.
    """
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        expanded: Set[str] = set()
        for term in terms:
            expanded.add(term.strip().lower())
            result = cache.lookup_term(term, "skill")
            if result:
                canonical = result.get("canonical")
                if canonical:
                    expanded.add(canonical.strip().lower())
                for syn in result.get("synonyms", []):
                    if syn:
                        expanded.add(str(syn).strip().lower())
                for rel in result.get("related_skills", []):
                    if rel:
                        expanded.add(str(rel).strip().lower())
        return expanded or terms
    except Exception:  # noqa: BLE001
        return terms


def _sig_skill_overlap(
    best_job: Optional[Dict],
    company: Dict,
    user_skill_terms: Set[str],
    skills_from_different_role: bool = False,
) -> Tuple[float, bool]:
    if not user_skill_terms:
        return 0.5, True

    if skills_from_different_role:
        return 0.5, True

    expanded_user = _expand_skill_terms(user_skill_terms)

    if best_job:
        raw_job_skills = {str(s).lower() for s in (best_job.get("extracted_skills") or best_job.get("tags") or [])}
        if not raw_job_skills:
            return 0.5, True
        expanded_job = _expand_skill_terms(raw_job_skills)
    else:
        blob = " ".join([
            str(company.get("description") or ""),
            str(company.get("specialties") or ""),
        ]).lower()
        expanded_job = {s for s in expanded_user if s in blob}

    matched = len(expanded_user & expanded_job)
    if best_job and raw_job_skills:
        denom = max(min(len(user_skill_terms), len(raw_job_skills)), 1)
    else:
        denom = max(len(user_skill_terms), 1)
    ratio = matched / denom
    if ratio >= 1.0:
        return 1.0, False
    if ratio >= 0.6:
        return 0.8, False
    if ratio >= 0.2:
        return 0.5, False
    if matched >= 1:
        return 0.3, False
    return 0.1, False


def _sig_salary_match(
    best_job: Optional[Dict],
    target_salary: Any,
) -> Tuple[float, bool]:
    if not target_salary or not best_job:
        return 0.5, True
    try:
        raw = str(target_salary).replace(",", "").replace("$", "").strip()
        if raw.upper().endswith("K"):
            raw = raw[:-1] + "000"
        target = float(raw)
        sal_max = best_job.get("salary_max_usd") or best_job.get("salary_max")
        sal_min = best_job.get("salary_min_usd") or best_job.get("salary_min")
        if not sal_max:
            return 0.5, True
        sal_max_f = float(sal_max)
        if sal_max_f >= target:
            return 1.0, False
        sal_min_f = float(sal_min or 0)
        if sal_min_f <= target <= sal_max_f:
            return 0.6, False
        return 0.1, False
    except (TypeError, ValueError):
        return 0.5, True


def _sig_freshness(best_job: Optional[Dict], company: Dict) -> float:
    """Score freshness: <=2d=1.0, <=7d=0.7, older=0.4."""
    raw_ts = None
    if best_job:
        raw_ts = best_job.get("last_seen_at")
    if not raw_ts:
        raw_ts = company.get("_most_recent_job_seen_at")
    if not raw_ts:
        return 0.5

    try:
        if isinstance(raw_ts, str):
            ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
        else:
            ts = raw_ts
        now = datetime.now(timezone.utc)
        days = (now - ts).days
        if days <= 2:
            return 1.0
        if days <= 7:
            return 0.7
        return 0.4
    except (TypeError, ValueError):
        return 0.5


def _sig_location_proximity(
    company: Dict, user_profile: Dict,
) -> Tuple[float, bool]:
    """Score how well the company's location matches the user's target location."""
    user_loc = (user_profile.get("target_location") or "").strip().lower()
    if not user_loc:
        return 0.5, True
    if _is_non_geographic_location(user_loc):
        return 0.5, True

    user_locs = [p.strip() for p in user_loc.split(",") if p.strip()]

    location_data = company.get("location_data")
    if isinstance(location_data, list) and location_data:
        for loc_entry in location_data:
            if not isinstance(loc_entry, dict):
                continue
            city = (loc_entry.get("city") or "").strip().lower()
            country = (loc_entry.get("country") or "").strip().lower()
            for ul in user_locs:
                if ul == city or ul == country:
                    return 1.0, False
                if ul in city or ul in country or city in ul or country in ul:
                    return 0.8, False

    company_loc = (company.get("location") or "").strip().lower()
    if not company_loc:
        return 0.5, True

    for ul in user_locs:
        if ul in company_loc or company_loc in ul:
            return 1.0, False

    return 0.2, False


def _sig_company_type(company: Dict, user_profile: Dict) -> Tuple[float, bool]:
    """Score company size + age against user's target_company_type."""
    pref = (user_profile.get("target_company_type") or "").strip().lower()
    if not pref or pref.startswith("[") or pref == "flexible":
        return 0.5, True

    employees = company.get("employees_min") or 0
    try:
        employees = int(employees)
    except (TypeError, ValueError):
        employees = 0

    founded_year = company.get("founded_year")
    try:
        founded_year = int(founded_year) if founded_year else None
    except (TypeError, ValueError):
        founded_year = None

    _STARTUP = {"startup", "early stage", "seed", "small"}
    _SCALEUP = {"scaleup", "scale-up", "growth", "series a", "series b", "mid-size", "mid size", "medium"}
    _CORPORATE = {"corporate", "enterprise", "large", "established", "mnc", "multinational"}

    is_startup = any(kw in pref for kw in _STARTUP)
    is_scaleup = any(kw in pref for kw in _SCALEUP)
    is_corporate = any(kw in pref for kw in _CORPORATE)
    if not is_startup and not is_scaleup and not is_corporate:
        return 0.5, True
    if is_startup and is_scaleup and is_corporate:
        return 0.5, True

    is_small = 0 < employees < 200
    is_mid = 200 <= employees < 1000
    is_large = employees >= 1000
    is_young = founded_year is not None and founded_year > 2018
    is_old = founded_year is not None and founded_year < 2010

    if is_startup:
        size_score = 1.0 if is_small else 0.6 if is_mid else 0.2
        age_score = 1.0 if is_young else 0.5 if founded_year is None else 0.3
        return (size_score * 0.7 + age_score * 0.3), False
    if is_scaleup:
        size_score = 1.0 if is_mid else 0.6 if is_small else 0.4
        age_score = 0.8 if is_young else 0.5 if founded_year is None else 0.4
        return (size_score * 0.7 + age_score * 0.3), False
    size_score = 1.0 if is_large else 0.6 if is_mid else 0.3
    age_score = 1.0 if is_old else 0.5 if founded_year is None else 0.4
    return (size_score * 0.7 + age_score * 0.3), False


def _sig_attractiveness(company: Dict, user_profile: Dict) -> float:
    """Company type attractiveness signal."""
    ct, ct_null = _sig_company_type(company, user_profile)
    return 0.5 if ct_null else ct


def _sig_hiring_activity(company: Dict) -> float:
    """Score based on open job count: min(1.0, count / 20)."""
    count = company.get("_open_job_count") or 0
    return min(1.0, count / 20)


def _sig_industry_alignment(
    company: Dict, user_profile: Dict,
    *, target_industry_keys: Optional[List[str]] = None,
) -> Tuple[float, bool]:
    """Score how well the company's industry matches the user's target industry."""
    company_industry = (company.get("industry") or "").strip().lower()
    if not company_industry:
        return 0.5, True

    # ── Structured keys path (from L1 normalizer) ──
    if target_industry_keys:
        from services.search.industry_expansion import expand_for_search
        all_target_terms: Set[str] = set()
        for key in target_industry_keys:
            for t in expand_for_search(key, "industry"):
                if t:
                    all_target_terms.add(t.strip().lower())
        if not all_target_terms:
            logger.warning(
                "target_industry_keys %s produced no expansion terms, falling back to raw string",
                target_industry_keys,
            )
        else:
            if company_industry in all_target_terms:
                return 0.9, False

            company_terms = {t.strip().lower() for t in expand_for_search(company_industry, "industry") if t}
            if not company_terms:
                company_terms = {company_industry}

            if all_target_terms & company_terms:
                return 0.8, False

            company_cats = company.get("categories") or []
            if isinstance(company_cats, (list, tuple)):
                for cat in company_cats:
                    cat_lower = str(cat).strip().lower()
                    if any(cat_lower in t or t in cat_lower for t in all_target_terms):
                        return 0.7, False

            return 0.2, False

    # ── Raw string path (fallback) ──
    target_raw = (user_profile.get("target_industry") or "").strip().lower()
    if not target_raw:
        return 0.5, True

    target_parts = [p.strip() for p in target_raw.split(",") if p.strip()]
    if not target_parts:
        return 0.5, True

    best_score = 0.2
    for target in target_parts:
        if target == company_industry or target in company_industry or company_industry in target:
            return 0.9, False
        try:
            from services.search.industry_expansion import expand_for_search
            target_terms = {t.strip().lower() for t in expand_for_search(target, "industry") if t}
            if not target_terms:
                target_terms = {target}

            if company_industry in target_terms:
                return 0.9, False

            company_terms = {t.strip().lower() for t in expand_for_search(company_industry, "industry") if t}
            if not company_terms:
                company_terms = {company_industry}

            if target_terms & company_terms:
                best_score = max(best_score, 0.8)
                continue
        except Exception:  # noqa: BLE001
            pass

        company_cats = company.get("categories") or []
        if isinstance(company_cats, (list, tuple)):
            for cat in company_cats:
                cat_lower = str(cat).strip().lower()
                if target in cat_lower or cat_lower in target:
                    best_score = max(best_score, 0.7)
                    break

    return best_score, False


def _sig_seniority_role(
    best_job: Optional[Dict],
    user_profile: Dict,
    profession_key: Optional[str],
    assessments: Optional[Dict] = None,
    role_synonyms: Optional[List[str]] = None,
) -> Tuple[float, bool]:
    """Score role match + seniority compatibility. Kept for backward-compat tests."""
    if not best_job:
        return 0.5, True
    total, n = 0.0, 0

    if profession_key:
        onet_occupation = str(best_job.get("onet_occupation") or "").lower()
        job_title = str(best_job.get("title") or "").lower()
        if role_synonyms and (onet_occupation or job_title):
            if any(syn.lower() in onet_occupation or syn.lower() in job_title for syn in role_synonyms):
                total += 1.0
            else:
                total += 0.3
        else:
            total += 0.5
        n += 1

    career_level = user_profile.get("career_level") or user_profile.get("experience_level")
    job_seniority = best_job.get("seniority")
    if career_level and job_seniority:
        try:
            from services.tiering.company_tiering_service import _is_level_compatible
            base_compat = _is_level_compatible(career_level, job_seniority)
        except Exception:  # noqa: BLE001
            base_compat = None

        if base_compat is None:
            level_score = 0.5
        elif base_compat:
            level_score = 1.0
        else:
            level_score = 0.2

        if assessments and not base_compat:
            credibility = assessments.get("overall_credibility") or 0.0
            career_level_lower = str(career_level).lower()
            job_seniority_lower = str(job_seniority).lower()
            is_mid_level = any(k in career_level_lower for k in ("mid", "senior", "intermediate"))
            is_senior_job = any(k in job_seniority_lower for k in ("senior", "lead", "principal", "staff"))
            is_senior_level = any(k in career_level_lower for k in ("senior", "lead", "principal", "staff"))
            is_mid_job = any(k in job_seniority_lower for k in ("mid", "intermediate", "associate"))
            if credibility > 0.8 and is_mid_level and is_senior_job:
                level_score = 0.7
            elif credibility < 0.5 and is_senior_level and is_mid_job:
                level_score = 0.7

        total += level_score
        n += 1

    if n == 0:
        return 0.5, True

    base = total / n

    if assessments and best_job:
        job_title_lower = str(best_job.get("title") or "").lower()
        technical_depth = assessments.get("technical_depth") or 0.0
        communication_clarity = assessments.get("communication_clarity") or 0.0
        is_ic_title = any(k in job_title_lower for k in ("engineer", "developer", "analyst", "scientist", "architect", "specialist"))
        is_mgmt_title = any(k in job_title_lower for k in ("manager", "director", "head of", "vp", "lead", "chief"))
        if technical_depth > 0.8 and is_ic_title:
            base = min(1.0, base + 0.1)
        elif technical_depth < 0.5 and communication_clarity > 0.7 and is_mgmt_title:
            base = min(1.0, base + 0.1)

    return min(1.0, base), False


# ── Scoring ──────────────────────────────────────────────────────


def _select_best_job(
    jobs_by_class: Dict[str, List[Dict]],
    user_skill_terms: Set[str],
) -> Optional[Dict]:
    """Pick the single highest-quality matching job for a company."""
    candidates = list(jobs_by_class.get("A", [])) + list(jobs_by_class.get("B", []))
    if not candidates:
        return None

    def _quality(job: Dict) -> tuple:
        skills = {str(s).lower() for s in (job.get("extracted_skills") or job.get("tags") or [])}
        overlap = len(user_skill_terms & skills) if user_skill_terms else 0
        is_role = 1 if job.get("_match_class") == "role" else 0
        return (is_role, overlap)

    return max(candidates, key=_quality)


def _score_company(
    company: Dict,
    best_job: Optional[Dict],
    tier: str,
    user_profile: Dict,
    user_skill_terms: Set[str],
    skills_from_different_role: bool = False,
    *, target_industry_keys: Optional[List[str]] = None,
) -> int:
    """Score a company within its bucket using per-bucket weighted signals. Returns 0-100."""
    weights = BUCKET_WEIGHTS.get(tier, BUCKET_WEIGHTS["C"])

    signals: Dict[str, float] = {}

    if "skills_overlap" in weights:
        sk, _ = _sig_skill_overlap(best_job, company, user_skill_terms, skills_from_different_role)
        signals["skills_overlap"] = sk

    if "salary_match" in weights:
        sal, _ = _sig_salary_match(best_job, user_profile.get("target_salary"))
        signals["salary_match"] = sal

    if "freshness" in weights:
        signals["freshness"] = _sig_freshness(best_job, company)

    if "location" in weights:
        loc, _ = _sig_location_proximity(company, user_profile)
        signals["location"] = loc

    if "attractiveness" in weights:
        signals["attractiveness"] = _sig_attractiveness(company, user_profile)

    if "hiring_activity" in weights:
        signals["hiring_activity"] = _sig_hiring_activity(company)

    if "industry_alignment" in weights:
        ia, _ = _sig_industry_alignment(company, user_profile, target_industry_keys=target_industry_keys)
        signals["industry_alignment"] = ia

    raw = sum(signals.get(k, 0.5) * w for k, w in weights.items())
    return max(0, min(100, int(round(raw * 100))))


# ── Company result builder ───────────────────────────────────────


def _build_company_result(
    company: Dict,
    tier: str,
    has_matching_jobs: bool,
    matching_jobs: Optional[List[Dict]],
    has_open_jobs: bool,
    source: str,
    origin: str,
    tier_reason: str,
    jobs_by_class: Optional[Dict[str, List[Dict]]] = None,
) -> Dict:
    """Build a company dict matching the TieredCompany shape."""
    company_id = company.get("id") or company.get("company_id")
    if company_id:
        company_id = str(company_id)

    industries = company.get("industries")
    if not industries and company.get("industry"):
        industries = [company["industry"]]

    role_match_count = len(jobs_by_class.get("A", [])) if jobs_by_class else 0
    skills_match_count = len(jobs_by_class.get("B", [])) if jobs_by_class else 0

    match_quality = None
    if tier == "A":
        match_quality = "role_match"
    elif tier == "B":
        match_quality = "skills_match"

    result = {
        "company_id": company_id,
        "name": company.get("name", "Unknown"),
        "website": company.get("website"),
        "location": company.get("location"),
        "industries": industries,
        "description": company.get("description"),
        "tier": tier,
        "tier_reason": tier_reason,
        "is_verified": source == "db",
        "has_matching_jobs": has_matching_jobs,
        "matching_job_count": (len(matching_jobs) if matching_jobs else 0),
        "matching_jobs": matching_jobs,
        "has_open_jobs": has_open_jobs,
        "role_match_job_count": role_match_count,
        "skills_match_job_count": skills_match_count,
        "jobs_by_class": jobs_by_class or {"A": [], "B": []},
        "source": source,
        "origin": origin,
        "industry": company.get("industry") or (industries[0] if industries else None),
        "categories": company.get("categories"),
        "specialties": company.get("specialties"),
        "employees_min": company.get("employees_min"),
        "employees_max": company.get("employees_max"),
        "company_type": company.get("company_type"),
        "funding_stage": company.get("funding_stage"),
        "founded_year": company.get("founded_year"),
        "location_data": company.get("location_data"),
        "company_name_full": company.get("company_name_full"),
        "description_short": company.get("description_short"),
        "ticker": company.get("ticker"),
        "match_reasons": company.get("match_reasons"),
        "positioning_advice": company.get("positioning_advice"),
        "career_intelligence": company.get("career_intelligence"),
        "relevance_score": company.get("relevance_score"),
        "graph_score": company.get("graph_score"),
        "graph_why": company.get("graph_why"),
        "intent_grade": company.get("intent_grade"),
        "intent_score": company.get("intent_score"),
        "intent_signals": company.get("intent_signals"),
        # Aggregates from retriever
        "_open_job_count": company.get("_open_job_count", 0),
        "_most_recent_job_seen_at": company.get("_most_recent_job_seen_at"),
        "_source_channel": company.get("_source_channel"),
    }
    if match_quality is not None:
        result["match_quality"] = match_quality

    if company.get("id"):
        result["id"] = company["id"]

    return result


# ── Main entry point ─────────────────────────────────────────────


async def rank_and_filter(
    ctx: NormalizedContext,
    companies: List[Dict],
    limit: int = 10,
    user_preferences: Optional[List[Dict]] = None,
    user_profile: Optional[Dict] = None,
) -> RankedResult:
    """
    Layer 3: Exclude, classify, score, sort.

    Receives companies with _jobs attached from Layer 2 (retriever).
    Pure computation — no database calls.
    """
    from services.tiering.company_tiering_service import (
        classify_job,
        MatchClass,
        _normalize_source,
        DB_SOURCE,
    )

    if not companies:
        return RankedResult(companies=[], metadata={"mode": ctx.mode, "empty": True})

    start = time.time()
    thread_id = ctx.thread_id

    # Build adapter dicts
    internal_profile = _build_user_profile(ctx)
    user_for_filtering = _build_user_for_filtering(ctx)
    target_role = ctx.role.value if ctx.role else None

    # Extract pre-resolved ontology keys from L1 normalization
    target_role_keys = ctx.normalized_keys.get("target_role_keys") or []
    if not target_role_keys:
        single_role = ctx.normalized_keys.get("target_role")
        if single_role:
            target_role_keys = [single_role]
    target_role_keys = target_role_keys or None  # None = use fallback path

    # Extract pre-resolved industry keys from L1 normalization
    target_industry_keys = ctx.normalized_keys.get("target_industry_keys") or []
    if not target_industry_keys:
        single_industry = ctx.normalized_keys.get("target_industry")
        if single_industry:
            target_industry_keys = [single_industry]
    target_industry_keys = target_industry_keys or None

    # Skills: prefer ctx.skills (from normalizer), fallback to user_profile.resume_skills
    user_skills = internal_profile.get("resume_skills") or []
    if not user_skills and user_profile:
        user_skills = user_profile.get("resume_skills") or []
    if isinstance(user_skills, str):
        user_skills = [user_skills]
    user_skill_terms: Set[str] = {str(s).strip().lower() for s in user_skills if s}

    _skills_from_different_role = (
        ctx.role.source == FieldSource.EXPLICIT
        and ctx.skills.source == FieldSource.PROFILE
    )

    # Separate verified (DB) vs unverified (LLM) companies
    verified_companies = []
    unverified_companies = []
    for c in companies:
        company_id = c.get("id") or c.get("company_id")
        raw_source = c.get("source")
        normalized_source = _normalize_source(raw_source, has_company_id=bool(company_id))
        if company_id and normalized_source == DB_SOURCE:
            verified_companies.append(c)
        else:
            unverified_companies.append(c)

    # ================================================================
    # STEP 1: Exclude — remove jobs violating hard constraints
    # ================================================================
    filter_service = FactFilterService()
    total_removed = 0

    for company in verified_companies:
        company_jobs = company.get("_jobs", [])

        # Enrich jobs with company_size for deal-breaker filtering
        emp_min = company.get("employees_min") or 0
        try:
            emp_min = int(emp_min)
        except (TypeError, ValueError):
            emp_min = 0
        size_cat = "enterprise" if emp_min > 1000 else "mid_market" if emp_min > 200 else "startup" if emp_min > 0 else None
        for job in company_jobs:
            if size_cat and "company_size" not in job:
                job["company_size"] = size_cat

        # FactFilterService (deal-breakers: work arrangement, location, company size)
        filter_result = filter_service.filter(company_jobs, user_for_filtering)
        surviving = filter_result["kept_jobs"]
        total_removed += filter_result["stats"]["removed"]

        # Career level filter
        career_level = internal_profile.get("career_level")
        if career_level:
            filtered = []
            for job in surviving:
                job_level = job.get("seniority")
                if not job_level:
                    filtered.append(job)
                    continue
                try:
                    from services.tiering.company_tiering_service import _is_level_compatible
                    if _is_level_compatible(career_level, job_level):
                        filtered.append(job)
                except Exception:  # noqa: BLE001
                    filtered.append(job)
            surviving = filtered

        company["_surviving_jobs"] = surviving

    if total_removed > 0:
        logger.info("[%s] FactFilter removed %d jobs", thread_id, total_removed)

    # Visa company-level exclude — DISABLED: jobs table has no visa_sponsorship
    # column (verified 2026-05-21 against live schema). Re-enable when the
    # column exists and is populated.
    # visa_required = (
    #     bool(ctx.visa_sponsorship.value)
    #     and str(ctx.visa_sponsorship.value).lower() in ("yes", "true", "required")
    # ) if ctx.visa_sponsorship and ctx.visa_sponsorship.is_set else False

    # ================================================================
    # STEP 2: Classify — assign bucket (Match Now / Skills Match / Watchlist)
    # ================================================================
    target_industry = internal_profile.get("target_industry")
    tiered_results: List[Dict] = []

    for company in verified_companies:
        cid = str(company.get("id") or company.get("company_id") or "")
        surviving = company.get("_surviving_jobs", [])

        if not surviving and not company.get("_jobs"):
            tiered = _build_company_result(
                company, tier="C", has_matching_jobs=False, matching_jobs=None,
                has_open_jobs=False, source="db", origin=ctx.mode,
                tier_reason="No active job listings found",
                jobs_by_class={"A": [], "B": []},
            )
            tiered_results.append(tiered)
            continue

        role_match_jobs = []
        skills_match_jobs = []
        for job in surviving:
            match_class, match_reason = classify_job(
                job=job, target_role=target_role,
                user_skills=user_skills, thread_id=thread_id,
                target_role_keys=target_role_keys,
                career_level=career_level,
            )
            job["_match_class"] = match_class.value
            job["_match_reason"] = match_reason
            if match_class == MatchClass.ROLE:
                job["relevance_reason"] = match_reason or "Role match"
            elif match_class == MatchClass.SKILLS:
                job["relevance_reason"] = "Skill-adjacent role"
            else:
                job["relevance_reason"] = "Active role at this company"
            if match_class == MatchClass.ROLE:
                role_match_jobs.append(job)
            elif match_class == MatchClass.SKILLS:
                skills_match_jobs.append(job)
        jobs_by_class = {"A": role_match_jobs, "B": skills_match_jobs}

        if role_match_jobs:
            tier = "A"
            has_matching = True
            matching_jobs = role_match_jobs
            count = len(role_match_jobs)
            if target_role:
                role_display = target_role
                if not role_display.endswith("s") and count > 1:
                    role_display = f"{role_display}s"
                tier_reason = f"{count} job{'s' if count > 1 else ''} for {role_display}"
            else:
                tier_reason = f"{count} role-matching job{'s' if count > 1 else ''}"
        elif skills_match_jobs:
            tier = "B"
            has_matching = True
            matching_jobs = skills_match_jobs
            count = len(skills_match_jobs)
            skills_mentioned = set()
            for job in skills_match_jobs[:5]:
                reason = job.get("_match_reason", "")
                if "Uses your skills:" in reason:
                    for skill in reason.replace("Uses your skills:", "").strip().split(","):
                        s = skill.strip()
                        if s:
                            skills_mentioned.add(s)
            if skills_mentioned:
                skills_str = ", ".join(list(skills_mentioned)[:3])
                tier_reason = f"{count} job{'s' if count > 1 else ''} using {skills_str}"
            else:
                tier_reason = f"{count} job{'s' if count > 1 else ''} using your skills"
        else:
            tier = "C"
            has_matching = False
            matching_jobs = None
            company_industry = (company.get("industry") or "").strip()
            if company_industry:
                tier_reason = f"Hiring in {company_industry}"
            elif target_industry:
                tier_reason = f"In your target space: {target_industry}"
            else:
                tier_reason = "Actively hiring"

        # Industry relevance gate: Channel C companies cannot be Tier A/B
        # when the user has an explicit target industry.  Channel C retrieves
        # from KG-adjacent industries — a role/skills match there is
        # coincidental, not a genuine fit for the user's stated industry.
        is_channel_c = company.get("_source_channel") == "C"
        if is_channel_c and ctx.industry.source == FieldSource.EXPLICIT and tier in ("A", "B"):
            tier = "C"
            has_matching = False
            matching_jobs = None
            company_industry = (company.get("industry") or "").strip()
            tier_reason = f"Exploratory — {company_industry}" if company_industry else "Exploratory match"

        tier_c_fallback = is_channel_c and tier == "C"

        tiered = _build_company_result(
            company, tier=tier, has_matching_jobs=has_matching,
            matching_jobs=matching_jobs, has_open_jobs=bool(surviving or company.get("_jobs")),
            source="db", origin=ctx.mode, tier_reason=tier_reason,
            jobs_by_class=jobs_by_class,
        )
        tiered["open_job_count"] = company.get("_open_job_count", len(surviving))
        if tier_c_fallback:
            tiered["tier_c_fallback"] = True
        tiered_results.append(tiered)

    # Unverified (LLM) companies → Tier C
    for company in unverified_companies:
        tiered = _build_company_result(
            company, tier="C", has_matching_jobs=False, matching_jobs=None,
            has_open_jobs=False, source="llm", origin=ctx.mode,
            tier_reason="Unverified company (career intelligence)",
            jobs_by_class={"A": [], "B": []},
        )
        tiered_results.append(tiered)

    # ================================================================
    # STEP 3: Score within bucket
    # ================================================================
    for company in tiered_results:
        best_job = _select_best_job(company.get("jobs_by_class") or {}, user_skill_terms)
        tier = company.get("tier", "C")
        score = _score_company(
            company, best_job, tier, internal_profile,
            user_skill_terms, _skills_from_different_role,
            target_industry_keys=target_industry_keys,
        )
        company["composite_score"] = score
        company["best_job"] = best_job

    # User preference exclusions (industry/company_type exclusions, negative reactions)
    if user_preferences:
        for company in tiered_results:
            if company.get("composite_score", 0) <= 0:
                continue
            cind = (company.get("industry") or "").lower()
            ctype = (company.get("company_type") or "").lower()
            cid = company.get("company_id") or company.get("id")
            for pref in user_preferences:
                pt = pref.get("preference_type")
                if pt == "exclusion":
                    cat = pref.get("category", "")
                    val = pref.get("value", "").lower()
                    if (cat == "industry" and val in cind) or (cat == "company_type" and val in ctype):
                        company["composite_score"] = 0
                        break
                if pt == "company_reaction" and pref.get("sentiment") == "negative":
                    if pref.get("company_id") == cid:
                        company["composite_score"] = 0
                        break

    # Attach matched_skills and matched_job_titles
    user_skill_lower = {str(s).strip().lower() for s in user_skills if s}
    for company in tiered_results:
        cid = str(company.get("company_id") or company.get("id") or "")
        # Find the source company for all_jobs
        source_company = next(
            (c for c in verified_companies + unverified_companies
             if str(c.get("id") or c.get("company_id") or "") == cid),
            None,
        )
        all_company_jobs = (source_company or {}).get("_jobs", [])
        if user_skill_lower and all_company_jobs:
            all_job_skills: Set[str] = set()
            for job in all_company_jobs:
                for tag in (job.get("extracted_skills") or job.get("tags") or []):
                    t = str(tag).strip().lower()
                    if t:
                        all_job_skills.add(t)
            company["matched_skills"] = [s for s in user_skill_lower if s in all_job_skills]
        else:
            company["matched_skills"] = []

        jobs_by_class = company.get("jobs_by_class") or {}
        all_match_jobs = list(jobs_by_class.get("A", [])) + list(jobs_by_class.get("B", []))
        seen_titles: Set[str] = set()
        matched_titles: List[str] = []
        for j in all_match_jobs:
            t = j.get("title")
            if t and t not in seen_titles:
                seen_titles.add(t)
                matched_titles.append(t)
            if len(matched_titles) >= 3:
                break
        company["matched_job_titles"] = matched_titles

    # Intent scoring (enrichment, optional)
    try:
        from services.signals.intent_scorer import score_batch_intent
        score_batch_intent(tiered_results, {})
    except Exception as e:  # noqa: BLE001
        logger.warning("[%s] Intent scoring failed: %s", thread_id, e)

    # Match reasons (template-based, zero-latency)
    from services.search.match_reasons import generate_match_reasons
    for company in tiered_results:
        company["match_reasons"] = generate_match_reasons(company, ctx)

    # Shim: downstream expects relevance_score (0-1 float)
    for c in tiered_results:
        c["relevance_score"] = (c.get("composite_score") or 0) / 100.0

    # ================================================================
    # Sort: bucket order → score within bucket
    # ================================================================
    tier_order = {"A": 0, "B": 1, "C": 2}
    tiered_results.sort(key=lambda c: (
        tier_order.get(c.get("tier", "C"), 2),
        -(c.get("role_match_job_count") or c.get("matching_job_count") or 0),
        -(c.get("composite_score") or 0),
    ))

    # Finalize
    for c in tiered_results:
        c["origin"] = ctx.mode
        if not c.get("source"):
            c["source"] = "db" if c.get("id") or c.get("company_id") else "llm"
        if not c.get("company_id") and c.get("id"):
            c["company_id"] = c["id"]

    final = tiered_results

    elapsed = time.time() - start
    logger.info("[%s] rank_and_filter: %d companies in %.2fs", thread_id, len(final), elapsed)

    return RankedResult(
        companies=final,
        metadata={
            "mode": ctx.mode,
            "timing": elapsed,
            "total_before_limit": len(tiered_results),
        },
    )


# ── Backward-compat exports (not used by new rank_and_filter) ────

_UNIFIED_WEIGHTS: Dict[str, float] = {
    "skill_overlap":        0.25,
    "salary_match":         0.15,
    "seniority_role":       0.15,
    "industry_alignment":   0.15,
    "location_proximity":   0.10,
    "company_type":         0.20,
}

LMR_INDUSTRY_BOOST = 0.05
ASSESSMENT_STRENGTH_BOOST_MAX = 0.05
PERSONA_CATEGORY_BOOST = 0.04
_ASSESSMENT_BOOST_DIMENSIONS: tuple = (
    "domain_expertise",
    "problem_solving_rigor",
    "ownership_accountability",
    "experience_consistency",
    "impact_evidence",
)


def _extract_persona_categories(user_profile: Dict[str, Any]) -> List[str]:
    lmr = user_profile.get("labor_market_research")
    if not isinstance(lmr, dict):
        return []
    raw = lmr.get("recommended_categories") or []
    if not isinstance(raw, list):
        return []
    return [str(c).strip() for c in raw if isinstance(c, (str, bytes)) and str(c).strip()]


def _compute_assessment_strength_boost(
    assessments: Optional[Dict[str, Any]],
) -> float:
    if not assessments:
        return 0.0
    values: List[float] = []
    for dim in _ASSESSMENT_BOOST_DIMENSIONS:
        raw = assessments.get(dim)
        if raw is None:
            continue
        try:
            v = float(raw)
        except (TypeError, ValueError):
            continue
        values.append(max(0.0, min(1.0, v)))
    if not values:
        return 0.0
    avg = sum(values) / len(values)
    return ASSESSMENT_STRENGTH_BOOST_MAX * avg


def compute_unified_score(
    company: Dict[str, Any],
    best_job: Optional[Dict[str, Any]],
    user_profile: Dict[str, Any],
    hiring_signals: Optional[Dict[str, Any]] = None,
    profession_key: Optional[str] = None,
    user_preferences: Optional[List[Dict]] = None,
    assessments: Optional[Dict[str, Any]] = None,
    skills_from_different_role: bool = False,
    role_synonyms: Optional[List[str]] = None,
    lmr_favored_industries: Optional[List[str]] = None,
    persona_favored_categories: Optional[List[str]] = None,
    *, target_industry_keys: Optional[List[str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Legacy unified composite scorer. Kept for backward-compat with existing tests."""
    deal_breakers = user_profile.get("deal_breakers") or []
    if deal_breakers:
        blob = " ".join([
            str(company.get("name") or "").lower(),
            str(company.get("description") or "").lower(),
            str(company.get("industry") or "").lower(),
            str(company.get("company_type") or "").lower(),
            str(company.get("funding_stage") or "").lower(),
        ])
        for b in deal_breakers:
            if str(b).strip().lower() in blob:
                return 0, {"deal_breaker": True}

    user_skills = user_profile.get("resume_skills") or []
    if isinstance(user_skills, str):
        user_skills = [user_skills]
    skill_terms: Set[str] = {str(s).strip().lower() for s in user_skills if s}

    target_salary = user_profile.get("target_salary")

    sk, sk_n = _sig_skill_overlap(best_job, company, skill_terms, skills_from_different_role)
    sal, sal_n = _sig_salary_match(best_job, target_salary)
    sr, sr_n = _sig_seniority_role(best_job, user_profile, profession_key, assessments, role_synonyms=role_synonyms)
    ia, ia_n = _sig_industry_alignment(company, user_profile, target_industry_keys=target_industry_keys)
    lp, lp_n = _sig_location_proximity(company, user_profile)
    ct, ct_n = _sig_company_type(company, user_profile)

    skill_score = sk if not sk_n else 0.5
    salary_score = sal if not sal_n else 0.5
    role_score = sr if not sr_n else 0.5
    industry_score = ia if not ia_n else 0.5
    location_score = lp if not lp_n else 0.5
    company_type_score = ct if not ct_n else 0.5

    raw = (
        skill_score * _UNIFIED_WEIGHTS["skill_overlap"]
        + salary_score * _UNIFIED_WEIGHTS["salary_match"]
        + role_score * _UNIFIED_WEIGHTS["seniority_role"]
        + industry_score * _UNIFIED_WEIGHTS["industry_alignment"]
        + location_score * _UNIFIED_WEIGHTS["location_proximity"]
        + company_type_score * _UNIFIED_WEIGHTS["company_type"]
    )

    lmr_boost_applied = 0.0
    if lmr_favored_industries:
        company_industry = (company.get("industry") or "").strip().lower()
        if company_industry:
            for fav in lmr_favored_industries:
                fav_norm = (fav or "").strip().lower()
                if not fav_norm:
                    continue
                if fav_norm in company_industry or company_industry in fav_norm:
                    lmr_boost_applied = LMR_INDUSTRY_BOOST
                    raw = min(1.0, raw + lmr_boost_applied)
                    break

    assessment_boost_applied = _compute_assessment_strength_boost(assessments)
    if assessment_boost_applied:
        raw = min(1.0, raw + assessment_boost_applied)

    persona_category_boost_applied = 0.0
    if persona_favored_categories:
        company_cats_raw = company.get("categories") or []
        if isinstance(company_cats_raw, (list, tuple)) and company_cats_raw:
            company_cats_norm = {str(c).strip().lower() for c in company_cats_raw if c}
            favored_norm = {str(c).strip().lower() for c in persona_favored_categories if c}
            if company_cats_norm & favored_norm:
                persona_category_boost_applied = PERSONA_CATEGORY_BOOST
                raw = min(1.0, raw + persona_category_boost_applied)

    final = max(0, min(100, int(round(raw * 100))))

    preference_penalty = None
    if user_preferences and final > 0:
        cind = (company.get("industry") or "").lower()
        ctype = (company.get("company_type") or "").lower()
        cid = company.get("id") or company.get("company_id")
        for pref in user_preferences:
            pt = pref.get("preference_type")
            if pt == "exclusion":
                cat = pref.get("category", "")
                val = pref.get("value", "").lower()
                if (cat == "industry" and val in cind) or (cat == "company_type" and val in ctype):
                    final = 0
                    preference_penalty = f"excluded_{cat}:{val}"
                    break
            if pt == "company_reaction" and pref.get("sentiment") == "negative":
                if pref.get("company_id") == cid:
                    final = 0
                    preference_penalty = f"negative_reaction:{company.get('name', '')}"
                    break

    return final, {
        "skill_overlap":        skill_score,
        "salary_match":         salary_score,
        "seniority_role":       role_score,
        "industry_alignment":   industry_score,
        "location_proximity":   location_score,
        "company_type":         company_type_score,
        "lmr_boost":            lmr_boost_applied,
        "assessment_boost":     round(assessment_boost_applied, 4),
        "persona_category_boost": round(persona_category_boost_applied, 4),
        "null_signals":         sum(1 for n in (sk_n, sal_n, sr_n, ia_n, lp_n, ct_n) if n),
        "raw_weighted_01":      round(raw, 4),
        "deal_breaker":         False,
        "preference_penalty":   preference_penalty,
    }
