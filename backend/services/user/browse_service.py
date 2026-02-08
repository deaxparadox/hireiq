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
        enrich=True
    )
    # result.success, result.companies, result.tier_distribution, etc.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Tuple, Set
import logging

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
        "visa": ("visa_sponsorship", "visa_required"),
        "career_level": ("career_level", "career_level"),
        "languages": ("languages", "working_languages"),
        "work_arrangement": ("work_env_type", "work_env_type"),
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

    # Tier distribution
    tier_distribution: Dict[str, int] = field(default_factory=dict)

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
        enrich: bool = True,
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
            enrich: Whether to apply LLM enrichment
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
            # STEP 2: Call UNIFIED search pipeline
            # SAME function as /chat - single source of truth
            # Profile fallback merge happens inside core_search_service
            # ============================================================
            search_input = CoreSearchInput(
                raw_fields=raw_fields,
                explicit_fields=explicit_fields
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
            tier_distribution = result.tier_distribution

            logger.info(
                f"[{thread_id}] Core search returned {len(tiered_companies)} companies "
                f"(A={tier_distribution['A']}, B={tier_distribution['B']}, C={tier_distribution['C']})"
            )

            # ============================================================
            # STEP 3: Apply enrichment (browse-specific, optional)
            # ============================================================
            should_enrich = enrich and user_id and user_profile
            if should_enrich and tiered_companies:
                tiered_companies = await self._apply_enrichment(
                    companies=tiered_companies,
                    user_profile=user_profile,
                    user_id=user_id,
                    enrichment_cache=enrichment_cache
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
                tier_distribution=tier_distribution,
                enriched=should_enrich,
                normalized_term=normalized_term,
                industry_key=industry_key,
                retrieval_method="unified_core_search",
                score_range=None,
                processing_time=processing_time
            )

        except Exception as e:
            logger.error(f"BrowseService.browse_companies failed: {e}")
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
        except Exception as e:
            logger.error(f"❌ Enrichment failed: {e}")
            return companies  # Graceful degradation

    def _transform_companies(
        self,
        companies: List[Dict[str, Any]],
        company_scores: Dict[str, int],
        sort: str
    ) -> List[Dict[str, Any]]:
        """Transform companies to frontend-friendly format."""
        from main import employee_count_to_size_category

        transformed = []
        for idx, c in enumerate(companies):
            # Preserve company_id from core_search_service, fallback to id
            company_id = c.get("company_id") or c.get("id")
            match_score = company_scores.get(company_id, 0) if company_scores else None

            # Extract funding info
            funding_status = c.get("funding_status") or {}
            funding_type = funding_status.get("type") if isinstance(funding_status, dict) else None

            # Extract salary summary
            salary_ranges = c.get("salary_ranges") or {}
            salary_summary = None
            if isinstance(salary_ranges, dict) and salary_ranges:
                first_role = next(iter(salary_ranges.values()), {})
                if isinstance(first_role, dict) and first_role.get("min") and first_role.get("max"):
                    currency = first_role.get("currency", "USD")
                    salary_summary = f"{currency} {first_role['min']//1000}k-{first_role['max']//1000}k"

            # Preserve tier information from unified tiering
            tier = c.get("tier", "C")
            tier_reason = c.get("tier_reason", "")

            transformed.append({
                "id": company_id,
                "company_id": company_id,  # Required for frontend save button
                "name": c.get("name"),
                "industry": c.get("industries", [None])[0] if c.get("industries") else None,
                "location": c.get("location") or (c.get("locations", [None])[0] if c.get("locations") else None),
                "description": c.get("description"),
                "website": c.get("website"),
                "size": employee_count_to_size_category(c.get("employee_count")),
                "company_type": c.get("company_type"),
                "tech_stack": (c.get("tech_stack") or [])[:5],
                "perks": (c.get("perks") or [])[:4],
                "funding_type": funding_type,
                "salary_summary": salary_summary,
                "work_env_type": c.get("work_env_type"),
                "active_job_count": c.get("active_job_count"),
                "review_scores": c.get("review_scores"),
                "is_trending": sort == 'trending' and idx < 3,
                "is_new": sort == 'newest' and idx < 5,
                "match_score": match_score,
                # Tiering fields (critical for consistency with /chat)
                "tier": tier,
                "tier_reason": tier_reason,
                "has_matching_jobs": c.get("has_matching_jobs", tier == "A"),
                "matching_job_count": c.get("matching_job_count", 0),  # DEPRECATED
                "matching_jobs": c.get("matching_jobs", []),
                "has_open_jobs": c.get("has_open_jobs", c.get("active_job_count", 0) > 0),  # Required for TierBadge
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
                # Key columns
                "industry_key": c.get("industry_key"),
                "location_key": c.get("location_key"),
                "career_level_key": c.get("career_level_key"),
                "profession_keys": c.get("profession_keys"),
                "language_keys": c.get("language_keys"),
                "skill_ids": c.get("skill_ids"),
                # Graph ranking fields (Week 1 - ontology-powered P→I traversal)
                "graph_score": c.get("graph_score"),
                "graph_why": c.get("graph_why"),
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
