# backend/services/turn_classification_service.py
"""
Turn Classification Service - SINGLE SOURCE OF TRUTH

MIGRATION STATUS: ✅ COMPLETE - All logic moved from domains/conversation/turn_classification.py

This module provides centralized, structural turn classification for multi-turn
conversation handling. It follows Dialog State Tracking (DST) principles:

HYBRID ARCHITECTURE:
1. PRIMARY SIGNAL: State diff (deterministic) - covers ~70% of cases
2. SECONDARY SIGNAL: Positional resolver (deterministic) - covers ~10%
3. TERTIARY SIGNAL: Reference patterns (fast) - covers ~15%
4. LLM FALLBACK: Only for truly ambiguous cases - covers ~5%

This approach gives:
- Determinism where possible (state diff, positional)
- LLM reasoning only when needed
- Lower cost/latency than full LLM classification
- Easier debugging

Turn Types:
- new_search: Fresh search with new/different core criteria
- refinement: Adding constraints to existing search
- continuation: Requesting more of the same results
- clarification_answer: Responding to bot's question
- profile_share: Sharing personal info without search intent
- greeting: Social interaction
- other: Unclassified
"""

from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Set
import logging
import os
import time
import re

import httpx
logger = logging.getLogger(__name__)

# ============================================
# CONFIGURATION
# ============================================

# Config flag for LLM fallback - can be disabled in tests or low-cost environments
USE_TURN_LLM_FALLBACK = os.getenv("USE_TURN_LLM_FALLBACK", "true").lower() == "true"

# Maximum LLM calls per turn to prevent runaway costs
MAX_LLM_CALLS_PER_TURN = int(os.getenv("MAX_LLM_CALLS_PER_TURN", "3"))

# ============================================
# TELEMETRY COUNTERS
# ============================================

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

# ---- REFINEMENT PATTERNS ----
REFERENCE_FILTER_PATTERNS: List[str] = [
    "which ones", "which one", "any of them", "any of those", "any of these",
    "those in", "these in", "the ones", "ones in", "ones that", "ones with",
    "from those", "from these", "of those", "of these", "among them", "among those",
    "filter to", "narrow to", "narrow down", "only the", "just the",
    " too", " also", "as well", "include ", "add ", "expand to", "similar in",
    "also in", "and in", "and only", "on top of that", "in addition",
    "plus those", "including those", "as well as",
]

# ---- SUBSET PATTERNS ----
SUBSET_FROM_PREVIOUS_PATTERNS: List[str] = [
    "out of these", "out of those", "from the list", "from that list",
    "from your list", "from what you showed", "from what you just showed",
    "among these companies", "among those companies",
]

# ---- EXCLUSION PATTERNS ----
EXCLUSION_PATTERNS: List[str] = [
    "but not", "except for", "other than", "without", "remove the",
    "remove ones", "hide the", "exclude", "not including",
]

# ---- PREFERENCE PATTERNS ----
PREFERENCE_PATTERNS: List[str] = [
    "sort by", "order by", "show the best", "show the top",
    "prioritize", "put first", "rank by", "best matches", "top matches",
]

# ---- POSITIONAL PATTERNS ----
POSITIONAL_REFERENCE_PATTERNS: List[str] = [
    "the first company", "the second company", "the third company",
    "number 1", "number one", "number 2", "number two", "number 3", "number three",
    "#1", "#2", "#3", "the last one", "the last company",
]

# ---- CONTINUATION PATTERNS ----
CONTINUATION_PATTERNS: List[str] = [
    "show me more", "more companies", "more options", "more results",
    "next", "continue", "keep going", "what else", "any more", "additional",
    "other options", "different companies", "tell me more", "more about",
    "tell me about", "the first one", "the second one", "the third one",
    "the fourth one", "the fifth one", "go back to", "back to the", "return to",
    "save the", "save these", "save those", "add to shortlist", "add to my list",
    "shortlist", "target companies", "target company", "my targets",
    "top 5", "top 3", "top five", "top three", "best ones", "favorite",
    "favourites", "these companies", "those companies", "from those",
    "from these", "among these", "among those",
]

# ---- GREETING PATTERNS ----
GREETING_PATTERNS: List[str] = [
    "hello", "hi ", "hi!", "hey", "thanks", "thank you", "bye", "goodbye",
]

# ---- REFINEMENT QUALIFIERS ----
REFINEMENT_QUALIFIERS: List[str] = [
    "only", "just", "filter", "narrow", "limit", "specifically",
    "startup", "enterprise", "remote", "small", "large",
]

# ============================================
# POSITIONAL INDEX MAPPING
# ============================================

ORDINAL_TO_INDEX: Dict[str, int] = {
    "first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4,
    "sixth": 5, "seventh": 6, "eighth": 7, "ninth": 8, "tenth": 9,
    "last": -1,
    "one": 0, "two": 1, "three": 2, "four": 3, "five": 4,
    "six": 5, "seven": 6, "eight": 7, "nine": 8, "ten": 9,
}

POSITIONAL_REGEX = re.compile(
    r"(?:the\s+)?"
    r"(?:"
    r"(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)"
    r"|"
    r"(?:number|#|no\.?)\s*(\d+)"
    r"|"
    r"(\d+)(?:st|nd|rd|th)"
    r")"
    r"(?:\s+(?:one|company|result|option))?",
    re.IGNORECASE
)


# ============================================
# TYPED RESULT DATACLASS
# ============================================

@dataclass
class TurnClassificationResult:
    """Typed result from turn classification."""
    success: bool
    turn_type: str = "other"
    preserve_context: bool = False
    preserve_shown: bool = False
    reasoning: str = ""
    signals: Dict[str, Any] = field(default_factory=dict)
    target_company_id: Optional[str] = None
    target_company_name: Optional[str] = None
    positional_resolved: bool = False
    llm_fallback_used: bool = False
    ambiguous: bool = False
    processing_time: float = 0.0
    error_id: Optional[str] = None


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
    """
    CORE_FIELDS = {"industry", "target_industry", "location"}
    ADDITIVE_FIELDS = {"target_company_type", "company_size", "remote", "skills"}
    WORK_ARRANGEMENT_VALUES = {"remote", "hybrid", "on-site", "onsite", "wfh", "work from home"}

    def normalize_key(key: str) -> str:
        mapping = {
            "target_industry": "industry",
            "target_company_type": "company_type",
            "target_role": "role",
            "target_location": "location",
        }
        return mapping.get(key, key)

    prev_fields: Dict[str, Any] = {}
    if previous_search:
        for key, value in previous_search.items():
            if value:
                prev_fields[key] = value

    new_fields: Dict[str, Any] = {}
    search_relevant_keys = {
        "target_industry", "location", "target_company_type",
        "company_size", "skills", "remote", "work_preferences"
    }
    for key, value in extracted_fields.items():
        if key in search_relevant_keys and value:
            new_fields[normalize_key(key)] = value

    prev_keys = set(prev_fields.keys())
    new_keys = set(new_fields.keys())

    preserved: Set[str] = set()
    added: Set[str] = set()
    changed: Set[str] = set()
    removed: Set[str] = set()
    location_is_work_arrangement = False

    for key in new_keys:
        if key in prev_keys:
            prev_val = str(prev_fields[key]).lower().strip()
            new_val = str(new_fields[key]).lower().strip()

            if key == "industry" and thread_id:
                logger.info(f"[{thread_id}] INDUSTRY COMPARISON: '{prev_val}' vs '{new_val}'")

            is_same_value = prev_val == new_val

            if key == "industry" and not is_same_value:
                # CA.12: Use ontology canonical-key comparison instead of a
                # hardcoded synonym dict. Direct dict lookup (no BERT
                # fallback). Falls back to the local synonym dict if
                # ontology isn't available.
                try:
                    from core.ontology_cache import get_ontology_cache
                    oc = get_ontology_cache()
                    syn = getattr(oc, "_industry_synonyms", {})
                    e_prev = syn.get(prev_val)
                    e_new = syn.get(new_val)
                    if e_prev and e_new and e_prev.get("key") == e_new.get("key"):
                        is_same_value = True
                except (ImportError, AttributeError, RuntimeError):
                    pass

                if not is_same_value:
                    industry_synonyms = {
                        "fintech": ["financial technology", "finance", "banking"],
                        "healthtech": ["healthcare technology", "health", "medical"],
                        "edtech": ["education technology", "education"],
                        "ai": ["artificial intelligence", "machine learning"],
                    }
                    for abbrev, expansions in industry_synonyms.items():
                        if new_val == abbrev and any(exp in prev_val for exp in expansions):
                            is_same_value = True
                            break
                        if prev_val == abbrev and any(exp in new_val for exp in expansions):
                            is_same_value = True
                            break

            if is_same_value:
                preserved.add(key)
            else:
                if key == "location" and new_val in WORK_ARRANGEMENT_VALUES:
                    location_is_work_arrangement = True
                    added.add("work_arrangement")
                else:
                    changed.add(key)
        else:
            if key == "location" and new_fields[key].lower().strip() in WORK_ARRANGEMENT_VALUES:
                location_is_work_arrangement = True
                added.add("work_arrangement")
            else:
                added.add(key)

    has_previous = bool(prev_fields)
    is_additive = bool(added) and not bool(changed)
    is_replacement = bool(changed & CORE_FIELDS)

    result = {
        "has_previous": has_previous,
        "previous_fields": prev_fields,
        "new_fields": new_fields,
        "preserved_fields": sorted(preserved),
        "added_fields": sorted(added),
        "changed_fields": sorted(changed),
        "removed_fields": sorted(removed),
        "is_additive": is_additive,
        "is_replacement": is_replacement,
        "core_changed": sorted(changed & CORE_FIELDS),
        "additive_added": sorted(added & ADDITIVE_FIELDS),
        "location_is_work_arrangement": location_is_work_arrangement,
    }

    if thread_id:
        logger.debug(f"[{thread_id}] STATE DIFF: prev={prev_keys}, new={new_keys}, "
                    f"added={added}, changed={changed}, is_additive={is_additive}")

    return result


# ============================================
# REFERENCE DETECTION (SECONDARY SIGNAL)
# ============================================

def detect_reference_patterns(message: str, thread_id: str = "") -> Dict[str, Any]:
    """Detect reference patterns in the message using pattern matching."""
    message_lower = message.lower().strip()

    filter_matches = [p for p in REFERENCE_FILTER_PATTERNS if p in message_lower]
    has_filter = bool(filter_matches)

    continuation_matches = [p for p in CONTINUATION_PATTERNS if p in message_lower]
    has_continuation = bool(continuation_matches)

    qualifier_matches = [p for p in REFINEMENT_QUALIFIERS if p in message_lower]

    subset_matches = [p for p in SUBSET_FROM_PREVIOUS_PATTERNS if p in message_lower]
    has_subset = bool(subset_matches)

    exclusion_matches = [p for p in EXCLUSION_PATTERNS if p in message_lower]
    has_exclusion = bool(exclusion_matches)

    preference_matches = [p for p in PREFERENCE_PATTERNS if p in message_lower]
    has_preference = bool(preference_matches)

    positional_matches = [p for p in POSITIONAL_REFERENCE_PATTERNS if p in message_lower]
    has_positional = bool(positional_matches)

    confidence = 0.0
    if filter_matches:
        confidence += 0.4 * min(len(filter_matches), 3)
    if qualifier_matches:
        confidence += 0.2 * min(len(qualifier_matches), 2)
    if subset_matches:
        confidence += 0.5
    if exclusion_matches:
        confidence += 0.4
    if preference_matches:
        confidence += 0.3
    if positional_matches:
        confidence += 0.5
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
        logger.debug(f"[{thread_id}] REFERENCE PATTERNS: filter={filter_matches}, "
                    f"continuation={continuation_matches}")

    return result


# ============================================
# POSITIONAL INDEX RESOLVER
# ============================================

def resolve_positional_reference(
    message: str,
    shown_companies: List[Dict],
    thread_id: str = "",
) -> Optional[Dict[str, Any]]:
    """Resolve positional references like 'the second one' to actual company indices."""
    if not shown_companies:
        return None

    message_lower = message.lower()
    match = POSITIONAL_REGEX.search(message_lower)
    if not match:
        return None

    ordinal_word = match.group(1)
    number_ref = match.group(2)
    ordinal_num = match.group(3)

    index = None
    original_reference = None

    if ordinal_word:
        original_reference = ordinal_word
        index = ORDINAL_TO_INDEX.get(ordinal_word.lower())
    elif number_ref:
        original_reference = f"#{number_ref}"
        try:
            index = int(number_ref) - 1
        except ValueError:
            return None
    elif ordinal_num:
        original_reference = f"{ordinal_num}th"
        try:
            index = int(ordinal_num) - 1
        except ValueError:
            return None

    if index is None:
        return None

    if index == -1:
        index = len(shown_companies) - 1

    if index < 0 or index >= len(shown_companies):
        logger.warning(f"[{thread_id}] Positional reference '{original_reference}' "
                      f"out of range (index={index}, have {len(shown_companies)} companies)")
        return None

    target_company = shown_companies[index]

    result = {
        "resolved": True,
        "index": index,
        "target_company": target_company,
        "target_company_id": target_company.get("id") or target_company.get("company_id"),
        "target_company_name": target_company.get("name") or target_company.get("company_name"),
        "original_reference": original_reference,
    }

    logger.info(f"[{thread_id}] POSITIONAL RESOLVED: '{original_reference}' → "
               f"index {index} → {result['target_company_name']}")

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

    This is the SINGLE SOURCE OF TRUTH for turn classification.
    """
    message_lower = message.lower().strip()
    word_count = len(message_lower.split())

    current_search = conversation_context.get("current_search", {})
    has_search_context = bool(current_search) or bool(shown_companies)

    open_clarifications = [c for c in pending_clarifications if c.get("status") == "open"]
    recently_answered = [c for c in pending_clarifications
                        if c.get("status") == "answered" and c.get("answer")]

    result = {
        "turn_type": "other",
        "preserve_context": False,
        "preserve_shown": False,
        "reasoning": "",
        "signals": {},
        "target_company_id": None,
        "target_company_name": None,
        "positional_resolved": False,
    }

    # PRIORITY 0: Positional Reference Resolution
    if shown_companies:
        positional = resolve_positional_reference(message, shown_companies, thread_id)
        if positional:
            result["positional_resolved"] = True
            result["target_company_id"] = positional["target_company_id"]
            result["target_company_name"] = positional["target_company_name"]
            result["signals"]["positional_resolution"] = positional

    # PRIORITY 1: Clarification Answer
    has_clarification_context = open_clarifications or recently_answered
    is_search_intent = intent in ["search_companies", "refine_search"]

    if has_clarification_context and is_search_intent:
        result["turn_type"] = "new_search"
        result["preserve_context"] = False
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

    # PRIORITY 2: Greeting
    is_greeting = any(message_lower.startswith(p) or message_lower == p.strip()
                     for p in GREETING_PATTERNS)
    if is_greeting and word_count <= 5:
        result["turn_type"] = "greeting"
        result["preserve_context"] = True
        result["preserve_shown"] = True
        result["reasoning"] = "Social/greeting message"
        logger.info(f"[{thread_id}] TURN: greeting - {result['reasoning']}")
        return result

    # PRIORITY 3: Continuation (explicit patterns)
    reference_analysis = detect_reference_patterns(message, thread_id)
    if reference_analysis["has_continuation_reference"] and has_search_context:
        result["turn_type"] = "continuation"
        result["preserve_context"] = True
        result["preserve_shown"] = True
        result["reasoning"] = f"Continuation pattern: {reference_analysis['continuation_matches'][:2]}"
        result["signals"]["reference_analysis"] = reference_analysis
        logger.info(f"[{thread_id}] TURN: continuation - {result['reasoning']}")
        return result

    # PRIORITY 4: Search Intent Classification
    if intent in ["search_companies", "refine_search"]:
        state_diff = compute_search_field_diff(current_search, extracted_fields, thread_id)
        result["signals"]["state_diff"] = state_diff
        result["signals"]["reference_analysis"] = reference_analysis

        if has_search_context:
            # SIGNAL A0: Subset from previous
            if reference_analysis["has_subset_reference"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = f"Subset from shown: {reference_analysis['subset_matches'][:2]}"
                logger.info(f"[{thread_id}] TURN: refinement (subset) - {result['reasoning']}")
                return result

            # SIGNAL A1: Exclusion pattern
            if reference_analysis["has_exclusion"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = f"Exclusion filter: {reference_analysis['exclusion_matches'][:2]}"
                logger.info(f"[{thread_id}] TURN: refinement (exclusion) - {result['reasoning']}")
                return result

            # SIGNAL A2: Preference/ranking
            if reference_analysis["has_preference"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = f"Preference/ranking: {reference_analysis['preference_matches'][:2]}"
                logger.info(f"[{thread_id}] TURN: refinement (preference) - {result['reasoning']}")
                return result

            # SIGNAL A3: Reference-based filtering
            if reference_analysis["has_filter_reference"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = f"Reference-based filter: {reference_analysis['filter_matches'][:2]}"
                logger.info(f"[{thread_id}] TURN: refinement (reference) - {result['reasoning']}")
                return result

            # SIGNAL B: Core field replacement
            if state_diff["is_replacement"]:
                if state_diff.get("location_is_work_arrangement"):
                    result["turn_type"] = "refinement"
                    result["preserve_context"] = True
                    result["preserve_shown"] = True
                    result["reasoning"] = "Work-arrangement filter - preserving context"
                    logger.info(f"[{thread_id}] TURN: refinement (work-arrangement) - {result['reasoning']}")
                    return result

                result["turn_type"] = "new_search"
                result["preserve_context"] = False
                result["preserve_shown"] = False
                result["reasoning"] = f"Core field changed: {state_diff['core_changed']}"
                logger.info(f"[{thread_id}] TURN: new_search (replacement) - {result['reasoning']}")
                return result

            # SIGNAL C: Refinement qualifiers
            if reference_analysis["qualifier_matches"]:
                result["turn_type"] = "refinement"
                result["preserve_context"] = True
                result["preserve_shown"] = True
                result["reasoning"] = f"Refinement qualifier: {reference_analysis['qualifier_matches'][:2]}"
                logger.info(f"[{thread_id}] TURN: refinement (qualifier) - {result['reasoning']}")
                return result

            # SIGNAL E: Single-field addition
            added = state_diff["added_fields"]
            changed = state_diff["changed_fields"]
            is_pure_addition = bool(added) and not bool(changed)

            if is_pure_addition and len(added) <= 2:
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

    # PRIORITY 5: Profile Sharing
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

    # PRIORITY 6: get_more_results intent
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
# PUBLIC HELPER FUNCTIONS
# ================================================================================

def should_preserve_context(turn_classification: Dict[str, Any]) -> bool:
    """Check if conversation context should be preserved."""
    return turn_classification.get("preserve_context", False)


def should_preserve_shown_companies(turn_classification: Dict[str, Any]) -> bool:
    """Check if shown companies should be preserved."""
    return turn_classification.get("preserve_shown", False)


def is_refinement(turn_classification: Dict[str, Any]) -> bool:
    """Check if this is a refinement turn."""
    return turn_classification.get("turn_type") == "refinement"


is_refinement_turn = is_refinement


def is_continuation(turn_classification: Dict[str, Any]) -> bool:
    """Check if this is a continuation turn."""
    return turn_classification.get("turn_type") == "continuation"


is_continuation_turn = is_continuation


def is_new_search(turn_classification: Dict[str, Any]) -> bool:
    """Check if this is a new search turn."""
    return turn_classification.get("turn_type") == "new_search"


is_new_search_turn = is_new_search


def is_clarification_answer(turn_classification: Dict[str, Any]) -> bool:
    """Check if this is a clarification answer turn."""
    return turn_classification.get("turn_type") == "clarification_answer"


def is_greeting(turn_classification: Dict[str, Any]) -> bool:
    """Check if this is a greeting turn."""
    return turn_classification.get("turn_type") == "greeting"


def is_profile_share(turn_classification: Dict[str, Any]) -> bool:
    """Check if this is a profile sharing turn."""
    return turn_classification.get("turn_type") == "profile_share"


def get_turn_type(turn_classification: Dict[str, Any]) -> str:
    """Get the turn type string."""
    return turn_classification.get("turn_type", "other")


def get_target_company_id(turn_classification: Dict[str, Any]) -> Optional[str]:
    """Get the target company ID if positional reference was resolved."""
    if turn_classification.get("positional_resolved"):
        return turn_classification.get("target_company_id")
    return None


def get_target_company_name(turn_classification: Dict[str, Any]) -> Optional[str]:
    """Get the target company name if positional reference was resolved."""
    if turn_classification.get("positional_resolved"):
        return turn_classification.get("target_company_name")
    return None


def was_llm_fallback_used(turn_classification: Dict[str, Any]) -> bool:
    """Check if LLM fallback was used for this classification."""
    return turn_classification.get("llm_fallback_used", False)


def was_ambiguous(turn_classification: Dict[str, Any]) -> bool:
    """Check if this turn was detected as ambiguous."""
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
    """Determine if turn classification is ambiguous and needs LLM fallback."""
    message_lower = message.lower().strip()
    word_count = len(message_lower.split())

    if word_count <= 3:
        return False

    if intent not in ("search_companies", "refine_search", "search_recruiters"):
        return False

    if not has_search_context:
        return False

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

    if state_diff.get("is_additive") and state_diff.get("added_fields"):
        return False
    if state_diff.get("is_replacement") and state_diff.get("core_changed"):
        return False

    logger.debug(f"AMBIGUITY DETECTED: intent={intent}, has_context={has_search_context}")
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
    """LLM-based turn classification for truly ambiguous cases."""
    global _telemetry
    start_time = time.time()

    try:
        from core.llm import llm_lite

        current_search = conversation_context.get("current_search", {})
        last_results = conversation_context.get("last_results_summary", "")

        context_summary = []
        if industry := current_search.get("industry"):
            context_summary.append(f"Industry: {industry}")
        if location := current_search.get("location"):
            context_summary.append(f"Location: {location}")
        if company_type := current_search.get("company_type"):
            context_summary.append(f"Company type: {company_type}")

        context_str = ", ".join(context_summary) if context_summary else "None"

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

Respond with ONLY one word: NEW_SEARCH or REFINEMENT"""

        logger.info(f"[{thread_id}] LLM TURN CLASSIFIER: Calling for ambiguous case")

        response = await llm_lite.ainvoke(prompt)
        response_text = response.content.strip().upper()

        if "NEW_SEARCH" in response_text:
            turn_type = "new_search"
            preserve = False
        else:
            turn_type = "refinement"
            preserve = True

        latency_ms = (time.time() - start_time) * 1000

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

        logger.info(f"[{thread_id}] LLM TURN CLASSIFIER: {turn_type} (latency: {latency_ms:.0f}ms)")

        return result

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; LLM fallback is best-effort.
        latency_ms = (time.time() - start_time) * 1000
        logger.warning(f"[{thread_id}] LLM turn classifier failed: {e}. Defaulting to refinement.")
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
    """Async turn classification with LLM fallback for ambiguous cases."""
    global _telemetry

    _telemetry["turn_classifications_total"] += 1

    result = classify_turn_structural(
        message=message,
        intent=intent,
        extracted_fields=extracted_fields,
        conversation_context=conversation_context,
        pending_clarifications=pending_clarifications,
        shown_companies=shown_companies,
        thread_id=thread_id,
    )

    if not USE_TURN_LLM_FALLBACK:
        result["llm_fallback_used"] = False
        return result

    llm_calls_this_turn = conversation_context.get("llm_calls_this_turn", 0)
    if llm_calls_this_turn >= MAX_LLM_CALLS_PER_TURN:
        logger.warning(f"[{thread_id}] LLM budget exceeded. Skipping turn classification fallback.")
        result["llm_fallback_used"] = False
        result["llm_budget_exceeded"] = True
        return result

    state_diff = result.get("signals", {}).get("state_diff", {})
    reference_analysis = result.get("signals", {}).get("reference_analysis", {})

    current_search = conversation_context.get("current_search", {})
    has_search_context = bool(current_search) or bool(shown_companies)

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

    _telemetry["turn_ambiguous_detections"] += 1

    logger.info(f"[{thread_id}] Turn classified as AMBIGUOUS - invoking LLM fallback")

    llm_result = await llm_classify_turn(
        message=message,
        conversation_context=conversation_context,
        extracted_fields=extracted_fields,
        thread_id=thread_id,
    )

    llm_result["signals"] = result.get("signals", {})
    llm_result["ambiguous"] = True

    if result.get("positional_resolved"):
        llm_result["positional_resolved"] = True
        llm_result["target_company_id"] = result.get("target_company_id")
        llm_result["target_company_name"] = result.get("target_company_name")

    logger.info(f"[{thread_id}] LLM FALLBACK RESULT: {llm_result['turn_type']} "
               f"(original: {result['turn_type']})")

    return llm_result


def get_preserve_fields(turn_classification: Dict[str, Any]) -> List[str]:
    """Based on turn classification, determine which fields to preserve from SearchContext."""
    turn_type = turn_classification.get('turn_type')

    if turn_type == 'refinement':
        return ['industry', 'location', 'role']
    elif turn_type == 'continuation':
        return ['industry', 'location', 'role', 'company_type', 'skills', 'remote_friendly']
    else:
        return []


# ============================================
# SERVICE CLASS
# ============================================

class TurnClassificationService:
    """Service for turn classification in multi-turn conversations."""

    def __init__(self):
        self._initialized = True

    async def classify_turn(
        self,
        message: str,
        intent: str,
        extracted_fields: Dict[str, Any],
        conversation_context: Dict[str, Any],
        pending_clarifications: List[Dict],
        shown_companies: List[Dict],
        thread_id: str = "unknown"
    ) -> TurnClassificationResult:
        """Classify the conversation turn using hybrid structural/LLM approach."""
        from datetime import datetime

        logger.info(f"[{thread_id}] TurnClassificationService.classify_turn called")
        start_time = datetime.now()

        try:
            result = await classify_turn_with_fallback(
                message=message,
                intent=intent,
                extracted_fields=extracted_fields,
                conversation_context=conversation_context,
                pending_clarifications=pending_clarifications,
                shown_companies=shown_companies,
                thread_id=thread_id
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            logger.info(f"[{thread_id}] TurnClassificationService: turn_type={result.get('turn_type')}, "
                       f"preserve_context={result.get('preserve_context')}")

            return TurnClassificationResult(
                success=True,
                turn_type=result.get("turn_type", "other"),
                preserve_context=result.get("preserve_context", False),
                preserve_shown=result.get("preserve_shown", False),
                reasoning=result.get("reasoning", ""),
                signals=result.get("signals", {}),
                target_company_id=result.get("target_company_id"),
                target_company_name=result.get("target_company_name"),
                positional_resolved=result.get("positional_resolved", False),
                llm_fallback_used=result.get("llm_fallback_used", False),
                ambiguous=result.get("ambiguous", False),
                processing_time=processing_time
            )

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; structural classifier should degrade on expected runtime/shape errors.
            logger.error(f"[{thread_id}] TurnClassificationService.classify_turn failed: {e}")
            return TurnClassificationResult(
                success=False,
                turn_type="other",
                preserve_context=True,
                preserve_shown=True,
                reasoning=f"Classification failed: {e}",
                error_id=str(e)
            )

    def classify_turn_structural_sync(
        self,
        message: str,
        intent: str,
        extracted_fields: Dict[str, Any],
        conversation_context: Dict[str, Any],
        pending_clarifications: List[Dict],
        shown_companies: List[Dict],
        thread_id: str = "unknown"
    ) -> TurnClassificationResult:
        """Classify turn using ONLY structural signals (no LLM)."""
        from datetime import datetime

        logger.info(f"[{thread_id}] TurnClassificationService.classify_turn_structural called")
        start_time = datetime.now()

        try:
            result = classify_turn_structural(
                message=message,
                intent=intent,
                extracted_fields=extracted_fields,
                conversation_context=conversation_context,
                pending_clarifications=pending_clarifications,
                shown_companies=shown_companies,
                thread_id=thread_id
            )

            processing_time = (datetime.now() - start_time).total_seconds()

            return TurnClassificationResult(
                success=True,
                turn_type=result.get("turn_type", "other"),
                preserve_context=result.get("preserve_context", False),
                preserve_shown=result.get("preserve_shown", False),
                reasoning=result.get("reasoning", ""),
                signals=result.get("signals", {}),
                target_company_id=result.get("target_company_id"),
                target_company_name=result.get("target_company_name"),
                positional_resolved=result.get("positional_resolved", False),
                llm_fallback_used=False,
                ambiguous=False,
                processing_time=processing_time
            )

        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; structural classifier should degrade on expected runtime/shape errors.
            logger.error(f"[{thread_id}] TurnClassificationService.classify_turn_structural failed: {e}")
            return TurnClassificationResult(
                success=False,
                turn_type="other",
                preserve_context=True,
                preserve_shown=True,
                reasoning=f"Structural classification failed: {e}",
                error_id=str(e)
            )

    def compute_state_diff(
        self,
        previous_search: Dict[str, Any],
        extracted_fields: Dict[str, Any],
        thread_id: str = ""
    ) -> Dict[str, Any]:
        """Compute search field differences between previous and current."""
        return compute_search_field_diff(
            previous_search=previous_search,
            extracted_fields=extracted_fields,
            thread_id=thread_id
        )

    def detect_patterns(self, message: str, thread_id: str = "") -> Dict[str, Any]:
        """Detect reference patterns in user message."""
        return detect_reference_patterns(message, thread_id)

    def resolve_positional(
        self,
        message: str,
        shown_companies: List[Dict],
        thread_id: str = ""
    ) -> Optional[Dict[str, Any]]:
        """Resolve positional references like 'the second one'."""
        return resolve_positional_reference(message, shown_companies, thread_id)


# Singleton instance
_turn_classification_service: Optional[TurnClassificationService] = None


def get_turn_classification_service() -> TurnClassificationService:
    """Get or create the singleton TurnClassificationService instance."""
    global _turn_classification_service
    if _turn_classification_service is None:
        _turn_classification_service = TurnClassificationService()
    return _turn_classification_service
