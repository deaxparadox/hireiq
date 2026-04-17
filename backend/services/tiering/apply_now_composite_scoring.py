"""
Apply Now composite ranking (0-100).

4 weighted components (each in [0, 1], NULL inputs default to 0.5 neutral):
  role_match 0.40, skills_overlap 0.25, location_match 0.20, freshness 0.15

All 4 components almost always have real data — no null-forcing rule needed.
market_view, company_fit, logistics, industry_depth are kept as functions but
used only for UI display signals, not scoring.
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

# Active scoring weights (4-component formula)
WEIGHT_ROLE = 0.40
WEIGHT_SKILLS = 0.25
WEIGHT_LOCATION = 0.20
WEIGHT_FRESHNESS = 0.15

# Retained for reference / UI display signals — not used in composite score
WEIGHT_MARKET = 0.0
WEIGHT_CATEGORY = 0.0
WEIGHT_COMPANY_FIT = 0.0
WEIGHT_LOGISTICS = 0.0
WEIGHT_INDUSTRY_DEPTH = 0.0

OPPORTUNITY_LABEL_SCORE: Dict[str, float] = {
    "sweet_spot": 1.0,
    "high_leverage": 1.0,
    "niche": 0.8,
    "competitive": 0.5,
    "hot_crowded": 0.5,
    "tough": 0.3,
}

_SIZE_TYPE_BANDS: Dict[str, Tuple[int, int]] = {
    "startup": (1, 80),
    "scaleup": (50, 800),
    "mid": (200, 5000),
    "mid-sized": (200, 5000),
    "large": (2000, 50000),
    "enterprise": (5000, 500000),
}

_COMPANY_TYPE_TO_PREFERENCE: Dict[str, Set[str]] = {
    "startup": {"privately held", "self-owned"},
    "scaleup": {"privately held"},
    "mid": {"privately held", "public company"},
    "mid-sized": {"privately held", "public company"},
    "large": {"public company", "privately held"},
    "enterprise": {"public company"},
}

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

_TECH_CATEGORIES = {
    "software_development", "engineering", "data_science", "devops",
    "information_technology", "cybersecurity", "artificial_intelligence",
}

_CLIENT_FACING_CATEGORIES = {
    "sales", "marketing", "customer_service", "business_development",
    "consulting", "account_management", "public_relations",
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


# ── Role match (absorbs seniority penalty) ──────────────────────────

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

    # SC-1: prefer extracted_skills (real skills from description) over tags (PL keywords)
    tag_terms = {str(t).strip().lower() for t in (job.get("extracted_skills") or job.get("tags") or []) if t}
    if user_skill_terms and tag_terms and user_skill_terms.intersection(tag_terms):
        best = min(1.0, best + 0.1)

    return best


def _is_seniority_misaligned(
    matching_jobs: List[Dict[str, Any]],
    career_level: Optional[str],
) -> bool:
    if not career_level or not matching_jobs:
        return False
    level_key = str(career_level).strip().lower().replace("_", " ").replace("-", " ")
    compatible = None
    for key, seniorities in _LEVEL_TO_SENIORITY.items():
        if key in level_key or level_key in key:
            compatible = seniorities
            break
    if compatible is None:
        return False
    misaligned = 0
    total_with_seniority = 0
    for job in matching_jobs:
        job_seniority = str(job.get("seniority") or "").strip().lower()
        if not job_seniority:
            continue
        total_with_seniority += 1
        if job_seniority not in compatible:
            misaligned += 1
    return total_with_seniority > 0 and misaligned > total_with_seniority / 2


def _role_match_component(
    matching_jobs: List[Dict[str, Any]],
    profession_key: Optional[str],
    target_role: Optional[str],
    user_skill_terms: Set[str],
    career_level: Optional[str] = None,
) -> Tuple[float, bool]:
    if not matching_jobs:
        return 0.5, True
    scores = [
        _role_match_component_for_job(j, profession_key, target_role, user_skill_terms)
        for j in matching_jobs
    ]
    best = max(scores)
    if career_level and _is_seniority_misaligned(matching_jobs, career_level):
        best *= 0.6
    return best, False


# ── Location match ──────────────────────────────────────────────────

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
        return 0.5, True

    if "remote" in rp or (tl and "remote" in tl):
        if "remote" in blob:
            return 1.0, False
        if not blob.strip():
            return 0.5, True
        return 0.2, False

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


# ── Category alignment ──────────────────────────────────────────────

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


# ── Freshness ───────────────────────────────────────────────────────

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


# ── Company fit (absorbs size + assessment + credibility) ───────────

def _company_fit_component(
    company: Dict[str, Any],
    user_profile: Dict[str, Any],
    assessment_data: Optional[Dict[str, Any]],
    matching_jobs: List[Dict[str, Any]],
) -> Tuple[float, bool]:
    signals: List[float] = []

    # Size alignment: reuse _SIZE_TYPE_BANDS logic
    target_company_type = user_profile.get("target_company_type")
    if target_company_type:
        t = str(target_company_type).strip().lower()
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
                    signals.append(1.0)  # was +5
                else:
                    signals.append(0.0)
            else:
                # Fallback: company_type string match
                company_type = str(company.get("company_type") or "").strip().lower()
                matched = False
                if company_type:
                    for key, valid_types in _COMPANY_TYPE_TO_PREFERENCE.items():
                        if key in t and company_type in valid_types:
                            signals.append(0.6)  # was +3
                            matched = True
                            break
                if not matched:
                    signals.append(0.0)

    # Assessment bonus
    if assessment_data and matching_jobs:
        all_cats: Set[str] = set()
        for job in matching_jobs:
            for c in job.get("categories") or []:
                if c:
                    all_cats.add(str(c).strip().lower())

        assessment_score = 0.0
        tech_depth = assessment_data.get("technical_depth")
        if tech_depth is not None:
            try:
                if float(tech_depth) >= 0.75 and all_cats.intersection(_TECH_CATEGORIES):
                    assessment_score += 0.5  # was +3
            except (TypeError, ValueError):
                pass
        comm_clarity = assessment_data.get("communication_clarity")
        if comm_clarity is not None:
            try:
                if float(comm_clarity) >= 0.75 and all_cats.intersection(_CLIENT_FACING_CATEGORIES):
                    assessment_score += 0.5  # was +3
            except (TypeError, ValueError):
                pass
        if assessment_score > 0:
            signals.append(min(1.0, assessment_score))

    # Credibility threshold (now included in final score)
    if assessment_data:
        cred = assessment_data.get("overall_credibility")
        if cred is not None:
            try:
                if float(cred) >= 0.85:
                    signals.append(1.0)  # was +5
                else:
                    signals.append(0.0)
            except (TypeError, ValueError):
                pass

    if not signals:
        return 0.5, True
    return sum(signals) / len(signals), False


# ── Logistics match (absorbs remote + salary) ──────────────────────

def _logistics_match_component(
    matching_jobs: List[Dict[str, Any]],
    user_profile: Dict[str, Any],
) -> Tuple[float, bool]:
    signals: List[float] = []

    # Remote preference — profile stores this under multiple field names depending on
    # whether it came from voicebot (work_arrangement/work_env_type) or direct save.
    remote_preference = (
        user_profile.get("remote_preference")
        or user_profile.get("work_arrangement")
        or user_profile.get("work_env_type")
    )
    if remote_preference and matching_jobs:
        pref = str(remote_preference).strip().lower()
        if pref in ("remote", "hybrid", "onsite", "flexible"):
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
            if total_with_data > 0:
                if aligned > 0:
                    signals.append(1.0)  # was +3
                elif conflicting == total_with_data:
                    signals.append(0.0)  # was -3
                else:
                    signals.append(0.5)

    # Salary match
    raw_min_salary = user_profile.get("min_salary_fulltime")
    min_sal = None
    if raw_min_salary is not None and raw_min_salary != "":
        try:
            v = int(raw_min_salary)
            if v > 0:
                min_sal = v
        except (TypeError, ValueError):
            pass
    if min_sal and matching_jobs:
        salary_matched = False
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
            if jmax >= min_sal:
                salary_matched = True
                break
        signals.append(1.0 if salary_matched else 0.0)

    if not signals:
        return 0.5, True
    return sum(signals) / len(signals), False


# ── Industry depth (reads pre-computed graph_score) ────────────────

def _industry_depth_component(company: Dict[str, Any]) -> Tuple[float, bool]:
    gs = company.get("graph_score")
    if gs is None:
        return 0.5, True
    try:
        val = float(gs)
        return max(0.0, min(1.0, val)), False
    except (TypeError, ValueError):
        return 0.5, True


# ── Skills overlap ─────────────────────────────────────────────────

def _skills_overlap_component(
    matching_jobs: List[Dict[str, Any]],
    user_skill_terms: Set[str],
) -> Tuple[float, bool]:
    """User skills ∩ job extracted_skills (falls back to tags).

    Returns (0.5, True) when no skill data exists on any job — treated as
    neutral rather than penalising companies that simply haven't been enriched.
    """
    if not matching_jobs or not user_skill_terms:
        return 0.5, True
    best = 0
    any_data = False
    for job in matching_jobs:
        skills = {
            str(s).strip().lower()
            for s in (job.get("extracted_skills") or job.get("tags") or [])
            if s
        }
        if skills:
            any_data = True
            best = max(best, len(user_skill_terms & skills))
    if not any_data:
        return 0.5, True
    if best >= 5:
        return 1.0, False
    if best >= 3:
        return 0.8, False
    if best >= 1:
        return 0.5, False
    return 0.2, False


# ── Deal breaker ────────────────────────────────────────────────────

def _deal_breaker_hit(company: Dict[str, Any], deal_breakers: List[Any]) -> bool:
    """
    SC-5: Check if company triggers any deal-breaker using structured field matching.

    Uses field-level matching to reduce false positives:
    - "no startups" checks company_type, funding_stage, employees_max (not blob)
    - "no enterprise" checks company_type, employees_min (not blob)
    - "no <location>" checks location field only (not full description)
    - Company name is NEVER matched (prevents "Startup Inc" false positive)
    - Industry/sector terms check specialties first, then description (targeted)

    Available company fields (from companies table):
      name, description, location, company_type, funding_stage,
      employees_min, employees_max, specialties, industry, founded
    """
    if not deal_breakers:
        return False

    company_type = str(company.get("company_type") or "").lower()
    funding_stage = str(company.get("funding_stage") or "").lower()
    location = str(company.get("location") or "").lower()
    employees_min = company.get("employees_min")
    employees_max = company.get("employees_max")
    specialties = " ".join(str(s).lower() for s in (company.get("specialties") or []))
    description = str(company.get("description") or "").lower()

    for breaker in deal_breakers:
        b = str(breaker).strip().lower()
        if not b:
            continue

        # --- Company size deal-breakers (structured field checks) ---
        if "startup" in b:
            # Check 1: company_type field
            if "startup" in company_type:
                return True
            
            # Check 2: funding_stage (seed/pre-seed/angel = startup)
            if funding_stage in ("seed", "pre_seed", "pre-seed", "angel", "pre-series a"):
                return True
            
            # Check 3: Small employee count as startup signal
            if employees_max is not None:
                try:
                    if int(employees_max) < 50:
                        return True
                except (TypeError, ValueError):
                    pass
            continue

        if "enterprise" in b or "corporate" in b:
            # Check 1: company_type field
            if "public" in company_type or "enterprise" in company_type:
                return True
            
            # Check 2: Large employee count as enterprise signal
            if employees_min is not None:
                try:
                    if int(employees_min) > 5000:
                        return True
                except (TypeError, ValueError):
                    pass
            continue

        # --- Location deal-breakers (field-level, not blob) ---
        if b.startswith("no "):
            excluded = b[3:].strip()
            
            # Check if it's a location exclusion
            if excluded and len(excluded) > 2 and excluded in location:
                return True
            
            # Check if it's an industry/sector exclusion (e.g., "no tobacco", "no gambling")
            # Look in specialties and description
            if excluded and len(excluded) > 2:
                if excluded in specialties or excluded in description:
                    return True
            continue

        # --- Industry/sector deal-breakers without "no" prefix ---
        # Check specialties FIRST (most specific), then description
        # Examples: "tobacco", "gambling", "defense", "consulting"
        sector_terms = ("tobacco", "gambling", "defense", "consulting", "recruiting", "staffing")
        if any(term in b for term in sector_terms):
            if b in specialties or b in description:
                return True
            continue

    return False


# ── Main composite score ────────────────────────────────────────────

def compute_apply_now_composite_score(
    company: Dict[str, Any],
    search_context: Dict[str, Any],
    user_profile: Dict[str, Any],
    market_view: Any,
    profession_key: Optional[str],
    assessment_data: Optional[Dict[str, Any]] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Compute weighted composite score (0-100) for tiered Apply Now company."""
    if _deal_breaker_hit(company, user_profile.get("deal_breakers") or []):
        return 0, {"deal_breaker": True}

    jobs_by_class = company.get("jobs_by_class") or {}
    matching_jobs: List[Dict[str, Any]] = list(jobs_by_class.get("A", [])) + list(
        jobs_by_class.get("B", [])
    )

    user_skills = search_context.get("skills") or user_profile.get("resume_skills") or []
    user_skill_terms = {str(s).strip().lower() for s in user_skills if s}

    target_role = search_context.get("target_role") or user_profile.get("target_role")
    target_industry = search_context.get("target_industry") or user_profile.get("target_industry")
    target_location = (
        search_context.get("location")
        or search_context.get("target_location")
        or user_profile.get("target_location")
        or ""
    )
    # Location expansion produces a list (e.g. "Netherlands" → 8 Dutch cities).
    # str(list) creates garbage like "['Amsterdam, Netherlands', ...]" which
    # breaks token matching. Use the first entry — all entries share the same
    # country, so any one of them is enough to match a Dutch company.
    if isinstance(target_location, list):
        target_location = target_location[0] if target_location else ""

    career_level = search_context.get("career_level")

    # Normalize remote preference — voicebot saves to work_arrangement/work_env_type,
    # direct profile saves to remote_preference.
    remote_preference = (
        user_profile.get("remote_preference")
        or user_profile.get("work_arrangement")
        or user_profile.get("work_env_type")
    )

    # ── 4-component scoring ────────────────────────────────────────
    r_score, r_null = _role_match_component(
        matching_jobs, profession_key, target_role, user_skill_terms, career_level
    )
    # Tier B penalty fix: Tier B companies have skills-match jobs but no role-match jobs.
    # Penalising them on role_match defeats the purpose of Tier B classification.
    # Treat role_match as neutral (0.5) for Tier B companies instead of 0.0.
    if company.get("tier") == "B" and r_score < 0.3:
        r_score = 0.5
        r_null = False

    sk_score, sk_null = _skills_overlap_component(matching_jobs, user_skill_terms)

    l_score, l_null = _location_match_component(
        company, matching_jobs, str(target_location), remote_preference
    )

    f_score, f_null = _freshness_component(matching_jobs)

    null_components = sum(1 for x in (r_null, sk_null, l_null, f_null) if x)

    components = {
        "role_match": r_score,
        "skills_overlap": sk_score,
        "location_match": l_score,
        "freshness": f_score,
    }

    weights_dict = {
        "role": WEIGHT_ROLE,
        "skills": WEIGHT_SKILLS,
        "location": WEIGHT_LOCATION,
        "freshness": WEIGHT_FRESHNESS,
    }

    raw = (
        WEIGHT_ROLE * r_score
        + WEIGHT_SKILLS * sk_score
        + WEIGHT_LOCATION * l_score
        + WEIGHT_FRESHNESS * f_score
    )
    final = max(0, min(100, int(round(raw * 100))))

    # CI-2: Apply preference-based adjustments (M0b Sprint)
    # If user has explicit exclusions or negative company reactions, set score to 0
    preference_penalty_applied = False
    preference_penalty_reason = None
    
    if context:
        user_preferences = context.get("user_preferences", [])
        company_industry = (company.get("industry") or "").lower()
        company_type = (company.get("company_type") or "").lower()
        company_id = company.get("id")
        
        for pref in user_preferences:
            pref_type = pref.get("preference_type")
            
            # Exclusion: if user excluded this industry/company_type, set score to 0
            if pref_type == "exclusion":
                category = pref.get("category", "")
                value = pref.get("value", "").lower()
                
                if category == "industry" and value in company_industry:
                    final = 0
                    preference_penalty_applied = True
                    preference_penalty_reason = f"excluded_industry:{value}"
                    break
                elif category == "company_type" and value in company_type:
                    final = 0
                    preference_penalty_applied = True
                    preference_penalty_reason = f"excluded_company_type:{value}"
                    break
            
            # Company reaction: if user rejected this specific company, exclude it
            if pref_type == "company_reaction" and pref.get("sentiment") == "negative":
                if pref.get("company_id") == company_id:
                    final = 0
                    preference_penalty_applied = True
                    preference_penalty_reason = f"negative_company_reaction:{company.get('name', 'unknown')}"
                    break

    breakdown = {
        **components,
        "null_components": null_components,
        "insufficient_data": False,
        "raw_weighted_01": round(raw, 4),
        "weights": weights_dict,
        "preference_penalty_applied": preference_penalty_applied,
        "preference_penalty_reason": preference_penalty_reason,
    }
    return final, breakdown
