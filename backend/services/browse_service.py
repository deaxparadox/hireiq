# backend/services/browse_service.py
"""
Browse Service - Company Discovery and Retrieval

Provides a stateless interface for browsing companies with:
- Ontology-based key retrieval (same as chat endpoint)
- Key-based and label-based fallback retrieval
- User profile-based match scoring
- Quality filtering and tier assignment

Architecture:
- Service: Takes explicit inputs, returns typed BrowseResult (stateless)
- Endpoint: Thin wrapper that calls service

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
from typing import Dict, Any, List, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


# ============================================
# SCORING CONFIGURATION
# ============================================

# Score weights for match calculation
SCORE_WEIGHTS = {
    "industry_match": 30,
    "industry_description": 15,
    "skill_match": 5,
    "target_role_match": 20,
    "target_role_keyword": 5,
    "current_role_keyword": 3,
    "career_goal_keyword": 5,
    "career_goal_name": 10,
    "location_match": 15,
}

# Quality thresholds
MIN_SCORE_THRESHOLD = 15  # At least some meaningful match
IDEAL_SCORE_THRESHOLD = 40  # Good match score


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
        Browse companies with ontology-based retrieval and scoring.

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

        logger.info(f"🔍 BrowseService.browse_companies called")
        logger.info(f"   - Params: limit={limit}, sort={sort}, industry={industry}, search={search}, enrich={enrich}")

        try:
            # Import dependencies
            from utils.db_auth import db_auth_manager
            from core.ontology_cache import get_ontology_cache

            if not db_auth_manager.is_available():
                return BrowseResult(
                    success=False,
                    error_id="database_unavailable"
                )

            ontology_cache = get_ontology_cache()

            # Step 1: Normalize search/industry term
            industry_key, normalized_term, normalization_metadata = self._normalize_search_term(
                search=search,
                industry=industry,
                ontology_cache=ontology_cache
            )

            # Step 2: Retrieve companies (key-based or label fallback)
            filtered_companies, retrieval_method = await self._retrieve_companies(
                industry_key=industry_key,
                normalized_term=normalized_term,
                term_to_normalize=search or industry,
                ontology_cache=ontology_cache,
                db_manager=db_auth_manager,
                limit=limit,
                sort=sort,
                user_profile=user_profile
            )

            # Step 3: Apply best_match scoring if applicable
            company_scores = {}
            score_range = None
            if sort == 'best_match' and user_profile:
                filtered_companies, company_scores, score_range = self._apply_match_scoring(
                    companies=filtered_companies,
                    user_profile=user_profile
                )

            # Step 4: Apply enrichment if enabled
            should_enrich = enrich and user_id and user_profile
            if should_enrich and filtered_companies:
                filtered_companies = await self._apply_enrichment(
                    companies=filtered_companies,
                    user_profile=user_profile,
                    user_id=user_id,
                    enrichment_cache=enrichment_cache
                )

            # Step 5: Transform to frontend format
            companies = self._transform_companies(
                companies=filtered_companies,
                company_scores=company_scores,
                sort=sort
            )

            # Step 6: Apply tier assignment
            tiered_companies, tier_distribution = await self._apply_tiering(
                companies=companies,
                search=search,
                industry=industry,
                sort=sort,
                normalized_term=normalized_term,
                user_profile=user_profile,
                limit=limit
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            return BrowseResult(
                success=True,
                companies=tiered_companies,
                total=len(tiered_companies),
                tier_distribution=tier_distribution,
                enriched=should_enrich,
                normalized_term=normalized_term,
                industry_key=industry_key,
                retrieval_method=retrieval_method,
                score_range=score_range,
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

    def _normalize_search_term(
        self,
        search: Optional[str],
        industry: Optional[str],
        ontology_cache: Any
    ) -> Tuple[Optional[str], Optional[str], Dict[str, Any]]:
        """
        Normalize search/industry term using ontology cache.

        Returns:
            Tuple of (industry_key, normalized_term, metadata)
        """
        industry_key = None
        normalized_term = None
        normalization_metadata = {}

        term_to_normalize = search or industry
        if term_to_normalize:
            normalized_term, normalization_metadata = ontology_cache.normalize_term(
                term_to_normalize.strip(), "industry"
            )
            industry_key = normalization_metadata.get("key")

            if industry_key:
                logger.info(f"🔑 BROWSE: Normalized '{term_to_normalize}' → key='{industry_key}' "
                           f"(confidence={normalization_metadata.get('confidence', 0):.2f})")
            else:
                logger.info(f"⚠️ BROWSE: No industry_key found for '{term_to_normalize}', will use label fallback")

        return industry_key, normalized_term, normalization_metadata

    async def _retrieve_companies(
        self,
        industry_key: Optional[str],
        normalized_term: Optional[str],
        term_to_normalize: Optional[str],
        ontology_cache: Any,
        db_manager: Any,
        limit: int,
        sort: str,
        user_profile: Optional[Dict[str, Any]]
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Retrieve companies using key-based or label fallback.

        Returns:
            Tuple of (companies, retrieval_method)
        """
        retrieval_method = "default"
        filtered_companies = []

        # STAGE 1: KEY-BASED RETRIEVAL (primary path)
        if industry_key:
            key_query = db_manager.supabase.table('companies').select('*')
            key_query = key_query.eq('industry_key', industry_key)
            key_query = key_query.order('active_job_count', desc=True, nullsfirst=False)
            key_query = key_query.limit(limit * 3)

            key_result = key_query.execute()
            filtered_companies = key_result.data or []

            if filtered_companies:
                retrieval_method = "key_based"
                logger.info(f"🔑 BROWSE: KEY-BASED RETRIEVAL: {len(filtered_companies)} companies "
                           f"for industry_key='{industry_key}'")

        # STAGE 2: LABEL FALLBACK (only if key-based returns 0 results)
        if not filtered_companies and term_to_normalize:
            logger.info(f"📝 BROWSE: Key-based search returned 0, falling back to label search")
            retrieval_method = "label_fallback"

            db_labels = []
            if industry_key:
                db_labels = ontology_cache.get_db_label_terms(industry_key, "industry", limit=15)

            label_query = db_manager.supabase.table('companies').select('*')
            label_query = label_query.order('active_job_count', desc=True, nullsfirst=False)
            label_query = label_query.limit(limit * 5)

            label_result = label_query.execute()
            all_companies = label_result.data or []

            # Client-side filter using ontology labels + original term
            search_terms = [term_to_normalize.lower()]
            if normalized_term:
                search_terms.append(normalized_term.lower())
            search_terms.extend([label.lower() for label in db_labels])
            search_terms = list(set(search_terms))

            filtered_companies = [c for c in all_companies if self._matches_label(c, search_terms)]
            logger.info(f"📝 BROWSE: Label fallback matched {len(filtered_companies)} companies")

        # STAGE 3: DEFAULT (no search/industry filter)
        if not term_to_normalize:
            query = db_manager.supabase.table('companies').select('*')

            if sort == 'newest':
                query = query.order('created_at', desc=True)
            elif sort == 'trending':
                query = query.order('updated_at', desc=True)
            else:
                query = query.order('active_job_count', desc=True, nullsfirst=False)

            fetch_limit = limit * 3 if sort == 'best_match' and user_profile else limit
            query = query.limit(fetch_limit)
            result = query.execute()
            filtered_companies = result.data or []

        return filtered_companies, retrieval_method

    def _matches_label(self, company: Dict[str, Any], search_terms: List[str]) -> bool:
        """Check if company matches any of the search terms."""
        name = (company.get('name') or '').lower()
        description = (company.get('description') or '').lower()
        industries = company.get('industries') or []
        industries_text = ' '.join([str(i).lower() for i in industries if i])

        for term in search_terms:
            if term in name or term in description or term in industries_text:
                return True
        return False

    def _apply_match_scoring(
        self,
        companies: List[Dict[str, Any]],
        user_profile: Dict[str, Any]
    ) -> Tuple[List[Dict[str, Any]], Dict[str, int], Optional[Tuple[int, int]]]:
        """
        Apply best_match scoring based on user profile.

        Returns:
            Tuple of (filtered_companies, company_scores, score_range)
        """
        scored_companies = [(c, self._calculate_match_score(c, user_profile)) for c in companies]
        scored_companies.sort(key=lambda x: x[1], reverse=True)

        company_scores = {c.get('id'): score for c, score in scored_companies}

        # Log top scores
        if scored_companies:
            logger.info(f"   - Top 3 company scores:")
            for idx, (company, score) in enumerate(scored_companies[:3]):
                logger.info(f"     #{idx+1}: {company.get('name')} - Score: {score}")

        # Quality filtering
        quality_filtered = [c for c, score in scored_companies if score >= MIN_SCORE_THRESHOLD]
        high_quality_matches = [c for c, score in scored_companies if score >= IDEAL_SCORE_THRESHOLD]

        if len(high_quality_matches) >= 10:
            filtered_companies = high_quality_matches[:10]
        elif len(high_quality_matches) >= 8:
            filtered_companies = high_quality_matches
        elif len(quality_filtered) >= 10:
            filtered_companies = quality_filtered[:10]
        elif len(quality_filtered) >= 8:
            filtered_companies = quality_filtered
        else:
            filtered_companies = quality_filtered[:8]

        logger.info(f"   - Quality filtering: showing {len(filtered_companies)} companies")

        # Calculate score range
        score_range = None
        if filtered_companies:
            first_score = company_scores.get(filtered_companies[0].get('id'), 0)
            last_score = company_scores.get(filtered_companies[-1].get('id'), 0)
            score_range = (last_score, first_score)
            logger.info(f"   - Score range: {first_score} to {last_score}")

        return filtered_companies, company_scores, score_range

    def _calculate_match_score(self, company: Dict[str, Any], user_profile: Dict[str, Any]) -> int:
        """Calculate match score between user profile and company."""
        score = 0

        # Get user profile data
        user_skills = [s.lower() for s in (user_profile.get('skills') or [])]
        target_industry = (user_profile.get('target_industry') or '').lower()
        target_role = (user_profile.get('target_role') or '').lower()
        user_location = (user_profile.get('location') or '').lower()
        career_goal = (user_profile.get('career_goal') or '').lower()
        current_role = (user_profile.get('current_role') or '').lower()

        # Get company data
        company_industries = [i.lower() for i in (company.get('industries') or [])]
        company_description = (company.get('description') or '').lower()
        company_name = (company.get('name') or '').lower()
        company_locations = [loc.lower() for loc in (company.get('locations') or [])]
        company_location = (company.get('location') or '').lower()
        company_skills = [s.lower() for s in (company.get('required_skills') or [])]

        # Industry match (30 points)
        if target_industry:
            for comp_ind in company_industries:
                if target_industry in comp_ind or comp_ind in target_industry:
                    score += SCORE_WEIGHTS["industry_match"]
                    break
            if target_industry in company_description:
                score += SCORE_WEIGHTS["industry_description"]

        # Skills match (5 points per skill)
        for user_skill in user_skills:
            if user_skill in company_description:
                score += SCORE_WEIGHTS["skill_match"]
            for comp_skill in company_skills:
                if user_skill in comp_skill or comp_skill in user_skill:
                    score += SCORE_WEIGHTS["skill_match"]
                    break

        # Target role match (20 points)
        if target_role:
            if target_role in company_description:
                score += SCORE_WEIGHTS["target_role_match"]
            role_words = target_role.split()
            for word in role_words:
                if len(word) > 3 and word in company_description:
                    score += SCORE_WEIGHTS["target_role_keyword"]

        # Current role match (3 points per keyword)
        if current_role:
            role_words = current_role.split()
            for word in role_words:
                if len(word) > 3 and word in company_description:
                    score += SCORE_WEIGHTS["current_role_keyword"]

        # Career goal match (5/10 points)
        if career_goal:
            goal_words = career_goal.split()
            for word in goal_words:
                if len(word) > 4 and word in company_description:
                    score += SCORE_WEIGHTS["career_goal_keyword"]
                if len(word) > 4 and word in company_name:
                    score += SCORE_WEIGHTS["career_goal_name"]

        # Location match (15 points)
        if user_location:
            for comp_loc in company_locations:
                if user_location in comp_loc or comp_loc in user_location:
                    score += SCORE_WEIGHTS["location_match"]
                    break
            if user_location in company_location:
                score += SCORE_WEIGHTS["location_match"]

        return score

    async def _apply_enrichment(
        self,
        companies: List[Dict[str, Any]],
        user_profile: Dict[str, Any],
        user_id: str,
        enrichment_cache: Optional[Any] = None
    ) -> List[Dict[str, Any]]:
        """Apply LLM enrichment to companies."""
        from services.company_enrichment_service import CompanyEnrichmentService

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
            company_id = c.get("id")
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

            transformed.append({
                "id": company_id,
                "name": c.get("name"),
                "industry": c.get("industries", [None])[0] if c.get("industries") else None,
                "location": c.get("location") or (c.get("locations", [None])[0] if c.get("locations") else None),
                "description": c.get("description"),
                "website": c.get("website"),
                "size": employee_count_to_size_category(c.get("employee_count")),
                "company_type": c.get("company_type"),
                "founded": c.get("founded"),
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
            })

        return transformed

    async def _apply_tiering(
        self,
        companies: List[Dict[str, Any]],
        search: Optional[str],
        industry: Optional[str],
        sort: str,
        normalized_term: Optional[str],
        user_profile: Optional[Dict[str, Any]],
        limit: int
    ) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
        """Apply tier assignment to companies."""
        from services.company_tiering_service import compute_company_tiers, MatchingContext

        matching_context: MatchingContext = {
            "origin": "matches",
            "query": search,
            "intent": "browse_companies",
            "filters": {
                "industry": industry,
                "search": search,
                "sort": sort
            },
            "user_profile": user_profile if user_profile else {},
            "target_industry": normalized_term
        }

        tiered_companies = await compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            max_companies=limit
        )

        # Calculate tier distribution
        tier_a = sum(1 for c in tiered_companies if c.get("tier") == "A")
        tier_b = sum(1 for c in tiered_companies if c.get("tier") == "B")
        tier_c = sum(1 for c in tiered_companies if c.get("tier") == "C")

        tier_distribution = {"A": tier_a, "B": tier_b, "C": tier_c}
        logger.info(f"   - Tier distribution: A={tier_a}, B={tier_b}, C={tier_c}")

        return tiered_companies, tier_distribution


# Singleton instance
_browse_service: Optional[BrowseService] = None


def get_browse_service() -> BrowseService:
    """Get or create the browse service singleton."""
    global _browse_service
    if _browse_service is None:
        _browse_service = BrowseService()
    return _browse_service
