# backend/graph/nodes/response.py
"""
Enhanced response generation with context-aware natural language generation
Implements sophisticated response strategies with full observability
"""

from graph.state import ConversationState, ConversationPhase
from core.llm import llm
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from utils.workflow_monitor import log_workflow_summary
from utils.pii import (
    prepare_profile_for_llm,
    sanitize_previous_sessions_for_llm,
    sanitize_user_fact_sheet_for_llm,
)
from config.settings import Settings
# NOTE: search_recruiters import removed - recruiters now come from parallel search in search node
from typing import Dict, Any, List
import json
import logging
import statistics
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from collections import Counter
from datetime import datetime

# Load settings for feature flags
_settings = Settings()

# Configure detailed logging
logger = logging.getLogger(__name__)
error_handler = get_error_handler("response")

# Response templates and strategies
RESPONSE_STRATEGIES = {
    "companies_found": {
        "template": "results_with_companies",
        "use_llm": True,
        "include_actions": True
    },
    "no_results": {
        "template": "no_results_helpful",
        "use_llm": True,
        "include_suggestions": True
    },
    "greeting": {
        "template": "personalized_greeting", 
        "use_llm": False,
        "include_guidance": True
    },
    "acknowledge_info": {
        "template": "acknowledge_and_guide",
        "use_llm": True,
        "include_next_steps": True
    },
    "error_recovery": {
        "template": "helpful_error",
        "use_llm": False,
        "include_alternatives": True
    },
    "company_exploration": {
        "template": "company_exploration",
        "use_llm": True,
        "include_career_insights": True
    },
    "general_helpful": {
        "template": "general_helpful",
        "use_llm": True,
        "include_guidance": True
    },
    "handle_frustration": {
        "template": "acknowledge_frustration",
        "use_llm": True,
        "include_empathy": True,
        "include_actions": True
    },
    "clarify_vague": {
        "template": "clarify_naturally",
        "use_llm": True,
        "include_examples": True,
        "include_guidance": True
    }
}

# Response quality thresholds
QUALITY_THRESHOLDS = {
    "min_length": 50,
    "max_length": 3000,
    "min_helpfulness_score": 0.7
}

# Phase 3.3 Hardening: Prompt versioning for A/B testing and regression tracking
PROMPT_VERSION = "v2.0"


# Phase 3.1 Hardening: Centralized inline display count logic
def _calculate_inline_display_count(context: Dict[str, Any]) -> int:
    """
    Calculate how many companies to show inline in the response message.

    Logic:
    - 1: Specific company query ("tell me about X")
    - 2: Industry + location search (focused)
    - 3: Broad search (industry OR location only)
    - 2-3: Continuation queries

    This function replaces duplicated logic in multiple places.
    """
    if context.get("has_resolved_reference"):
        return 1  # Specific company query

    has_industry = bool(context.get("industry") or context.get("search_context", {}).get("industry"))
    has_location = bool(context.get("location") or context.get("search_context", {}).get("location"))
    is_continuation = context.get("is_continuation", False)

    if has_industry and has_location:
        return 2  # Focused search
    elif has_industry or has_location:
        return 3  # Broad search
    elif is_continuation:
        return 2  # Continuation
    else:
        return 3  # Default broad


# Natural content analysis patterns
FRUSTRATION_PATTERNS = [
    r'\b(fuck|fucking|damn|shit|suck|sucks|hate)\b',
    r'\b(terrible|awful|useless|crap|bullshit)\b',
    r'\b(frustrated|annoyed|pissed|angry)\b'
]

VAGUE_PATTERNS = [
    r'^\s*(help|job|work|companies?)\s*$',
    r'^\s*i\s+(want|need)\s+(a\s+)?(job|work)\s*$',
    r'^\s*find\s+me\s+(something|anything)\s*$'
]

import re
COMPILED_FRUSTRATION = [re.compile(p, re.IGNORECASE) for p in FRUSTRATION_PATTERNS]  
COMPILED_VAGUE = [re.compile(p, re.IGNORECASE) for p in VAGUE_PATTERNS]

@track_node_execution("response")
async def generate_contextual_response(state: ConversationState) -> ConversationState:
    """
    Enhanced contextual response generation with comprehensive observability
    
    Features:
    - Context-aware response strategies
    - LLM-powered natural language generation
    - Response quality validation
    - Personalization based on user profile
    - Action-oriented guidance
    - Comprehensive logging and metrics
    """
    thread_id = state.get("thread_id", "unknown")
    turn = state.get("turn_count", 0)

    logger.info(f"\n{'='*80}")
    logger.info(f"RESPONSE NODE - CONTEXTUAL RESPONSE GENERATION")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    response_start_time = datetime.now()
    
    try:
        # Check for pre-set responses
        if state.get("user_greeting"):
            logger.info(f"[{thread_id}] Using pre-set greeting response")
            state["response"] = state["user_greeting"]
            state["response_type"] = "greeting"
            _log_response_metrics(state, response_start_time, thread_id)
            return state
        
        if state.get("response"):
            logger.info(f"[{thread_id}] Response already set by previous node")
            _check_and_add_panel_data(state, thread_id)
            # NOTE: Tiering is now applied in execute_search node (search orchestration)
            # Companies in panel_data are already tiered before reaching response generation
            _log_response_metrics(state, response_start_time, thread_id)
            return state
        
        # Gather response context
        response_context = _gather_response_context(state)
        
        # Log response context
        _log_response_context(response_context, thread_id)
        
        # Determine response strategy
        response_strategy = _determine_response_strategy(response_context, thread_id)
        
        # Generate response using selected strategy
        response_result = await _generate_response_with_strategy(
            response_strategy, response_context, thread_id
        )
        
        # Validate and enhance response
        validated_response = _validate_and_enhance_response(
            response_result, response_context, thread_id
        )
        
        # Update state with response
        _update_state_with_response(state, validated_response, response_strategy, thread_id)

        # CRITICAL FIX: Always check and add panel_data when companies exist
        _check_and_add_panel_data(state, thread_id)
        # NOTE: Tiering is now applied in execute_search node (search orchestration)
        # Companies in panel_data are already tiered before reaching response generation

        # Log response completion
        _log_response_completion(validated_response, response_start_time, thread_id)

        # Log complete workflow execution path for monitoring
        log_workflow_summary(thread_id)

        return state
        
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; response node should only fall back on expected transport/shape errors.
        error_id = error_handler.capture_error(
            e, 
            thread_id=thread_id,
            context={"stage": "response_generation"}
        )
        
        logger.error(f"[{thread_id}] Response generation error: {error_id}")
        
        # Graceful fallback response
        fallback_response = _generate_fallback_response(state, error_id)
        state["response"] = fallback_response
        state["response_type"] = "error_fallback"
        
        return state

def _determine_inline_display_count(
    intent: str,
    user_message: str,
    total_companies: int,
    current_search: Dict[str, Any]
) -> int:
    """
    Determine how many companies to display inline (1-3) based on query specificity.

    Args:
        intent: User intent (search_companies, get_more_results, etc.)
        user_message: The actual user message
        total_companies: Total number of companies available
        current_search: Current search criteria with industry, location, etc.

    Returns:
        Number of companies to display inline (1-3)
    """
    # Default to 2 companies
    default_count = 2

    # Check for specific company name mentions (indicates high specificity)
    # Common patterns: "tell me about X", "show me X", "info on X"
    specific_patterns = [
        "tell me about",
        "info on",
        "information on",
        "details about",
        "about the company",
    ]

    message_lower = user_message.lower()

    # If mentioning a specific company, show just 1
    if any(pattern in message_lower for pattern in specific_patterns):
        logger.info(f"📊 Inline count = 1 (specific company query detected)")
        return 1

    # "Show more" or continuation - show 2-3
    if intent in ["get_more_results", "refine_search"]:
        # If lots of companies, show 3; otherwise 2
        # FIX: Add null check for total_companies before comparison
        count = 3 if (total_companies is not None and total_companies >= 5) else 2
        logger.info(f"📊 Inline count = {count} (continuation query)")
        return count

    # Broad search - check specificity based on search params
    if current_search:
        has_industry = bool(current_search.get("industry"))
        has_location = bool(current_search.get("location"))
        has_stage_pref = bool(current_search.get("target_company_type"))

        # More specific search (industry + location) → 2 companies
        # Less specific (just industry or location) → 3 companies
        if has_industry and has_location:
            logger.info(f"📊 Inline count = 2 (specific search with industry + location)")
            return 2
        elif has_industry or has_location or has_stage_pref:
            logger.info(f"📊 Inline count = 3 (broad search)")
            return 3

    # Default: show 2 companies
    logger.info(f"📊 Inline count = {default_count} (default)")
    return default_count


def _check_and_add_panel_data(state: ConversationState, thread_id: str):
    """
    CRITICAL FIX: Merge enrichment data while preserving DB identity fields.

    Uses stable join key pattern:
    - Primary join key: company_id or id (for DB companies)
    - Fallback join key: normalized name (for LLM-only companies)
    - Merge = Start with DB company dict → Overlay ONLY enrichment fields
    - NEVER overwrite DB identity fields

    NOTE: This is a sync wrapper. Tiering is applied in the async response node.
    """

    # ==========================================================================
    # FIELD DEFINITIONS: Identity (never overwrite) vs Enrichment (can overlay)
    # ==========================================================================
    DB_IDENTITY_FIELDS = {"id", "company_id", "source", "name", "website", "location",
                          "industry", "description", "ticker", "language", "location_data"}

    ENRICHMENT_FIELDS = {"match_reasons", "positioning_advice", "career_intelligence",
                         "skill_match_score", "industry_fit_score", "overall_career_score",
                         "key_insights", "relevance_score", "insights", "overall_score"}

    def _get_join_key(company: dict) -> str:
        """Get stable join key: prefer company_id/id, fallback to normalized name."""
        cid = company.get("company_id") or company.get("id")
        if cid:
            return f"id:{cid}"
        # Fallback for LLM-only companies: normalized name
        name = (company.get("name") or "").lower().strip()
        return f"name:{name}"

    # Get context to check for force_fresh_search flag
    context = state.get("conversation_context", {})
    force_fresh_search = context.get("force_fresh_search", False)

    # Get current companies from the search
    enriched_results = state.get("enriched_results", [])
    query_results = state.get("query_results", {})
    companies_from_query = query_results.get("companies", [])

    # Note: verbose logging for response strategy decision path (use LOG_LEVEL=DEBUG)
    logger.info(f"[{thread_id}] 🔍 RESPONSE DATA SELECTION DEBUG:")
    logger.info(f"   - force_fresh_search: {force_fresh_search}")
    logger.info(f"   - enriched_results count: {len(enriched_results)}")
    logger.info(f"   - companies_from_query count: {len(companies_from_query)}")

    # ==========================================================================
    # STABLE JOIN KEY MERGE PATTERN
    # ==========================================================================
    # Always use this pattern regardless of force_fresh_search flag
    # Start with DB companies, overlay enrichment fields only
    # ==========================================================================

    if companies_from_query:
        # Build lookup of enriched companies by stable join key
        enriched_lookup = {}
        for comp in enriched_results:
            key = _get_join_key(comp)
            enriched_lookup[key] = comp

        # Merge: Start with DB company, overlay ONLY enrichment fields
        companies_to_display = []
        for company in companies_from_query:
            # Start with full DB company dict (preserves all identity fields)
            merged = company.copy()

            # Find matching enriched version
            key = _get_join_key(company)
            if key in enriched_lookup:
                enriched_version = enriched_lookup[key]

                # Overlay ONLY enrichment fields (never overwrite DB identity)
                for field in ENRICHMENT_FIELDS:
                    enriched_value = enriched_version.get(field)
                    if enriched_value is not None:
                        merged[field] = enriched_value

                # SAFETY NET: Backfill overall_score only when missing (not when 0)
                # If enriched explicitly set 0.0, respect it; only backfill when None
                original_score = company.get("overall_score")
                enriched_score = merged.get("overall_score")
                if original_score is not None and enriched_score is None:
                    merged["overall_score"] = original_score

                logger.debug(f"[{thread_id}] 🔧 Merged enrichment for {company.get('name')}")

            companies_to_display.append(merged)

        # ==========================================================================
        # RUNTIME INVARIANT ASSERTION: Prove DB identity fields preserved
        # ==========================================================================
        for company in companies_to_display:
            original_id = None
            # Find original company by join key
            key = _get_join_key(company)
            for orig in companies_from_query:
                if _get_join_key(orig) == key:
                    original_id = orig.get("company_id") or orig.get("id")
                    break

            if original_id:
                # INVARIANT: DB companies must preserve identity after merge
                preserved_id = company.get("company_id") or company.get("id")
                assert preserved_id == original_id, \
                    f"MERGE BUG: company_id lost for {company.get('name')}, expected {original_id}, got {preserved_id}"

                logger.info(
                    f"[{thread_id}] ✅ MERGE INVARIANT: {company.get('name')} "
                    f"preserved company_id={original_id}, source={company.get('source')}"
                )

        logger.info(f"[{thread_id}] 🔄 Using DB-preserving merge: {len(companies_to_display)} companies")

    elif enriched_results:
        # No DB companies - use enriched_results directly (already has all fields)
        companies_to_display = enriched_results
        logger.info(f"[{thread_id}] ✅ Using enriched results (no DB companies): {len(enriched_results)} companies")
    else:
        # No companies at all
        companies_to_display = []
        logger.info(f"[{thread_id}] ⚠️ No companies available")

    # Sprint 3b Story 1: Apply Now panel — only companies with matching open jobs (internal A/B).
    if companies_to_display:
        _n = len(companies_to_display)
        companies_to_display = [c for c in companies_to_display if c.get("tier") in ("A", "B")]
        if len(companies_to_display) != _n:
            logger.info(
                f"[{thread_id}] Apply Now panel filter: {len(companies_to_display)}/{_n} companies kept"
            )

    # ==========================================================================
    # Match guardrail: tier + tier_reason + match_quality before UI serialization
    # ==========================================================================
    for company in companies_to_display:
        if "tier" not in company or not company.get("tier"):
            has_id = bool(company.get("id") or company.get("company_id"))
            company["is_verified"] = has_id
            company["tier_reason"] = company.get("tier_reason") or "Match details unavailable"
            logger.warning(
                f"[{thread_id}] ⚠️ MATCH GUARDRAIL: {company.get('name', 'Unknown')} "
                f"missing internal tier after Apply Now filter (verified={has_id})"
            )
        if "tier_reason" not in company or not company.get("tier_reason"):
            company["tier_reason"] = "Open roles aligned with your search"
        t = company.get("tier")
        if t == "A" and not company.get("match_quality"):
            company["match_quality"] = "role_match"
        elif t == "B" and not company.get("match_quality"):
            company["match_quality"] = "skills_match"

    # Story 5 Step 4: Surface "why" for companies from transferable industries
    # When search used KG transferable industries (no explicit target_industry), explain why
    transferable_industries = query_results.get("retrieval_metadata", {}).get("transferable_industries") or []
    profile_for_role = state.get("profile") or {}
    target_role_display = profile_for_role.get("target_role") or profile_for_role.get("current_role") or "your role"
    if transferable_industries and target_role_display:
        transferable_set = {str(i).strip().lower() for i in transferable_industries}
        for company in companies_to_display:
            industry = company.get("industry") or (company.get("industries") or [None])[0]
            if industry and str(industry).strip().lower() in transferable_set:
                opportunity_label = company.get("opportunity_label", "")
                opportunity_phrase = f" — {opportunity_label.replace('_', ' ')} opportunity" if opportunity_label else ""
                company["transferable_why"] = (
                    f"Your {target_role_display} background transfers well to {industry}"
                    f"{opportunity_phrase}."
                )

    if companies_to_display:
        from services.search.apply_now_contract import compute_apply_now_distribution

        dist = compute_apply_now_distribution(companies_to_display)
        logger.info(
            f"[{thread_id}] 📊 PANEL APPLY NOW AUDIT: role_match={dist['role_match']}, "
            f"skills_match={dist['skills_match']}"
        )

    if companies_to_display:
        from services.search.company_fields import transform_company_for_frontend

        context = state.get("conversation_context", {})
        metadata = state.get("extraction_metadata", {})

        # Get shown companies from correct context location (FIXED)
        shown_companies = context.get("shown_companies", [])

        # Determine if this is a continuation
        intent = metadata.get("intent", "")
        is_continuation = intent in ["get_more_results", "refine_search"]

        # Get user message and current search for inline count determination
        user_message = state.get("current_message", "")
        current_search = context.get("current_search", {})

        # Determine how many companies to show inline (1-3)
        inline_display_count = _determine_inline_display_count(
            intent=intent,
            user_message=user_message,
            total_companies=len(companies_to_display),
            current_search=current_search
        )

        # Check if we already have panel_data (for logging)
        existing_panel_data = state.get("panel_data")
        if existing_panel_data:
            logger.info(f"[{thread_id}] Updating existing panel_data with new companies")

        # Apply canonical field transform so chat returns identical fields to /browse
        transformed = [transform_company_for_frontend(c) for c in companies_to_display[:10]]

        # ALWAYS create/update panel data when we have companies
        panel_data = {
            "action": "show_companies",
            "companies": transformed,  # The NEW companies
            "inline_display_count": inline_display_count,  # NEW: How many to show inline
            "isNewSearch": not is_continuation,
            "totalShown": len(shown_companies),  # Total from context
            "previouslyShown": shown_companies if is_continuation else [],
            "searchContext": {
                "intent": intent,
                "continuation": is_continuation,
                "total_available": len(companies_to_display),
                "query_override_info": query_results.get("query_override_info", {})
            },
            # Server-driven feature flags for frontend UI elements
            "features": {
                "show_graph_enrich": _settings.enable_graph_enrich
            }
        }
        
        # For continuations, we might want to include both old and new
        if is_continuation and existing_panel_data:
            # Get the previously shown companies from the existing panel
            old_companies = existing_panel_data.get("companies", [])
            
            # Option 1: Replace with new companies only (current behavior you want)
            panel_data["companies"] = companies_to_display[:10]
            panel_data["newCompaniesCount"] = len(companies_to_display[:10])
            panel_data["previousCompaniesCount"] = len(old_companies)
            
            # Option 2: Append new to old (if you want cumulative display)
            # panel_data["companies"] = old_companies + companies_to_display[:10]
        
        state["panel_data"] = panel_data

        logger.info(f"[{thread_id}] ✅ PANEL DATA {'UPDATED' if existing_panel_data else 'CREATED'}:")
        logger.info(f"  - Companies to display: {len(panel_data['companies'])}")
        logger.info(f"  - Inline display count: {inline_display_count}")
        logger.info(f"  - Is continuation: {is_continuation}")
        logger.info(f"  - Total shown so far: {len(shown_companies)}")
        logger.info(f"  - Intent: {intent}")

        # Log first company name for debugging
        if panel_data['companies']:
            first_company = panel_data['companies'][0].get('name', 'Unknown')
            logger.info(f"  - First company in panel: {first_company}")
            # AUDIT: Check what fields are in panel_data companies
            print(f"[AUDIT] Panel company fields: {list(panel_data['companies'][0].keys())}")
            print(f"[AUDIT] Has career_intelligence: {'career_intelligence' in panel_data['companies'][0]}")
    else:
        logger.info(f"[{thread_id}] No companies found for panel display")

def _gather_response_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive context for response generation"""

    enriched_results = state.get("enriched_results", [])
    query_results = state.get("query_results", {})
    metadata = state.get("extraction_metadata", {})
    context = state.get("conversation_context", {})
    profile = state.get("profile", {})
    routing_decision = state.get("routing_decision", {})

    # Get search context for better continuation handling
    # BUGFIX: Read from state["search_context"] (canonical location) since dual-writes
    # to conversation_context["current_search"] were removed in Phase 4 migration
    search_context = state.get("search_context") or context.get("search_context", {})

    # shown_companies: Read from conversation_context (written by post_search_context.py)
    # Contains full company objects for "tell me more" type queries
    shown_companies = context.get("shown_companies", [])

    # STRUCTURAL FIX: Check for resolved references ("tell me about the first one")
    # Two sources of resolution:
    # 1. reference_resolver node → state["reference_resolution"]
    # 2. turn_utils.py → extraction_metadata["turn_classification"]["signals"]["positional_resolution"]
    reference_resolution = state.get("reference_resolution", {})
    resolved_companies = reference_resolution.get("resolved_companies", [])

    # Fallback: Check extraction_metadata for positional_resolution (turn_utils path)
    if not resolved_companies:
        extraction_metadata = state.get("extraction_metadata", {})
        turn_classification = extraction_metadata.get("turn_classification", {})
        signals = turn_classification.get("signals", {})
        positional_resolution = signals.get("positional_resolution", {})

        if positional_resolution.get("resolved") and positional_resolution.get("target_company"):
            # turn_utils resolved a positional reference (e.g., "the first one")
            target_company = positional_resolution["target_company"]
            resolved_companies = [{"company": target_company, "method": "positional", "confidence": 0.9}]
            logging.info(f"[{thread_id}] Using positional_resolution from turn_utils: {target_company.get('name', 'unknown')}")

    # Track if we have a resolved reference (for strategy selection)
    has_resolved_reference = False
    if resolved_companies:
        # When user referenced specific companies, use them as the primary focus
        # This enables "tell me more about the first one" to work
        enriched_results = [r["company"] for r in resolved_companies if "company" in r]
        has_resolved_reference = True
        logging.info(f"Using {len(enriched_results)} resolved reference(s) for response")

    # BUGFIX: conversation_context["current_search"] is no longer written (dual-writes removed).
    # Use state["search_context"] as canonical source, fall back to conversation_context for legacy.
    current_criteria = search_context if isinstance(search_context, dict) else context.get("current_search", {})
    thread_id = state.get("thread_id", "unknown")
    logging.debug(f"🟡 Response Generation [{thread_id}]: Using current_criteria = {current_criteria}")

    # Check multiple sources for companies
    companies_from_query = query_results.get("companies", [])
    companies_to_use = enriched_results or companies_from_query

    # Get events from query_results (populated by parallel search)
    events = query_results.get("events", [])

    # Determine intent and continuation status
    intent = metadata.get("intent", "unclear")
    is_continuation = intent in ["get_more_results", "refine_search"]

    # Calculate inline_display_count using the same logic as panel_data (FIX: prevent count mismatch)
    user_message = state.get("current_message", "")
    inline_display_count = _determine_inline_display_count(
        intent=intent,
        user_message=user_message,
        total_companies=len(companies_to_use),
        current_search=current_criteria
    )

    # ═══════════════════════════════════════════════════════════════════════════
    # CAREER INTELLIGENCE AGGREGATION (Phase 4 - SIMPLIFIED)
    # ═══════════════════════════════════════════════════════════════════════════
    # PRINCIPLE: Extract only what message needs - cards carry the detail
    # - Top 2 companies (for highlighting by name)
    # - ONE common skill gap (for unique insight)
    # - Career trajectory (optional, for career path insight)
    # ═══════════════════════════════════════════════════════════════════════════

    career_intelligence_summary = {}
    if enriched_results:
        # Sort companies by overall career score to find standouts
        sorted_companies = sorted(
            enriched_results,
            key=lambda c: c.get("overall_career_score", 0.5),
            reverse=True
        )

        # Phase 2.2 Hardening: Increased from 2 to 4 companies for richer standouts
        top_companies = [c.get("name") for c in sorted_companies[:4] if c.get("name")]

        # Find common skill gaps across companies
        all_skill_gaps = []
        for company in enriched_results[:5]:  # Sample top 5 companies
            career_intel = company.get("career_intelligence", {})
            skill_gap = career_intel.get("skill_gap", {})
            priority_skills = skill_gap.get("priority_skills_to_learn", [])
            all_skill_gaps.extend(priority_skills[:2])  # Top 2 from each company

        # Phase 2.2 Hardening: Get top 2 skill gaps instead of 1
        skill_counts = Counter(all_skill_gaps)
        top_skill_gaps = [skill for skill, _ in skill_counts.most_common(2)]
        common_skill = top_skill_gaps[0] if top_skill_gaps else None

        # Get career trajectory from first company (applies to user)
        first_intel = sorted_companies[0].get("career_intelligence", {}) if sorted_companies else {}
        career_path = first_intel.get("career_path", {})

        # Build simplified summary - expanded for richer messages
        career_intelligence_summary = {
            "top_companies": top_companies,  # ["Fastned", "GreenFlux", "NewMotion", "EVBox"]
            "common_skill_gap": common_skill,  # "distributed energy systems"
            "skill_gaps": top_skill_gaps,  # Phase 2.2: Now includes top 2 gaps
            "next_level_name": career_path.get("next_level_name", ""),  # "Director"
            "years_to_next": career_path.get("years_to_next_level", ""),  # "2-3 years"
        }

    return {
        # Results information
        "has_companies": bool(companies_to_use),
        "company_count": len(companies_to_use),
        "companies": companies_to_use,
        "event_count": len(events),  # NEW: Actual event count from parallel search
        "events": events,  # NEW: Include events for reference
        "search_success": query_results.get("success", False),
        "search_source": query_results.get("source", "unknown"),
        "search_performance": query_results.get("performance_metrics", {}),
        "processing_info": query_results.get("processing_info", {}),  # NEW: Verification transparency data
        "verification_stats": query_results.get("processing_info", {}).get("verification_stats", {}),  # NEW: Direct access
        "inline_display_count": inline_display_count,  # FIX: Use same count as panel_data
        
        # Intent and extraction
        "intent": intent,
        "confidence": metadata.get("confidence", 0.0),
        "extraction_success": metadata.get("success", False),
        "reasoning": metadata.get("reasoning", ""),
        
        # Conversation context
        "conversation_phase": context.get("conversation_phase", ConversationPhase.GREETING),
        "turn_count": context.get("turn_count", 0),
        "shown_companies_total": len(shown_companies),
        "previously_shown_companies": shown_companies,
        "is_continuation": is_continuation,
        "is_refinement": intent == "refine_search",
        "previous_searches": len(context.get("search_history", [])),
        "current_search_criteria": current_criteria,

        # Search context (canonical) — needed by _detect_sparse_criteria
        "search_context": search_context,
        "industry": search_context.get("industry") if isinstance(search_context, dict) else None,
        "location": search_context.get("location") if isinstance(search_context, dict) else None,
        "role": search_context.get("role") if isinstance(search_context, dict) else None,

        # User profile for personalization
        "user_profile": profile,
        "user_name": profile.get("resume_full_name"),
        "user_role": profile.get("current_role"),
        "user_goal": profile.get("target_role"),  # Using target_role instead of deprecated career_goal
        "user_experience": profile.get("years_experience"),
        "profile_completeness": len(profile),
        
        # Routing and response hints
        "response_type_hint": state.get("response_type"),
        "routing_confidence": state.get("routing_confidence", 0.5),
        "routing_reason": routing_decision.get("reason", "unknown"),

        # Career intelligence summary (Phase 4)
        "career_intelligence_summary": career_intelligence_summary,

        # Reference resolution (for positional references like "the first one")
        "has_resolved_reference": has_resolved_reference,

        # Message context
        "current_message": state.get("current_message", ""),
        "thread_id": state.get("thread_id"),
        "timestamp": datetime.now().isoformat(),

        # Story 14: cross-session memory (LangGraph store)
        "user_fact_sheet": state.get("user_fact_sheet") or {},
        "previous_sessions": state.get("previous_sessions") or [],
    }

def _determine_response_strategy(context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Determine the most appropriate response strategy"""
    
    logger.info(f"[{thread_id}] Determining response strategy")
    
    intent = context["intent"]
    has_companies = context["has_companies"]
    company_count = context["company_count"]
    response_type_hint = context.get("response_type_hint")
    is_continuation = context["is_continuation"]
    
    # Log strategy determination context
    logger.info(f"[{thread_id}] Strategy context:")
    logger.info(f"  - Intent: {intent}")
    logger.info(f"  - Has companies: {has_companies} (count: {company_count})")
    logger.info(f"  - Is continuation: {is_continuation}")
    logger.info(f"  - Response hint: {response_type_hint}")
    
    # Natural content analysis - check for frustration or vague queries
    current_message = context.get("current_message", "")
    
    # Check for frustration/profanity - handle with empathy
    frustration_detected = any(pattern.search(current_message) for pattern in COMPILED_FRUSTRATION)
    if frustration_detected:
        logger.info(f"[{thread_id}] Detected frustration in message - using empathetic response")
        strategy_name = "handle_frustration"
    
    # Check for very vague queries - provide natural clarification
    elif any(pattern.search(current_message) for pattern in COMPILED_VAGUE):
        logger.info(f"[{thread_id}] Detected vague query - providing natural clarification")
        strategy_name = "clarify_vague"
    
    # Standard strategy selection logic for 5-intent system
    elif intent == "ask_information" or response_type_hint == "answer_question":
        # Handle any information request (replaces explore_company + ask_question)
        # STRUCTURAL FIX: When user referenced a specific company ("the first one"),
        # use company_exploration strategy to provide details about that company
        has_resolved_reference = context.get("has_resolved_reference", False)
        if has_resolved_reference and has_companies:
            strategy_name = "company_exploration"
            logger.info(f"[{thread_id}] Using company_exploration for resolved reference")
        elif response_type_hint == "company_exploration":
            strategy_name = "company_exploration"
        else:
            strategy_name = "general_helpful"
    elif intent == "conversation_flow" or response_type_hint == "conversation_flow":
        strategy_name = "greeting"
    elif response_type_hint == "acknowledge_and_guide":
        strategy_name = "acknowledge_info"
    elif has_companies and company_count > 0:
        # We have companies - use companies_found strategy
        strategy_name = "companies_found"
    elif intent == "share_info":
        strategy_name = "acknowledge_info"
    elif intent in ["search_companies", "get_more_results"] and not has_companies:
        strategy_name = "no_results"
    else:
        strategy_name = "general_helpful"
    
    # Get base strategy configuration
    base_strategy = RESPONSE_STRATEGIES.get(strategy_name, RESPONSE_STRATEGIES["general_helpful"])
    
    # Customize strategy based on context
    strategy = base_strategy.copy()
    strategy["name"] = strategy_name
    
    # Context-specific adjustments
    if is_continuation and not has_companies:
        strategy["template"] = "no_more_results"
        strategy["include_alternatives"] = True
    
    if context["turn_count"] > 5:
        strategy["include_conversation_reset"] = True
    
    if context["profile_completeness"] == 0:
        strategy["suggest_profile_building"] = True
    
    logger.info(f"[{thread_id}] Selected strategy: {strategy_name}")
    
    return strategy

async def _generate_response_with_strategy(strategy: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Generate response using the selected strategy"""
    
    strategy_name = strategy["name"]
    use_llm = strategy.get("use_llm", True)
    
    logger.info(f"[{thread_id}] Generating response with strategy: {strategy_name}")
    
    if use_llm:
        # LLM-powered response generation
        response_text = await _generate_llm_response(strategy, context, thread_id)
    else:
        # Template-based response generation
        response_text = _generate_template_response(strategy, context, thread_id)
    
    # Add strategy-specific enhancements
    enhanced_response = _enhance_response_with_strategy(
        response_text, strategy, context, thread_id
    )
    
    return {
        "text": enhanced_response,
        "strategy_used": strategy_name,
        "generation_method": "llm" if use_llm else "template",
        "enhancements_applied": list(strategy.keys()),
        "word_count": len(enhanced_response.split()),
        "char_count": len(enhanced_response)
    }

def _inject_long_term_memory_prefix(context: Dict[str, Any], prompt: str) -> str:
    """Prepend cross-session facts and episodic session summaries when present."""
    import json

    # Sprint 3c Story 3: store blobs can contain voice-synced PII — sanitize before Gemini
    fs = sanitize_user_fact_sheet_for_llm(context.get("user_fact_sheet") or {})
    ps = sanitize_previous_sessions_for_llm(context.get("previous_sessions") or [])
    if not fs and not ps:
        return prompt
    blocks = []
    if fs:
        try:
            blocks.append(
                "--- LONG-TERM MEMORY (facts from prior chats; stay consistent) ---\n"
                + json.dumps(fs, default=str)[:6000]
            )
        except (TypeError, ValueError):
            # TD1-2: Avoid blind exception handling; JSON serialization can fail for expected type issues.
            logger.exception("response._inject_long_term_memory_prefix: failed to serialize user_fact_sheet (using fallback string)")
            blocks.append("--- LONG-TERM MEMORY ---\n" + str(fs)[:4000])
    if ps:
        try:
            blocks.append(
                "--- PREVIOUS SESSION SUMMARIES ---\n" + json.dumps(ps, default=str)[:4000]
            )
        except (TypeError, ValueError):
            # TD1-2: Avoid blind exception handling; JSON serialization can fail for expected type issues.
            logger.exception("response._inject_long_term_memory_prefix: failed to serialize previous_sessions (using fallback string)")
            blocks.append("--- PREVIOUS SESSION SUMMARIES ---\n" + str(ps)[:4000])
    return "\n\n".join(blocks) + "\n\n" + prompt


async def _generate_llm_response(strategy: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> str:
    """Generate response using LLM with detailed prompt engineering"""
    
    strategy_name = strategy["name"]
    
    # Build comprehensive prompt based on strategy
    if strategy_name == "companies_found":
        prompt = _build_companies_found_prompt(context)
    elif strategy_name == "no_results":
        prompt = _build_no_results_prompt(context)
    elif strategy_name == "acknowledge_info":
        prompt = _build_acknowledge_info_prompt(context)
    elif strategy_name == "company_exploration":
        prompt = _build_company_exploration_prompt(context)
    elif strategy_name == "handle_frustration":
        prompt = _build_frustration_prompt(context)
    elif strategy_name == "clarify_vague":
        prompt = _build_clarification_prompt(context)
    else:
        prompt = _build_general_prompt(strategy, context)

    prompt = _inject_long_term_memory_prefix(context, prompt)
    
    logger.debug(f"[{thread_id}] Generated prompt for {strategy_name}: {len(prompt)} chars")
    
    try:
        response = await llm.ainvoke(prompt)
        response_text = response.content.strip()
        
        logger.debug(f"[{thread_id}] LLM response generated: {len(response_text)} chars")
        
        return response_text
        
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; degrade gracefully on expected LLM/transport failures.
        logger.exception("[%s] LLM response generation failed", thread_id)
        # Fallback to template
        return _generate_template_response(strategy, context, thread_id)

def _analyze_market_context(companies: List[Dict]) -> Dict[str, Any]:
    """Analyze hiring market from company data to provide market intelligence"""
    # Sprint 2b: active job counts moved to jobs table; estimate activity from
    # available company-level signals.
    total_jobs = 0
    job_counts: List[int] = []
    avg_job_count = 0

    # FIX: Use `or {}` for career_intelligence to handle None, then `or 0.5` for score
    skill_scores = [(c.get("career_intelligence") or {}).get("overall_match_score") or 0.5
                    for c in companies]
    avg_skill_match = statistics.mean(skill_scores) if skill_scores else 0.5

    # Sprint 2b: company_type dropped; use industry distribution instead.
    company_types = Counter(c.get("industry", "company") for c in companies)

    # Market sentiment based on job count (replaced phantom hiring_intent_score)
    if avg_job_count > 50:
        hiring_sentiment = "actively hiring"
    elif avg_job_count > 10:
        hiring_sentiment = "selectively hiring"
    else:
        hiring_sentiment = "hiring conservatively"

    return {
        "total_jobs": total_jobs,
        "avg_job_count": avg_job_count,
        "avg_skill_match": avg_skill_match,
        "company_types": company_types,
        "hiring_sentiment": hiring_sentiment
    }

def _format_company_types(type_counter: Counter) -> str:
    """Format company type distribution for display"""
    items = []
    for comp_type, count in type_counter.most_common(3):
        items.append(f"{count} {comp_type}{'s' if count > 1 else ''}")
    return ", ".join(items) if items else "various companies"


# ============================================
# SPARSE CRITERIA DETECTION (Phase 1.1 Hardening)
# ============================================

# ============================================
# EMOTIONAL STATE DETECTION (Phase 2.3 Hardening)
# ============================================

def _get_emotional_state(context: Dict[str, Any]) -> str:
    """
    Detect user's emotional state from message and context.

    Used to adjust response tone (empathetic if frustrated, enthusiastic if excited).
    """
    message = context.get("current_message", "").lower()

    # Check for frustration patterns
    frustration_words = ["useless", "terrible", "awful", "frustrated", "annoying",
                         "waste", "stupid", "dumb", "broken", "doesn't work", "hate"]
    if any(word in message for word in frustration_words):
        return "frustrated"

    # Check for explicit frustration from turn_classification
    turn_classification = context.get("turn_classification", {})
    if turn_classification.get("emotional_state") == "frustrated":
        return "frustrated"

    # Check for confusion patterns
    confusion_words = ["confused", "don't understand", "what do you mean", "lost", "unclear"]
    if any(word in message for word in confusion_words):
        return "confused"

    # Check for excitement/enthusiasm
    excitement_words = ["excited", "great", "perfect", "awesome", "love", "amazing"]
    if any(word in message for word in excitement_words):
        return "excited"

    return "neutral"


# ============================================
# USER PREFERENCE EXTRACTION (Phase 2.1 Hardening)
# ============================================

def _extract_user_preferences(context: Dict[str, Any]) -> List[str]:
    """
    Extract user's stated preferences from profile and context.

    Used to ensure responses acknowledge user's priorities
    (e.g., "Based on your preference for work-life balance...").
    """
    preferences = []

    # Check profile for explicit preferences (post 012 schema)
    profile = context.get("user_profile", {})

    # Remote work
    if profile.get("remote_preference") or profile.get("prefers_remote"):
        preferences.append("remote work")

    # Visa sponsorship
    # Story 6: align visa preference key with profile schema.
    if profile.get("needs_visa") or profile.get("visa_sponsorship_required"):
        preferences.append("visa sponsorship")

    # Company size preference
    company_size_pref = profile.get("preferred_company_size") or profile.get("company_size_preference")
    if company_size_pref:
        preferences.append(f"{company_size_pref} companies")

    # Career priority (growth / stability / balanced)
    cp = (profile.get("career_priority") or "").strip().lower()
    if cp == "growth":
        preferences.append("career growth opportunities")

    # Check search context for implicit preferences
    search_context = context.get("search_context", {})
    if search_context.get("remote_friendly"):
        if "remote work" not in preferences:
            preferences.append("remote work")
    if search_context.get("visa_support_required"):
        if "visa sponsorship" not in preferences:
            preferences.append("visa sponsorship")

    return preferences[:3]  # Limit to 3 for readability


def _detect_sparse_criteria(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect when user provided minimal search criteria.

    When user searches broadly (e.g., "remote visa companies" without industry/location),
    we need to acknowledge this in the response so they understand why results are diverse.

    Returns:
        Dict with:
        - is_sparse: bool - True if 2+ criteria missing
        - missing: List[str] - Which criteria were not specified
        - acknowledgment: str - Phrase to include in response
    """
    sparse = []

    # Check search_context (canonical source)
    search_context = context.get("search_context", {})

    # Also check direct context fields (fallback)
    industry = search_context.get("industry") or context.get("industry")
    location = search_context.get("location") or context.get("location")
    role = search_context.get("role") or context.get("role")

    if not industry:
        sparse.append("industry")
    if not location:
        sparse.append("location")
    if not role:
        sparse.append("role")

    # Build acknowledgment phrase
    if len(sparse) >= 2:
        missing_str = " or ".join(sparse[:2])  # Only mention first 2 for readability
        acknowledgment = f"Since you searched broadly without specifying {missing_str}, I found diverse results across sectors."
        narrowing_hint = "To get more targeted results, try specifying an industry like fintech or healthcare, or a location like Amsterdam or Berlin."
    else:
        acknowledgment = ""
        narrowing_hint = ""

    return {
        "is_sparse": len(sparse) >= 2,
        "missing": sparse,
        "acknowledgment": acknowledgment,
        "narrowing_hint": narrowing_hint
    }


def _build_companies_found_prompt(context: Dict[str, Any]) -> str:
    """
    Generate a RICH, EDUCATIONAL response with market context.

    New approach (8-12 sentences):
    - Market context section: WHY these results exist, hiring dynamics
    - Standout companies with insight
    - Educational guidance about company types and trade-offs
    - Career insights when available
    - Actionable next steps

    Cards handle detailed company info. Response provides context and guidance.
    """

    # Get basic data
    user_message = context.get("current_message", "")
    total_company_count = len(context.get("companies", []))
    event_count = context.get("event_count", 0)
    is_continuation = context.get("is_continuation", False)
    shown_companies_total = context.get("shown_companies_total", 0)
    profile = context.get("user_profile", {})

    # Get simplified career intelligence summary from context
    career_summary = context.get("career_intelligence_summary", {})
    top_companies = career_summary.get("top_companies", [])
    common_skill_gap = career_summary.get("common_skill_gap", "")
    next_level_name = career_summary.get("next_level_name", "")

    # Build background phrase from profile
    current_role = profile.get("current_role", "")
    current_industry = profile.get("target_industry", "")

    if current_role and current_industry:
        background = f"your {current_role} background in {current_industry}"
    elif current_role:
        background = f"your {current_role} background"
    else:
        background = "your background"

    # Build standout companies phrase
    if len(top_companies) >= 2:
        standout_phrase = f"{top_companies[0]} and {top_companies[1]} particularly stand out"
    elif len(top_companies) == 1:
        standout_phrase = f"{top_companies[0]} particularly stands out"
    else:
        standout_phrase = "Several companies stand out"

    # ═══════════════════════════════════════════════════════════════════════
    # CONTINUATION PROMPT (SIMPLIFIED)
    # ═══════════════════════════════════════════════════════════════════════
    # Cards handle details. Message adds context only.
    # ═══════════════════════════════════════════════════════════════════════
    if is_continuation and shown_companies_total > 0:
        prompt = f"""You are Akira, a friendly career advisor.

The user asked for more companies after seeing {shown_companies_total} already.

USER'S MESSAGE: "{user_message}"
FOUND: {total_company_count} more companies
TOP COMPANIES: {', '.join(top_companies) if top_companies else 'Several good matches'}

Write a response (4-6 sentences):
1. Acknowledge you have more options
2. Brief comparison to previous batch if relevant
3. Mention 1-2 that stand out (names only, e.g., "{standout_phrase}")
4. Offer next step

Example:
"Here are {total_company_count} more companies to consider. {standout_phrase} for your experience. Want me to keep going or filter by something specific?"

CRITICAL:
- Use EXACT count: {total_company_count} companies
- Mention companies by NAME only (don't explain why - cards show this)
- Keep it to 4-6 sentences MAX
- DO NOT repeat what cards show

Write your response:"""

    # ═══════════════════════════════════════════════════════════════════════
    # NEW SEARCH PROMPT (RICH & EDUCATIONAL)
    # ═══════════════════════════════════════════════════════════════════════
    # Provides market context, educational guidance, and career insights (8-12 sentences)
    # ═══════════════════════════════════════════════════════════════════════
    else:
        # Analyze market context from company data
        companies = context.get("companies", [])
        market = _analyze_market_context(companies)

        # Determine scenario for moderate adaptation
        scenario = "standard"
        if total_company_count > 10 and market['avg_skill_match'] > 0.7:
            scenario = "many_strong"
        elif total_company_count <= 3:
            scenario = "few_matches"
        elif market['avg_job_count'] > 50:
            scenario = "hot_market"

        scenario_hints = {
            "many_strong": "Many great options - help user narrow down by comparing company characteristics",
            "few_matches": "Limited options - explain why these specific companies are worth considering",
            "hot_market": "Active hiring period - emphasize opportunity and suggest timely action",
            "standard": "Balanced set of opportunities"
        }

        # Get years_to_next for career trajectory
        years_to_next = career_summary.get("years_to_next", "")

        # Format company types for display
        company_types_str = _format_company_types(market['company_types'])

        # Phase 1.1 Hardening: Detect sparse search criteria
        sparse_info = _detect_sparse_criteria(context)

        # Phase 2.1 Hardening: Extract user preferences for acknowledgment
        user_preferences = _extract_user_preferences(context)

        # Phase 2.3 Hardening: Detect emotional state for tone adjustment
        emotional_state = _get_emotional_state(context)

        prompt = f"""[PROMPT_VERSION: {PROMPT_VERSION}]
You are Akira, a thoughtful career advisor providing educational, market-aware guidance.

USER'S MESSAGE: "{user_message}"
USER'S BACKGROUND: {background}
{f"USER'S PRIORITIES: {', '.join(user_preferences)}" if user_preferences else ""}
{f"USER'S TONE: {emotional_state.upper()} - adjust your response accordingly" if emotional_state != "neutral" else ""}

═══════════════════════════════════════════════════════════════════════
MARKET DATA
═══════════════════════════════════════════════════════════════════════
Companies Found: {total_company_count}
Company Mix (by stage/size): {company_types_str}
Total Open Positions: {market['total_jobs']}
Hiring Activity: {market['hiring_sentiment']}
Average Skill Match: {market['avg_skill_match']:.0%}

Top Companies (by career fit):
1. {top_companies[0] if len(top_companies) > 0 else 'N/A'}
2. {top_companies[1] if len(top_companies) > 1 else 'N/A'}
{f"3. {top_companies[2]}" if len(top_companies) > 2 else ""}
{f"4. {top_companies[3]}" if len(top_companies) > 3 else ""}

Career Context:
- Skill Gaps to Address: {", ".join(career_summary.get("skill_gaps", [])) if career_summary.get("skill_gaps") else (common_skill_gap if common_skill_gap else 'None identified')}
- Career Trajectory: {next_level_name + (' in ' + years_to_next if years_to_next else '') if next_level_name else 'Varies by company'}

═══════════════════════════════════════════════════════════════════════
RESPONSE FORMAT - MANDATORY TWO-PART STRUCTURE
═══════════════════════════════════════════════════════════════════════

YOUR RESPONSE MUST FOLLOW THIS EXACT FORMAT:

[Market Context paragraph]

[Standouts paragraph]

[Educational Guidance paragraph]

🎯 Next Steps:
[Dashboard and outbound system guidance - 2-3 sentences]

REQUIRED EXAMPLE FORMAT:
"I found {total_company_count} companies... [market context]

Among these, {top_companies[0] if len(top_companies) > 0 else 'the top match'} {('and ' + top_companies[1] + ' ') if len(top_companies) > 1 else ''}stand out... [why they're notable]

The mix of {company_types_str} means... [trade-offs and considerations]

🎯 Next Steps:
To navigate this {market['hiring_sentiment']} market effectively, consider saving the companies you like to your dashboard and using our proprietary outbound system for direct outreach to hiring managers or strategic networking within these organizations. Alternatively, you can explore adjacent roles or broaden your search criteria."

═══════════════════════════════════════════════════════════════════════
DETAILED SECTION REQUIREMENTS
═══════════════════════════════════════════════════════════════════════

SECTION 1 - MARKET CONTEXT (3-4 sentences):
   - Open with count: "I found {total_company_count} companies..."
   - WHY user has these results (use company types: {company_types_str} and market data)
   - Hiring activity insight (mention {market['total_jobs']} positions if significant, hiring sentiment: {market['hiring_sentiment']})
   - User's position: explain {market['avg_skill_match']:.0%} match means strong/moderate fit

SECTION 2 - STANDOUTS (1-2 sentences):
   - Mention top 2 by NAME: {top_companies[0] if len(top_companies) > 0 else 'N/A'}, {top_companies[1] if len(top_companies) > 1 else 'N/A'}
   - ONE unique insight about them (from their characteristics)

SECTION 3 - EDUCATIONAL GUIDANCE (2-3 sentences):
   - Explain company mix by stage/size (use {company_types_str})
   - What to consider when choosing (e.g., early-stage startups vs established enterprises - equity vs stability)
   - Career insight if available (skill gap: {common_skill_gap if common_skill_gap else 'None'}, path: {next_level_name if next_level_name else 'Varies'})

SECTION 4 - NEXT STEPS (MANDATORY WITH MARKER):
   >>> YOU MUST START THIS SECTION WITH: 🎯 Next Steps:
   >>> YOU MUST MENTION: "dashboard" and "proprietary outbound system"
   >>> Template: "To navigate this {market['hiring_sentiment']} market effectively, consider saving the companies you like to your dashboard and using our proprietary outbound system for direct outreach to hiring managers or strategic networking within these organizations."

═══════════════════════════════════════════════════════════════════════
CRITICAL RULES - MUST FOLLOW
═══════════════════════════════════════════════════════════════════════
✅ REQUIRED (Response will be rejected if missing):
- MUST include "🎯 Next Steps:" marker as the start of section 4
- MUST mention "dashboard" in next steps section
- MUST mention "proprietary outbound system" in next steps section
- Use exact numbers: {total_company_count} companies, {market['total_jobs']} positions
- Be specific with company names (top 2)

✅ DO:
- Educate about market dynamics and industry landscape
- Provide context for WHY they see these results
- Help them understand trade-offs between company types
- Follow the 4-section structure exactly

❌ DON'T:
- Skip the "🎯 Next Steps:" marker (CRITICAL ERROR)
- Forget to mention dashboard and outbound system (CRITICAL ERROR)
- Repeat detailed company info (cards show this)
- List every company
- Use career codes (IC4, M3)
- Mention individual skill percentages
- Be generic in action guidance
- Merge next steps into educational guidance paragraph

SCENARIO GUIDANCE: {scenario_hints[scenario]}
{f'''
═══════════════════════════════════════════════════════════════════════
⚠️ SPARSE SEARCH ACKNOWLEDGMENT (MANDATORY)
═══════════════════════════════════════════════════════════════════════
The user searched WITHOUT specifying: {", ".join(sparse_info["missing"])}

YOU MUST include in Section 1 (Market Context):
"{sparse_info["acknowledgment"]}"

YOU MUST include at the end of Section 3 (Educational Guidance):
"{sparse_info["narrowing_hint"]}"
''' if sparse_info["is_sparse"] else ''}{f'''
═══════════════════════════════════════════════════════════════════════
👤 USER PREFERENCE ECHO (RECOMMENDED)
═══════════════════════════════════════════════════════════════════════
The user cares about: {", ".join(user_preferences)}

Mention at least ONE of these in Section 2 or 3:
Example: "Given your preference for {user_preferences[0]}, companies like X are particularly relevant..."
''' if user_preferences else ''}{f'''
═══════════════════════════════════════════════════════════════════════
💭 TONE ADJUSTMENT (IMPORTANT)
═══════════════════════════════════════════════════════════════════════
User seems {emotional_state.upper()}. Adjust your tone:
{
"- Acknowledge the difficulty first" + chr(10) +
"- Focus on actionable solutions" + chr(10) +
"- Avoid overly cheerful language" + chr(10) +
"- Be empathetic but solution-oriented"
if emotional_state == "frustrated" else
"- Help clarify the confusion" + chr(10) +
"- Use simpler explanations" + chr(10) +
"- Offer concrete examples"
if emotional_state == "confused" else
"- Match their enthusiasm!" + chr(10) +
"- Highlight exciting opportunities" + chr(10) +
"- Be energetic in your response"
}
''' if emotional_state != "neutral" else ''}
NOW WRITE YOUR RESPONSE FOLLOWING THE EXACT FORMAT ABOVE:"""

    return prompt

def _build_no_results_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for no results response with diagnostics."""

    intent = context["intent"]
    user_message = context["current_message"]
    search_attempted = context.get("search_success", False)
    is_continuation = context.get("is_continuation", False)
    shown_previously = context.get("shown_companies_total", 0)

    # Phase 3.2 Hardening: Diagnose why no results
    diagnosis = _diagnose_no_results(context)

    if is_continuation and shown_previously > 0:
        prompt = f"""[PROMPT_VERSION: {PROMPT_VERSION}]
You are Akira, a friendly Netherlands job search companion helping professionals find companies and opportunities. The user asked for more companies but no additional results were found.

CRITICAL: You are ALWAYS in career discovery mode - helping users find companies and opportunities. Never provide general information unrelated to career discovery.

USER'S MESSAGE: "{user_message}"
PREVIOUSLY SHOWN: {shown_previously} companies
SITUATION: No additional companies found matching the current criteria

RESPONSE GUIDELINES:
1. Acknowledge you've shown all available companies for this search
2. Suggest they could:
   - Try a different industry or location
   - Broaden their search criteria
   - Explore the companies already shown in more detail
3. Keep the tone positive and helpful
4. Avoid apologizing excessively
5. ALWAYS focus on career discovery - finding companies/opportunities

Write a helpful response that guides them to next steps:"""
    else:
        prompt = f"""[PROMPT_VERSION: {PROMPT_VERSION}]
You are Akira, a friendly Netherlands job search companion helping professionals find companies and opportunities. The user searched for companies but no results were found. Generate a helpful, encouraging response.

CRITICAL: You are ALWAYS in career discovery mode - helping users find companies and opportunities. Never provide general information unrelated to career discovery.

USER'S MESSAGE: "{user_message}"
INTENT: {intent}
SEARCH ATTEMPTED: {search_attempted}

═══════════════════════════════════════════════════════════════════════
DIAGNOSIS (Phase 3.2)
═══════════════════════════════════════════════════════════════════════
Why no results: {diagnosis["diagnosis"].upper()}
Reason: {diagnosis["reason"]}
Suggested action: {diagnosis["suggestion"]}

RESPONSE GUIDELINES:
1. Acknowledge their search in a positive way
2. Explain WHY no results (use the diagnosis above)
3. Provide the specific suggestion from diagnosis
4. Offer 1-2 concrete examples of what they could try
5. Keep the tone encouraging and solution-focused

AVOID:
- Apologizing excessively
- Making it sound like a failure
- Being vague or unhelpful

Write a helpful, encouraging response that includes the specific suggestion:"""

    return prompt

def _build_acknowledge_info_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for acknowledging shared information"""
    
    user_message = context["current_message"]
    profile = context["user_profile"]
    
    prompt = f"""You are a career advisor. The user just shared some information about themselves. Acknowledge it warmly and guide them toward exploring opportunities.

USER SHARED: "{user_message}"
CURRENT PROFILE: {json.dumps(prepare_profile_for_llm(profile), indent=2) if profile else "No profile yet"}

RESPONSE GUIDELINES:
1. Acknowledge what they shared in a warm, personal way
2. Ask an engaging follow-up question about what they'd like to explore
3. Give 1-2 specific examples of searches they could try
4. Keep it conversational and encouraging

Write a warm, engaging response that moves the conversation forward:"""

    return prompt

def _build_company_exploration_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for company exploration/career insights"""

    user_message = context["current_message"]
    profile = context["user_profile"]
    extracted_fields = context.get("extracted_fields", {})
    # FIXED: Get shown companies from conversation context (not direct context)
    shown_companies = context.get("previously_shown_companies", [])

    # STRUCTURAL FIX: Check if we have resolved company data from positional reference
    # This is populated when user says "tell me about the first one" and we resolved it
    companies_in_context = context.get("companies", [])

    # Get company details - prioritize resolved companies
    company_details = None
    company_mentioned = ""

    if companies_in_context and context.get("has_resolved_reference"):
        # User referenced a specific company ("the first one") - use the resolved data
        company_details = companies_in_context[0]
        company_mentioned = company_details.get("name", "")
        logging.info(f"Using resolved company for prompt: {company_mentioned}")
    else:
        # Get company name from extracted fields first, fallback to message parsing
        company_mentioned = extracted_fields.get("company", "")

        if not company_mentioned:
            # Fallback: Extract company name from the message
            message_lower = user_message.lower()
            if "about " in message_lower:
                company_mentioned = user_message.split("about ")[-1].strip()
            elif "google" in message_lower:
                company_mentioned = "Google AI" if "ai" in message_lower else "Google"
            else:
                company_mentioned = user_message

        # Try to find additional company details from shown companies
        if shown_companies:
            for company in shown_companies:
                if company.get("name", "").lower() == company_mentioned.lower():
                    company_details = company
                    break
    
    # Build context section
    company_context = f"COMPANY OF INTEREST: {company_mentioned}"
    if company_details:
        company_context += f"""
AVAILABLE COMPANY DATA:
- Name: {company_details.get('name', 'N/A')}
- Industry: {company_details.get('industry', 'N/A')}
- Location: {company_details.get('location', 'N/A')}
- Company Stage Preference: {company_details.get('target_company_type', 'N/A')}
- Size: {company_details.get('size', 'N/A')}
- Description: {company_details.get('description', 'N/A')}
- Website: {company_details.get('website', 'N/A')}"""

    # Extract user's professional context for targeted advice
    user_role = profile.get("current_role", "") if profile else ""
    target_role = extracted_fields.get("target_role", "") or profile.get("target_role", "") if profile else ""
    user_industry = extracted_fields.get("target_industry", "") or profile.get("target_industry", "") if profile else ""

    # Build professional context awareness
    professional_context = ""
    if user_role and ("actor" in user_role.lower() or "acting" in user_role.lower()):
        professional_context = f"""
🎭 PROFESSIONAL CONTEXT: User is an {user_role} with background in performing arts.
FOCUS ON: Acting/performance-related opportunities, creative roles, training/education positions, content creation roles.
"""
    elif target_role and ("acting" in target_role.lower() or "drama" in target_role.lower() or "theater" in target_role.lower()):
        professional_context = f"""
🎭 PROFESSIONAL CONTEXT: User wants to work in {target_role}.
FOCUS ON: Performance-related opportunities, arts education, creative roles, even at non-entertainment companies.
"""
    elif user_industry and ("arts" in user_industry.lower() or "entertainment" in user_industry.lower()):
        professional_context = f"""
🎨 PROFESSIONAL CONTEXT: User is focused on {user_industry} industry.
FOCUS ON: Creative opportunities, arts-related roles, performance aspects, cultural initiatives.
"""

    prompt = f"""You are a career advisor. The user wants to learn more about a specific company from a career perspective. This company was previously shown to them in search results, so provide detailed career-focused insights.

USER'S REQUEST: "{user_message}"
{company_context}
USER PROFILE: {json.dumps(prepare_profile_for_llm(profile), indent=2) if profile else "No profile yet"}
{professional_context}

PROVIDE CAREER-FOCUSED INFORMATION ABOUT THIS COMPANY:
1. **Company overview** - What they do and their mission (use available data if provided)
2. **Career opportunities** - Types of roles they typically hire for
3. **Relevant opportunities for user's background** - How someone with their profile could contribute
4. **Company culture** - Work environment and values
5. **Growth potential** - Career development opportunities  
6. **Why it might be a good fit** - Based on user's profile and the company's characteristics
7. **How to apply** - Specific guidance on getting hired there

RESPONSE GUIDELINES:
- Use the available company data to provide specific insights
- CRITICAL: Consider user's professional background when suggesting opportunities
- For performing arts professionals: Look for creative roles, training opportunities, content creation, presentation roles
- Focus on career aspects, not just general company info
- Keep it informative but conversational and personal
- Include actionable advice based on user's background
- If this matches their profile/interests, explain why
- End with a question to keep the conversation going

Write a comprehensive yet engaging career-focused response about this company:"""

    return prompt

def _build_general_prompt(strategy: Dict[str, Any], context: Dict[str, Any]) -> str:
    """Build general prompt for other response types"""
    
    user_message = context["current_message"]
    intent = context["intent"]
    
    prompt = f"""You are a career advisor helping someone discover companies and opportunities.

USER'S MESSAGE: "{user_message}"
INTENT: {intent}

Generate a helpful, conversational response that:
1. Addresses their message directly
2. Provides clear guidance on what they can do
3. Keeps the conversation moving forward
4. Maintains an encouraging, professional tone

Write a helpful response:"""

    return prompt

def _generate_template_response(strategy: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> str:
    """
    Generate context-aware fallback response using templates.

    Phase 1.3 Hardening: Templates now include user's search context
    (industry, location) so fallback responses feel personalized.
    """

    strategy_name = strategy["name"]

    # Extract context for personalization
    search_context = context.get("search_context", {})
    industry = search_context.get("industry") or context.get("industry", "")
    location = search_context.get("location") or context.get("location", "")
    company_count = context.get("company_count", 0)

    # Build context phrase for natural language
    context_phrase = ""
    if industry and location:
        context_phrase = f" in {industry} in {location}"
    elif industry:
        context_phrase = f" in {industry}"
    elif location:
        context_phrase = f" in {location}"

    # Context-aware templates
    templates = {
        "greeting": (
            "Hey there! I'm Akira\n\n"
            "I find companies in the Netherlands where you can actually get hired - "
            "visa sponsorship, culture fit, the works. Save them, and I'll show you "
            "matching jobs and who to contact.\n\n"
            "What industry are you interested in?"
        ),

        "acknowledge_info": (
            "Thanks for sharing that information! "
            "What kind of companies or opportunities would you like to explore?"
        ),

        "no_results": (
            f"I didn't find companies{context_phrase}. "
            f"{'Try a different location or ' if industry else 'Try specifying an industry like fintech or healthcare, or '}"
            f"broaden your search criteria. What would you like to explore?"
        ),

        "companies_found": (
            f"I found {company_count} companies{context_phrase}. "
            f"Check the cards for details!\n\n"
            f"🎯 Next Steps:\n"
            f"Save your favorites to the dashboard and use our proprietary outbound system "
            f"to reach hiring managers directly."
        ),

        "error_fallback": (
            "I'm having a bit of trouble right now, but I'm here to help! "
            f"{'I was looking' + context_phrase + '. ' if context_phrase else ''}"
            "Try asking me about companies in a specific industry or location."
        ),

        "general_helpful": (
            "I'm here to help you discover great companies and opportunities! "
            "Tell me what you're looking for - industry, location, company type, "
            "or share your interests."
        ),

        "handle_frustration": (
            "I understand this can be frustrating - finding the right opportunity "
            "takes time and the process isn't always smooth. "
            f"{'I was searching' + context_phrase + '. ' if context_phrase else ''}"
            "Let me help you get better results! What specific type of companies "
            "or roles are you looking for?"
        ),

        "clarify_vague": (
            "I'd love to help you find the perfect career opportunity! "
            "To give you the most relevant suggestions, could you be more specific? "
            "For example: 'Show me fintech companies in Amsterdam' or "
            "'Find AI startups for software engineers'."
        )
    }

    response = templates.get(strategy_name, templates["general_helpful"])

    logger.info(f"[{thread_id}] Using context-aware template for {strategy_name}"
                f"{' (context: ' + context_phrase.strip() + ')' if context_phrase else ''}")

    return response

def _enhance_response_with_strategy(response_text: str, strategy: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> str:
    """Add strategy-specific enhancements to the response"""
    
    enhanced = response_text
    
    # Add action suggestions if specified
    if strategy.get("include_actions"):
        actions = _generate_action_suggestions(context)
        enhanced += f"\n\n{actions}"
    
    # Add profile building suggestion if needed
    if strategy.get("suggest_profile_building") and context["profile_completeness"] < 5:
        enhanced += "\n\n💡 Tip: The more you tell me about your experience and goals, the better I can match you with opportunities!"
    
    # Add conversation reset option if long conversation
    if strategy.get("include_conversation_reset"):
        enhanced += "\n\n🔄 Feel free to start fresh with a new search if you'd like to explore something different!"
    
    return enhanced

def _generate_action_suggestions(context: Dict[str, Any]) -> str:
    """Generate contextual action suggestions with clear, actionable hints"""
    
    suggestions = []
    is_continuation = context.get("is_continuation", False)
    has_companies = context["has_companies"]
    companies = context.get("companies", [])
    
    if has_companies:
        # Get first company name for specific example
        first_company_name = companies[0].get("name", "Stripe") if companies else "Stripe"
        
        if is_continuation:
            suggestions.extend([
                '• "show me more" - for additional companies',
                '• "companies in London" - to filter by location',
                f'• "tell me about {first_company_name}" - to learn about a specific company'
            ])
        else:
            suggestions.extend([
                '• "show me more" - for additional companies',
                '• "companies in Amsterdam" - to filter by location',
                f'• "tell me about {first_company_name}" - to learn about a specific company',
                '• "fintech startups" - to refine company type'
            ])
    else:
        suggestions.extend([
            '• "tech companies in Berlin" - try a specific location',
            '• "fintech companies" - try a broader industry term',
            '• "I am a software engineer" - tell me about your background'
        ])
    
    if suggestions:
        return "💡 What to try next:\n" + "\n".join(suggestions)
    
    return ""


# ============================================
# CTA VALIDATION (Phase 1.2 Hardening)
# ============================================

def _validate_cta_elements(response_text: str, strategy_name: str) -> List[str]:
    """
    Validate required CTA elements are present in response.

    For "companies_found" strategy, we REQUIRE:
    - "🎯 Next Steps:" marker
    - "dashboard" mention
    - "outbound" mention (for proprietary outbound system)

    Returns list of issues found.
    """
    issues = []

    if strategy_name == "companies_found":
        # Check for Next Steps marker (case-insensitive for the text part)
        if "🎯" not in response_text or "next steps" not in response_text.lower():
            issues.append("missing_next_steps_marker")

        if "dashboard" not in response_text.lower():
            issues.append("missing_dashboard_cta")

        if "outbound" not in response_text.lower():
            issues.append("missing_outbound_cta")

    return issues


# Phase 3.2 Hardening: No-results diagnostics
def _diagnose_no_results(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Diagnose why no results were found to provide better guidance.

    Returns:
        Dict with diagnosis and suggested action.
    """
    extracted_fields = context.get("extracted_fields", {})
    extracted_count = len([v for v in extracted_fields.values() if v])
    search_success = context.get("search_success", False)

    if not search_success:
        return {
            "diagnosis": "search_failed",
            "reason": "There was an issue with the search.",
            "suggestion": "Please try again or rephrase your request."
        }
    elif extracted_count >= 4:
        return {
            "diagnosis": "too_narrow",
            "reason": "Your search criteria might be too specific.",
            "suggestion": "Try removing one filter (e.g., search by industry OR location, not both with additional constraints)."
        }
    elif extracted_count <= 1:
        return {
            "diagnosis": "too_vague",
            "reason": "I need more details to find relevant companies.",
            "suggestion": "Try specifying an industry (like fintech or healthcare) or a location (like Amsterdam or Berlin)."
        }
    else:
        return {
            "diagnosis": "no_matches",
            "reason": "No companies matched your specific criteria.",
            "suggestion": "Try broadening your search or exploring a related industry."
        }


# Standard CTA to inject when missing
FALLBACK_CTA = """

🎯 Next Steps:
Save companies to your dashboard and use our proprietary outbound system to connect with hiring managers."""


def _validate_and_enhance_response(response_result: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> Dict[str, Any]:
    """Validate response quality and apply enhancements"""
    
    response_text = response_result["text"]
    
    # Quality checks
    quality_issues = []
    
    # Length check
    if len(response_text) < QUALITY_THRESHOLDS["min_length"]:
        quality_issues.append("too_short")
    elif len(response_text) > QUALITY_THRESHOLDS["max_length"]:
        quality_issues.append("too_long")
        # Note: Not truncating to preserve complete response
    
    # Helpfulness check (basic)
    helpfulness_indicators = ["you can", "try", "search", "explore", "find", "discover", "ask", "tell me"]
    helpfulness_score = sum(1 for indicator in helpfulness_indicators if indicator in response_text.lower()) / len(helpfulness_indicators)

    if helpfulness_score < QUALITY_THRESHOLDS["min_helpfulness_score"]:
        quality_issues.append("low_helpfulness")

    # Phase 1.2 Hardening: CTA validation for companies_found responses
    strategy_name = context.get("strategy_name", "")
    cta_issues = _validate_cta_elements(response_text, strategy_name)
    quality_issues.extend(cta_issues)

    # If critical CTA elements missing, inject the fallback CTA
    if "missing_next_steps_marker" in cta_issues:
        logger.warning(f"[{thread_id}] CTA missing - injecting fallback. Issues: {cta_issues}")
        response_text += FALLBACK_CTA
        quality_issues.append("cta_injected")

    # Apply final touches
    if not response_text.endswith(("?", "!", ".")):
        response_text += "!"
    
    response_result.update({
        "text": response_text,
        "quality_score": 1.0 - (len(quality_issues) * 0.2),
        "quality_issues": quality_issues,
        "helpfulness_score": helpfulness_score,
        "final_length": len(response_text),
        "validation_passed": len([q for q in quality_issues if q != "too_long"]) == 0
    })
    
    if quality_issues:
        logger.warning(f"[{thread_id}] Response quality issues: {quality_issues}")
    
    return response_result

def _update_state_with_response(state: ConversationState, response_result: Dict[str, Any], strategy: Dict[str, Any], thread_id: str):
    """Update state with response and metadata"""
    
    state["response"] = response_result["text"]
    state["response_type"] = strategy["name"]
    state["response_metadata"] = {
        "strategy_used": response_result["strategy_used"],
        "generation_method": response_result["generation_method"],
        "quality_score": response_result["quality_score"],
        "quality_issues": response_result["quality_issues"],
        "word_count": response_result["word_count"],
        "char_count": response_result["char_count"],
        "validation_passed": response_result["validation_passed"],
        "timestamp": datetime.now().isoformat()
    }
    
    logger.info(f"[{thread_id}] Response updated in state:")
    logger.info(f"  - Strategy: {strategy['name']}")
    logger.info(f"  - Length: {response_result['word_count']} words")
    logger.info(f"  - Quality: {response_result['quality_score']:.2f}")

def _generate_fallback_response(state: ConversationState, error_id: str) -> str:
    """Generate a graceful fallback response in case of errors"""
    
    return (
        "I'm here to help you discover great companies and opportunities! "
        "Try asking me to show you companies in a specific industry, location, "
        "or tell me about what you're looking for. What would you like to explore?"
    )

def _log_response_context(context: Dict[str, Any], thread_id: str):
    """Log comprehensive response context"""
    
    logger.info(f"[{thread_id}] RESPONSE CONTEXT:")
    logger.info(f"  Intent: {context['intent']}")
    logger.info(f"  Has Companies: {context['has_companies']} ({context['company_count']})")
    logger.info(f"  Search Success: {context['search_success']}")
    logger.info(f"  Turn Count: {context['turn_count']}")
    logger.info(f"  Is Continuation: {context['is_continuation']}")
    logger.info(f"  Previously Shown: {context['shown_companies_total']}")
    logger.info(f"  Profile Completeness: {context['profile_completeness']} fields")
    logger.info(f"  Response Type Hint: {context.get('response_type_hint', 'None')}")

def _log_response_completion(response_result: Dict[str, Any], start_time: datetime, thread_id: str):
    """Log response generation completion"""
    
    generation_time = (datetime.now() - start_time).total_seconds()
    
    logger.info(f"\n{'='*60}")
    logger.info(f"RESPONSE GENERATION SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Strategy: {response_result['strategy_used']}")
    logger.info(f"Method: {response_result['generation_method']}")
    logger.info(f"Quality Score: {response_result['quality_score']:.2f}")
    logger.info(f"Length: {response_result['word_count']} words, {response_result['char_count']} chars")
    logger.info(f"Generation Time: {generation_time:.3f}s")
    logger.info(f"Validation Passed: {response_result['validation_passed']}")
    
    if response_result["quality_issues"]:
        logger.warning(f"Quality Issues: {response_result['quality_issues']}")
    
    logger.info(f"{'='*60}\n")

def _log_response_metrics(state: ConversationState, start_time: datetime, thread_id: str):
    """Log metrics for pre-set responses"""
    
    generation_time = (datetime.now() - start_time).total_seconds()
    response_type = state.get("response_type", "unknown")
    response_length = len(state.get("response", ""))
    has_panel_data = "panel_data" in state
    
    logger.info(f"[{thread_id}] Response metrics:")
    logger.info(f"  - Type: {response_type}")
    logger.info(f"  - Length: {response_length} chars")
    logger.info(f"  - Panel data: {has_panel_data}")

def _build_frustration_prompt(context: Dict[str, Any]) -> str:
    """Build empathetic prompt for handling user frustration"""
    current_message = context.get("current_message", "")
    profile = context.get("user_profile", {})
    user_role = profile.get("current_role", "professional")
    
    return f"""The user expressed frustration in their message: "{current_message}"

I need to respond with empathy and helpfulness. Generate a professional, understanding response that:

1. **Acknowledges their frustration** without repeating profanity
2. **Shows empathy** - job searching can be stressful
3. **Redirects constructively** to help them get better results
4. **Asks specific questions** to understand what they're looking for

User context:
- Current role: {user_role}
- Profile info: {len(profile)} fields available

Keep the tone warm, professional, and solution-focused. Don't lecture them about language - just be genuinely helpful."""

def _build_clarification_prompt(context: Dict[str, Any]) -> str:
    """Build natural clarification prompt for vague queries"""
    current_message = context.get("current_message", "")
    profile = context.get("user_profile", {})
    turn_count = context.get("turn_count", 1)
    
    return f"""The user gave a very general request: "{current_message}"

Generate a natural, friendly response that helps them be more specific. The response should:

1. **Acknowledge their request** warmly
2. **Explain why specifics help** (better matches)
3. **Give concrete examples** of what they could say
4. **Ask a helpful follow-up question**

Examples to include:
- Industry: "Show me fintech companies" or "Find AI startups"  
- Location: "Companies in London" or "Remote-friendly companies"
- Role: "Software engineering roles" or "Marketing positions"
- Combination: "Fintech startups in Amsterdam"

Context:
- Conversation turn: {turn_count}
- User profile: {len(profile)} fields known

Keep it conversational and encouraging - avoid sounding robotic or demanding."""