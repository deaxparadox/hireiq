# backend/graph/nodes/clarification.py
"""
Enhanced clarification with intelligent question generation and context-aware ambiguity resolution
"""

from graph.state import ConversationState
from core.llm import llm_lite
from core.metrics import track_node_execution
from core.routing_config import CLARIFICATION_CONFIDENCE_MIN
from middleware.error_handler import get_error_handler
from utils.pii import prepare_profile_for_llm
from typing import Dict
import json
import logging
from datetime import datetime
import httpx

logger = logging.getLogger(__name__)
error_handler = get_error_handler("clarification")

@track_node_execution("clarification")
async def generate_clarification(state: ConversationState) -> ConversationState:
    """Generate intelligent clarification questions - main entry point"""
    
    thread_id = state.get("thread_id", "unknown")
    metadata = state.get("extraction_metadata", {})
    
    # Check for context-aware clarification needs
    if metadata.get("needs_clarification"):
        return await generate_contextual_clarification(state)
    
    # Original clarification logic
    clarification_type = state.get("clarification_needed", "general")
    context = state.get("conversation_context", {})
    profile = state.get("profile", {})
    
    logger.info(f"[{thread_id}] Generating clarification: {clarification_type}")
    
    try:
        # Try multi-turn clarification first
        clarification_text = _create_pending_clarifications(state)

        if clarification_text:
            # Multi-turn clarification created
            state["response"] = clarification_text
            state["response_type"] = "clarification"
            return state

        # Fallback to traditional clarification
        if clarification_type == "new_search_prompt":
            clarification = _generate_new_search_prompt()
        elif clarification_type == "search_criteria":
            clarification = await _generate_search_criteria_clarification(context, profile, thread_id)
        elif clarification_type == "which_company":
            clarification = _generate_company_clarification(context)
        elif clarification_type == "understand_intent":
            clarification = await _generate_intent_clarification(state, thread_id)
        else:
            clarification = _generate_general_clarification()

        state["response"] = clarification
        state["response_type"] = "clarification"

        return state
        
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; fall back on expected transport/shape issues.
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] Clarification error: {error_id}")
        
        # Fallback clarification
        state["response"] = "What would you like to explore? I can help you find companies and opportunities."
        state["response_type"] = "clarification"
        
        return state

async def generate_contextual_clarification(state: ConversationState) -> ConversationState:
    """
    Generate smart clarifications for ambiguous intents - NEW FUNCTION
    This handles the context-aware clarifications when intent is ambiguous
    """
    thread_id = state.get("thread_id", "unknown")
    metadata = state.get("extraction_metadata", {})
    context = state.get("conversation_context", {})
    
    logger.info(f"[{thread_id}] Generating contextual clarification")
    
    # Get clarification context from extraction
    needs_clarification = metadata.get("needs_clarification", False)
    clarification_context = metadata.get("clarification_context", {})
    
    if needs_clarification and clarification_context:
        reason = clarification_context.get("reason")
        current = clarification_context.get("current", {})
        new_context = clarification_context.get("new", {})
        
        if reason == "location_after_industry":
            # User mentioned location after industry search
            industry = current.get("industry", "companies")
            location = new_context.get("location", "that location")
            
            clarification = f"""I see you're interested in {location}. Would you like to:

1. See **{industry} companies** specifically in {location}
2. See **all types of companies** in {location} (new search)

Just let me know which you prefer, or tell me more about what you're looking for!"""
            
        elif reason == "industry_after_location":
            # User mentioned industry after location search
            location = current.get("location", "that location")  
            industry = new_context.get("industry", "that industry")
            
            clarification = f"""I notice you mentioned {industry}. Would you like to:

1. See **{industry} companies** in {location} (refining current search)
2. See **{industry} companies** anywhere (new search)

Which would be more helpful?"""
            
        elif reason == "no_previous_search":
            # User said "show me more" without previous search
            clarification = """I'd be happy to show you more companies! However, I don't have a previous search to continue from. 

Could you tell me what type of companies you're interested in? For example:
- An industry (like "AI companies" or "fintech startups")
- A location (like "companies in Amsterdam")
- A company type (like "scale-ups" or "remote-first companies")"""
            
        else:
            # Generic ambiguity
            clarification = """I want to make sure I understand what you're looking for. Could you clarify:

Are you looking to:
- Continue exploring the same type of companies?
- Refine your current search with additional criteria?
- Start a completely new search?

Just let me know what would be most helpful!"""
        
        state["response"] = clarification
        state["response_type"] = "clarification"
        state["clarification_metadata"] = {
            "reason": reason,
            "generated_at": datetime.now().isoformat(),
            "context": clarification_context
        }
        
        logger.info(f"[{thread_id}] Generated clarification for reason: {reason}")
        
    else:
        # Fall back to standard clarification generation
        return await generate_clarification(state)
    
    return state

def should_request_clarification(state: ConversationState) -> bool:
    """
    Determine if clarification should be requested based on extraction metadata
    Helper function for routing decisions
    """
    metadata = state.get("extraction_metadata", {})
    
    # Check for explicit clarification need
    if metadata.get("needs_clarification"):
        return True
    
    # Check for ambiguous intent
    intent = metadata.get("intent", "")
    if intent == "ambiguous_refinement":
        return True
    
    # Check for very low confidence
    # Threshold defined in core.routing_config.CLARIFICATION_CONFIDENCE_MIN
    confidence = metadata.get("confidence", 0.0)
    if confidence < CLARIFICATION_CONFIDENCE_MIN and intent != "greeting":
        return True
    
    return False

def _generate_new_search_prompt() -> str:
    """Generate prompt for new search request - DON'T use old profile data"""
    
    return (
        "Perfect! Let's start a fresh search. What are you looking for?\n\n"
        "You can search by:\n"
        "• **Industry** → 'FinTech companies' or 'Music Technology'\n"
        "• **Location** → 'Companies in Amsterdam' or 'Remote opportunities'\n"
        "• **Company type** → 'Startups' or 'Enterprise companies'\n"
        "• **Combination** → 'FinTech startups in London'\n\n"
        "What interests you most?"
    )

async def _generate_search_criteria_clarification(context: Dict, profile: Dict, thread_id: str) -> str:
    """Generate search criteria clarification using LLM"""
    
    profile_context = (
        json.dumps(prepare_profile_for_llm(profile), indent=2)
        if profile
        else "No profile information yet"
    )
    
    prompt = f"""Generate a helpful clarification question for a user who wants to search for companies but hasn't provided enough criteria.

USER PROFILE:
{profile_context}

CONVERSATION CONTEXT:
- Turn count: {context.get('turn_count', 0)}
- Previous searches: {len(context.get('search_history', []))}

Generate a question that:
1. Asks for specific search criteria (industry, location, company type)
2. Gives concrete examples
3. Is encouraging and helpful
4. Takes their profile into account if available

Keep it conversational and action-oriented."""

    try:
        response = await llm_lite.ainvoke(prompt)
        return response.content.strip()
    except (httpx.HTTPError, TimeoutError, ValueError) as e:
        # TD1-2: Avoid blind exception handling; fall back only on expected transport/shape issues.
        logger.debug("LLM clarification fallback used (search criteria): %s", e)
        return (
            "What kind of companies are you looking for? You can tell me:\n"
            "• An industry (e.g., 'fintech', 'sustainability', 'robotics')\n"
            "• A location (e.g., 'Amsterdam', 'remote', 'Berlin')\n"
            "• A company type (e.g., 'startups', 'enterprises')\n"
            "• Or combine them (e.g., 'AI startups in London')"
        )

def _generate_company_clarification(context: Dict) -> str:
    """Generate company-specific clarification"""
    
    return (
        "Which company would you like to know more about?\n"
        "Just tell me the company name and I'll find information for you."
    )

async def _generate_intent_clarification(state: ConversationState, thread_id: str) -> str:
    """Generate intent clarification using LLM"""
    
    message = state.get("current_message", "")
    
    prompt = f"""The user said: "{message}"

I'm not sure what they want to do. Generate a helpful response that:
1. Acknowledges their message
2. Explains what I can help with
3. Gives specific examples
4. Asks a clarifying question

Keep it friendly and helpful."""

    try:
        response = await llm_lite.ainvoke(prompt)
        return response.content.strip()
    except (httpx.HTTPError, TimeoutError, ValueError) as e:
        # TD1-2: Avoid blind exception handling; fall back only on expected transport/shape issues.
        logger.debug("LLM clarification fallback used (intent): %s", e)
        return (
            "I want to help you find great opportunities! You can:\n"
            "• Search for companies: 'show me companies in solar energy'\n"
            "• Explore by location: 'tech companies in Paris'\n"
            "• Get specific: 'tell me about Tesla'\n"
            "• Or share your background and I'll guide you\n\n"
            "What would you like to do?"
        )

def _generate_general_clarification() -> str:
    """Generate enhanced general clarification with helpful examples"""
    
    clarifications = [
        "I'd love to help you find the perfect career opportunity! To give you the most relevant suggestions, could you be more specific?\n\n💡 For example:\n• 'Show me fintech companies in London'\n• 'Find AI startups for software engineers'\n• 'I'm looking for healthcare companies in Amsterdam'\n\nWhat industry, location, or type of role interests you most?",
        
        "Great! I'm here to help you discover amazing companies. To provide the best matches, I need to understand what you're looking for.\n\n🎯 Try being more specific like:\n• 'Find remote-friendly startups in Europe'\n• 'Show me companies that use Python and React'\n• 'I want to work at a Series B fintech company'\n\nWhat would you like to focus on?",
        
        "I'm excited to help you find your next career move! To give you tailored suggestions, could you share more details?\n\n💼 Some helpful details might be:\n• Industry (fintech, healthcare, AI, etc.)\n• Location preference (London, San Francisco, remote)\n• Company stage (startup, scaleup, enterprise)\n• Your background or role\n\nWhat matters most to you in your search?"
    ]
    
    # Simple rotation based on current time
    from datetime import datetime
    index = datetime.now().minute % len(clarifications)
    return clarifications[index]


def _create_pending_clarifications(state: ConversationState) -> str:
    """
    Create pending clarification questions for missing fields

    Enables ChatGPT-style multi-turn slot filling:
    - Detects missing required fields
    - Creates persistent question tracking
    - Returns one question at a time
    - Reuses open questions if they exist

    Reference: IMPLEMENTATION_PLAN.md Target 3
    """
    thread_id = state.get("thread_id", "unknown")
    extracted = state.get("extracted_fields", {})
    turn = state.get("turn_count", 0)

    # Detect what's missing for search
    missing_fields = []
    if not extracted.get("target_industry"):
        missing_fields.append(("target_industry", "What industry are you interested in?"))
    if not extracted.get("location"):
        missing_fields.append(("location", "What location are you looking for?"))

    # Get existing pending clarifications
    pending = state.get("pending_clarifications", [])

    # Check for existing open questions
    open_questions = [c for c in pending if c.get("status") == "open"]

    if open_questions:
        # Repeat the existing open question
        logger.info(f"[{thread_id}] Repeating existing clarification: {open_questions[0]['question_id']}")
        return open_questions[0]["question_text"]

    # Create new clarification if we have missing fields
    if missing_fields:
        field_name, question_text = missing_fields[0]  # Ask one at a time
        question_id = f"q{turn}_{field_name}"

        new_clarification = {
            "question_id": question_id,
            "asked_field": field_name,
            "question_text": question_text,
            "asked_at_turn": turn,
            "status": "open"
        }

        pending.append(new_clarification)
        state["pending_clarifications"] = pending

        logger.info(f"[{thread_id}] Created clarification {question_id} for field '{field_name}'")
        return question_text

    return None  # No clarification needed