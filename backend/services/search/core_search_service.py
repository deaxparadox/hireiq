# backend/services/core_search_service.py
"""
Core Search Service - Unified search pipeline for all surfaces.

Used by:
- /chat (via execute_search node) with mode="chat" + pre_normalized input
- /browse (directly) with mode="browse" + raw profile input

Design Principles:
1. Accept pre-normalized input to avoid double-normalization (/chat)
2. Track explicit_fields to distinguish UI filters from profile preferences (/browse)
3. Use query_context for tiering (simplified 2024-12-30 API)

Architecture (2025-01-05):
- GUARDRAIL 1: Both endpoints call the SAME function chain
- GUARDRAIL 2: No forked heuristics in mode="browse"
- Scoring cascade is IDENTICAL for both modes
- Only input shaping and post-processing can differ

Verification Statement:
> Both /chat and /browse call execute_core_search() → search_companies_supabase_core() →
> same scoring modules → same compute_tier_with_job_matching() → same final sort.

NOTE (Sprint 2b): target_company_type, visa_sponsorship_required, and remote_preference
have no matching company/job columns after Sprint 2b drops them. Use these as LLM 
reranking context only (Story 16), not as database WHERE filters. See PRIORITIZATION.md.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Literal, Set, Tuple

from services.search.apply_now_contract import compute_apply_now_distribution
import asyncio
import hashlib
import json
import logging
import time

from config.settings import settings
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)

# Story 9: TTL cache for raw retrieval (key -> (CoreSearchRetrieval, timestamp))
_search_cache: Dict[str, Tuple[Any, float]] = {}
_CACHE_TTL_SECONDS = 300
_CACHE_MAX_ENTRIES = 1000


def _search_cache_key(
    normalized_fields: Dict[str, Any],
    normalized_keys: Dict[str, str],
    limit: int,
    mode: str,
) -> str:
    """Deterministic cache key from search-relevant inputs (no user profile)."""
    try:
        key_data = {
            "nf": normalized_fields,
            "nk": normalized_keys,
            "limit": limit,
            "mode": mode,
        }
        return hashlib.md5(json.dumps(key_data, sort_keys=True, default=str).encode()).hexdigest()
    except (TypeError, ValueError):
        return ""


@dataclass
class CoreSearchInput:
    """
    Input contract for core search.

    Supports two input modes:
    - Pre-normalized (from /chat workflow): Use normalized_fields + normalized_keys
    - Raw fields (from /browse): Use raw_fields, will be normalized internally

    explicit_fields marks which fields were explicitly set by the user (MUST constraints)
    vs derived from profile (PREFER constraints for scoring boost only).
    """
    # Option A: Pre-normalized (from /chat workflow)
    normalized_fields: Optional[Dict[str, Any]] = None
    normalized_keys: Optional[Dict[str, str]] = None

    # Option B: Raw fields to normalize (from /browse)
    raw_fields: Optional[Dict[str, Any]] = None

    # Explicit fields (UI-selected filters treated as MUST)
    # These fields become hard filters at job level for tiering
    explicit_fields: Set[str] = field(default_factory=set)


@dataclass
class CoreSearchResult:
    """
    Result contract for core search.

    Sprint 3b Story 1: Apply Now only — companies are eligibility A/B internally
    (tier field on dicts); HTTP layers strip `tier` and use apply_now_distribution.

    TRANSPARENCY (GPT 5.2): Includes profile_fallback_used and profile_fallback_fields
    so the UI can inform users when their profile is used for tier classification.
    """
    success: bool
    companies: List[Dict]
    apply_now_distribution: Dict[str, int]
    normalized_fields: Dict[str, Any]
    retrieval_metadata: Dict[str, Any]
    error: Optional[str] = None
    # Transparency metadata (GPT 5.2)
    profile_fallback_used: bool = False
    profile_fallback_fields: List[str] = field(default_factory=list)


_SEARCH_PIPELINE_TIMEOUT = 15.0

# Per-mode filter configuration. Tune here — no code changes needed elsewhere.
_MODE_FILTER_CONFIG: Dict[str, Any] = {
    "browse": {
        "composite_floor": 0,        # show everything with a matching job
        "skip_ignore_filter": True,   # discovery UI — recall over precision
        "threshold_auto": 90,
        "threshold_show": 75,
        "threshold_watch": 60,
    },
    "chat": {
        "composite_floor": 40,        # moderate quality gate
        "skip_ignore_filter": False,
        "threshold_auto": 90,
        "threshold_show": 75,
        "threshold_watch": 60,
    },
    "auto_draft": {
        "composite_floor": 60,        # high precision — only strong matches
        "skip_ignore_filter": False,
        "threshold_auto": 85,
        "threshold_show": 70,
        "threshold_watch": 55,
    },
}
_MODE_FILTER_DEFAULT = _MODE_FILTER_CONFIG["chat"]  # safe fallback


async def execute_core_search(
    search_input: CoreSearchInput,
    mode: Literal["chat", "browse"],
    user_profile: Optional[Dict] = None,
    user_preferences: Optional[List[Dict[str, Any]]] = None,
    limit: int = 10,
    thread_id: str = "unknown"
) -> CoreSearchResult:
    """
    Unified search pipeline for both /chat and /browse.

    CRITICAL: This is the single source of truth for search + tiering.
    Both endpoints MUST use this function to ensure consistency.
    Story 9: entire pipeline wrapped in 15s timeout; returns graceful error on timeout.

    Key Design Decisions:
    1. AVOID DOUBLE-NORMALIZATION: If search_input.normalized_fields is provided,
       skip normalization (already done by extract_and_normalize node).
    2. EXPLICIT_FIELDS for /browse: Fields in explicit_fields set are treated
       as user-selected UI filters (MUST constraints). Profile-derived fields
       not in explicit_fields are treated as preferences (PREFER).
    3. SIMPLIFIED TIERING: Uses query_context directly (2024-12-30 simplification),
       NOT job_constraints in {strength,layer,value} format.

    Args:
        search_input: CoreSearchInput with either pre-normalized or raw fields
        mode: "chat" or "browse"
        user_profile: User profile for fallbacks and enrichment
        limit: Max companies to return
        thread_id: For logging

    Returns:
        CoreSearchResult with tiered companies
    """
    try:
        return await asyncio.wait_for(
            _execute_core_search_impl(search_input, mode, user_profile, user_preferences, limit, thread_id),
            timeout=_SEARCH_PIPELINE_TIMEOUT,
        )
    except asyncio.TimeoutError:
        logger.error("[%s] Search pipeline timed out after %.0fs", thread_id, _SEARCH_PIPELINE_TIMEOUT)
        return CoreSearchResult(
            success=False,
            companies=[],
            apply_now_distribution={"role_match": 0, "skills_match": 0},
            normalized_fields=search_input.normalized_fields or search_input.raw_fields or {},
            retrieval_metadata={"mode": mode, "timed_out": True},
            error="Search took too long. Please try a more specific query.",
        )


async def _execute_core_search_impl(
    search_input: CoreSearchInput,
    mode: Literal["chat", "browse"],
    user_profile: Optional[Dict] = None,
    user_preferences: Optional[List[Dict[str, Any]]] = None,
    limit: int = 10,
    thread_id: str = "unknown"
) -> CoreSearchResult:
    """Inner implementation; wrapped by execute_core_search with 15s timeout (Story 9)."""
    start_time = time.time()
    explicit_fields = search_input.explicit_fields or set()

    logger.info(f"[{thread_id}] ===== CORE SEARCH SERVICE =====")
    logger.info(f"[{thread_id}] Mode: {mode}")
    logger.info(f"[{thread_id}] Explicit fields: {explicit_fields}")

    try:
        # ============================================================
        # STEP 1: Get normalized fields (avoid double-normalization)
        # ============================================================
        if search_input.normalized_fields is not None:
            # PRE-NORMALIZED (/chat path) - use as-is
            normalized_fields = search_input.normalized_fields
            normalized_keys = search_input.normalized_keys or {}
            logger.info(f"[{thread_id}] Using pre-normalized fields (from workflow): {list(normalized_fields.keys())}")
        else:
            # RAW FIELDS (/browse path) - need to normalize
            from services.extraction.normalization_service import get_normalization_service

            normalization_service = get_normalization_service()
            result = await normalization_service.normalize(
                extracted_fields=search_input.raw_fields or {},
                raw_extractions=[],
                conversation_context={},
                active_context={},
                extraction_metadata={},
                profile=user_profile or {},
                thread_id=thread_id
            )
            normalized_fields = result.normalized_fields
            normalized_keys = result.normalized_keys
            logger.info(f"[{thread_id}] Normalized raw fields from /browse: {list(normalized_fields.keys())}")

        # ============================================================
        # STEP 2: Build query_context with explicit_fields awareness
        # ============================================================
        # For tiering, we pass all normalized fields as query_context.
        # The explicit_fields set is used to mark which fields came from
        # explicit UI selection vs implicit profile derivation.
        query_context = {
            **normalized_fields,
            **normalized_keys,  # Keys override display names for graph joins
            "_explicit_fields": list(explicit_fields),  # Pass through for hard filtering
            "_mode": mode,
        }

        # ============================================================
        # STEP 2.5: PROFILE FALLBACK MERGE (single source of truth)
        # Extracted/normalized fields OVERRIDE profile fields.
        # Profile fields fill in missing role/skills/level for tiering.
        # This prevents "industry-focused => everything Tier A" bug when
        # user query is broad but profile has role criteria.
        #
        # TRANSPARENCY (GPT 5.2): Track which fields came from profile fallback
        # so the UI can inform users "Filtering by your profile (QA Engineer)"
        # ============================================================
        profile = user_profile or {}
        profile_fallback_fields = []  # Track fields that came from profile

        logger.debug("[%s] Profile fallback source available=%s", thread_id, bool(user_profile))

        # target_role: extracted > profile.target_role > profile.current_role
        if not query_context.get("target_role"):
            profile_role = profile.get("target_role") or profile.get("current_role")
            if profile_role:
                query_context["target_role"] = profile_role
                profile_fallback_fields.append("target_role")
                logger.info(f"[{thread_id}] 📋 Profile fallback: target_role = {profile_role}")

        # profession: extracted > profile.profession
        if not query_context.get("profession"):
            profile_profession = profile.get("profession")
            if profile_profession:
                query_context["profession"] = profile_profession
                profile_fallback_fields.append("profession")
                logger.info(f"[{thread_id}] 📋 Profile fallback: profession = {profile_profession}")

        # skills: extracted > profile.resume_skills
        # SCHEMA: user_profiles.resume_skills contains user's skills
        if not query_context.get("skills"):
            profile_skills = profile.get("resume_skills") or []
            if profile_skills:
                query_context["skills"] = profile_skills
                profile_fallback_fields.append("skills")
                logger.info(f"[{thread_id}] 📋 Profile fallback: skills = {len(profile_skills)} skills")

        # career_level: comes from LLM extraction only (not a user_profiles column).
        # No profile fallback — if extraction didn't set it, it stays unset.

        # work_env_type: extracted > profile.remote_preference
        # NOTE: Tiering already understands work_env_type as a hard constraint when explicit.
        # When coming from profile fallback, it acts as a soft preference via existing mappings.
        if not query_context.get("work_env_type"):
            remote_pref = profile.get("remote_preference")
            if remote_pref:
                query_context["work_env_type"] = remote_pref
                profile_fallback_fields.append("work_env_type")
                logger.info(f"[{thread_id}] 📋 Profile fallback: work_env_type = {remote_pref}")

        logger.info(f"[{thread_id}] Query context built: {list(query_context.keys())}")
        if profile_fallback_fields:
            logger.info(f"[{thread_id}] Profile fallback fields: {profile_fallback_fields}")

        # ============================================================
        # STEP 2.55: KG transferable industries (Story 5)
        # When user did NOT specify industry but HAS target_role, expand search
        # with top 2-3 industries from P→I graph (profession → industry).
        # ============================================================
        transferable_industry_names: List[str] = []
        if not query_context.get("target_industry") and (
            query_context.get("target_role") or (profile and profile.get("target_role"))
        ):
            try:
                from services.user.portfolio_service import portfolio_service

                profile_data = {**(profile or {}), **{k: v for k, v in query_context.items() if k not in ("_explicit_fields", "_mode")}}
                ti = await portfolio_service._build_transferable_industries(profile_data)
                if ti and ti.primary:
                    transferable_industry_names = [fit.industry for fit in ti.primary[:3] if fit.industry]
                    if transferable_industry_names:
                        logger.info(
                            f"[{thread_id}] STEP 2.55: KG transferable industries (no target_industry): {transferable_industry_names}"
                        )
            except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
                # TD1-2: Transferable industries are best-effort; suppress expected dependency/shape failures.
                logger.warning(f"[{thread_id}] Transferable industries from KG failed: {e}")

        # ============================================================
        # STEP 2.6: Industry Hierarchy Expansion (Week 2 Feature)
        #
        # When enabled, expands target_industry to include all subcategories.
        # Example: "Healthcare" → includes Biotechnology, Medical Devices, Pharma
        #
        # Uses OntologyCache.get_db_label_terms() for parent→child traversal.
        # Feature flag: INDUSTRY_HIERARCHY_EXPANSION (default: True)
        # ============================================================
        if settings.industry_hierarchy_expansion_enabled:
            target_industry = normalized_fields.get("target_industry")
            target_industry_key = normalized_keys.get("target_industry")

            if target_industry_key or target_industry:
                from services.search.industry_expansion import expand_industries_for_search

                # Use the normalized key if available, otherwise use the display name
                industry_input = target_industry_key or target_industry

                # Handle both single string and list inputs
                if isinstance(industry_input, str):
                    industry_list = [industry_input]
                else:
                    industry_list = industry_input

                expanded_terms = expand_industries_for_search(industry_list)

                if expanded_terms and len(expanded_terms) > 1:
                    # Store expanded terms for use in search query
                    # CRITICAL: Add to normalized_keys so it flows to search strategies
                    # via filters["_normalized_keys"]["target_industry_expanded"]
                    normalized_fields["target_industry_expanded"] = expanded_terms
                    normalized_keys["target_industry_expanded"] = expanded_terms
                    query_context["target_industry_expanded"] = expanded_terms
                    logger.info(
                        f"[{thread_id}] STEP 2.6: Industry expansion: "
                        f"'{industry_input}' → {len(expanded_terms)} terms"
                    )
                else:
                    logger.debug(f"[{thread_id}] STEP 2.6: No expansion for '{industry_input}'")

        # ============================================================
        # STEP 3: Retrieve companies (shared logic) + Story 9 cache & timeout
        # ============================================================
        cache_key = _search_cache_key(normalized_fields, normalized_keys, limit * 2, mode)
        now = time.time()
        retrieval = None
        if cache_key:
            if cache_key in _search_cache:
                cached_val, cached_ts = _search_cache[cache_key]
                if now - cached_ts < _CACHE_TTL_SECONDS:
                    retrieval = cached_val
                    logger.info(f"[{thread_id}] Search cache HIT: {cache_key[:8]}")
        if retrieval is None:
            try:
                retrieval = await asyncio.wait_for(
                    _search_companies_core(
                        normalized_fields=normalized_fields,
                        normalized_keys=normalized_keys,
                        profile=user_profile,
                        limit=limit * 2,
                        thread_id=thread_id,
                        mode=mode,
                        transferable_industry_names=transferable_industry_names,
                    ),
                    timeout=10.0,
                )
            except asyncio.TimeoutError:
                logger.error(f"[{thread_id}] Supabase search timed out after 10s")
                retrieval = CoreSearchRetrieval(companies=[], hard_filter_fields=[], soft_preferences={})
            if cache_key:
                _search_cache[cache_key] = (retrieval, now)
                if len(_search_cache) > _CACHE_MAX_ENTRIES:
                    expired = [k for k, (_, t) in _search_cache.items() if now - t > _CACHE_TTL_SECONDS]
                    for k in expired:
                        del _search_cache[k]

        # Extract companies and metadata from retrieval
        companies = retrieval.companies
        hard_filter_fields = retrieval.hard_filter_fields
        soft_preferences = retrieval.soft_preferences

        logger.info(f"[{thread_id}] Retrieved {len(companies)} companies")

        # ============================================================
        # STEP 3.5: Graph-Aware Ranking (Ontology P→I edge weights)
        #
        # When enabled, applies graph scores to companies based on how well
        # the company's industry aligns with the user's profession.
        # Example: "35% of Software Developers work in Information Technology"
        #
        # CRITICAL: This affects SORT ORDER only, never tier assignment.
        # Graph scores are merged into company data for downstream use.
        #
        # Feature flag: GRAPH_RANKING_ENABLED (default: False)
        # ============================================================
        graph_ranking_applied = False
        if settings.graph_ranking_enabled:
            from services.intelligence.graph_ranking import apply_graph_ranking

            # Get profession key from normalized keys (canonical) or query context
            # Priority: canonical key > normalized display value
            profession_key = (
                normalized_keys.get("target_role") or
                normalized_keys.get("current_role")
            )

            # If no canonical key, try to normalize the display value from query_context
            if not profession_key:
                raw_role = query_context.get("target_role") or query_context.get("current_role")
                if raw_role:
                    # Normalize to canonical key using ontology cache
                    from core.ontology_cache import get_ontology_cache
                    ontology_cache = get_ontology_cache()
                    # Get the nested professions dict from taxonomy
                    professions = ontology_cache.profession_taxonomy.get("professions", {})

                    from graph.components.normalization import fast_profession_lookup
                    norm_result = fast_profession_lookup(raw_role.lower(), raw_role, professions)
                    # fast_profession_lookup returns normalized_key, not key
                    if norm_result and norm_result.get("normalized_key"):
                        profession_key = norm_result["normalized_key"]
                        logger.info(f"[{thread_id}] STEP 3.5: Normalized '{raw_role}' → '{profession_key}'")

            if profession_key:
                logger.debug(
                    "[%s] Graph ranking inputs available profession=%s companies=%d",
                    thread_id,
                    bool(profession_key),
                    len(companies),
                )

                ranking_result = apply_graph_ranking(
                    companies=companies,
                    profession_key=profession_key,
                    thread_id=thread_id
                )
                companies = ranking_result.companies
                graph_ranking_applied = ranking_result.applied

                logger.debug(
                    "[%s] Graph ranking applied=%s matched=%d",
                    thread_id,
                    ranking_result.applied,
                    ranking_result.matched_count,
                )

                if ranking_result.applied:
                    logger.info(
                        f"[{thread_id}] STEP 3.5: Graph ranking applied - "
                        f"{ranking_result.matched_count}/{len(companies)} matched"
                    )
            else:
                logger.info(f"[{thread_id}] STEP 3.5: Graph ranking skipped - no profession_key")
        else:
            logger.debug(f"[{thread_id}] STEP 3.5: Graph ranking disabled (feature flag)")

        # ============================================================
        # STEP 3.7: Story 12 blacklist enforcement
        # Exclude globally blacklisted companies before tiering/actions.
        # ============================================================
        blacklisted_company_ids: Set[str] = set()
        try:
            from graph.components.search.utils import get_supabase_client
            supabase_client, _ = get_supabase_client()
            if supabase_client:
                blacklist_result = (
                    supabase_client.table("company_blacklist")
                    .select("company_id")
                    .execute()
                )
                blacklisted_company_ids = {
                    str(row.get("company_id"))
                    for row in (blacklist_result.data or [])
                    if row.get("company_id")
                }
                if blacklisted_company_ids:
                    companies = [
                        company
                        for company in companies
                        if str(company.get("id") or company.get("company_id")) not in blacklisted_company_ids
                    ]
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Blacklist is best-effort; suppress expected DB/transport failures.
            logger.warning(f"[{thread_id}] Blacklist check failed; continuing without blocklist: {e}")

        # ============================================================
        # STEP 4: Company Tiering
        #
        # SINGLE TIERING ENGINE: CompanyTieringService (2026-01-14)
        # - Assigns Tier A/B/C based on job matching scores
        # - Handles explicit_fields as HARD filters
        # - Parity validated via test_tiering_parity.py (32 invariant tests)
        #
        # Historical note: Previously had dual paths (job_matching_service
        # and company_tiering_service). Consolidated in Jan 2026.
        # ============================================================
        from graph.components.search.utils import get_supabase_client
        from services.tiering.company_tiering_service import CompanyTieringService

        supabase_client, client_error = get_supabase_client()

        if supabase_client and companies:
            # Build MatchingContext from query_context
            matching_context = {
                "origin": mode,
                "query": query_context.get("search_query") or query_context.get("target_industry"),
                "intent": "search",
                "filters": {
                    "target_role": query_context.get("target_role"),
                    "target_industry": query_context.get("target_industry"),
                    "location": query_context.get("location"),
                    "skills": query_context.get("skills"),
                    "career_level": query_context.get("career_level"),
                    "visa_sponsorship": query_context.get("visa_sponsorship"),
                    "work_env_type": query_context.get("work_env_type"),
                    "languages": query_context.get("languages"),
                },
                "user_profile": user_profile,
                "user_preferences": user_preferences or [],  # CI-2: Pass user preferences for scoring
            }

            tiering_service = CompanyTieringService()
            tiered_companies = await tiering_service.compute_company_tiers(
                companies=companies,
                matching_context=matching_context,
                explicit_fields=set(explicit_fields) if explicit_fields else None,
                max_companies=len(companies)
            )
        else:
            # Fallback: no tiering available
            tiered_companies = companies
            for c in tiered_companies:
                if "tier" not in c:
                    c["tier"] = "C"
                    c["tier_reason"] = "Tiering unavailable"
            logger.warning(f"[{thread_id}] Tiering unavailable: {client_error}")

        # Keep only companies with ≥1 matching open job. Tier label (A/B/C) is UI-only;
        # has_matching_jobs is the semantic gate.
        _pre_apply_now = len(tiered_companies)
        tiered_companies = [c for c in tiered_companies if c.get("has_matching_jobs")]
        if _pre_apply_now != len(tiered_companies):
            logger.info(
                f"[{thread_id}] Apply Now filter: kept {len(tiered_companies)}/{_pre_apply_now} companies"
            )

        # ── Mode-based filter config (tune in _MODE_FILTER_CONFIG above) ──────────
        _mcfg = _MODE_FILTER_CONFIG.get(mode, _MODE_FILTER_DEFAULT)
        composite_floor = _mcfg["composite_floor"]
        skip_ignore_filter = _mcfg["skip_ignore_filter"]

        _pre_floor = len(tiered_companies)
        tiered_companies = [
            c for c in tiered_companies if int(c.get("composite_score") or 0) >= composite_floor
        ]
        if _pre_floor != len(tiered_companies):
            logger.info(
                f"[{thread_id}] Composite floor [{mode}] (>={composite_floor}): "
                f"kept {len(tiered_companies)}/{_pre_floor} companies"
            )

        # ============================================================
        # STEP 4.5: Story 11 threshold actions (recruiter-style selectivity)
        # ============================================================
        def _as_int(value: Any, default: int) -> int:
            try:
                return int(value)
            except (TypeError, ValueError):
                return default

        confidence_threshold_auto = _as_int(
            query_context.get("confidence_threshold_auto") or profile.get("confidence_threshold_auto"),
            _mcfg["threshold_auto"],
        )
        confidence_threshold_show = _as_int(
            query_context.get("confidence_threshold_show") or profile.get("confidence_threshold_show"),
            _mcfg["threshold_show"],
        )
        confidence_threshold_watch = _as_int(
            query_context.get("confidence_threshold_watch") or profile.get("confidence_threshold_watch"),
            _mcfg["threshold_watch"],
        )
        # Keep thresholds ordered defensively to avoid accidental inversions.
        confidence_threshold_auto = max(confidence_threshold_auto, confidence_threshold_show)
        confidence_threshold_show = max(confidence_threshold_show, confidence_threshold_watch)

        action_counts = {"auto_draft": 0, "recommend": 0, "watchlist": 0, "ignore": 0}
        filtered_companies: List[Dict[str, Any]] = []
        for company in tiered_companies:
            tier_default = {"A": 80, "B": 60, "C": 40}.get(str(company.get("tier", "C")), 40)
            composite_score = _as_int(company.get("composite_score"), tier_default)
            company["composite_score"] = composite_score
            if composite_score >= confidence_threshold_auto:
                action = "auto_draft"
            elif composite_score >= confidence_threshold_show:
                action = "recommend"
            elif composite_score >= confidence_threshold_watch:
                action = "watchlist"
            else:
                action = "ignore"
            company["agent_action"] = action
            action_counts[action] += 1
            if action != "ignore" or skip_ignore_filter:
                filtered_companies.append(company)
        tiered_companies = filtered_companies

        # ============================================================
        # STEP 5: Mark origin and finalize
        # ============================================================
        for c in tiered_companies:
            c["origin"] = mode
            # Ensure source is set for UI
            if not c.get("source"):
                c["source"] = "db" if c.get("id") or c.get("company_id") else "llm"
            # Ensure company_id is set for frontend save button (checks company_id specifically)
            if not c.get("company_id") and c.get("id"):
                c["company_id"] = c["id"]

        # ============================================================
        # STEP 5.5: Sort by composite_score DESC (score is the single truth).
        # Tier label (A/B/C) is for UI display only — it does not drive ordering.
        # ============================================================
        tiered_companies.sort(key=lambda c: c.get("composite_score") or 0, reverse=True)
        logger.info(f"[{thread_id}] STEP 5.5: Sorted companies by composite_score DESC")

        # Apply limit
        final_companies = tiered_companies[:limit]

        apply_now_distribution = compute_apply_now_distribution(final_companies)

        elapsed_time = time.time() - start_time
        logger.info(f"[{thread_id}] Core search complete in {elapsed_time:.2f}s")
        logger.info(
            f"[{thread_id}] Apply Now distribution: role_match={apply_now_distribution['role_match']}, "
            f"skills_match={apply_now_distribution['skills_match']}"
        )

        return CoreSearchResult(
            success=True,
            companies=final_companies,
            apply_now_distribution=apply_now_distribution,
            normalized_fields=normalized_fields,
            retrieval_metadata={
                "mode": mode,
                "explicit_fields": list(explicit_fields),
                "hard_filter_fields": hard_filter_fields,
                "soft_preferences": soft_preferences,
                "total_before_limit": len(tiered_companies),
                "blacklist_excluded_count": len(blacklisted_company_ids),
                "processing_time": elapsed_time,
                "confidence_thresholds": {
                    "auto_draft": confidence_threshold_auto,
                    "recommend": confidence_threshold_show,
                    "watchlist": confidence_threshold_watch,
                },
                "agent_action_counts": action_counts,
                # Graph ranking metadata (Week 1: Ontology-Powered Ranking)
                "graph_ranking_applied": graph_ranking_applied,
                # Story 5: transferable industries used for discovery (for response "why")
                "transferable_industries": transferable_industry_names,
            },
            # Transparency metadata (GPT 5.2)
            profile_fallback_used=len(profile_fallback_fields) > 0,
            profile_fallback_fields=profile_fallback_fields
        )

    except (PostgrestAPIError, httpx.HTTPError, asyncio.TimeoutError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; keep failures actionable without swallowing interrupts.
        logger.exception("[%s] Core search failed", thread_id)
        return CoreSearchResult(
            success=False,
            companies=[],
            apply_now_distribution={"role_match": 0, "skills_match": 0},
            normalized_fields=search_input.normalized_fields or search_input.raw_fields or {},
            retrieval_metadata={"mode": mode, "error": str(e)},
            error=str(e)
        )


@dataclass
class CoreSearchRetrieval:
    """Internal result from _search_companies_core with metadata."""
    companies: List[Dict]
    hard_filter_fields: List[str]
    soft_preferences: Dict[str, Any]


async def _search_companies_core(
    normalized_fields: Dict[str, Any],
    normalized_keys: Dict[str, str],
    profile: Optional[Dict],
    limit: int,
    thread_id: str,
    mode: str,
    transferable_industry_names: Optional[List[str]] = None,
) -> CoreSearchRetrieval:
    """
    Core company retrieval - used by both /chat and /browse.

    This is the SHARED multi-strategy search cascade (all SQL, no vector search):
    1. text_search — runtime-translated jobs categories / O*NET via ontology_translator
    2. exact_match — same SQL approach, stricter (returns empty if no job-backed IDs)
    3. fuzzy_match — LLM generates industry variations, translates to categories, then SQL

    CRITICAL: This function uses the SAME scoring logic for both modes.

    Returns:
        CoreSearchRetrieval with companies and metadata (hard_filter_fields, soft_preferences)
    """
    from graph.components.search.utils import get_supabase_client
    from graph.components.search.search_engine import (
        _search_supabase_multi_strategy,
        _post_process_search_results,
    )
    from graph.components.search.context import (
        gather_search_context,
        build_search_parameters,
    )

    logger.info(f"[{thread_id}] _search_companies_core: Starting retrieval")

    # Get Supabase client
    supabase_client, client_error = get_supabase_client()

    if not supabase_client:
        logger.error(f"[{thread_id}] Supabase client unavailable: {client_error}")
        return CoreSearchRetrieval(companies=[], hard_filter_fields=[], soft_preferences={})

    # Build a minimal state-like dict for the existing search functions
    # This allows us to reuse the existing search logic without modification
    pseudo_state = {
        "normalized_fields": normalized_fields,
        "normalized_keys": normalized_keys,
        "profile": profile or {},
        "thread_id": thread_id,
        "extracted_fields": normalized_fields,  # For search context
        "conversation_context": {},
        "current_message": "",
    }

    # Gather search context using existing function
    search_context = gather_search_context(pseudo_state)

    # Story 5: Merge KG transferable industries into cross_industry_enrichments so
    # build_search_parameters applies them via apply_cross_industry_filter_enrichment
    if transferable_industry_names:
        cie = search_context.get("cross_industry_enrichments") or {}
        existing = list(cie.get("industries_to_search") or [])
        cie["industries_to_search"] = list(dict.fromkeys(existing + transferable_industry_names))
        search_context["cross_industry_enrichments"] = cie
        logger.info(f"[{thread_id}] Merged {len(transferable_industry_names)} KG industries into search context")

    # Build search parameters using existing function
    # FIX (2025-01-06): Pass mode to control profile fallback behavior
    search_params = build_search_parameters(search_context, pseudo_state, thread_id, mode=mode)

    # Override limit
    search_params["limit"] = limit

    # Extract metadata for return
    hard_filter_fields = search_params.get("hard_filter_fields", [])
    soft_preferences = search_params.get("soft_preferences", {})

    # For browse mode, we may want to be stricter about LLM fallback
    # But the core search logic remains the same
    if mode == "browse":
        logger.info(f"[{thread_id}] Browse mode: using same search cascade")

    try:
        # Execute multi-strategy search - SAME cascade for both modes
        search_results = await _search_supabase_multi_strategy(
            supabase_client, search_params, thread_id
        )

        companies = search_results.get("companies", [])
        logger.info(f"[{thread_id}] Multi-strategy search returned {len(companies)} companies")

        # Post-process results - SAME processing for both modes
        processed_results = await _post_process_search_results(
            search_results, search_params, search_context, thread_id
        )

        companies = processed_results.get("companies", [])
        logger.info(f"[{thread_id}] After post-processing: {len(companies)} companies")

        return CoreSearchRetrieval(
            companies=companies,
            hard_filter_fields=hard_filter_fields,
            soft_preferences=soft_preferences
        )

    except (PostgrestAPIError, httpx.HTTPError, asyncio.TimeoutError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; keep failures actionable without swallowing interrupts.
        logger.exception("[%s] Search retrieval failed", thread_id)
        return CoreSearchRetrieval(companies=[], hard_filter_fields=hard_filter_fields, soft_preferences=soft_preferences)


# ============================================================
# Singleton instance for convenience
# ============================================================
_core_search_service = None


def get_core_search_service():
    """Get singleton marker (service is stateless, this is for consistency)."""
    return "core_search_service"
