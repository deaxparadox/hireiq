"""
Company Enrichment Service

Centralizes company enrichment logic for reuse across chat workflow and browse endpoint.
Provides personalized insights via LLM calls with intelligent caching.

Key Features:
- Parallel processing: 10 companies enriched in 5-8s (vs 50-80s sequential)
- Cache integration: <100ms for warm cache hits (vs 500-800ms cold)
- Graceful degradation: Returns basic data if enrichment fails
- Code reuse: Shares logic with chat enrichment workflow

Enrichment Fields Generated:
- match_reasons (2 items): Why this company matches user profile
- positioning_advice (2-3 items): How to position yourself
- career_intelligence: Skill gaps, career paths, industry fit
- featured_job: Recommended role (if available)
"""

import asyncio
import copy
import logging
from typing import Any, Dict, List, Optional

from postgrest.exceptions import APIError as PostgrestAPIError
import httpx

from graph.components.enrichment.enrichment import _generate_match_reasons
from services.intelligence.positioning_advice_service import generate_positioning_advice_for_company
from services.intelligence.career_intelligence_service import compute_full_intelligence
from utils.enrichment_cache import EnrichmentCache

logger = logging.getLogger(__name__)


def build_enrichment_context(
    user_profile: Dict,
    current_message: str = "",
    extracted_fields: Optional[Dict] = None,
    search_params: Optional[Dict] = None,
) -> Dict:
    """
    Build consistent enrichment context for both /browse and /chat endpoints.

    This function ensures both endpoints pass the same context structure to
    _generate_match_reasons(), preventing the browse endpoint from producing
    generic fallback text due to missing profession_skills.

    Args:
        user_profile: User profile from database (with resume_skills, current_role, etc.)
        current_message: Current chat message (empty for browse)
        extracted_fields: Fields extracted from current message (empty for browse)
        search_params: Search parameters (empty for browse)

    Returns:
        Dict with all fields needed by _generate_match_reasons()
    """
    extracted_fields = extracted_fields or {}
    search_params = search_params or {}

    # Derive profession_key from user's role (same logic as chat workflow)
    # Priority: extracted target_role > profile target_role > profile current_role
    profession_key = (
        extracted_fields.get("target_role") or
        user_profile.get("target_role") or
        user_profile.get("current_role")
    )

    # Fetch profession_skills from ontology cache if we have a profession_key
    # This enables the fallback in _generate_llm_match_reasons when user skills are sparse
    profession_skills = []
    if profession_key:
        try:
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            profession_skills = cache.get_skills_for_profession(profession_key, limit=8)
            if profession_skills:
                logger.debug(f"Derived {len(profession_skills)} profession skills for '{profession_key}'")
        except (ImportError, AttributeError, KeyError, TypeError, ValueError, PostgrestAPIError) as e:
            # TD1-2: Enrichment must degrade gracefully if ontology/cache is unavailable.
            logger.debug(f"Could not fetch profession skills for '{profession_key}': {e}")
            profession_skills = []

    # Build context matching chat workflow's comprehensive_context structure
    return {
        "profile": user_profile,
        "current_message": current_message,
        "extracted_fields": extracted_fields,
        "search_params": search_params,
        # Critical for fallback when user skills are sparse
        "profession_skills": profession_skills,
        "profession_key": profession_key,
        # Empty for browse, populated for chat - included for API consistency
        "normalized_fields": {},
        "dimensions": {},
        "conversation_context": {},
        "active_context": {},
        "semantic_analysis": {},
        "trajectory": {},
    }


class CompanyEnrichmentService:
    """Service for enriching companies with personalized insights"""

    def __init__(self):
        """Initialize enrichment service"""
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    @staticmethod
    def get_basic_scores(
        companies: List[Dict[str, Any]],
        user_profile: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Sprint 3b Story 4: local browse signals only — no LLM.

        Adds:
        - match_percentage: 0–100 from composite_score / relevance_score fallback
        - matching_skills: resume_skills ∩ job tags (matching_jobs)
        """
        user_skills: set = set()
        if user_profile:
            for s in user_profile.get("resume_skills") or []:
                t = str(s).strip().lower()
                if t:
                    user_skills.add(t)

        out: List[Dict[str, Any]] = []
        for c in companies:
            cc = copy.deepcopy(c)
            raw = cc.get("composite_score")
            if raw is None:
                rs = cc.get("relevance_score")
                if rs is not None:
                    try:
                        rv = float(rs)
                        raw = int(round(rv * 100)) if rv <= 1.0 else int(round(rv))
                    except (TypeError, ValueError):
                        raw = None
            try:
                pct = int(raw) if raw is not None else 0
            except (TypeError, ValueError):
                pct = 0
            cc["match_percentage"] = max(0, min(100, pct))

            matched: List[str] = []
            seen: set = set()
            for job in cc.get("matching_jobs") or []:
                # SC-1: prefer extracted_skills (real skills from description) over tags (PL keywords)
                for tag in job.get("extracted_skills") or job.get("tags") or []:
                    tl = str(tag).strip().lower()
                    if tl and tl in user_skills and tl not in seen:
                        seen.add(tl)
                        matched.append(str(tag).strip())
                    if len(matched) >= 16:
                        break
                if len(matched) >= 16:
                    break
            cc["matching_skills"] = matched

            # Drop LLM-heavy fields so browse payloads stay lean.
            for k in ("match_reasons", "positioning_advice", "career_intelligence"):
                cc.pop(k, None)
            out.append(cc)
        return out

    async def get_full_enrichment(
        self,
        company: Dict[str, Any],
        user_profile: Dict[str, Any],
        target_role: Optional[str] = None,
        user_id: Optional[str] = None,
        cache: Optional[EnrichmentCache] = None,
    ) -> Dict[str, Any]:
        """
        Sprint 3b Story 4: single-company LLM enrichment (on-demand / lazy browse).

        Same prompts and pipeline as browse batch enrichment.
        """
        return await self._enrich_single_company(
            company=company,
            user_profile=user_profile,
            target_role=target_role,
            user_id=user_id,
            cache=cache,
        )

    async def enrich_companies_for_browse(
        self,
        companies: List[Dict],
        user_profile: Dict,
        target_role: Optional[str] = None,
        user_id: Optional[str] = None,
        cache: Optional[EnrichmentCache] = None
    ) -> List[Dict]:
        """
        Enrich companies with personalized insights using parallel processing.

        Integrates with cache to avoid redundant LLM calls for same user+company combinations.

        For each company:
        1. Check cache first (if cache provided)
        2. If cache miss, generate enrichment via LLM calls
        3. Store in cache for future requests
        4. Handle errors gracefully (fallback to unenriched data)

        Args:
            companies: List of company dictionaries
            user_profile: User profile with skills, role, preferences
            target_role: User's target role (optional)
            user_id: User identifier for caching (optional)
            cache: EnrichmentCache instance (optional)

        Returns:
            List of enriched company dictionaries
        """
        if not companies:
            return []

        self.logger.info(f"🔄 Starting enrichment for {len(companies)} companies")
        self.logger.info(f"   - Cache enabled: {cache is not None}")
        self.logger.info(f"   - User ID: {user_id}")

        # Create enrichment task for each company
        # Each task checks cache first, then generates if needed
        enrichment_tasks = [
            self._enrich_single_company(
                company=company,
                user_profile=user_profile,
                target_role=target_role,
                user_id=user_id,
                cache=cache
            )
            for company in companies
        ]

        # Run all enrichments in parallel
        # Cache hits return immediately (~10ms)
        # Cache misses trigger LLM calls (~500-800ms)
        enriched = await asyncio.gather(*enrichment_tasks, return_exceptions=True)

        # Filter out exceptions (graceful degradation)
        valid_companies = []
        for i, result in enumerate(enriched):
            if isinstance(result, Exception):
                self.logger.error(f"❌ Enrichment failed for {companies[i].get('name', 'Unknown')}: {result}")
                # Fallback to unenriched company data
                valid_companies.append(companies[i])
            else:
                valid_companies.append(result)

        self.logger.info(f"✅ Enrichment complete: {len(valid_companies)} companies returned")
        return valid_companies

    async def _enrich_single_company(
        self,
        company: Dict,
        user_profile: Dict,
        target_role: Optional[str] = None,
        user_id: Optional[str] = None,
        cache: Optional[EnrichmentCache] = None
    ) -> Dict:
        """
        Enrich a single company with personalized insights.

        Steps:
        1. Check cache for existing enrichment
        2. If cache hit, return cached data (saves 500-800ms per company)
        3. If cache miss, generate fresh enrichment via LLM
        4. Store in cache before returning

        Args:
            company: Company dictionary
            user_profile: User profile
            target_role: User's target role (optional)
            user_id: User identifier for caching (optional)
            cache: EnrichmentCache instance (optional)

        Returns:
            Enriched company dictionary with match_reasons, positioning_advice, career_intelligence

        Raises:
            Exception: If enrichment fails (caught by caller for graceful degradation)
        """
        company_id = company.get("id")
        company_name = company.get("name", "Unknown")

        # Step 1: Check cache if available
        if cache and user_id and company_id:
            cached_enrichment = cache.get(
                user_id=user_id,
                company_id=str(company_id),
                user_profile=user_profile
            )

            if cached_enrichment:
                # Cache hit - merge with base company data and return
                return {**company, **cached_enrichment}

        # Step 2: Cache miss - generate fresh enrichment
        self.logger.info(f"🤖 Generating fresh enrichment for {company_name}")

        try:
            # Build user context using shared function (same structure as chat workflow)
            # This ensures browse and chat use identical context, preventing generic fallback
            user_context = build_enrichment_context(
                user_profile=user_profile,
                current_message="",  # Not applicable for browse
                extracted_fields={},  # Not applicable for browse
                search_params={},  # Not applicable for browse
            )

            # Log enrichment context at service boundary (per CODING_STANDARDS.md)
            self.logger.info(
                "ENRICHMENT_CONTEXT",
                extra={
                    "company_name": company_name,
                    "profile_keys": list(user_profile.keys()),
                    "has_resume_skills": bool(user_profile.get("resume_skills")),
                    "resume_skills_count": len(user_profile.get("resume_skills") or []),
                    "current_role": user_profile.get("current_role"),
                    "target_role": user_profile.get("target_role"),
                    "profession_key": user_context.get("profession_key"),
                    "profession_skills_count": len(user_context.get("profession_skills") or []),
                }
            )

            # Generate match_reasons (2 items) - Why user fits this company
            match_reasons = await _generate_match_reasons(
                company=company,
                user_context=user_context
            )

            # Generate positioning_advice (2-3 items) - How to position yourself
            positioning_advice = await generate_positioning_advice_for_company(
                company=company,
                user_profile=user_profile,
                target_role=target_role
            )

            # Compute career_intelligence - Skill gaps, career paths
            career_intelligence = compute_full_intelligence(
                user_profile=user_profile,
                company=company,
                target_role=target_role
            )

            # Build enrichment data
            enrichment_data = {
                "match_reasons": match_reasons,
                "positioning_advice": positioning_advice,
                "career_intelligence": career_intelligence
            }

            # Step 3: Store in cache for future requests
            if cache and user_id and company_id:
                cache.set(
                    user_id=user_id,
                    company_id=str(company_id),
                    user_profile=user_profile,
                    enriched_data=enrichment_data
                )

            # Return enriched company (merge enrichment with base data)
            enriched_company = {**company, **enrichment_data}

            self.logger.info(f"✅ Successfully enriched {company_name}")
            self.logger.info(f"   - Match reasons: {len(match_reasons)}")
            self.logger.info(f"   - Positioning advice: {len(positioning_advice)}")
            self.logger.info(f"   - Career intelligence: {bool(career_intelligence)}")

            # Structured diagnostic logging for "Why you'd fit" investigation
            self.logger.info(
                "ENRICHMENT_COMPLETE",
                extra={
                    "company_name": company_name,
                    "match_reasons_count": len(match_reasons),
                    "match_reasons_preview": match_reasons[0][:100] if match_reasons else None,
                    "is_generic_fallback": match_reasons and "based on your search criteria" in match_reasons[0],
                    "positioning_advice_count": len(positioning_advice),
                    "has_career_intelligence": bool(career_intelligence),
                }
            )

            return enriched_company

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; enrichment should only fail on expected transport/shape errors.
            self.logger.exception("❌ Enrichment failed for %s", company_name)
            raise  # Re-raise for caller to handle gracefully


def fetch_company_bundle_for_lazy_enrichment(company_id: str) -> Optional[Dict[str, Any]]:
    """
    Load one Supabase company row + open jobs for Story 4 on-demand enrichment.

    Returns a dict shaped like a tiered company (matching_jobs, ids) or None.
    """
    from utils.db_auth import db_auth_manager

    if not db_auth_manager.is_available():
        logger.warning("LAZY_ENRICH: database not available")
        return None

    supabase = db_auth_manager.supabase
    cid = str(company_id).strip()
    try:
        cr = supabase.table("companies").select("*").eq("id", cid).limit(1).execute()
        if not cr.data:
            return None
        row = cr.data[0]
        jr = (
            supabase.table("jobs")
            .select(
                "id, company_id, title, description, seniority, location, location_data, status, "
                "posted_at, last_seen_at, first_seen_at, language, salary_min, salary_max, "
                "salary_min_usd, salary_max_usd, categories, tags, extracted_skills, onet_code, onet_family, "
                "onet_occupation, source_url"
            )
            .eq("company_id", cid)
            .eq("status", "open")
            .limit(100)
            .execute()
        )
        jobs = jr.data if jr.data else []
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Lazy enrichment bundle fetch is best-effort; suppress expected DB/transport failures.
        logger.exception("LAZY_ENRICH: fetch failed for %s", cid)
        return None

    rid = row.get("id")
    bundle: Dict[str, Any] = {
        "id": rid,
        "company_id": str(rid) if rid is not None else cid,
        "name": row.get("name"),
        "industry": row.get("industry"),
        "description": row.get("description"),
        "website": row.get("website"),
        "location": row.get("location"),
        "location_data": row.get("location_data") or [],
        "categories": row.get("categories") or [],
        "logo_url": row.get("logo_url"),
        "specialties": row.get("specialties") or [],
        "employees_min": row.get("employees_min"),
        "employees_max": row.get("employees_max"),
        "company_type": row.get("company_type"),
        "founded_year": row.get("founded_year"),
        "funding_stage": row.get("funding_stage"),
        "open_job_count": row.get("open_job_count"),
        "matching_jobs": jobs,
        "matching_job_count": len(jobs),
        "has_matching_jobs": len(jobs) > 0,
        "has_open_jobs": len(jobs) > 0,
        "is_verified": True,
        "source": "db",
        "jobs_by_class": {"A": jobs, "B": []},
    }
    return bundle
