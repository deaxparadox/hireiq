# backend/domains/response/response.py
"""
Enhanced response generation with context-aware natural language generation

MIGRATION STATUS: ✅ MIGRATED
- Main orchestration delegated to: services/response_service.py
- Helper functions remain here (imported by service)
- This file: wrapper that extracts state, calls service, applies results

Pattern: Node handles state mutation, service handles orchestration.
Helper functions (_gather_response_context, etc.) are kept here and imported by service.
"""

from graph.state import ConversationState, ConversationPhase
from core.llm import llm
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from utils.workflow_monitor import log_workflow_summary
# NOTE: search_recruiters import removed - recruiters now come from parallel search in search node
from typing import Dict, Any, List, Optional
import json
import logging
import statistics
from collections import Counter
from datetime import datetime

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


# =============================================================================
# HARDENING: Safe accessor functions to prevent NoneType errors
# =============================================================================

def _safe_get_dict(value: Any, default: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Safely get a dict value, returning default if value is None or not a dict.
    Prevents "'NoneType' object has no attribute 'get'" and "'str' object has no attribute 'get'" errors.
    """
    if value is None or not isinstance(value, dict):
        return default if default is not None else {}
    return value


def _safe_get_list(value: Any, default: Optional[List] = None) -> List:
    """
    Safely get a list value, returning default if value is None or not a list.
    """
    if value is None or not isinstance(value, list):
        return default if default is not None else []
    return value


def _safe_get_str(value: Any, default: str = "") -> str:
    """
    Safely get a string value, returning default if value is None or not a string.
    """
    if value is None:
        return default
    return str(value)

@track_node_execution("response")
async def generate_contextual_response(state: ConversationState) -> ConversationState:
    """
    Enhanced contextual response generation with comprehensive observability.

    MIGRATED: Delegates to ResponseService for orchestration.
    This wrapper:
    1. Extracts inputs from state
    2. Calls stateless service
    3. Applies service result to state (state mutation happens here, not in service)
    """
    from services.response_service import get_response_service, ResponseGenerationResult

    thread_id = state.get("thread_id", "unknown")

    logger.info(f"\n{'='*80}")
    logger.info(f"RESPONSE NODE - DELEGATING TO SERVICE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*80}")

    response_start_time = datetime.now()

    try:
        # Extract inputs from state
        enriched_results = state.get("enriched_results", [])
        extraction_metadata = state.get("extraction_metadata", {})
        conversation_context = state.get("conversation_context", {})
        normalized_fields = state.get("normalized_fields", {})
        profile = state.get("profile", {})
        current_message = state.get("current_message", "")
        messages = state.get("messages", [])
        query_results = state.get("query_results", {})
        user_greeting = state.get("user_greeting")
        pre_set_response = state.get("response")
        pre_set_response_type = state.get("response_type")
        routing_decision = state.get("routing_decision", {})
        reference_resolution = state.get("reference_resolution", {})

        # Call stateless service
        service = get_response_service()
        result: ResponseGenerationResult = await service.generate_response(
            enriched_results=enriched_results,
            extraction_metadata=extraction_metadata,
            conversation_context=conversation_context,
            normalized_fields=normalized_fields,
            profile=profile,
            current_message=current_message,
            messages=messages,
            query_results=query_results,
            user_greeting=user_greeting,
            pre_set_response=pre_set_response,
            pre_set_response_type=pre_set_response_type,
            routing_decision=routing_decision,
            reference_resolution=reference_resolution,
            thread_id=thread_id
        )

        # Apply service results to state (state mutation happens in wrapper, not service)
        state["response"] = result.response
        state["response_type"] = result.response_type

        if result.panel_data:
            state["panel_data"] = result.panel_data

        if result.response_metadata:
            state["response_metadata"] = result.response_metadata

        if not result.success:
            logger.warning(f"[{thread_id}] Response service returned error: {result.error_id}")

        # Log completion
        _log_response_metrics(state, response_start_time, thread_id)

        # Log complete workflow execution path for monitoring
        log_workflow_summary(thread_id)

        return state

    except Exception as e:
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
    # HARDENING: Ensure current_search is a dict before calling .get()
    safe_search = _safe_get_dict(current_search)
    if safe_search:
        has_industry = bool(safe_search.get("industry"))
        has_location = bool(safe_search.get("location"))
        has_company_type = bool(safe_search.get("company_type"))

        # More specific search (industry + location) → 2 companies
        # Less specific (just industry or location) → 3 companies
        if has_industry and has_location:
            logger.info(f"📊 Inline count = 2 (specific search with industry + location)")
            return 2
        elif has_industry or has_location or has_company_type:
            logger.info(f"📊 Inline count = 3 (broad search)")
            return 3

    # Default: show 2 companies
    logger.info(f"📊 Inline count = {default_count} (default)")
    return default_count


def _check_and_add_panel_data(state: ConversationState, thread_id: str):
    """
    CRITICAL FIX: Always use fresh search results when available
    This fixes state corruption where cached companies were shown instead of fresh search results
    """

    # HARDENING: Use safe accessors to prevent NoneType errors
    # Get context to check for force_fresh_search flag
    context = _safe_get_dict(state.get("conversation_context"))
    force_fresh_search = context.get("force_fresh_search", False) if context else False

    # Get current companies from the search
    enriched_results = _safe_get_list(state.get("enriched_results"))
    query_results = _safe_get_dict(state.get("query_results"))
    companies_from_query = _safe_get_list(query_results.get("companies"))
    
    # DEBUGGING: Force logging the decision path
    logger.info(f"[{thread_id}] 🔍 RESPONSE DATA SELECTION DEBUG:")
    logger.info(f"   - force_fresh_search: {force_fresh_search}")
    logger.info(f"   - enriched_results count: {len(enriched_results)}")
    logger.info(f"   - companies_from_query count: {len(companies_from_query)}")
    
    # STRUCTURAL FIX: When force_fresh_search is True, ALWAYS prioritize fresh results
    # BUT ensure we preserve match_reasons from enriched_results if available
    if force_fresh_search and companies_from_query:
        companies_to_display = companies_from_query.copy()
        
        # CRITICAL FIX: Merge match_reasons from enriched_results into fresh results
        if enriched_results:
            # Create a lookup map by company name for enriched results
            enriched_lookup = {comp.get("name", ""): comp for comp in enriched_results}
            
            # For each fresh company, try to get match_reasons and positioning_advice from enriched version
            for i, company in enumerate(companies_to_display):
                company_name = company.get("name", "")
                if company_name in enriched_lookup:
                    enriched_version = enriched_lookup[company_name]
                    enriched_match_reasons = enriched_version.get("match_reasons")
                    enriched_positioning_advice = enriched_version.get("positioning_advice")

                    # Only update if enriched version has better match_reasons
                    if enriched_match_reasons and len(enriched_match_reasons) > 0:
                        companies_to_display[i]["match_reasons"] = enriched_match_reasons
                        logger.info(f"[{thread_id}] 🔧 Merged match_reasons for {company_name}: {enriched_match_reasons}")

                    # Also merge positioning_advice from enriched results
                    if enriched_positioning_advice and len(enriched_positioning_advice) > 0:
                        companies_to_display[i]["positioning_advice"] = enriched_positioning_advice
                        logger.info(f"[{thread_id}] 🎯 Merged positioning_advice for {company_name}: {len(enriched_positioning_advice)} tips")

                    # Career intelligence fields (Phase 3)
                    companies_to_display[i]["career_intelligence"] = enriched_version.get("career_intelligence", {})
                    companies_to_display[i]["skill_match_score"] = enriched_version.get("skill_match_score")
                    companies_to_display[i]["industry_fit_score"] = enriched_version.get("industry_fit_score")
                    companies_to_display[i]["overall_career_score"] = enriched_version.get("overall_career_score")
                    companies_to_display[i]["key_insights"] = enriched_version.get("key_insights", [])
        
        logger.info(f"[{thread_id}] 🔄 FORCE FRESH SEARCH - Using fresh query results: {len(companies_from_query)} companies")
        
        # Log first company for debugging (safe access with bounds check)
        if companies_from_query and companies_to_display:
            first_company = companies_to_display[0].get('name', 'Unknown')
            has_match_reasons = 'match_reasons' in companies_to_display[0]
            actual_match_reasons = companies_to_display[0].get('match_reasons', [])
            logger.info(f"[{thread_id}] 🔄 First fresh company: {first_company} (has match_reasons: {has_match_reasons}, reasons: {actual_match_reasons})")
    else:
        # Normal flow: Use enriched_results first, fall back to query_results
        companies_to_display = enriched_results or companies_from_query
        
        # Safe access: check list has elements before indexing
        if enriched_results and len(enriched_results) > 0:
            first_company = enriched_results[0].get('name', 'Unknown')
            has_match_reasons = 'match_reasons' in enriched_results[0]
            logger.info(f"[{thread_id}] ✅ Using enriched results: {len(enriched_results)} companies")
            logger.info(f"[{thread_id}] ✅ First enriched company: {first_company} (has match_reasons: {has_match_reasons})")
        elif companies_from_query and len(companies_from_query) > 0:
            first_company = companies_from_query[0].get('name', 'Unknown')
            has_match_reasons = 'match_reasons' in companies_from_query[0]
            logger.info(f"[{thread_id}] ✅ Using query results: {len(companies_from_query)} companies")
            logger.info(f"[{thread_id}] ✅ First query company: {first_company} (has match_reasons: {has_match_reasons})")
    
    if companies_to_display:
        # HARDENING: Use safe accessors to prevent NoneType errors
        context = _safe_get_dict(state.get("conversation_context"))
        metadata = _safe_get_dict(state.get("extraction_metadata"))

        # Get shown companies from correct context location (FIXED)
        shown_companies = _safe_get_list(context.get("shown_companies"))

        # Determine if this is a continuation
        intent = _safe_get_str(metadata.get("intent"), "")
        is_continuation = intent in ["get_more_results", "refine_search"]

        # Get user message and current search for inline count determination
        user_message = _safe_get_str(state.get("current_message"), "")
        current_search = _safe_get_dict(context.get("current_search"))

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

        # ALWAYS create/update panel data when we have companies
        panel_data = {
            "action": "show_companies",
            "companies": companies_to_display[:10],  # The NEW companies
            "inline_display_count": inline_display_count,  # NEW: How many to show inline
            "isNewSearch": not is_continuation,
            "totalShown": len(shown_companies),  # Total from context
            "previouslyShown": shown_companies if is_continuation else [],
            "searchContext": {
                "intent": intent,
                "continuation": is_continuation,
                "total_available": len(companies_to_display),
                "query_override_info": query_results.get("query_override_info", {})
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

    # HARDENING: Use safe accessors to prevent NoneType errors
    enriched_results = _safe_get_list(state.get("enriched_results"))
    query_results = _safe_get_dict(state.get("query_results"))
    metadata = _safe_get_dict(state.get("extraction_metadata"))
    context = _safe_get_dict(state.get("conversation_context"))
    profile = _safe_get_dict(state.get("profile"))
    routing_decision = _safe_get_dict(state.get("routing_decision"))

    # Get search context for better continuation handling
    # HARDENING: context is now guaranteed to be a dict
    search_context = _safe_get_dict(context.get("search_context"))

    # shown_companies: Read from conversation_context (written by post_search_context.py)
    # Contains full company objects for "tell me more" type queries
    shown_companies = context.get("shown_companies", [])

    # STRUCTURAL FIX: Check for resolved references ("tell me about the first one")
    # Two sources of resolution:
    # 1. reference_resolver node → state["reference_resolution"]
    # 2. turn_utils.py → extraction_metadata["turn_classification"]["signals"]["positional_resolution"]
    # HARDENING: Use safe accessors to prevent NoneType errors on nested dicts
    reference_resolution = _safe_get_dict(state.get("reference_resolution"))
    resolved_companies = _safe_get_list(reference_resolution.get("resolved_companies"))

    # Fallback: Check extraction_metadata for positional_resolution (turn_utils path)
    if not resolved_companies:
        extraction_metadata = _safe_get_dict(state.get("extraction_metadata"))
        turn_classification = _safe_get_dict(extraction_metadata.get("turn_classification"))
        signals = _safe_get_dict(turn_classification.get("signals"))
        positional_resolution = _safe_get_dict(signals.get("positional_resolution"))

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

    # 🔧 FIX: Use current_search from conversation_context (accumulated) instead of search_context (outdated)
    current_criteria = context.get("current_search", {})
    thread_id = state.get("thread_id", "unknown")
    # FIXED: Changed from logging.error to logging.debug (was incorrectly using ERROR level for debug output)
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
    current_search = context.get("current_search", {})
    inline_display_count = _determine_inline_display_count(
        intent=intent,
        user_message=user_message,
        total_companies=len(companies_to_use),
        current_search=current_search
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

        # Get top 2 company names for highlighting in message
        top_companies = [c.get("name") for c in sorted_companies[:2] if c.get("name")]

        # Find common skill gaps across companies
        all_skill_gaps = []
        for company in enriched_results:
            career_intel = company.get("career_intelligence", {})
            skill_gap = career_intel.get("skill_gap", {})
            priority_skills = skill_gap.get("priority_skills_to_learn", [])
            all_skill_gaps.extend(priority_skills[:2])  # Top 2 from each company

        # Find most common skill gap (appears in multiple companies)
        from collections import Counter
        skill_counts = Counter(all_skill_gaps)
        common_skill = skill_counts.most_common(1)[0][0] if skill_counts else None

        # Get career trajectory from first company (applies to user)
        first_intel = sorted_companies[0].get("career_intelligence", {}) if sorted_companies else {}
        career_path = first_intel.get("career_path", {})

        # Build simplified summary - only what message needs
        career_intelligence_summary = {
            "top_companies": top_companies,  # ["Fastned", "GreenFlux"]
            "common_skill_gap": common_skill,  # "distributed energy systems"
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
        
        # User profile for personalization
        "user_profile": profile,
        "user_name": profile.get("name"),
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
        "timestamp": datetime.now().isoformat()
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
    
    logger.debug(f"[{thread_id}] Generated prompt for {strategy_name}: {len(prompt)} chars")
    
    try:
        response = await llm.ainvoke(prompt)
        response_text = response.content.strip()
        
        logger.debug(f"[{thread_id}] LLM response generated: {len(response_text)} chars")
        
        return response_text
        
    except Exception as e:
        logger.error(f"[{thread_id}] LLM response generation failed: {e}")
        # Fallback to template
        return _generate_template_response(strategy, context, thread_id)

def _analyze_market_context(companies: List[Dict]) -> Dict[str, Any]:
    """Analyze hiring market from company data to provide market intelligence"""
    # HARDENING: Ensure we only process dict items and handle None values
    valid_companies = [c for c in companies if isinstance(c, dict)]

    # FIX: Use `or 0` to handle both missing keys AND explicit None values
    total_jobs = sum((c.get("active_job_count") or 0) for c in valid_companies)

    # Calculate hiring activity based on active_job_count (real field)
    # NOTE: Removed phantom field hiring_intent_score
    job_counts = [(c.get("active_job_count") or 0) for c in valid_companies]
    avg_job_count = statistics.mean(job_counts) if job_counts else 0

    # FIX: Use `or {}` for career_intelligence to handle None, then `or 0.5` for score
    # HARDENING: Use _safe_get_dict for career_intelligence
    skill_scores = [(_safe_get_dict(c.get("career_intelligence"))).get("overall_match_score") or 0.5
                    for c in valid_companies]
    avg_skill_match = statistics.mean(skill_scores) if skill_scores else 0.5

    # Company type distribution
    company_types = Counter(c.get("company_type", "company") for c in valid_companies)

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
    current_industry = profile.get("current_industry", "")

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

        prompt = f"""You are Akira, a thoughtful career advisor providing educational, market-aware guidance.

USER'S MESSAGE: "{user_message}"
USER'S BACKGROUND: {background}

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

Career Context:
- Common Skill Gap: {common_skill_gap if common_skill_gap else 'None identified'}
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

Among these, {top_companies[0]} and {top_companies[1]} stand out... [why they're notable]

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

NOW WRITE YOUR RESPONSE FOLLOWING THE EXACT FORMAT ABOVE:"""

    return prompt

def _build_no_results_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for no results response"""
    
    intent = context["intent"]
    user_message = context["current_message"]
    search_attempted = context.get("search_success", False)
    is_continuation = context.get("is_continuation", False)
    shown_previously = context.get("shown_companies_total", 0)
    
    if is_continuation and shown_previously > 0:
        prompt = f"""You are Akira, a friendly Netherlands job search companion helping professionals find companies and opportunities. The user asked for more companies but no additional results were found.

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
        prompt = f"""You are Akira, a friendly Netherlands job search companion helping professionals find companies and opportunities. The user searched for companies but no results were found. Generate a helpful, encouraging response.

CRITICAL: You are ALWAYS in career discovery mode - helping users find companies and opportunities. Never provide general information unrelated to career discovery.

USER'S MESSAGE: "{user_message}"
INTENT: {intent}
SEARCH ATTEMPTED: {search_attempted}

RESPONSE GUIDELINES:
1. Acknowledge their search in a positive way
2. Suggest specific alternatives or refinements
3. Offer concrete examples of what they could try
4. Keep the tone encouraging and solution-focused
5. Provide 2-3 actionable suggestions

AVOID:
- Apologizing excessively
- Making it sound like a failure
- Being vague or unhelpful

Write a helpful, encouraging response:"""

    return prompt

def _build_acknowledge_info_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for acknowledging shared information"""
    
    user_message = context["current_message"]
    profile = context["user_profile"]
    
    prompt = f"""You are a career advisor. The user just shared some information about themselves. Acknowledge it warmly and guide them toward exploring opportunities.

USER SHARED: "{user_message}"
CURRENT PROFILE: {json.dumps(profile, indent=2) if profile else "No profile yet"}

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
- Company Type: {company_details.get('company_type', 'N/A')}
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
USER PROFILE: {json.dumps(profile, indent=2) if profile else "No profile yet"}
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
    """Generate response using templates (fallback)"""
    
    strategy_name = strategy["name"]
    
    templates = {
        "greeting": "Hey there! I'm Akira\n\nI find companies in the Netherlands where you can actually get hired - visa sponsorship, culture fit, the works. Save them, and I'll show you matching jobs and who to contact.\n\nWhat industry are you interested in?",

        "acknowledge_info": "Thanks for sharing that information! What kind of companies or opportunities would you like to explore?",
        
        "no_results": "I didn't find specific matches for that search, but let's try a different approach! You could search by industry, location, or company type. What interests you most?",
        
        "companies_found": f"I found {min(context.get('company_count', 3), 3)} companies that match your interests. Would you like to see more companies or refine your search?",
        
        "error_fallback": "I'm having a bit of trouble right now, but I'm here to help! Try asking me about companies in a specific industry or location.",
        
        "general_helpful": "I'm here to help you discover great companies and opportunities! Tell me what you're looking for - industry, location, company type, or share your interests.",
        
        "handle_frustration": "I understand this can be frustrating - finding the right opportunity takes time and the process isn't always smooth. Let me help you get better results! What specific type of companies or roles are you looking for?",
        
        "clarify_vague": "I'd love to help you find the perfect career opportunity! To give you the most relevant suggestions, could you be more specific? For example: 'Show me fintech companies in London' or 'Find AI startups for software engineers'."
    }
    
    response = templates.get(strategy_name, templates["general_helpful"])
    
    logger.debug(f"[{thread_id}] Using template response for {strategy_name}")
    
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