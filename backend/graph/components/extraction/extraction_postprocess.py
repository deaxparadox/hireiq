# backend/graph/nodes/extraction_utils/extraction_postprocess.py
"""
Post-processing module for extraction pipeline.

Handles:
- Cleaning verbose LLM responses (clean_llm_response_value)
- Field mapping to standard names (map_entities_to_standard_fields)
- Post-processing of extraction results (post_process_extraction)
- State updates with turn classification (update_state_with_results)
- Empty message handling (handle_empty_message)
- Logging and metrics (log_extraction_results)
- Pending clarification checking (check_pending_clarifications)
- Industry categorization helper (_categorize_industry)

These functions ensure extraction quality by:
1. Cleaning verbose LLM responses before downstream processing
2. Mapping entity names to database-compatible field names
3. Validating and enhancing extraction results
4. Updating state with proper metadata
"""

import re
import json
import logging
from typing import Dict, Any, List, Tuple

logger = logging.getLogger(__name__)


# ============================================================================
# PHASE 3 HARDENING: CONFIDENCE-WEIGHTED MERGE (V1 fix)
# When pre-detection and LLM disagree, use confidence to decide winner
# ============================================================================

# Fields that support confidence-weighted merge
MERGEABLE_FIELDS = [
    "target_industry", "location", "target_role", "current_role",
    "target_company_type", "work_arrangement", "visa_sponsorship"
]

# Confidence threshold for LLM to override pre-detection
LLM_OVERRIDE_THRESHOLD = 0.8


def merge_extraction_results(
    pre_detected: Dict[str, Any],
    llm_extracted: Dict[str, Any],
    llm_confidence: float,
    message: str,
    thread_id: str = "unknown"
) -> Tuple[Dict[str, Any], List[str]]:
    """
    Merge pre-detection and LLM extraction results with confidence weighting.

    Phase 3 Hardening (V1 fix): Don't blindly trust pre-detection over LLM.

    Rules:
    1. If LLM confidence > 0.8 and disagrees with pre-detection → use LLM
    2. If pre-detection has ontology match and LLM doesn't → use pre-detection
    3. If both have values and disagree → use higher confidence source
    4. If only one has a value → use that value

    Args:
        pre_detected: Fields detected by pattern/acronym matching
        llm_extracted: Fields extracted by LLM
        llm_confidence: Overall LLM extraction confidence (0-1)
        message: Original user message for validation
        thread_id: For logging

    Returns:
        Tuple of (merged_fields, merge_log) where merge_log contains decisions made
    """
    merged = {}
    merge_log = []

    # Start with all LLM fields (they are primary)
    for field, value in llm_extracted.items():
        if value is not None:
            merged[field] = value

    # Now check pre-detected fields for conflicts or additions
    for field, pre_value in pre_detected.items():
        # Skip internal fields
        if field.startswith('_'):
            continue

        if pre_value is None:
            continue

        llm_value = llm_extracted.get(field)

        # Case 1: LLM didn't extract this field - use pre-detection
        if llm_value is None:
            # Guard: for role fields, only accept pre-detection if the raw
            # token that triggered it is a substantive word (>= 3 chars) that
            # actually appears in the message.  This prevents false positives
            # like "me" → "Mechanical Engineer" when the user said "show me more".
            if field in ("target_role", "current_role"):
                raw_token = pre_detected.get(f"_raw_{field}_token", "")
                token_ok = (
                    len(raw_token) >= 3
                    and re.search(
                        r'\b' + re.escape(raw_token.lower()) + r'\b',
                        message.lower(),
                    )
                )
                if not token_ok:
                    merge_log.append(
                        f"{field}: SKIPPED pre-detection '{pre_value}' "
                        f"(raw token '{raw_token}' not a word-boundary match in message)"
                    )
                    continue

            merged[field] = pre_value
            merge_log.append(f"{field}: used pre-detection '{pre_value}' (LLM had no value)")
            continue

        # Case 2: Both have same value - no conflict
        if _values_match(pre_value, llm_value):
            continue

        # Case 3: Conflict - need to resolve
        if field in MERGEABLE_FIELDS:
            winner, reason = _resolve_conflict(
                field=field,
                pre_value=pre_value,
                llm_value=llm_value,
                llm_confidence=llm_confidence,
                message=message
            )
            merged[field] = winner
            merge_log.append(f"{field}: {reason}")
            logger.info(f"[{thread_id}] MERGE CONFLICT: {field} - pre='{pre_value}' vs llm='{llm_value}' → {reason}")
        else:
            # For non-mergeable fields, LLM wins
            merge_log.append(f"{field}: LLM value '{llm_value}' (non-mergeable field)")

    return merged, merge_log


def _values_match(val1: Any, val2: Any) -> bool:
    """Check if two values are effectively the same."""
    if val1 is None or val2 is None:
        return val1 == val2

    # String comparison (case-insensitive)
    str1 = str(val1).lower().strip()
    str2 = str(val2).lower().strip()

    # Direct match
    if str1 == str2:
        return True

    # One contains the other (e.g., "AI" vs "Artificial Intelligence")
    if str1 in str2 or str2 in str1:
        return True

    return False


def _resolve_conflict(
    field: str,
    pre_value: Any,
    llm_value: Any,
    llm_confidence: float,
    message: str
) -> Tuple[Any, str]:
    """
    Resolve conflict between pre-detection and LLM values.

    Returns (winner_value, reason_string)
    """
    message_lower = message.lower()
    pre_str = str(pre_value).lower()
    llm_str = str(llm_value).lower()

    # Rule 0: Ontology validation gate — an unmappable LLM value is useless
    # downstream (cats=0 → Path A returns nothing). If pre-detection resolved
    # in the ontology but LLM's value doesn't, pre-detection wins regardless
    # of LLM confidence.
    if field in ("target_industry", "target_role", "current_role"):
        try:
            from core.ontology_cache import get_ontology_cache
            ontology = get_ontology_cache()
            _ont_type = {"target_industry": "industry", "target_role": "profession", "current_role": "profession"}.get(field)
            if _ont_type:
                pre_canonical = ontology.lookup_term(pre_value, _ont_type)
                llm_canonical = ontology.lookup_term(llm_value, _ont_type)
                if pre_canonical and not llm_canonical:
                    return pre_value, f"pre-detection '{pre_value}' (LLM value '{llm_value}' failed ontology resolution)"
        except (ImportError, RuntimeError):
            pass

    # Rule 1: High-confidence LLM overrides pre-detection
    if llm_confidence >= LLM_OVERRIDE_THRESHOLD:
        return llm_value, f"LLM override '{llm_value}' (confidence {llm_confidence:.2f} >= {LLM_OVERRIDE_THRESHOLD})"

    # Rule 2: Check which value appears in message
    pre_in_message = pre_str in message_lower or any(
        word in message_lower for word in pre_str.split() if len(word) > 2
    )
    llm_in_message = llm_str in message_lower or any(
        word in message_lower for word in llm_str.split() if len(word) > 2
    )

    if pre_in_message and not llm_in_message:
        return pre_value, f"pre-detection '{pre_value}' (found in message, LLM value not found)"

    if llm_in_message and not pre_in_message:
        return llm_value, f"LLM '{llm_value}' (found in message, pre-detection not found)"

    # Rule 3: Both in message or neither - check ontology
    try:
        from core.ontology_cache import get_ontology_cache
        ontology = get_ontology_cache()

        # Map field to ontology type
        ontology_type_map = {
            "target_industry": "industry",
            "location": "location",
            "target_role": "profession",
            "current_role": "profession",
        }
        ontology_type = ontology_type_map.get(field)

        if ontology_type:
            pre_canonical = ontology.lookup_term(pre_value, ontology_type)
            llm_canonical = ontology.lookup_term(llm_value, ontology_type)

            # Prefer value that has ontology match
            if pre_canonical and not llm_canonical:
                return pre_value, f"pre-detection '{pre_value}' (has ontology match)"
            if llm_canonical and not pre_canonical:
                return llm_value, f"LLM '{llm_value}' (has ontology match)"

    except (ImportError, RuntimeError):
        pass

    # Rule 4: Default - prefer pre-detection (more specific pattern matching)
    return pre_value, f"pre-detection '{pre_value}' (default - pattern match more reliable)"

# Import ConversationState type for type hints
from graph.state import ConversationState
# Import centralized sanitization
from graph.components.extraction.sanitize import sanitize_extraction

# Confidence thresholds for classification
CONFIDENCE_THRESHOLDS = {
    "high": 0.85,
    "medium": 0.65,
    "low": 0.45
}


# ============================================================================
# EXPLICIT FIELDS DETECTION
# Determines which extracted fields were explicitly mentioned in user message
# vs inferred by the LLM (e.g., profession -> industry inference)
# ============================================================================

# Synonyms for field detection (lowercase)
FIELD_SYNONYMS = {
    "target_industry": {
        # Tech industries
        "ai": ["ai", "artificial intelligence", "machine learning", "ml", "deep learning"],
        "fintech": ["fintech", "financial technology", "finance tech"],
        "healthtech": ["healthtech", "health tech", "healthcare technology", "medtech"],
        "edtech": ["edtech", "education technology", "ed-tech"],
        "biotech": ["biotech", "biotechnology", "bio tech"],
        "cleantech": ["cleantech", "clean tech", "greentech", "green tech"],
        # Standard industries
        "automotive": ["automotive", "automobile", "car", "vehicle"],
        "aerospace": ["aerospace", "aviation", "space"],
        "robotics": ["robotics", "robot", "automation"],
        "semiconductor": ["semiconductor", "chip", "silicon"],
        "cybersecurity": ["cybersecurity", "cyber security", "infosec", "security"],
        "blockchain": ["blockchain", "crypto", "web3", "defi"],
        # Generic patterns
        "_generic_": ["companies", "industry", "sector", "startups", "firms"],
    },
    "location": {
        # No synonyms needed - location terms are usually explicit
    },
    "target_role": {
        # No synonyms needed - role terms are usually explicit
    },
}

# Fields that are typically inferred (not explicit)
TYPICALLY_INFERRED_FIELDS = {
    # When user says "I'm an architect", industry="Architecture" is inferred
    "target_industry": {
        "profession_patterns": [
            r"i am an?\s+(\w+)",
            r"i'm an?\s+(\w+)",
            r"working as an?\s+(\w+)",
        ]
    }
}


def detect_explicit_fields(
    extracted_fields: Dict[str, Any],
    message: str,
    thread_id: str = "unknown"
) -> Dict[str, bool]:
    """
    Detect which extracted fields were EXPLICITLY mentioned in the user message.

    A field is explicit if:
    - The extracted value (or a known synonym) appears in the message
    - OR a clear indicator phrase points to that field

    A field is NOT explicit (inferred) if:
    - The LLM inferred it from context (e.g., profession → industry)
    - The value doesn't appear in the message

    Args:
        extracted_fields: Fields extracted by the LLM
        message: Original user message
        thread_id: For logging

    Returns:
        Dict mapping field names to bool (True = explicit, False = inferred)

    Example:
        message: "AI companies in London"
        extracted_fields: {"target_industry": "artificial_intelligence", "location": "london"}
        returns: {"target_industry": True, "location": True}

        message: "I'm an architect looking for opportunities"
        extracted_fields: {"current_role": "Architect", "target_industry": "Architecture"}
        returns: {"current_role": True, "target_industry": False}  # industry was inferred
    """
    if not extracted_fields:
        return {}

    message_lower = message.lower()
    explicit_fields = {}

    # Fields to check for explicitness
    FIELDS_TO_CHECK = [
        "target_industry", "location", "target_role", "current_role",
        "target_company_type", "skills", "visa_sponsorship", "work_arrangement",
        "career_level", "languages", "salary", "company_type", "size", "stage"
    ]

    for field in FIELDS_TO_CHECK:
        if field not in extracted_fields:
            continue

        value = extracted_fields[field]
        if value is None:
            continue

        # Convert value to string for matching
        if isinstance(value, list):
            values_to_check = [str(v).lower() for v in value]
        else:
            values_to_check = [str(value).lower()]

        is_explicit = False

        # Check if any extracted value appears in message
        for val in values_to_check:
            if val in message_lower:
                is_explicit = True
                break

        # Check synonyms if not found directly
        if not is_explicit and field in FIELD_SYNONYMS:
            synonyms_dict = FIELD_SYNONYMS[field]
            for key, synonyms in synonyms_dict.items():
                if key == "_generic_":
                    continue  # Skip generic patterns
                for synonym in synonyms:
                    if synonym in message_lower:
                        is_explicit = True
                        break
                if is_explicit:
                    break

        # Special handling for target_industry inference from profession
        if field == "target_industry" and not is_explicit:
            # Check if this was inferred from a profession mention
            for pattern in TYPICALLY_INFERRED_FIELDS.get("target_industry", {}).get("profession_patterns", []):
                import re
                if re.search(pattern, message_lower):
                    # User mentioned profession, industry was likely inferred
                    is_explicit = False
                    break

        # Special handling for location - check for common location patterns
        if field == "location":
            # Location is explicit if any location term appears
            location_patterns = [
                r"in\s+(\w+)",
                r"at\s+(\w+)",
                r"based in\s+(\w+)",
                r"located in\s+(\w+)",
            ]
            for val in values_to_check:
                if val in message_lower:
                    is_explicit = True
                    break

        explicit_fields[field] = is_explicit

    logger.info(f"[{thread_id}] Explicit fields detection: {explicit_fields}")
    return explicit_fields


def clean_llm_response_value(value: Any, field_name: str) -> Any:
    """
    ENHANCED: More aggressive cleaning of verbose LLM responses
    This ensures only clean data is passed to profile management
    """

    # If it's already a clean list, clean each item
    if isinstance(value, list):
        clean_items = []
        for item in value:
            if item:
                clean_item = str(item).strip()
                # Remove verbose patterns
                if '**Normalized Value:**' in clean_item or '**' in clean_item:
                    # Try to extract value between quotes
                    quotes_match = re.search(r'"([^"]+)"', clean_item)
                    if quotes_match:
                        clean_item = quotes_match.group(1)
                    else:
                        # Remove all markdown and verbose text
                        clean_item = re.sub(r'\*\*[^*]+\*\*', '', clean_item)
                        clean_item = re.sub(r'Normalized Value:', '', clean_item)
                        clean_item = clean_item.replace('**', '').replace('*', '').strip()

                # Additional cleaning
                clean_item = clean_item.strip('"\'').strip()

                # Skip items that are just verbose markers
                if clean_item and clean_item.lower() not in ['normalized value', 'parse the input', 'to normalize']:
                    clean_items.append(clean_item)

        return clean_items if clean_items else []

    # If it's a string, check if it needs cleaning
    if isinstance(value, str):
        # Debug log to see what we're cleaning
        logger.debug(f"Cleaning {field_name}: {value[:100]}...")

        # First handle verbose patterns
        if '**Normalized Value:**' in value:
            # Try to extract value between quotes
            quotes_match = re.search(r'"([^"]+)"', value)
            if quotes_match:
                return quotes_match.group(1).strip()

            # Otherwise extract after the marker
            parts = value.split('**Normalized Value:**')
            if len(parts) > 1:
                clean_value = parts[1].strip()
                # Remove quotes and markdown
                clean_value = clean_value.strip('"\'').replace('**', '').strip()
                if clean_value:
                    return clean_value

        # Check for other verbose indicators
        verbose_indicators = [
            'To normalize', 'Parse the input', 'we\'ll follow',
            '**Parse', '1.', '2.', '3.', 'Normalized Value',
            'Convert the string', 'Clean individual', 'Sort the',
            'Format the output', 'Arrange them', 'Ensure consistent'
        ]

        has_verbose = any(indicator in value for indicator in verbose_indicators)

        if has_verbose:
            logger.info(f"Detected verbose response for {field_name}, extracting clean value")

            # For skills/languages/certifications - extract the actual values
            if field_name in ['skills', 'languages', 'certifications', 'portfolio_links']:
                # First, try to extract JSON array if present
                json_matches = re.findall(r'\[[\s\S]*?\]', value)
                for match in json_matches:
                    try:
                        parsed = json.loads(match)
                        if isinstance(parsed, list) and len(parsed) > 0:
                            # Clean each item
                            clean_items = []
                            for item in parsed:
                                clean_item = str(item).replace('**', '').strip()
                                if clean_item:
                                    clean_items.append(clean_item)
                            if clean_items:
                                logger.info(f"Extracted JSON array for {field_name}: {clean_items}")
                                return clean_items
                    except (json.JSONDecodeError, TypeError, ValueError):
                        # TD1-2: Only ignore expected JSON parse/shape failures.
                        continue

                # If no JSON found, extract comma-separated values before verbose text
                clean_match = re.match(r'^([^*\n]+?)(?:\s*\*\*|\s*To\s+|\s*Parse\s+|\s*1\.|\s*we\'ll|\n|$)', value)
                if clean_match:
                    values_str = clean_match.group(1).strip()
                    # Remove trailing punctuation
                    values_str = re.sub(r'[,.\s]+$', '', values_str)

                    # Split by comma and clean each item
                    values = [v.strip().strip('"\'') for v in values_str.split(',') if v.strip()]
                    if values:
                        logger.info(f"Extracted comma-separated values for {field_name}: {values}")
                        return values

            # For non-array fields, extract the clean value before verbose text
            else:
                # Try to get text before any verbose marker
                for indicator in verbose_indicators:
                    idx = value.find(indicator)
                    if idx > 0:
                        clean_value = value[:idx].strip()
                        # Remove trailing punctuation and markdown
                        clean_value = re.sub(r'[,.\s*]+$', '', clean_value)
                        if clean_value:
                            logger.info(f"Extracted clean value for {field_name}: {clean_value}")
                            return clean_value

        # Final cleanup for any remaining markdown
        value = value.replace('**', '').replace('*', '').strip()

        # If no verbose text detected or cleaning failed, return trimmed value
        return value.strip()

    # For other types, return as-is
    return value


def map_entities_to_standard_fields(entities: Dict, intent: str) -> Dict:
    """
    HYBRID SOLUTION: Smart mappings - keep only necessary ones, remove pointless 1:1 mappings

    Why mappings exist:
    1. Natural language shortcuts: "industry" → "target_industry"
    2. Context disambiguation: "role" → current_role vs target_role based on intent
    3. Company field clarification: "company" → target_company (most common case)

    REMOVED: Pointless 1:1 mappings like "current_role": "current_role"
    FIXED: Renamed "specific_company" field to "company"
    """

    mapped = {}

    # HYBRID: Only necessary mappings - removed pointless 1:1 mappings
    field_mappings = {
        # Natural language shortcuts → Database fields
        "industry": "target_industry",                    # "tech industry" → target_industry
        "company_type": "target_company_type",           # "startup" → target_company_type
        "experience": "years_experience",                # "5 years experience" → years_experience
        "work_preference": "work_preferences",           # "remote work" → work_preferences
        "remote_preference": "work_preferences",         # "remote preference" → work_preferences

        # Company field disambiguation - context dependent
        "company_name": "company",                        # "I want to work at Google" → company (target)
        "target_company_name": "company",                 # "Tell me about X" → company (exploration context)
        "target_company": "company",                       # Normalize target_company to company field

        # Context-dependent mappings
        "role": "current_role" if intent == "share_info" else "target_role",
        "job_title": "current_role" if intent == "share_info" else "target_role",

        # Target role no longer maps to career_goal - direct mapping now
        "career_goal": "target_role",  # M0 TD1-1: LLM legacy key → canonical
    }

    # REMOVED: All pointless 1:1 mappings like "current_role": "current_role"
    # String fields set is now imported from extraction.sanitize module (STRING_FIELDS)

    for entity_key, entity_value in entities.items():
        # Use mapping if available, otherwise keep original key (for exact DB matches)
        mapped_key = field_mappings.get(entity_key, entity_key)
        # The value is already cleaned by clean_llm_response_value
        mapped[mapped_key] = entity_value

    # Use centralized sanitization for list-to-string conversion
    # This handles LLM returning lists where strings are expected (e.g., target_role: ['Engineer', 'Manager'])
    return sanitize_extraction(mapped)


def _categorize_industry(industry: str) -> str:
    """Simple industry categorization for enhanced context (PRESERVED)"""
    industry_lower = industry.lower()

    tech_keywords = ["tech", "software", "ai", "ml", "data", "cyber", "digital"]
    if any(keyword in industry_lower for keyword in tech_keywords):
        return "technology"

    healthcare_keywords = ["health", "medical", "biotech", "pharma"]
    if any(keyword in industry_lower for keyword in healthcare_keywords):
        return "healthcare"

    finance_keywords = ["finance", "fintech", "banking", "investment"]
    if any(keyword in industry_lower for keyword in finance_keywords):
        return "finance"

    return "other"


def post_process_extraction(results: Dict, message: str, context: Dict, thread_id: str) -> Dict:
    """Post-process extraction results for validation and enhancement (PRESERVED + ENHANCED)"""

    logger.debug(f"[{thread_id}] Post-processing extraction results")

    # Validate confidence levels (PRESERVED)
    confidence = results["confidence"]
    intent = results["intent"]
    entities = results.get("extracted_fields", {})

    # STRUCTURAL FIX: Intent correction based on extracted entities
    # If LLM extracted search criteria (industry AND/OR location) but classified as share_info,
    # correct the intent to search_companies
    if intent == "share_info":
        has_industry = bool(entities.get("target_industry"))
        has_location = bool(entities.get("location"))
        has_company_type = bool(entities.get("target_company_type"))

        # Check if message pattern suggests search (e.g., "[industry] in [location]")
        message_lower = message.lower()
        has_location_pattern = " in " in message_lower or " at " in message_lower

        # If we have both industry and location, or industry with "in [place]" pattern, it's a search
        if has_industry and (has_location or has_location_pattern):
            logger.info(f"[{thread_id}] 🔄 INTENT CORRECTION: share_info → search_companies (has industry + location criteria)")
            results["intent"] = "search_companies"
            results["confidence"] = max(confidence, 0.85)  # Boost confidence for corrected intent
            results["intent_corrected"] = True
            results["correction_reason"] = "extracted_search_criteria_with_location"
            intent = "search_companies"  # Update local variable for downstream logic

        # If we have industry and company_type, likely a search
        elif has_industry and has_company_type:
            logger.info(f"[{thread_id}] 🔄 INTENT CORRECTION: share_info → search_companies (has industry + company_type criteria)")
            results["intent"] = "search_companies"
            results["confidence"] = max(confidence, 0.80)
            results["intent_corrected"] = True
            results["correction_reason"] = "extracted_search_criteria_with_company_type"
            intent = "search_companies"

    # Adjust confidence based on context (PRESERVED)
    if intent == "get_more_results" and not (context.get("current_search") or context.get("search_history")):
        logger.warning(f"[{thread_id}] Intent 'get_more_results' but no previous search context")
        results["confidence"] *= 0.7  # Reduce confidence
        results["validation_errors"].append("No previous search context for continuation")

    # Validate entity consistency (ENHANCED)
    entities = results["extracted_fields"]

    # Check for conflicting information (PRESERVED)
    _target = entities.get("target_role") or entities.get("career_goal")
    if "current_role" in entities and _target:
        if entities["current_role"] == _target:
            logger.info(f"[{thread_id}] Same role for current and target - likely sharing current role")

    # NEW: Additional validation for expanded fields
    if "years_experience" in entities:
        try:
            years = int(entities["years_experience"])
            if years < 0 or years > 50:
                logger.warning(f"[{thread_id}] Unusual years of experience: {years}")
                results["validation_errors"].append(f"Unusual years of experience: {years}")
        except (ValueError, TypeError):
            logger.warning(f"[{thread_id}] Invalid years_experience format: {entities['years_experience']}")
            results["validation_errors"].append("Invalid years_experience format")

    # Enhance with derived information (ENHANCED)
    if "target_industry" in entities:
        industry = entities["target_industry"]
        results["derived_info"] = {"industry_category": _categorize_industry(industry)}

    # Classification based on confidence (PRESERVED)
    if confidence >= CONFIDENCE_THRESHOLDS["high"]:
        results["confidence_level"] = "high"
    elif confidence >= CONFIDENCE_THRESHOLDS["medium"]:
        results["confidence_level"] = "medium"
    elif confidence >= CONFIDENCE_THRESHOLDS["low"]:
        results["confidence_level"] = "low"
    else:
        results["confidence_level"] = "very_low"

    logger.info(f"[{thread_id}] Post-processing complete - Confidence level: {results['confidence_level']}, Extracted fields: {len(entities)}")

    return results


async def update_state_with_results(
    state: ConversationState,
    results: Dict,
    thread_id: str,
    message: str = "",
    conversation_context: Dict = None
):
    """Update state with comprehensive extraction results (ENHANCED with turn classification)

    NOTE: Made async to support LLM fallback in turn classification for ambiguous cases.
    """

    state["extracted_fields"] = results["extracted_fields"]
    state["extraction_metadata"] = {
        "success": results["success"],
        "intent": results["intent"],
        "confidence": results["confidence"],
        "confidence_level": results.get("confidence_level", "unknown"),
        "reasoning": results.get("reasoning", ""),
        "gemini_calls": results["gemini_calls"],
        "processing_time": results.get("processing_time", 0.0),
        "fallback_used": results.get("fallback_used", False),
        "validation_errors": results["validation_errors"],
        "context_used": results.get("context_used", []),
        "ambiguities": results.get("ambiguities", []),
        "constraint_modifiers": results.get("constraint_modifiers", {}),  # P0: must vs prefer
        "explicit_fields": results.get("explicit_fields", {}),  # NEW: Which fields were explicitly mentioned
    }

    # Add derived information if available (PRESERVED)
    if "derived_info" in results:
        state["extraction_metadata"]["derived_info"] = results["derived_info"]

    # Track any errors (PRESERVED)
    if results.get("primary_error_id"):
        state["extraction_metadata"]["primary_error_id"] = results["primary_error_id"]

    # PHASE 2: Add turn classification for ChatGPT-style multi-turn handling
    # This helps downstream nodes understand how to handle context
    # REFACTORED: Now uses centralized turn_utils with HYBRID architecture:
    #   1. State diff (primary, deterministic)
    #   2. Pattern matching (secondary, fast)
    #   3. LLM fallback (tertiary, only for ambiguous cases ~5%)
    if message and conversation_context is not None:
        from graph.components.turn_utils import classify_turn_with_fallback

        pending_clarifications = state.get("pending_clarifications", [])
        # Use top-level `shown_companies` if present; keep context-based fallback for older states.
        shown_companies = state.get("shown_companies") or conversation_context.get("shown_companies", [])
        # Merge in canonical conversation_context from state so `current_search` isn't lost across turns.
        merged_context = {**(state.get("conversation_context") or {}), **(conversation_context or {})}

        # Use async version with LLM fallback for ambiguous cases
        turn_classification = await classify_turn_with_fallback(
            message=message,
            intent=results["intent"],
            extracted_fields=results["extracted_fields"],
            conversation_context=merged_context,
            pending_clarifications=pending_clarifications,
            shown_companies=shown_companies,
            thread_id=thread_id
        )
        state["extraction_metadata"]["turn_classification"] = turn_classification

        # Enhanced logging with LLM fallback status
        llm_used = turn_classification.get("llm_fallback_used", False)
        llm_status = " [LLM FALLBACK]" if llm_used else ""
        logger.info(
            f"📊 TURN CLASSIFICATION [{thread_id}]: {turn_classification['turn_type']} "
            f"- preserve_context={turn_classification['preserve_context']}{llm_status}"
        )


def handle_empty_message(state: ConversationState, results: Dict):
    """Handle empty or invalid message input (PRESERVED)"""
    results.update({
        "success": False,
        "intent": "empty_message",
        "confidence": 0.0,
        "extracted_fields": {},
        "validation_errors": ["Empty or too short message"]
    })

    state["extracted_fields"] = {}
    state["extraction_metadata"] = {
        "success": False,
        "intent": "empty_message",
        "confidence": 0.0,
        "error": "Empty message",
        "validation_errors": results["validation_errors"]
    }


def log_extraction_results(results: Dict, thread_id: str):
    """Comprehensive logging of extraction results (ENHANCED)"""

    logger.info(f"\n{'='*60}")
    logger.info(f"EXTRACTION RESULTS SUMMARY - 27-FIELD CAPABILITY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Success: {results['success']}")
    logger.info(f"Intent: {results['intent']}")
    logger.info(f"Confidence: {results['confidence']:.3f} ({results.get('confidence_level', 'unknown')})")
    logger.info(f"Processing Time: {results.get('processing_time', 0.0):.3f}s")
    logger.info(f"Gemini Calls: {results['gemini_calls']}")
    logger.info(f"Fallback Used: {results.get('fallback_used', False)}")

    if results["extracted_fields"]:
        logger.info(f"Extracted Fields ({len(results['extracted_fields'])} total):")
        for field, value in results['extracted_fields'].items():
            if isinstance(value, list):
                logger.info(f"  - {field}: {value} ({len(value)} items)")
            else:
                value_preview = str(value)[:50] + "..." if len(str(value)) > 50 else str(value)
                logger.info(f"  - {field}: {value_preview}")

    if results["validation_errors"]:
        logger.warning(f"Validation Errors: {results['validation_errors']}")

    if results.get("ambiguities"):
        logger.warning(f"Ambiguities: {results['ambiguities']}")

    logger.info(f"{'='*60}\n")


def check_pending_clarifications(state: ConversationState):
    """
    Check if current message answers pending clarifications (ENHANCED for Phase 3)

    Enables ChatGPT-style clarification answer detection:
    - Checks for open clarification questions
    - ENHANCED: Binds short answers directly to asked_field in extracted_fields
    - Marks as answered if message seems to answer the question
    - Auto-abandons old questions after 3 turns

    Reference: IMPLEMENTATION_PLAN.md Target 3
    """
    pending = state.get("pending_clarifications", [])
    if not pending:
        return

    current_msg = state.get("current_message", "").strip()
    current_msg_lower = current_msg.lower()
    turn = state.get("turn_count", 0)
    thread_id = state.get("thread_id", "unknown")
    word_count = len(current_msg.split())

    # Get extracted_fields to potentially bind answers to
    extracted_fields = state.get("extracted_fields", {})

    for clarif in pending:
        if clarif["status"] == "open":
            asked_field = clarif["asked_field"]
            asked_turn = clarif["asked_at_turn"]

            # PHASE 3 ENHANCEMENT: More flexible short-answer detection
            # Accept answers within 2 turns (not just immediate) and up to 10 words
            is_recent_response = (turn <= asked_turn + 2)
            is_short_message = word_count <= 10

            if is_recent_response and is_short_message:
                clarif["status"] = "answered"
                clarif["answer"] = current_msg  # Store the answer

                # PHASE 3: Directly bind the answer to extracted_fields
                # This ensures the clarification answer is used even if LLM doesn't extract it
                if asked_field and asked_field not in extracted_fields:
                    extracted_fields[asked_field] = current_msg
                    logger.info(
                        f"🔗 CLARIFICATION BINDING [{thread_id}]: Bound '{current_msg}' to field '{asked_field}'"
                    )

                logger.info(
                    f"[{thread_id}] Clarification {clarif['question_id']} answered "
                    f"with: '{current_msg}' (bound to {asked_field})"
                )

            # Abandon old questions (user moved on)
            elif turn - asked_turn > 3:
                clarif["status"] = "abandoned"
                logger.info(
                    f"[{thread_id}] Abandoned clarification {clarif['question_id']} "
                    f"(asked at turn {asked_turn}, now turn {turn})"
                )

    # Update state with potentially modified extracted_fields
    state["extracted_fields"] = extracted_fields
    state["pending_clarifications"] = pending


# Aliases for backward compatibility with underscore-prefixed names
_map_entities_to_standard_fields = map_entities_to_standard_fields
_post_process_extraction = post_process_extraction
_update_state_with_results = update_state_with_results
_handle_empty_message = handle_empty_message
_log_extraction_results = log_extraction_results
_check_pending_clarifications = check_pending_clarifications


__all__ = [
    # Public API (new names without underscore prefix)
    'clean_llm_response_value',
    'map_entities_to_standard_fields',
    'post_process_extraction',
    'update_state_with_results',
    'handle_empty_message',
    'log_extraction_results',
    'check_pending_clarifications',
    'detect_explicit_fields',  # NEW: Explicit field detection for constraint strength
    'CONFIDENCE_THRESHOLDS',
    # Phase 3 Hardening: Confidence-weighted merge
    'merge_extraction_results',
    'MERGEABLE_FIELDS',
    'LLM_OVERRIDE_THRESHOLD',
    # Private API (backward compatibility with underscore prefix)
    '_map_entities_to_standard_fields',
    '_post_process_extraction',
    '_update_state_with_results',
    '_handle_empty_message',
    '_log_extraction_results',
    '_check_pending_clarifications',
]
