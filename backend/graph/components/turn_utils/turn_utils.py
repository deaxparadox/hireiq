# backend/graph/nodes/turn_utils.py
"""
Turn Classification Utilities - SINGLE SOURCE OF TRUTH

This module provides centralized, structural turn classification for multi-turn
conversation handling. It follows Dialog State Tracking (DST) principles:

HYBRID ARCHITECTURE (2025-12-01):
1. PRIMARY SIGNAL: State diff (deterministic) - covers ~70% of cases
2. SECONDARY SIGNAL: Positional resolver (deterministic) - covers ~10%
3. TERTIARY SIGNAL: Reference patterns (fast) - covers ~15%
4. LLM FALLBACK: Only for truly ambiguous cases - covers ~5%

This approach gives:
- Determinism where possible (state diff, positional)
- LLM reasoning only when needed
- Lower cost/latency than full LLM classification
- Easier debugging

Design Principles:
- State-based detection over string matching
- Structural signals (field presence/absence) over heuristics
- Single source of truth - all nodes read from turn_classification
- Language-agnostic where possible (use field diff, not phrase lists)
- LLM as fallback, not primary (cost + latency optimization)

Node Ownership:
- extraction node: Writes turn_classification to extraction_metadata
- context_memory node: READS turn_classification, does NOT duplicate logic
- action_inference: May enhance with trajectory signals
- hybrid_routing: Uses turn_type for routing decisions

Turn Types:
- new_search: Fresh search with new/different core criteria
- refinement: Adding constraints to existing search
- continuation: Requesting more of the same results
- clarification_answer: Responding to bot's question
- profile_share: Sharing personal info without search intent
- greeting: Social interaction
- other: Unclassified

================================================================================
IMPORTANT: OTHER NODES MUST NOT DUPLICATE TURN LOGIC
================================================================================
All turn-related decisions must use the helper functions exported from this module:
- is_refinement(turn_classification)
- is_new_search(turn_classification)
- is_continuation(turn_classification)
- is_clarification_answer(turn_classification)
- should_preserve_context(turn_classification)
- should_preserve_shown_companies(turn_classification)
- get_target_company_id(turn_classification)

DO NOT do this in other nodes:
    if "more" in message.lower():  # ❌ BANNED - use turn_utils helpers instead
    if "which ones" in message:    # ❌ BANNED - use turn_utils helpers instead

Pattern constants (REFERENCE_FILTER_PATTERNS, etc.) should NOT be imported
by other modules. They are internal implementation details.
================================================================================
"""

import logging
import os
import time
from typing import Dict, Any, List, Optional, Set

import httpx
# ============================================
# CONFIGURATION
# ============================================

# Config flag for LLM fallback - can be disabled in tests or low-cost environments
# Set USE_TURN_LLM_FALLBACK=false in .env to disable LLM fallback entirely
USE_TURN_LLM_FALLBACK = os.getenv("USE_TURN_LLM_FALLBACK", "true").lower() == "true"

# Maximum LLM calls per turn to prevent runaway costs (soft guard)
MAX_LLM_CALLS_PER_TURN = int(os.getenv("MAX_LLM_CALLS_PER_TURN", "3"))

logger = logging.getLogger(__name__)

# ============================================
# TELEMETRY COUNTERS (for observability)
# ============================================
# These are module-level counters for basic observability
# For production, integrate with your metrics system (Prometheus, etc.)

_telemetry = {
    "turn_classifications_total": 0,
    "turn_llm_fallback_invocations": 0,
    "turn_llm_fallback_latency_ms_sum": 0.0,
    "turn_ambiguous_detections": 0,
}


def get_turn_telemetry() -> Dict[str, Any]:
    """Get current telemetry counters for turn classification."""
    return _telemetry.copy()


def reset_turn_telemetry():
    """Reset telemetry counters (useful for testing)."""
    global _telemetry
    _telemetry = {
        "turn_classifications_total": 0,
        "turn_llm_fallback_invocations": 0,
        "turn_llm_fallback_latency_ms_sum": 0.0,
        "turn_ambiguous_detections": 0,
    }


# ================================================================================
# PATTERN DEFINITIONS - SINGLE SOURCE OF TRUTH
# ================================================================================
# All pattern constants are defined here. Other modules should NOT import these.
# They are internal implementation details used only by detect_reference_patterns().
#
# If you need to check if a turn is refinement/continuation/etc., use the
# helper functions (is_refinement, is_continuation, etc.) instead.
# ================================================================================

# ---- REFINEMENT PATTERNS ----
# Used to detect refinement turns (filtering existing results)
# Triggers: turn_type="refinement", preserve_context=True, preserve_shown=True
REFERENCE_FILTER_PATTERNS: List[str] = [
    "which ones",
    "which one",
    "any of them",
    "any of those",
    "any of these",
    "those in",
    "these in",
    "the ones",
    "ones in",
    "ones that",
    "ones with",
    "from those",
    "from these",
    "of those",
    "of these",
    "among them",
    "among those",
    "filter to",
    "narrow to",
    "narrow down",
    "only the",
    "just the",
    # Location expansion patterns (add location, don't replace)
    " too",        # "in Berlin too"
    " also",       # "also in Berlin"
    "as well",     # "Berlin as well"
    "include ",    # "include Belgium"
    "add ",        # "add Berlin"
    "expand to",   # "expand to Europe"
    "similar in",  # "similar companies in Berlin"
    # Additive refinement patterns
    "also in",          # "also in berlin"
    "and in",           # "and in london"
    "and only",         # "and only remote"
    "on top of that",   # "on top of that, remote"
    "in addition",      # "in addition, startups"
    "plus those",       # "plus those in berlin"
    "including those",  # "including those in germany"
    "as well as",       # "as well as berlin"
]

# ---- SUBSET PATTERNS ----
# User explicitly refers to subset of shown results
# Triggers: turn_type="refinement", preserve_shown=True (CRITICAL - filter from shown)
SUBSET_FROM_PREVIOUS_PATTERNS: List[str] = [
    "out of these",      # "out of these, which are remote?"
    "out of those",
    "from the list",
    "from that list",
    "from your list",
    "from what you showed",
    "from what you just showed",
    "among these companies",
    "among those companies",
]

# ---- EXCLUSION PATTERNS ----
# User wants to remove/exclude items from results (tightening refinement)
# Triggers: turn_type="refinement", preserve_context=True
EXCLUSION_PATTERNS: List[str] = [
    "but not",           # "fintech but not banks"
    "except for",        # "except for big banks"
    "other than",        # "other than germany"
    "without",           # "without crypto"
    "remove the",        # "remove the banks"
    "remove ones",       # "remove ones in london"
    "hide the",          # "hide the banks"
    "exclude",           # "exclude banks"
    "not including",     # "not including crypto"
]

# ---- PREFERENCE PATTERNS ----
# User wants to re-order/prioritize results (same results, different order)
# Triggers: turn_type="refinement", preserve_shown=True
PREFERENCE_PATTERNS: List[str] = [
    "sort by",           # "sort by salary"
    "order by",
    "show the best",     # "show the best matches"
    "show the top",      # "show the top 5"
    "prioritize",        # "prioritize remote ones"
    "put first",         # "put startups first"
    "rank by",
    "best matches",
    "top matches",
]

# ---- POSITIONAL PATTERNS ----
# User refers to specific position in shown results
# Triggers: positional_resolved=True, target_company_id set
POSITIONAL_REFERENCE_PATTERNS: List[str] = [
    "the first company",
    "the second company",
    "the third company",
    "number 1", "number one",
    "number 2", "number two",
    "number 3", "number three",
    "#1", "#2", "#3",
    "the last one",
    "the last company",
]

# ============================================
# POSITIONAL INDEX MAPPING (NON-HEURISTIC)
# ============================================
# Direct mapping from ordinal words/numbers to indices
# This is deterministic - no pattern matching needed

ORDINAL_TO_INDEX: Dict[str, int] = {
    # Word ordinals
    "first": 0,
    "second": 1,
    "third": 2,
    "fourth": 3,
    "fifth": 4,
    "sixth": 5,
    "seventh": 6,
    "eighth": 7,
    "ninth": 8,
    "tenth": 9,
    "last": -1,  # Special: resolves to len(results) - 1
    # Number words
    "one": 0,
    "two": 1,
    "three": 2,
    "four": 3,
    "five": 4,
    "six": 5,
    "seven": 6,
    "eight": 7,
    "nine": 8,
    "ten": 9,
}

# Regex pattern to extract positional references
import re
POSITIONAL_REGEX = re.compile(
    r"(?:the\s+)?"  # Optional "the "
    r"(?:"
    r"(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)"  # Ordinals
    r"|"
    r"(?:number|#|no\.?)\s*(\d+)"  # "number 3", "#3", "no. 3"
    r"|"
    r"(\d+)(?:st|nd|rd|th)"  # "1st", "2nd", "3rd", "4th"
    r")"
    r"(?:\s+(?:one|company|result|option))?",  # Optional noun
    re.IGNORECASE
)

# ---- CONTINUATION PATTERNS ----
# User wants more of the same results OR acts on current results
# Triggers: turn_type="continuation", preserve_context=True, preserve_shown=True
CONTINUATION_PATTERNS: List[str] = [
    "show me more",
    "more companies",
    "more options",
    "more results",
    "next",
    "continue",
    "keep going",
    "what else",
    "any more",
    "additional",
    "other options",
    "different companies",
    # Positional reference patterns (for "tell me more about the second one")
    "tell me more",
    "more about",
    "tell me about",
    "the first one",
    "the second one",
    "the third one",
    "the fourth one",
    "the fifth one",
    # Return to previous context
    "go back to",
    "back to the",
    "return to",
    # Action patterns that operate on current results (preserve shown)
    "save the",
    "save these",
    "save those",
    "add to shortlist",
    "add to my list",
    "shortlist",
    "target companies",
    "target company",
    "my targets",
    "top 5",
    "top 3",
    "top five",
    "top three",
    "best ones",
    "favorite",
    "favourites",
    "these companies",
    "those companies",
    "from those",
    "from these",
    "among these",
    "among those",
]

# ---- GREETING PATTERNS ----
# Social/greeting messages (preserve context but no search action)
# Triggers: turn_type="greeting", preserve_context=True
GREETING_PATTERNS: List[str] = [
    "hello",
    "hi ",
    "hi!",
    "hey",
    "thanks",
    "thank you",
    "bye",
    "goodbye",
]

# ---- REFINEMENT QUALIFIERS ----
# Secondary signal words that suggest refinement intent
# Used as tiebreaker when primary signals are unclear
REFINEMENT_QUALIFIERS: List[str] = [
    "only",
    "just",
    "filter",
    "narrow",
    "limit",
    "specifically",
    "startup",
    "enterprise",
    "remote",
    "small",
    "large",
]

# ---- NATURAL SWITCH PATTERNS ----
# User intentionally wants to SWITCH one anchor while preserving others
# These patterns indicate a conscious change, not a complete restart
# Triggers: turn_type="anchor_switch", preserve non-switched fields
# Example: "AI in London" → "actually I prefer Berlin" → preserve AI, switch location
NATURAL_SWITCH_PATTERNS: List[str] = [
    "actually",          # "actually I prefer Berlin"
    "instead",           # "instead show me Berlin"
    "rather",            # "rather in Berlin"
    "prefer ",           # "I prefer Berlin" (space to avoid "preference")
    "change to",         # "change to Berlin"
    "switch to",         # "switch to Berlin"
    "how about",         # "how about Berlin?"
    "what about",        # "what about Berlin?"
    "let's try",         # "let's try Berlin"
    "try ",              # "try Berlin instead"
    "move to",           # "move to Berlin"
    "now in",            # "now in Berlin"
    "but in",            # "but in Berlin"
]

# ============================================
# STATE DIFF DETECTION (PRIMARY LOGIC)
# ============================================


def compute_search_field_diff(
    previous_search: Dict[str, Any],
    extracted_fields: Dict[str, Any],
    thread_id: str = "",
) -> Dict[str, Any]:
    """
    Compute the difference between previous search and new extraction.

    This is the PRIMARY signal for turn classification (Rule 1).
    Used by classify_turn_structural() to determine if a query is:
    - ADDITIVE (refinement): Only adding new fields, not changing existing
    - REPLACEMENT (new_search): Core fields (industry/location) changed

    INTEGRITY RULES ENFORCED:
    - Rule 5: SearchContext is canonical. This function compares against
              conversation_context["current_search"], the canonical source.
    - Rule 1: Output determines turn_type classification.

    FIELD CATEGORIES:
    - CORE_FIELDS: {"industry", "target_industry", "location"}
      Changing these = new_search (context cleared)
    - ADDITIVE_FIELDS: {"target_company_type", "company_size", "remote", "skills"}
      Adding these = refinement (context preserved)

    SPECIAL HANDLING:
    - Work arrangement values ("remote", "hybrid") in location field are NOT
      treated as location changes, but as filter additions.
    - Field name normalization (target_industry → industry) prevents false diffs.

    Args:
        previous_search: Dict from conversation_context["current_search"]
        extracted_fields: Dict from extraction node output
        thread_id: Thread ID for logging

    Returns:
        Dict with:
        - has_previous: bool - whether there was a previous search
        - preserved_fields: Set[str] - fields that remain unchanged
        - added_fields: Set[str] - new fields not in previous
        - changed_fields: Set[str] - fields with different values
        - removed_fields: Set[str] - fields that were cleared
        - is_additive: bool - True if only adding, not changing/removing
        - is_replacement: bool - True if core field changed
        - location_is_work_arrangement: bool - True if "remote" etc. in location

    Example:
        # Previous: {"industry": "fintech", "location": "Amsterdam"}
        # New: {"target_industry": "fintech", "location": "Amsterdam", "remote": True}
        # Result: is_additive=True, added_fields={"remote"}
    """

    # Core search fields (industry/location are "core" - changing them = new search)
    CORE_FIELDS = {"industry", "target_industry", "location"}
    # Additive fields (adding these = refinement)
    ADDITIVE_FIELDS = {"target_company_type", "company_size", "remote", "skills"}
    # Work arrangement values that should NOT be treated as location changes
    # When the LLM extracts "remote" as location, treat it as adding a filter not changing location
    WORK_ARRANGEMENT_VALUES = {"remote", "hybrid", "on-site", "onsite", "wfh", "work from home"}

    # Normalize keys for comparison
    def normalize_key(key: str) -> str:
        # Map extracted field names to search context names
        # P0-3 REFACTOR: Added all field mappings to prevent false "new search" classifications
        # When extraction outputs "target_company_type" but context stores "company_type",
        # missing mappings cause state_diff to incorrectly detect changes
        mapping = {
            "target_industry": "industry",
            "target_company_type": "company_type",
            "target_role": "role",
            "target_location": "location",
        }
        return mapping.get(key, key)

    # Get previous search fields
    prev_fields: Dict[str, Any] = {}
    if previous_search:
        for key, value in previous_search.items():
            if value:  # Only count non-empty values
                prev_fields[key] = value

    # Get new extracted fields (only search-relevant)
    new_fields: Dict[str, Any] = {}
    search_relevant_keys = {
        "target_industry", "location", "target_company_type",
        "company_size", "skills", "remote", "work_preferences"
    }
    for key, value in extracted_fields.items():
        if key in search_relevant_keys and value:
            new_fields[normalize_key(key)] = value

    # Compute sets
    prev_keys = set(prev_fields.keys())
    new_keys = set(new_fields.keys())

    preserved: Set[str] = set()
    added: Set[str] = set()
    changed: Set[str] = set()
    removed: Set[str] = set()

    # Track if location "change" is actually a work-arrangement filter
    location_is_work_arrangement = False

    # Check each new field
    for key in new_keys:
        if key in prev_keys:
            # Field exists in both - check if value changed
            prev_val = str(prev_fields[key]).lower().strip()
            new_val = str(new_fields[key]).lower().strip()

            # 🔍 DEBUG: Industry change detection (2024-12-02)
            if key == "industry" and thread_id:
                logger.info(f"🔍 [{thread_id}] INDUSTRY COMPARISON:")
                logger.info(f"🔍 [{thread_id}]   - Previous: '{prev_val}'")
                logger.info(f"🔍 [{thread_id}]   - New extracted: '{new_val}'")

            # CRITICAL FIX (2024-12-02): Fuzzy industry matching
            # Problem: "fintech" != "financial technology" but they're the same industry
            # Solution: Check for synonyms and substring matches for industry field
            is_same_value = prev_val == new_val

            if key == "industry" and not is_same_value:
                # Fuzzy industry matching: check if they're synonyms
                # Common patterns:
                # - "fintech" vs "financial technology"
                # - "healthtech" vs "healthcare technology"
                # - "AI" vs "artificial intelligence"

                # Normalize both to check for common synonyms
                industry_synonyms = {
                    "fintech": ["financial technology", "finance", "banking"],
                    "healthtech": ["healthcare technology", "health", "medical"],
                    "edtech": ["education technology", "education"],
                    "ai": ["artificial intelligence", "machine learning"],
                }

                # Check if new_val is a known abbreviation of prev_val
                for abbrev, expansions in industry_synonyms.items():
                    if new_val == abbrev and any(exp in prev_val for exp in expansions):
                        is_same_value = True
                        if thread_id:
                            logger.info(f"🔍 [{thread_id}]   - Matched synonym: {abbrev} ↔ {prev_val}")
                        break
                    # Also check reverse: prev is abbreviation, new is expansion
                    if prev_val == abbrev and any(exp in new_val for exp in expansions):
                        is_same_value = True
                        if thread_id:
                            logger.info(f"🔍 [{thread_id}]   - Matched synonym (reverse): {prev_val} ↔ {abbrev}")
                        break

                # If still not matched, this is a real industry change
                if not is_same_value and thread_id:
                    logger.info(f"🔍 [{thread_id}]   - INDUSTRY CHANGED: {prev_val} → {new_val}")

            if is_same_value:
                preserved.add(key)
            else:
                # SPECIAL CASE: If "location" is being set to a work-arrangement value,
                # treat it as adding a filter, not changing the location
                if key == "location" and new_val in WORK_ARRANGEMENT_VALUES:
                    # Don't count this as a location change - it's a work-arrangement filter
                    location_is_work_arrangement = True
                    added.add("work_arrangement")  # Conceptually add work_arrangement
                else:
                    changed.add(key)
        else:
            # New field not in previous
            # SPECIAL CASE: If new location is a work-arrangement value and prev had location
            if key == "location" and new_fields[key].lower().strip() in WORK_ARRANGEMENT_VALUES:
                location_is_work_arrangement = True
                added.add("work_arrangement")  # Conceptually add work_arrangement
            else:
                added.add(key)

    # Check for removed fields (in previous but not in new)
    # Note: Usually we preserve previous fields, so this is rare
    # Only count as removed if explicitly cleared
    for key in prev_keys:
        if key not in new_keys:
            # Field was in previous but not extracted - could mean preserved or removed
            # We assume preserved unless explicitly noted otherwise
            pass

    # Determine classification signals
    has_previous = bool(prev_fields)
    is_additive = bool(added) and not bool(changed)
    is_replacement = bool(changed & CORE_FIELDS)  # Core field changed

    result = {
        "has_previous": has_previous,
        "previous_fields": prev_fields,
        "new_fields": new_fields,
        "preserved_fields": preserved,
        "added_fields": added,
        "changed_fields": changed,
        "removed_fields": removed,
        "is_additive": is_additive,
        "is_replacement": is_replacement,
        "core_changed": changed & CORE_FIELDS,
        "additive_added": added & ADDITIVE_FIELDS,
        "location_is_work_arrangement": location_is_work_arrangement,  # Track work-arrangement filter
    }

    if thread_id:
        logger.debug(
            f"[{thread_id}] STATE DIFF: prev={prev_keys}, new={new_keys}, "
            f"added={added}, changed={changed}, is_additive={is_additive}, "
            f"work_arrangement={location_is_work_arrangement}"
        )

    return result


# ============================================
# REFERENCE DETECTION (SECONDARY SIGNAL)
# ============================================


def detect_reference_patterns(message: str, thread_id: str = "") -> Dict[str, Any]:
    """
    Detect reference patterns in the message using pattern matching.

    This is a SECONDARY signal - used when state diff is ambiguous (Rule 1).
    Supports the primary classify_turn_structural() function.

    INTEGRITY RULES ENFORCED:
    - Rule 1: Pattern matching is internal implementation. Other nodes MUST NOT
              import or use these patterns directly. Use helper functions instead.
    - Rule 6: Subset patterns (has_subset_reference) strongly imply that
              shown_companies should be preserved (refinement over current list).

    PATTERN CATEGORIES:
    1. FILTER PATTERNS: "which ones", "those in", "of these" → refinement
    2. CONTINUATION PATTERNS: "show me more", "what else" → continuation
    3. SUBSET PATTERNS: "out of these", "from the ones" → refinement + preserve_shown
    4. EXCLUSION PATTERNS: "not the", "exclude" → refinement (tightens results)
    5. PREFERENCE PATTERNS: "sorted by", "best ones" → re-ranking
    6. POSITIONAL PATTERNS: "the first one", "second company" → specific reference

    CONFIDENCE SCORING:
    - Multiple pattern matches increase confidence
    - Subset patterns: +0.5 (strong signal)
    - Positional patterns: +0.5 (strong signal)
    - Filter patterns: +0.4 per match (max 3)
    - Max confidence capped at 1.0

    Args:
        message: User's raw message text
        thread_id: Thread ID for logging

    Returns:
        Dict with:
        - has_filter_reference: bool - triggers refinement path
        - has_continuation_reference: bool - triggers continuation path
        - has_subset_reference: bool - strongly implies preserve_shown=True
        - has_exclusion: bool - refinement that tightens results
        - has_preference: bool - re-ranking request
        - has_positional: bool - specific company reference (resolve later)
        - filter_matches: List[str] - matched filter patterns
        - continuation_matches: List[str] - matched continuation patterns
        - confidence: float (0.0-1.0)

    Example:
        # "Which ones offer remote work?"
        # Result: has_filter_reference=True, filter_matches=["which ones"],
        #         confidence=0.4
    """

    message_lower = message.lower().strip()

    # Check filter patterns
    filter_matches = [p for p in REFERENCE_FILTER_PATTERNS if p in message_lower]
    has_filter = bool(filter_matches)

    # Check continuation patterns
    continuation_matches = [p for p in CONTINUATION_PATTERNS if p in message_lower]
    has_continuation = bool(continuation_matches)

    # Check refinement qualifiers
    qualifier_matches = [p for p in REFINEMENT_QUALIFIERS if p in message_lower]

    # Check subset patterns (strongly implies preserve_shown=True)
    subset_matches = [p for p in SUBSET_FROM_PREVIOUS_PATTERNS if p in message_lower]
    has_subset = bool(subset_matches)

    # Check exclusion patterns (refinement that tightens)
    exclusion_matches = [p for p in EXCLUSION_PATTERNS if p in message_lower]
    has_exclusion = bool(exclusion_matches)

    # Check preference/ranking patterns
    preference_matches = [p for p in PREFERENCE_PATTERNS if p in message_lower]
    has_preference = bool(preference_matches)

    # Check positional reference patterns
    positional_matches = [p for p in POSITIONAL_REFERENCE_PATTERNS if p in message_lower]
    has_positional = bool(positional_matches)

    # Calculate confidence - more pattern types = higher confidence
    confidence = 0.0
    if filter_matches:
        confidence += 0.4 * min(len(filter_matches), 3)
    if qualifier_matches:
        confidence += 0.2 * min(len(qualifier_matches), 2)
    if subset_matches:
        confidence += 0.5  # Strong signal
    if exclusion_matches:
        confidence += 0.4
    if preference_matches:
        confidence += 0.3
    if positional_matches:
        confidence += 0.5  # Strong signal for specific reference
    confidence = min(1.0, confidence)

    result = {
        "has_filter_reference": has_filter or has_subset or has_exclusion,
        "has_continuation_reference": has_continuation or has_positional,
        "has_subset_reference": has_subset,
        "has_exclusion": has_exclusion,
        "has_preference": has_preference,
        "has_positional": has_positional,
        "filter_matches": filter_matches,
        "continuation_matches": continuation_matches,
        "qualifier_matches": qualifier_matches,
        "subset_matches": subset_matches,
        "exclusion_matches": exclusion_matches,
        "preference_matches": preference_matches,
        "positional_matches": positional_matches,
        "confidence": confidence,
    }

    if thread_id and (has_filter or has_continuation):
        logger.debug(
            f"[{thread_id}] REFERENCE PATTERNS: filter={filter_matches}, "
            f"continuation={continuation_matches}"
        )

    return result


# ============================================
# NATURAL SWITCH DETECTION
# ============================================


def detect_natural_switch(message: str, thread_id: str = "") -> Dict[str, Any]:
    """
    Detect if user is intentionally switching an anchor (not starting fresh).

    Natural switches are phrases like "actually I prefer Berlin" or "how about London?"
    These indicate the user wants to REPLACE one field while KEEPING others.

    This is different from a true new search where user wants to start completely fresh.

    Args:
        message: User message
        thread_id: For logging

    Returns:
        Dict with:
        - is_natural_switch: bool - whether a switch pattern was detected
        - switch_patterns: List[str] - matched patterns
        - confidence: float (0.0-1.0)
    """
    message_lower = message.lower()
    matched_patterns = []

    for pattern in NATURAL_SWITCH_PATTERNS:
        if pattern in message_lower:
            matched_patterns.append(pattern)

    is_switch = len(matched_patterns) > 0
    # Higher confidence with more matches or stronger patterns
    confidence = min(1.0, len(matched_patterns) * 0.4 + (0.3 if "actually" in matched_patterns else 0))

    if is_switch and thread_id:
        logger.info(f"[{thread_id}] NATURAL SWITCH detected: patterns={matched_patterns}, confidence={confidence:.2f}")

    return {
        "is_natural_switch": is_switch,
        "switch_patterns": matched_patterns,
        "confidence": confidence,
    }


# ============================================
# POSITIONAL INDEX RESOLVER (NON-HEURISTIC)
# ============================================


def resolve_positional_reference(
    message: str,
    shown_companies: List[Dict],
    thread_id: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Resolve positional references like "the second one" to actual company indices.

    This is DETERMINISTIC - no heuristics or pattern matching beyond regex.
    Maps ordinals directly to indices in shown_companies.

    Args:
        message: User message like "tell me about the second one"
        shown_companies: List of companies from last results
        thread_id: For logging

    Returns:
        Dict with:
        - resolved: bool - whether a positional reference was found
        - index: int - the resolved index (0-based)
        - target_company: Dict - the resolved company object
        - target_company_id: str - the company ID
        - original_reference: str - what the user said ("second", "3", etc.)

        OR None if no positional reference found
    """
    if not shown_companies:
        return None

    message_lower = message.lower()

    # Try regex match first
    match = POSITIONAL_REGEX.search(message_lower)
    if not match:
        return None

    # Extract the matched group
    ordinal_word = match.group(1)  # "first", "second", etc.
    number_ref = match.group(2)    # "3" from "number 3" or "#3"
    ordinal_num = match.group(3)   # "2" from "2nd"

    index = None
    original_reference = None

    if ordinal_word:
        # Word ordinal: "first", "second", "last"
        original_reference = ordinal_word
        index = ORDINAL_TO_INDEX.get(ordinal_word.lower())

    elif number_ref:
        # Number reference: "number 3", "#3"
        original_reference = f"#{number_ref}"
        try:
            index = int(number_ref) - 1  # Convert 1-based to 0-based
        except ValueError:
            return None

    elif ordinal_num:
        # Ordinal number: "1st", "2nd", "3rd"
        original_reference = f"{ordinal_num}th"
        try:
            index = int(ordinal_num) - 1  # Convert 1-based to 0-based
        except ValueError:
            return None

    if index is None:
        return None

    # Handle "last" (-1)
    if index == -1:
        index = len(shown_companies) - 1

    # Validate index is in range
    if index < 0 or index >= len(shown_companies):
        logger.warning(
            f"[{thread_id}] Positional reference '{original_reference}' "
            f"out of range (index={index}, have {len(shown_companies)} companies)"
        )
        return None

    # Resolve to actual company
    target_company = shown_companies[index]

    result = {
        "resolved": True,
        "index": index,
        "target_company": target_company,
        "target_company_id": target_company.get("id") or target_company.get("company_id"),
        "target_company_name": target_company.get("name") or target_company.get("company_name"),
        "original_reference": original_reference,
    }

    logger.info(
        f"[{thread_id}] POSITIONAL RESOLVED: '{original_reference}' → "
        f"index {index} → {result['target_company_name']}"
    )

    return result


# ============================================
# STRUCTURAL TURN CLASSIFICATION
# ============================================


def classify_turn_structural(
    message: str,
    intent: str,
    extracted_fields: Dict[str, Any],
    conversation_context: Dict[str, Any],
    pending_clarifications: List[Dict],
    shown_companies: List[Dict],
    thread_id: str = "",
) -> Dict[str, Any]:
    """
    Classify the conversation turn using STRUCTURAL signals.

    INTEGRITY RULES ENFORCED:
    - Rule 1: This is the SINGLE SOURCE OF TRUTH for turn classification.
              Routing nodes MUST consume extraction_metadata["turn_classification"],
              not re-implement classification logic.
    - Rule 9: Preserve flags (preserve_context, preserve_shown) are set here and
              MUST be respected by downstream nodes.

    EXPECTED STATE INPUTS (from extraction node):
    - extracted_fields: Dict containing target_industry, location, etc.
    - conversation_context["current_search"]: Previous search parameters
    - conversation_context["shown_companies"]: Previously displayed companies

    SIGNAL PRIORITY (deterministic where possible):
    1. CLARIFICATION_ANSWER: Open clarification + short message
    2. GREETING: Greeting pattern + short message
    3. STATE DIFF: Compare previous vs new search fields
       - is_additive (only adding) → refinement
       - is_replacement (core changed) → new_search
    4. REFERENCE PATTERNS: "which ones", "those in", etc.
       - filter reference + has_previous → refinement
       - continuation reference → continuation
    5. INTENT: Use extraction's intent as tiebreaker

    PRESERVE FLAG SEMANTICS (Rule 9):
    | Turn Type          | preserve_context | preserve_shown |
    |--------------------|------------------|----------------|
    | new_search         | False            | False          |
    | refinement         | True             | True           |
    | continuation       | True             | True           |
    | clarification_answer| True            | True           |

    Args:
        message: User's raw message text
        intent: Intent from extraction node (e.g., "search_companies")
        extracted_fields: Extracted entities from extraction node
        conversation_context: Current context including current_search, shown_companies
        pending_clarifications: List of open/answered clarification questions
        shown_companies: List of company dicts currently displayed to user
        thread_id: Thread ID for logging

    Returns:
        Dict with:
        - turn_type: str ("new_search", "refinement", "continuation", etc.)
        - preserve_context: bool - if True, SearchContext accumulates (Rule 9)
        - preserve_shown: bool - if True, shown_companies preserved (Rule 9)
        - reasoning: str - human-readable explanation
        - signals: Dict[str, Any] - debugging info
        - target_company_id: Optional[str] - if positional reference resolved
        - target_company_name: Optional[str] - if positional reference resolved
        - positional_resolved: bool - True if "the second one" → specific company
    """

    message_lower = message.lower().strip()
    word_count = len(message_lower.split())

    # Get previous search context
    # NOTE: After Phase 4 migration, current_search is no longer dual-written by
    # set_search_context(). Check search_history as additional evidence of prior search.
    current_search = conversation_context.get("current_search") or {}
    search_history = conversation_context.get("search_history", [])
    has_search_context = bool(current_search) or bool(shown_companies) or bool(search_history)

    # Check for open OR recently answered clarifications
    # NOTE: _check_pending_clarifications marks as "answered" BEFORE this runs,
    # so we need to check both "open" and "answered" with an answer field
    open_clarifications = [
        c for c in pending_clarifications if c.get("status") == "open"
    ]
    recently_answered = [
        c for c in pending_clarifications
        if c.get("status") == "answered" and c.get("answer")
    ]

    # Initialize result
    result = {
        "turn_type": "other",
        "preserve_context": False,
        "preserve_shown": False,
        "reasoning": "",
        "signals": {},
        "target_company_id": None,      # Set when positional reference resolved
        "target_company_name": None,    # Set when positional reference resolved
        "positional_resolved": False,   # True if "the second one" → specific company
    }

    # ========================================
    # PRIORITY 0: Positional Reference Resolution (NON-HEURISTIC)
    # ========================================
    # "Tell me about the second one" → resolve to actual company ID
    if shown_companies:
        positional = resolve_positional_reference(message, shown_companies, thread_id)
        if positional:
            result["positional_resolved"] = True
            result["target_company_id"] = positional["target_company_id"]
            result["target_company_name"] = positional["target_company_name"]
            result["signals"]["positional_resolution"] = positional
            # Continue to classify turn type, but we now have a specific target

    # ========================================
    # PRIORITY 1: Clarification Answer
    # ========================================
    # Check for open clarifications OR recently answered ones
    # (extraction marks as "answered" before we run, so check both)
    #
    # 🔥 BUG FIX #0 PART 2: Don't treat additive search refinements as clarification answers
    # If user is answering a clarification BUT the intent is search_companies/refine_search,
    # defer to state diff analysis (PRIORITY 4) to check if it's an additive refinement
    #
    # Example scenario:
    # Turn 1: "software engineering roles" → Bot asks: "What industry?"
    # Turn 2: "in fintech" → This is BOTH:
    #   - A clarification answer (answering "What industry?")
    #   - An additive refinement (adding industry to existing role search)
    #
    # Solution: For search intents, let state diff analysis run first.
    # Only treat as pure clarification_answer if intent is NOT search-related.
    has_clarification_context = open_clarifications or recently_answered
    is_search_intent = intent in ["search_companies", "refine_search"]

    # STRUCTURAL FIX: When clarification context exists AND user provides search-worthy info,
    # treat as new_search (the clarification was answered with actionable data)
    # Example: Bot asks "What industry?" → User says "Fintech in Amsterdam" → new_search
    if has_clarification_context and is_search_intent:
        result["turn_type"] = "new_search"
        result["preserve_context"] = False  # Fresh search with new criteria
        result["preserve_shown"] = False
        result["reasoning"] = f"Clarification answered with search criteria (intent={intent})"
        logger.info(f"[{thread_id}] TURN: new_search - {result['reasoning']}")
        return result

    if has_clarification_context and word_count <= 10 and not is_search_intent:
        result["turn_type"] = "clarification_answer"
        result["preserve_context"] = True
        result["preserve_shown"] = True
        if recently_answered:
            result["reasoning"] = f"Short response ({word_count} words) answering clarification"
        else:
            result["reasoning"] = f"Short response ({word_count} words) with open clarification"
        logger.info(f"[{thread_id}] TURN: clarification_answer - {result['reasoning']}")
        return result

    # ========================================
    # PRIORITY 2: Greeting
    # ========================================
    is_greeting = any(
        message_lower.startswith(p) or message_lower == p.strip()
        for p in GREETING_PATTERNS
    )
    if is_greeting and word_count <= 5:
        result["turn_type"] = "greeting"
        result["preserve_context"] = True
        result["preserve_shown"] = True
        result["reasoning"] = "Social/greeting message"
        logger.info(f"[{thread_id}] TURN: greeting - {result['reasoning']}")
        return result

    # ========================================
    # PRIORITY 3: Continuation (explicit patterns)
    # ========================================
    reference_analysis = detect_reference_patterns(message, thread_id)
    if reference_analysis["has_continuation_reference"] and has_search_context:
        result["turn_type"] = "continuation"
        result["preserve_context"] = True
        result["preserve_shown"] = True
        result["reasoning"] = f"Continuation pattern: {reference_analysis['continuation_matches'][:2]}"
        result["signals"]["reference_analysis"] = reference_analysis
        logger.info(f"[{thread_id}] TURN: continuation - {result['reasoning']}")
        return result

    # ========================================
    # PRIORITY 4: Search Intent Classification
    # ========================================
    if intent in ["search_companies", "refine_search"]:

        # Compute state diff (PRIMARY SIGNAL)
        state_diff = compute_search_field_diff(
            current_search, extracted_fields, thread_id
        )
        result["signals"]["state_diff"] = state_diff
        result["signals"]["reference_analysis"] = reference_analysis

        if has_search_context:

            # SIGNAL A0: Subset from previous (strongest signal - preserve shown)
            # "out of these, which are remote?" → filter shown results
            if reference_analysis["has_subset_reference"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True  # Critical: filter from shown
                result["reasoning"] = (
                    f"Subset from shown: {reference_analysis['subset_matches'][:2]}"
                )
                logger.info(f"[{thread_id}] TURN: refinement (subset) - {result['reasoning']}")
                return result

            # SIGNAL A1: Exclusion pattern (refinement that tightens)
            # "fintech but not banks" → filter out matches
            if reference_analysis["has_exclusion"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = (
                    f"Exclusion filter: {reference_analysis['exclusion_matches'][:2]}"
                )
                logger.info(f"[{thread_id}] TURN: refinement (exclusion) - {result['reasoning']}")
                return result

            # SIGNAL A2: Preference/ranking (same results, re-order)
            # "sort by salary" → re-rank existing
            if reference_analysis["has_preference"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = (
                    f"Preference/ranking: {reference_analysis['preference_matches'][:2]}"
                )
                logger.info(f"[{thread_id}] TURN: refinement (preference) - {result['reasoning']}")
                return result

            # SIGNAL A3: Reference-based filtering
            # "which ones are in Amsterdam?" → filter previous results
            if reference_analysis["has_filter_reference"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = (
                    f"Reference-based filter: {reference_analysis['filter_matches'][:2]}"
                )
                logger.info(f"[{thread_id}] TURN: refinement (reference) - {result['reasoning']}")
                return result

            # 🔥 CRITICAL FIX (2024-12-02): Check CORE_FIELD replacement FIRST!
            # SIGNAL B: Core field replacement (MOVED UP - HIGHEST PRIORITY)
            # Industry or location changed → new search
            # This MUST be checked BEFORE qualifier matches to handle cases like:
            # - "fintech startups" after "healthtech" → industry CHANGED (new_search), even though "startups" is a qualifier
            # EXCEPTION: If location "change" is actually a work-arrangement filter, treat as refinement
            if state_diff["is_replacement"]:
                # Check if the "replacement" is actually adding a work-arrangement filter
                if state_diff.get("location_is_work_arrangement"):
                    result["turn_type"] = "refinement"
                    result["preserve_context"] = True
                    result["preserve_shown"] = True
                    result["reasoning"] = "Work-arrangement filter (e.g., 'remote') - preserving context"
                    logger.info(f"[{thread_id}] TURN: refinement (work-arrangement) - {result['reasoning']}")
                    return result

                # 🔥 FIX V1 (2025-01-03): Natural switch detection
                # Check if user is intentionally switching ONE field while preserving others
                # Example: "actually I prefer Berlin" after "AI in London" → switch location, keep AI
                natural_switch = detect_natural_switch(message, thread_id)
                if natural_switch["is_natural_switch"]:
                    # User is consciously switching - preserve non-switched fields
                    switched_fields = list(state_diff["core_changed"])
                    result["turn_type"] = "anchor_switch"
                    result["preserve_context"] = True  # KEY FIX: preserve non-switched anchors
                    result["preserve_shown"] = False   # New search needed with updated criteria
                    result["reasoning"] = (
                        f"Natural switch: {natural_switch['switch_patterns'][:2]} → "
                        f"switching {switched_fields}, preserving other anchors"
                    )
                    result["signals"]["natural_switch"] = natural_switch
                    result["signals"]["switched_fields"] = switched_fields
                    logger.info(f"[{thread_id}] TURN: anchor_switch - {result['reasoning']}")
                    return result

                # No natural switch pattern - this is a true new search (user starting fresh)
                result["turn_type"] = "new_search"
                result["preserve_context"] = False
                result["preserve_shown"] = False
                result["reasoning"] = (
                    f"Core field changed: {state_diff['core_changed']}"
                )
                logger.info(f"[{thread_id}] TURN: new_search (replacement) - {result['reasoning']}")
                return result

            # SIGNAL C: REFINEMENT QUALIFIERS (NOW AFTER core field check)
            # "only startups", "just remote ones" → refinement
            # NOW SAFE: Core field changes have been handled above, so qualifier matches won't override industry changes
            if reference_analysis["qualifier_matches"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = (
                    f"Refinement qualifier: {reference_analysis['qualifier_matches'][:2]}"
                )
                logger.info(f"[{thread_id}] TURN: refinement (qualifier) - {result['reasoning']}")
                return result

            # SIGNAL E: Single-field addition (refinement)
            # "Amsterdam" after "show me fintech" = fintech + Amsterdam
            # "in fintech" after "software engineers" = software engineers + fintech
            # "with visa" after "fintech in amsterdam" = fintech + amsterdam + visa
            added = state_diff["added_fields"]
            changed = state_diff["changed_fields"]

            # 🔥 BUG FIX #0: Detect additive refinement patterns
            # If user is ONLY ADDING fields (not changing existing ones), treat as refinement
            # This fixes: "in fintech", "amsterdam", "with visa" being misclassified as new_search
            is_pure_addition = bool(added) and not bool(changed)

            if is_pure_addition and len(added) <= 2:
                # User is adding 1-2 new constraints to existing search
                # Examples:
                # - "in fintech" adds industry → refinement
                # - "amsterdam" adds location → refinement
                # - "with visa" adds visa_sponsorship → refinement
                # - "remote startups" adds remote + company_type → refinement
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                added_fields_str = ", ".join(added)
                result["reasoning"] = f"Adding constraint(s) to existing search: {added_fields_str}"
                logger.info(f"[{thread_id}] TURN: refinement (additive) - {result['reasoning']}")
                return result

        # No prior context → new search
        result["turn_type"] = "new_search"
        result["preserve_context"] = False
        result["preserve_shown"] = False
        result["reasoning"] = "Search intent without prior context or refinement signals"
        logger.info(f"[{thread_id}] TURN: new_search - {result['reasoning']}")
        return result

    # ========================================
    # PRIORITY 5: Profile Sharing
    # ========================================
    profile_fields = {"current_role", "target_role", "years_experience", "experience_level"}
    search_fields = {"target_industry", "location", "target_company_type"}

    extracted_profile = sum(1 for k in extracted_fields if k in profile_fields and extracted_fields[k])
    extracted_search = sum(1 for k in extracted_fields if k in search_fields and extracted_fields[k])

    if intent == "share_info" or (extracted_profile > 0 and extracted_search == 0):
        result["turn_type"] = "profile_share"
        result["preserve_context"] = True
        result["preserve_shown"] = True
        result["reasoning"] = f"Profile sharing (profile={extracted_profile}, search={extracted_search})"
        logger.info(f"[{thread_id}] TURN: profile_share - {result['reasoning']}")
        return result

    # ========================================
    # PRIORITY 6: get_more_results intent
    # ========================================
    if intent == "get_more_results":
        result["turn_type"] = "continuation"
        result["preserve_context"] = True
        result["preserve_shown"] = True
        result["reasoning"] = "Explicit get_more_results intent"
        logger.info(f"[{thread_id}] TURN: continuation - {result['reasoning']}")
        return result

    # Default: other
    result["reasoning"] = "No specific classification signals detected"
    logger.info(f"[{thread_id}] TURN: other - {result['reasoning']}")
    return result


# ================================================================================
# PUBLIC HELPER FUNCTIONS - USE THESE IN OTHER NODES
# ================================================================================
# These are the ONLY functions other nodes should use to query turn classification.
# They read from the turn_classification dict and return simple boolean/value answers.
#
# DO NOT inspect message strings or re-implement pattern logic in other nodes!
# ================================================================================


def should_preserve_context(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if conversation context should be preserved.

    Use this in context_memory to decide whether to merge or replace context.

    Returns:
        True if context should be preserved (refinement, continuation, etc.)
        False if context should be cleared (new_search)
    """
    return turn_classification.get("preserve_context", False)


def should_preserve_shown_companies(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if shown companies should be preserved.

    Use this in search/context_filter to decide whether to filter from
    existing shown_companies or fetch new results.

    Returns:
        True if shown companies should be preserved
        False if new search results should replace them
    """
    return turn_classification.get("preserve_shown", False)


def is_refinement(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this is a refinement turn (filtering/narrowing existing search).

    Examples: "which ones are in Amsterdam?", "only remote ones"

    Returns:
        True if turn_type is "refinement"
    """
    return turn_classification.get("turn_type") == "refinement"


# Alias for backwards compatibility
is_refinement_turn = is_refinement


def is_continuation(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this is a continuation turn (more of the same results).

    Examples: "show me more", "what else?", "continue"

    Returns:
        True if turn_type is "continuation"
    """
    return turn_classification.get("turn_type") == "continuation"


# Alias for backwards compatibility
is_continuation_turn = is_continuation


def is_new_search(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this is a new search turn (fresh search with new criteria).

    Examples: "show me healthcare companies instead", "what about Berlin?"

    Returns:
        True if turn_type is "new_search"
    """
    return turn_classification.get("turn_type") == "new_search"


# Alias for backwards compatibility
is_new_search_turn = is_new_search


def is_anchor_switch(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this is an anchor switch turn (user intentionally switching one core field).

    🔥 FIX V1 (2025-01-03): Added for field-level preservation during switches.

    Examples: "actually I prefer Berlin" (after AI in London → switch location, keep AI)
              "let's try healthcare instead" (after fintech search → switch industry)

    Key difference from new_search:
    - new_search: User starting completely fresh, no preservation
    - anchor_switch: User consciously changing ONE dimension, preserve others

    Returns:
        True if turn_type is "anchor_switch"
    """
    return turn_classification.get("turn_type") == "anchor_switch"


# Alias for backwards compatibility
is_anchor_switch_turn = is_anchor_switch


def is_clarification_answer(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this is a clarification answer turn (responding to bot's question).

    Examples: "fintech" (after bot asked "which industry?")

    Returns:
        True if turn_type is "clarification_answer"
    """
    return turn_classification.get("turn_type") == "clarification_answer"


def is_greeting(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this is a greeting turn (social/pleasantry).

    Examples: "hi", "thanks", "bye"

    Returns:
        True if turn_type is "greeting"
    """
    return turn_classification.get("turn_type") == "greeting"


def is_profile_share(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this is a profile sharing turn (user sharing personal info).

    Examples: "I have 5 years of Python experience"

    Returns:
        True if turn_type is "profile_share"
    """
    return turn_classification.get("turn_type") == "profile_share"


def get_turn_type(turn_classification: Dict[str, Any]) -> str:
    """
    Get the turn type string.

    Returns:
        One of: "new_search", "refinement", "continuation",
        "clarification_answer", "profile_share", "greeting", "other"
    """
    return turn_classification.get("turn_type", "other")


def get_target_company_id(turn_classification: Dict[str, Any]) -> Optional[str]:
    """
    Get the target company ID if positional reference was resolved.

    Use this when user says "the second one", "number 3", etc.

    Returns:
        Company ID string if positional was resolved, None otherwise
    """
    if turn_classification.get("positional_resolved"):
        return turn_classification.get("target_company_id")
    return None


def get_target_company_name(turn_classification: Dict[str, Any]) -> Optional[str]:
    """
    Get the target company name if positional reference was resolved.

    Returns:
        Company name string if positional was resolved, None otherwise
    """
    if turn_classification.get("positional_resolved"):
        return turn_classification.get("target_company_name")
    return None


def was_llm_fallback_used(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if LLM fallback was used for this classification.

    Useful for telemetry and debugging.

    Returns:
        True if LLM was invoked for this turn
    """
    return turn_classification.get("llm_fallback_used", False)


def was_ambiguous(turn_classification: Dict[str, Any]) -> bool:
    """
    Check if this turn was detected as ambiguous.

    Useful for telemetry and debugging.

    Returns:
        True if turn was ambiguous (LLM fallback may or may not have been used)
    """
    return turn_classification.get("ambiguous", False)


# ============================================
# AMBIGUITY DETECTION
# ============================================


def is_ambiguous(
    message: str,
    state_diff: Dict[str, Any],
    reference_analysis: Dict[str, Any],
    intent: str,
    has_search_context: bool,
) -> bool:
    """
    Determine if turn classification is ambiguous and needs LLM fallback.

    Returns True only when deterministic signals are insufficient.
    This should happen for roughly ~5% of cases.

    Ambiguity triggers:
    1. Search intent but no clear state diff signals AND no reference patterns
    2. Message is long enough to have nuance (>3 words) but no structural signals
    3. Has search context but unclear if refining or starting fresh

    NOT ambiguous:
    - Greeting (short + greeting pattern)
    - Clarification answer (open clarification + short response)
    - Clear reference patterns ("which ones", "those in")
    - Clear state diff (additive or replacement)
    - No prior context (definitely new search)

    Args:
        message: User message
        state_diff: From compute_search_field_diff()
        reference_analysis: From detect_reference_patterns()
        intent: Extracted intent from LLM
        has_search_context: Whether there's prior search context

    Returns:
        True if deterministic classification failed, False otherwise
    """
    message_lower = message.lower().strip()
    word_count = len(message_lower.split())

    # Short messages (<= 3 words) are rarely ambiguous
    if word_count <= 3:
        return False

    # Non-search intents are handled deterministically
    if intent not in ("search_companies", "refine_search", "search_recruiters"):
        return False

    # No prior context = definitely new search, not ambiguous
    if not has_search_context:
        return False

    # Clear reference patterns detected = not ambiguous
    if reference_analysis.get("has_filter_reference"):
        return False
    if reference_analysis.get("has_continuation_reference"):
        return False
    if reference_analysis.get("has_subset_reference"):
        return False
    if reference_analysis.get("has_exclusion"):
        return False
    if reference_analysis.get("has_preference"):
        return False
    if reference_analysis.get("has_positional"):
        return False
    if reference_analysis.get("qualifier_matches"):
        return False

    # Clear state diff signals = not ambiguous
    if state_diff.get("is_additive") and state_diff.get("added_fields"):
        return False
    if state_diff.get("is_replacement") and state_diff.get("core_changed"):
        return False

    # Has search context but no clear signals - this is ambiguous
    # Example: "fintech Amsterdam" after "show me AI companies"
    # Is this refinement (add Amsterdam to AI) or new search (fintech + Amsterdam)?
    logger.debug(
        f"AMBIGUITY DETECTED: intent={intent}, has_context={has_search_context}, "
        f"no clear state_diff or reference signals"
    )
    return True


# ============================================
# LLM FALLBACK CLASSIFIER
# ============================================


async def llm_classify_turn(
    message: str,
    conversation_context: Dict[str, Any],
    extracted_fields: Dict[str, Any],
    thread_id: str = "",
) -> Dict[str, Any]:
    """
    LLM-based turn classification for truly ambiguous cases.

    This is the TERTIARY fallback - only called when:
    1. State diff signals are unclear
    2. Reference patterns don't match
    3. Ambiguity is detected

    Uses a focused prompt to classify as new_search vs refinement.
    Returns structured output matching classify_turn_structural().

    Cost: ~100-200 tokens per call
    Latency: ~200-400ms
    Expected frequency: ~5% of turns

    Args:
        message: Current user message
        conversation_context: Current search context
        extracted_fields: Fields extracted from current message
        thread_id: For logging

    Returns:
        Dict with turn_type, preserve_context, preserve_shown, reasoning
    """
    global _telemetry
    start_time = time.time()

    try:
        # Import LLM here to avoid circular imports
        from core.llm import structured_llm

        current_search = conversation_context.get("current_search", {})
        last_results = conversation_context.get("last_results_summary", "")

        # Build minimal context for the LLM
        # Migration: Use .get() consistently instead of [] access for safety
        context_summary = []
        if industry := current_search.get("industry"):
            context_summary.append(f"Industry: {industry}")
        if location := current_search.get("location"):
            context_summary.append(f"Location: {location}")
        if company_type := current_search.get("company_type"):
            context_summary.append(f"Company type: {company_type}")

        context_str = ", ".join(context_summary) if context_summary else "None"

        # Extracted fields from current message
        extracted_summary = []
        if extracted_fields.get("target_industry"):
            extracted_summary.append(f"Industry: {extracted_fields['target_industry']}")
        if extracted_fields.get("location"):
            extracted_summary.append(f"Location: {extracted_fields['location']}")
        if extracted_fields.get("target_company_type"):
            extracted_summary.append(f"Company type: {extracted_fields['target_company_type']}")

        extracted_str = ", ".join(extracted_summary) if extracted_summary else "None"

        prompt = f"""Classify this conversation turn as either NEW_SEARCH or REFINEMENT.

PREVIOUS SEARCH CONTEXT: {context_str}
LAST RESULTS: {last_results[:200] if last_results else "None"}

CURRENT MESSAGE: "{message}"
EXTRACTED FROM MESSAGE: {extracted_str}

Rules:
- NEW_SEARCH: User wants to start a completely different search (different industry/topic)
- REFINEMENT: User wants to filter, narrow, or add constraints to existing search

Examples:
- After "fintech companies": "which ones are in Berlin?" → REFINEMENT (adding location filter)
- After "fintech companies": "show me healthcare instead" → NEW_SEARCH (different industry)
- After "AI startups": "what about fintech?" → NEW_SEARCH (switching topic)
- After "AI startups": "only remote ones" → REFINEMENT (adding constraint)

Respond with ONLY one word: NEW_SEARCH or REFINEMENT"""

        logger.info(f"[{thread_id}] LLM TURN CLASSIFIER: Calling for ambiguous case")

        # Call LLM
        response = await structured_llm.ainvoke(prompt)
        response_text = response.content.strip().upper()

        # Parse response
        if "NEW_SEARCH" in response_text:
            turn_type = "new_search"
            preserve = False
        else:
            # Default to refinement if unclear (safer - preserves context)
            turn_type = "refinement"
            preserve = True

        # Calculate latency
        latency_ms = (time.time() - start_time) * 1000

        # Update telemetry
        _telemetry["turn_llm_fallback_invocations"] += 1
        _telemetry["turn_llm_fallback_latency_ms_sum"] += latency_ms

        result = {
            "turn_type": turn_type,
            "preserve_context": preserve,
            "preserve_shown": preserve,
            "reasoning": f"LLM classified as {turn_type}",
            "llm_fallback_used": True,
            "llm_response": response_text,
            "llm_latency_ms": latency_ms,
        }

        logger.info(
            f"[{thread_id}] LLM TURN CLASSIFIER: {turn_type} "
            f"(response: {response_text[:50]}, latency: {latency_ms:.0f}ms)"
        )

        return result

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; LLM fallback is best-effort.
        # Calculate latency even on error
        latency_ms = (time.time() - start_time) * 1000

        # If LLM fails, default to refinement (safer)
        logger.warning(
            f"[{thread_id}] LLM turn classifier failed after {latency_ms:.0f}ms: {e}. "
            f"Defaulting to refinement."
        )
        return {
            "turn_type": "refinement",
            "preserve_context": True,
            "preserve_shown": True,
            "reasoning": f"LLM fallback failed ({e}), defaulting to refinement",
            "llm_fallback_used": True,
            "llm_error": str(e),
            "llm_latency_ms": latency_ms,
        }


# ============================================
# ASYNC TURN CLASSIFICATION WITH LLM FALLBACK
# ============================================


async def classify_turn_with_fallback(
    message: str,
    intent: str,
    extracted_fields: Dict[str, Any],
    conversation_context: Dict[str, Any],
    pending_clarifications: List[Dict],
    shown_companies: List[Dict],
    thread_id: str = "",
) -> Dict[str, Any]:
    """
    Async turn classification with LLM fallback for ambiguous cases.

    This is the main entry point for turn classification in async contexts.
    It wraps classify_turn_structural() and adds LLM fallback when:
    1. USE_TURN_LLM_FALLBACK is enabled
    2. The turn is detected as ambiguous

    Pipeline:
    1. Run deterministic classification (state diff + patterns)
    2. If ambiguous AND LLM fallback enabled → call LLM
    3. Return final classification

    Args:
        message: Current user message
        intent: Extracted intent
        extracted_fields: Extracted fields from current message
        conversation_context: Previous conversation context
        pending_clarifications: Any pending clarifications
        shown_companies: Companies shown in previous results
        thread_id: For logging

    Returns:
        Dict with turn_type, preserve_context, preserve_shown, reasoning, etc.
    """
    global _telemetry

    # Update telemetry counter
    _telemetry["turn_classifications_total"] += 1

    # Step 1: Run deterministic classification
    result = classify_turn_structural(
        message=message,
        intent=intent,
        extracted_fields=extracted_fields,
        conversation_context=conversation_context,
        pending_clarifications=pending_clarifications,
        shown_companies=shown_companies,
        thread_id=thread_id,
    )

    # Step 2: Check if we need LLM fallback
    if not USE_TURN_LLM_FALLBACK:
        result["llm_fallback_used"] = False
        return result

    # Step 2b: Check per-turn LLM budget (soft guard against runaway costs)
    llm_calls_this_turn = conversation_context.get("llm_calls_this_turn", 0)
    if llm_calls_this_turn >= MAX_LLM_CALLS_PER_TURN:
        logger.warning(
            f"[{thread_id}] LLM budget exceeded ({llm_calls_this_turn}/{MAX_LLM_CALLS_PER_TURN}). "
            f"Skipping turn classification fallback."
        )
        result["llm_fallback_used"] = False
        result["llm_budget_exceeded"] = True
        return result

    # Get signals from the classification
    state_diff = result.get("signals", {}).get("state_diff", {})
    reference_analysis = result.get("signals", {}).get("reference_analysis", {})

    # Check for search context
    current_search = conversation_context.get("current_search", {})
    has_search_context = bool(current_search) or bool(shown_companies)

    # Step 3: Detect ambiguity
    ambiguous = is_ambiguous(
        message=message,
        state_diff=state_diff,
        reference_analysis=reference_analysis,
        intent=intent,
        has_search_context=has_search_context,
    )

    if not ambiguous:
        result["llm_fallback_used"] = False
        result["ambiguous"] = False
        return result

    # Update ambiguous detection counter
    _telemetry["turn_ambiguous_detections"] += 1

    # Step 4: Call LLM for ambiguous cases
    logger.info(
        f"[{thread_id}] Turn classified as AMBIGUOUS - invoking LLM fallback "
        f"(llm_calls_this_turn={llm_calls_this_turn})"
    )

    llm_result = await llm_classify_turn(
        message=message,
        conversation_context=conversation_context,
        extracted_fields=extracted_fields,
        thread_id=thread_id,
    )

    # Merge LLM result with existing signals
    llm_result["signals"] = result.get("signals", {})
    llm_result["ambiguous"] = True

    # Preserve positional resolution if any
    if result.get("positional_resolved"):
        llm_result["positional_resolved"] = True
        llm_result["target_company_id"] = result.get("target_company_id")
        llm_result["target_company_name"] = result.get("target_company_name")

    logger.info(
        f"[{thread_id}] LLM FALLBACK RESULT: {llm_result['turn_type']} "
        f"(original: {result['turn_type']})"
    )

    return llm_result


def get_preserve_fields(turn_classification: Dict[str, Any]) -> List[str]:
    """
    Based on turn classification, determine which fields to preserve from SearchContext.

    Conservative defaults - can be adjusted based on telemetry.

    Args:
        turn_classification: Result from classify_turn_structural() or classify_turn_with_fallback()

    Returns:
        List of field names to preserve (uses SearchContext canonical field names:
        'industry', 'location', 'role', 'company_type', 'company_name', 'skills', 'remote_friendly')
    """
    turn_type = turn_classification.get('turn_type')

    if turn_type == 'refinement':
        # Preserve core context, user is adding/changing one dimension
        # Example: "Show me fintech in Amsterdam" → "Only the remote friendly ones"
        # Keep: industry, location, role
        # Let user change: company_type, skills, remote_friendly
        return ['industry', 'location', 'role']

    elif turn_type == 'continuation':
        # Preserve everything for "show me more"
        # User wants more results with the same criteria
        return ['industry', 'location', 'role', 'company_type', 'skills', 'remote_friendly']

    elif turn_type == 'anchor_switch':
        # 🔥 FIX V1 (2025-01-03): Field-level preservation for anchor switches
        # User is consciously switching ONE field while preserving others
        # Example: "actually I prefer Berlin" after "AI in London" → switch location, keep industry
        # Preserve ALL core fields EXCEPT the ones being switched
        all_core_fields = ['industry', 'location', 'role']
        switched_fields = turn_classification.get('signals', {}).get('switched_fields', [])
        preserve = [f for f in all_core_fields if f not in switched_fields]
        return preserve

    else:  # new_search, greeting, etc.
        # Don't preserve anything - user is starting fresh
        return []