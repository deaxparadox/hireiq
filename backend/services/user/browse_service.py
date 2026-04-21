# backend/services/browse_service.py
"""
Browse Service - Company Discovery and Retrieval

UPDATED (2025-01-06): Now uses UNIFIED core_search_service.py.

Architecture:
- Retrieval + Scoring + Tiering: core_search_service.py (SAME as /chat)
- Enrichment: Browse-specific post-processing
- Input Shaping: UI filters → explicit_fields (MUST constraints)

CRITICAL: Both /chat and /browse now call execute_core_search().
This is the SINGLE source of truth for search + tiering.
No forked retrieval/scoring chains.

Differences between modes:
- /chat: explicit_fields from extraction (user said it in query)
- /browse: explicit_fields from UI selection (user clicked it)
- Profile fallback merge happens in core_search_service.py (single place)

Usage:
    service = BrowseService()
    result = await service.browse_companies(
        limit=10,
        sort="best_match",
        industry="fintech",
        search=None,
        user_profile={"skills": ["Python"], "target_industry": "Finance"},
        enrich=False
    )
    # result.success, result.companies, result.apply_now_distribution, etc.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Tuple, Set
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

# UNIFIED SEARCH: Single source of truth
from services.search.core_search_service import execute_core_search, CoreSearchInput

logger = logging.getLogger(__name__)


# ============================================
# EXPLICIT FIELDS HELPER (for MUST constraints)
# ============================================

def _build_browse_explicitness(
    ui_filters: Dict[str, Any],
    user_profile: Dict[str, Any]
) -> Tuple[Dict[str, Any], Set[str]]:
    """
    Build raw_fields and explicit_fields for /browse endpoint.

    Rules:
    - UI-selected filter → EXPLICIT (MUST constraint for tiering)
    - Profile-derived field → NOT explicit (PREFER, for scoring boost only)

    Covers ALL constraint fields:
    - industry, location, role, skills, visa, career_level, languages, work_arrangement

    Args:
        ui_filters: Dict of UI-selected filters (industry, location, search, etc.)
        user_profile: User's profile data

    Returns:
        Tuple of (raw_fields dict, explicit_fields set)
    """
    raw_fields: Dict[str, Any] = {}
    explicit_fields: Set[str] = set()

    # ============================================================
    # FIELD MAPPING: UI filter key → (query_context key, profile fallback key)
    # ============================================================
    FIELD_MAPPINGS = {
        # UI filter key: (query_context key, profile fallback key)
        "industry": ("target_industry", "target_industry"),
        "location": ("location", "target_location"),
        "role": ("target_role", "target_role"),
        "skills": ("skills", "skills"),
        # Story 6: align profile key name with persisted schema.
        "visa": ("visa_sponsorship", "visa_sponsorship_required"),
        "career_level": ("career_level", "career_level"),
        "languages": ("languages", "working_languages"),
        "work_arrangement": ("work_arrangement", "remote_preference"),
        "search": ("search_query", None),  # No profile fallback for search
    }

    for ui_key, (field_name, profile_key) in FIELD_MAPPINGS.items():
        ui_value = ui_filters.get(ui_key)

        if ui_value:
            # UI-selected → EXPLICIT (MUST constraint)
            raw_fields[field_name] = ui_value
            explicit_fields.add(field_name)
        elif profile_key and user_profile.get(profile_key):
            # Profile-derived → NOT explicit (PREFER only)
            raw_fields[field_name] = user_profile.get(profile_key)
            # NOT added to explicit_fields - will be used for scoring boost only

    return raw_fields, explicit_fields


@dataclass
class BrowseResult:
    """
    Typed result from browse service.

    Provides a clean contract for browse output that endpoints
    can use to build responses.
    """
    success: bool

    # Companies data
    companies: List[Dict[str, Any]] = field(default_factory=list)
    total: int = 0

    # Sprint 3b Story 1: role_match / skills_match counts (no Tier A/B/C in API)
    apply_now_distribution: Dict[str, int] = field(default_factory=dict)

    # Metadata
    enriched: bool = False
    normalized_term: Optional[str] = None
    industry_key: Optional[str] = None
    retrieval_method: str = "default"  # "key_based", "label_fallback", "default"

    # Scoring metadata
    score_range: Optional[Tuple[int, int]] = None  # (min_score, max_score)

    # Processing info
    processing_time: float = 0.0
    error_id: Optional[str] = None


class BrowseService:
    """
    Stateless browse service for company discovery.

    All inputs are explicit parameters, and the result is a typed
    BrowseResult object. No external state is mutated.
    """

    def __init__(self):
        self._initialized = True

    async def browse_companies(
        self,
        limit: int = 10,
        sort: str = "best_match",
        industry: Optional[str] = None,
        search: Optional[str] = None,
        user_profile: Optional[Dict[str, Any]] = None,
            enrich: bool = False,
        user_id: Optional[str] = None,
        enrichment_cache: Optional[Any] = None,
    ) -> BrowseResult:
        """
        Browse companies using UNIFIED core_search_service.

        UPDATED (2025-01-06): Now uses same retrieval + scoring + tiering as /chat.
        Single source of truth: execute_core_search().

        Architecture:
        - Input Shaping: UI filters → explicit_fields (MUST constraints)
        - Retrieval + Scoring + Tiering: core_search_service.py (SAME as /chat)
        - Enrichment: Browse-specific post-processing

        Key difference from /chat:
        - /chat: explicit_fields from extraction (what user said)
        - /browse: explicit_fields from UI selection (what user clicked)

        Args:
            limit: Max companies to return
            sort: Sort mode - 'best_match', 'trending', 'newest'
            industry: Filter by industry category
            search: Search query for company name/description
            user_profile: User profile for personalized scoring
            enrich: If True, run parallel LLM enrichment (legacy). Default False (Story 4 lazy browse).
            user_id: User ID for enrichment
            enrichment_cache: Optional cache for enrichment

        Returns:
            BrowseResult with companies and metadata
        """
        from datetime import datetime

        start_time = datetime.now()
        thread_id = f"browse_{user_id or 'anon'}"

        logger.info(f"🔍 BrowseService.browse_companies called (UNIFIED core_search_service)")
        logger.info(f"   - Params: limit={limit}, sort={sort}, industry={industry}, search={search}, enrich={enrich}")

        try:
            # ============================================================
            # STEP 1: Build raw_fields and explicit_fields for /browse
            # UI-selected filters → EXPLICIT (MUST constraints)
            # Profile-derived fields → NOT explicit (PREFER, for scoring)
            # ============================================================
            ui_filters = {
                "industry": industry,
                "search": search,
                "sort": sort,
            }

            raw_fields, explicit_fields = _build_browse_explicitness(
                ui_filters=ui_filters,
                user_profile=user_profile or {}
            )

            logger.info(f"[{thread_id}] Raw fields: {list(raw_fields.keys())}")
            logger.info(f"[{thread_id}] Explicit fields (MUST): {explicit_fields}")

            # ============================================================
            # STEP 1.5: Layer 1 — produce NormalizedContext (non-breaking)
            # ============================================================
            normalized_context = None
            try:
                from services.search.normalizer import normalize as l1_normalize

                normalized_context = await l1_normalize(
                    mode="browse",
                    raw_fields=raw_fields,
                    user_profile=user_profile or {},
                    explicit_fields=explicit_fields,
                    thread_id=thread_id,
                )
                logger.info(
                    f"[{thread_id}] L1 NormalizedContext: industry={normalized_context.industry.value}, "
                    f"role={normalized_context.role.value}, pfb={normalized_context.profile_fallback_fields}"
                )
            except Exception as e:
                logger.warning(f"[{thread_id}] L1 normalize() failed (non-breaking): {e}")

            # ============================================================
            # STEP 2: Call UNIFIED search pipeline
            # SAME function as /chat - single source of truth
            # Profile fallback merge happens inside core_search_service
            # ============================================================
            search_input = CoreSearchInput(
                raw_fields=raw_fields,
                explicit_fields=explicit_fields,
                normalized_context=normalized_context,
            )

            result = await execute_core_search(
                search_input=search_input,
                mode="browse",
                user_profile=user_profile,
                limit=limit,
                thread_id=thread_id
            )

            if not result.success:
                logger.error(f"[{thread_id}] Core search failed: {result.error}")
                return BrowseResult(success=False, error_id=result.error or "search_failed")

            tiered_companies = result.companies
            apply_now_distribution = result.apply_now_distribution

            logger.info(
                f"[{thread_id}] Core search returned {len(tiered_companies)} companies "
                f"(role_match={apply_now_distribution.get('role_match', 0)}, "
                f"skills_match={apply_now_distribution.get('skills_match', 0)})"
            )

            # ============================================================
            # STEP 3: Enrichment — Sprint 3b Story 4 lazy browse default
            # - enrich=True: legacy parallel LLM (expensive)
            # - enrich=False: local match_percentage + matching_skills only (no LLM)
            # ============================================================
            should_llm_enrich = enrich and user_id and user_profile
            if should_llm_enrich and tiered_companies:
                tiered_companies = await self._apply_enrichment(
                    companies=tiered_companies,
                    user_profile=user_profile,
                    user_id=user_id,
                    enrichment_cache=enrichment_cache
                )
            elif tiered_companies:
                from services.enrichment.company_enrichment_service import CompanyEnrichmentService

                tiered_companies = CompanyEnrichmentService.get_basic_scores(
                    tiered_companies,
                    user_profile if user_profile else None,
                )

            # ============================================================
            # STEP 4: Transform to frontend format
            # ============================================================
            transformed_companies = self._transform_companies(
                companies=tiered_companies,
                company_scores={},  # Scoring now done in core_search_service
                sort=sort
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            # Extract normalized term from result metadata
            normalized_term = result.normalized_fields.get("target_industry")
            industry_key = result.retrieval_metadata.get("industry_key")

            return BrowseResult(
                success=True,
                companies=transformed_companies,
                total=len(transformed_companies),
                apply_now_distribution=apply_now_distribution,
                enriched=should_llm_enrich,
                normalized_term=normalized_term,
                industry_key=industry_key,
                retrieval_method="unified_core_search",
                score_range=None,
                processing_time=processing_time
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; browse should degrade only on expected transport/shape errors.
            logger.exception("BrowseService.browse_companies failed")
            import traceback
            traceback.print_exc()
            return BrowseResult(
                success=False,
                error_id=str(e)
            )

    async def _apply_enrichment(
        self,
        companies: List[Dict[str, Any]],
        user_profile: Dict[str, Any],
        user_id: str,
        enrichment_cache: Optional[Any] = None
    ) -> List[Dict[str, Any]]:
        """Apply LLM enrichment to companies."""
        from services.enrichment.company_enrichment_service import CompanyEnrichmentService

        logger.info(f"✨ Starting enrichment for {len(companies)} companies")
        enrichment_service = CompanyEnrichmentService()

        try:
            enriched = await enrichment_service.enrich_companies_for_browse(
                companies=companies,
                user_profile=user_profile,
                target_role=user_profile.get("target_role"),
                user_id=user_id,
                cache=enrichment_cache
            )
            logger.info(f"✅ Enrichment complete: {len(enriched)} companies enriched")
            return enriched
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Enrichment is best-effort; suppress expected transport/shape failures.
            logger.exception("❌ Enrichment failed")
            return companies  # Graceful degradation

    def _transform_companies(
        self,
        companies: List[Dict[str, Any]],
        company_scores: Dict[str, int],
        sort: str
    ) -> List[Dict[str, Any]]:
        """Transform companies to frontend-friendly format."""

        transformed = []
        for idx, c in enumerate(companies):
            # Preserve company_id from core_search_service, fallback to id
            company_id = c.get("company_id") or c.get("id")
            match_score = company_scores.get(company_id, 0) if company_scores else None

            # Sprint 3b Story 1: public browse payload uses match_quality (no `tier` key)
            tier_internal = c.get("tier", "C")
            tier_reason = c.get("tier_reason", "")
            match_quality = c.get("match_quality")
            if not match_quality and tier_internal == "A":
                match_quality = "role_match"
            elif not match_quality and tier_internal == "B":
                match_quality = "skills_match"

            transformed.append({
                "id": company_id,
                "company_id": company_id,  # Required for frontend save button
                "name": c.get("name"),
                "industry": c.get("industry"),
                "categories": c.get("categories", []),
                "location": c.get("location"),
                "location_data": c.get("location_data", []),
                "description": c.get("description"),
                "website": c.get("website"),
                "open_job_count": c.get("open_job_count", 0),
                "salary_range": c.get("salary_range"),
                "is_trending": sort == 'trending' and idx < 3,
                "is_new": sort == 'newest' and idx < 5,
                "match_score": match_score,
                # Apply Now fields (aligned with /chat panel after sanitization)
                "match_quality": match_quality,
                "tier_reason": tier_reason,
                "has_matching_jobs": c.get("has_matching_jobs", tier_internal in ("A", "B")),
                "matching_job_count": c.get("matching_job_count", 0),  # DEPRECATED
                "matching_jobs": c.get("matching_jobs", []),
                "has_open_jobs": c.get("has_open_jobs", c.get("open_job_count", 0) > 0),  # Required for TierBadge
                # Eligibility class job counts (GPT 5.2 - PREFERRED over matching_job_count)
                "role_match_job_count": c.get("role_match_job_count", 0),
                "skills_match_job_count": c.get("skills_match_job_count", 0),
                "jobs_by_class": c.get("jobs_by_class", {"A": [], "B": []}),
                # Enrichment fields
                "match_reasons": c.get("match_reasons"),
                "positioning_advice": c.get("positioning_advice"),
                "career_intelligence": c.get("career_intelligence"),
                "skill_match_score": c.get("skill_match_score"),
                "industry_fit_score": c.get("industry_fit_score"),
                "overall_career_score": c.get("overall_career_score"),
                "key_insights": c.get("key_insights"),
                # Graph ranking fields (Week 1 - ontology-powered P→I traversal)
                "graph_score": c.get("graph_score"),
                "graph_why": c.get("graph_why"),
                # Sprint 3b Story 2 / 4 — scoring + lazy browse
                "composite_score": c.get("composite_score"),
                "score_breakdown": c.get("score_breakdown"),
                "match_percentage": c.get("match_percentage"),
                "matching_skills": c.get("matching_skills") or [],
                # Sprint 2c display fields
                "logo_url": c.get("logo_url"),
                "company_type": c.get("company_type"),
                "founded_year": c.get("founded_year"),
                "specialties": c.get("specialties"),
                "employees_min": c.get("employees_min"),
                "employees_max": c.get("employees_max"),
                "funding_stage": c.get("funding_stage"),
                "social_url": c.get("social_url"),
                # HS-2: Intent scoring fields
                "intent_grade": c.get("intent_grade"),
                "intent_score": c.get("intent_score"),
                "intent_signals": c.get("intent_signals"),
                # Ranker provenance fields (TierBadge, action recs)
                "agent_action": c.get("agent_action"),
                "tier_c_fallback": c.get("tier_c_fallback"),
                "is_verified": c.get("is_verified"),
                "source": c.get("source"),
                "origin": c.get("origin"),
                "relevance_score": c.get("relevance_score"),
            })

        return transformed


# Singleton instance
_browse_service: Optional[BrowseService] = None


def get_browse_service() -> BrowseService:
    """Get or create the browse service singleton."""
    global _browse_service
    if _browse_service is None:
        _browse_service = BrowseService()
    return _browse_service
