# backend/graph/nodes/extraction_utils/extraction_llm.py
"""
LLM interaction module for extraction pipeline.

Handles:
- Pattern-based intent detection (detect_intent_patterns)
- LLM confidence calibration (calibrate_llm_confidence)
- Fallback extraction when primary method fails
- JSON parsing and repair for LLM responses
- Context-aware intent detection
- Semantic refinement checking

These functions manage LLM interactions by:
1. Providing pattern-based fallback for robust intent detection
2. Calibrating confidence scores between pattern and LLM methods
3. Parsing and validating JSON responses from LLM
4. Handling JSON repair when responses are malformed
"""

import re
import json
import logging
from typing import Dict, Any, List
import httpx

logger = logging.getLogger(__name__)

# Try to import jsonschema for validation
try:
    import jsonschema
    from jsonschema import validate, ValidationError
    JSONSCHEMA_AVAILABLE = True
except ImportError:
    JSONSCHEMA_AVAILABLE = False
    logger.warning("jsonschema not available for extraction_llm module")


# ============================================
# INTENT TAXONOMY
# Comprehensive Intent Classification System
# ============================================
INTENT_TAXONOMY = {
    # Core Action Intents
    "search_companies": {
        "category": "action",
        "description": "Finding companies or job opportunities",
        "patterns": ["looking for", "find", "search", "companies", "startups", "jobs", "opportunities", "work at"],
        "entity_requirements": ["target_industry", "location", "company_type"],
        "confidence_factors": ["explicit_search_terms", "job_criteria", "company_preferences"]
    },
    "get_more_results": {
        "category": "expansion",
        "description": "Requesting additional or refined results",
        "patterns": ["show me more", "more companies", "more options", "additional companies", "other companies", "different companies"],
        "weak_patterns": ["more", "additional", "other", "different"],
        "context_requirements": ["previous_search_results"],
        "negative_patterns": ["portfolio", "profile", "generate", "create", "complete"],
        "confidence_factors": ["expansion_language", "context_availability"]
    },
    "generate_portfolio": {
        "category": "creation",
        "description": "Creating professional portfolios or documents",
        "patterns": ["portfolio", "cv", "resume", "interview prep"],
        "strong_patterns": ["generate portfolio", "create portfolio", "portfolio versions", "generate cv", "create resume"],
        "creation_patterns": ["generate", "create", "build", "make", "prepare"],
        "entity_requirements": ["target_role", "experience_level"],
        "confidence_factors": ["creation_language", "document_type_mention"]
    },

    # Information Intents
    "share_info": {
        "category": "information",
        "description": "Sharing personal or professional information",
        "patterns": ["i am", "my background", "i have", "my experience", "i graduated", "i work", "my skills"],
        "entity_requirements": ["personal_details", "professional_info"],
        "confidence_factors": ["personal_pronouns", "factual_statements", "experience_details"]
    },
    "ask_clarification": {
        "category": "inquiry",
        "description": "Seeking clarification or asking questions",
        "patterns": ["what", "how", "why", "explain", "difference", "mean", "can you tell", "help me understand"],
        "confidence_factors": ["question_markers", "clarification_language"]
    },
    "view_profile": {
        "category": "review",
        "description": "Checking profile status or information",
        "patterns": ["my profile", "what do you have", "my information", "what's missing"],
        "strong_patterns": ["show me my profile", "profile complete", "how complete is my profile"],
        "profile_indicators": ["profile", "information you have", "missing from"],
        "confidence_factors": ["profile_reference", "status_inquiry"]
    },

    # Conversational Intents
    "greeting": {
        "category": "social",
        "description": "Starting conversation or greetings",
        "patterns": ["hi", "hello", "hey", "good morning", "good afternoon", "greetings"],
        "position_sensitive": True,
        "confidence_factors": ["greeting_position", "conversation_start"]
    },
    "general_help": {
        "category": "assistance",
        "description": "Requesting general help or guidance",
        "patterns": ["help me", "not sure", "guidance", "advice", "stuck", "don't know", "confused"],
        "confidence_factors": ["help_language", "uncertainty_expressions"]
    },
    "update_preferences": {
        "category": "modification",
        "description": "Modifying preferences or changing criteria",
        "patterns": ["actually", "thinking about it", "forget what i said", "change my mind", "instead", "rather", "on second thought"],
        "strong_patterns": ["actually thinking about it", "forget what i said", "on second thought"],
        "revision_indicators": ["forget", "change", "instead", "rather"],
        "confidence_factors": ["revision_language", "preference_changes"]
    }
}

# JSON Schema for extraction validation
EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {
            "type": "string",
            "enum": list(INTENT_TAXONOMY.keys()) + ["mixed_intent", "unclear"]
        },
        "confidence": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0
        },
        "entities": {
            "type": "object",
            "properties": {
                "target_industry": {"type": ["string", "null"]},
                "location": {"type": ["string", "null"]},
                "target_company_type": {"type": ["string", "null"]},
                "company_size": {"type": ["string", "null"]},
                "work_arrangement": {"type": ["string", "null"]},
                "company": {"type": ["string", "null"]},
                "current_role": {"type": ["string", "null"]},
                "target_role": {"type": ["string", "null"]},
                "years_experience": {"type": ["string", "null"]},
                "skills": {"type": ["array", "null"], "items": {"type": "string"}},
                "education": {"type": ["string", "null"]},
                "current_company": {"type": ["string", "null"]},
                "languages": {"type": ["array", "null"], "items": {"type": "string"}},
                "certifications": {"type": ["array", "null"], "items": {"type": "string"}},
                "portfolio_type": {"type": ["string", "null"]},
                "document_purpose": {"type": ["string", "null"]},
                "clarification_topic": {"type": ["string", "null"]},
                "preference_changes": {"type": ["object", "null"]},
                "help_area": {"type": ["string", "null"]},
                "ambiguities": {"type": ["array", "null"], "items": {"type": "object"}},
                "confidence_factors": {"type": ["object", "null"]},
                "mixed_intents": {"type": ["array", "null"], "items": {"type": "string"}},
                "visa_sponsorship": {"type": ["string", "null"]},
                "working_language": {"type": ["string", "null"]},
                "work_env_type": {"type": ["string", "null"]},
                "min_salary": {"type": ["number", "null"]},
                "culture_priority": {"type": ["string", "null"]},
                "diversity_priority": {"type": ["string", "null"]},
                "work_life_priority": {"type": ["string", "null"]}
            },
            "additionalProperties": False
        },
        # P0: Constraint modifiers for must vs prefer classification
        "constraint_modifiers": {
            "type": "object",
            "description": "Strictness level for each constraint: 'must' (hard filter) or 'prefer' (ranking boost)",
            "properties": {
                "location": {"type": "string", "enum": ["must", "prefer"]},
                "target_role": {"type": "string", "enum": ["must", "prefer"]},
                "career_level": {"type": "string", "enum": ["must", "prefer"]},
                "working_language": {"type": "string", "enum": ["must", "prefer"]},
                "skills": {"type": "string", "enum": ["must", "prefer"]},
                "work_arrangement": {"type": "string", "enum": ["must", "prefer"]},
                "target_company_type": {"type": "string", "enum": ["must", "prefer"]}
            },
            "additionalProperties": False
        }
    },
    "required": ["intent", "confidence", "entities"],
    "additionalProperties": False
}

# P0: Patterns for detecting must vs prefer strictness
MUST_PATTERNS = [
    r'\b(only|exclusively|must|require|need|strictly|mandatory)\b',
    r'\b(in|at|based in|located in)\s+\w+',  # "in Boston" implies must
    r'\bno\s+remote\b',
    r'\bonsite\s+only\b',
    r'\bremote\s+only\b',
]

PREFER_PATTERNS = [
    r'\b(prefer|preferably|ideally|if possible|would be nice|bonus if|nice to have)\b',
    r'\b(preferred|ideal|ideally)\b',
    r'\b\w+\s+preferred\b',  # "Boston preferred"
]

# Confidence calibration thresholds and factors
CONFIDENCE_THRESHOLDS = {
    "high": 0.85,
    "medium": 0.65,
    "low": 0.45
}

CONFIDENCE_FACTORS = {
    "strong_pattern_match": 0.15,
    "moderate_pattern_match": 0.10,
    "weak_pattern_match": 0.05,
    "context_support": 0.10,
    "context_neutral": 0.00,
    "context_conflict": -0.10,
    "clear_structure": 0.08,
    "specific_entities": 0.07,
    "complete_information": 0.05,
    "appropriate_position": 0.05,
    "conversation_flow": 0.03
}

# Ambiguity detection mappings
AMBIGUOUS_ROLES = {
    "analyst": ["Financial Analyst", "Data Analyst", "Business Analyst", "Marketing Analyst", "Research Analyst"],
    "engineer": ["Software Engineer", "Mechanical Engineer", "Civil Engineer", "Chemical Engineer", "Electrical Engineer"],
    "manager": ["Product Manager", "Project Manager", "Sales Manager", "Operations Manager", "Marketing Manager"],
    "consultant": ["Management Consultant", "IT Consultant", "Financial Consultant", "Strategy Consultant"],
    "designer": ["UX Designer", "Graphic Designer", "Industrial Designer", "Fashion Designer", "Interior Designer"],
    "developer": ["Software Developer", "Web Developer", "Mobile Developer", "Full Stack Developer"],
    "specialist": ["Marketing Specialist", "HR Specialist", "IT Specialist", "Communications Specialist"]
}

AMBIGUOUS_INDUSTRIES = {
    "tech": ["Software", "Hardware", "Biotechnology", "Fintech", "Healthtech", "EdTech"],
    "healthcare": ["Pharmaceuticals", "Medical Devices", "Digital Health", "Hospitals", "Biotechnology"],
    "finance": ["Banking", "Investment Banking", "Insurance", "Fintech", "Asset Management"],
    "consulting": ["Management Consulting", "IT Consulting", "Strategy Consulting", "Financial Consulting"],
    "media": ["Digital Media", "Traditional Media", "Social Media", "Advertising", "Publishing"]
}


def detect_constraint_modifiers(message: str, entities: Dict[str, Any]) -> Dict[str, str]:
    """
    P0: Detect must vs prefer strictness for each extracted entity.

    Rules:
    - "in Boston", "only remote", "must be X" → must (hard filter)
    - "Boston preferred", "ideally X", "preferably" → prefer (ranking boost)
    - Default: "prefer" for refinement constraints, "must" for initial search

    Args:
        message: User's message
        entities: Extracted entities dict (can be None)

    Returns:
        Dict mapping entity field to "must" or "prefer"
    """
    # Handle None or empty entities gracefully
    if not entities:
        return {}

    message_lower = message.lower()
    modifiers = {}

    # Fields that can have strictness modifiers
    STRICTNESS_FIELDS = [
        "location", "target_role", "career_level", "working_language",
        "skills", "work_arrangement", "target_company_type"
    ]

    # Check for global prefer indicators
    has_prefer_indicator = any(
        re.search(pattern, message_lower)
        for pattern in PREFER_PATTERNS
    )

    # Check for global must indicators
    has_must_indicator = bool(re.search(
        r'\b(only|exclusively|must|require|strictly|mandatory)\b',
        message_lower
    ))

    for field in STRICTNESS_FIELDS:
        if field not in entities or entities.get(field) is None:
            continue

        entity_value = entities[field]
        if isinstance(entity_value, list) and not entity_value:
            continue

        # Default to prefer for refinements, must for explicit constraints
        strictness = "prefer"

        # Check field-specific patterns
        if field == "location":
            value_str = str(entity_value).lower() if entity_value else ""
            # "in Boston", "based in X" → must
            if re.search(rf'\b(in|at|based in|located in)\s+{re.escape(value_str)}', message_lower):
                strictness = "must"
            # "Boston preferred", "ideally Boston" → prefer
            elif re.search(rf'{re.escape(value_str)}\s+(preferred|ideally|if possible)', message_lower):
                strictness = "prefer"
            # "only in Boston" → must
            elif re.search(rf'\b(only|exclusively)\s+(in\s+)?{re.escape(value_str)}', message_lower):
                strictness = "must"

        elif field == "work_arrangement":
            value_str = str(entity_value).lower() if entity_value else ""
            # "only remote", "remote only", "must be remote" → must
            if re.search(rf'(only\s+{re.escape(value_str)}|{re.escape(value_str)}\s+only|must\s+be\s+{re.escape(value_str)})', message_lower):
                strictness = "must"
            # "prefer remote", "ideally remote" → prefer
            elif re.search(rf'(prefer|ideally)\s+{re.escape(value_str)}', message_lower):
                strictness = "prefer"

        elif field in ["target_role", "career_level", "working_language"]:
            # "prefer backend", "ideally senior" → prefer
            if has_prefer_indicator:
                strictness = "prefer"
            # "must be backend", "require senior level" → must
            elif has_must_indicator:
                strictness = "must"
            else:
                # Default: prefer for role/level/language refinements
                strictness = "prefer"

        elif field == "skills":
            # Skills are usually preferences unless explicitly required
            if re.search(r'\b(require|must have|need)\b', message_lower):
                strictness = "must"
            else:
                strictness = "prefer"

        elif field == "target_company_type":
            # "only startups", "must be startup" → must
            if has_must_indicator:
                strictness = "must"
            else:
                strictness = "prefer"

        modifiers[field] = strictness

    return modifiers


def detect_intent_patterns(message: str, conversation_context: Dict = None) -> Dict[str, Any]:
    """
    Structural pattern-based intent detection with confidence scoring.
    This provides robust fallback and validation for LLM-based detection.
    Enhanced with vague query detection.
    """
    message_lower = message.lower().strip()

    intent_scores = {}
    confidence_details = {}

    # Analyze each intent in our taxonomy
    for intent_name, intent_config in INTENT_TAXONOMY.items():
        score = 0.0
        factors = []

        # Pattern matching with weighted scoring
        pattern_matches = []
        for pattern in intent_config.get("patterns", []):
            if pattern in message_lower:
                pattern_matches.append(pattern)
                # Longer patterns get higher scores
                pattern_score = len(pattern.split()) * 0.02
                score += pattern_score
                factors.append(f"pattern_{pattern.replace(' ', '_')}")

        # Position sensitivity (for greetings, etc)
        if intent_config.get("position_sensitive") and pattern_matches:
            first_part = message_lower[:len(message_lower)//5]
            if any(pattern in first_part for pattern in pattern_matches):
                score += CONFIDENCE_FACTORS["appropriate_position"]
                factors.append("good_position")

        # Context requirements check
        context_score = 0.0
        if conversation_context:
            context_requirements = intent_config.get("context_requirements", [])
            for requirement in context_requirements:
                if requirement == "previous_search_results":
                    shown_companies = conversation_context.get("shown_companies", [])
                    if len(shown_companies) > 0:
                        context_score += CONFIDENCE_FACTORS["context_support"]
                        factors.append("has_previous_results")
                    else:
                        context_score += CONFIDENCE_FACTORS["context_conflict"]
                        factors.append("missing_context")

        score += context_score

        # Message structure analysis
        structure_score = 0.0

        # Question markers for clarification intent
        if intent_name == "ask_clarification":
            question_markers = ["?", "what", "how", "why", "when", "where", "which"]
            if any(marker in message_lower for marker in question_markers):
                structure_score += CONFIDENCE_FACTORS["clear_structure"]
                factors.append("question_structure")

        # Personal pronouns for share_info intent
        if intent_name == "share_info":
            personal_pronouns = ["i am", "i have", "i work", "my", "i graduated", "i've been"]
            pronoun_count = sum(1 for pronoun in personal_pronouns if pronoun in message_lower)
            if pronoun_count > 0:
                structure_score += min(pronoun_count * 0.03, CONFIDENCE_FACTORS["specific_entities"])
                factors.append(f"personal_pronouns_{pronoun_count}")

        # Creation language for portfolio intent
        if intent_name == "generate_portfolio":
            creation_terms = ["generate", "create", "build", "make", "prepare"]
            if any(term in message_lower for term in creation_terms):
                structure_score += CONFIDENCE_FACTORS["clear_structure"]
                factors.append("creation_language")

        score += structure_score

        # Store results
        if score > 0.01:
            intent_scores[intent_name] = {
                "score": score,
                "factors": factors,
                "pattern_matches": pattern_matches
            }
            confidence_details[intent_name] = {
                "pattern_score": sum(len(p.split()) * 0.02 for p in pattern_matches),
                "context_score": context_score,
                "structure_score": structure_score,
                "total_score": score
            }

    # Find top intent(s)
    if not intent_scores:
        return {
            "top_intent": "unclear",
            "confidence": 0.3,
            "method": "pattern_based",
            "all_scores": {},
            "factors": ["no_patterns_matched"]
        }

    # Sort by score and apply contextual validation
    sorted_intents = sorted(intent_scores.items(), key=lambda x: x[1]["score"], reverse=True)
    top_intent_name, top_intent_data = sorted_intents[0]

    # Contextual validation for top intent
    if top_intent_name == "get_more_results":
        shown_companies = conversation_context.get("shown_companies", []) if conversation_context else []
        if len(shown_companies) == 0:
            if len(sorted_intents) > 1:
                top_intent_name, top_intent_data = sorted_intents[1]
                top_intent_data["factors"].append("demoted_no_context")
            else:
                top_intent_name = "search_companies"
                top_intent_data = {"score": 0.4, "factors": ["fallback_search"], "pattern_matches": []}

    # Check for mixed intents
    mixed_intents = []
    threshold = top_intent_data["score"] * 0.7
    for intent_name, intent_data in sorted_intents[1:3]:
        if intent_data["score"] >= threshold:
            mixed_intents.append(intent_name)

    # Enhanced confidence calculation
    base_confidence = min(top_intent_data["score"] * 2.8, 0.95)

    if any("strong_" in factor for factor in top_intent_data["factors"]):
        base_confidence = min(base_confidence * 1.15, 1.0)
    elif any("weak_" in factor for factor in top_intent_data["factors"]):
        base_confidence = base_confidence * 0.85

    if mixed_intents:
        base_confidence *= 0.85

    final_confidence = max(base_confidence, 0.3)

    return {
        "top_intent": top_intent_name,
        "confidence": final_confidence,
        "method": "pattern_based_enhanced",
        "all_scores": {k: v["score"] for k, v in intent_scores.items()},
        "factors": top_intent_data["factors"],
        "mixed_intents": mixed_intents,
        "confidence_details": confidence_details,
        "pattern_matches": top_intent_data["pattern_matches"],
        "contextual_adjustments": True
    }


def calibrate_llm_confidence(llm_result: Dict[str, Any], pattern_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Multi-factor confidence calibration combining LLM and pattern-based detection.
    This provides more reliable confidence scores for downstream routing.
    """
    llm_intent = llm_result.get("intent", "unclear")
    llm_confidence = llm_result.get("confidence", 0.5)

    pattern_intent = pattern_result.get("top_intent", "unclear")
    pattern_confidence = pattern_result.get("confidence", 0.3)

    # Agreement analysis
    intents_agree = llm_intent == pattern_intent

    if intents_agree:
        final_confidence = min(llm_confidence * 1.15 + pattern_confidence * 0.25, 0.95)
        method = "llm_pattern_agreement"
        quality = "high"
    elif llm_confidence > 0.8 and pattern_confidence < 0.5:
        final_confidence = llm_confidence * 0.95
        method = "llm_dominant"
        quality = "good"
    elif pattern_confidence > 0.7 and llm_confidence < 0.6:
        final_intent = pattern_intent
        final_confidence = pattern_confidence * 0.9 + llm_confidence * 0.1
        method = "pattern_dominant"
        quality = "good"
    else:
        final_confidence = (llm_confidence * 0.7 + pattern_confidence * 0.3) * 0.85
        method = "weighted_average"
        quality = "medium"

    if 'final_intent' not in locals():
        final_intent = llm_intent if llm_confidence >= pattern_confidence else pattern_intent

    if final_confidence > 0.85:
        quality = "high"
    elif final_confidence > 0.65:
        quality = "good" if quality != "high" else quality
    else:
        quality = "low"

    return {
        "intent": final_intent,
        "confidence": final_confidence,
        "calibration_method": method,
        "quality": quality,
        "agreement": intents_agree,
        "llm_result": {"intent": llm_intent, "confidence": llm_confidence},
        "pattern_result": {"intent": pattern_intent, "confidence": pattern_confidence},
        "factors": pattern_result.get("factors", []) + [f"llm_confidence_{llm_confidence:.2f}"]
    }


async def perform_fallback_extraction(message: str, thread_id: str) -> Dict[str, Any]:
    """Perform simple fallback extraction when primary method fails"""

    logger.warning(f"[{thread_id}] Performing fallback extraction")

    message_lower = message.lower()

    intent = "unclear"
    confidence = 0.3
    extracted_fields = {}

    search_patterns = ["show", "find", "list", "search", "companies", "opportunities"]
    more_patterns = ["more", "continue", "next", "additional"]
    info_patterns = ["i am", "i'm", "my", "i have", "i work"]

    if any(pattern in message_lower for pattern in search_patterns):
        intent = "search_companies"
        confidence = 0.5
    elif any(pattern in message_lower for pattern in more_patterns):
        intent = "get_more_results"
        confidence = 0.6
    elif any(pattern in message_lower for pattern in info_patterns):
        intent = "share_info"
        confidence = 0.4

    return {
        "success": True,
        "intent": intent,
        "confidence": confidence,
        "extracted_fields": extracted_fields,
        "raw_entities": {},
        "reasoning": "Fallback pattern matching",
        "context_used": [],
        "ambiguities": ["Fallback extraction - limited accuracy"],
        "gemini_calls": 0,
        "validation_errors": ["Primary extraction failed"],
        "fallback_used": True
    }


async def parse_and_validate_json(content: str, thread_id: str, original_message: str, max_retries: int = 2) -> Dict[str, Any]:
    """
    Parse and validate JSON with schema validation and repair prompts.
    Implements robust error handling for LLM JSON responses.
    """

    for attempt in range(max_retries + 1):
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if not json_match:
                raise ValueError("No JSON found in response")

            json_str = json_match.group()
            result = json.loads(json_str)

            # Schema validation if available
            if JSONSCHEMA_AVAILABLE:
                try:
                    validate(instance=result, schema=EXTRACTION_SCHEMA)
                    logger.debug(f"[{thread_id}] JSON schema validation passed")
                except ValidationError as ve:
                    logger.warning(f"[{thread_id}] Schema validation failed: {ve.message}")

            # Basic required field validation
            if "intent" not in result or "entities" not in result:
                raise ValueError("Missing required fields: intent or entities")

            # Validate intent value
            valid_intents = ["search_companies", "get_more_results", "share_info", "ask_information", "conversation_flow"]
            if result["intent"] not in valid_intents:
                raise ValueError(f"Invalid intent '{result['intent']}', must be one of: {valid_intents}")

            # Validate confidence is a number
            confidence = result.get("confidence", 0.5)
            if not isinstance(confidence, (int, float)) or not (0.0 <= confidence <= 1.0):
                logger.warning(f"[{thread_id}] Invalid confidence value {confidence}, defaulting to 0.5")
                result["confidence"] = 0.5

            logger.debug(f"[{thread_id}] JSON parsing and validation successful")
            return result

        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"[{thread_id}] JSON parsing failed (attempt {attempt + 1}/{max_retries + 1}): {e}")

            if attempt < max_retries:
                logger.info(f"[{thread_id}] Attempting JSON repair with LLM")
                content = await repair_json_with_llm(content, str(e), thread_id, original_message)
            else:
                raise ValueError(f"Failed to parse valid JSON after {max_retries + 1} attempts: {e}")

    raise ValueError("Unexpected error in JSON parsing")


async def repair_json_with_llm(malformed_content: str, error_message: str, thread_id: str, original_message: str) -> str:
    """
    Send malformed JSON back to LLM with repair instructions.
    Implements 'repair prompt' pattern for robust error handling.
    """
    from core.llm import llm_lite

    repair_prompt = f"""The following JSON response is malformed and needs to be fixed:

MALFORMED JSON:
{malformed_content}

ERROR MESSAGE:
{error_message}

ORIGINAL USER MESSAGE:
{original_message}

Please fix the JSON to be valid and parsable. The JSON must follow this exact schema:
{{
    "intent": "one of: search_companies, get_more_results, share_info, ask_information, conversation_flow",
    "confidence": "number between 0.0 and 1.0",
    "entities": {{
        "target_industry": "string or null",
        "location": "string or null",
        "target_company_type": "string or null",
        "current_role": "string or null",
        "years_experience": "string or null",
        "skills": "array of strings or null",
        "education": "string or null",
        "current_company": "string or null",
        "company": "string or null"
    }}
}}

Return ONLY the corrected JSON - no explanations or extra text."""

    try:
        response = await llm_lite.ainvoke(repair_prompt)
        logger.info(f"[{thread_id}] JSON repair attempt completed")
        return response.content
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; JSON repair is best-effort and should degrade gracefully.
        logger.exception("[%s] JSON repair failed", thread_id)
        return malformed_content


def detect_ambiguities(extracted_fields: Dict[str, Any], thread_id: str) -> List[Dict[str, Any]]:
    """
    Detect ambiguous terms in extracted fields and suggest clarifications.
    Returns list of ambiguity objects for downstream handling.
    """
    ambiguities = []

    # Check role ambiguity
    current_role = extracted_fields.get("current_role", "")
    if current_role and isinstance(current_role, str):
        role_lower = current_role.lower().strip()
        if role_lower in AMBIGUOUS_ROLES:
            ambiguities.append({
                "field": "current_role",
                "ambiguous_value": current_role,
                "possible_values": AMBIGUOUS_ROLES[role_lower],
                "clarification_needed": f"What type of {role_lower} are you?",
                "strategy": "role_disambiguation"
            })

    # Check industry ambiguity
    target_industry = extracted_fields.get("target_industry", "")
    if target_industry and isinstance(target_industry, str):
        industry_lower = target_industry.lower().strip()
        if industry_lower in AMBIGUOUS_INDUSTRIES:
            ambiguities.append({
                "field": "target_industry",
                "ambiguous_value": target_industry,
                "possible_values": AMBIGUOUS_INDUSTRIES[industry_lower],
                "clarification_needed": f"Which specific area of {industry_lower}?",
                "strategy": "industry_disambiguation"
            })

    # Check for missing context
    if current_role and not target_industry and extracted_fields.get("intent") == "search_companies":
        ambiguities.append({
            "field": "target_industry",
            "ambiguous_value": None,
            "context": f"Role '{current_role}' mentioned but no industry inferred",
            "clarification_needed": f"What industry are you looking for companies in as a {current_role}?",
            "strategy": "missing_industry_inference"
        })

    if ambiguities:
        logger.debug(f"[{thread_id}] Detected ambiguities: {[a['field'] + ':' + str(a['ambiguous_value']) for a in ambiguities]}")

    return ambiguities


async def detect_intent_with_context(message: str, context: Dict[str, Any], extracted_entities: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect intent considering conversation context to resolve ambiguities.
    Returns intent and confidence, with possible clarification needed.
    """
    message_lower = message.lower()
    current_search = context.get("current_search")
    shown_companies = context.get("shown_companies", [])

    # Pattern matching
    more_patterns = ["show me more", "more companies", "continue", "next", "additional", "keep going"]
    new_search_patterns = ["new search", "start over", "different", "instead", "forget", "actually",
                           "fresh search", "different companies", "different search", "clear search",
                           "show me different", "something different", "change that to", "never mind"]
    refinement_patterns = ["focus on", "narrow down to", "specifically in", "only", "just", "limit to",
                          "can you only", "narrow it down", "specifically", "just focus on", "concentrate on"]
    explore_patterns = ["tell me about", "tell me more about", "details about", "information about", "what about"]

    # Check for explicit patterns first
    if any(pattern in message_lower for pattern in more_patterns):
        if current_search and shown_companies:
            return {"intent": "get_more_results", "confidence": 0.95, "needs_clarification": False}
        else:
            return {"intent": "search_companies", "confidence": 0.6, "needs_clarification": True,
                   "clarification_reason": "no_previous_search"}

    # Try semantic understanding for refinements
    if any(pattern in message_lower for pattern in refinement_patterns):
        return await semantic_refinement_check(message, context, extracted_entities)

    # Also try semantic understanding for potential refinements not caught by patterns
    if (current_search or shown_companies) and extracted_entities:
        semantic_result = await semantic_refinement_check(message, context, extracted_entities)
        if semantic_result["confidence"] > 0.7:
            return semantic_result

    if any(pattern in message_lower for pattern in new_search_patterns):
        return {"intent": "new_search", "confidence": 0.9, "needs_clarification": False}

    if any(pattern in message_lower for pattern in explore_patterns):
        for company in shown_companies[-10:]:
            if company.get("name", "").lower() in message_lower:
                return {"intent": "explore_company", "confidence": 0.95, "needs_clarification": False}

        company_indicators = ["tell me about", "tell me more about", "what about"]
        for indicator in company_indicators:
            if indicator in message_lower:
                try:
                    company_part = message_lower.split(indicator)[1].strip()
                    if company_part and len(company_part) > 2:
                        return {"intent": "explore_company", "confidence": 0.85, "needs_clarification": False}
                except IndexError:
                    # TD1-2: Avoid blind exception handling; split() can fail when indicator isn't present as expected.
                    pass

        return {"intent": "explore_company", "confidence": 0.7, "needs_clarification": False}

    # Check for ambiguous cases
    if current_search and extracted_entities:
        current_industry = current_search.get("industry")
        current_location = current_search.get("location")

        new_industry = extracted_entities.get("target_industry")
        new_location = extracted_entities.get("location")

        if current_industry and new_location and not new_industry:
            return {
                "intent": "ambiguous_refinement",
                "confidence": 0.5,
                "needs_clarification": True,
                "clarification_reason": "location_after_industry",
                "current_context": {"industry": current_industry},
                "new_context": {"location": new_location}
            }

        if current_location and new_industry and not new_location:
            return {
                "intent": "ambiguous_refinement",
                "confidence": 0.5,
                "needs_clarification": True,
                "clarification_reason": "industry_after_location",
                "current_context": {"location": current_location},
                "new_context": {"industry": new_industry}
            }

        if new_industry and current_industry and new_industry != current_industry:
            return {"intent": "new_search", "confidence": 0.85, "needs_clarification": False}

        if new_location and current_location and new_location == current_location:
            return {"intent": "refine_search", "confidence": 0.8, "needs_clarification": False}

    return {"intent": None, "confidence": 0.0, "needs_clarification": False}


async def semantic_refinement_check(message: str, context: Dict[str, Any], extracted_entities: Dict[str, Any]) -> Dict[str, Any]:
    """
    Use LLM to understand refinement intent semantically.
    Goes beyond hardcoded patterns to understand user intent contextually.
    """
    from core.llm import llm_lite

    current_search = context.get("current_search", {})
    shown_companies = context.get("shown_companies", [])

    try:
        prompt = f"""Analyze this user message in a career discovery conversation context.

USER MESSAGE: "{message}"

CONTEXT:
- Previous search criteria: {json.dumps(current_search, indent=2) if current_search else "None"}
- Companies already shown: {len(shown_companies)} companies
- New entities extracted: {json.dumps(extracted_entities, indent=2) if extracted_entities else "None"}

QUESTION: Is the user trying to REFINE their current search, or start a COMPLETELY NEW search?

REFINEMENT indicators:
- Wants to narrow down existing results ("focus on", "only show", "prefer")
- Adding constraints to current search ("but smaller", "more established")
- Expressing dissatisfaction with current results ("these are too big")
- Building on previous search with additional criteria

NEW SEARCH indicators:
- Completely different industry/role ("actually, let me try finance")
- Starting over ("forget that, show me...")
- No connection to previous search context

Respond ONLY with JSON:
{{"intent": "search_companies", "confidence": 0.0-1.0, "is_refinement": true/false, "reasoning": "brief explanation"}}"""

        response = await llm_lite.ainvoke(prompt)
        result = json.loads(response.content.strip())

        if current_search or shown_companies:
            result["confidence"] = min(result["confidence"] + 0.1, 1.0)

        return {
            "intent": result["intent"],
            "confidence": result["confidence"],
            "needs_clarification": False,
            "semantic_analysis": result,
            "method": "semantic_understanding"
        }

    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; refinement is best-effort and should degrade gracefully.
        logger.warning(f"Semantic refinement check failed: {e}, falling back to pattern-based")

        if current_search or shown_companies:
            return {"intent": "search_companies", "confidence": 0.8, "needs_clarification": False}
        else:
            return {"intent": "search_companies", "confidence": 0.6, "needs_clarification": False}


__all__ = [
    # Constants
    'INTENT_TAXONOMY',
    'EXTRACTION_SCHEMA',
    'CONFIDENCE_THRESHOLDS',
    'CONFIDENCE_FACTORS',
    'AMBIGUOUS_ROLES',
    'AMBIGUOUS_INDUSTRIES',
    # Functions
    'detect_intent_patterns',
    'calibrate_llm_confidence',
    'perform_fallback_extraction',
    'parse_and_validate_json',
    'repair_json_with_llm',
    'detect_ambiguities',
    'detect_intent_with_context',
    'semantic_refinement_check',
]
