"""
Query Rewrite Service - Transforms elliptical queries into standalone queries.

This service implements the query rewriting pattern from conversational search
literature (EMNLP 2024, ACM TOIS 2025). It resolves:

- Ellipsis: "What about fintech?" → "Show me fintech companies in London"
- Anaphora: "Which ones are remote?" → "Which AI companies in London are remote?"
- Implicit references: "Only startups" → "Show me AI startups in London"

Architecture:
- Uses SearchContext as SINGLE SOURCE OF TRUTH for previous criteria
- Pattern detection first (fast, deterministic)
- No LLM in PR1 (LLM fallback added in PR3)
- Does NOT change turn_type or extraction behavior - just provides better input

Usage:
    from services.query_rewrite_service import rewrite_query
    from core.search_context import get_search_context

    search_ctx = get_search_context(state)
    rewritten = rewrite_query(message, search_ctx, thread_id)
    # Use rewritten.rewritten for extraction
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List, Tuple
from enum import Enum

from core.search_context import SearchContext

logger = logging.getLogger(__name__)


class EllipsisType(Enum):
    """Types of elliptical patterns we detect."""
    FIELD_SWITCH = "field_switch"      # "What about fintech?" - switch one field
    REFINEMENT = "refinement"          # "Only startups" - add constraint
    CONTINUATION = "continuation"      # "Show me more" - same search
    LOCATION_SWITCH = "location_switch"  # "In Berlin" - switch location
    NONE = "none"                      # Not elliptical


@dataclass
class RewrittenQuery:
    """Result of query rewriting."""
    original: str                              # Original user message
    rewritten: str                             # Standalone query (may be same as original)
    is_elliptical: bool                        # Was the query incomplete?
    ellipsis_type: EllipsisType               # Type of ellipsis detected
    inferred_fields: Dict[str, str] = field(default_factory=dict)  # Fields from context
    switched_field: Optional[str] = None       # Which field was switched (if any)
    switched_value: Optional[str] = None       # New value for switched field
    confidence: float = 1.0                    # Rewrite confidence (0-1)


# =============================================================================
# PATTERN DEFINITIONS
# =============================================================================

# "What about X?" / "How about X?" patterns - indicate field switch
FIELD_SWITCH_PATTERNS = [
    (r"^(?:what|how)\s+about\s+(.+?)\??$", "field_switch"),
    (r"^(?:or|and)\s+(.+?)\??$", "field_switch"),
    (r"^(?:maybe|perhaps)\s+(.+?)\??$", "field_switch"),
    (r"^(.+?)\s+instead\??$", "field_switch"),
]

# "Only X" / "Just X" patterns - indicate refinement
REFINEMENT_PATTERNS = [
    (r"^(?:only|just)\s+(.+)$", "refinement"),
    (r"^(?:filter|narrow)\s+(?:to|by|for)\s+(.+)$", "refinement"),
    (r"^(?:specifically|particularly)\s+(.+)$", "refinement"),
]

# Location-specific patterns
LOCATION_SWITCH_PATTERNS = [
    (r"^(?:in|at|near)\s+([A-Z][a-zA-Z\s]+)$", "location"),
    (r"^([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)\s+(?:only|instead)$", "location"),
]

# Continuation patterns (no rewrite needed, but detect for metadata)
CONTINUATION_PATTERNS = [
    r"^(?:show\s+me\s+)?more$",
    r"^(?:any\s+)?(?:other|more)\s+(?:ones?|companies|options|results)$",
    r"^next$",
    r"^continue$",
]

# Known industry keywords for field type detection
INDUSTRY_KEYWORDS = {
    "fintech", "healthtech", "edtech", "proptech", "insurtech", "regtech",
    "legaltech", "martech", "adtech", "agritech", "cleantech", "biotech",
    "ai", "ml", "machine learning", "artificial intelligence", "robotics",
    "automotive", "aerospace", "healthcare", "pharma", "pharmaceutical",
    "finance", "financial", "banking", "insurance", "retail", "ecommerce",
    "gaming", "entertainment", "media", "telecom", "telecommunications",
    "energy", "renewable", "sustainability", "climate", "green tech",
    "cybersecurity", "security", "blockchain", "crypto", "web3", "defi",
    "saas", "enterprise", "b2b", "b2c", "consumer", "logistics", "supply chain",
    "real estate", "construction", "manufacturing", "industrial",
    "food", "foodtech", "travel", "hospitality", "education", "hr", "hrtech",
}

# Known location indicators
LOCATION_INDICATORS = {
    "london", "berlin", "amsterdam", "paris", "new york", "san francisco",
    "silicon valley", "boston", "austin", "seattle", "los angeles", "chicago",
    "toronto", "vancouver", "singapore", "hong kong", "tokyo", "sydney",
    "uk", "us", "usa", "germany", "netherlands", "france", "canada",
    "europe", "asia", "remote", "worldwide", "global",
}


# =============================================================================
# MAIN REWRITE FUNCTION
# =============================================================================

def rewrite_query(
    message: str,
    search_context: Optional[SearchContext],
    thread_id: str = "unknown"
) -> RewrittenQuery:
    """
    Rewrite an elliptical query into a standalone query using SearchContext.

    This is a PURE FUNCTION - no side effects, no state mutations.
    SearchContext is read-only here.

    Args:
        message: Current user message (may be elliptical)
        search_context: Previous search criteria (SINGLE SOURCE OF TRUTH)
        thread_id: For logging

    Returns:
        RewrittenQuery with standalone query for extraction
    """
    original = message.strip()
    message_lower = original.lower()

    # If no previous context, nothing to resolve against
    if not search_context or search_context.is_empty():
        logger.debug(f"[{thread_id}] REWRITE: No previous context, returning original")
        return RewrittenQuery(
            original=original,
            rewritten=original,
            is_elliptical=False,
            ellipsis_type=EllipsisType.NONE,
            confidence=1.0
        )

    # Check for continuation patterns first (no rewrite needed)
    if _is_continuation(message_lower):
        logger.info(f"[{thread_id}] REWRITE: Detected continuation pattern")
        return RewrittenQuery(
            original=original,
            rewritten=original,
            is_elliptical=True,
            ellipsis_type=EllipsisType.CONTINUATION,
            confidence=1.0
        )

    # Detect elliptical pattern and extract the key term
    pattern_result = _detect_elliptical_pattern(message_lower, original)

    if pattern_result is None:
        # Not an elliptical query - return as-is
        logger.debug(f"[{thread_id}] REWRITE: No elliptical pattern detected")
        return RewrittenQuery(
            original=original,
            rewritten=original,
            is_elliptical=False,
            ellipsis_type=EllipsisType.NONE,
            confidence=1.0
        )

    ellipsis_type, extracted_term = pattern_result

    # Determine what type of field the extracted term is
    field_type = _classify_term(extracted_term)

    # Build the rewritten query
    rewritten, inferred_fields, switched_field = _build_rewritten_query(
        extracted_term=extracted_term,
        field_type=field_type,
        ellipsis_type=ellipsis_type,
        search_context=search_context
    )

    logger.info(
        f"[{thread_id}] REWRITE: '{original}' → '{rewritten}' "
        f"(type={ellipsis_type.value}, switched={switched_field})"
    )

    return RewrittenQuery(
        original=original,
        rewritten=rewritten,
        is_elliptical=True,
        ellipsis_type=ellipsis_type,
        inferred_fields=inferred_fields,
        switched_field=switched_field,
        switched_value=extracted_term,
        confidence=0.9  # Pattern-based confidence
    )


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def _is_continuation(message_lower: str) -> bool:
    """Check if message is a continuation request."""
    for pattern in CONTINUATION_PATTERNS:
        if re.match(pattern, message_lower):
            return True
    return False


def _detect_elliptical_pattern(
    message_lower: str,
    original: str
) -> Optional[Tuple[EllipsisType, str]]:
    """
    Detect if message is elliptical and extract the key term.

    Returns:
        Tuple of (EllipsisType, extracted_term) or None if not elliptical
    """
    # Check field switch patterns ("What about fintech?")
    for pattern, _ in FIELD_SWITCH_PATTERNS:
        match = re.match(pattern, message_lower)
        if match:
            term = match.group(1).strip()
            # Clean up trailing punctuation
            term = re.sub(r'[?.!]+$', '', term).strip()
            return (EllipsisType.FIELD_SWITCH, term)

    # Check refinement patterns ("Only startups")
    for pattern, _ in REFINEMENT_PATTERNS:
        match = re.match(pattern, message_lower)
        if match:
            term = match.group(1).strip()
            return (EllipsisType.REFINEMENT, term)

    # Check location switch patterns ("In Berlin")
    for pattern, _ in LOCATION_SWITCH_PATTERNS:
        match = re.match(pattern, original, re.IGNORECASE)  # Use original for case
        if match:
            term = match.group(1).strip()
            return (EllipsisType.LOCATION_SWITCH, term)

    # Check for very short messages that might be field switches
    # e.g., "fintech?" or "Berlin?"
    if len(message_lower.split()) <= 2:
        term = re.sub(r'[?.!]+$', '', message_lower).strip()
        if term:
            # Check if it looks like an industry or location
            if term in INDUSTRY_KEYWORDS or _looks_like_industry(term):
                return (EllipsisType.FIELD_SWITCH, term)
            if term.lower() in LOCATION_INDICATORS or _looks_like_location(term):
                return (EllipsisType.LOCATION_SWITCH, term)

    return None


def _classify_term(term: str) -> str:
    """Classify what type of field the term represents."""
    term_lower = term.lower()

    # Check if it's a known industry
    if term_lower in INDUSTRY_KEYWORDS:
        return "industry"

    # Check if it looks like an industry (ends with -tech, contains keywords)
    if _looks_like_industry(term_lower):
        return "industry"

    # Check if it's a known location
    if term_lower in LOCATION_INDICATORS:
        return "location"

    # Check if it looks like a location (capitalized, city-like)
    if _looks_like_location(term):
        return "location"

    # Check for company type indicators
    company_type_keywords = {"startup", "startups", "enterprise", "scaleup", "mid-sized", "large"}
    if term_lower in company_type_keywords or any(kw in term_lower for kw in company_type_keywords):
        return "company_type"

    # Default to industry for unknown terms (most common case)
    return "industry"


def _looks_like_industry(term: str) -> bool:
    """Heuristic check if term looks like an industry."""
    term_lower = term.lower()
    # Ends with common tech suffixes
    if term_lower.endswith(('tech', 'ai', 'ml')):
        return True
    # Contains industry-related words
    industry_words = {'technology', 'software', 'digital', 'data', 'cloud', 'mobile', 'web'}
    return any(word in term_lower for word in industry_words)


def _looks_like_location(term: str) -> bool:
    """Heuristic check if term looks like a location."""
    # Capitalized word(s) that aren't common industry terms
    if term[0].isupper() and term.lower() not in INDUSTRY_KEYWORDS:
        # Could be a city/country name
        return True
    return False


def _build_rewritten_query(
    extracted_term: str,
    field_type: str,
    ellipsis_type: EllipsisType,
    search_context: SearchContext
) -> Tuple[str, Dict[str, str], Optional[str]]:
    """
    Build the rewritten standalone query.

    Returns:
        Tuple of (rewritten_query, inferred_fields, switched_field)
    """
    inferred_fields = {}
    switched_field = None

    # Collect existing context fields (what we'll inherit)
    if search_context.industry:
        inferred_fields["industry"] = search_context.industry
    if search_context.location:
        loc = search_context.location
        if isinstance(loc, list):
            loc = loc[0] if loc else None
        if loc:
            inferred_fields["location"] = loc
    if search_context.company_type:
        inferred_fields["company_type"] = search_context.company_type

    # For field switch, replace the appropriate field
    if ellipsis_type == EllipsisType.FIELD_SWITCH:
        if field_type == "industry":
            switched_field = "industry"
            inferred_fields["industry"] = extracted_term
        elif field_type == "location":
            switched_field = "location"
            inferred_fields["location"] = extracted_term
        elif field_type == "company_type":
            switched_field = "company_type"
            inferred_fields["company_type"] = extracted_term

    # For location switch specifically
    elif ellipsis_type == EllipsisType.LOCATION_SWITCH:
        switched_field = "location"
        inferred_fields["location"] = extracted_term

    # For refinement, add the constraint
    elif ellipsis_type == EllipsisType.REFINEMENT:
        if field_type == "company_type":
            inferred_fields["company_type"] = extracted_term
        # Other refinements pass through for extraction to handle

    # Build the rewritten query string
    parts = ["Show me"]

    if inferred_fields.get("company_type"):
        parts.append(inferred_fields["company_type"])

    if inferred_fields.get("industry"):
        parts.append(f"{inferred_fields['industry']} companies")
    else:
        parts.append("companies")

    if inferred_fields.get("location"):
        parts.append(f"in {inferred_fields['location']}")

    rewritten = " ".join(parts)

    return rewritten, inferred_fields, switched_field


# =============================================================================
# MODULE EXPORTS
# =============================================================================

__all__ = [
    'RewrittenQuery',
    'EllipsisType',
    'rewrite_query',
]
