# backend/graph/nodes/search/llm_fallback.py
"""
LLM Company Generation Fallback

MOVED FROM legacy.py - Phase 6 refactor

These functions handle LLM-based company generation when database results
are insufficient (< MIN_DB_RESULTS_BEFORE_LLM_FALLBACK).

Functions:
- llm_generate_companies: Generate companies via grounded search
- validate_llm_company_data_types: Validate LLM output data types
"""

from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)

__all__ = [
    "llm_generate_companies",
    "validate_llm_company_data_types",
    "_llm_generate_companies",
    "_validate_llm_company_data_types",
]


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
    raw_user_term: Optional[str] = None,
    preference_filters: Optional[Dict[str, Any]] = None
) -> List[Dict]:
    """
    Generate companies via LLM when database has no results.
    Uses grounded search with INTENT-AWARE prompts (ChatGPT/Claude-inspired).

    UPDATED 2025-11-30: Intent-aware prompts distinguish between
    companies that PRODUCE a technology vs companies that merely USE it.

    UPDATED 2024-12-04: Added preference_filters parameter for visa/salary/language.

    MOVED FROM legacy.py - Phase 6 refactor
    """

    # Import at function start to avoid scope issues
    from core.llm import grounded_search_client, grounded_search_config
    from config.settings import settings
    import time
    import json
    from datetime import datetime

    # ═══════════════════════════════════════════════════════════════
    # FILTER PRIORITY HIERARCHY: Industry > Role > Company Type
    # ═══════════════════════════════════════════════════════════════

    if industry:
        search_term = industry
        primary_filter_type = "industry"
    elif company_type:
        search_term = company_type
        primary_filter_type = "company_type"
    else:
        search_term = "companies"
        primary_filter_type = "fallback"

    logger.info(f"[{thread_id}] 🎯 FILTER PRIORITY SEARCH:")
    logger.info(f"[{thread_id}]   - Industry filter: {industry}")
    logger.info(f"[{thread_id}]   - Company type filter: {company_type}")
    logger.info(f"[{thread_id}]   - Raw user term: {raw_user_term} (ignored when industry filter present)")
    logger.info(f"[{thread_id}]   - Primary filter type: {primary_filter_type}")
    logger.info(f"[{thread_id}]   - Using search term: {search_term}")
    logger.info(f"[{thread_id}]   - Location: {location}")

    # ═══════════════════════════════════════════════════════════════
    # MODEL VALIDATION
    # ═══════════════════════════════════════════════════════════════

    supported_models = [
        "gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-lite",
        "gemini-2.0-flash", "gemini-2.0-flash-exp",
        "gemini-1.5-pro", "gemini-1.5-flash"
    ]

    if settings.llm_model not in supported_models:
        logger.error(f"❌ [{thread_id}] Model '{settings.llm_model}' does NOT support grounding")
        logger.error(f"❌ [{thread_id}] Supported models: {supported_models}")
        return []
    else:
        logger.info(f"✅ [{thread_id}] Using grounding-compatible model: {settings.llm_model}")

    # ═══════════════════════════════════════════════════════════════
    # BUILD INTENT-AWARE PROMPT
    # ═══════════════════════════════════════════════════════════════

    location_text = f" in {location}" if location and location.lower() not in ["remote", "any", "anywhere"] else ""

    balance_instruction = ""
    if user_profile and user_profile.get("current_role"):
        current_role = user_profile["current_role"]
        balance_instruction = f"""
BALANCE: Generate a mix of:
- 40% companies specializing in {search_term} (agencies, consultancies, pure-plays)
- 60% companies that hire {current_role} professionals in the {search_term} space
"""

    prompt = f"""Find {limit} real companies whose PRIMARY BUSINESS is {search_term}{location_text}.

CRITICAL DISTINCTION - This is the most important part:
✅ INCLUDE: Companies that PRODUCE/CREATE/DESIGN/MANUFACTURE {search_term} as their CORE business
❌ EXCLUDE: Companies that merely USE/CONSUME/BUY {search_term} in their products or operations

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

The user said "{search_term}" - they want companies where {search_term} is their IDENTITY, not just a feature.
{balance_instruction}

Return JSON array with:
- name (company name)
- website (company website URL)
- location (must match {location if location else 'any location'})
- industry (should be "{search_term}" or closely related)
- description (1-2 sentences about what they do - should clearly show {search_term} is their PRIMARY business)
- company_type (REQUIRED: one of "startup", "scaleup", "enterprise", "public", "private" - company stage/size)
- business_type (optional: one of "producer", "platform", "service_provider" - business model)

CRITICAL: Only return companies where {search_term} is their PRIMARY business identity."""

    # Add company_type constraint if secondary filter
    if company_type and company_type != search_term:
        prompt += f"""

COMPANY TYPE FILTER (STRICT):
- All companies MUST be "{company_type}" type
- The "company_type" field in the JSON output MUST be "{company_type}"
- Do NOT include companies of other types

The companies MUST be in the {search_term} industry AND be of type {company_type}."""
        logger.info(f"[{thread_id}] Added strict company_type constraint to prompt: {company_type}")

    # ═══════════════════════════════════════════════════════════════
    # USER PREFERENCE CONSTRAINTS
    # ═══════════════════════════════════════════════════════════════

    if preference_filters:
        preference_constraints = []

        if preference_filters.get("visa_sponsorship"):
            visa_required = preference_filters["visa_sponsorship"]
            visa_needs_support = visa_required in ["yes", "required", True, "true", "1", 1]
            if visa_needs_support:
                preference_constraints.append("- MUST offer visa sponsorship or relocation support for international hires")
                logger.info(f"[{thread_id}] Added visa sponsorship constraint to LLM prompt")

        if preference_filters.get("min_salary"):
            min_salary = preference_filters["min_salary"]
            if isinstance(min_salary, (int, float)) and min_salary > 0:
                formatted_salary = f"{min_salary:,}"
                preference_constraints.append(f"- MUST offer minimum salary of €{formatted_salary} or equivalent (USD/GBP)")
                logger.info(f"[{thread_id}] Added min_salary constraint to LLM prompt: €{formatted_salary}")

        if preference_filters.get("working_language"):
            lang = preference_filters["working_language"]
            if lang and isinstance(lang, str):
                lang_clean = lang.strip().title()
                preference_constraints.append(f"- MUST operate in {lang_clean} as a working language")
                logger.info(f"[{thread_id}] Added working_language constraint to LLM prompt: {lang_clean}")

        if preference_constraints:
            prompt += """

PREFERENCE CONSTRAINTS (prioritize companies meeting these requirements):
"""
            for constraint in preference_constraints:
                prompt += f"\n{constraint}"
            logger.info(f"[{thread_id}] ✓ Added {len(preference_constraints)} preference constraints to grounded search prompt")

    try:
        grounded_start = time.time()
        logger.info(f"🔧 [{thread_id}] Starting grounded search with INTENT-AWARE prompt...")
        logger.info(f"🔧 [{thread_id}] Prompt length: {len(prompt)} chars, requesting {limit} companies for '{search_term}'")

        response = grounded_search_client.models.generate_content(
            model=settings.llm_model,
            contents=prompt,
            config=grounded_search_config
        )

        grounded_time = time.time() - grounded_start
        logger.info(f"⚡ [{thread_id}] API call completed in {grounded_time:.2f}s")

        # ═══════════════════════════════════════════════════════════════
        # GROUNDING METADATA VERIFICATION
        # ═══════════════════════════════════════════════════════════════

        grounding_occurred = False

        if hasattr(response, 'candidates') and response.candidates:
            candidate = response.candidates[0]

            if hasattr(candidate, 'grounding_metadata') and candidate.grounding_metadata:
                metadata = candidate.grounding_metadata
                grounding_occurred = True

                if hasattr(metadata, 'web_search_queries') and metadata.web_search_queries:
                    queries = metadata.web_search_queries
                    logger.info(f"🔍 [{thread_id}] Google executed {len(queries)} search queries:")
                    for i, query in enumerate(queries, 1):
                        logger.info(f"   [{i}] {query}")

                if hasattr(metadata, 'grounding_chunks') and metadata.grounding_chunks:
                    chunks = metadata.grounding_chunks
                    logger.info(f"✅ [{thread_id}] Response grounded with {len(chunks)} web sources:")
                    for i, chunk in enumerate(chunks[:5], 1):
                        if hasattr(chunk, 'web') and chunk.web:
                            title = chunk.web.title if hasattr(chunk.web, 'title') else "Unknown"
                            logger.info(f"   [{i}] {title}")

                if hasattr(metadata, 'grounding_supports') and metadata.grounding_supports:
                    supports = metadata.grounding_supports
                    logger.info(f"✅ [{thread_id}] {len(supports)} statements grounded to sources")
            else:
                logger.warning(f"⚠️ [{thread_id}] NO GROUNDING METADATA FOUND")
                logger.warning(f"⚠️ [{thread_id}] Model may have answered from its own knowledge")

        if not grounding_occurred:
            logger.warning(f"⚠️ [{thread_id}] Response was NOT grounded - results may be unreliable")

        content = response.text

        import re
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            json_content = json_match.group()
            try:
                companies = json.loads(json_content)
                logger.info(f"🔧 [{thread_id}] Successfully parsed JSON, got {len(companies)} companies")
            except json.JSONDecodeError as json_error:
                logger.error(f"❌ [{thread_id}] JSON parsing failed: {json_error}")
                return []

            # Add metadata
            for company in companies:
                company["source"] = "grounded_search"
                company["generated_at"] = datetime.now().isoformat()
                company["confidence_score"] = 0.85

                if not company.get("industry"):
                    company["industry"] = industry

                if "match_reasons" in company:
                    del company["match_reasons"]

            # Validate data types
            logger.info(f"🔍 [{thread_id}] Starting data type validation for {len(companies)} companies")
            validated_companies = []
            for company in companies:
                if validate_llm_company_data_types(company, thread_id):
                    validated_companies.append(company)
                else:
                    logger.warning(f"[{thread_id}] 🚫 Removed company '{company.get('name')}' due to invalid data types")

            companies = validated_companies
            logger.info(f"✅ [{thread_id}] Data type validation complete: {len(companies)} companies passed validation")

            return companies[:limit]
        else:
            logger.error(f"❌ [{thread_id}] No JSON array found in LLM response")
            logger.error(f"❌ [{thread_id}] Raw LLM response: {content[:500]}...")

    except AttributeError as e:
        logger.error(f"❌ [{thread_id}] Grounding configuration error: {e}")
        return []

    except ValueError as e:
        logger.error(f"❌ [{thread_id}] Invalid model or config: {e}")
        return []

    except Exception as e:
        logger.error(f"❌ [{thread_id}] Grounded search failed: {e}")
        logger.error(f"❌ [{thread_id}] Error type: {type(e).__name__}")
        return []

    return []


def validate_llm_company_data_types(company: Dict[str, Any], thread_id: str) -> bool:
    """
    Validate that LLM-generated company has correct data types.

    MOVED FROM legacy.py - Phase 6 refactor
    """
    company_name = company.get("name", "unknown")

    size_field = company.get("size")
    if size_field is not None and not isinstance(size_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid size type: {type(size_field)} (expected str)")
        return False

    employee_count = company.get("employee_count")
    if employee_count is not None and not isinstance(employee_count, (int, float)):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid employee_count type: {type(employee_count)} (expected number)")
        return False

    location_field = company.get("location")
    if location_field is not None and not isinstance(location_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid location type: {type(location_field)} (expected str)")
        return False

    company_type_field = company.get("company_type")
    if company_type_field is not None and not isinstance(company_type_field, str):
        logger.warning(f"[{thread_id}] ❌ Company '{company_name}' has invalid company_type type: {type(company_type_field)} (expected str)")
        return False

    logger.debug(f"[{thread_id}] ✅ Company '{company_name}' passed data type validation")
    return True


# Backward compatibility aliases
_llm_generate_companies = llm_generate_companies
_validate_llm_company_data_types = validate_llm_company_data_types
