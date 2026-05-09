"""
Apply Now composite ranking (0-100).

4 weighted components (each in [0, 1], NULL inputs default to 0.5 neutral):
  role_match 0.40, skills_overlap 0.25, location_match 0.20, freshness 0.15

All 4 components almost always have real data — no null-forcing rule needed.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from services.search.ontology_translator import (
    translate_profession_to_onet,
    translate_profession_to_pl_categories,
)
from services.search.job_matching_service import _match_role_with_ontology

from config.search_config import (
    WEIGHT_ROLE,
    WEIGHT_SKILLS,
    WEIGHT_SENIORITY,
    WEIGHT_SALARY,
    WEIGHT_LOCATION,
    WEIGHT_LANGUAGE,
    WEIGHT_FRESHNESS,
    WEIGHT_COMPANY_TYPE,
    SALARY_FULL_MATCH_SCORE,
    SALARY_PARTIAL_MATCH_SCORE,
    SALARY_BELOW_SCORE,
    SALARY_MISSING_SCORE,
    COMPANY_TYPE_EXACT_SCORE,
    COMPANY_TYPE_RELATED_SCORE,
    COMPANY_TYPE_MISMATCH_SCORE,
    SKILLS_BAND_FULL,
    SKILLS_BAND_HIGH,
    SKILLS_BAND_MID,
    SKILLS_SCORE_FULL,
    SKILLS_SCORE_HIGH,
    SKILLS_SCORE_MID,
    SKILLS_SCORE_ZERO,
    FRESHNESS_RECENT_DAYS,
    FRESHNESS_MODERATE_DAYS,
    FRESHNESS_SCORE_RECENT,
    FRESHNESS_SCORE_MODERATE,
    FRESHNESS_SCORE_OLD,
    SENIORITY_MISALIGNMENT_PENALTY,
    LOCATION_CONTINENT_MATCH_SCORE,
    STARTUP_MAX_EMPLOYEES,
    ENTERPRISE_MIN_EMPLOYEES,
    ROLE_MATCH_ONET_EXACT,
    ROLE_MATCH_ONET_FAMILY,
    ROLE_MATCH_CATEGORY,
    ROLE_MATCH_TITLE,
    ROLE_MATCH_SKILLS_BOOST,
)

logger = logging.getLogger(__name__)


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

def _norm_tokens(s: str) -> Set[str]:
    return {t for t in str(s).lower().replace(",", " ").split() if len(t) > 1}


def _onet_family(code: Optional[str]) -> str:
    if not code:
        return ""
    return str(code).strip().split(".")[0].strip()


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
            best = max(best, ROLE_MATCH_ONET_EXACT)
        elif jf and (jf == p or jf.startswith(p) or p.startswith(jf)):
            best = max(best, ROLE_MATCH_ONET_FAMILY)

    job_cats = {str(c).strip().lower() for c in (job.get("categories") or []) if c}
    user_cats = set(translate_profession_to_pl_categories(profession_key)) if profession_key else set()
    if job_cats & user_cats:
        best = max(best, ROLE_MATCH_CATEGORY)

    if target_role and job.get("title"):
        if _match_role_with_ontology(target_role, str(job.get("title")), "composite"):
            best = max(best, ROLE_MATCH_TITLE)

    # SC-1: prefer extracted_skills (real skills from description) over tags (PL keywords)
    tag_terms = {str(t).strip().lower() for t in (job.get("extracted_skills") or job.get("tags") or []) if t}
    if user_skill_terms and tag_terms and user_skill_terms.intersection(tag_terms):
        best = min(1.0, best + ROLE_MATCH_SKILLS_BOOST)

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
    all_jobs: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[float, bool]:
    if not matching_jobs:
        return 0.5, True
    if not profession_key and not target_role and not user_skill_terms:
        return 0.5, True
    scores = [
        _role_match_component_for_job(j, profession_key, target_role, user_skill_terms)
        for j in matching_jobs
    ]
    best = max(scores)
    seniority_jobs = all_jobs if all_jobs is not None else matching_jobs
    if career_level and _is_seniority_misaligned(seniority_jobs, career_level):
        best *= SENIORITY_MISALIGNMENT_PENALTY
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
            return LOCATION_CONTINENT_MATCH_SCORE, False

    if blob.strip():
        return 0.2, False
    return 0.5, True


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
            if age <= timedelta(days=FRESHNESS_RECENT_DAYS):
                best = max(best, FRESHNESS_SCORE_RECENT)
            elif age <= timedelta(days=FRESHNESS_MODERATE_DAYS):
                best = max(best, FRESHNESS_SCORE_MODERATE)
            else:
                best = max(best, FRESHNESS_SCORE_OLD)
        except (ValueError, TypeError):
            continue
    if not any_ts:
        return 0.5, True
    if best < 0:
        return 0.5, True
    return best, False


# ── Company fit (absorbs size + assessment + credibility) ───────────

# ── Skills overlap ─────────────────────────────────────────────────

def _skills_overlap_component(
    matching_jobs: List[Dict[str, Any]],
    user_skill_terms: Set[str],
) -> Tuple[float, bool, Set[str]]:
    """User skills ∩ job extracted_skills (falls back to tags).

    Returns (0.5, True, set()) when no skill data exists on any job — treated as
    neutral rather than penalising companies that simply haven't been enriched.
    Third return value = union of matched skill names across all jobs.
    """
    if not matching_jobs or not user_skill_terms:
        return 0.5, True, set()
    best = 0
    any_data = False
    all_matched: Set[str] = set()
    for job in matching_jobs:
        skills = {
            str(s).strip().lower()
            for s in (job.get("extracted_skills") or job.get("tags") or [])
            if s
        }
        if skills:
            any_data = True
            overlap = user_skill_terms & skills
            all_matched |= overlap
            best = max(best, len(overlap))
    if not any_data:
        return 0.5, True, set()
    if best >= SKILLS_BAND_FULL:
        return SKILLS_SCORE_FULL, False, all_matched
    if best >= SKILLS_BAND_HIGH:
        return SKILLS_SCORE_HIGH, False, all_matched
    if best >= SKILLS_BAND_MID:
        return SKILLS_SCORE_MID, False, all_matched
    return SKILLS_SCORE_ZERO, False, all_matched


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
                    if int(employees_max) < STARTUP_MAX_EMPLOYEES:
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
                    if int(employees_min) > ENTERPRISE_MIN_EMPLOYEES:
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


# ── Phase 1 new components ──────────────────────────────────────────

def _salary_match_component(
    matching_jobs: List[Dict[str, Any]],
    target_salary: Optional[int],
) -> Tuple[float, bool]:
    """Score how well job salary range matches user's target salary.

    is_null=True when target_salary is None OR no jobs have salary data — neutral, not penalised.
    """
    if not target_salary or not matching_jobs:
        return SALARY_MISSING_SCORE, True

    best = -1.0
    any_data = False
    for job in matching_jobs:
        s_min = job.get("salary_min") or job.get("salary_min_usd")
        s_max = job.get("salary_max") or job.get("salary_max_usd")
        if s_min is None and s_max is None:
            continue
        any_data = True
        try:
            s_min = int(s_min) if s_min is not None else 0
            s_max = int(s_max) if s_max is not None else s_min
        except (TypeError, ValueError):
            continue
        if s_max >= target_salary:
            best = max(best, SALARY_FULL_MATCH_SCORE)
        elif s_min <= target_salary <= s_max:
            best = max(best, SALARY_PARTIAL_MATCH_SCORE)
        else:
            best = max(best, SALARY_BELOW_SCORE)

    if not any_data:
        return SALARY_MISSING_SCORE, True
    if best < 0:
        return SALARY_MISSING_SCORE, True
    return best, False


def _seniority_match_component(
    matching_jobs: List[Dict[str, Any]],
    career_level: Optional[str],
) -> Tuple[float, bool]:
    """Positive seniority match score — complements the existing penalty in _role_match_component.

    Returns 1.0 when all jobs match seniority, 0.6 when mixed, 0.1 when fully misaligned.
    is_null=True when career_level is missing OR no jobs have seniority data.
    """
    if not career_level or not matching_jobs:
        return 0.5, True

    level_key = str(career_level).strip().lower().replace("_", " ").replace("-", " ")
    compatible: Optional[Set[str]] = None
    for key, seniorities in _LEVEL_TO_SENIORITY.items():
        if key in level_key or level_key in key:
            compatible = seniorities
            break
    if compatible is None:
        return 0.5, True

    total = 0
    matched = 0
    for job in matching_jobs:
        job_seniority = str(job.get("seniority") or "").strip().lower()
        if not job_seniority:
            continue
        total += 1
        if job_seniority in compatible:
            matched += 1

    if total == 0:
        return 0.5, True

    ratio = matched / total
    if ratio >= 0.8:
        return 1.0, False
    if ratio >= 0.4:
        return 0.6, False
    return 0.1, False


_COMPANY_TYPE_FAMILIES: Dict[str, Set[str]] = {
    "startup": {"startup", "private", "venture_backed", "seed", "series_a", "series_b"},
    "scaleup": {"startup", "private", "series_b", "series_c", "growth"},
    "enterprise": {"public", "corporate", "enterprise", "large"},
    "public": {"public", "enterprise", "listed"},
    "nonprofit": {"nonprofit", "ngo", "foundation", "charity"},
    "consulting": {"consulting", "agency", "professional_services"},
}


def _company_type_match_component(
    company: Dict[str, Any],
    target_company_type: Optional[str],
) -> Tuple[float, bool]:
    """Score how well company type matches user preference.

    is_null=True when target_company_type is None — neutral.
    """
    if not target_company_type:
        return 0.5, True

    company_type = str(company.get("company_type") or "").strip().lower()
    if not company_type:
        return 0.5, True

    target = target_company_type.strip().lower()

    if target == company_type or target in company_type or company_type in target:
        return COMPANY_TYPE_EXACT_SCORE, False

    family = _COMPANY_TYPE_FAMILIES.get(target)
    if family and company_type in family:
        return COMPANY_TYPE_RELATED_SCORE, False

    return COMPANY_TYPE_MISMATCH_SCORE, False


def _language_match_component(
    matching_jobs: List[Dict[str, Any]],
    working_language_pref: Optional[str],
) -> Tuple[float, bool]:
    """Soft scoring boost when job language matches user's working language preference.

    Language is already a hard filter (FactFilterService). This adds a soft signal
    that rewards jobs explicitly matching user's language.
    is_null=True when pref is missing OR jobs have no language data.
    """
    if not working_language_pref or not matching_jobs:
        return 0.5, True

    pref = str(working_language_pref).strip().lower()
    any_data = False
    best = 0.0
    for job in matching_jobs:
        lang = str(job.get("language") or "").strip().lower()
        if not lang:
            continue
        any_data = True
        if pref in lang or lang in pref:
            best = max(best, 1.0)
        else:
            best = max(best, 0.2)

    if not any_data:
        return 0.5, True
    return best, False


# ── Main composite score ────────────────────────────────────────────

def compute_apply_now_composite_score(
    company: Dict[str, Any],
    search_context: Dict[str, Any],
    user_profile: Dict[str, Any],
    market_view: Any,
    profession_key: Optional[str],
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """Compute weighted composite score (0-100) for tiered Apply Now company.

    Note: this scorer does NOT consume user assessments. The unified
    scorer in services/search/ranker.py:compute_unified_score is the
    one that reads overall_credibility / technical_depth /
    communication_clarity into its seniority_role signal. A vestigial
    `assessment_data` parameter used to live here — accepted but never
    read — and was removed when the dead get_user_assessments fetch in
    company_tiering_service was deleted.
    """
    if _deal_breaker_hit(company, user_profile.get("deal_breakers") or []):
        return 0, {"deal_breaker": True}

    jobs_by_class = company.get("jobs_by_class") or {}
    matching_jobs: List[Dict[str, Any]] = list(jobs_by_class.get("A", [])) + list(
        jobs_by_class.get("B", [])
    )
    all_jobs: List[Dict[str, Any]] = matching_jobs + list(jobs_by_class.get("C", []))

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

    # ── 8-component scoring ────────────────────────────────────────
    r_score, r_null = _role_match_component(
        matching_jobs, profession_key, target_role, user_skill_terms, career_level, all_jobs
    )
    sk_score, sk_null, matched_skill_set = _skills_overlap_component(matching_jobs, user_skill_terms)
    l_score, l_null = _location_match_component(
        company, matching_jobs, str(target_location), remote_preference
    )
    f_score, f_null = _freshness_component(matching_jobs)

    # Phase 1 — new signals
    target_salary_val = user_profile.get("target_salary")
    target_company_type_val = user_profile.get("target_company_type")
    working_language_pref_val = (
        user_profile.get("working_language_pref")
        or user_profile.get("working_language")
    )

    sal_score, sal_null = _salary_match_component(matching_jobs, target_salary_val)
    sen_score, sen_null = _seniority_match_component(matching_jobs, career_level)
    ct_score, ct_null = _company_type_match_component(company, target_company_type_val)
    lang_score, lang_null = _language_match_component(matching_jobs, working_language_pref_val)

    null_components = sum(1 for x in (r_null, sk_null, l_null, f_null, sal_null, sen_null, ct_null, lang_null) if x)

    components = {
        "role_match": r_score,
        "skills_overlap": sk_score,
        "location_match": l_score,
        "freshness": f_score,
        "seniority_match": sen_score,
        "salary_match": sal_score,
        "company_type_match": ct_score,
        "language_match": lang_score,
    }

    # Redistribute null component weights to non-null components proportionally.
    # Without redistribution, null components (scored 0.5) drag scores toward 50.
    _scored = [
        ("role",         WEIGHT_ROLE,         r_score,    r_null),
        ("skills",       WEIGHT_SKILLS,       sk_score,   sk_null),
        ("seniority",    WEIGHT_SENIORITY,    sen_score,  sen_null),
        ("salary",       WEIGHT_SALARY,       sal_score,  sal_null),
        ("location",     WEIGHT_LOCATION,     l_score,    l_null),
        ("language",     WEIGHT_LANGUAGE,     lang_score, lang_null),
        ("freshness",    WEIGHT_FRESHNESS,    f_score,    f_null),
        ("company_type", WEIGHT_COMPANY_TYPE, ct_score,   ct_null),
    ]
    active = [(name, w, s) for name, w, s, is_null in _scored if not is_null]

    if active:
        total_active_weight = sum(w for _, w, _ in active)
        raw = sum((w / total_active_weight) * s for _, w, s in active)
        weights_dict = {name: round(w / total_active_weight, 4) for name, w, _ in active}
    else:
        raw = 0.5  # all null → neutral
        weights_dict = {}

    final = max(0, min(100, int(round(raw * 100))))

    # CI-2: Apply preference-based adjustments (M0b Sprint)
    # If user has explicit exclusions or negative company reactions, set score to 0
    preference_penalty_applied = False
    preference_penalty_reason = None
    
    if not context:
        logger.debug("compute_apply_now_composite_score: context=None, preference penalty skipped")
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
        "matched_skills": sorted(matched_skill_set)[:6],
    }
    return final, breakdown
