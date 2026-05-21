"""
Layer 3: rank_and_filter() — Scoring, Filtering, Tiering.

Single function that takes NormalizedContext + raw company dicts from Layer 2
and returns scored, filtered, tiered results.

Steps:
  0. Fetch + pre-filter jobs (FactFilterService + EXPLICIT hard filters)
  1. Classify jobs (ROLE / SKILLS / NONE via classify_job)
  2. Score with 4-component composite (compute_apply_now_composite_score)
  3. Hard constraints → score=0 (deal breakers, user preference exclusions)
  4. Filter by mode thresholds (composite_floor, agent_action)
  5. Derive tier labels (A/B/C)
  6. Sort + cap
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from config.search_config import (
    MODE_FILTER_CONFIG,
    MODE_FILTER_DEFAULT,
    MIN_SCORE_THRESHOLD,
    TIER_DEFAULT_SCORES,
    TIERING_MAX_TOTAL_JOBS,
    TIERING_MAX_JOBS_PER_COMPANY,
)
from config.settings import settings
from services.search.normalized_context import FieldSource, NormalizedContext
from services.search.retriever import _is_non_geographic_location
from services.filtering import FactFilterService
from graph.components.search.utils import get_supabase_client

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
        "career_priority": (ctx.career_priority.value if ctx.career_priority
                            else ctx.soft_preferences.get("career_priority")),
        "career_level": ctx.career_level.value if ctx.career_level else None,
        "cached_lmr_industries": ctx.cached_lmr_industries,
        "labor_market_research": ctx.labor_market_research,
    }


# ── Unified company-level scorer (5-component) ────────────────────
#
# Used below to compute the per-company unified score. Every signal
# maps to a user profile field — nothing scores based on company data
# alone. This is distinct from the 8-component WEIGHT_* set in
# config/search_config.py, which drives the per-job Apply-Now composite
# score in services/tiering/apply_now_composite_scoring.py — both
# scorers are alive and intentional.
#
# Must sum to 1.0 (asserted below). The 8-component config-side weights
# carry the same invariant via a parallel assert in search_config.py.
#
# Removed signals (2026-05-12):
#   hiring_activity (was 0.20) — biased toward large companies with many
#     openings, not better profile matches.
#   freshness (was 0.10) — with MAX_JOB_AGE_DAYS=7, all returned jobs
#     are equally fresh; scoring freshness is pointless.
# Added: company_type (split from career_priority into its own signal).
_UNIFIED_WEIGHTS: Dict[str, float] = {
    "skill_overlap":        0.25,
    "salary_match":         0.15,
    "seniority_role":       0.15,
    "industry_alignment":   0.15,
    "location_proximity":   0.10,
    "company_type":         0.10,
    "career_priority":      0.10,
}

_UNIFIED_WEIGHT_TOTAL = sum(_UNIFIED_WEIGHTS.values())
assert abs(_UNIFIED_WEIGHT_TOTAL - 1.0) < 1e-9, (
    f"_UNIFIED_WEIGHTS must sum to 1.0, got {_UNIFIED_WEIGHT_TOTAL:.4f}"
)

# Audit fix: post-voicebot post_voice_tasks._generate_lmr writes the
# user's top labor-market-relevant industries to
# user_profiles.cached_lmr_industries. The normalizer reads them and
# appends to ctx.expanded_industry_terms (which the retriever uses to
# BROADEN the candidate set), but until this fix nothing in the ranker
# read those terms — so LMR-favored companies surfaced but didn't
# rank higher than equivalent non-LMR companies. The product vision
# of "LMR-favored industries rank first" was unimplemented.
#
# This boost is small enough that it can't override a hard mismatch
# (skill or role) but is meaningful at the borderline. Not added to
# _UNIFIED_WEIGHTS because it's an additive nudge applied AFTER the
# normalized 0-1 weighted sum, with the final cap at 1.0.
LMR_INDUSTRY_BOOST = 0.05

# Audit fix #2 — assessment dimensions previously unused in ranking.
# _sig_seniority_role already consumes overall_credibility,
# technical_depth, and communication_clarity. The other 5 dimensions
# (domain_expertise, problem_solving_rigor, ownership_accountability,
# experience_consistency, impact_evidence) are produced by the
# post-voicebot persona pipeline but were only displayed on the
# persona page — they had no effect on which companies surfaced or
# how they ranked.
#
# This boost rewards a completed-and-strong assessment without
# dominating the unified score. Same pattern as LMR_INDUSTRY_BOOST
# (additive after the weighted sum, capped at 1.0). The actual boost
# scales with the average strength of these 5 dimensions:
#   boost = ASSESSMENT_STRENGTH_BOOST_MAX * mean(non-null dims)
# So a user with average ~0.8 across the 5 gets ~+4 points, a user
# with ~0.3 gets ~+1.5 points. Users with no assessments get zero.
ASSESSMENT_STRENGTH_BOOST_MAX = 0.05
_ASSESSMENT_BOOST_DIMENSIONS: tuple = (
    "domain_expertise",
    "problem_solving_rigor",
    "ownership_accountability",
    "experience_consistency",
    "impact_evidence",
)


# Audit fix #5 — persona pipeline writes labor_market_research to
# user_profiles with a recommended_categories field that the migration
# comment explicitly described as "PL category strings for search
# boost". But until this fix nothing in the search pipeline read those
# categories. This boost rewards companies whose PredictLeads
# `categories` array overlaps with the persona's recommended set —
# narrower than LMR_INDUSTRY_BOOST (which boosts on industry name)
# and complementary, so a company in a recommended industry AND a
# recommended category gets both nudges.
PERSONA_CATEGORY_BOOST = 0.04


def _extract_persona_categories(user_profile: Dict[str, Any]) -> List[str]:
    """Pull recommended_categories from user_profile.labor_market_research.

    Returns an empty list when the profile has no LMR blob, the blob
    isn't a dict, or recommended_categories is missing/empty. Callers
    should pass the result straight to compute_unified_score; an empty
    list disables the boost.
    """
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
    """Average the 5 audit-flagged unused assessment dimensions and
    return a proportional additive boost in [0, ASSESSMENT_STRENGTH_BOOST_MAX].

    Returns 0.0 when assessments are missing or all 5 dims are null —
    so users without a voice-onboarded assessment get no penalty AND
    no bonus, exactly the same as before this fix.
    """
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
        # Clamp into [0, 1] so a bad upstream value can't blow up the boost.
        values.append(max(0.0, min(1.0, v)))
    if not values:
        return 0.0
    avg = sum(values) / len(values)
    return ASSESSMENT_STRENGTH_BOOST_MAX * avg


def _select_best_job(
    jobs_by_class: Dict[str, List[Dict]],
    user_skill_terms: Set[str],
) -> Optional[Dict]:
    """Pick the single highest-quality matching job for a company."""
    candidates = list(jobs_by_class.get("A", [])) + list(jobs_by_class.get("B", []))
    if not candidates:
        return None

    def _quality(job: Dict) -> int:
        skills = {str(s).lower() for s in (job.get("extracted_skills") or job.get("tags") or [])}
        overlap = len(user_skill_terms & skills) if user_skill_terms else 0
        tier_bonus = 3 if job.get("_match_class") == "ROLE" else 1
        return overlap + tier_bonus

    return max(candidates, key=_quality)


def _expand_skill_terms(terms: Set[str]) -> Set[str]:
    """Expand a set of skill terms using the ontology cache (synonyms + canonical)."""
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        expanded: Set[str] = set()
        for term in terms:
            for syn in cache.get_synonyms_for_term(term, "skill"):
                expanded.add(str(syn).strip().lower())
        return expanded or terms
    except Exception:  # noqa: BLE001 — synonym expansion is best-effort; fall back to the original terms on any cache/ontology failure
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
    denom = max(len(user_skill_terms), 3)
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


def _sig_seniority_role(
    best_job: Optional[Dict],
    user_profile: Dict,
    profession_key: Optional[str],
    assessments: Optional[Dict] = None,
    role_synonyms: Optional[List[str]] = None,
) -> Tuple[float, bool]:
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
        except Exception:  # noqa: BLE001 — tier-compat helper is best-effort; None is a valid downstream "unknown"
            base_compat = None

        # Step 1: basic level match
        if base_compat is None:
            level_score = 0.5
        elif base_compat:
            level_score = 1.0
        else:
            level_score = 0.2

        # Step 2: credibility adjustment from assessments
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

    # Step 3: role type alignment bonus from assessments (IC vs management) — additive cap 1.0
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



def _sig_company_type(company: Dict, user_profile: Dict) -> Tuple[float, bool]:
    """Score company size + age against user's target_company_type (Startup/Scaleup/Corporate)."""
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
    # All three matched = no real preference (e.g. "Startups, Scale-ups, or Larger Companies")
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
    # corporate
    size_score = 1.0 if is_large else 0.6 if is_mid else 0.3
    age_score = 1.0 if is_old else 0.5 if founded_year is None else 0.4
    return (size_score * 0.7 + age_score * 0.3), False


def _sig_career_priority(company: Dict, user_profile: Dict) -> Tuple[float, bool]:
    """Score funding_stage + public/private against user's career_priority (Growth/Stability/Balanced)."""
    pref = (user_profile.get("career_priority") or "").strip().lower()

    # Normalize Likert-scale numerics: 1-2 → stability, 3 → balanced, 4-5 → growth
    if pref in ("1", "2"):
        pref = "stability"
    elif pref in ("4", "5"):
        pref = "growth"
    elif pref == "3":
        pref = "balanced"

    if not pref or pref == "balanced":
        return 0.5, True

    funding = (company.get("funding_stage") or "").lower()
    company_type = (company.get("company_type") or "").lower()

    is_growth = "growth" in pref
    is_stability = "stability" in pref or "stable" in pref

    if not is_growth and not is_stability:
        return 0.5, True

    # No funding data — return neutral so this signal doesn't penalize
    if not funding and not company_type:
        return 0.5, True

    _EARLY_FUNDING = {"seed", "series a", "series b", "pre-seed", "angel"}
    _LATE_FUNDING = {"series c", "series d", "series e", "ipo", "post-ipo", "public"}
    is_early = any(kw in funding for kw in _EARLY_FUNDING)
    is_late = any(kw in funding for kw in _LATE_FUNDING)
    is_private = "private" in company_type
    is_public = "public" in company_type

    if is_growth:
        funding_score = 1.0 if is_early else 0.4 if is_late else 0.5
        type_score = 0.8 if is_private else 0.4 if is_public else 0.5
        return (funding_score * 0.6 + type_score * 0.4), False
    # stability
    funding_score = 1.0 if is_late else 0.3 if is_early else 0.5
    type_score = 1.0 if is_public else 0.4 if is_private else 0.5
    return (funding_score * 0.6 + type_score * 0.4), False


def _sig_industry_alignment(
    company: Dict, user_profile: Dict,
) -> Tuple[float, bool]:
    """Score how well the company's industry matches the user's target industry."""
    target_raw = (user_profile.get("target_industry") or "").strip().lower()
    if not target_raw:
        return 0.5, True

    company_industry = (company.get("industry") or "").strip().lower()
    if not company_industry:
        return 0.5, True

    target_parts = [p.strip() for p in target_raw.split(",") if p.strip()]
    if not target_parts:
        return 0.5, True

    best_score = 0.2

    for target in target_parts:
        # Exact or bidirectional substring match on primary industry
        if target == company_industry or target in company_industry or company_industry in target:
            return 1.0, False

        # Ontology synonym expansion
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            target_syns = {s.strip().lower() for s in cache.get_synonyms_for_term(target, "industry")}
            if company_industry in target_syns:
                return 0.9, False
            company_syns = {s.strip().lower() for s in cache.get_synonyms_for_term(company_industry, "industry")}
            if target_syns & company_syns:
                best_score = max(best_score, 0.8)
                continue
        except Exception:  # noqa: BLE001
            pass

        # Category fallback
        company_cats = company.get("categories") or []
        if isinstance(company_cats, (list, tuple)):
            for cat in company_cats:
                cat_lower = str(cat).strip().lower()
                if target in cat_lower or cat_lower in target:
                    best_score = max(best_score, 0.7)
                    break

    return best_score, False


def _sig_location_proximity(
    company: Dict, user_profile: Dict,
) -> Tuple[float, bool]:
    """Score how well the company's location matches the user's target location."""
    user_loc = (user_profile.get("target_location") or "").strip().lower()
    if not user_loc:
        return 0.5, True
    if _is_non_geographic_location(user_loc):
        return 0.5, True

    # Handle comma-separated multi-location preferences (e.g. "Netherlands, Belgium")
    user_locs = [p.strip() for p in user_loc.split(",") if p.strip()]

    # Try structured location_data first (city/country pairs)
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

    # Fall back to free-text location field
    company_loc = (company.get("location") or "").strip().lower()
    if not company_loc:
        return 0.5, True

    for ul in user_locs:
        if ul in company_loc or company_loc in ul:
            return 1.0, False

    # Different location entirely
    return 0.2, False


def compute_unified_score(
    company: Dict[str, Any],
    best_job: Optional[Dict[str, Any]],
    user_profile: Dict[str, Any],
    hiring_signals: Optional[Dict[str, Any]] = None,  # kept for backward compat, unused
    profession_key: Optional[str] = None,
    user_preferences: Optional[List[Dict]] = None,
    assessments: Optional[Dict[str, Any]] = None,
    skills_from_different_role: bool = False,
    role_synonyms: Optional[List[str]] = None,
    lmr_favored_industries: Optional[List[str]] = None,
    persona_favored_categories: Optional[List[str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Unified composite score (0-100) for any company tier.

    Replaces compute_apply_now_composite_score (Tier A/B) and the legacy
    scorer (Tier C) with one function. Uses best-job-per-company approach.
    """
    # Deal-breaker hard exit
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
    ia, ia_n = _sig_industry_alignment(company, user_profile)
    lp, lp_n = _sig_location_proximity(company, user_profile)
    ct, ct_n = _sig_company_type(company, user_profile)
    cp, cp_n = _sig_career_priority(company, user_profile)

    skill_score = sk if not sk_n else 0.5
    salary_score = sal if not sal_n else 0.5
    role_score = sr if not sr_n else 0.5
    industry_score = ia if not ia_n else 0.5
    location_score = lp if not lp_n else 0.5
    company_type_score = ct if not ct_n else 0.5
    career_score = cp if not cp_n else 0.5

    raw = (
        skill_score * _UNIFIED_WEIGHTS["skill_overlap"]
        + salary_score * _UNIFIED_WEIGHTS["salary_match"]
        + role_score * _UNIFIED_WEIGHTS["seniority_role"]
        + industry_score * _UNIFIED_WEIGHTS["industry_alignment"]
        + location_score * _UNIFIED_WEIGHTS["location_proximity"]
        + company_type_score * _UNIFIED_WEIGHTS["company_type"]
        + career_score * _UNIFIED_WEIGHTS["career_priority"]
    )

    # LMR boost: small additive nudge when this company's industry is
    # in the user's labor-market-relevant favorites (passed in by
    # rank_and_filter only when the user didn't pin an industry).
    # Match is case-insensitive substring either direction so
    # "Software Development" and "Software" overlap.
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

    # Audit fix #2 — assessment-strength boost from the 5 dimensions
    # not consumed by _sig_seniority_role. Proportional to the average
    # of non-null values; zero when no assessments. Applied after LMR
    # so both can land on the same row.
    assessment_boost_applied = _compute_assessment_strength_boost(assessments)
    if assessment_boost_applied:
        raw = min(1.0, raw + assessment_boost_applied)

    # Audit fix #5 — persona category boost: companies whose PL
    # categories array overlaps with the persona's recommended_categories
    # get a small nudge. Categories are exact-match (lowercased) since
    # they come from a fixed PL taxonomy, not free text.
    persona_category_boost_applied = 0.0
    if persona_favored_categories:
        company_cats_raw = company.get("categories") or []
        if isinstance(company_cats_raw, (list, tuple)) and company_cats_raw:
            company_cats_norm = {
                str(c).strip().lower()
                for c in company_cats_raw
                if c
            }
            favored_norm = {
                str(c).strip().lower()
                for c in persona_favored_categories
                if c
            }
            if company_cats_norm & favored_norm:
                persona_category_boost_applied = PERSONA_CATEGORY_BOOST
                raw = min(1.0, raw + persona_category_boost_applied)

    final = max(0, min(100, int(round(raw * 100))))

    # User preference exclusions (CI-2: explicit industry/company_type exclusions)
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
        "career_priority":      career_score,
        "lmr_boost":            lmr_boost_applied,
        "assessment_boost":     round(assessment_boost_applied, 4),
        "persona_category_boost": round(persona_category_boost_applied, 4),
        "null_signals":         sum(1 for n in (sk_n, sal_n, sr_n, ia_n, lp_n, ct_n, cp_n) if n),
        "raw_weighted_01":      round(raw, 4),
        "deal_breaker":         False,
        "preference_penalty":   preference_penalty,
    }


# ── main entry point ──────────────────────────────────────────────


async def rank_and_filter(
    ctx: NormalizedContext,
    companies: List[Dict],
    limit: int = 10,
    user_preferences: Optional[List[Dict]] = None,
) -> RankedResult:
    """
    Layer 3: Score, filter, and tier companies using NormalizedContext.

    Returns RankedResult with scored/filtered/tiered company dicts
    matching the TieredCompany shape.
    """
    # Lazy imports to avoid circular dependency (tiering → search → ranker → tiering)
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

    # Build adapter dicts from NormalizedContext
    search_context = _build_search_context(ctx)
    user_profile = _build_user_profile(ctx)
    user_for_filtering = _build_user_for_filtering(ctx)
    profession_key = ctx.normalized_keys.get("target_role")
    role_synonyms: List[str] = []
    if profession_key:
        from services.search.industry_expansion import expand_for_search
        role_synonyms = list(expand_for_search(str(profession_key), "profession"))

    # When user explicitly searches a different role than their profile
    # (e.g. searching "Product Manager" but profile skills are Python/React),
    # treat skill overlap as neutral instead of penalizing the mismatch.
    _skills_from_different_role = (
        ctx.role.source == FieldSource.EXPLICIT
        and ctx.skills.source == FieldSource.PROFILE
    )

    target_role = search_context.get("target_role")
    user_skills = search_context.get("skills") or []
    if isinstance(user_skills, str):
        user_skills = [user_skills]

    # ================================================================
    # STEP 0: Fetch open jobs + pre-filter
    # ================================================================
    supabase_client, client_error = await get_supabase_client()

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

    jobs_by_company: Dict[str, List[Dict]] = {}
    cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.max_job_age_days)).isoformat()

    if supabase_client and verified_companies:
        company_ids = [
            str(c.get("id") or c.get("company_id"))
            for c in verified_companies
            if c.get("id") or c.get("company_id")
        ]
        _JOB_SELECT = (
            "id, company_id, title, description, seniority, location, location_data, status, "
            "posted_at, last_seen_at, first_seen_at, language, salary_min, salary_max, "
            "salary_min_usd, salary_max_usd, salary_time_unit, employment_type, "
            "categories, tags, extracted_skills, onet_code, onet_family, "
            "onet_occupation, source_url"
        )
        try:
            # Batch job fetch: PostgREST caps at 1000 rows per request.
            # With ~20 jobs per company, batches of 50 stay under the 1000 limit.
            _BATCH = 50
            for i in range(0, len(company_ids), _BATCH):
                chunk = company_ids[i : i + _BATCH]
                result = await supabase_client.table("jobs").select(
                    _JOB_SELECT
                ).in_("company_id", chunk).eq(
                    "status", "open"
                ).gte(
                    "last_seen_at", cutoff
                ).limit(1000).execute()

                for job in (result.data or []):
                    cid = str(job.get("company_id", ""))
                    if cid not in jobs_by_company:
                        jobs_by_company[cid] = []
                    if len(jobs_by_company[cid]) < TIERING_MAX_JOBS_PER_COMPANY:
                        jobs_by_company[cid].append(job)

            # Re-fetch for companies that got 0 jobs due to PostgREST row limits.
            # When a batch's total rows exceed 1000, some companies lose all jobs.
            _missing_job_ids = [cid for cid in company_ids if cid not in jobs_by_company]
            if _missing_job_ids:
                for cid in _missing_job_ids:
                    _r = await supabase_client.table("jobs").select(
                        _JOB_SELECT
                    ).eq("company_id", cid).eq(
                        "status", "open"
                    ).gte(
                        "last_seen_at", cutoff
                    ).limit(TIERING_MAX_JOBS_PER_COMPANY).execute()
                    if _r.data:
                        jobs_by_company[cid] = list(_r.data[:TIERING_MAX_JOBS_PER_COMPANY])
                logger.info("[%s] Re-fetched jobs for %d companies missing from batches", thread_id, len(_missing_job_ids))

            logger.info(
                "[%s] Fetched %d jobs for %d companies (batched %d chunks)",
                thread_id, sum(len(v) for v in jobs_by_company.values()),
                len(company_ids), (len(company_ids) + _BATCH - 1) // _BATCH,
            )
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            logger.warning("[%s] Job fetch failed: %s", thread_id, e)

    # Enrich jobs with company_size for deal-breaker filtering
    company_by_id = {
        str(c.get("id") or c.get("company_id")): c
        for c in verified_companies
        if c.get("id") or c.get("company_id")
    }
    for cid, company_jobs in jobs_by_company.items():
        company = company_by_id.get(cid) or {}
        emp_min = company.get("employees_min") or 0
        size_cat = "enterprise" if emp_min > 1000 else "mid_market" if emp_min > 200 else "startup" if emp_min > 0 else None
        for job in company_jobs:
            if size_cat and "company_size" not in job:
                job["company_size"] = size_cat

    # FactFilterService per company
    filter_service = FactFilterService()
    total_removed = 0
    for company_id in list(jobs_by_company.keys()):
        company_jobs = jobs_by_company[company_id]
        filter_result = filter_service.filter(company_jobs, user_for_filtering)
        jobs_by_company[company_id] = filter_result["kept_jobs"]
        total_removed += filter_result["stats"]["removed"]

    if total_removed > 0:
        logger.info("[%s] FactFilter removed %d jobs", thread_id, total_removed)

    # EXPLICIT hard filters on remaining jobs
    career_level = search_context.get("career_level")
    explicit_fields = ctx.explicit_fields

    if explicit_fields:
        for cid in list(jobs_by_company.keys()):
            filtered = []
            for job in jobs_by_company[cid]:
                exclude = False

                if "career_level" in explicit_fields and career_level:
                    job_level = job.get("seniority")
                    if job_level and career_level:
                        from services.tiering.company_tiering_service import _is_level_compatible
                        if not _is_level_compatible(career_level, job_level):
                            exclude = True

                if not exclude and "target_role" in explicit_fields and target_role:
                    job_title = str(job.get("title", "")).lower()
                    target_role_lower = str(target_role).lower()
                    if target_role_lower not in job_title and not any(
                        word in job_title for word in target_role_lower.split() if len(word) > 3
                    ):
                        exclude = True

                if not exclude and "location" in explicit_fields and search_context.get("location"):
                    user_loc = search_context["location"]
                    if isinstance(user_loc, list):
                        user_locations = [str(l).strip().lower() for l in user_loc]
                    else:
                        user_locations = [str(user_loc).strip().lower()]

                    job_location = str(job.get("location", "")).lower()
                    if not job_location or job_location == "none":
                        pass  # keep job — company already location-filtered
                    else:
                        location_match = any(
                            ul in job_location or job_location in ul
                            for ul in user_locations
                        )
                        if not location_match:
                            exclude = True

                if not exclude:
                    filtered.append(job)
            jobs_by_company[cid] = filtered

    # Location filter — applies regardless of explicit_fields.
    # When user's profile (or explicit input) has a location, filter out jobs
    # in clearly different countries. Jobs with null/empty location are kept
    # since the company was already location-filtered at the retriever level.
    _user_location = search_context.get("location")
    if _user_location:
        if isinstance(_user_location, list):
            _user_locs = [str(l).strip().lower() for l in _user_location]
        else:
            _user_locs = [str(_user_location).strip().lower()]

        for cid in list(jobs_by_company.keys()):
            filtered = []
            for job in jobs_by_company[cid]:
                job_location = str(job.get("location", "")).lower()
                if not job_location or job_location == "none":
                    filtered.append(job)  # keep — no location info
                elif any(ul in job_location or job_location in ul for ul in _user_locs):
                    filtered.append(job)  # keep — location matches
                # else: drop — location mismatch
            jobs_by_company[cid] = filtered

    # Drop companies where ALL jobs removed by EXPLICIT visa filter.
    # Language filter is now applied at SQL level in retriever.py (Part 1 migration).
    _visa_required = (
        bool(ctx.visa_sponsorship.value)
        and ctx.visa_sponsorship.source == FieldSource.EXPLICIT
    ) if ctx.visa_sponsorship else False

    if _visa_required:
        pre_filter_excluded: Set[str] = set()
        for _company in verified_companies:
            _cid = str(_company.get("id") or _company.get("company_id"))
            _remaining = jobs_by_company.get(_cid, [])
            if _remaining and all(j.get("visa_sponsorship") is False for j in _remaining):
                pre_filter_excluded.add(_cid)
        if pre_filter_excluded:
            logger.info("[%s] Hard excluded %d companies (visa)", thread_id, len(pre_filter_excluded))
            verified_companies = [
                c for c in verified_companies
                if str(c.get("id") or c.get("company_id")) not in pre_filter_excluded
            ]

    # ================================================================
    # STEP 1: Classify jobs
    # ================================================================
    target_industry = search_context.get("target_industry")

    # Only EXPLICIT role/skills count as "criteria" for determining
    # is_industry_focused.  When the user asks for an industry without
    # explicitly mentioning a role (role may exist from profile fallback),
    # treat the query as industry-focused: skip the apply-now gate so
    # companies survive even with 0 matching jobs (as Tier C).
    # Jobs are STILL classified individually against the user's profile.
    _ef = ctx.explicit_fields or set()
    has_explicit_role_criteria = (
        ("target_role" in _ef and bool(target_role))
        or ("career_level" in _ef and bool(career_level))
        or ("skills" in _ef and bool(user_skills))
    )
    is_industry_focused = bool(target_industry) and not has_explicit_role_criteria
    _skip_apply_now_gate = is_industry_focused

    tiered_results: List[Dict] = []

    for company in verified_companies:
        cid = str(company.get("id") or company.get("company_id"))
        company_jobs = jobs_by_company.get(cid, [])

        if not company_jobs:
            tiered = _build_company_result(
                company, tier="C", has_matching_jobs=False, matching_jobs=None,
                has_open_jobs=False, source="db", origin=ctx.mode,
                tier_reason="No active job listings found",
                jobs_by_class={"A": [], "B": []},
            )
            tiered_results.append(tiered)
            continue

        # Always classify jobs individually against user's profile.
        # is_industry_focused only affects the company-level gate
        # (_skip_apply_now_gate), NOT job classification.
        role_match_jobs = []
        skills_match_jobs = []
        for job in company_jobs:
            match_class, match_reason = classify_job(
                job=job, target_role=target_role,
                user_skills=user_skills, thread_id=thread_id,
            )
            job["_match_class"] = match_class.value
            job["_match_reason"] = match_reason
            job["relevance_reason"] = match_reason if match_reason else "Active role at this company"
            if match_class == MatchClass.ROLE:
                role_match_jobs.append(job)
            elif match_class == MatchClass.SKILLS:
                skills_match_jobs.append(job)
        jobs_by_class = {"A": role_match_jobs, "B": skills_match_jobs}

        # ================================================================
        # STEP 5: Derive tier labels
        # ================================================================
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
            if target_industry:
                tier_reason = f"Hiring in {target_industry}"
            else:
                company_industry = (company.get("industry") or "").strip()
                tier_reason = f"Hiring in {company_industry}" if company_industry else "Actively hiring"

        tiered = _build_company_result(
            company, tier=tier, has_matching_jobs=has_matching,
            matching_jobs=matching_jobs, has_open_jobs=True,
            source="db", origin=ctx.mode, tier_reason=tier_reason,
            jobs_by_class=jobs_by_class,
        )
        tiered["_total_open_jobs"] = len(company_jobs)
        tiered["open_job_count"] = len(company_jobs)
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
    # STEP 2: Score with unified scorer (best-job-per-company)
    # ================================================================
    user_skill_terms: Set[str] = {str(s).strip().lower() for s in user_skills if s}

    # Fetch user assessments once (async, single row lookup)
    _user_assessments: Optional[Dict] = None
    _uid = user_profile.get("user_id") or ""
    if _uid and supabase_client:
        try:
            from utils.db_auth import get_user_assessments as _get_assessments
            _user_assessments = await _get_assessments(_uid)
        except Exception as _ae:  # noqa: BLE001 — assessments are optional context; missing data must not block ranking
            logger.debug("[%s] Assessments fetch failed: %s", thread_id, _ae)

    # Resolve LMR-favored industries for this request. Only applied when
    # the user did NOT pin an industry (mirrors the gate at
    # normalizer.py:485 — explicit industry intent always wins). Empty
    # list disables the boost in compute_unified_score.
    lmr_favored: List[str] = []
    if not ctx.industry.is_set:
        _profile_lmr = user_profile.get("cached_lmr_industries") or []
        if isinstance(_profile_lmr, list):
            lmr_favored = [str(t) for t in _profile_lmr if isinstance(t, str) and t.strip()]
        if lmr_favored:
            logger.info(
                "[%s] LMR boost active for %d industries: %s",
                thread_id, len(lmr_favored), lmr_favored[:5],
            )

    # Audit fix #5 — persona category boost: read recommended_categories
    # from labor_market_research and pass through. Same gate as LMR
    # (don't apply when user pinned an industry — explicit intent wins).
    persona_favored: List[str] = []
    if not ctx.industry.is_set:
        persona_favored = _extract_persona_categories(user_profile)
        if persona_favored:
            logger.info(
                "[%s] Persona category boost active for %d categories: %s",
                thread_id, len(persona_favored), persona_favored[:5],
            )

    for company in tiered_results:
        _cid = str(company.get("company_id") or company.get("id") or "")
        best_job = _select_best_job(company.get("jobs_by_class") or {}, user_skill_terms)
        score, breakdown = compute_unified_score(
            company=company,
            best_job=best_job,
            user_profile=user_profile,
            profession_key=profession_key,
            user_preferences=user_preferences,
            assessments=_user_assessments,
            skills_from_different_role=_skills_from_different_role,
            role_synonyms=role_synonyms,
            lmr_favored_industries=lmr_favored or None,
            persona_favored_categories=persona_favored or None,
        )
        company["composite_score"] = score
        company["score_breakdown"] = breakdown

    if is_industry_focused:
        for company in tiered_results:
            if company.get("has_open_jobs"):
                total_jobs = company.get("_total_open_jobs", 0)
                volume_bonus = min(30, total_jobs * 0.5)
                company["composite_score"] = min(100, (company.get("composite_score") or 0) + int(volume_bonus))

    # Attach matched_skills and matched_job_titles for template match reasons
    user_skill_lower = {str(s).strip().lower() for s in user_skills if s}
    for company in tiered_results:
        # matched_skills: scan ALL jobs at the company (not just A/B)
        # so WHY YOU MATCH reflects the company's full tech stack overlap
        cid = str(company.get("company_id") or company.get("id") or "")
        all_company_jobs = jobs_by_company.get(cid, [])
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

    # HS-2: Assign intent grades (hiring signals no longer used for ranking
    # but intent_scorer can still derive grades from company metadata)
    try:
        from services.signals.intent_scorer import score_batch_intent
        score_batch_intent(tiered_results, {})
    except Exception as e:  # noqa: BLE001 — intent scoring is enrichment; failure must not block the ranked response
        logger.warning("[%s] Intent scoring failed, defaulting to F: %s", thread_id, e)

    # Generate template-based match reasons (zero-latency, no LLM)
    from services.search.match_reasons import generate_match_reasons
    for company in tiered_results:
        company["match_reasons"] = generate_match_reasons(company, ctx)

    # Shim: downstream consumers expect relevance_score (0-1 float)
    for c in tiered_results:
        c["relevance_score"] = (c.get("composite_score") or 0) / 100.0

    # TEMP: Log top 5 companies by composite score for debugging
    _sorted_for_log = sorted(tiered_results, key=lambda c: c.get("composite_score") or 0, reverse=True)
    for _c in _sorted_for_log[:5]:
        _bd = _c.get("score_breakdown") or {}
        logger.info(
            "[%s] SCORE: %s = %d (skill=%.2f sal=%.2f role=%.2f ind=%.2f loc=%.2f ctype=%.2f career=%.2f | nulls=%d raw=%.4f)",
            thread_id, _c.get("name", "?"), _c.get("composite_score", 0),
            _bd.get("skill_overlap", 0), _bd.get("salary_match", 0),
            _bd.get("seniority_role", 0), _bd.get("industry_alignment", 0),
            _bd.get("location_proximity", 0), _bd.get("company_type", 0),
            _bd.get("career_priority", 0),
            _bd.get("null_signals", 0), _bd.get("raw_weighted_01", 0),
        )

    # Apply quality floor — lower threshold for industry-focused queries
    # where companies can't score high without role/skills signals.
    _quality_floor = 25 if is_industry_focused else MIN_SCORE_THRESHOLD
    if _quality_floor > 0:
        _pre_threshold = len(tiered_results)
        tiered_results = [c for c in tiered_results if (c.get("composite_score") or 0) >= _quality_floor]
        if _pre_threshold != len(tiered_results):
            logger.info("[%s] Quality floor (%d): %d → %d", thread_id, _quality_floor, _pre_threshold, len(tiered_results))

    # ================================================================
    # STEP 4: Filter by mode thresholds + agent action assignment
    # ================================================================
    mcfg = MODE_FILTER_CONFIG.get(ctx.mode, MODE_FILTER_DEFAULT)
    composite_floor = mcfg["composite_floor"]
    skip_ignore_filter = mcfg["skip_ignore_filter"]

    # Apply has_matching_jobs gate
    _pre_apply_now = len(tiered_results)
    tier_c_fallback_used = False

    _MIN_RESULTS = 3  # Minimum companies before Tier C backfill kicks in
    _BACKFILL_TARGET = 5  # How many total companies to aim for after backfill

    if _skip_apply_now_gate:
        # Industry-focused or profile-sourced role: skip gate — all companies survive.
        # Companies with matching jobs score higher naturally via composite.
        logger.info("[%s] Skipping has_matching_jobs gate (%d companies, industry_focused=%s)", thread_id, _pre_apply_now, is_industry_focused)
    else:
        # Role-focused: only companies with >=1 matching job pass
        tier_c_companies = [c for c in tiered_results if not c.get("has_matching_jobs")]
        tiered_results = [c for c in tiered_results if c.get("has_matching_jobs")]
        if _pre_apply_now != len(tiered_results):
            logger.info("[%s] Apply Now filter: %d/%d", thread_id, len(tiered_results), _pre_apply_now)

        # Tier C backfill: when gate leaves fewer than _MIN_RESULTS companies
        if len(tiered_results) < _MIN_RESULTS and tier_c_companies:
            viable_fallback = [c for c in tier_c_companies if c.get("has_open_jobs")]
            if viable_fallback:
                viable_fallback.sort(key=lambda c: c.get("composite_score") or 0, reverse=True)
                needed = _BACKFILL_TARGET - len(tiered_results)
                backfill = viable_fallback[:needed]
                tier_c_fallback_used = True
                for c in backfill:
                    c["tier_c_fallback"] = True
                    c["has_matching_jobs"] = False
                tiered_results.extend(backfill)
                logger.info("[%s] Tier C backfill: added %d companies (had %d, target %d)", thread_id, len(backfill), _pre_apply_now - len(tier_c_companies), _BACKFILL_TARGET)

    # Composite floor
    _pre_floor = len(tiered_results)
    tiered_results = [
        c for c in tiered_results if _as_int(c.get("composite_score"), 0) >= composite_floor
    ]
    if _pre_floor != len(tiered_results):
        logger.info("[%s] Composite floor [%s] (>=%d): %d/%d", thread_id, ctx.mode, composite_floor, len(tiered_results), _pre_floor)

    # Agent action assignment
    threshold_auto = mcfg["threshold_auto"]
    threshold_show = mcfg["threshold_show"]
    threshold_watch = mcfg["threshold_watch"]
    threshold_auto = max(threshold_auto, threshold_show)
    threshold_show = max(threshold_show, threshold_watch)

    action_counts = {"auto_draft": 0, "recommend": 0, "watchlist": 0, "ignore": 0}
    filtered_companies: List[Dict] = []
    for company in tiered_results:
        tier_default = TIER_DEFAULT_SCORES.get(str(company.get("tier", "C")), 40)
        composite_score = _as_int(company.get("composite_score"), tier_default)
        company["composite_score"] = composite_score
        if composite_score >= threshold_auto:
            action = "auto_draft"
        elif composite_score >= threshold_show:
            action = "recommend"
        elif composite_score >= threshold_watch:
            action = "watchlist"
        else:
            action = "ignore"
        company["agent_action"] = action
        action_counts[action] += 1
        if action != "ignore" or skip_ignore_filter:
            filtered_companies.append(company)
    tiered_results = filtered_companies

    # ================================================================
    # STEP 6: Sort + cap + finalize
    # ================================================================
    for c in tiered_results:
        c["origin"] = ctx.mode
        if not c.get("source"):
            c["source"] = "db" if c.get("id") or c.get("company_id") else "llm"
        if not c.get("company_id") and c.get("id"):
            c["company_id"] = c["id"]

    tier_order = {"A": 0, "B": 1, "C": 2}
    tiered_results.sort(key=lambda c: (
        tier_order.get(c.get("tier", "C"), 2),
        -(c.get("role_match_job_count") or c.get("matching_job_count") or 0),
        -(c.get("composite_score") or 0),
    ))
    # Return ALL companies above threshold; client handles pagination.
    # `limit` is kept as parameter for backward compat but no longer caps output.
    final = tiered_results

    elapsed = time.time() - start
    logger.info("[%s] rank_and_filter: %d companies in %.2fs", thread_id, len(final), elapsed)

    # Audit H2: aggregate the per-card `null_signals` into a single
    # `signal_coverage` block that the frontend can use to render a
    # "limited match data" indicator when too many companies lack signal
    # data (e.g. fresh DB ingest before enrichment has caught up).
    # `null_signals` ranges 0..5 (five signal dimensions: skills, salary,
    # seniority/role, company-type, career-priority); coverage = the
    # fraction of dimensions WITH data, averaged across the result set.
    total_dims = 7
    null_counts = [
        int((c.get("score_breakdown") or {}).get("null_signals") or 0)
        for c in final
    ]
    if null_counts:
        avg_nulls = sum(null_counts) / len(null_counts)
        max_nulls = max(null_counts)
        # Companies with >= half their signals missing — useful for a UI
        # banner like "results based on partial data".
        low_coverage = sum(1 for n in null_counts if n >= 3)
        coverage = max(0.0, 1.0 - (avg_nulls / total_dims))
    else:
        avg_nulls = 0.0
        max_nulls = 0
        low_coverage = 0
        coverage = 1.0

    return RankedResult(
        companies=final,
        metadata={
            "mode": ctx.mode,
            "action_counts": action_counts,
            "thresholds": {
                "auto_draft": threshold_auto,
                "recommend": threshold_show,
                "watchlist": threshold_watch,
                "composite_floor": composite_floor,
            },
            "timing": elapsed,
            "total_before_limit": len(tiered_results),
            "tier_c_fallback": tier_c_fallback_used,
            "signal_coverage": {
                # 0.0 = no signals on any card; 1.0 = full coverage everywhere.
                "coverage": round(coverage, 3),
                "avg_null_signals": round(avg_nulls, 2),
                "max_null_signals": max_nulls,
                "low_coverage_count": low_coverage,
                "total_dimensions": total_dims,
            },
        },
    )


# ── company result builder ────────────────────────────────────────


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
    }
    if match_quality is not None:
        result["match_quality"] = match_quality

    # Preserve id for downstream use
    if company.get("id"):
        result["id"] = company["id"]

    return result
