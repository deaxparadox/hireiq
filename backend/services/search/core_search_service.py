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
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Literal, Set
import logging
import time

from config.settings import settings

logger = logging.getLogger(__name__)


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

    Contains companies with tier A/B/C, tier distribution, and metadata.
    """
    success: bool
    companies: List[Dict]
    tier_distribution: Dict[str, int]
    normalized_fields: Dict[str, Any]
    retrieval_metadata: Dict[str, Any]
    error: Optional[str] = None


def _compute_tier_distribution(companies: List[Dict]) -> Dict[str, int]:
    """Compute tier distribution from companies list."""
    distribution = {"A": 0, "B": 0, "C": 0}
    for company in companies:
        tier = company.get("tier", "C")
        if tier in distribution:
            distribution[tier] += 1
    return distribution


def _compare_tiering_results(
    path_a_result: List[Dict],
    path_b_result: List[Dict],
    thread_id: str
) -> List[str]:
    """
    Compare tiering results between Path A (authority) and Path B (shadow).

    Guardrail 3 - Deterministic Comparison Contract:
    - Compare normalized outputs only
    - Ignore ordering noise
    - Ignore metadata timestamps
    - Compare: company_id, tier, matching_job_ids

    Returns list of material differences found.
    One diff = one log entry (no noise, no summaries).
    """
    diffs = []

    # Build lookup by company_id (ignore ordering - G3)
    path_a_by_id = {
        c.get("company_id") or c.get("id"): c
        for c in path_a_result
    }
    path_b_by_id = {
        c.get("company_id") or c.get("id"): c
        for c in path_b_result
    }

    # Compare companies present in both paths
    for company_id, a_company in path_a_by_id.items():
        b_company = path_b_by_id.get(company_id)
        if not b_company:
            # Company in A but not in B (material diff)
            name = a_company.get("name", company_id)
            diffs.append(f"MISSING_IN_B: {name} (id={company_id})")
            continue

        name = a_company.get("name", company_id)

        # Compare tier (material diff)
        tier_a = a_company.get("tier", "C")
        tier_b = b_company.get("tier", "C")
        if tier_a != tier_b:
            diffs.append(f"TIER_MISMATCH: {name} A={tier_a} B={tier_b}")

        # Compare matching_job_ids (G3: compare IDs, not counts)
        def extract_job_ids(company: Dict) -> set:
            jobs = company.get("matching_jobs", [])
            if isinstance(jobs, list):
                return {j.get("id") or j.get("job_id") for j in jobs if isinstance(j, dict)}
            return set()

        jobs_a = extract_job_ids(a_company)
        jobs_b = extract_job_ids(b_company)

        if jobs_a != jobs_b:
            only_in_a = jobs_a - jobs_b
            only_in_b = jobs_b - jobs_a
            if only_in_a or only_in_b:
                diffs.append(f"JOB_MISMATCH: {name} only_in_A={len(only_in_a)} only_in_B={len(only_in_b)}")

    # Check for companies in B but not in A (material diff)
    for company_id in path_b_by_id:
        if company_id not in path_a_by_id:
            name = path_b_by_id[company_id].get("name", company_id)
            diffs.append(f"MISSING_IN_A: {name} (id={company_id})")

    return diffs


async def execute_core_search(
    search_input: CoreSearchInput,
    mode: Literal["chat", "browse"],
    user_profile: Optional[Dict] = None,
    limit: int = 10,
    thread_id: str = "unknown"
) -> CoreSearchResult:
    """
    Unified search pipeline for both /chat and /browse.

    CRITICAL: This is the single source of truth for search + tiering.
    Both endpoints MUST use this function to ensure consistency.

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
        # ============================================================
        profile = user_profile or {}

        # target_role: extracted > profile.target_role > profile.current_role
        if not query_context.get("target_role"):
            profile_role = profile.get("target_role") or profile.get("current_role")
            if profile_role:
                query_context["target_role"] = profile_role
                logger.info(f"[{thread_id}] 📋 Profile fallback: target_role = {profile_role}")

        # profession: extracted > profile.profession
        if not query_context.get("profession"):
            profile_profession = profile.get("profession")
            if profile_profession:
                query_context["profession"] = profile_profession
                logger.info(f"[{thread_id}] 📋 Profile fallback: profession = {profile_profession}")

        # skills: extracted > profile.skills
        if not query_context.get("skills"):
            profile_skills = profile.get("skills", [])
            if profile_skills:
                query_context["skills"] = profile_skills
                logger.info(f"[{thread_id}] 📋 Profile fallback: skills = {len(profile_skills)} skills")

        # career_level: extracted > profile.career_level
        if not query_context.get("career_level"):
            profile_level = profile.get("career_level")
            if profile_level:
                query_context["career_level"] = profile_level
                logger.info(f"[{thread_id}] 📋 Profile fallback: career_level = {profile_level}")

        logger.info(f"[{thread_id}] Query context built: {list(query_context.keys())}")

        # ============================================================
        # STEP 3: Retrieve companies (shared logic)
        # This uses the SAME multi-strategy cascade for both modes
        # ============================================================
        retrieval = await _search_companies_core(
            normalized_fields=normalized_fields,
            normalized_keys=normalized_keys,
            profile=user_profile,
            limit=limit * 2,  # Over-fetch for tiering
            thread_id=thread_id,
            mode=mode
        )

        # Extract companies and metadata from retrieval
        companies = retrieval.companies
        hard_filter_fields = retrieval.hard_filter_fields
        soft_preferences = retrieval.soft_preferences

        logger.info(f"[{thread_id}] Retrieved {len(companies)} companies")

        # ============================================================
        # STEP 4: Tier using Path A (ALWAYS authoritative)
        # Shadow mode: Path B observes and logs diffs only
        #
        # GUARDRAILS (Step 4 of Tiering Consolidation):
        # - G1: Path A = authority, Path B = observer (no user impact)
        # - G2: Flag at service boundary only (not in workflow nodes)
        # - G3: Deterministic comparison (company_id, tier, job_ids)
        # - G4: Shadow receives deep copy (zero mutation)
        # - G5: Shadow errors = telemetry only (fail-closed)
        # ============================================================
        from graph.components.search.utils import get_supabase_client
        from services.search.job_matching_service import (
            compute_tier_with_job_matching,
            validate_tiered_companies,
            sort_by_tier_then_score
        )
        import copy

        supabase_client, client_error = get_supabase_client()

        if supabase_client and companies:
            # ============================================================
            # PATH A: AUTHORITATIVE (always runs, users see this result)
            # ============================================================
            tiered_companies = await compute_tier_with_job_matching(
                companies=companies,
                query_context=query_context,  # Includes _explicit_fields
                client=supabase_client,
                thread_id=thread_id
            )

            # ============================================================
            # PATH B: SHADOW MODE (observes and logs only, never affects users)
            # ============================================================
            if settings.enable_tiering_shadow:
                try:
                    from services.tiering.company_tiering_service import CompanyTieringService

                    # G4: Deep copy inputs to prevent any mutation
                    shadow_companies = copy.deepcopy(companies)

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
                        "user_profile": copy.deepcopy(user_profile) if user_profile else None,
                    }

                    tiering_service = CompanyTieringService()
                    shadow_result = await tiering_service.compute_company_tiers(
                        companies=shadow_companies,
                        matching_context=matching_context,
                        explicit_fields=set(explicit_fields) if explicit_fields else None,
                        max_companies=len(shadow_companies)
                    )

                    # G3: Compare and log material differences
                    diffs = _compare_tiering_results(tiered_companies, shadow_result, thread_id)
                    if diffs:
                        logger.warning(f"[{thread_id}] ⚠️ TIERING_SHADOW_DIFF: {len(diffs)} differences")
                        for diff in diffs:  # Log all diffs (one diff = one log)
                            logger.warning(f"[{thread_id}]   {diff}")
                    else:
                        logger.info(f"[{thread_id}] ✅ TIERING_SHADOW_PARITY: Path A and B identical")

                except Exception as shadow_error:
                    # G5: Fail-closed - shadow errors are telemetry only
                    # Never affect Path A result, never retry, never switch authority
                    logger.error(f"[{thread_id}] ❌ TIERING_SHADOW_ERROR (non-fatal): {shadow_error}")

            # Validate all companies have tier + reason (AC4 guardrail)
            validate_tiered_companies(tiered_companies)

            # Sort by tier (A > B > C) then by score - SAME for both modes
            tiered_companies = sort_by_tier_then_score(tiered_companies)
        else:
            # Fallback: no tiering available
            tiered_companies = companies
            for c in tiered_companies:
                if "tier" not in c:
                    c["tier"] = "C"
                    c["tier_reason"] = "Tiering unavailable"
            logger.warning(f"[{thread_id}] Tiering unavailable: {client_error}")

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

        # Apply limit
        final_companies = tiered_companies[:limit]

        # Compute tier distribution
        tier_distribution = _compute_tier_distribution(final_companies)

        elapsed_time = time.time() - start_time
        logger.info(f"[{thread_id}] Core search complete in {elapsed_time:.2f}s")
        logger.info(f"[{thread_id}] Tier distribution: A={tier_distribution['A']}, B={tier_distribution['B']}, C={tier_distribution['C']}")

        return CoreSearchResult(
            success=True,
            companies=final_companies,
            tier_distribution=tier_distribution,
            normalized_fields=normalized_fields,
            retrieval_metadata={
                "mode": mode,
                "explicit_fields": list(explicit_fields),
                "hard_filter_fields": hard_filter_fields,
                "soft_preferences": soft_preferences,
                "total_before_limit": len(tiered_companies),
                "processing_time": elapsed_time
            }
        )

    except Exception as e:
        logger.error(f"[{thread_id}] Core search failed: {e}", exc_info=True)
        return CoreSearchResult(
            success=False,
            companies=[],
            tier_distribution={"A": 0, "B": 0, "C": 0},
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
    mode: str
) -> CoreSearchRetrieval:
    """
    Core company retrieval - used by both /chat and /browse.

    This is the SHARED multi-strategy search cascade:
    1. Exact match on industry_key
    2. Fuzzy match on industry labels
    3. Semantic search (if pgvector available)
    4. LLM grounded search (fallback - skipped for browse mode)

    CRITICAL: This function uses the SAME scoring logic for both modes.
    The only difference is that LLM fallback may be skipped for browse.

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

    except Exception as e:
        logger.error(f"[{thread_id}] Search retrieval failed: {e}", exc_info=True)
        return CoreSearchRetrieval(companies=[], hard_filter_fields=hard_filter_fields, soft_preferences=soft_preferences)


# ============================================================
# Singleton instance for convenience
# ============================================================
_core_search_service = None


def get_core_search_service():
    """Get singleton marker (service is stateless, this is for consistency)."""
    return "core_search_service"
