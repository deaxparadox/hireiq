# backend/services/response_service.py
"""
Response Service - Stateless Response Generation

Provides a clean stateless interface for enriching results, generating
responses, and processing feedback. Designed to be called by workflow nodes.

Architecture:
- Service: Takes explicit inputs, returns typed results (stateless)
- Node: Handles state mutation using service results

Current Implementation:
- Delegates to domains/response for actual logic (bridge pattern)
- Future: Refactor response logic to be fully stateless

Usage:
    service = ResponseService()

    # Enrich results
    enrich_result = await service.enrich_results(
        companies=[...],
        normalized_fields={},
        profile={},
        thread_id="abc123"
    )

    # Generate response
    response_result = await service.generate_response(
        enriched_results=[...],
        extraction_metadata={},
        conversation_context={},
        thread_id="abc123"
    )

    # Process feedback
    feedback_result = await service.process_feedback(
        response="...",
        conversation_context={},
        thread_id="abc123"
    )
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional
from datetime import datetime
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
import logging

from utils.pii import prepare_profile_for_llm
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)

# =============================================================================
# MESSAGE SUMMARIZATION CONFIGURATION
# Migrated from: domains/response/feedback.py
# =============================================================================

MAX_MESSAGES_BEFORE_SUMMARIZATION = 20
MESSAGES_TO_KEEP_FULL = 6
MESSAGES_TO_SUMMARIZE = 10


@dataclass
class EnrichmentResult:
    """Typed result from enrichment service."""
    success: bool
    enriched_results: List[Dict[str, Any]] = field(default_factory=list)
    enrichment_metadata: Dict[str, Any] = field(default_factory=dict)
    enrichment_completed: bool = False
    workflow_step: str = ""
    processing_time: float = 0.0
    error_id: Optional[str] = None


@dataclass
class ResponseGenerationResult:
    """Typed result from response generation service."""
    success: bool
    response: str = ""
    response_type: str = "generated"
    panel_data: Dict[str, Any] = field(default_factory=dict)
    response_metadata: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0
    llm_calls: int = 0
    error_id: Optional[str] = None


@dataclass
class FeedbackResult:
    """Typed result from feedback processing service."""
    success: bool
    interaction_data: Dict[str, Any] = field(default_factory=dict)
    messages_updated: List[Any] = field(default_factory=list)
    summarization_performed: bool = False
    summarization_metadata: Dict[str, Any] = field(default_factory=dict)
    profile_updates: Dict[str, Any] = field(default_factory=dict)
    fields_to_cleanup: List[str] = field(default_factory=list)
    processing_time: float = 0.0
    error_id: Optional[str] = None


@dataclass
class ClarificationResult:
    """Typed result from clarification service."""
    success: bool
    response: str = ""
    response_type: str = "clarification"
    clarification_metadata: Dict[str, Any] = field(default_factory=dict)
    pending_clarifications_updated: List[Dict[str, Any]] = field(default_factory=list)
    processing_time: float = 0.0
    error_id: Optional[str] = None


class ResponseService:
    """
    Stateless response service.

    Provides enrichment, response generation, and feedback processing
    without mutating any external state. All inputs are explicit parameters,
    and results are typed dataclass objects.

    Current Implementation Note:
    Currently delegates to existing functions in domains/response which
    still operate on state. This service wraps them to provide a cleaner
    interface. Future refactoring will make the underlying implementation
    fully stateless.
    """

    async def enrich_results(
        self,
        companies: List[Dict[str, Any]],
        normalized_fields: Dict[str, Any],
        profile: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        query_results: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        dimensions: Dict[str, Any],
        active_context: Dict[str, Any],
        semantic_analysis: Dict[str, Any],
        trajectory: Dict[str, Any],
        skip_llm_enrichment: bool = False,
        thread_id: str = "unknown"
    ) -> EnrichmentResult:
        """
        Enrich company results with match reasons, positioning advice, and scoring.

        Stateless implementation - all inputs passed explicitly.
        Logic migrated from: domains/response/enrichment.py

        Args:
            companies: List of companies from search
            normalized_fields: Normalized fields for matching
            profile: User profile data (fresh from DB for authenticated users)
            extraction_metadata: Extraction metadata
            conversation_context: Conversation context
            query_results: Full query results
            extracted_fields: Fields extracted from current message
            dimensions: Dimensional analysis data
            active_context: Active context data
            semantic_analysis: Semantic analysis data
            trajectory: User trajectory data
            skip_llm_enrichment: Skip LLM calls for faster processing
            thread_id: Thread ID for logging

        Returns:
            EnrichmentResult with enriched companies
        """
        import asyncio
        from services.intelligence.positioning_advice_service import generate_positioning_advice_for_company
        from services.intelligence.career_intelligence_service import compute_full_intelligence

        logger.info(f"[{thread_id}] ResponseService.enrich_results called with {len(companies)} companies")
        start_time = datetime.now()

        try:
            if not companies:
                logger.info(f"[{thread_id}] ResponseService: no companies to enrich")
                return EnrichmentResult(
                    success=True,
                    enriched_results=[],
                    enrichment_completed=True,
                    workflow_step="enrichment_complete_empty",
                    processing_time=0.0
                )

            search_params = query_results.get("search_params", {}) if query_results else {}
            current_message = conversation_context.get("current_message", "") if conversation_context else ""

            # Build comprehensive context once for all companies
            comprehensive_context = {
                "profile": profile or {},
                "current_message": current_message,
                "extracted_fields": extracted_fields or {},
                "search_params": search_params,
                "normalized_fields": normalized_fields or {},
                "dimensions": dimensions or {},
                "conversation_context": conversation_context or {},
                "active_context": active_context or {},
                "semantic_analysis": semantic_analysis or {},
                "trajectory": trajectory or {}
            }

            # FAST PATH: Skip LLM enrichment when configured
            if skip_llm_enrichment:
                logger.info(f"[{thread_id}] ResponseService: FAST PATH - skipping LLM enrichment")
                enriched = []
                for company in companies:
                    enriched_company = company.copy()
                    # Ensure a fallback industry label for UI
                    if not enriched_company.get("industry"):
                        enriched_company["industry"] = "Various"
                    # Add placeholder match reasons
                    enriched_company["match_reasons"] = ["Good match based on your search criteria"]
                    enriched_company["positioning_advice"] = []
                    # Calculate relevance score (fast, synchronous)
                    relevance_score = self._calculate_relevance_score(company, search_params, profile)
                    enriched_company["relevance_score"] = relevance_score
                    # Add insights (fast, synchronous)
                    insights = self._generate_company_insights(company, profile)
                    enriched_company["insights"] = insights
                    enriched.append(enriched_company)

                processing_time = (datetime.now() - start_time).total_seconds()
                return EnrichmentResult(
                    success=True,
                    enriched_results=enriched,
                    enrichment_completed=True,
                    workflow_step="enrichment_complete_fast",
                    processing_time=processing_time
                )

            logger.info(f"[{thread_id}] ResponseService: starting PARALLEL enrichment")

            # Process all companies in parallel
            async def enrich_single_company(company: Dict[str, Any], index: int) -> Dict[str, Any]:
                """Enrich a single company with match reasons, positioning advice, and scoring."""
                enriched_company = company.copy()
                company_name = company.get("name", "Unknown")

                try:
                    # Ensure consistent runtime industry fallback
                    if not enriched_company.get("industry"):
                        enriched_company["industry"] = "Various"

                    # Generate match reasons (LLM call)
                    match_reasons = await self._generate_match_reasons(company, comprehensive_context)
                    enriched_company["match_reasons"] = match_reasons

                    # Generate positioning advice
                    target_role = (extracted_fields or {}).get("target_role") or (profile or {}).get("target_role", "")
                    positioning_advice = await generate_positioning_advice_for_company(
                        company=company,
                        user_profile=profile or {},
                        target_role=target_role
                    )
                    enriched_company["positioning_advice"] = positioning_advice

                    # Career intelligence
                    try:
                        career_intelligence = compute_full_intelligence(
                            user_profile=profile or {},
                            company=company,
                            target_role=target_role
                        )
                        enriched_company["career_intelligence"] = career_intelligence
                        enriched_company["skill_match_score"] = career_intelligence.get("skill_gap", {}).get("skill_match_percentage", 0.5)
                        enriched_company["industry_fit_score"] = career_intelligence.get("industry_fit", {}).get("fit_score", 0.5)
                        enriched_company["overall_career_score"] = career_intelligence.get("overall_match_score", 0.5)
                        enriched_company["key_insights"] = career_intelligence.get("key_insights", [])
                    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as ci_error:
                        # TD1-2: Career intelligence is best-effort; degrade gracefully on expected transport/shape errors.
                        logger.warning(f"[{thread_id}] Career intelligence failed for {company_name}: {ci_error}")
                        enriched_company["career_intelligence"] = {}
                        enriched_company["key_insights"] = []

                    logger.info(f"[{thread_id}] ResponseService: {index+1}/{len(companies)} {company_name}: {len(match_reasons)} reasons")

                except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Avoid blind exception handling; per-company enrichment should degrade on expected transport/shape errors.
                    logger.exception("[%s] ResponseService: enrichment failed for %s", thread_id, company_name)
                    enriched_company["match_reasons"] = ["Good match based on your search criteria"]
                    enriched_company["positioning_advice"] = []

                # Calculate relevance score
                relevance_score = self._calculate_relevance_score(company, search_params, profile)
                enriched_company["relevance_score"] = relevance_score

                # Add insights
                insights = self._generate_company_insights(company, profile)
                enriched_company["insights"] = insights

                return enriched_company

            # Execute all enrichments in parallel
            enrichment_tasks = [enrich_single_company(company, i) for i, company in enumerate(companies)]
            enriched = await asyncio.gather(*enrichment_tasks)

            # Sort: database/grounded_search companies first, then by relevance
            db_companies = [c for c in enriched if c.get("source") in ["database", "grounded_search", "supabase"]]
            llm_companies = [c for c in enriched if c.get("source") == "llm_generated"]
            other_companies = [c for c in enriched if c.get("source") not in ["database", "grounded_search", "supabase", "llm_generated"]]

            db_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
            llm_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
            other_companies.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)

            enriched = db_companies + llm_companies + other_companies

            processing_time = (datetime.now() - start_time).total_seconds()
            logger.info(f"[{thread_id}] ResponseService: enrichment complete for {len(enriched)} companies in {processing_time:.2f}s")

            return EnrichmentResult(
                success=True,
                enriched_results=list(enriched),
                enrichment_completed=True,
                workflow_step="enrichment_complete",
                processing_time=processing_time
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; enrichment should degrade only on expected transport/shape errors.
            logger.exception("[%s] ResponseService.enrich_results failed", thread_id)
            # Fallback: return original companies with basic enrichment
            fallback_enriched = []
            for company in companies:
                company_copy = company.copy()
                if not company_copy.get("industry"):
                    company_copy["industry"] = "Various"
                company_copy["match_reasons"] = ["Matches your search criteria"]
                company_copy["positioning_advice"] = []
                fallback_enriched.append(company_copy)

            return EnrichmentResult(
                success=False,
                enriched_results=fallback_enriched,
                enrichment_completed=True,
                workflow_step="enrichment_fallback",
                error_id=str(e)
            )

    async def _generate_match_reasons(
        self,
        company: Dict[str, Any],
        user_context: Dict[str, Any]
    ) -> List[str]:
        """Generate intelligent match reasons using LLM. Stateless helper."""
        company_name = company.get("name", "Unknown")

        try:
            reasons = await self._generate_llm_match_reasons(company, user_context)
            if reasons:
                return reasons[:2]
        except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Match reason generation is best-effort; degrade gracefully on expected LLM/shape errors.
            logger.warning(f"ResponseService: LLM match reason failed for {company_name}: {e}")

        return [f"Strong match with {company_name} based on your search criteria"]

    async def _generate_llm_match_reasons(
        self,
        company: Dict[str, Any],
        user_context: Dict[str, Any]
    ) -> List[str]:
        """Generate rich, personalized match reasons using LLM."""
        from core.llm import llm

        company_name = company.get("name", "Unknown")
        profile = user_context.get("profile", {})
        extracted_fields = user_context.get("extracted_fields", {})
        search_params = user_context.get("search_params", {})
        filters = search_params.get("filters", {})

        # Runtime industry label (may be synthesized upstream)
        industry = company.get("industry") or "Various"

        company_info = {
            "name": company_name,
            "description": (company.get("description") or "")[:300],
            "industry": industry,
            "location": company.get("location", ""),
            "company_stage": company.get("company_stage", ""),
        }

        # Build user profile with fallback
        def get_with_fallback(field_name, default=None):
            value = extracted_fields.get(field_name)
            if value:
                return value
            value = profile.get(field_name if field_name != "location" else "location_preference")
            if value:
                return value
            return default

        # Use resume_skills (canonical DB column name) so the downstream
        # lookups on user_profile.get("resume_skills") actually return the
        # user's skills. Previously this built a "skills" key while the
        # consumer read "resume_skills", silently breaking LLM match reasons.
        user_profile = {
            "resume_skills": get_with_fallback("resume_skills", []),
            "current_role": get_with_fallback("current_role", ""),
            "target_role": get_with_fallback("target_role", ""),
            "years_experience": get_with_fallback("years_experience", ""),
            "target_industry": get_with_fallback("target_industry", ""),
        }

        # Check if we have enough profile data
        # SCHEMA: user_profiles.resume_skills contains user's skills
        has_profile = bool(
            user_profile.get("resume_skills") or
            (user_profile.get("current_role") and user_profile["current_role"] != "Not specified") or
            (user_profile.get("target_role") and user_profile["target_role"] != "Not specified")
        )

        resume_skills = user_profile.get('resume_skills') or []
        candidate_skills = ', '.join(resume_skills[:8]) if resume_skills else 'Not specified'
        candidate_role = user_profile['current_role'] or 'Not specified'
        candidate_target = user_profile['target_role'] or user_profile['target_industry'] or 'career opportunities'

        if not has_profile:
            # Sparse profile - focus on company facts
            match_prompt = f"""Write ONE compelling sentence (20-30 words) about why {company_info['name']} is worth exploring.

Focus on COMPANY FACTS:
- What makes this company unique in the {company_info['industry']} space?
- What's their market position or competitive advantage?

Company: {company_info['name']}
Industry: {company_info['industry']}
Location: {company_info['location']}
Description: {company_info['description'] if company_info['description'] else 'No description available'}

Return EXACTLY ONE sentence, 20-30 words, NO emojis."""
        else:
            # Good profile - personalized prompt
            match_prompt = f"""You're explaining to a job seeker why {company_info['name']} is a compelling match.

COMPANY: {company_info['name']}
What they do: {company_info['description'] if company_info['description'] else f"{company_info['industry']} company"}
Location: {company_info['location']} | Stage: {company_info['company_stage']}

CANDIDATE:
Current role: {candidate_role}
Skills: {candidate_skills}
Looking for: {candidate_target}

Write ONE compelling sentence (20-35 words) that connects something SPECIFIC about the candidate to something SPECIFIC about this company.

Return EXACTLY ONE sentence, NO emojis, NO buzzwords like "passion", "cutting-edge", "leverage"."""

        try:
            response = await llm.ainvoke(match_prompt)
            generated = response.content.strip()

            # Parse response
            reasons = []
            for line in generated.split('\n'):
                line = line.strip()
                if line.startswith('- '):
                    line = line[2:]
                # Strip emojis
                for emoji in ['🚀', '📈', '💰', '🔧', '🎯', '💼']:
                    line = line.replace(emoji, '').strip()
                if line and len(line) >= 20:
                    # Filter placeholder text
                    if not any(p in line for p in ['[Candidate', '[candidate', "Candidate's Specific"]):
                        reasons.append(line)
                        break

            return reasons[:2] if reasons else []

        except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Match generation is best-effort; degrade gracefully on expected LLM/shape errors.
            logger.warning(f"ResponseService: LLM match generation failed for {company_name}: {e}")
            # Fallback to template-based reasons
            reasons = []
            if filters.get("industry") and company_info.get("industry"):
                reasons.append(f"Strong opportunity in {company_info['industry']} at {company_name}")
            if not reasons:
                reasons.append(f"Strong opportunity at {company_name} in the {company_info.get('industry', 'technology')} sector")
            return reasons[:2]

    def _calculate_relevance_score(
        self,
        company: Dict[str, Any],
        search_params: Dict[str, Any],
        profile: Dict[str, Any]
    ) -> float:
        """Calculate relevance score for ranking. Stateless helper."""
        score = 0.5  # Base score
        filters = search_params.get("filters", {}) if search_params else {}

        # Industry match (40% weight)
        if filters.get("industry") and company.get("industry"):
            filter_industry_raw = filters["industry"] or ""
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
            if isinstance(filter_location_raw, list):
                filter_location = str(filter_location_raw[0]).lower() if filter_location_raw else ""
            else:
                filter_location = str(filter_location_raw).lower()
            company_location = str(company.get("location") or "").lower()
            if filter_location in company_location:
                score += 0.3

        # Company stage preference match (20% weight)
        if filters.get("company_stage") and company.get("company_stage"):
            if filters["company_stage"] == company["company_stage"]:
                score += 0.2

        # Profile alignment (10% weight) - lightweight signal.
        if profile and (profile.get("current_role") or profile.get("target_role")):
            score += 0.1

        return min(score, 1.0)

    def _generate_company_insights(
        self,
        company: Dict[str, Any],
        profile: Dict[str, Any]
    ) -> List[str]:
        """Generate actionable insights about the company. Stateless helper."""
        insights = []

        # Stage insight
        if company.get("company_stage") == "startup":
            insights.append("Early-stage company with high growth potential")
        elif company.get("company_stage") == "scaleup":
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

    async def generate_response(
        self,
        enriched_results: List[Dict[str, Any]],
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        normalized_fields: Dict[str, Any],
        profile: Dict[str, Any],
        current_message: str,
        messages: List[Any],
        query_results: Dict[str, Any],
        user_greeting: Optional[str] = None,
        pre_set_response: Optional[str] = None,
        pre_set_response_type: Optional[str] = None,
        routing_decision: Dict[str, Any] = None,
        reference_resolution: Dict[str, Any] = None,
        user_fact_sheet: Optional[Dict[str, Any]] = None,
        previous_sessions: Optional[List[Dict[str, Any]]] = None,
        thread_id: str = "unknown"
    ) -> ResponseGenerationResult:
        """
        Generate contextual response with panel data.

        Stateless implementation - orchestrates response generation.
        Logic migrated from: domains/response/response.py

        Args:
            enriched_results: Enriched company results
            extraction_metadata: Extraction metadata (intent, etc.)
            conversation_context: Conversation context
            normalized_fields: Normalized fields
            profile: User profile
            current_message: User's message
            messages: Conversation history
            query_results: Query results
            user_greeting: Pre-set greeting response
            pre_set_response: Pre-set response from previous node
            pre_set_response_type: Type of pre-set response
            routing_decision: Routing decision info
            reference_resolution: Reference resolution data
            thread_id: Thread ID for logging

        Returns:
            ResponseGenerationResult with response, panel_data, and metadata
        """
        # Import response generation helpers from graph/nodes
        from graph.components.response.response import (
            _gather_response_context,
            _determine_response_strategy,
            _generate_response_with_strategy,
            _validate_and_enhance_response,
            _check_and_add_panel_data,
            RESPONSE_STRATEGIES
        )

        logger.info(f"[{thread_id}] ResponseService.generate_response called")
        start_time = datetime.now()

        try:
            # Check for pre-set greeting response
            if user_greeting:
                logger.info(f"[{thread_id}] ResponseService: using pre-set greeting response")
                return ResponseGenerationResult(
                    success=True,
                    response=user_greeting,
                    response_type="greeting",
                    processing_time=(datetime.now() - start_time).total_seconds()
                )

            # Check for pre-set response from previous node
            if pre_set_response:
                logger.info(f"[{thread_id}] ResponseService: response already set by previous node")
                # Still need to generate panel_data if we have companies
                panel_data = self._build_panel_data(
                    enriched_results, query_results, extraction_metadata,
                    conversation_context, current_message, thread_id
                )
                return ResponseGenerationResult(
                    success=True,
                    response=pre_set_response,
                    response_type=pre_set_response_type or "generated",
                    panel_data=panel_data,
                    processing_time=(datetime.now() - start_time).total_seconds()
                )

            # Build temporary state for helper functions
            # NOTE: Helper functions expect state dict format
            temp_state = {
                "enriched_results": enriched_results or [],
                "extraction_metadata": extraction_metadata or {},
                "conversation_context": conversation_context or {},
                "normalized_fields": normalized_fields or {},
                "profile": profile or {},
                "current_message": current_message or "",
                "messages": messages or [],
                "query_results": query_results or {},
                "routing_decision": routing_decision or {},
                "reference_resolution": reference_resolution or {},
                "thread_id": thread_id,
                "user_fact_sheet": user_fact_sheet or {},
                "previous_sessions": previous_sessions or [],
            }

            # Gather response context
            response_context = _gather_response_context(temp_state)

            # Log response context
            logger.info(f"[{thread_id}] ResponseService: response context gathered")
            logger.info(f"  - Intent: {response_context.get('intent')}")
            logger.info(f"  - Has companies: {response_context.get('has_companies')} ({response_context.get('company_count')})")
            logger.info(f"  - Is continuation: {response_context.get('is_continuation')}")

            # Determine response strategy
            response_strategy = _determine_response_strategy(response_context, thread_id)
            logger.info(f"[{thread_id}] ResponseService: selected strategy '{response_strategy.get('name')}'")

            # Generate response using selected strategy
            response_result = await _generate_response_with_strategy(
                response_strategy, response_context, thread_id
            )

            # Validate and enhance response
            validated_response = _validate_and_enhance_response(
                response_result, response_context, thread_id
            )

            # Build panel data
            panel_data = self._build_panel_data(
                enriched_results, query_results, extraction_metadata,
                conversation_context, current_message, thread_id
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            # Build response metadata
            response_metadata = {
                "strategy_used": validated_response.get("strategy_used"),
                "generation_method": validated_response.get("generation_method"),
                "quality_score": validated_response.get("quality_score"),
                "quality_issues": validated_response.get("quality_issues", []),
                "word_count": validated_response.get("word_count"),
                "char_count": validated_response.get("char_count"),
                "validation_passed": validated_response.get("validation_passed"),
                "timestamp": datetime.now().isoformat()
            }

            logger.info(f"[{thread_id}] ResponseService: response generated in {processing_time:.2f}s")

            return ResponseGenerationResult(
                success=True,
                response=validated_response.get("text", ""),
                response_type=response_strategy.get("name", "generated"),
                panel_data=panel_data,
                response_metadata=response_metadata,
                processing_time=processing_time,
                llm_calls=1 if response_strategy.get("use_llm") else 0
            )

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; generation should fail closed on expected transport/state errors.
            logger.exception(f"[{thread_id}] ResponseService.generate_response failed: {e}")
            return ResponseGenerationResult(
                success=False,
                response="I'm here to help you discover great companies and opportunities! What would you like to explore?",
                response_type="error_fallback",
                error_id=str(e)
            )

    def _build_panel_data(
        self,
        enriched_results: List[Dict[str, Any]],
        query_results: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        current_message: str,
        thread_id: str
    ) -> Dict[str, Any]:
        """Build panel data for company display. Stateless helper."""
        companies_from_query = (query_results or {}).get("companies", [])
        companies_to_display = enriched_results or companies_from_query

        if not companies_to_display:
            return {}

        metadata = extraction_metadata or {}
        context = conversation_context or {}
        intent = metadata.get("intent", "")
        is_continuation = intent in ["get_more_results", "refine_search"]
        shown_companies = context.get("shown_companies", [])

        # Determine inline display count
        inline_display_count = self._determine_inline_display_count(
            intent=intent,
            user_message=current_message,
            total_companies=len(companies_to_display),
            current_search=context.get("current_search", {})
        )

        panel_data = {
            "action": "show_companies",
            "companies": companies_to_display[:10],
            "inline_display_count": inline_display_count,
            "isNewSearch": not is_continuation,
            "totalShown": len(shown_companies),
            "previouslyShown": shown_companies if is_continuation else [],
            "searchContext": {
                "intent": intent,
                "continuation": is_continuation,
                "total_available": len(companies_to_display),
                "query_override_info": (query_results or {}).get("query_override_info", {})
            }
        }

        logger.info(f"[{thread_id}] ResponseService: built panel_data with {len(panel_data['companies'])} companies")
        return panel_data

    def _determine_inline_display_count(
        self,
        intent: str,
        user_message: str,
        total_companies: int,
        current_search: Dict[str, Any]
    ) -> int:
        """Determine how many companies to display inline (1-3). Stateless helper."""
        default_count = 2

        # Check for specific company queries
        specific_patterns = ["tell me about", "info on", "information on", "details about", "about the company"]
        message_lower = (user_message or "").lower()

        if any(pattern in message_lower for pattern in specific_patterns):
            return 1

        if intent in ["get_more_results", "refine_search"]:
            return 3 if (total_companies is not None and total_companies >= 5) else 2

        # Check search specificity
        if current_search:
            has_industry = bool(current_search.get("industry"))
            has_location = bool(current_search.get("location"))
            has_stage_pref = bool(current_search.get("target_company_type") or current_search.get("company_stage"))

            if has_industry and has_location:
                return 2
            elif has_industry or has_location or has_stage_pref:
                return 3

        return default_count

    async def process_feedback(
        self,
        response: str,
        response_type: str,
        messages: List[Any],
        profile: Dict[str, Any],
        conversation_context: Dict[str, Any],
        extraction_metadata: Dict[str, Any],
        query_results: Dict[str, Any],
        enriched_results: List[Dict[str, Any]],
        conversation_phase: str,
        routing_confidence: float,
        normalization_metadata: Dict[str, Any],
        thread_id: str = "unknown"
    ) -> FeedbackResult:
        """
        Process feedback, collect metrics, and manage message history.

        Stateless implementation - returns all data needed for state updates.
        Logic migrated from: domains/response/feedback.py

        Args:
            response: Generated response
            response_type: Type of response
            messages: Current messages list
            profile: User profile
            conversation_context: Conversation context
            extraction_metadata: Extraction metadata
            query_results: Query results
            enriched_results: Enriched company results
            conversation_phase: Current conversation phase
            routing_confidence: Routing confidence score
            normalization_metadata: Normalization metadata
            thread_id: Thread ID for logging

        Returns:
            FeedbackResult with interaction data, updated messages, and cleanup info
        """
        logger.info(f"[{thread_id}] ResponseService.process_feedback called")
        start_time = datetime.now()

        try:
            # 1. Gather interaction data
            interaction_data = self._gather_interaction_data(
                thread_id=thread_id,
                conversation_context=conversation_context,
                conversation_phase=conversation_phase,
                extraction_metadata=extraction_metadata,
                query_results=query_results,
                enriched_results=enriched_results,
                response_type=response_type,
                profile=profile,
                routing_confidence=routing_confidence,
                normalization_metadata=normalization_metadata
            )
            logger.info(f"[{thread_id}] ResponseService: gathered interaction data for turn {interaction_data.get('turn_count', 0)}")

            # 2. Add response to messages
            updated_messages = list(messages) if messages else []
            if response:
                updated_messages.append(AIMessage(content=response))

            # 3. Manage message history (summarization if needed)
            summarization_performed = False
            summarization_metadata = {}

            if len(updated_messages) > MAX_MESSAGES_BEFORE_SUMMARIZATION:
                logger.info(f"[{thread_id}] ResponseService: triggering message summarization ({len(updated_messages)} messages)")
                updated_messages, summarization_metadata = await self._manage_message_history(
                    updated_messages, thread_id
                )
                summarization_performed = summarization_metadata.get("summarized", False)

            # 4. Calculate profile updates
            profile_updates = self._calculate_profile_updates(
                profile, conversation_context
            )

            # 5. Identify fields to cleanup
            fields_to_cleanup = [
                "current_message",
                "user_greeting",
                "clarification_needed",
                "response_type"
            ]

            processing_time = (datetime.now() - start_time).total_seconds()

            # Log completion
            self._log_interaction_completion(interaction_data, thread_id)

            return FeedbackResult(
                success=True,
                interaction_data=interaction_data,
                messages_updated=updated_messages,
                summarization_performed=summarization_performed,
                summarization_metadata=summarization_metadata,
                profile_updates=profile_updates,
                fields_to_cleanup=fields_to_cleanup,
                processing_time=processing_time
            )

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; feedback processing should degrade on expected transport/state errors.
            logger.exception(f"[{thread_id}] ResponseService.process_feedback failed: {e}")
            # Minimal fallback - at least add response to messages
            fallback_messages = list(messages) if messages else []
            if response:
                fallback_messages.append(AIMessage(content=response))

            return FeedbackResult(
                success=False,
                messages_updated=fallback_messages,
                error_id=str(e)
            )

    def _gather_interaction_data(
        self,
        thread_id: str,
        conversation_context: Dict[str, Any],
        conversation_phase: str,
        extraction_metadata: Dict[str, Any],
        query_results: Dict[str, Any],
        enriched_results: List[Dict[str, Any]],
        response_type: str,
        profile: Dict[str, Any],
        routing_confidence: float,
        normalization_metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Gather comprehensive interaction data. Stateless helper."""
        phase_value = conversation_phase if isinstance(conversation_phase, str) else str(conversation_phase)

        return {
            "thread_id": thread_id,
            "timestamp": datetime.now().isoformat(),
            "turn_count": conversation_context.get("turn_count", 0) if conversation_context else 0,
            "conversation_phase": phase_value,
            "intent": extraction_metadata.get("intent") if extraction_metadata else None,
            "extraction_success": extraction_metadata.get("success", False) if extraction_metadata else False,
            "extraction_confidence": extraction_metadata.get("confidence", 0.0) if extraction_metadata else 0.0,
            "response_type": response_type,
            "companies_shown": len(enriched_results) if enriched_results else 0,
            "search_success": query_results.get("success", False) if query_results else False,
            "search_source": query_results.get("source") if query_results else None,
            "profile_fields_count": len(profile) if profile else 0,
            "routing_confidence": routing_confidence,
            "processing_times": {
                "extraction": extraction_metadata.get("processing_time", 0.0) if extraction_metadata else 0.0,
                "normalization": normalization_metadata.get("processing_time", 0.0) if normalization_metadata else 0.0,
                "search": query_results.get("performance_metrics", {}).get("total_execution_time", 0.0) if query_results else 0.0
            }
        }

    async def _manage_message_history(
        self,
        messages: List[Any],
        thread_id: str
    ) -> tuple:
        """
        Manage message history to prevent unbounded growth.
        Returns (updated_messages, summarization_metadata).
        """
        if len(messages) <= MAX_MESSAGES_BEFORE_SUMMARIZATION:
            return messages, {"summarized": False}

        logger.info(f"[{thread_id}] ResponseService: summarizing {len(messages)} messages")

        try:
            # Check for existing summary
            existing_summary = None
            summary_index = -1
            for i, msg in enumerate(messages):
                if isinstance(msg, SystemMessage) and hasattr(msg, 'content'):
                    if msg.content.startswith("[CONVERSATION SUMMARY"):
                        existing_summary = msg
                        summary_index = i
                        break

            # Determine which messages to summarize
            start_index = summary_index + 1 if summary_index >= 0 else 0
            end_summarize_index = len(messages) - MESSAGES_TO_KEEP_FULL

            if end_summarize_index <= start_index:
                return messages, {"summarized": False}

            messages_to_summarize = messages[start_index:end_summarize_index]
            messages_to_keep = messages[end_summarize_index:]

            if len(messages_to_summarize) < 4:
                return messages, {"summarized": False}

            # Generate summary
            summary_text = await self._generate_message_summary(
                messages_to_summarize, existing_summary, thread_id
            )

            # Create new message list
            summary_message = SystemMessage(content=summary_text)
            new_messages = [summary_message] + messages_to_keep

            summarization_metadata = {
                "summarized": True,
                "timestamp": datetime.now().isoformat(),
                "messages_summarized": len(messages_to_summarize),
                "messages_kept": len(messages_to_keep),
                "previous_total": len(messages),
                "new_total": len(new_messages)
            }

            logger.info(f"[{thread_id}] ResponseService: summarization complete {len(messages)} → {len(new_messages)}")

            return new_messages, summarization_metadata

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; summarization is best-effort.
            logger.exception(f"[{thread_id}] ResponseService: summarization failed: {e}")
            return messages, {"summarized": False, "error": str(e)}

    async def _generate_message_summary(
        self,
        messages_to_summarize: List[Any],
        existing_summary: Optional[SystemMessage],
        thread_id: str
    ) -> str:
        """Generate a summary of conversation messages using LLM."""
        from core.llm import llm

        # Build conversation text
        conversation_parts = []

        if existing_summary:
            existing_content = existing_summary.content
            if "---\n" in existing_content:
                existing_content = existing_content.split("---\n", 1)[1]
            conversation_parts.append(f"Previous context: {existing_content}")

        for msg in messages_to_summarize:
            role = "User" if isinstance(msg, HumanMessage) else "Assistant"
            content = msg.content if hasattr(msg, 'content') else str(msg)
            if len(content) > 500:
                content = content[:500] + "..."
            conversation_parts.append(f"{role}: {content}")

        conversation_text = "\n".join(conversation_parts)

        summary_prompt = f"""Summarize this conversation excerpt concisely. Focus on:
1. What the user is looking for (industries, roles, locations, company types)
2. Key preferences mentioned (remote work, company size, etc.)
3. Any companies or search results discussed
4. Current state of the conversation

Keep the summary under 200 words. Be factual and specific.

Conversation:
{conversation_text}

Summary:"""

        try:
            response = await llm.ainvoke(summary_prompt)
            summary_content = response.content if hasattr(response, 'content') else str(response)

            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            return f"""[CONVERSATION SUMMARY - Updated {timestamp}]
---
{summary_content.strip()}
---
[End of summary - {len(messages_to_summarize)} messages condensed]"""

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; LLM summarization is best-effort.
            logger.exception(f"[{thread_id}] ResponseService: LLM summarization failed: {e}")
            return self._generate_fallback_summary(messages_to_summarize, existing_summary)

    def _generate_fallback_summary(
        self,
        messages_to_summarize: List[Any],
        existing_summary: Optional[SystemMessage]
    ) -> str:
        """Generate simple fallback summary without LLM."""
        user_messages = []
        for msg in messages_to_summarize:
            if isinstance(msg, HumanMessage):
                content = msg.content if hasattr(msg, 'content') else str(msg)
                if len(content) < 200:
                    user_messages.append(content)

        parts = []
        if existing_summary:
            parts.append("Previous context preserved.")
        if user_messages:
            parts.append(f"User queries included: {'; '.join(user_messages[:5])}")
        parts.append(f"({len(messages_to_summarize)} messages summarized)")

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        return f"""[CONVERSATION SUMMARY - Updated {timestamp}]
---
{' '.join(parts)}
---
[End of summary]"""

    def _calculate_profile_updates(
        self,
        profile: Dict[str, Any],
        conversation_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Calculate profile updates from accumulated information. Stateless helper."""
        if not conversation_context:
            return {}

        accumulated = conversation_context.get("accumulated_profile", {})
        updates = {}

        for field, value in accumulated.items():
            if field not in (profile or {}) and value:
                updates[field] = value

        return updates

    def _log_interaction_completion(self, interaction_data: Dict[str, Any], thread_id: str):
        """Log interaction completion."""
        logger.info(f"[{thread_id}] ResponseService: Interaction completed:")
        logger.info(f"  Turn: {interaction_data.get('turn_count', 0)}")
        logger.info(f"  Phase: {interaction_data.get('conversation_phase', 'unknown')}")
        logger.info(f"  Intent: {interaction_data.get('intent', 'unknown')}")
        logger.info(f"  Companies Shown: {interaction_data.get('companies_shown', 0)}")

        processing_times = interaction_data.get("processing_times", {})
        total_time = sum(processing_times.values())
        logger.info(f"  Total Processing Time: {total_time:.3f}s")

    async def generate_clarification(
        self,
        clarification_needed: str,
        extraction_metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        profile: Dict[str, Any],
        current_message: str,
        extracted_fields: Dict[str, Any],
        pending_clarifications: List[Dict[str, Any]],
        turn_count: int,
        thread_id: str = "unknown"
    ) -> ClarificationResult:
        """
        Generate clarification questions for ambiguous intent.

        Stateless implementation - returns all data needed for state updates.
        Logic migrated from: domains/response/clarification.py

        Args:
            clarification_needed: Type of clarification needed
            extraction_metadata: Extraction metadata (intent, needs_clarification, etc.)
            conversation_context: Conversation context
            profile: User profile
            current_message: User's message
            extracted_fields: Extracted fields from message
            pending_clarifications: List of pending clarification questions
            turn_count: Current turn count
            thread_id: Thread ID for logging

        Returns:
            ClarificationResult with clarification response and updated pending clarifications
        """
        logger.info(f"[{thread_id}] ResponseService.generate_clarification called")
        start_time = datetime.now()

        try:
            metadata = extraction_metadata or {}
            updated_pending = list(pending_clarifications) if pending_clarifications else []

            # Check for context-aware clarification needs
            if metadata.get("needs_clarification"):
                logger.info(f"[{thread_id}] ResponseService: generating contextual clarification")
                result = self._generate_contextual_clarification(
                    metadata, conversation_context, thread_id
                )
                processing_time = (datetime.now() - start_time).total_seconds()
                return ClarificationResult(
                    success=True,
                    response=result["response"],
                    response_type="clarification",
                    clarification_metadata=result.get("metadata", {}),
                    pending_clarifications_updated=updated_pending,
                    processing_time=processing_time
                )

            # Try multi-turn clarification first
            clarification_text, updated_pending = self._create_pending_clarifications(
                extracted_fields, pending_clarifications, turn_count, thread_id
            )

            if clarification_text:
                logger.info(f"[{thread_id}] ResponseService: using multi-turn clarification")
                processing_time = (datetime.now() - start_time).total_seconds()
                return ClarificationResult(
                    success=True,
                    response=clarification_text,
                    response_type="clarification",
                    clarification_metadata={"type": "multi_turn"},
                    pending_clarifications_updated=updated_pending,
                    processing_time=processing_time
                )

            # Fallback to traditional clarification based on type
            clarification_type = clarification_needed or "general"
            logger.info(f"[{thread_id}] ResponseService: generating {clarification_type} clarification")

            if clarification_type == "new_search_prompt":
                response = self._generate_new_search_prompt()
            elif clarification_type == "search_criteria":
                response = await self._generate_search_criteria_clarification(
                    conversation_context, profile, thread_id
                )
            elif clarification_type == "which_company":
                response = self._generate_company_clarification()
            elif clarification_type == "understand_intent":
                response = await self._generate_intent_clarification(current_message, thread_id)
            else:
                response = self._generate_general_clarification()

            processing_time = (datetime.now() - start_time).total_seconds()

            return ClarificationResult(
                success=True,
                response=response,
                response_type="clarification",
                clarification_metadata={"type": clarification_type},
                pending_clarifications_updated=updated_pending,
                processing_time=processing_time
            )

        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; clarification generation is best-effort.
            logger.exception(f"[{thread_id}] ResponseService.generate_clarification failed: {e}")
            return ClarificationResult(
                success=False,
                response="What would you like to explore? I can help you find companies and opportunities.",
                response_type="clarification",
                error_id=str(e)
            )

    def _generate_contextual_clarification(
        self,
        metadata: Dict[str, Any],
        conversation_context: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """Generate smart clarifications for ambiguous intents. Stateless helper."""
        clarification_context = metadata.get("clarification_context", {})
        reason = clarification_context.get("reason", "")
        current = clarification_context.get("current", {})
        new_context = clarification_context.get("new", {})

        if reason == "location_after_industry":
            industry = current.get("industry", "companies")
            location = new_context.get("location", "that location")
            response = f"""I see you're interested in {location}. Would you like to:

1. See **{industry} companies** specifically in {location}
2. See **all types of companies** in {location} (new search)

Just let me know which you prefer, or tell me more about what you're looking for!"""

        elif reason == "industry_after_location":
            location = current.get("location", "that location")
            industry = new_context.get("industry", "that industry")
            response = f"""I notice you mentioned {industry}. Would you like to:

1. See **{industry} companies** in {location} (refining current search)
2. See **{industry} companies** anywhere (new search)

Which would be more helpful?"""

        elif reason == "no_previous_search":
            response = """I'd be happy to show you more companies! However, I don't have a previous search to continue from.

Could you tell me what type of companies you're interested in? For example:
- An industry (like "AI companies" or "fintech startups")
- A location (like "companies in Amsterdam")
- A company type (like "scale-ups" or "remote-first companies")"""

        else:
            response = """I want to make sure I understand what you're looking for. Could you clarify:

Are you looking to:
- Continue exploring the same type of companies?
- Refine your current search with additional criteria?
- Start a completely new search?

Just let me know what would be most helpful!"""

        logger.info(f"[{thread_id}] ResponseService: generated contextual clarification for reason: {reason}")

        return {
            "response": response,
            "metadata": {
                "reason": reason,
                "generated_at": datetime.now().isoformat(),
                "context": clarification_context
            }
        }

    def _create_pending_clarifications(
        self,
        extracted_fields: Dict[str, Any],
        pending_clarifications: List[Dict[str, Any]],
        turn_count: int,
        thread_id: str
    ) -> tuple:
        """
        Create pending clarification questions for missing fields.
        Returns (clarification_text, updated_pending_list).
        """
        extracted = extracted_fields or {}
        pending = list(pending_clarifications) if pending_clarifications else []

        # Detect what's missing for search
        missing_fields = []
        if not extracted.get("target_industry"):
            missing_fields.append(("target_industry", "What industry are you interested in?"))
        if not extracted.get("location"):
            missing_fields.append(("location", "What location are you looking for?"))

        # Check for existing open questions
        open_questions = [c for c in pending if c.get("status") == "open"]

        if open_questions:
            logger.info(f"[{thread_id}] ResponseService: repeating existing clarification: {open_questions[0]['question_id']}")
            return open_questions[0]["question_text"], pending

        # Create new clarification if we have missing fields
        if missing_fields:
            field_name, question_text = missing_fields[0]  # Ask one at a time
            question_id = f"q{turn_count}_{field_name}"

            new_clarification = {
                "question_id": question_id,
                "asked_field": field_name,
                "question_text": question_text,
                "asked_at_turn": turn_count,
                "status": "open"
            }

            pending.append(new_clarification)
            logger.info(f"[{thread_id}] ResponseService: created clarification {question_id} for field '{field_name}'")
            return question_text, pending

        return None, pending

    def _generate_new_search_prompt(self) -> str:
        """Generate prompt for new search request."""
        return (
            "Perfect! Let's start a fresh search. What are you looking for?\n\n"
            "You can search by:\n"
            "• **Industry** → 'FinTech companies' or 'Music Technology'\n"
            "• **Location** → 'Companies in Amsterdam' or 'Remote opportunities'\n"
            "• **Company type** → 'Startups' or 'Enterprise companies'\n"
            "• **Combination** → 'FinTech startups in London'\n\n"
            "What interests you most?"
        )

    async def _generate_search_criteria_clarification(
        self,
        context: Dict[str, Any],
        profile: Dict[str, Any],
        thread_id: str
    ) -> str:
        """Generate search criteria clarification using LLM."""
        from core.llm import llm
        import json

        profile_context = (
            json.dumps(prepare_profile_for_llm(profile), indent=2)
            if profile
            else "No profile information yet"
        )

        prompt = f"""Generate a helpful clarification question for a user who wants to search for companies but hasn't provided enough criteria.

USER PROFILE:
{profile_context}

CONVERSATION CONTEXT:
- Turn count: {context.get('turn_count', 0) if context else 0}
- Previous searches: {len(context.get('search_history', [])) if context else 0}

Generate a question that:
1. Asks for specific search criteria (industry, location, company type)
2. Gives concrete examples
3. Is encouraging and helpful
4. Takes their profile into account if available

Keep it conversational and action-oriented."""

        try:
            response = await llm.ainvoke(prompt)
            return response.content.strip()
        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; LLM clarification is best-effort.
            logger.warning(f"[{thread_id}] ResponseService: LLM clarification failed: {e}")
            return (
                "What kind of companies are you looking for? You can tell me:\n"
                "• An industry (e.g., 'fintech', 'sustainability', 'robotics')\n"
                "• A location (e.g., 'Amsterdam', 'remote', 'Berlin')\n"
                "• A company type (e.g., 'startups', 'enterprises')\n"
                "• Or combine them (e.g., 'AI startups in London')"
            )

    def _generate_company_clarification(self) -> str:
        """Generate company-specific clarification."""
        return (
            "Which company would you like to know more about?\n"
            "Just tell me the company name and I'll find information for you."
        )

    async def _generate_intent_clarification(self, message: str, thread_id: str) -> str:
        """Generate intent clarification using LLM."""
        from core.llm import llm

        prompt = f"""The user said: "{message}"

I'm not sure what they want to do. Generate a helpful response that:
1. Acknowledges their message
2. Explains what I can help with
3. Gives specific examples
4. Asks a clarifying question

Keep it friendly and helpful."""

        try:
            response = await llm.ainvoke(prompt)
            return response.content.strip()
        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; LLM intent clarification is best-effort.
            logger.warning(f"[{thread_id}] ResponseService: LLM intent clarification failed: {e}")
            return (
                "I want to help you find great opportunities! You can:\n"
                "• Search for companies: 'show me companies in solar energy'\n"
                "• Explore by location: 'tech companies in Paris'\n"
                "• Get specific: 'tell me about Tesla'\n"
                "• Or share your background and I'll guide you\n\n"
                "What would you like to do?"
            )

    def _generate_general_clarification(self) -> str:
        """Generate enhanced general clarification with helpful examples."""
        clarifications = [
            "I'd love to help you find the perfect career opportunity! To give you the most relevant suggestions, could you be more specific?\n\n💡 For example:\n• 'Show me fintech companies in London'\n• 'Find AI startups for software engineers'\n• 'I'm looking for healthcare companies in Amsterdam'\n\nWhat industry, location, or type of role interests you most?",

            "Great! I'm here to help you discover amazing companies. To provide the best matches, I need to understand what you're looking for.\n\n🎯 Try being more specific like:\n• 'Find remote-friendly startups in Europe'\n• 'Show me companies that use Python and React'\n• 'I want to work at a Series B fintech company'\n\nWhat would you like to focus on?",

            "I'm excited to help you find your next career move! To give you tailored suggestions, could you share more details?\n\n💼 Some helpful details might be:\n• Industry (fintech, healthcare, AI, etc.)\n• Location preference (London, San Francisco, remote)\n• Company stage (startup, scaleup, enterprise)\n• Your background or role\n\nWhat matters most to you in your search?"
        ]

        # Simple rotation based on current time
        index = datetime.now().minute % len(clarifications)
        return clarifications[index]

    def should_request_clarification(
        self,
        extraction_metadata: Dict[str, Any],
        clarification_confidence_min: float = 0.3
    ) -> bool:
        """
        Determine if clarification should be requested.
        Stateless helper for routing decisions.
        """
        metadata = extraction_metadata or {}

        # Check for explicit clarification need
        if metadata.get("needs_clarification"):
            return True

        # Check for ambiguous intent
        intent = metadata.get("intent", "")
        if intent == "ambiguous_refinement":
            return True

        # Check for very low confidence
        confidence = metadata.get("confidence", 0.0)
        if confidence < clarification_confidence_min and intent != "greeting":
            return True

        return False


# Singleton instance for convenience
_response_service: Optional[ResponseService] = None


def get_response_service() -> ResponseService:
    """Get or create the response service singleton."""
    global _response_service
    if _response_service is None:
        _response_service = ResponseService()
    return _response_service
