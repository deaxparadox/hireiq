# backend/graph/nodes/search/strategies/llm_fallback.py
"""
LLM Fallback Search Strategy

Generate companies via LLM when database search returns no results.
Uses Google Gemini grounded search for real-time web data.

EXTRACTED FROM: legacy.py (functions: _llm_generate_companies, _validate_llm_company_data_types)

UPDATED 2025-11-30: Added intent-aware prompts (ChatGPT/Claude-inspired)
- Distinguishes between companies that PRODUCE vs USE a technology
- Prevents returning Dell/Lenovo for "semiconductor" queries
"""

import json
import logging
import re
import time
from datetime import datetime
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


def _build_intent_aware_prompt(
    raw_term: str,
    canonical_term: str,
    location: Optional[str],
    limit: int,
    company_type: Optional[str] = None,
    user_profile: Dict[str, Any] = None
) -> str:
    """
    Build an intent-aware prompt that distinguishes PRODUCERS from USERS of a technology.

    This is the ChatGPT/Claude-inspired approach:
    - Don't just search for the term
    - Explicitly tell the LLM to find companies whose PRIMARY business is the term
    - Exclude companies that merely USE the technology

    Args:
        raw_term: What the user actually typed (e.g., "semiconductor")
        canonical_term: The ontology's canonical form (e.g., "Computer & Electronic Product Manufacturing")
        location: Target location or None
        limit: Number of companies to find
        company_type: Type/stage of company (startup, scaleup, enterprise, public, private)
        user_profile: Optional user profile for balanced generation

    Returns:
        Intent-aware prompt string
    """
    location_text = f" in {location}" if location and location.lower() not in ["remote", "any", "anywhere"] else ""

    # Company type filter instruction
    company_type_text = ""
    if company_type:
        company_type_text = f"\n\nCOMPANY TYPE FILTER: Only return {company_type} companies. Ensure all companies match this stage/size."

    # Balance instruction for user profile
    balance_instruction = ""
    if user_profile and user_profile.get("current_role"):
        current_role = user_profile["current_role"]
        balance_instruction = f"""
BALANCE: Generate a mix of:
- 40% companies specializing in {raw_term} (agencies, consultancies, pure-plays)
- 60% companies that hire {current_role} professionals in the {raw_term} space
"""

    # Intent-aware prompt - the key innovation
    prompt = f"""Find {limit} real companies whose PRIMARY BUSINESS is {raw_term}{location_text}.

CRITICAL DISTINCTION - This is the most important part:
✅ INCLUDE: Companies that PRODUCE/CREATE/DESIGN/MANUFACTURE {raw_term} as their CORE business
❌ EXCLUDE: Companies that merely USE/CONSUME/BUY {raw_term} in their products or operations

EXAMPLES to clarify intent:
- If searching "semiconductor":
  ✅ INCLUDE: TSMC, Intel, AMD, NVIDIA, Samsung Semiconductor, Infineon (they DESIGN/MAKE chips)
  ❌ EXCLUDE: Dell, Lenovo, HP, Cisco, Apple (they USE chips but make computers/phones)

- If searching "AI":
  ✅ INCLUDE: OpenAI, Anthropic, DeepMind, Hugging Face (AI is their PRIMARY business)
  ❌ EXCLUDE: Salesforce, Adobe, Microsoft Office (they added AI features but aren't AI companies)

- If searching "fintech":
  ✅ INCLUDE: Stripe, Adyen, Revolut, Plaid (financial technology IS their business)
  ❌ EXCLUDE: Chase, Wells Fargo, ING (traditional banks with apps)

The user said "{raw_term}" - they want companies where {raw_term} is their IDENTITY, not just a feature.
{balance_instruction}{company_type_text}

Return JSON array with:
- name (company name)
- website (company website URL)
- location (must match {location if location else 'any location'})
- industry (should be "{raw_term}" or closely related)
- description (1-2 sentences about what they do - should clearly show {raw_term} is their PRIMARY business)
- company_type (REQUIRED: must be "{company_type}" if filter specified, otherwise one of: "startup", "scaleup", "enterprise", "public", "private")
- business_type (one of: "producer", "platform", "service_provider" - describes business model)

CRITICAL: Only return companies where {raw_term} is their PRIMARY business identity."""

    return prompt


async def llm_generate_companies(
    industry: str,
    location: Optional[str] = None,
    company_type: Optional[str] = None,
    limit: int = 10,
    exclusions: List[str] = None,
    user_profile: Dict[str, Any] = None,
    context_change_info: Dict[str, Any] = None,
    ontology_cities: Optional[List[str]] = None,
    thread_id: str = "unknown",
    raw_user_term: Optional[str] = None  # NEW: Raw term user typed (e.g., "semiconductor")
) -> List[Dict]:
    """
    Generate companies via LLM when database has no results.
    Uses grounded search with INTENT-AWARE prompts (ChatGPT/Claude-inspired).

    This is the fallback when all database search strategies
    (exact, fuzzy, semantic, broad) fail to return results.

    UPDATED 2025-11-30: Now uses intent-aware prompts that distinguish between
    companies that PRODUCE a technology vs companies that merely USE it.
    This prevents returning Dell/Lenovo for "semiconductor" queries.

    Args:
        industry: Target industry (canonical form from ontology)
        location: Target location (city, country, or None for remote)
        company_type: Type of company (startup, enterprise, etc.)
        limit: Maximum number of companies to generate
        exclusions: List of company names to exclude
        user_profile: User profile for personalized generation
        context_change_info: Context change information
        ontology_cities: List of cities from ontology
        thread_id: Thread ID for logging
        raw_user_term: What user actually typed (e.g., "semiconductor"). If not provided,
                       falls back to industry parameter. This is CRITICAL for intent-aware search.

    Returns:
        List of company dictionaries generated by LLM with grounding
    """
    # Import at function start to avoid scope issues
    from core.llm import grounded_search_client, grounded_search_config
    from config.settings import settings

    # ═══════════════════════════════════════════════════════════════
    # INTENT-AWARE SEARCH: Use raw user term, not canonical form
    # This is the ChatGPT/Claude-inspired fix for the Dell-for-semiconductor bug
    # ═══════════════════════════════════════════════════════════════

    # Use raw term if provided, otherwise fall back to canonical industry
    search_term = raw_user_term if raw_user_term else industry

    logger.info(f"[{thread_id}] 🎯 INTENT-AWARE SEARCH:")
    logger.info(f"[{thread_id}]   - Raw user term: {raw_user_term}")
    logger.info(f"[{thread_id}]   - Canonical industry: {industry}")
    logger.info(f"[{thread_id}]   - Using for search: {search_term}")
    logger.info(f"[{thread_id}]   - Location: {location}, Company type: {company_type}")

    # ═══════════════════════════════════════════════════════════════
    # MODEL VALIDATION: Validate model supports grounding
    # ═══════════════════════════════════════════════════════════════

    supported_models = [
        "gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-lite",
        "gemini-2.0-flash", "gemini-2.0-flash-exp",
        "gemini-1.5-pro", "gemini-1.5-flash"
    ]

    if settings.llm_model not in supported_models:
        logger.error(f"[{thread_id}] Model '{settings.llm_model}' does NOT support grounding")
        logger.error(f"[{thread_id}] Supported models: {supported_models}")
        logger.error(f"[{thread_id}] Falling back to ungrounded generation")
        return []
    else:
        logger.info(f"[{thread_id}] Using grounding-compatible model: {settings.llm_model}")

    # ═══════════════════════════════════════════════════════════════
    # BUILD INTENT-AWARE PROMPT (ChatGPT/Claude-inspired)
    # Key innovation: Distinguish PRODUCERS from USERS of a technology
    # ═══════════════════════════════════════════════════════════════

    prompt = _build_intent_aware_prompt(
        raw_term=search_term,
        canonical_term=industry,
        location=location,
        limit=limit,
        company_type=company_type,
        user_profile=user_profile
    )

    logger.info(f"[{thread_id}] 📝 Built intent-aware prompt ({len(prompt)} chars)")
    logger.debug(f"[{thread_id}] Prompt preview: {prompt[:200]}...")

    try:
        # Use grounded search client (leverages existing infrastructure)
        grounded_start = time.time()
        logger.info(f"[{thread_id}] Starting grounded search with INTENT-AWARE prompt...")
        logger.info(f"[{thread_id}] Prompt length: {len(prompt)} chars, requesting {limit} companies for '{search_term}'")

        response = grounded_search_client.models.generate_content(
            model=settings.llm_model,
            contents=prompt,
            config=grounded_search_config
        )

        grounded_time = time.time() - grounded_start
        logger.info(f"[{thread_id}] API call completed in {grounded_time:.2f}s")

        # ═══════════════════════════════════════════════════════════════
        # GROUNDING METADATA VERIFICATION (CRITICAL)
        # ═══════════════════════════════════════════════════════════════

        grounding_occurred = False

        if hasattr(response, 'candidates') and response.candidates:
            candidate = response.candidates[0]

            if hasattr(candidate, 'grounding_metadata') and candidate.grounding_metadata:
                metadata = candidate.grounding_metadata
                grounding_occurred = True

                # Log search queries Google used
                if hasattr(metadata, 'web_search_queries') and metadata.web_search_queries:
                    queries = metadata.web_search_queries
                    logger.info(f"[{thread_id}] Google executed {len(queries)} search queries:")
                    for i, query in enumerate(queries, 1):
                        logger.info(f"   [{i}] {query}")

                # Log sources found
                if hasattr(metadata, 'grounding_chunks') and metadata.grounding_chunks:
                    chunks = metadata.grounding_chunks
                    logger.info(f"[{thread_id}] Response grounded with {len(chunks)} web sources:")
                    for i, chunk in enumerate(chunks[:5], 1):  # Show first 5 sources
                        if hasattr(chunk, 'web') and chunk.web:
                            title = chunk.web.title if hasattr(chunk.web, 'title') else "Unknown"
                            uri = chunk.web.uri if hasattr(chunk.web, 'uri') else "Unknown"
                            logger.info(f"   [{i}] {title}")
                            logger.debug(f"       URL: {uri}")

                # Log grounding supports (how many claims were grounded)
                if hasattr(metadata, 'grounding_supports') and metadata.grounding_supports:
                    supports = metadata.grounding_supports
                    logger.info(f"[{thread_id}] {len(supports)} statements grounded to sources")
            else:
                logger.warning(f"[{thread_id}] NO GROUNDING METADATA FOUND")
                logger.warning(f"[{thread_id}] Model may have answered from its own knowledge (potential hallucinations)")
                logger.warning(f"[{thread_id}] Query: {industry} in {location}")

        if not grounding_occurred:
            logger.warning(f"[{thread_id}] Response was NOT grounded - results may be unreliable")

        content = response.text

        logger.info(f"[{thread_id}] LLM response received, searching for JSON content...")
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            json_content = json_match.group()
            logger.info(f"[{thread_id}] Found JSON content, attempting to parse...")
            try:
                companies = json.loads(json_content)
                logger.info(f"[{thread_id}] Successfully parsed JSON, got {len(companies)} companies")
            except json.JSONDecodeError as json_error:
                logger.error(f"[{thread_id}] JSON parsing failed: {json_error}")
                logger.error(f"[{thread_id}] Raw JSON content: {json_content[:500]}...")
                return []

            # Add metadata
            for company in companies:
                company["source"] = "grounded_search"
                company["generated_at"] = datetime.now().isoformat()
                company["confidence_score"] = 0.85

                if not company.get("industry"):
                    company["industry"] = industry

                if "match_reasons" in company:
                    removed_reasons = company["match_reasons"]
                    del company["match_reasons"]
                    logger.warning(f"[{thread_id}] LLM ignored prompt instructions - removed match_reasons for {company.get('name')}: {removed_reasons}")
                else:
                    logger.debug(f"[{thread_id}] LLM correctly excluded match_reasons for {company.get('name')}")

            # Validate data types
            logger.info(f"[{thread_id}] Starting data type validation for {len(companies)} companies")
            validated_companies = []
            for company in companies:
                if _validate_llm_company_data_types(company, thread_id):
                    validated_companies.append(company)
                else:
                    logger.warning(f"[{thread_id}] Removed company '{company.get('name')}' due to invalid data types")

            companies = validated_companies
            logger.info(f"[{thread_id}] Data type validation complete: {len(companies)} companies passed validation")

            # Note: Website validation will happen in post-processing (centralized for all sources)
            return companies[:limit]
        else:
            logger.error(f"[{thread_id}] No JSON array found in LLM response")
            logger.error(f"[{thread_id}] Raw LLM response: {content[:500]}...")

    except AttributeError as e:
        logger.error(f"[{thread_id}] Grounding configuration error: {e}")
        logger.error(f"[{thread_id}] Check core/llm.py setup")
        return []

    except ValueError as e:
        logger.error(f"[{thread_id}] Invalid model or config: {e}")
        logger.error(f"[{thread_id}] Model: {settings.llm_model}")
        return []

    except Exception as e:
        logger.error(f"[{thread_id}] Grounded search failed: {e}")
        logger.error(f"[{thread_id}] Error type: {type(e).__name__}")
        return []

    return []


def _validate_llm_company_data_types(company: Dict[str, Any], thread_id: str) -> bool:
    """
    Validate that LLM-generated company has correct data types.

    Checks:
    - size: must be string if present
    - employee_count: must be number if present
    - location: must be string if present
    - company_type: must be string if present

    Args:
        company: Company dictionary to validate
        thread_id: Thread ID for logging

    Returns:
        True if all fields have correct types, False otherwise
    """
    company_name = company.get("name", "unknown")

    size_field = company.get("size")
    if size_field is not None and not isinstance(size_field, str):
        logger.warning(f"[{thread_id}] Company '{company_name}' has invalid size type: {type(size_field)} (expected str)")
        return False

    employee_count = company.get("employee_count")
    if employee_count is not None and not isinstance(employee_count, (int, float)):
        logger.warning(f"[{thread_id}] Company '{company_name}' has invalid employee_count type: {type(employee_count)} (expected number)")
        return False

    location_field = company.get("location")
    if location_field is not None and not isinstance(location_field, str):
        logger.warning(f"[{thread_id}] Company '{company_name}' has invalid location type: {type(location_field)} (expected str)")
        return False

    company_type_field = company.get("company_type")
    if company_type_field is not None and not isinstance(company_type_field, str):
        logger.warning(f"[{thread_id}] Company '{company_name}' has invalid company_type type: {type(company_type_field)} (expected str)")
        return False

    logger.debug(f"[{thread_id}] Company '{company_name}' passed data type validation")
    return True


__all__ = ["llm_generate_companies"]
