# backend/graph/nodes/extraction_utils/extraction_context.py
"""
Context management module for extraction pipeline.

Handles:
- Continuation context detection (show me more, refinements)
- Extraction context building for LLM prompts
- Conversation context parsing

These functions manage context-aware extraction by:
1. Detecting if current message continues/refines previous search
2. Building rich context strings for LLM extraction
3. Parsing conversation state for pattern detection
"""

import re
import json
import logging
from typing import Dict, Any, List
import httpx

from utils.pii import prepare_profile_for_llm

logger = logging.getLogger(__name__)


def detect_continuation_context(message: str, conversation_context: Dict = None) -> Dict[str, Any]:
    """
    DEPRECATED: Pattern-based continuation detection is no longer authoritative.

    Turn classification is now handled by turn_utils.py classify_turn_with_fallback().
    This function returns neutral metadata to avoid interfering with the authoritative
    LLM-based classification.

    Kept for backwards compatibility only.
    """
    logger.info(f"🔍 CONTINUATION CHECK (DEPRECATED) - Message: '{message}'")

    continuation_metadata = {
        'is_continuation': None,  # Don't decide - defer to turn_utils.py
        'continuation_type': None,
        'preserve_context': [],  # Don't specify - defer to turn_utils.py
        'merge_strategy': 'defer_to_turn_classification'
    }

    return continuation_metadata

    # === PATTERN MATCHING CODE DISABLED ===
    # The code below is kept for reference but not executed.
    # Turn classification is now done by turn_utils.py classify_turn_with_fallback()

    message_lower = message.lower().strip()
    _unused_metadata = {
        'is_continuation': False,
        'continuation_type': None,
        'preserve_context': [],
        'merge_strategy': 'replace'
    }

    # Role addition patterns - "what about ones hiring X", "show me companies that need Y"
    role_addition_patterns = [
        r'(?:what about|show me|find)\s+(?:ones?|companies?)\s+(?:hiring|looking for|need|want|seeking)\s+([a-z\s]+)',
        r'(?:companies?|ones?)\s+(?:that\s+)?(?:hire|need|want|are looking for)\s+([a-z\s]+)',
        r'(?:with|for)\s+([a-z\s]+)\s+(?:roles?|positions?|jobs?)',
        r'(?:hiring|recruiting)\s+([a-z\s]+)'
    ]

    # Location refinement patterns - "just in X", "only in Y", "specifically for Z"
    location_refinement_patterns = [
        r'(?:just|only|specifically)\s+(?:in|at|for)\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)',
        r'(?:based|located)\s+(?:in|at)\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)',
        r'(?:in|at)\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)\s+(?:area|region|market)'
    ]

    # Size/type refinement patterns - "larger ones", "startups only", "established companies", "only startups"
    size_refinement_patterns = [
        r'(?:larger|bigger|smaller)\s+(?:ones?|companies?)',
        r'(?:startups?|enterprises?|established|mature)\s+(?:only|companies?)',
        r'(?:only|just)\s+(?:startups?|enterprises?|established|mature|the\s+\w+\s+ones?)',  # NEW: "only startups", "just startups"
        r'(?:public|private)\s+companies?',
        r'(?:fortune\s+\d+|big\s+tech|faang)'
    ]

    # Industry switch patterns - "what about fintech", "how about healthcare"
    industry_switch_patterns = [
        r'(?:what about|how about|show me)\s+([a-z\s]+)\s+(?:companies?|industry|sector)',
        r'(?:in|for)\s+([a-z\s]+)\s+(?:instead|space|field)'
    ]

    # Check for role addition
    logger.info(f"🔍 Testing {len(role_addition_patterns)} role addition patterns against: '{message_lower}'")
    for pattern in role_addition_patterns:
        match = re.search(pattern, message_lower)
        if match:
            role_term = match.group(1).strip()
            continuation_metadata.update({
                'is_continuation': True,
                'continuation_type': 'role_addition',
                'preserve_context': ['target_industry', 'location', 'company_size'],
                'merge_strategy': 'additive',
                'extracted_role': role_term
            })
            logger.info(f"🔄 Detected role addition continuation: '{role_term}'")
            return continuation_metadata

    # Check for location refinement
    for pattern in location_refinement_patterns:
        match = re.search(pattern, message_lower)
        if match:
            location_term = match.group(1).strip()
            continuation_metadata.update({
                'is_continuation': True,
                'continuation_type': 'location_refinement',
                'preserve_context': ['target_industry', 'target_role', 'company_size'],
                'merge_strategy': 'override_location',
                'extracted_location': location_term
            })
            logger.info(f"🔄 Detected location refinement continuation: '{location_term}'")
            return continuation_metadata

    # Check for size/type refinement
    for pattern in size_refinement_patterns:
        if re.search(pattern, message_lower):
            continuation_metadata.update({
                'is_continuation': True,
                'continuation_type': 'size_refinement',
                'preserve_context': ['target_industry', 'target_role', 'location'],
                'merge_strategy': 'additive'
            })
            logger.info(f"🔄 Detected size/type refinement continuation")
            return continuation_metadata

    # Check for industry switch (preserve only minimal context)
    for pattern in industry_switch_patterns:
        match = re.search(pattern, message_lower)
        if match:
            industry_term = match.group(1).strip()
            continuation_metadata.update({
                'is_continuation': True,
                'continuation_type': 'industry_switch',
                'preserve_context': ['target_role'],  # Only preserve role in industry switches
                'merge_strategy': 'industry_override',
                'extracted_industry': industry_term
            })
            logger.info(f"🔄 Detected industry switch continuation: '{industry_term}'")
            return continuation_metadata

    return continuation_metadata


def parse_conversation_context(context: Dict) -> Dict[str, Any]:
    """
    Parse conversation context to extract relevant information for pattern detection.

    CRITICAL: Must include 'current_search' for turn classification to work correctly.
    Without it, classify_turn_structural() cannot compute state_diff and will always
    see has_previous=False, causing all turns to be classified as new_search.
    """
    conversation_context = {
        "shown_companies": [],
        "previous_searches": [],
        "turn_count": 0,
        "conversation_phase": "unknown",
        "current_search": {}  # CRITICAL: Required for turn classification state_diff
    }

    try:
        # Extract shown companies count or presence
        if isinstance(context, dict):
            if "shown_companies" in context:
                shown_companies = context.get("shown_companies", [])
                if isinstance(shown_companies, list):
                    conversation_context["shown_companies"] = shown_companies
                elif isinstance(shown_companies, int):
                    conversation_context["shown_companies"] = [f"company_{i}" for i in range(shown_companies)]

            # Extract turn count
            conversation_context["turn_count"] = context.get("turn_count", 0)

            # Extract conversation phase
            conversation_context["conversation_phase"] = context.get("conversation_phase", "unknown")

            # Extract search history
            if "last_search" in context:
                conversation_context["previous_searches"] = [context["last_search"]]

            # CRITICAL FIX: Extract current_search for turn classification
            # This is the key field that classify_turn_structural() uses to compute
            # state_diff and determine if this is a refinement vs new_search
            if "current_search" in context:
                current_search = context.get("current_search", {})
                if isinstance(current_search, dict):
                    conversation_context["current_search"] = current_search
                    logger.debug(f"🟣 parse_conversation_context: FOUND current_search with keys: {list(current_search.keys())}")
            else:
                logger.debug(f"🟣 parse_conversation_context: NO current_search in context. Context keys: {list(context.keys())}")

    except (httpx.HTTPError, json.JSONDecodeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Context parsing is best-effort; suppress expected parse/shape failures.
        logger.warning(f"Error parsing conversation context: {e}")

    return conversation_context


def build_extraction_context(messages: List, profile: Dict, context: Dict) -> str:
    """
    Build comprehensive context for extraction.

    CRITICAL FOR MULTI-TURN: This context enables the LLM to understand
    elliptical queries like "What about fintech?" by providing:
    1. Previous search criteria (what user was searching for)
    2. Recent conversation history
    3. User profile

    The extraction prompt uses this to mentally rewrite incomplete queries.
    """

    context_parts = []

    # ==========================================================================
    # PREVIOUS SEARCH CRITERIA (CRITICAL FOR MULTI-TURN)
    # This enables understanding of elliptical queries like "What about X?"
    # ==========================================================================
    current_search = context.get("current_search", {})
    search_context = context.get("search_context", {})
    normalized_fields = context.get("normalized_fields", {})
    sticky_context = context.get("sticky_context", {})

    # Build a clear summary of what the user was previously searching for
    previous_criteria = {}

    # Priority: search_context > current_search > normalized_fields > sticky_context
    for source in [sticky_context, normalized_fields, current_search, search_context]:
        if isinstance(source, dict):
            if source.get("target_industry") or source.get("industry"):
                previous_criteria["industry"] = source.get("target_industry") or source.get("industry")
            if source.get("location"):
                previous_criteria["location"] = source.get("location")
            if source.get("target_role") or source.get("role"):
                previous_criteria["role"] = source.get("target_role") or source.get("role")
            if source.get("target_company_type") or source.get("company_type"):
                previous_criteria["company_type"] = source.get("target_company_type") or source.get("company_type")

    if previous_criteria:
        context_parts.append("PREVIOUS SEARCH CRITERIA (user's established context):")
        for key, value in previous_criteria.items():
            if value:
                context_parts.append(f"  - {key}: {value}")
        context_parts.append("")  # blank line
        logger.info(f"🔍 EXTRACTION_CONTEXT: Previous criteria: {previous_criteria}")

    # ==========================================================================
    # RECENT CONVERSATION HISTORY
    # ==========================================================================
    if messages:
        context_parts.append("RECENT CONVERSATION:")
        recent_messages = messages[-6:]  # Last 3 exchanges
        for i, msg in enumerate(recent_messages):
            role = "User" if hasattr(msg, '__class__') and 'Human' in msg.__class__.__name__ else "Assistant"
            content = getattr(msg, 'content', str(msg))[:150]
            context_parts.append(f"  {role}: {content}")
        context_parts.append("")  # blank line

    # ==========================================================================
    # USER PROFILE (reference only — must NOT leak into extraction)
    # ==========================================================================
    if profile:
        sanitized = prepare_profile_for_llm(profile)
        relevant_profile = {}
        for key in (
            "current_role",
            "target_role",
            "resume_skills",
            "target_location",
            "target_industry",
            "years_experience",
        ):
            if sanitized.get(key):
                relevant_profile[key] = sanitized[key]
        if relevant_profile:
            context_parts.append(
                "USER PROFILE (reference information about the logged-in user):\n"
                f"{json.dumps(relevant_profile)}\n\n"
                "PROFILE USAGE RULES:\n"
                "- Extract search criteria ONLY from the user's current message, NOT from their profile.\n"
                "- If user says 'fintech jobs in Amsterdam', extract industry=fintech, location=Amsterdam, role=null. "
                "Do NOT inject their profile's target_role or target_industry.\n"
                "- USE profile fields ONLY when the user explicitly references themselves:\n"
                "  'for me', 'my skills', 'my background', 'my profile', 'my role', 'my experience',\n"
                "  'where would I fit', 'am I qualified', 'what are my chances',\n"
                "  'should I apply', 'match my profile', 'based on my CV',\n"
                "  'companies hiring for my role', 'jobs that match my skills'\n"
                "- When user references a SPECIFIC profile field ('my skills', 'my role'),\n"
                "  only use THAT field from the profile, not all fields.\n"
                "  Example: 'fintech jobs matching my skills' → industry=fintech (from message),\n"
                "  skills from profile, but role=null (not from profile).\n"
                "- If user says 'I want to try X' or 'forget my background', they are\n"
                "  overriding their profile. Extract X as the target, ignore profile.\n"
                "- When in doubt: extract from the message only. Never assume the user\n"
                "  wants their profile injected unless they ask for it."
            )
            context_parts.append("")

    # Conversation phase
    phase = context.get("conversation_phase", "unknown")
    turn_count = context.get("turn_count", 0)
    context_parts.append(f"CONVERSATION STATE: phase={phase}, turn={turn_count}")

    return "\n".join(context_parts)


__all__ = [
    'detect_continuation_context',
    'parse_conversation_context',
    'build_extraction_context',
]
