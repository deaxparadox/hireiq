# backend/graph/nodes/normalization/normalization_llm.py
"""
LLM-assisted normalization functions.

HARDENING: Added retry logic with tenacity for resilience.

Handles:
- Industry normalization prompts
- Location normalization prompts
- Company type normalization prompts
- Generic normalization prompts
"""

import json
import re
import logging
from typing import Dict, Any, List, Optional

import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

from core.llm import llm_lite

logger = logging.getLogger(__name__)

# ============================================================================
# HARDENING: LLM Retry Configuration
# These constants control retry behavior for LLM calls in normalization
# ============================================================================
LLM_MAX_RETRIES = 3
LLM_RETRY_MIN_WAIT = 1  # seconds
LLM_RETRY_MAX_WAIT = 10  # seconds


@retry(
    stop=stop_after_attempt(LLM_MAX_RETRIES),
    wait=wait_exponential(multiplier=1, min=LLM_RETRY_MIN_WAIT, max=LLM_RETRY_MAX_WAIT),
    retry=retry_if_exception_type((TimeoutError, ConnectionError, OSError)),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True
)
async def _call_llm_with_retry(prompt: str) -> str:
    """
    Internal function to call LLM with retry logic.

    HARDENING: Retries on transient network errors.
    """
    response = await llm_lite.ainvoke(prompt, called_from="normalization")
    return response.content.strip()


async def llm_assisted_normalization(field_name: str, field_value: Any, context: Dict, thread_id: str) -> Dict[str, Any]:
    """
    LLM-assisted normalization with context.

    HARDENING: Now includes retry logic via _call_llm_with_retry().
    On final failure, returns degraded result with field_value preserved.
    """
    try:
        # Build field-specific prompt
        if field_name == "target_industry":
            prompt = build_industry_normalization_prompt(field_value, context)
        elif field_name == "location":
            prompt = build_location_normalization_prompt(field_value, context)
        elif field_name == "target_company_type":
            prompt = build_company_type_normalization_prompt(field_value, context)
        else:
            prompt = build_generic_normalization_prompt(field_name, field_value, context)

        # HARDENING: Use retry-enabled LLM call
        content = await _call_llm_with_retry(prompt)

        # Parse response
        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())

            return {
                "success": True,
                "normalized_value": result.get("normalized", field_value),
                "confidence": result.get("confidence", 0.8),
                "metadata": {
                    "method": "llm_assisted",
                    "reasoning": result.get("reasoning", ""),
                    "alternatives": result.get("alternatives", [])
                }
            }
        else:
            # Try to extract normalized value directly
            return {
                "success": True,
                "normalized_value": content,
                "confidence": 0.7,
                "metadata": {"method": "llm_direct_response"}
            }

    except (TimeoutError, ConnectionError, OSError) as e:
        # HARDENING: All retries exhausted - return degraded mode result
        logger.warning(f"[{thread_id}] LLM normalization failed after {LLM_MAX_RETRIES} retries: {e}")
        return {
            "success": False,
            "normalized_value": field_value,  # Preserve original value
            "reason": f"LLM unavailable after retries: {str(e)}",
            "metadata": {
                "method": "llm_retry_exhausted",
                "fallback_used": True,
                "retries_attempted": LLM_MAX_RETRIES
            }
        }
    except (httpx.HTTPError, TimeoutError, ConnectionError, OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; normalization should degrade on expected transport/runtime/shape errors.
        logger.debug(f"[{thread_id}] LLM assisted normalization failed: {e}")
        return {
            "success": False,
            "normalized_value": field_value,  # Preserve original value
            "reason": str(e),
            "metadata": {
                "method": "llm_error",
                "fallback_used": True
            }
        }


def build_industry_normalization_prompt(field_value: str, context: Dict) -> str:
    """Build industry-specific normalization prompt"""

    return f"""Normalize this industry term to a standard, professional form: "{field_value}"

CRITICAL NORMALIZATION RULES:
1. PRESERVE SPECIFICITY - Do not over-generalize specific industries
2. Use full professional names: "fintech" -> "Financial Technology" (NOT "Technology")
3. Use title case consistently
4. Remove unnecessary words like "industry", "sector", "field"
5. Keep industry-specific terms specific

SPECIFIC EXAMPLES:
- "fintech" -> "Financial Technology"
- "healthtech" -> "Health Technology"
- "edtech" -> "Education Technology"
- "proptech" -> "Property Technology"
- "legaltech" -> "Legal Technology"
- "insurtech" -> "Insurance Technology"
- "cleantech" -> "Clean Technology"
- "agtech" -> "Agriculture Technology"
- "foodtech" -> "Food Technology"
- "regtech" -> "Regulatory Technology"
- "music tech" -> "Music Technology"
- "real estate" -> "Real Estate"
- "manufacturing" -> "Manufacturing"
- "retail" -> "Retail"
- "healthcare" -> "Healthcare"
- "finance" -> "Finance"
- "insurance" -> "Insurance"
- "legal" -> "Legal Services"
- "consulting" -> "Consulting"
- "logistics" -> "Logistics"

AVOID OVER-GENERALIZATION:
- DO NOT convert specific industries to generic "Technology"
- DO NOT convert "fintech" to "Technology"
- DO NOT convert "healthtech" to "Technology"
- Only use "Technology" for truly generic tech terms

Return JSON with this exact format:
{{
    "normalized": "Specific Industry Name",
    "confidence": 0.0-1.0,
    "reasoning": "Why this normalization preserves specificity",
    "alternatives": ["Alternative 1", "Alternative 2"]
}}

Input: "{field_value}"
Normalize while preserving industry specificity:"""


def build_location_normalization_prompt(field_value: str, context: Dict) -> str:
    """Build location-specific normalization prompt"""

    return f"""Normalize this location to standard format: "{field_value}"

NORMALIZATION RULES:
1. Use standard city/country names
2. Expand abbreviations (NYC -> New York)
3. Include country if city is not globally unique
4. Handle remote/hybrid preferences appropriately

EXAMPLES:
- "NYC" -> "New York"
- "SF Bay Area" -> "San Francisco Bay Area"
- "Amsterdam" -> "Amsterdam, Netherlands"
- "remote" -> "Remote"

Return JSON:
{{
    "normalized": "Standard Location",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation"
}}"""


def build_company_type_normalization_prompt(field_value: str, context: Dict) -> str:
    """Build company type normalization prompt"""

    return f"""Normalize this company type: "{field_value}"

VALID TYPES: startup, scaleup, mid-size, enterprise, public, private

NORMALIZATION RULES:
- "start-up" -> "startup"
- "scale-up" -> "scaleup"
- "SME", "small-medium" -> "mid-size"
- "large company", "corporation" -> "enterprise"

Return JSON:
{{
    "normalized": "standard_type",
    "confidence": 0.0-1.0
}}"""


def build_generic_normalization_prompt(field_name: str, field_value: str, context: Dict) -> str:
    """Build generic normalization prompt"""

    return f"""Normalize this {field_name} value: "{field_value}"

Make it:
1. Professional and standard
2. Clear and unambiguous
3. Consistent with common usage

Return the normalized value or JSON with normalized field."""


def build_ontology_resolution_prompt(unknown_term: str, known_names: List[str], ontology_type: str) -> str:
    """Build prompt that asks the LLM to resolve an unknown term to the closest known canonical name."""
    names_list = "\n".join(f"- {name}" for name in sorted(known_names))
    return f"""You are a career ontology resolver. An unknown {ontology_type} term was not found in our taxonomy.

UNKNOWN TERM: "{unknown_term}"

ALL KNOWN CANONICAL {ontology_type.upper()} NAMES:
{names_list}

TASK: Find the single best matching canonical name from the list above.
- If the unknown term is a synonym, abbreviation, or alternate spelling of a known name, return that name.
- If no reasonable match exists, return "none".
- Be conservative: only match if you are confident the terms refer to the same {ontology_type}.

Return ONLY valid JSON:
{{
    "resolved": "Exact Canonical Name from list or none",
    "confidence": 0.0-1.0
}}"""


async def llm_resolve_to_ontology(
    unknown_term: str,
    ontology_cache,
    ontology_type: str,
    thread_id: str
) -> Optional[str]:
    """
    LLM fallback: resolve an unknown term to the closest canonical ontology entry.
    Caches the result as a dynamic synonym on success.

    Returns the canonical name on success, None on failure.
    """
    try:
        known_names = ontology_cache._get_canonical_terms(ontology_type)
        if not known_names:
            logger.warning(f"[{thread_id}] LLM_FALLBACK: no canonical terms for type={ontology_type}")
            return None

        prompt = build_ontology_resolution_prompt(unknown_term, known_names, ontology_type)
        content = await _call_llm_with_retry(prompt)

        json_match = re.search(r'\{.*\}', content, re.DOTALL)
        if not json_match:
            logger.warning(f"[{thread_id}] LLM_FALLBACK: no JSON in response for '{unknown_term}'")
            return None

        result = json.loads(json_match.group())
        resolved = result.get("resolved", "none")
        confidence = result.get("confidence", 0.0)

        if not resolved or resolved.lower() == "none" or confidence < 0.6:
            logger.info(
                f"[{thread_id}] LLM_FALLBACK_MISS: term='{unknown_term}' "
                f"resolved='{resolved}' confidence={confidence}"
            )
            return None

        # Validate: the resolved name must actually exist in ontology
        lookup = ontology_cache.lookup_term(resolved, ontology_type)
        if not lookup or not lookup.get("canonical"):
            logger.warning(
                f"[{thread_id}] LLM_FALLBACK_INVALID: '{resolved}' not found in ontology"
            )
            return None

        # Cache as dynamic synonym
        ontology_cache.add_dynamic_synonym(unknown_term, lookup["key"], ontology_type)

        logger.info(
            f"[{thread_id}] LLM_FALLBACK_HIT: '{unknown_term}' -> "
            f"key='{lookup['key']}' canonical='{lookup['canonical']}' confidence={confidence}"
        )
        return lookup["canonical"]

    except Exception as e:
        logger.warning(f"[{thread_id}] LLM_FALLBACK_ERROR: term='{unknown_term}' error={e}")
        return None


__all__ = [
    'llm_assisted_normalization',
    'build_industry_normalization_prompt',
    'build_location_normalization_prompt',
    'build_company_type_normalization_prompt',
    'build_generic_normalization_prompt',
    'build_ontology_resolution_prompt',
    'llm_resolve_to_ontology',
    # HARDENING: Retry configuration constants
    'LLM_MAX_RETRIES',
    'LLM_RETRY_MIN_WAIT',
    'LLM_RETRY_MAX_WAIT',
]
