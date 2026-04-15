# backend/graph/nodes/enrichment.py
"""
Enhanced enrichment with intelligent insights generation and explainability
"""

from graph.state import ConversationState
from core.llm import llm
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from utils.workflow_monitor import track_node
from utils.db_auth import get_user_profile
from services.intelligence.positioning_advice_service import generate_positioning_advice_for_company
from services.intelligence.career_intelligence_service import compute_full_intelligence
from services.intelligence.career_graph_service import get_career_graph_service
from config.settings import settings
from typing import Dict, List, Optional
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)
error_handler = get_error_handler("enrichment")

# ============================================================================
# GRAPH ENRICH METRICS (per enrichment batch)
# Used to track P→I employment share and P→I→P adjacent roles integration
# ============================================================================
_graph_enrich_metrics: Dict[str, int] = {}

def _reset_graph_enrich_metrics() -> None:
    """Reset metrics at start of each enrichment batch."""
    global _graph_enrich_metrics
    _graph_enrich_metrics = {
        "hit": 0,                      # employment_share set OR career_paths set
        "miss_no_profession": 0,       # No profession_key available
        "miss_industry_unresolved": 0, # Industry key lookup failed
        "miss_no_p2i_match": 0,        # Industry resolved but not in P→I list
        "error": 0,                    # Service threw exception
    }

def _log_graph_enrich_metrics(thread_id: str, latency_ms: float) -> None:
    """Log graph enrich metrics at end of enrichment."""
    m = _graph_enrich_metrics
    logger.info(
        f"[{thread_id}] GraphEnrich: HIT={m['hit']} "
        f"MISS(prof={m['miss_no_profession']}, ind={m['miss_industry_unresolved']}, "
        f"p2i={m['miss_no_p2i_match']}) ERROR={m['error']} latency={latency_ms:.0f}ms"
    )

# ============================================================================
# INDUSTRY KEY CACHE (per enrichment batch)
# Avoids repeated ontology lookups for the same industry string
# ============================================================================
_industry_key_cache: Dict[str, Optional[str]] = {}

def _clear_industry_key_cache() -> None:
    """Clear cache at start of each enrichment batch."""
    global _industry_key_cache
    _industry_key_cache = {}

def _get_cached_industry_key(industry_str: str) -> Optional[str]:
    """
    Get canonical industry key from string, using cache.

    Returns None if lookup fails (count as MISS).
    """
    if not industry_str:
        return None

    if industry_str in _industry_key_cache:
        return _industry_key_cache[industry_str]

    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        result = cache.lookup_term(industry_str, "industry")
        key = result.get("key") if result else None
        _industry_key_cache[industry_str] = key
        return key
    except (httpx.HTTPError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology lookups may fail for expected transport/shape issues.
        logger.debug(f"Industry key lookup failed for '{industry_str}': {e}")
        _industry_key_cache[industry_str] = None
        return None

@track_node_execution("enrichment")
async def enrich_results(state: ConversationState) -> ConversationState:
    """Enhanced result enrichment with intelligent insights"""
    
    thread_id = state.get("thread_id", "unknown")
    companies = state.get("query_results", {}).get("companies", [])
    search_params = state.get("query_results", {}).get("search_params", {})
    profile = state.get("profile", {})
    
    # Get comprehensive user context for intelligent matching
    conversation_context = state.get("conversation_context", {})
    current_message = conversation_context.get("current_message", "")
    extracted_fields = state.get("extracted_fields", {})
    
    # SECURITY FIX: Fetch fresh user profile from database for personalized matching
    user_id = state.get("user_id")
    authenticated = state.get("authenticated", False)
    fresh_db_profile = {}
    
    if authenticated and user_id:
        try:
            fresh_db_profile = await get_user_profile(user_id) or {}
            logger.info(f"[{thread_id}] 💾 Fetched fresh profile from database: {len(fresh_db_profile)} fields")
            logger.info(f"[{thread_id}] 💾 Database profile keys: {list(fresh_db_profile.keys())}")
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; profile fetch is best-effort.
            logger.warning(f"[{thread_id}] ⚠️ Failed to fetch user profile from database: {e}")
            fresh_db_profile = {}
    else:
        logger.info(f"[{thread_id}] 👤 No authentication - using conversation state profile")
        fresh_db_profile = profile  # Fallback to conversation state for anonymous users
    
    logger.info(f"🚨🚨🚨 ENRICHMENT FUNCTION CALLED: Thread {thread_id}, Companies: {len(companies)}")
    
    # Track enrichment execution
    track_node(thread_id, "enrichment", "started", {"companies_count": len(companies)})
    
    logger.info(f"🔥🔥🔥 ENRICHMENT NODE CALLED: Thread {thread_id}")
    logger.info(f"[{thread_id}] Enriching {len(companies)} companies")
    logger.info(f"[{thread_id}] Conversation profile keys: {list(profile.keys()) if profile else 'Empty'}")
    logger.info(f"[{thread_id}] Fresh database profile keys: {list(fresh_db_profile.keys()) if fresh_db_profile else 'Empty'}")
    logger.info(f"[{thread_id}] Search params: {search_params}")
    
    try:
        # Reset graph enrich metrics and industry key cache for this batch
        import time
        _graph_enrich_start = time.time()
        _reset_graph_enrich_metrics()
        _clear_industry_key_cache()

        if not companies:
            state["enriched_results"] = []
            # Add workflow state marker even for empty results
            state["enrichment_completed"] = True
            state["workflow_step"] = "enrichment_complete_empty"
            logger.info(f"[{thread_id}] Enrichment complete - no companies to enrich")
            return state

        # PERFORMANCE OPTIMIZATION: Build comprehensive context once for all companies
        # =====================================================================
        # PHASE 3B: Add profession-based skill context (2024-12-20)
        # If we have a profession key, fetch core skills for richer explanations.
        # Guardrails:
        # - Falls back gracefully if mapping missing (returns empty list)
        # - Used for explanations only, not filtering
        # - Capped at 8 skills to prevent verbosity
        # =====================================================================
        profession_skills = []
        normalized_keys = state.get("normalized_keys", {})
        profession_key = normalized_keys.get("current_role") or normalized_keys.get("target_role")
        if profession_key:
            try:
                from core.ontology_cache import get_ontology_cache
                cache = get_ontology_cache()
                profession_skills = cache.get_skills_for_profession(profession_key, limit=8)
                if profession_skills:
                    logger.info(f"[{thread_id}] 🔑 PHASE3B: Profession '{profession_key}' → {len(profession_skills)} core skills for enrichment")
            except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
                # TD1-2: Avoid blind exception handling; ontology cache lookups are best-effort.
                logger.debug(f"[{thread_id}] PHASE3B: Could not fetch profession skills: {e}")
                profession_skills = []

        # =====================================================================
        # WEEK 3: Add education-based suggestions when user has education field
        # If user has education but no target_role, suggest roles from E→P index
        # Guardrails:
        # - Only activates when education_profession_mappings_enabled is True
        # - Falls back gracefully if mapping missing
        # - Used for enrichment context only, not filtering
        # =====================================================================
        education_suggestions = {}
        education_key = normalized_keys.get("education") or fresh_db_profile.get("resume_education")
        if education_key and not profession_key:
            try:
                from services.intelligence.education_mappings import get_education_suggestions_for_enrichment
                education_suggestions = get_education_suggestions_for_enrichment(education_key, limit_professions=3, limit_industries=3)
                if education_suggestions:
                    suggested_roles = education_suggestions.get("suggested_roles_from_education", [])
                    suggested_industries = education_suggestions.get("suggested_industries_from_education", [])
                    logger.info(f"[{thread_id}] 🎓 WEEK3: Education '{education_key}' → {len(suggested_roles)} roles, {len(suggested_industries)} industries for enrichment")
            except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
                # TD1-2: Avoid blind exception handling; education suggestions are best-effort.
                logger.debug(f"[{thread_id}] WEEK3: Could not fetch education suggestions: {e}")
                education_suggestions = {}

        comprehensive_context = {
            "profile": fresh_db_profile,  # SECURITY FIX: Use fresh database profile
            "current_message": current_message,
            "extracted_fields": extracted_fields,
            "search_params": search_params,
            # PHASE 2 ENHANCEMENT: Add rich normalized/semantic data
            "normalized_fields": state.get("normalized_fields", {}),
            "dimensions": state.get("dimensions", {}),
            "conversation_context": conversation_context,
            "active_context": state.get("active_context", {}),
            "semantic_analysis": state.get("semantic_analysis", {}),
            "trajectory": state.get("trajectory", {}),
            # PHASE 3B: Profession-based skill context for match explanations
            "profession_skills": profession_skills,
            "profession_key": profession_key,
            # WEEK 3: Education-based suggestions for E→P and E→I paths
            "education_key": education_key,
            "education_suggestions": education_suggestions
        }

        # FAST PATH: Skip LLM enrichment when configured (saves ~14s for tests)
        if settings.skip_llm_enrichment:
            logger.info(f"[{thread_id}] ⏭️ Skipping LLM enrichment (SKIP_LLM_ENRICHMENT=true)")
            # Apply lightweight enrichment only (no LLM calls)
            enriched = []
            for company in companies:
                enriched_company = company.copy()
                # Ensure industry field for UI
                if not enriched_company.get("industry") and enriched_company.get("industries"):
                    industries_array = enriched_company.get("industries", [])
                    if industries_array:
                        enriched_company["industry"] = industries_array[0]
                # Add placeholder match reasons
                enriched_company["match_reasons"] = ["Good match based on your search criteria"]
                enriched_company["positioning_advice"] = []
                # Calculate relevance score (fast, synchronous)
                relevance_score = _calculate_relevance_score(company, search_params, profile)
                enriched_company["relevance_score"] = relevance_score
                # Add insights (fast, synchronous)
                insights = _generate_company_insights(company, profile)
                enriched_company["insights"] = insights
                enriched.append(enriched_company)

            state["enriched_results"] = enriched
            state["enrichment_completed"] = True
            state["workflow_step"] = "enrichment_complete_fast"
            logger.info(f"[{thread_id}] ✅ FAST enrichment complete for {len(enriched)} companies")
            return state

        logger.info(f"[{thread_id}] 🚀 Starting PARALLEL enrichment for {len(companies)} companies")

        # PERFORMANCE OPTIMIZATION: Process all companies in parallel using asyncio.gather()
        # This reduces enrichment time from ~25s (10 × 2.5s) to ~5-8s (parallel execution)
        async def enrich_single_company(company: Dict, index: int) -> Dict:
            """Enrich a single company with match reasons, positioning advice, relevance score, and insights."""
            enriched_company = company.copy()
            company_name = company.get("name", "Unknown")

            try:
                # PHASE 2 FIX: Ensure consistent industry field for UI display
                if not enriched_company.get("industry") and enriched_company.get("industries"):
                    industries_array = enriched_company.get("industries", [])
                    if industries_array and len(industries_array) > 0:
                        enriched_company["industry"] = industries_array[0]

                # Generate match reasons (LLM call - this is the bottleneck we're parallelizing)
                match_reasons = await _generate_match_reasons(company, comprehensive_context)
                enriched_company["match_reasons"] = match_reasons

                # Generate positioning advice (NEW: tells user HOW to position themselves)
                # This is distinct from match_reasons which explain WHY they match
                target_role = extracted_fields.get("target_role") or fresh_db_profile.get("target_role", "")
                positioning_advice = await generate_positioning_advice_for_company(
                    company=company,
                    user_profile=fresh_db_profile,
                    target_role=target_role
                )
                enriched_company["positioning_advice"] = positioning_advice

                # CAREER INTELLIGENCE (skill gap, career path, industry fit)
                try:
                    career_intelligence = compute_full_intelligence(
                        user_profile=fresh_db_profile,
                        company=company,
                        target_role=target_role
                    )
                    enriched_company["career_intelligence"] = career_intelligence

                    # Add convenience fields for easy access in response generation
                    enriched_company["skill_match_score"] = career_intelligence.get("skill_gap", {}).get("skill_match_percentage", 0.5)
                    enriched_company["industry_fit_score"] = career_intelligence.get("industry_fit", {}).get("fit_score", 0.5)
                    enriched_company["overall_career_score"] = career_intelligence.get("overall_match_score", 0.5)
                    enriched_company["key_insights"] = career_intelligence.get("key_insights", [])

                    logger.debug(f"[{thread_id}] Career intelligence computed for {company_name}: score={career_intelligence.get('overall_match_score', 0):.2f}")

                    # ================================================================
                    # GRAPH ENRICH: Enhance career_intelligence with P→I and P→I→P
                    # - P→I: Add employment_share and explanation to industry_fit
                    # - P→I→P: Add adjacent roles to career_paths (if not already set)
                    # ================================================================
                    if profession_key and career_intelligence:
                        try:
                            graph_service = get_career_graph_service()

                            # Get company's industry key (cached lookup)
                            company_industry = company.get("industry") or (
                                company.get("industries", [None])[0] if company.get("industries") else None
                            )
                            company_industry_key = _get_cached_industry_key(company_industry) if company_industry else None

                            if not company_industry_key:
                                _graph_enrich_metrics["miss_industry_unresolved"] += 1
                                logger.debug(f"[{thread_id}] GraphEnrich MISS: Industry unresolved for {company_name} ('{company_industry}')")
                            else:
                                # P→I: Get industries for this profession
                                industries = graph_service.get_industries(profession_key, limit=10)
                                industry_match = next(
                                    (ind for ind in industries if ind.to_key == company_industry_key),
                                    None
                                )

                                if industry_match and industry_match.weight > 0:
                                    # Ensure industry_fit dict exists
                                    if "industry_fit" not in career_intelligence:
                                        career_intelligence["industry_fit"] = {}

                                    # Get profession display name for explanation
                                    prof_display = profession_key.replace("_", " ").title()

                                    career_intelligence["industry_fit"]["employment_share"] = industry_match.weight
                                    career_intelligence["industry_fit"]["explanation"] = (
                                        f"{int(industry_match.weight * 100)}% of {prof_display} work in {industry_match.to_name}"
                                    )
                                    _graph_enrich_metrics["hit"] += 1
                                    logger.debug(f"[{thread_id}] GraphEnrich HIT: {company_name} employment_share={industry_match.weight:.2f}")
                                else:
                                    _graph_enrich_metrics["miss_no_p2i_match"] += 1
                                    logger.debug(f"[{thread_id}] GraphEnrich MISS: No P→I match for {company_name} (ind_key={company_industry_key})")

                            # P→I→P: Get adjacent roles (only if career_paths not already set)
                            if not career_intelligence.get("career_paths"):
                                adjacent_roles = graph_service.get_adjacent_roles(profession_key, limit=5)
                                if adjacent_roles:
                                    career_intelligence["career_paths"] = [r.to_name for r in adjacent_roles]
                                    # Only count as hit if not already counted for employment_share
                                    if _graph_enrich_metrics["hit"] == 0 or company_industry_key is None:
                                        _graph_enrich_metrics["hit"] += 1
                                    logger.debug(f"[{thread_id}] GraphEnrich: Added {len(adjacent_roles)} adjacent roles for {company_name}")

                        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as ge_error:
                            # TD1-2: Avoid blind exception handling; graph enrichment is optional and should degrade on expected dependency/shape errors.
                            _graph_enrich_metrics["error"] += 1
                            logger.warning(f"[{thread_id}] GraphEnrich ERROR for {company_name}: {ge_error}")
                            # Graceful degradation - existing career_intelligence unchanged
                    else:
                        if not profession_key:
                            _graph_enrich_metrics["miss_no_profession"] += 1

                    # ================================================================
                    # WEEK 3: Education-Based Graph Enrichment (E→P, E→I)
                    # - E→P: Add education→profession path explanations
                    # - E→I: Add education→industry relevance and "Why this works"
                    # ================================================================
                    education_key = normalized_keys.get("education") or fresh_db_profile.get("resume_education")
                    if education_key and career_intelligence:
                        try:
                            # Build "Why this works" explanation from education graph paths
                            why_this_works = graph_service.build_why_this_works_for_company(
                                company=company,
                                education_key=education_key,
                                profession_key=profession_key
                            )
                            if why_this_works:
                                career_intelligence["why_this_works"] = why_this_works
                                enriched_company["why_this_works"] = why_this_works
                                logger.debug(f"[{thread_id}] Week3 E-Graph: Added 'Why this works' for {company_name}")

                            # Get education career path for additional context
                            edu_career_path = graph_service.get_education_career_path(
                                education_key=education_key,
                                profession_limit=2,
                                industry_limit=2
                            )
                            if edu_career_path and not edu_career_path.get("error"):
                                career_intelligence["education_path"] = {
                                    "education_name": edu_career_path.get("education_name"),
                                    "suggested_professions": [
                                        p["profession_name"] for p in edu_career_path.get("professions", [])
                                    ],
                                    "relevant_industries": [
                                        i["industry_name"] for i in edu_career_path.get("direct_industries", [])
                                    ],
                                    "graph_summary": edu_career_path.get("graph_summary")
                                }
                                logger.debug(f"[{thread_id}] Week3 E-Graph: Added education path for {company_name}")

                        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as edu_error:
                            # TD1-2: Avoid blind exception handling; education graph enrichment is optional and should degrade on expected dependency/shape errors.
                            logger.debug(f"[{thread_id}] Week3 E-Graph: Could not add education enrichment for {company_name}: {edu_error}")
                            # Graceful degradation - education enrichment is optional

                except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as ci_error:
                    # TD1-2: Avoid blind exception handling; career intelligence is optional and should degrade on expected dependency/shape errors.
                    logger.warning(f"[{thread_id}] Career intelligence computation failed for {company_name}: {ci_error}")
                    enriched_company["career_intelligence"] = {}
                    enriched_company["key_insights"] = []

                logger.info(f"[{thread_id}] ✨ {index+1}/{len(companies)} {company_name}: {len(match_reasons)} reasons, {len(positioning_advice)} positioning tips")

            except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; per-company enrichment failures should be explicit.
                logger.error(f"[{thread_id}] ❌ Failed enrichment for {company_name}: {e}")
                enriched_company["match_reasons"] = [f"Good match based on your search criteria"]
                enriched_company["positioning_advice"] = []

            # Calculate relevance score (fast, synchronous)
            relevance_score = _calculate_relevance_score(company, search_params, profile)
            enriched_company["relevance_score"] = relevance_score

            # Add insights (fast, synchronous)
            insights = _generate_company_insights(company, profile)
            enriched_company["insights"] = insights

            return enriched_company

        # Create all enrichment tasks
        enrichment_tasks = [
            enrich_single_company(company, i)
            for i, company in enumerate(companies)
        ]

        # Execute all enrichments in parallel
        import asyncio
        enriched = await asyncio.gather(*enrichment_tasks)

        logger.info(f"[{thread_id}] ✅ PARALLEL enrichment complete for {len(enriched)} companies")

        # Sort with database/grounded_search companies first, then by relevance within each group
        # Include "grounded_search" as a valid database source
        db_companies = [c for c in enriched if c.get("source") in ["database", "grounded_search", "supabase"]]
        llm_companies = [c for c in enriched if c.get("source") == "llm_generated"]
        other_companies = [c for c in enriched if c.get("source") not in ["database", "grounded_search", "supabase", "llm_generated"]]

        # Sort each group by relevance score
        db_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        llm_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        other_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

        # Combine: database companies first, then LLM companies, then others
        enriched = db_companies + llm_companies + other_companies
        
        state["enriched_results"] = enriched
        
        # Add workflow state marker
        state["enrichment_completed"] = True
        state["workflow_step"] = "enrichment_complete"

        # Safe logging - check if enriched list is not empty before accessing first element
        if enriched:
            logger.info(f"[{thread_id}] Enrichment complete - top relevance: {enriched[0].get('relevance_score', 0):.2f}")
        else:
            logger.info(f"[{thread_id}] Enrichment complete - no companies enriched")

        # Log graph enrich metrics
        _graph_enrich_latency = (time.time() - _graph_enrich_start) * 1000
        _log_graph_enrich_metrics(thread_id, _graph_enrich_latency)

        return state
        
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; enrichment node should only degrade on expected transport/state errors.
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Enrichment error: {error_id}")
        
        # Fallback - use parallel processing for performance
        logger.info(f"[{thread_id}] Applying PARALLEL fallback enrichment to {len(companies)} companies")

        # Build context once (PHASE 3B: Include profession skills for fallback too)
        comprehensive_context = {
            "profile": fresh_db_profile,
            "current_message": current_message,
            "extracted_fields": extracted_fields,
            "search_params": search_params,
            "normalized_fields": state.get("normalized_fields", {}),
            "dimensions": state.get("dimensions", {}),
            "conversation_context": conversation_context,
            "active_context": state.get("active_context", {}),
            "semantic_analysis": state.get("semantic_analysis", {}),
            "trajectory": state.get("trajectory", {}),
            # PHASE 3B: Profession skills (reuse from main context if available)
            "profession_skills": profession_skills if 'profession_skills' in dir() else [],
            "profession_key": profession_key if 'profession_key' in dir() else None
        }

        async def fallback_enrich_company(company: Dict) -> Dict:
            """Fallback enrichment for a single company."""
            company_copy = company.copy()

            # PHASE 2 FIX: Ensure consistent industry field
            if not company_copy.get("industry") and company_copy.get("industries"):
                industries_array = company_copy.get("industries", [])
                if industries_array and len(industries_array) > 0:
                    company_copy["industry"] = industries_array[0]

            try:
                match_reasons = await _generate_match_reasons(company, comprehensive_context)
                company_copy["match_reasons"] = match_reasons

                # Generate positioning advice in fallback as well
                target_role = extracted_fields.get("target_role") or fresh_db_profile.get("target_role", "")
                positioning_advice = await generate_positioning_advice_for_company(
                    company=company,
                    user_profile=fresh_db_profile,
                    target_role=target_role
                )
                company_copy["positioning_advice"] = positioning_advice
            except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as fallback_error:
                # TD1-2: Avoid blind exception handling; fallback enrichment is best-effort and should degrade on expected transport/shape errors.
                logger.error(f"[{thread_id}] Fallback failed for {company.get('name', 'Unknown')}: {fallback_error}")
                company_copy["match_reasons"] = ["Matches your search criteria"]
                company_copy["positioning_advice"] = []

            return company_copy

        # Parallel fallback processing
        import asyncio
        fallback_tasks = [fallback_enrich_company(company) for company in companies]
        enriched_fallback = await asyncio.gather(*fallback_tasks)

        state["enriched_results"] = enriched_fallback
        return state

async def _generate_match_reasons(company: Dict, user_context: Dict) -> List[str]:
    """
    Generate intelligent, personalized match reasons using LLM for ALL companies.

    REFACTOR (2025-10-22): Simplified to use LLM for both database and LLM-generated companies.
    Removed 400+ lines of template-based matching code in favor of rich LLM-generated explanations
    that naturally include user priorities (work-life balance, tech stack, etc.).
    """

    company_name = company.get("name", "Unknown")

    try:
        # Use LLM for ALL companies (database + LLM-generated)
        reasons = await _generate_llm_match_reasons(company, user_context)
        if reasons:
            return reasons[:2]
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; match reason generation is best-effort.
        # Log with full context per CODING_STANDARDS.md "Fail Fast, Fail Loud"
        # Diagnostic logging for "Why you'd fit" regression investigation
        logger.error(
            "LLM_MATCH_REASONS_FAILED",
            extra={
                "company_name": company_name,
                "error_type": type(e).__name__,
                "error_message": str(e),
            },
            exc_info=True  # Include full traceback
        )

    # Log when falling back to generic text
    logger.warning(
        "MATCH_REASONS_FALLBACK_USED",
        extra={
            "company_name": company_name,
            "reason": "LLM returned empty or failed",
        }
    )
    # Fallback to generic reason if LLM fails
    reasons = [f"Strong match with {company_name} based on your search criteria"]
    return reasons

async def _generate_llm_match_reasons(company: Dict, user_context: Dict) -> List[str]:
    """
    Generate rich, personalized match reasons using LLM for ALL companies.

    REFACTOR (2025-10-22): Simplified from dual-path approach (template vs LLM).
    Now uses LLM for both database and LLM-generated companies for:
    - Richer, more natural explanations
    - Better integration of user priorities
    - Simpler codebase (~400 lines removed)
    """

    company_name = company.get("name", "Unknown")

    # Extract user context components
    profile = user_context.get("profile", {})
    current_message = user_context.get("current_message", "")
    extracted_fields = user_context.get("extracted_fields", {})
    search_params = user_context.get("search_params", {})
    filters = search_params.get("filters", {})
    
    # Build comprehensive context for LLM analysis
    # Safely get industry - handle both string and list formats
    industry = company.get("industry")
    if not industry:
        industries_list = company.get("industries", [])
        industry = industries_list[0] if industries_list else ""

    # Story 7 (Sprint 2c): use source-agnostic field names; keep fallback to legacy keys
    # Why: new Supabase schema uses founded_year/specialties, while older callers may still send founded/tech_stack.
    company_info = {
        "name": company_name,
        "description": company.get("description", "")[:300],  # Extended description
        "industry": industry,
        "location": company.get("location", ""),
        "company_type": company.get("company_type", ""),
        "specialties": (company.get("specialties") or company.get("tech_stack") or [])[:8],
        "size": company.get("size", ""),
        "founded_year": company.get("founded_year", company.get("founded", None)),
        # Story 7 (Sprint 2c): company-level skill keywords now live under specialties (company)
        # and tags (job). Keep company signals schema-safe.
        # SCORING DATA: Include dimensional scores for specific, varied match reasons
        # FIX: Access dimensional scores from nested scoring_details object
        "dimension_scores": company.get("scoring_details", {}).get("dimension_scores", {}),
        "overall_score": company.get("multi_dimensional_score", company.get("relevance_score", 0))
    }
    
    # Build comprehensive user profile with multi-tier fallback
    # TIER 1: extracted_fields (current message) → TIER 2: profile (DB) → TIER 3: normalized_fields
    def get_with_fallback(field_name, default=None):
        """Get field value with 3-tier fallback hierarchy"""
        # Tier 1: extracted_fields (current message analysis)
        value = extracted_fields.get(field_name)
        if value:
            logger.info(f"   📊 ENRICHMENT FALLBACK: {field_name} from Tier 1 (extracted_fields): {value}")
            return value

        # Tier 2: profile (saved user profile from DB)
        # SCHEMA MAPPING: DB field names differ from internal field names
        # - "skills" → "resume_skills" (user_profiles table)
        # - "location" → "target_location" (user_profiles table)
        profile_field_map = {
            "skills": "resume_skills",
            "location": "target_location",
        }
        profile_field = profile_field_map.get(field_name, field_name)
        value = profile.get(profile_field)
        if value:
            logger.info(f"   📊 ENRICHMENT FALLBACK: {field_name} from Tier 2 (profile.{profile_field}): {value}")
            return value

        # Tier 3: normalized_fields (from normalization node)
        normalized_fields = user_context.get("state", {}).get("normalized_fields", {})
        value = normalized_fields.get(field_name)
        if value:
            logger.info(f"   📊 ENRICHMENT FALLBACK: {field_name} from Tier 3 (normalized_fields): {value}")
            return value

        # All tiers empty - return default
        if default is not None:
            logger.warning(f"   ⚠️ ENRICHMENT FALLBACK: {field_name} not found in any tier, using default: {default}")
        return default

    # Log what we're starting with
    logger.info(f"\n{'='*80}")
    logger.info(f"📊 ENRICHMENT PROFILE BUILDING - Multi-Tier Fallback")
    logger.info(f"   - extracted_fields keys: {list(extracted_fields.keys())}")
    logger.info(f"   - profile keys: {list(profile.keys())}")
    logger.info(f"   - Will attempt 3-tier fallback for each field")
    logger.info(f"{'='*80}\n")

    complete_user_profile = {
        # PRIMARY FIELDS: Use 3-tier fallback
        "skills": get_with_fallback("skills", []),
        "current_role": get_with_fallback("current_role", ""),
        "target_role": get_with_fallback("target_role", ""),
        "years_experience": get_with_fallback("years_experience", ""),
        "target_industry": get_with_fallback("target_industry", ""),
        "target_company_type": get_with_fallback("target_company_type", ""),
        "location": get_with_fallback("location", ""),

        # SECONDARY: From sidebar profile only (no fallback needed)
        "soft_skills": profile.get("soft_skills", []),
        "work_preferences": profile.get("work_preferences", []),
        "education": profile.get("resume_education", []),
        "certifications": profile.get("certifications", []),
        "salary_expectation": profile.get("salary_expectation", ""),

        # Career priority (single choice: growth / stability / balanced) - from profile only
        "career_priority": profile.get("career_priority"),

        # PHASE 3B: Profession-based skill context (from ontology mappings)
        # Used for enriching explanations when user skills list is sparse
        "profession_skills": user_context.get("profession_skills", []),
        "profession_key": user_context.get("profession_key"),

        # CONTEXT: From current message and search
        "current_message": current_message,
        "search_focus": {
            "industry": filters.get("industry", ""),
            "location": filters.get("location", ""),
            "company_type": filters.get("company_type", "")
        }
    }

    # Log final profile state
    logger.info(f"\n📊 ENRICHMENT FINAL PROFILE:")
    logger.info(f"   - skills: {complete_user_profile.get('skills')}")
    logger.info(f"   - current_role: {complete_user_profile.get('current_role')}")
    logger.info(f"   - target_role: {complete_user_profile.get('target_role')}")
    logger.info(f"   - years_experience: {complete_user_profile.get('years_experience')}")
    logger.info(f"   - target_industry: {complete_user_profile.get('target_industry')}\n")
    
    try:
        # Generate intelligent match reasons using LLM

        # Build priority context string from single career_priority (growth / stability / balanced)
        career_priority = complete_user_profile.get('career_priority') or ""
        priority_text = ""
        if career_priority and isinstance(career_priority, str):
            cp = career_priority.strip().lower()
            if cp in ("growth", "stability", "balanced"):
                priority_text = f"\nCareer priority: {cp.capitalize()}"

        # Build dimensional score summary for LLM to reference
        dim_scores = company_info.get('dimension_scores', {})
        top_dimensions = []
        if dim_scores:
            # Extract weighted_alignment score from nested dimension structure
            # dimension_scores format: {"dimension_name": {"weighted_alignment": 0.85, "company_alignment": 0.9, ...}}
            dimension_values = []
            for dim_name, dim_data in dim_scores.items():
                if isinstance(dim_data, dict) and 'weighted_alignment' in dim_data:
                    dimension_values.append((dim_name, dim_data['weighted_alignment']))

            # Get top 4 scoring dimensions (lowered threshold to include more variety)
            sorted_dims = sorted(dimension_values, key=lambda x: x[1], reverse=True)[:4]
            for dim_name, score in sorted_dims:
                if score >= 0.35:  # Include dimensions with meaningful scores (was 0.6, now 0.35 for more variety)
                    dim_label = dim_name.replace('_', ' ').title()
                    top_dimensions.append(f"{dim_label}: {score:.2f}")

        scoring_context = ""
        if top_dimensions:
            # NOTE: We pass dimension names to help LLM understand strong fit areas,
            # but explicitly tell it NOT to include numeric scores in output
            dimension_names = [d.split(':')[0].strip() for d in top_dimensions]
            scoring_context = f"\n\nSTRONG FIT AREAS (reference these topics, but do NOT include numbers/scores in output):\n{chr(10).join(f'- {d}' for d in dimension_names)}"
            logger.info(f"[{company_name}] 📊 Dimensional areas being sent to LLM: {dimension_names}")
        else:
            logger.warning(f"[{company_name}] ⚠️  NO dimensional scores available for LLM prompt!")

        # Use LLM to generate compelling match reasons that explain the SPECIFIC value proposition
        # The goal: User reads this and immediately understands "THIS is why I should care about this company"

        # Build company-specific context
        company_description = company_info.get('description', '')[:300]  # Increased for more context

        # Enhanced candidate profile with more specific details
        # PHASE 3B: Fall back to profession_skills when user skills list is sparse
        user_skills = complete_user_profile['skills'][:8] if complete_user_profile['skills'] else []
        profession_skills = complete_user_profile.get('profession_skills', [])
        if not user_skills and profession_skills:
            # Use profession-based skills as context (from ontology mappings)
            candidate_skills = f"(typical for {complete_user_profile.get('current_role', 'this role')}: {', '.join(profession_skills[:5])})"
            logger.debug(f"[{company_name}] PHASE3B: Using profession skills as fallback: {profession_skills[:5]}")
        elif user_skills:
            candidate_skills = ', '.join(user_skills)
        else:
            candidate_skills = 'Not specified'

        candidate_role = complete_user_profile['current_role'] or 'Not specified'
        candidate_target = complete_user_profile['target_role'] or complete_user_profile['target_industry'] or 'career opportunities'
        candidate_experience = complete_user_profile.get('years_experience', 'Not specified')

        # Get company's required skills for matching
        company_skills = ', '.join(company_info.get('required_skills', [])[:5]) if company_info.get('required_skills') else 'Not specified'

        # CRITICAL FIX: Check if we have enough profile data to personalize
        # If profile is sparse, don't fake personalization - focus on company facts
        # PHASE 3B: Consider profession_skills as having substance for matching
        profile_has_substance = bool(
            (complete_user_profile.get('skills') and len(complete_user_profile['skills']) > 0) or
            (complete_user_profile.get('profession_skills') and len(complete_user_profile['profession_skills']) > 0) or
            (complete_user_profile.get('current_role') and complete_user_profile['current_role'] != 'Not specified') or
            (complete_user_profile.get('target_role') and complete_user_profile['target_role'] != 'Not specified')
        )

        # Log profile substance check for debugging sparse profile issues
        # Diagnostic logging for "Why you'd fit" regression investigation
        logger.info(
            "PROFILE_SUBSTANCE_CHECK",
            extra={
                "company_name": company_name,
                "has_substance": profile_has_substance,
                "skills_count": len(complete_user_profile.get("skills") or []),
                "profession_skills_count": len(complete_user_profile.get("profession_skills") or []),
                "current_role": complete_user_profile.get("current_role"),
                "target_role": complete_user_profile.get("target_role"),
                "prompt_type": "personalized" if profile_has_substance else "company-focused",
            }
        )

        if not profile_has_substance:
            # Sparse profile - focus on company facts instead of fake personalization
            match_prompt = f"""Write ONE compelling sentence (20-30 words) about why {company_info['name']} is worth exploring.

Focus on COMPANY FACTS (not user fit since we don't know their background):
- What makes this company unique in the {company_info['industry']} space?
- What's their market position or competitive advantage?
- Any growth signals, funding, or notable achievements?

Company: {company_info['name']}
Industry: {company_info['industry']}
Location: {company_info['location']}
Description: {company_description if company_description else 'No description available'}
Tech stack: {', '.join(company_info['tech_stack'][:5]) if company_info['tech_stack'] else 'Not specified'}

Return EXACTLY ONE sentence, 20-30 words, NO emojis, that makes someone think "that's interesting, I should learn more about this company."
"""
            logger.info(f"[{company_name}] 🤖 Using company-focused prompt (sparse profile)")
        else:
            # Good profile data - use personalized prompt
            match_prompt = f"""You're explaining to a job seeker why {company_info['name']} is a compelling match for them specifically.

COMPANY: {company_info['name']}
What they do: {company_description if company_description else f"{company_info['industry']} company"}
Location: {company_info['location']} | Type: {company_info['company_type']} | Size: {company_info['size']}
Tech stack: {', '.join(company_info['tech_stack'][:5]) if company_info['tech_stack'] else 'Not specified'}
Key skills needed: {company_skills}{scoring_context}

CANDIDATE:
Current role: {candidate_role}
Experience: {candidate_experience} years
Skills: {candidate_skills}
Looking for: {candidate_target}{priority_text}

YOUR TASK: Write ONE compelling sentence (20-35 words) that answers "Why should I apply HERE vs somewhere else?"

The match reason should:
1. Connect something SPECIFIC about the candidate to something SPECIFIC about this company
2. Highlight an opportunity or advantage unique to this company (not generic industry stuff)
3. Make the candidate feel "oh, I didn't think about it that way - that's a good angle"

GOOD EXAMPLES (note the specific numbers/details):
- "Adyen processes €500B+ on a single codebase - your experience eliminating system fragmentation at EVBox is exactly what their Platform team needs."
- "bunq has zero legacy code (built from scratch in 2012) - your greenfield ops experience means no time wasted learning workarounds."
- "{company_info['name']} just raised €800M and is expanding to UK/France - they need someone who's scaled operations internationally."

BAD EXAMPLES (too vague - rewrite if you catch yourself saying these):
- "Great culture fit with your experience" (which culture? which experience?)
- "Your skills align with their needs" (which skills? which needs?)
- "Opportunity to drive innovation and scale" (meaningless corporate speak)
- "Your leadership can foster growth across teams" (empty buzzwords)

FORBIDDEN PHRASES (NEVER use these buzzwords):
- "passion for" / "your passion" (empty flattery)
- "cutting-edge", "world-class", "best-in-class" (meaningless filler)
- "unparalleled" / "unprecedented" (hyperbole)
- "directly leveraging", "leverage your experience" (corporate speak)
- "drive impact" / "drive scale" (vague)
- "ideal to lead" / "makes you ideal" (empty praise)
- "thrive at" / "excel at" (generic)
- "innovative platform" / "innovative solutions" (says nothing)
- "unique opportunity" (overused)
- "significant career growth", "advancing your career" (vague promise)
- "uniquely scale/positioned", "strategically scale", "fostering growth"
- "driving innovation", "enabling rapid"
- "diverse teams", "cross-functional collaboration", "operational excellence"
- "customer-centric", "fast-paced environment", "dynamic environment"
- "data-driven decision-making" (obvious)
- "align with your priorities" (vague)

SPECIFICITY REQUIREMENT - Your sentence MUST include at least ONE specific detail:
- A specific number (€500B processed annually, Series D funding, 3000 employees, 15% growth)
- A specific product name (not generic "platform" - use actual product names)
- A specific technical detail (single-stack payments, cloud-native architecture, real-time processing)
- A specific event (2024 UK expansion, recent IPO, Q3 hiring surge)

If you don't have SPECIFIC user data (skills, certifications, years in X), focus on company facts instead:
- What makes THIS company unique vs competitors
- Specific growth signals (hiring, funding, expansion)
- Concrete opportunities (new product lines, market expansion)

DO NOT invent user qualities like "your passion" or "your leadership" without EVIDENCE from the profile data above.

SELF-TEST YOUR OUTPUT: Read your sentence out loud. If it could describe ANY company in the {company_info['industry']} industry, it's too generic. Rewrite it with specific details.

Return EXACTLY ONE sentence, 20-35 words, NO emojis, NO buzzwords, with at least ONE specific detail, that makes the candidate think "huh, that's actually a compelling reason to look at this company."""

        logger.info(f"[{company_name}] 🤖 Calling LLM for match reasons with {len(match_prompt)} char prompt")
        logger.debug(f"[{company_name}] Candidate: {candidate_role} with {candidate_skills}")

        response = await llm.ainvoke(match_prompt)
        generated_reasons = response.content.strip()

        # Diagnostic logging for "Why you'd fit" regression investigation
        logger.info(
            "LLM_MATCH_REASONS_RESPONSE",
            extra={
                "company_name": company_name,
                "response_length": len(generated_reasons),
                "response_preview": generated_reasons[:150] if generated_reasons else None,
            }
        )

        logger.info(f"[{company_name}] ✅ LLM generated: {generated_reasons[:100]}...")

        # Parse the generated reason - we expect ONE line with combined points
        reasons = []
        for line in generated_reasons.split('\n'):
            line = line.strip()
            # Remove leading bullet/dash if present
            if line.startswith('- '):
                line = line[2:]
            # Strip any emojis that might still appear
            for emoji in ['🚀', '📈', '💰', '🔧', '🎯', '💼']:
                line = line.replace(emoji, '').strip()
            # Accept meaningful content (at least 20 chars for a proper reason)
            if line and len(line) >= 20:
                reasons.append(line)
                break  # Only take the first valid line
        
        # PHASE 2 FIX: Filter out placeholder text and clean up LLM responses
        filtered_reasons = []
        for reason in reasons:
            # Check for placeholder patterns
            if any(placeholder in reason for placeholder in ['[Candidate', '[candidate', 'Candidate\'s Specific', 'Candidate\'s Years']):
                logger.warning(f"Filtering out placeholder text: {reason}")
                continue
            filtered_reasons.append(reason)
        
        reasons = filtered_reasons
        
        # Ensure we have at least one reason
        if not reasons and generated_reasons:
            # Try to extract any lines that look like match reasons
            lines = [line.strip() for line in generated_reasons.split('\n') if line.strip()]
            # Take first 2 non-empty lines and add emojis if missing, but filter placeholders
            for line in lines[:2]:
                # Skip placeholder text
                if any(placeholder in line for placeholder in ['[Candidate', '[candidate', 'Candidate\'s Specific', 'Candidate\'s Years']):
                    continue
                    
                if not any(emoji in line for emoji in ['🚀', '📈', '💰', '🔧', '🎯']):
                    # Add appropriate emoji based on content
                    if any(keyword in line.lower() for keyword in ['skill', 'tech', 'experience', 'expertise']):
                        line = f"🎯 {line}"
                    else:
                        line = f"📈 {line}"
                reasons.append(line)
        return reasons[:2] if reasons else []

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; LLM match reasons are best-effort.
        logger.error(f"❌ LLM match reason generation failed for {company_name}: {str(e)}")
        logger.error(f"   - Error type: {type(e).__name__}")
        logger.error(f"   - Candidate profile: role={complete_user_profile.get('current_role')}, skills={len(complete_user_profile.get('skills', []))} items")
        logger.error(f"   - Company info: {company_info.get('name')} in {company_info.get('industry')}")
        import traceback
        logger.error(f"   - Full traceback: {traceback.format_exc()}")

        # PHASE 2 FIX: Enhanced intelligent structural fallback for minimal profiles
        logger.warning(f"[{company_name}] 🔄 Falling back to template-based match reasons")
        reasons = []

        # Industry alignment with specific benefits
        if filters.get("industry") and company_info.get("industry"):
            industry_benefits = {
                "Artificial Intelligence & Machine Learning": "cutting-edge AI innovation and career advancement",
                "Financial Technology": "fintech innovation and financial industry transformation",
                "Technology": "technology innovation and digital transformation"
            }
            benefit = industry_benefits.get(filters['industry'], "industry leadership and professional growth")
            reasons.append(f"🎯 Industry opportunity: Join {company_info['name']} to contribute to {benefit}")
        
        # Company stage and growth alignment
        if company_info.get("company_type"):
            stage = company_info["company_type"]
            size = company_info.get("size", "")
            if stage == "startup" or "startup" in size.lower():
                reasons.append(f"📈 Startup growth: Early-stage opportunity at {company_info['name']} to shape innovative products and gain significant experience")
            elif stage == "enterprise" or "enterprise" in size.lower():
                reasons.append(f"📈 Enterprise scale: Contribute to large-scale impact at {company_info['name']} with established resources and career development")
            elif stage in ["scaleup", "private"]:
                reasons.append(f"📈 Scaling opportunity: Join {company_info['name']} during their growth phase to advance your career while building innovative solutions")
        
        # Location and industry combination
        if not reasons and company_info.get("location") and company_info.get("industry"):
            reasons.append(f"🎯 Strategic location: {company_info['name']} offers excellent {company_info['industry']} opportunities in {company_info['location']}")
        
        # Always ensure we have reasons for any company
        if not reasons:
            reasons.append(f"🎯 Strong opportunity: {company_info['name']} offers excellent career potential in the {company_info.get('industry', 'technology')} sector")
        
        # Legacy stage checking (keeping original logic as backup)
        if company_info.get("company_type"):
            stage = company_info["company_type"]
            if stage in ["startup", "scaleup"] and len(reasons) < 2:
                reasons.append(f"📈 Growth stage: {stage.title()} offering high-impact opportunities")
        
        return reasons[:2] if reasons else ["🏢 Strong alignment with your career interests"]

def _calculate_relevance_score(company: Dict, search_params: Dict, profile: Dict) -> float:
    """Calculate relevance score for ranking"""
    
    score = 0.5  # Base score
    filters = search_params.get("filters", {})
    
    # Industry match (40% weight)
    if filters.get("industry") and company.get("industry"):
        filter_industry_raw = filters["industry"] or ""
        # Handle both string and list cases safely
        if isinstance(filter_industry_raw, list):
            filter_industry = str(filter_industry_raw[0]).lower() if filter_industry_raw else ""
        else:
            filter_industry = str(filter_industry_raw).lower()
        company_industry = str(company.get("industry") or "").lower()
        if filter_industry == company_industry:
            score += 0.4
        elif filter_industry in company_industry:
            score += 0.3
    
    # Location match (30% weight)
    if filters.get("location") and company.get("location"):
        filter_location_raw = filters["location"] or ""
        # Handle both string and list cases safely
        if isinstance(filter_location_raw, list):
            filter_location = str(filter_location_raw[0]).lower() if filter_location_raw else ""
        else:
            filter_location = str(filter_location_raw).lower()
        company_location = str(company.get("location") or "").lower()
        if filter_location in company_location:
            score += 0.3
    
    # Company type match (20% weight)
    if filters.get("company_type") and company.get("company_type"):
        if filters["company_type"] == company["company_type"]:
            score += 0.2
    
    # CA.4: Removed dead profile-alignment bonus. The check required
    # `company.experience_range` which is not populated in company query
    # results anywhere in the codebase -- the +0.1 bonus never fired.
    # Reintroduce once company-side data is available (e.g. from
    # PredictLeads or LinkedIn enrichment).

    return min(score, 1.0)

def _generate_company_insights(company: Dict, profile: Dict) -> List[str]:
    """Generate actionable insights about the company"""
    
    insights = []
    
    # Growth stage insight
    if company.get("company_type") == "startup":
        insights.append("Early-stage company with high growth potential")
    elif company.get("company_type") == "scaleup":
        insights.append("Scaling company with established product-market fit")
    
    # Industry insights
    industry = (company.get("industry") or "").lower()
    if any(term in industry for term in ["sustainability", "cleantech", "renewable"]):
        insights.append("Contributing to environmental impact")
    
    # Location insights
    location = (company.get("location") or "").lower()
    if location == "remote":
        insights.append("Offers location flexibility")
    
    return insights