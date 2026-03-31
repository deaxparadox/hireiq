# backend/graph/nodes/user_check.py
"""
Enhanced user check with comprehensive session management
"""

from graph.state import ConversationState
from core.metrics import track_node_execution
from middleware.error_handler import get_error_handler
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)
error_handler = get_error_handler("user_check")

@track_node_execution("user_check")
async def check_user_status(state: ConversationState) -> ConversationState:
    """Enhanced user status check with session analysis"""
    
    thread_id = state.get("thread_id", "unknown")
    
    logger.info(f"\n{'='*60}")
    logger.info(f"USER CHECK NODE")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"{'='*60}")
    
    try:
        # Clear any previous greeting
        state.pop("user_greeting", None)
        
        # Check if this is initialization (no current message)
        if not state.get("current_message"):
            profile = state.get("profile", {})
            messages = state.get("messages", [])
            conversation_context = state.get("conversation_context", {})  # NEW
            
            # Analyze user status
            user_analysis = _analyze_user_status(profile, messages, thread_id, conversation_context)
            
            if user_analysis["is_returning"] and (user_analysis["has_meaningful_profile"] or user_analysis["search_context"]["has_current_search"]):
                # Returning user with profile OR search history
                greeting = _generate_returning_user_greeting(profile, user_analysis)
                state["is_returning_user"] = True
                state["user_greeting"] = greeting
                logger.info(f"[{thread_id}] Returning user detected - Profile: {user_analysis['profile_completeness']} fields, Search context: {user_analysis['search_context']['has_current_search']}")
            else:
                # New user or minimal context
                greeting = _generate_new_user_greeting(user_analysis)
                state["is_returning_user"] = False
                state["user_greeting"] = greeting
                logger.info(f"[{thread_id}] New user detected")
        else:
            # Regular message processing
            logger.info(f"[{thread_id}] Processing regular message")
            state["is_returning_user"] = bool(state.get("profile", {}))
        
        return state
        
    except (ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; user-check should only fall back on expected state/shape errors.
        error_id = error_handler.capture_error(e, thread_id=thread_id)
        logger.error(f"[{thread_id}] User check error: {error_id}")
        
        # Safe fallback
        state["is_returning_user"] = False
        state["user_greeting"] = "Hey! I'm Akira, your Netherlands job search companion 🐱\n\nI find companies that sponsor visas and actually match your vibe - not hundreds of listings, just the ones worth your time.\n\nTry: \"Fintech companies in Amsterdam\" or tell me about your background."
        
        return state

def _analyze_user_status(profile: Dict[str, Any], messages: list, thread_id: str, conversation_context: Dict = None) -> Dict[str, Any]:
    """Analyze user status and conversation history with search context"""
    
    profile_completeness = len([v for v in profile.values() if v])
    has_meaningful_profile = profile_completeness >= 3
    
    # Analyze conversation history
    conversation_depth = len(messages)
    has_conversation_history = conversation_depth > 2
    
    # NEW: Analyze search context
    search_context = {}
    if conversation_context:
        current_search = conversation_context.get("current_search", {})
        search_history = conversation_context.get("search_history", [])
        shown_companies = conversation_context.get("shown_companies", [])
        
        search_context = {
            "has_current_search": bool(current_search),
            "current_search": current_search,
            "search_count": len(search_history),
            "companies_shown": len(shown_companies),
            "last_industry": current_search.get("industry") if current_search else None,
            "last_location": current_search.get("location") if current_search else None
        }
    
    return {
        "is_returning": has_meaningful_profile or has_conversation_history,
        "has_meaningful_profile": has_meaningful_profile,
        "profile_completeness": profile_completeness,
        "conversation_depth": conversation_depth,
        "key_profile_fields": list(profile.keys()) if profile else [],
        "search_context": search_context  # NEW
    }


def _generate_returning_user_greeting(profile: Dict[str, Any], analysis: Dict[str, Any]) -> str:
    """Generate personalized greeting for returning user with search context"""
    
    name = profile.get("name", "")
    role = profile.get("current_role", "")
    # M0 TD1-1: canonical field is target_role; career_goal only for legacy rows
    goal = profile.get("target_role") or profile.get("career_goal") or ""
    search_context = analysis.get("search_context", {})
    
    # Start greeting
    greeting = f"Welcome back{' ' + name if name else ''}! "
    
    # Add search context if available
    if search_context.get("has_current_search"):
        last_industry = search_context.get("last_industry")
        last_location = search_context.get("last_location")
        companies_shown = search_context.get("companies_shown", 0)
        
        if last_industry:
            greeting += f"Last time you were exploring {last_industry} companies"
            if last_location:
                greeting += f" in {last_location}"
            greeting += ". "
            
            if companies_shown > 0:
                greeting += f"I showed you {companies_shown} companies. "
                greeting += "Would you like to see more results or start a new search?"
            else:
                greeting += "Would you like to continue that search or explore something different?"
        else:
            greeting += "Ready to continue exploring opportunities?"
            
    elif goal and goal != role:
        greeting += f"Ready to continue exploring {goal} opportunities? "
        greeting += "What would you like to discover today?"
        
    elif role:
        greeting += f"Let's find great opportunities that match your {role} experience. "
        greeting += "What would you like to explore?"
        
    else:
        greeting += "Ready to discover some amazing companies? "
        greeting += "What would you like to explore today?"
    
    return greeting

def _generate_new_user_greeting(analysis: Dict[str, Any]) -> str:
    """Generate greeting for new user"""

    return (
        "Hey there! I'm Akira\n\n"
        "I find companies in the Netherlands where you can actually get hired - "
        "visa sponsorship, culture fit, the works. Save them, and I'll show you "
        "matching jobs and who to contact.\n\n"
        "What industry are you interested in?"
    )
