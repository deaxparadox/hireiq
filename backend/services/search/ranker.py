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
    MAX_JOB_AGE_DAYS,
    MODE_FILTER_CONFIG,
    MODE_FILTER_DEFAULT,
    MIN_SCORE_THRESHOLD,
    TIER_DEFAULT_SCORES,
    TIERING_MAX_TOTAL_JOBS,
    TIERING_MAX_JOBS_PER_COMPANY,
)
from services.search.normalized_context import FieldSource, NormalizedContext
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
        "resume_skills": ctx.skills.value if ctx.skills else [],
        "target_location": ctx.location.value if ctx.location else None,
        "deal_breakers": ctx.deal_breakers.value if ctx.deal_breakers else [],
        "visa_sponsorship_required": ctx.visa_sponsorship.value if ctx.visa_sponsorship else None,
        "target_role": ctx.role.value if ctx.role else None,
        "target_industry": ctx.industry.value if ctx.industry else None,
        "working_language_pref": ctx.working_language.value if ctx.working_language else None,
        "remote_preference": ctx.work_env_type.value if ctx.work_env_type else None,
        # Phase 1 additions
        "target_salary": ctx.target_salary.value if ctx.target_salary else None,
        "target_company_type": ctx.company_type.value if ctx.company_type else None,
        "career_level": ctx.career_level.value if ctx.career_level else None,
    }


def _compute_composite_score_legacy(
    company: Dict[str, Any],
    search_context: Dict[str, Any],
    user_profile: Dict[str, Any],
) -> int:
    """Simplified legacy score for Tier C companies (no matching jobs)."""
    from datetime import datetime, timedelta, timezone

    tier_base = {"A": 80, "B": 60, "C": 40}.get(str(company.get("tier", "C")), 40)
    score = float(tier_base)

    raw_graph = company.get("graph_score")
    try:
        graph_value = float(raw_graph) if raw_graph is not None else 0.0
    except (TypeError, ValueError):
        graph_value = 0.0
    if graph_value > 0:
        score += max(0.0, min(10.0, graph_value * 10.0 if graph_value <= 1.0 else graph_value))

    user_skills = search_context.get("skills") or user_profile.get("resume_skills") or []
    user_skill_terms = {
        str(s).strip().lower() for s in user_skills if s is not None and str(s).strip()
    }
    if user_skill_terms:
        job_terms: Set[str] = set()
        jobs_by_class = company.get("jobs_by_class") or {}
        jobs = list(jobs_by_class.get("A", [])) + list(jobs_by_class.get("B", []))
        for job in jobs:
            for tag in (job.get("extracted_skills") or job.get("tags") or []):
                t = str(tag).strip().lower()
                if t:
                    job_terms.add(t)
        overlap = len(user_skill_terms.intersection(job_terms))
        if overlap > 0:
            score += min(10.0, overlap * 2.5)

    target_location = (
        search_context.get("location")
        or search_context.get("target_location")
        or user_profile.get("target_location")
        or ""
    )
    target_location_l = str(target_location).strip().lower()
    if isinstance(target_location_l, list):
        target_location_l = target_location_l[0] if target_location_l else ""
    if target_location_l:
        location_blobs: List[str] = []
        if company.get("location"):
            location_blobs.append(str(company.get("location")).lower())
        for loc in (company.get("location_data") or []):
            if isinstance(loc, dict):
                city = str(loc.get("city") or "").lower()
                country = str(loc.get("country") or "").lower()
                region = str(loc.get("region") or "").lower()
                location_blobs.append(" ".join([city, country, region]).strip())
        merged_location = " ".join(location_blobs)
        if "remote" in target_location_l and "remote" in merged_location:
            score += 7.0
        elif target_location_l in merged_location:
            score += 10.0
        else:
            target_country = target_location_l.split(",")[-1].strip() if "," in target_location_l else ""
            if target_country and target_country in merged_location:
                score += 5.0

    deal_breakers = user_profile.get("deal_breakers") or []
    if deal_breakers:
        company_blob = " ".join([
            str(company.get("name") or "").lower(),
            str(company.get("description") or "").lower(),
            str(company.get("location") or "").lower(),
            str(company.get("company_type") or "").lower(),
            str(company.get("funding_stage") or "").lower(),
        ])
        for breaker in deal_breakers:
            b = str(breaker).strip().lower()
            if b and b in company_blob:
                return 0

    return max(0, min(100, int(round(score))))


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
    from services.tiering.apply_now_composite_scoring import (
        compute_apply_now_composite_score,
    )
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

    target_role = search_context.get("target_role")
    user_skills = search_context.get("skills") or []
    if isinstance(user_skills, str):
        user_skills = [user_skills]

    # ================================================================
    # STEP 0: Fetch open jobs + pre-filter
    # ================================================================
    supabase_client, client_error = get_supabase_client()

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
    cutoff = (datetime.now(timezone.utc) - timedelta(days=MAX_JOB_AGE_DAYS)).isoformat()

    if supabase_client and verified_companies:
        company_ids = [
            str(c.get("id") or c.get("company_id"))
            for c in verified_companies
            if c.get("id") or c.get("company_id")
        ]
        try:
            result = supabase_client.table("jobs").select(
                "id, company_id, title, description, seniority, location, location_data, status, "
                "posted_at, last_seen_at, first_seen_at, language, salary_min, salary_max, "
                "salary_min_usd, salary_max_usd, salary_time_unit, employment_type, "
                "categories, tags, extracted_skills, onet_code, onet_family, "
                "onet_occupation, source_url"
            ).in_("company_id", company_ids).eq(
                "status", "open"
            ).gte(
                "last_seen_at", cutoff
            ).limit(TIERING_MAX_TOTAL_JOBS).execute()

            for job in (result.data or []):
                cid = str(job.get("company_id", ""))
                if cid not in jobs_by_company:
                    jobs_by_company[cid] = []
                if len(jobs_by_company[cid]) < TIERING_MAX_JOBS_PER_COMPANY:
                    jobs_by_company[cid].append(job)

            logger.info(
                "[%s] Fetched %d jobs for %d companies",
                thread_id, sum(len(v) for v in jobs_by_company.values()), len(company_ids),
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
    original_job_counts: Dict[str, int] = {}
    total_removed = 0
    for company_id in list(jobs_by_company.keys()):
        company_jobs = jobs_by_company[company_id]
        original_job_counts[company_id] = len(company_jobs)
        filter_result = filter_service.filter(company_jobs, user_for_filtering)
        jobs_by_company[company_id] = filter_result["kept_jobs"]
        total_removed += filter_result["stats"]["removed"]

    if total_removed > 0:
        logger.info("[%s] FactFilter removed %d jobs", thread_id, total_removed)

    # EXPLICIT hard filters on remaining jobs
    visa_required = (
        ctx.visa_sponsorship.value
        if ctx.visa_sponsorship and ctx.visa_sponsorship.source == FieldSource.EXPLICIT
        else None
    )
    career_level = search_context.get("career_level")
    explicit_fields = ctx.explicit_fields

    if explicit_fields:
        for cid in list(jobs_by_company.keys()):
            filtered = []
            for job in jobs_by_company[cid]:
                exclude = False

                if ("visa_support_required" in explicit_fields or "visa" in explicit_fields) and visa_required:
                    if job.get("visa_sponsorship") is False:
                        exclude = True

                if not exclude and "career_level" in explicit_fields and career_level:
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

    # Drop companies where ALL jobs removed (EXPLICIT visa filter)
    _visa_required = (
        bool(ctx.visa_sponsorship.value)
        and ctx.visa_sponsorship.source == FieldSource.EXPLICIT
    ) if ctx.visa_sponsorship else False
    _user_lang = (ctx.working_language.value or "").strip() if ctx.working_language and ctx.working_language.value else ""

    if _visa_required or _user_lang:
        pre_filter_excluded: Set[str] = set()
        for _company in verified_companies:
            _cid = str(_company.get("id") or _company.get("company_id"))
            _remaining = jobs_by_company.get(_cid, [])
            _orig = original_job_counts.get(_cid, 0)

            if _user_lang and _orig > 0 and len(_remaining) == 0:
                pre_filter_excluded.add(_cid)
                continue
            if _visa_required and _remaining:
                if all(j.get("visa_sponsorship") is False for j in _remaining):
                    pre_filter_excluded.add(_cid)
                    continue

        if pre_filter_excluded:
            logger.info("[%s] Hard excluded %d companies (language/visa)", thread_id, len(pre_filter_excluded))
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
    # STEP 2: Score with composite
    # ================================================================
    # Fetch market view + profession key for composite scoring
    story2_market_view = None
    story2_profession_key = profession_key
    target_role_for_market = target_role
    if target_role_for_market:
        try:
            from services.user.portfolio_service import portfolio_service
            from core.ontology_cache import get_ontology_cache
            from services.hiring_signals_service import get_hiring_signals_service

            cache = get_ontology_cache()
            _, role_meta = cache.normalize_term(target_role_for_market, "profession")
            pk = role_meta.get("key", target_role_for_market)
            if not pk:
                pk = str(target_role_for_market).lower().replace(" ", "_")
            story2_profession_key = pk
            story2_market_view = portfolio_service._build_market_view(
                target_role_for_market, pk, target_role_for_market,
                hs_service=get_hiring_signals_service(),
            )
        except (KeyError, TypeError, ValueError, ImportError, AttributeError) as e:
            logger.debug("[%s] Market view unavailable: %s", thread_id, e)

    scoring_context = {"user_preferences": user_preferences or []}

    for company in tiered_results:
        if company.get("tier") in ("A", "B") and company.get("has_matching_jobs"):
            score, breakdown = compute_apply_now_composite_score(
                company, search_context, user_profile,
                story2_market_view, story2_profession_key,
                context=scoring_context,
            )
            company["composite_score"] = score
            company["score_breakdown"] = breakdown
        else:
            company["composite_score"] = _compute_composite_score_legacy(
                company, search_context, user_profile,
            )
            company["score_breakdown"] = None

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
            breakdown = company.get("score_breakdown")
            company["matched_skills"] = breakdown.get("matched_skills", []) if breakdown else []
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

    # HS-2: Compute intent grades from hiring signals (pure computation, no extra DB queries)
    try:
        from services.hiring_signals_service import get_hiring_signals_service
        from services.signals.intent_scorer import score_batch_intent

        _hs_service = get_hiring_signals_service()
        if _hs_service:
            _signals_map = {}
            for company in tiered_results:
                _cid = str(company.get("company_id") or company.get("id") or "")
                if _cid and _cid in jobs_by_company:
                    _sig = _hs_service.compute_signals(
                        _cid, jobs_by_company[_cid], company_by_id.get(_cid, company)
                    )
                    _signals_map[_cid] = _sig.to_dict()
            score_batch_intent(tiered_results, _signals_map)
        else:
            score_batch_intent(tiered_results, {})
    except Exception as e:
        logger.warning("[%s] Intent scoring failed, defaulting to F: %s", thread_id, e)
        from services.signals.intent_scorer import score_batch_intent
        score_batch_intent(tiered_results, {})

    # Generate template-based match reasons (zero-latency, no LLM)
    from services.search.match_reasons import generate_match_reasons
    for company in tiered_results:
        company["match_reasons"] = generate_match_reasons(company, ctx)

    # Shim: downstream consumers expect relevance_score (0-1 float)
    for c in tiered_results:
        c["relevance_score"] = (c.get("composite_score") or 0) / 100.0

    # Apply quality floor — Tier A/B only (companies with matching jobs).
    # Tier C companies bypass the floor since they're shown as "explore" matches.
    if MIN_SCORE_THRESHOLD > 0:
        tiered_results = [
            c for c in tiered_results
            if c.get("tier") == "C"
            or (c.get("composite_score") or 0) >= MIN_SCORE_THRESHOLD
        ]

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
    final = tiered_results[:limit]

    elapsed = time.time() - start
    logger.info("[%s] rank_and_filter: %d companies in %.2fs", thread_id, len(final), elapsed)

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
