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
    # Retry transparency: which constraints were dropped to get results
    dropped_fields: List[str] = field(default_factory=list)



# Pipeline timeout, mode filter config, and cache settings imported from config.search_config


async def execute_core_search(
    search_input: CoreSearchInput,
    mode: Literal["chat", "browse"],
    user_profile: Optional[Dict] = None,
    user_preferences: Optional[List[Dict[str, Any]]] = None,
    limit: int = 10,
    thread_id: str = "unknown",
    exclude_ids: Optional[Set[str]] = None,
    use_profile_fallback: bool = True,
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
            _execute_core_search_impl(search_input, mode, user_profile, user_preferences, limit, thread_id, exclude_ids=exclude_ids, use_profile_fallback=use_profile_fallback),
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


async def execute_core_search_with_retry(
    raw_fields: Dict[str, Any],
    explicit_fields: Set[str],
    mode: Literal["chat", "browse"],
    user_profile: Optional[Dict] = None,
    user_preferences: Optional[List[Dict[str, Any]]] = None,
    limit: int = 10,
    thread_id: str = "unknown",
    exclude_ids: Optional[Set[str]] = None,
    use_profile_fallback: bool = True,
) -> CoreSearchResult:
    """Search with progressive field-dropping retry on 0 results.

    Retry strategy:
      A. Drop industry → keep role + location + skills
      B. Drop skills  → keep role + location only
      C. Drop role    → keep industry + location (if industry was given)
    Stops at the first retry that returns results.

    When a retry drops fields, they are ALSO removed from the profile copy
    passed to the normalizer. Without this, profile fallback silently re-adds
    the dropped field, making the retry identical to the original search.
    """
    # Map from raw_fields key → profile keys that must be removed together.
    # When we drop "target_industry" from raw_fields, we must also remove
    # "target_industry" from the profile so the normalizer doesn't re-add it.
    _PROFILE_KEYS_FOR_FIELD = {
        "target_industry": ["target_industry"],
        "target_role": ["target_role", "current_role"],
        "skills": ["resume_skills"],
    }

    def _scrub_profile(drop_fields: List[str]) -> Optional[Dict]:
        if not user_profile:
            return user_profile
        scrubbed = dict(user_profile)
        for f in drop_fields:
            for pk in _PROFILE_KEYS_FOR_FIELD.get(f, [f]):
                scrubbed.pop(pk, None)
        return scrubbed

    async def _run(rf: Dict, ef: Set, profile_override: Optional[Dict] = None) -> CoreSearchResult:
        return await execute_core_search(
            search_input=CoreSearchInput(raw_fields=rf, explicit_fields=ef),
            mode=mode,
            user_profile=profile_override if profile_override is not None else user_profile,
            user_preferences=user_preferences,
            limit=limit,
            thread_id=thread_id,
            exclude_ids=exclude_ids if exclude_ids else None,
            use_profile_fallback=use_profile_fallback,
        )

    result = await _run(raw_fields, explicit_fields)
    if result.success and result.companies:
        return result

    target_role = raw_fields.get("target_role")
    target_industry = raw_fields.get("target_industry")
    skills = raw_fields.get("skills")

    # Retry A: drop industry
    if not result.companies and target_industry and (target_role or skills):
        raw_a = {k: v for k, v in raw_fields.items() if k != "target_industry"}
        profile_a = _scrub_profile(["target_industry"])
        result = await _run(raw_a, explicit_fields - {"target_industry"}, profile_a)
        if result.success and result.companies:
            result.dropped_fields = ["target_industry"]
            return result

    # Retry B: drop industry + skills
    if not result.companies and skills and target_role:
        raw_b = {k: v for k, v in raw_fields.items() if k not in ("target_industry", "skills")}
        profile_b = _scrub_profile(["target_industry", "skills"])
        result = await _run(raw_b, explicit_fields - {"target_industry", "skills"}, profile_b)
        if result.success and result.companies:
            result.dropped_fields = ["target_industry", "skills"]
            return result

    # Retry C: drop role + skills, keep industry
    if not result.companies and target_industry and target_role:
        raw_c = {k: v for k, v in raw_fields.items() if k not in ("target_role", "skills")}
        profile_c = _scrub_profile(["target_role", "skills"])
        result = await _run(raw_c, explicit_fields - {"target_role", "skills"}, profile_c)
        if result.success and result.companies:
            result.dropped_fields = ["target_role", "skills"]

    return result


async def _execute_core_search_impl(
    search_input: CoreSearchInput,
    mode: Literal["chat", "browse"],
    user_profile: Optional[Dict] = None,
    user_preferences: Optional[List[Dict[str, Any]]] = None,
    limit: int = 10,
    thread_id: str = "unknown",
    exclude_ids: Optional[Set[str]] = None,
    use_profile_fallback: bool = True,
) -> CoreSearchResult:
    """Inner implementation; wrapped by execute_core_search with 15s timeout (Story 9)."""
    start_time = time.time()
    explicit_fields = search_input.explicit_fields or set()

    # Auto-fetch user_preferences when caller didn't provide them (e.g. /browse).
    # Chat already passes them; this closes the parity gap.
    if user_preferences is None and user_profile and user_profile.get("user_id"):
        try:
            from utils.db_auth import get_user_preferences
            user_preferences = await get_user_preferences(user_profile["user_id"])
        except Exception as e:  # noqa: BLE001
            logger.debug("[%s] Auto-fetch user_preferences failed: %s", thread_id, e)

    logger.debug(f"[{thread_id}] CORE SEARCH: mode={mode} explicit={list(explicit_fields)}")

    try:
        # ============================================================
        # STEP 1: Get normalized fields (avoid double-normalization)
        # Both /chat and /browse take the raw_fields path since neither
        # sets search_input.normalized_fields. L1 runs for both endpoints.
        # ============================================================
        if search_input.normalized_fields is not None:
            # PRE-NORMALIZED path (unused by current callers, reserved for future)
            normalized_fields = search_input.normalized_fields
            normalized_keys = search_input.normalized_keys or {}
            logger.debug(f"[{thread_id}] Using pre-normalized fields (skip L1): {list(normalized_fields.keys())}")

            if search_input.normalized_context is None:
                from services.search.normalized_context import NormalizedContext, TaggedField, FieldSource
                search_input.normalized_context = NormalizedContext(
                    mode=mode,
                    thread_id=thread_id,
                    industry=TaggedField(
                        value=normalized_fields.get("target_industry"),
                        source=FieldSource.EXPLICIT if "target_industry" in explicit_fields else FieldSource.PROFILE,
                    ),
                    location=TaggedField(
                        value=normalized_fields.get("location"),
                        source=FieldSource.EXPLICIT if "location" in explicit_fields else FieldSource.PROFILE,
                    ),
                    role=TaggedField(
                        value=normalized_fields.get("target_role") or normalized_fields.get("current_role"),
                        source=FieldSource.EXPLICIT if "target_role" in explicit_fields else FieldSource.PROFILE,
                    ),
                    normalized_keys=normalized_keys,
                    explicit_fields=explicit_fields,
                )
        else:
            # RAW FIELDS path — used by both /chat and /browse
            from services.search.normalizer import normalize as l1_normalize

            logger.debug(f"[{thread_id}] L1 normalize: mode={mode}, raw_fields={list((search_input.raw_fields or {}).keys())}")
            normalized_context = await l1_normalize(
                mode=mode,
                raw_fields=search_input.raw_fields or {},
                user_profile=user_profile or {},
                explicit_fields=search_input.explicit_fields,
                thread_id=thread_id,
                use_profile_fallback=use_profile_fallback,
            )
            search_input.normalized_context = normalized_context
            normalized_fields = {
                k: v for k, v in {
                    "target_industry": normalized_context.industry.value if normalized_context.industry.value else None,
                    "current_role": normalized_context.role.value if normalized_context.role.value else None,
                    "target_skills": normalized_context.skills.value if normalized_context.skills.value else None,
                    "location": normalized_context.location.value if normalized_context.location.value else None,
                }.items() if v
            }
            normalized_keys = normalized_context.normalized_keys or {}
            logger.debug(f"[{thread_id}] L1-normalized ({mode}): {list(normalized_fields.keys())}")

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

        # STEPS 2.5/2.55/2.6 handled by Layer 1 normalizer (NormalizedContext).
        # Source profile_fallback_fields and transferable_industries from there.
        nc = search_input.normalized_context
        profile_fallback_fields = list(nc.profile_fallback_fields) if nc else []
        transferable_industry_names = list(nc.transferable_industries) if nc else []

        if profile_fallback_fields:
            logger.debug(f"[{thread_id}] Profile fallback fields (from L1): {profile_fallback_fields}")
        if transferable_industry_names:
            logger.debug(f"[{thread_id}] Transferable industries (from L1): {transferable_industry_names}")

        # ============================================================
        # STEP 3: Retrieve companies (shared logic) + Story 9 cache & timeout
        # ============================================================
        skip_cache = bool(exclude_ids)
        cache_key = "" if skip_cache else _search_cache_key(normalized_fields, normalized_keys, limit * 2, mode)
        now = time.time()
        retrieval = None
        if cache_key:
            if cache_key in _search_cache:
                cached_val, cached_ts = _search_cache[cache_key]
                if now - cached_ts < _CACHE_TTL_SECONDS:
                    retrieval = cached_val
                    logger.debug(f"[{thread_id}] Search cache HIT: {cache_key[:8]}")
        if skip_cache:
            logger.debug(f"[{thread_id}] Search cache SKIPPED: exclude_ids={len(exclude_ids)}")
        if retrieval is None:
            try:
                retrieval = await asyncio.wait_for(
                    _search_companies_core(
                        normalized_fields=normalized_fields,
                        normalized_keys=normalized_keys,
                        profile=user_profile,
                        limit=min(limit * 5, 250),
                        thread_id=thread_id,
                        mode=mode,
                        transferable_industry_names=transferable_industry_names,
                        normalized_context=search_input.normalized_context,
                        exclude_ids=exclude_ids,
                    ),
                    timeout=_RETRIEVAL_TIMEOUT,
                )
            except asyncio.TimeoutError:
                logger.error(f"[{thread_id}] Supabase search timed out after 10s")
                retrieval = CoreSearchRetrieval(companies=[], hard_filter_fields=[], soft_preferences={})
            if cache_key and retrieval.companies:
                _search_cache[cache_key] = (retrieval, now)
                if len(_search_cache) > _CACHE_MAX_ENTRIES:
                    expired = [k for k, (_, t) in _search_cache.items() if now - t > _CACHE_TTL_SECONDS]
                    for k in expired:
                        del _search_cache[k]

        # Extract companies and metadata from retrieval
        companies = retrieval.companies
        hard_filter_fields = retrieval.hard_filter_fields
        soft_preferences = retrieval.soft_preferences

        logger.debug(f"[{thread_id}] Retrieved {len(companies)} companies")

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
                        logger.debug(f"[{thread_id}] STEP 3.5: Normalized '{raw_role}' → '{profession_key}'")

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
                    logger.debug(
                        f"[{thread_id}] STEP 3.5: Graph ranking applied - "
                        f"{ranking_result.matched_count}/{len(companies)} matched"
                    )
            else:
                logger.debug(f"[{thread_id}] STEP 3.5: Graph ranking skipped - no profession_key")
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
            user_profile=user_profile,
        )
        final_companies = ranked.companies
        apply_now_distribution = compute_apply_now_distribution(final_companies)

        elapsed_time = time.time() - start_time
        logger.info(f"[{thread_id}] Core search complete: {len(final_companies)} companies in {elapsed_time:.2f}s")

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
                # Audit H2: signal-coverage aggregate so the frontend can render
                # a "limited match data" indicator when too many results are
                # ranked from partial signals.
                "signal_coverage": ranked.metadata.get("signal_coverage", {}),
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
    exclude_ids: Optional[Set[str]] = None,
) -> CoreSearchRetrieval:
    """
    Core company retrieval - used by both /chat and /browse.

    Layer 2 path: If normalized_context is provided, uses retrieve() for
    clean 3-path parallel retrieval. Falls back to legacy cascade otherwise.

    Returns:
        CoreSearchRetrieval with companies and metadata (hard_filter_fields, soft_preferences)
    """
    logger.debug(f"[{thread_id}] _search_companies_core: Starting retrieval")

    # ── Layer 2: retrieve() from NormalizedContext ──
    if normalized_context is None:
        logger.error(f"[{thread_id}] No NormalizedContext provided — cannot retrieve")
        return CoreSearchRetrieval(companies=[], hard_filter_fields=[], soft_preferences={})

    from services.search.retriever import retrieve

    try:
        companies = await retrieve(normalized_context, limit=limit, exclude_ids=exclude_ids, user_profile=profile)
        logger.debug(f"[{thread_id}] Layer 2 retrieve() returned {len(companies)} companies")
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
