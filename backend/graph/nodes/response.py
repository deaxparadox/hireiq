# backend/graph/nodes/response.py
"""
Enhanced response generation with context-aware natural language generation
Implements sophisticated response strategies with full observability
"""

from graph.state import ConversationState, ConversationPhase
from core.llm import llm
from core.metrics import metrics_collector, track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any, List, Optional
import json
import logging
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
    }
}

# Response quality thresholds
QUALITY_THRESHOLDS = {
    "min_length": 50,
    "max_length": 3000,
    "min_helpfulness_score": 0.7
}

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
        
        # Log response completion
        _log_response_completion(validated_response, response_start_time, thread_id)
        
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

def _gather_response_context(state: ConversationState) -> Dict[str, Any]:
    """Gather comprehensive context for response generation"""
    
    enriched_results = state.get("enriched_results", [])
    query_results = state.get("query_results", {})
    metadata = state.get("extraction_metadata", {})
    context = state.get("conversation_context", {})
    profile = state.get("profile", {})
    routing_decision = state.get("routing_decision", {})
    
    # FIX: Get previously shown companies for continuation display
    shown_companies = context.get("shown_companies", [])
    is_continuation = metadata.get("intent") == "get_more_results"
    
    return {
        # Results information
        "has_companies": bool(enriched_results),
        "company_count": len(enriched_results),
        "companies": enriched_results,
        "search_success": query_results.get("success", False),
        "search_source": query_results.get("source", "unknown"),
        "search_performance": query_results.get("performance_metrics", {}),
        
        # Intent and extraction
        "intent": metadata.get("intent", "unclear"),
        "confidence": metadata.get("confidence", 0.0),
        "extraction_success": metadata.get("success", False),
        "reasoning": metadata.get("reasoning", ""),
        
        # Conversation context
        "conversation_phase": context.get("conversation_phase", ConversationPhase.GREETING),
        "turn_count": context.get("turn_count", 0),
        "shown_companies_total": len(shown_companies),
        "previously_shown_companies": shown_companies,  # FIX: Pass actual companies
        "is_continuation": is_continuation,
        "is_refinement": metadata.get("intent") == "refine_search",
        "previous_searches": len(context.get("search_history", [])),
        
        # User profile for personalization
        "user_profile": profile,
        "user_name": profile.get("name"),
        "user_role": profile.get("current_role"),
        "user_goal": profile.get("career_goal"),
        "user_experience": profile.get("years_experience"),
        "profile_completeness": len(profile),
        
        # Routing and response hints
        "response_type_hint": state.get("response_type"),
        "routing_confidence": state.get("routing_confidence", 0.5),
        "routing_reason": routing_decision.get("reason", "unknown"),
        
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
    
    # Strategy selection logic
    if response_type_hint == "greeting":
        strategy_name = "greeting"
    elif response_type_hint == "acknowledge_and_guide":
        strategy_name = "acknowledge_info"
    elif response_type_hint == "company_exploration":  # ✅ NEW: From routing fix
        strategy_name = "company_exploration"
    elif intent == "explore_company":  # ✅ NEW: Handle explore_company intent specifically
        strategy_name = "company_exploration"
    elif intent == "share_info":
        strategy_name = "acknowledge_info"
    elif intent in ["search_companies", "get_more_results", "refine_search"] and not has_companies:
        strategy_name = "no_results"
    elif has_companies and company_count > 0:  # ✅ FIXED: Now comes AFTER intent checks
        strategy_name = "companies_found"
    else:
        strategy_name = "general_helpful"

    # Get base strategy configuration - ✅ NEW: Add company_exploration strategy
    if strategy_name == "company_exploration":
        base_strategy = {
            "template": "company_exploration",
            "use_llm": True,
            "include_career_insights": True
        }
    else:
        base_strategy = RESPONSE_STRATEGIES.get(strategy_name, RESPONSE_STRATEGIES["companies_found"])
    
    
    # Customize strategy based on context
    strategy = base_strategy.copy()
    strategy["name"] = strategy_name
    
    # Context-specific adjustments
    if context["is_continuation"] and not has_companies:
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
    elif strategy_name == "company_exploration":  # ✅ NEW: Handle company exploration
        prompt = _build_company_exploration_prompt(context)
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

def _build_companies_found_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for companies found response"""
    
    companies = context["companies"][:5]
    intent = context["intent"]
    user_message = context["current_message"]
    profile = context["user_profile"]
    is_continuation = context.get("is_continuation", False)
    shown_companies_total = context.get("shown_companies_total", 0)
    
    # Format companies for prompt
    companies_info = []
    for i, company in enumerate(companies, 1):
        info = f"{i}. **{company.get('name', 'Unknown')}**"
        if company.get('industry'):
            info += f" - {company['industry']}"
        if company.get('location'):
            info += f" ({company['location']})"
        if company.get('description'):
            info += f"\n   {company['description'][:100]}..."
        companies_info.append(info)
    
    companies_text = "\n".join(companies_info)
    
    if is_continuation and shown_companies_total > 0:
        # CONTINUATION PROMPT - for "show me more"
        prompt = f"""You are a career advisor. The user asked for more companies after you already showed them some. Generate a continuation response.

USER'S MESSAGE: "{user_message}"
PREVIOUSLY SHOWN: {shown_companies_total} companies

NEW COMPANIES FOUND:
{companies_text}

USER PROFILE: {json.dumps(profile, indent=2) if profile else "No profile yet"}

CONTINUATION RESPONSE GUIDELINES:
1. Start by acknowledging they want more companies beyond what you showed
2. Present these as NEW/ADDITIONAL options
3. Keep it concise - focus on the new companies
4. End with engagement question
5. Don't repeat info about previously shown companies

IMPORTANT: The system will automatically display both new and previous companies in a structured format after your response, so focus on the conversational introduction.

Write a helpful continuation response (keep it under 100 words):"""

    else:
        # NEW SEARCH PROMPT
        prompt = f"""You are a career advisor helping someone discover companies. Generate a natural response.

USER'S MESSAGE: "{user_message}"
COMPANIES FOUND: {companies_text}
USER PROFILE: {json.dumps(profile, indent=2) if profile else "No profile yet"}

RESPONSE GUIDELINES:
1. Brief, engaging introduction about the results
2. Present companies naturally
3. End with clear next steps
4. Keep tone friendly and professional

The system will display companies in structured format after your response.

Write a response (keep it under 150 words):"""

    return prompt

def _build_no_results_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for no results response"""
    
    intent = context["intent"]
    user_message = context["current_message"]
    search_attempted = context.get("search_success", False)
    
    prompt = f"""You are a career advisor. The user searched for companies but no results were found. Generate a helpful, encouraging response.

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
        "greeting": "Hi! I'm your Career Discovery Assistant. I help professionals find amazing opportunities that match their ambitions. What would you like to explore today?",
        
        "acknowledge_info": "Thanks for sharing that information! What kind of companies or opportunities would you like to explore?",
        
        "no_results": "I didn't find specific matches for that search, but let's try a different approach! You could search by industry, location, or company type. What interests you most?",
        
        "error_fallback": "I'm having a bit of trouble right now, but I'm here to help! Try asking me about companies in a specific industry or location."
    }
    
    response = templates.get(strategy_name, templates["error_fallback"])
    
    logger.debug(f"[{thread_id}] Using template response for {strategy_name}")
    
    return response

def _build_company_exploration_prompt(context: Dict[str, Any]) -> str:
    """Build prompt for company exploration/career insights"""
    
    user_message = context["current_message"]
    profile = context["user_profile"]
    
    # Extract company name from the message
    # This is a simple extraction - could be enhanced
    message_lower = user_message.lower()
    company_mentioned = ""
    
    # Try to extract company name from common patterns
    if "about " in message_lower:
        company_mentioned = user_message.split("about ")[-1].strip()
    elif "google" in message_lower:
        company_mentioned = "Google AI" if "ai" in message_lower else "Google"
    else:
        company_mentioned = user_message
    
    prompt = f"""You are a career advisor. The user wants to learn more about a specific company from a career perspective. Provide career-focused insights about the company.

USER'S REQUEST: "{user_message}"
COMPANY OF INTEREST: {company_mentioned}
USER PROFILE: {json.dumps(profile, indent=2) if profile else "No profile yet"}

PROVIDE CAREER-FOCUSED INFORMATION ABOUT THIS COMPANY:
1. **Company overview** - What they do and their mission
2. **Career opportunities** - Types of roles they typically hire for
3. **Company culture** - Work environment and values
4. **Growth potential** - Career development opportunities
5. **How to apply** - General guidance on getting hired there

RESPONSE GUIDELINES:
- Focus on career aspects, not just general company info
- Keep it informative but conversational
- Include actionable advice
- If you don't have specific info about this company, provide general guidance about researching similar companies
- End with a question to keep the conversation going

Write a comprehensive yet engaging career-focused response about this company:"""

    return prompt


# Update the _enhance_response_with_strategy function to add safety checks:

def _enhance_response_with_strategy(response_text: str, strategy: Dict[str, Any], context: Dict[str, Any], thread_id: str) -> str:
    """Add strategy-specific enhancements to the response"""
    
    enhanced = response_text
    
    # Add companies display if needed
    if strategy["name"] == "companies_found" and context["has_companies"]:
        is_continuation = context.get("is_continuation", False)
        
        if is_continuation:
            # For continuation: show new companies + previously shown companies
            new_companies = context["companies"][:5]  # New companies from this search
            shown_companies_total = context.get("shown_companies_total", 0)
            
            if new_companies:
                # Display new companies
                enhanced += f"\n\n**🆕 Additional Companies:**\n"
                enhanced += _format_companies_display(new_companies, start_number=shown_companies_total + 1)
                
                # FIX: Show actual previously shown companies
                if shown_companies_total > 0:
                    # Get the actual previously shown companies from conversation context
                    # We need to access the state to get the shown_companies list
                    enhanced += f"\n\n**📋 Previously Shown:**\n"
                    enhanced += f"*Here are the {shown_companies_total} companies from your earlier search:*\n"
                    
                    # This is a bit tricky - we need to get shown_companies from context
                    # For now, let's add a parameter to pass them in
                    previously_shown = context.get("previously_shown_companies", [])
                    if previously_shown:
                        enhanced += _format_companies_display(previously_shown, start_number=1)
                    else:
                        enhanced += "*Companies from your previous search (details preserved in conversation history)*"
        else:
            # New search: show companies normally
            companies_to_display = context["companies"][:5]
            if companies_to_display:
                enhanced += f"\n\n{_format_companies_display(companies_to_display)}"
    
    # Add action suggestions
    if strategy.get("include_actions"):
        actions = _generate_action_suggestions(context)
        enhanced += f"\n\n{actions}"
    
    return enhanced

def _format_companies_display(companies: List[Dict], start_number: int = 1) -> str:
    """Format companies for display in response"""
    
    if not companies:
        return ""
    
    display_parts = []
    
    for i, company in enumerate(companies):
        name = company.get("name", "Unknown Company")
        industry = company.get("industry", "")
        location = company.get("location", "")
        
        # Use start_number for proper numbering
        display_number = start_number + i
        
        entry = f"**{display_number}. {name}**"
        
        details = []
        if industry:
            details.append(industry)
        if location:
            details.append(location)
        
        if details:
            entry += f" - {' | '.join(details)}"
        
        # Add description if available
        description = company.get("description", "")
        if description:
            if len(description) > 100:
                description = description[:97] + "..."
            entry += f"\n   {description}"
        
        # Add match reasons if available
        match_reasons = company.get("match_reasons", [])
        if match_reasons:
            entry += f"\n   💡 *{match_reasons[0]}*"
        
        display_parts.append(entry)
    
    return "\n\n".join(display_parts)

def _generate_action_suggestions(context: Dict[str, Any]) -> str:
    """Generate contextual action suggestions"""
    
    suggestions = []
    is_continuation = context.get("is_continuation", False)
    has_companies = context["has_companies"]
    
    if has_companies:
        if is_continuation:
            # FIX: Different suggestions for continuation
            suggestions.extend([
                "• **Keep exploring** → Say 'show me more' for additional companies",
                "• **Change focus** → Try a different industry or location",
                "• **Get specific** → Ask about any company above",
                "• **Start fresh search** → Tell me what else you're looking for"
            ])
        else:
            # Original suggestions for new searches
            suggestions.extend([
                "• **See more** → Say 'show me more'",
                "• **Narrow down** → Add location or company type", 
                "• **Learn about specific company** → Ask about any company above"
            ])
    else:
        suggestions.extend([
            "• **Try different search** → Change industry or location",
            "• **Broaden search** → Use general terms like 'tech companies'",
            "• **Get suggestions** → Tell me about your interests"
        ])
    
    # Always add new search option (but phrase it differently for continuations)
    if not is_continuation:
        suggestions.append("• **New search** → Tell me what else you're looking for")
    
    return "💡 **What would you like to do?**\n" + "\n".join(suggestions)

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
        # Truncate if too long
        #response_text = response_text[:QUALITY_THRESHOLDS["max_length"]] + "..."
    
    # Helpfulness check (basic)
    helpfulness_indicators = ["you can", "try", "search", "explore", "find", "discover"]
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
        "validation_passed": len([q for q in quality_issues if q != "too_long"]) == 0  # Allow too_long to pass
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
        "validation_passed": response_result["validation_passed"]
    }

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
    
    logger.info(f"[{thread_id}] Pre-set response used: {response_type} | "
               f"Length: {response_length} chars | Time: {generation_time:.3f}s")