"""
Sprint 3b Story 2 — Apply Now composite ranking (0–100).

Weighted components (each in [0, 1], NULL inputs default to 0.5 neutral):
  market_opportunity 0.25, role_match 0.30, location_match 0.15,
  category_alignment 0.15, freshness 0.15

If 3+ components have no usable signal (null_components), score is forced to 0
(insufficient data — caller should drop or treat as ignore).

See DEVELOPER_SPRINT_PLAN_3b.txt Story 2 for the full contract.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from services.search.ontology_translator import (
    translate_categories_to_industry,
    translate_profession_to_onet,
    translate_profession_to_pl_categories,
    translate_user_industry_phrase_to_categories,
)
from services.search.job_matching_service import _match_role_with_ontology

logger = logging.getLogger(__name__)

WEIGHT_MARKET = 0.25
WEIGHT_ROLE = 0.30
WEIGHT_LOCATION = 0.15
WEIGHT_CATEGORY = 0.15
WEIGHT_FRESHNESS = 0.15

# portfolio / KG opportunity_label -> [0,1] market opportunity factor
OPPORTUNITY_LABEL_SCORE: Dict[str, float] = {
    "sweet_spot": 1.0,
    "high_leverage": 1.0,
    "niche": 0.8,  # emerging-like
    "competitive": 0.5,
    "hot_crowded": 0.5,
    "tough": 0.3,
}

# Rough company-size bands vs target_company_type (Sprint 3b Story 2 size bonus)
_SIZE_TYPE_BANDS: Dict[str, Tuple[int, int]] = {
    "startup": (1, 80),
    "scaleup": (50, 800),
    "mid": (200, 5000),
    "mid-sized": (200, 5000),
    "large": (2000, 50000),
    "enterprise": (5000, 500000),
}


def _norm_tokens(s: str) -> Set[str]:
    return {t for t in str(s).lower().replace(",", " ").split() if len(t) > 1}


def _onet_family(code: Optional[str]) -> str:
    if not code:
        return ""
    return str(code).strip().split(".")[0].strip()


def _market_score_from_label(label: Optional[str]) -> float:
    if not label:
        return 0.5
    return OPPORTUNITY_LABEL_SCORE.get(str(label).strip().lower(), 0.5)


def _industry_key_variants(key: str) -> Set[str]:
    """KG industry keys (e.g. information) vs translator keys (information_technology)."""
    k = str(key).strip().lower()
    out = {k}
    if k.endswith("_technology"):
        out.add(k[: -len("_technology")])
    if "_" in k:
        out.add(k.split("_")[0])
    return out


def _lookup_market_opportunity(
    dominant_industry_key: str,
    market_view: Any,
) -> Tuple[float, bool]:
    """
    Returns (score 0-1, is_null_component).
    Null when we cannot map job categories to an industry or market_view missing.
    """
    if not dominant_industry_key:
        return 0.5, True
    if market_view is None or not getattr(market_view, "industries", None):
        return 0.5, True
    want = _industry_key_variants(dominant_industry_key)
    for item in market_view.industries:
        ik = str(item.industry_key or "").lower()
        iname = str(item.industry_name or "").lower()
        if ik in want or want.intersection(_industry_key_variants(ik)):
            return _market_score_from_label(item.opportunity_label), False
        if dominant_industry_key.lower() in iname or any(v in iname for v in want if len(v) > 4):
            return _market_score_from_label(item.opportunity_label), False
    return 0.5, False


def _dominant_industry_from_jobs(matching_jobs: List[Dict[str, Any]]) -> str:
    """Pick ontology industry key from job categories (majority vote)."""
    all_cats: List[str] = []
    for job in matching_jobs:
        for c in job.get("categories") or []:
            if c:
                all_cats.append(str(c).strip().lower())
    if not all_cats:
        return ""
    counts: Dict[str, int] = {}
    for c in all_cats:
        counts[c] = counts.get(c, 0) + 1
    top_cat = max(counts.items(), key=lambda kv: kv[1])[0]
    return translate_categories_to_industry([top_cat])


def _role_match_component_for_job(
    job: Dict[str, Any],
    profession_key: Optional[str],
    target_role: Optional[str],
    user_skill_terms: Set[str],
) -> float:
    user_onet = translate_profession_to_onet(profession_key or "")
    job_code = job.get("onet_code") or job.get("onet_occupation")
    job_family = job.get("onet_family") or _onet_family(job_code)

    best = 0.0
    jf = _onet_family(str(job_family) if job_family else "")
    jc = _onet_family(str(job_code) if job_code else "")

    for prefix in user_onet:
        p = _onet_family(prefix)
        if jc and (jc == p or jc.startswith(p) or p.startswith(jc)):
            best = max(best, 1.0)
        elif jf and (jf == p or jf.startswith(p) or p.startswith(jf)):
            best = max(best, 0.8)

    job_cats = {str(c).strip().lower() for c in (job.get("categories") or []) if c}
    user_cats = set(translate_profession_to_pl_categories(profession_key or "software_developers"))
    if job_cats & user_cats:
        best = max(best, 0.5)

    if target_role and job.get("title"):
        if _match_role_with_ontology(target_role, str(job.get("title")), "composite"):
            best = max(best, 0.3)

    tag_terms = {str(t).strip().lower() for t in (job.get("tags") or []) if t}
    if user_skill_terms and tag_terms and user_skill_terms.intersection(tag_terms):
        best = min(1.0, best + 0.1)

    return best


def _role_match_component(
    matching_jobs: List[Dict[str, Any]],
    profession_key: Optional[str],
    target_role: Optional[str],
    user_skill_terms: Set[str],
) -> Tuple[float, bool]:
    if not matching_jobs:
        return 0.5, True
    scores = [
        _role_match_component_for_job(j, profession_key, target_role, user_skill_terms)
        for j in matching_jobs
    ]
    return max(scores), False


def _merge_location_blobs(company: Dict[str, Any], matching_jobs: List[Dict[str, Any]]) -> str:
    parts: List[str] = []
    if company.get("location"):
        parts.append(str(company.get("location")).lower())
    for loc in company.get("location_data") or []:
        if isinstance(loc, dict):
            parts.append(
                " ".join(
                    str(loc.get(k) or "")
                    for k in ("city", "region", "country", "continent")
                ).lower()
            )
    for job in matching_jobs:
        if job.get("location"):
            parts.append(str(job.get("location")).lower())
        for loc in job.get("location_data") or []:
            if isinstance(loc, dict):
                parts.append(
                    " ".join(
                        str(loc.get(k) or "")
                        for k in ("city", "region", "country", "continent")
                    ).lower()
                )
    return " ".join(p for p in parts if p.strip())


def _location_match_component(
    company: Dict[str, Any],
    matching_jobs: List[Dict[str, Any]],
    target_location: str,
    remote_preference: Optional[str],
) -> Tuple[float, bool]:
    blob = _merge_location_blobs(company, matching_jobs)
    tl = str(target_location or "").strip().lower()
    rp = str(remote_preference or "").strip().lower()

    if not tl and not rp:
        return 0.5, False  # neutral — "no preference" path

    if "remote" in rp or (tl and "remote" in tl):
        if "remote" in blob or not blob.strip():
            return 0.5, False
        return 0.5, False

    if not tl:
        return 0.5, False

    if tl in blob:
        return 1.0, False

    tokens = _norm_tokens(tl)
    if tokens and any(t in blob for t in tokens if len(t) > 3):
        return 1.0, False

    if "," in tl:
        country = tl.split(",")[-1].strip()
        if country and country in blob:
            return 0.7, False

    for continent in ("europe", "asia", "americas", "africa", "oceania"):
        if continent in tl and continent in blob:
            return 0.4, False

    if blob.strip():
        return 0.2, False
    return 0.5, True


def _category_alignment_component(
    company: Dict[str, Any],
    matching_jobs: List[Dict[str, Any]],
    profession_key: Optional[str],
    target_industry_phrase: Optional[str],
    user_skill_terms: Set[str],
) -> Tuple[float, bool]:
    user_cats: Set[str] = set()
    if profession_key:
        user_cats.update(translate_profession_to_pl_categories(profession_key))
    user_cats.update(translate_user_industry_phrase_to_categories(target_industry_phrase))

    if not user_cats:
        return 0.5, True

    job_cats: Set[str] = set()
    for job in matching_jobs:
        for c in job.get("categories") or []:
            job_cats.add(str(c).strip().lower())

    overlap = len(user_cats.intersection(job_cats))
    if overlap >= 3:
        base = 1.0
    elif overlap >= 1:
        base = 0.6
    else:
        base = 0.0

    ind = str(company.get("industry") or "").strip().lower()
    tip = str(target_industry_phrase or "").strip().lower()
    if ind and tip and (tip in ind or ind in tip):
        base = min(1.0, base + 0.1)

    specs = company.get("specialties") or []
    if user_skill_terms and specs:
        spec_l = {str(s).strip().lower() for s in specs if s}
        if user_skill_terms.intersection(spec_l):
            base = min(1.0, base + 0.1)

    return base, False


def _freshness_component(matching_jobs: List[Dict[str, Any]]) -> Tuple[float, bool]:
    if not matching_jobs:
        return 0.5, True
    now = datetime.now(timezone.utc)
    best = -1.0
    any_ts = False
    for job in matching_jobs:
        raw_ts = job.get("first_seen_at") or job.get("posted_at") or job.get("last_seen_at")
        if not raw_ts or not isinstance(raw_ts, str):
            continue
        any_ts = True
        try:
            ts = raw_ts.replace("Z", "+00:00")
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age = now - dt
            if age <= timedelta(days=2):
                best = max(best, 1.0)
            elif age <= timedelta(days=7):
                best = max(best, 0.7)
            else:
                best = max(best, 0.4)
        except (ValueError, TypeError):
            continue
    if not any_ts:
        return 0.5, True
    if best < 0:
        return 0.5, True
    return best, False


_COMPANY_TYPE_TO_PREFERENCE: Dict[str, Set[str]] = {
    "startup": {"privately held", "self-owned"},
    "scaleup": {"privately held"},
    "mid": {"privately held", "public company"},
    "mid-sized": {"privately held", "public company"},
    "large": {"public company", "privately held"},
    "enterprise": {"public company"},
}


def _company_size_bonus_points(
    company: Dict[str, Any],
    target_company_type: Optional[str],
) -> int:
    if not target_company_type:
        return 0
    t = str(target_company_type).strip().lower()

    # 1. Employee count range overlap (existing logic, enhanced)
    band = None
    for key, b in _SIZE_TYPE_BANDS.items():
        if key in t:
            band = b
            break

    if band:
        cmin = company.get("employees_min")
        cmax = company.get("employees_max")
        try:
            emin = int(cmin) if cmin is not None else None
            emax = int(cmax) if cmax is not None else None
        except (TypeError, ValueError):
            emin, emax = None, None

        if emin is not None or emax is not None:
            lo, hi = band
            c_lo = emin if emin is not None else emax or 0
            c_hi = emax if emax is not None else emin or c_lo
            if not (c_hi < lo or c_lo > hi):
                return 5

    # 2. company_type string match (weaker signal, fallback when no employee data)
    company_type = str(company.get("company_type") or "").strip().lower()
    if company_type:
        for key, valid_types in _COMPANY_TYPE_TO_PREFERENCE.items():
            if key in t and company_type in valid_types:
                return 3

    return 0


_LEVEL_TO_SENIORITY: Dict[str, Set[str]] = {
    "junior": {"intern", "junior", "entry", "entry_level", "non_manager"},
    "mid": {"mid", "mid_level", "non_manager", "junior", "senior"},
    "senior": {"senior", "mid", "staff", "manager"},
    "staff": {"staff", "senior", "principal", "manager"},
    "principal": {"principal", "staff", "director", "manager", "executive"},
    "lead": {"lead", "senior", "staff", "manager"},
    "director": {"director", "manager", "executive", "vp"},
    "vp": {"vp", "director", "executive", "c-level"},
    "executive": {"executive", "c-level", "vp", "director"},
    "c-level": {"c-level", "executive", "vp"},
}


def _seniority_penalty_points(
    matching_jobs: List[Dict[str, Any]],
    career_level: Optional[str],
) -> int:
    if not career_level or not matching_jobs:
        return 0

    level_key = str(career_level).strip().lower().replace("_", " ").replace("-", " ")
    compatible = None
    for key, seniorities in _LEVEL_TO_SENIORITY.items():
        if key in level_key or level_key in key:
            compatible = seniorities
            break

    if compatible is None:
        return 0

    misaligned = 0
    total_with_seniority = 0
    for job in matching_jobs:
        job_seniority = str(job.get("seniority") or "").strip().lower()
        if not job_seniority:
            continue
        total_with_seniority += 1
        if job_seniority not in compatible:
            misaligned += 1

    if total_with_seniority > 0 and misaligned > total_with_seniority / 2:
        return -5

    return 0


def _remote_preference_bonus_points(
    matching_jobs: List[Dict[str, Any]],
    remote_preference: Optional[str],
) -> int:
    if not remote_preference or not matching_jobs:
        return 0

    pref = str(remote_preference).strip().lower()
    if pref not in ("remote", "hybrid", "onsite", "flexible"):
        return 0

    aligned = 0
    conflicting = 0
    total_with_data = 0

    for job in matching_jobs:
        emp_type = str(job.get("employment_type") or "").lower()
        job_location = str(job.get("location") or "").lower()

        is_remote = any(
            kw in emp_type or kw in job_location
            for kw in ("remote", "wfh", "work from home", "anywhere")
        )
        is_onsite = any(
            kw in emp_type
            for kw in ("onsite", "on-site", "in-office", "office")
        )
        is_hybrid = "hybrid" in emp_type or "hybrid" in job_location

        if not (is_remote or is_onsite or is_hybrid):
            continue

        total_with_data += 1

        if pref == "remote":
            if is_remote:
                aligned += 1
            elif is_onsite:
                conflicting += 1
        elif pref == "onsite":
            if is_onsite or is_hybrid:
                aligned += 1
        elif pref == "hybrid":
            if is_hybrid or is_remote:
                aligned += 1
            elif is_onsite:
                conflicting += 1
        elif pref == "flexible":
            aligned += 1

    if total_with_data == 0:
        return 0
    if aligned > 0:
        return 3
    if conflicting == total_with_data:
        return -3
    return 0


def _salary_match_bonus_points(
    matching_jobs: List[Dict[str, Any]],
    min_salary_fulltime: Optional[int],
) -> int:
    if not min_salary_fulltime or not matching_jobs:
        return 0

    for job in matching_jobs:
        job_max = job.get("salary_max_usd") or job.get("salary_max")
        try:
            jmax = int(job_max) if job_max is not None else None
        except (TypeError, ValueError):
            continue

        if jmax is None:
            continue

        time_unit = str(job.get("salary_time_unit") or "").lower()
        if time_unit in ("monthly", "month", "per_month"):
            jmax *= 12

        if jmax >= min_salary_fulltime:
            return 3

    return 0


_TECH_CATEGORIES = {
    "software_development", "engineering", "data_science", "devops",
    "information_technology", "cybersecurity", "artificial_intelligence",
}

_CLIENT_FACING_CATEGORIES = {
    "sales", "marketing", "customer_service", "business_development",
    "consulting", "account_management", "public_relations",
}


def _assessment_bonus_points(
    matching_jobs: List[Dict[str, Any]],
    assessment_data: Optional[Dict[str, Any]],
) -> int:
    if not assessment_data or not matching_jobs:
        return 0

    all_cats: Set[str] = set()
    for job in matching_jobs:
        for c in job.get("categories") or []:
            if c:
                all_cats.add(str(c).strip().lower())

    bonus = 0

    tech_depth = assessment_data.get("technical_depth")
    if tech_depth is not None:
        try:
            if float(tech_depth) >= 0.75 and all_cats.intersection(_TECH_CATEGORIES):
                bonus += 3
        except (TypeError, ValueError):
            pass

    comm_clarity = assessment_data.get("communication_clarity")
    if comm_clarity is not None:
        try:
            if float(comm_clarity) >= 0.75 and all_cats.intersection(_CLIENT_FACING_CATEGORIES):
                bonus += 3
        except (TypeError, ValueError):
            pass

    return bonus


def _credibility_threshold_adjustment(
    assessment_data: Optional[Dict[str, Any]],
) -> int:
    if not assessment_data:
        return 0
    cred = assessment_data.get("overall_credibility")
    if cred is None:
        return 0
    try:
        if float(cred) >= 0.85:
            return 5
        return 0
    except (TypeError, ValueError):
        return 0


def _deal_breaker_hit(company: Dict[str, Any], deal_breakers: List[Any]) -> bool:
    if not deal_breakers:
        return False
    blob = " ".join(
        [
            str(company.get("name") or "").lower(),
            str(company.get("description") or "").lower(),
            str(company.get("location") or "").lower(),
            str(company.get("company_type") or "").lower(),
            str(company.get("funding_stage") or "").lower(),
        ]
    )
    for breaker in deal_breakers:
        b = str(breaker).strip().lower()
        if b and b in blob:
            return True
    return False


def compute_apply_now_composite_score(
    company: Dict[str, Any],
    search_context: Dict[str, Any],
    user_profile: Dict[str, Any],
    market_view: Any,
    profession_key: Optional[str],
    assessment_data: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """
    Compute Sprint 3b Story 2 composite score for a tiered Apply Now company (A/B).

    Expects company to include jobs_by_class with matching jobs in A/B lists.
    """
    if _deal_breaker_hit(company, user_profile.get("deal_breakers") or []):
        return 0, {"deal_breaker": True}

    jobs_by_class = company.get("jobs_by_class") or {}
    matching_jobs: List[Dict[str, Any]] = list(jobs_by_class.get("A", [])) + list(
        jobs_by_class.get("B", [])
    )

    user_skills = search_context.get("skills") or user_profile.get("resume_skills") or []
    user_skill_terms = {str(s).strip().lower() for s in user_skills if s}

    target_role = search_context.get("target_role") or user_profile.get("target_role")
    target_industry = search_context.get("target_industry") or user_profile.get(
        "target_industry"
    )
    target_location = (
        search_context.get("location")
        or search_context.get("target_location")
        or user_profile.get("target_location")
        or ""
    )
    remote_preference = user_profile.get("remote_preference")

    dom_industry = _dominant_industry_from_jobs(matching_jobs)
    m_score, m_null = _lookup_market_opportunity(dom_industry, market_view)

    r_score, r_null = _role_match_component(
        matching_jobs, profession_key, target_role, user_skill_terms
    )

    l_score, l_null = _location_match_component(
        company, matching_jobs, str(target_location), remote_preference
    )

    c_score, c_null = _category_alignment_component(
        company, matching_jobs, profession_key, target_industry, user_skill_terms
    )

    f_score, f_null = _freshness_component(matching_jobs)

    null_components = sum(1 for x in (m_null, r_null, l_null, c_null, f_null) if x)

    components = {
        "market_opportunity": m_score,
        "role_match": r_score,
        "location_match": l_score,
        "category_alignment": c_score,
        "freshness": f_score,
    }

    if null_components >= 3:
        return 0, {
            **components,
            "null_components": null_components,
            "insufficient_data": True,
            "weights": {
                "market": WEIGHT_MARKET,
                "role": WEIGHT_ROLE,
                "location": WEIGHT_LOCATION,
                "category": WEIGHT_CATEGORY,
                "freshness": WEIGHT_FRESHNESS,
            },
        }

    raw = (
        WEIGHT_MARKET * m_score
        + WEIGHT_ROLE * r_score
        + WEIGHT_LOCATION * l_score
        + WEIGHT_CATEGORY * c_score
        + WEIGHT_FRESHNESS * f_score
    )
    base_100 = int(round(max(0.0, min(1.0, raw)) * 100))

    size_bonus = _company_size_bonus_points(
        company, user_profile.get("target_company_type")
    )

    career_level = search_context.get("career_level") or user_profile.get("career_level")
    seniority_penalty = _seniority_penalty_points(matching_jobs, career_level)

    remote_bonus = _remote_preference_bonus_points(
        matching_jobs, user_profile.get("remote_preference")
    )

    raw_min_salary = user_profile.get("min_salary_fulltime")
    min_sal = None
    if raw_min_salary is not None and raw_min_salary != "":
        try:
            v = int(raw_min_salary)
            if v > 0:
                min_sal = v
        except (TypeError, ValueError):
            pass
    salary_bonus = _salary_match_bonus_points(matching_jobs, min_sal)

    assessment_bonus = _assessment_bonus_points(matching_jobs, assessment_data)

    final = max(0, min(100, base_100 + size_bonus + seniority_penalty + remote_bonus + salary_bonus + assessment_bonus))

    breakdown = {
        **components,
        "null_components": null_components,
        "insufficient_data": False,
        "size_bonus": size_bonus,
        "seniority_penalty": seniority_penalty,
        "remote_bonus": remote_bonus,
        "salary_bonus": salary_bonus,
        "assessment_bonus": assessment_bonus,
        "credibility_threshold_adjustment": _credibility_threshold_adjustment(assessment_data),
        "raw_weighted_01": round(raw, 4),
        "dominant_industry_key": dom_industry or None,
        "weights": {
            "market": WEIGHT_MARKET,
            "role": WEIGHT_ROLE,
            "location": WEIGHT_LOCATION,
            "category": WEIGHT_CATEGORY,
            "freshness": WEIGHT_FRESHNESS,
        },
    }
    return final, breakdown
