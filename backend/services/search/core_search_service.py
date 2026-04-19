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

from config.search_config import (
    SEARCH_CACHE_TTL_SECONDS as _CACHE_TTL_SECONDS,
    SEARCH_CACHE_MAX_ENTRIES as _CACHE_MAX_ENTRIES,
    SEARCH_PIPELINE_TIMEOUT as _SEARCH_PIPELINE_TIMEOUT,
    RETRIEVAL_TIMEOUT as _RETRIEVAL_TIMEOUT,
)

logger = logging.getLogger(__name__)

# Story 9: TTL cache for raw retrieval (key -> (CoreSearchRetrieval, timestamp))
_search_cache: Dict[str, Tuple[Any, float]] = {}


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

    # Layer 2: Pre-assembled NormalizedContext (from Layer 1 normalizer)
    normalized_context: Optional[Any] = None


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



# Pipeline timeout, mode filter config, and cache settings imported from config.search_config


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
                        normalized_context=search_input.normalized_context,
                    ),
                    timeout=_RETRIEVAL_TIMEOUT,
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
        # STEP 4-5.5: Layer 3 rank_and_filter()
        # Replaces: blacklist (now in Layer 2), tiering, filtering,
        # scoring, agent actions, origin marking, sorting.
        # ============================================================
        from services.search.ranker import rank_and_filter

        ranked = await rank_and_filter(
            ctx=search_input.normalized_context,
            companies=companies,
            limit=limit,
            user_preferences=user_preferences,
        )
        final_companies = ranked.companies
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
                "total_before_limit": ranked.metadata.get("total_before_limit", len(final_companies)),
                "processing_time": elapsed_time,
                "confidence_thresholds": ranked.metadata.get("thresholds", {}),
                "agent_action_counts": ranked.metadata.get("action_counts", {}),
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
    normalized_context: Optional[Any] = None,
) -> CoreSearchRetrieval:
    """
    Core company retrieval - used by both /chat and /browse.

    Layer 2 path: If normalized_context is provided, uses retrieve() for
    clean 3-path parallel retrieval. Falls back to legacy cascade otherwise.

    Returns:
        CoreSearchRetrieval with companies and metadata (hard_filter_fields, soft_preferences)
    """
    logger.info(f"[{thread_id}] _search_companies_core: Starting retrieval")

    # ── Layer 2: retrieve() from NormalizedContext ──
    if normalized_context is None:
        logger.error(f"[{thread_id}] No NormalizedContext provided — cannot retrieve")
        return CoreSearchRetrieval(companies=[], hard_filter_fields=[], soft_preferences={})

    from services.search.retriever import retrieve

    logger.info(f"[{thread_id}] Using Layer 2 retrieve() path")
    try:
        companies = await retrieve(normalized_context, limit=limit)
        logger.info(f"[{thread_id}] Layer 2 retrieve() returned {len(companies)} companies")
        return CoreSearchRetrieval(
            companies=companies,
            hard_filter_fields=[],
            soft_preferences=normalized_context.soft_preferences,
        )
    except (PostgrestAPIError, httpx.HTTPError, asyncio.TimeoutError, TimeoutError, ValueError, TypeError, KeyError) as e:
        logger.exception("[%s] Layer 2 retrieve() failed", thread_id)
        return CoreSearchRetrieval(companies=[], hard_filter_fields=[], soft_preferences={})


# ============================================================
# Singleton instance for convenience
# ============================================================
_core_search_service = None


def get_core_search_service():
    """Get singleton marker (service is stateless, this is for consistency)."""
    return "core_search_service"
