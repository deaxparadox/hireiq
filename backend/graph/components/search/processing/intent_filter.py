# backend/graph/nodes/search/processing/intent_filter.py
"""
Intent-Based Post-Retrieval Verification

This module implements ChatGPT/Claude-inspired post-retrieval filtering
to verify that search results actually match the user's intent.

Key insight: Even with intent-aware prompts, LLMs can sometimes return
companies that "use" a technology rather than "produce" it. This filter
acts as a second verification layer.

Example:
- User searches: "semiconductor companies"
- LLM returns: Intel, NVIDIA, Dell, Qualcomm
- Filter removes: Dell (uses semiconductors but makes computers)
- Final result: Intel, NVIDIA, Qualcomm

Created: 2025-11-30
"""

import logging
from typing import Dict, List, Any, Optional, Tuple

import httpx
logger = logging.getLogger(__name__)


# Known technology producers vs users (cache for common cases)
# This avoids LLM calls for well-known companies
KNOWN_PRODUCERS = {
    "semiconductor": {
        "producers": [
            "tsmc", "intel", "nvidia", "amd", "qualcomm", "broadcom",
            "micron", "texas instruments", "samsung semiconductor",
            "infineon", "nxp", "stmicroelectronics", "analog devices",
            "marvell", "on semiconductor", "skyworks", "microchip"
        ],
        "users": [
            "dell", "lenovo", "hp", "cisco", "apple", "microsoft",
            "amazon", "google", "facebook", "meta"
        ]
    },
    "ai": {
        "producers": [
            "openai", "anthropic", "deepmind", "google deepmind",
            "hugging face", "cohere", "stability ai", "mistral",
            "inflection", "character.ai", "midjourney"
        ],
        "users": [
            "salesforce", "adobe", "sap", "oracle", "ibm",
            "accenture", "infosys", "tcs", "wipro"
        ]
    },
    "fintech": {
        "producers": [
            "stripe", "adyen", "plaid", "revolut", "nubank",
            "square", "block", "paypal", "klarna", "affirm",
            "checkout.com", "brex", "ramp", "chime"
        ],
        "users": [
            "chase", "jpmorgan", "wells fargo", "bank of america",
            "citibank", "ing", "abn amro", "deutsche bank", "hsbc"
        ]
    }
}


def _quick_intent_check(
    company_name: str,
    raw_term: str
) -> Optional[str]:
    """
    Quick check using known producer/user lists.
    Returns 'producer', 'user', or None (unknown).
    """
    term_lower = raw_term.lower()
    name_lower = company_name.lower()

    # Find matching category
    for category, data in KNOWN_PRODUCERS.items():
        if category in term_lower or term_lower in category:
            # Check producers
            for producer in data["producers"]:
                if producer in name_lower or name_lower in producer:
                    return "producer"
            # Check users
            for user in data["users"]:
                if user in name_lower or name_lower in user:
                    return "user"

    return None


async def verify_company_intent(
    company: Dict[str, Any],
    raw_term: str,
    llm_client: Any = None,
    thread_id: str = "unknown"
) -> Tuple[bool, str, float]:
    """
    Verify that a company's PRIMARY business matches the user's search intent.

    This is the core verification function that determines if a company
    should be included in results.

    Args:
        company: Company dictionary with name, description, industry
        raw_term: What the user searched for (e.g., "semiconductor")
        llm_client: Optional LLM client for verification
        thread_id: For logging

    Returns:
        Tuple of (should_include, match_type, confidence)
        - should_include: True if company should be in results
        - match_type: "producer", "user", "unclear"
        - confidence: 0.0 to 1.0
    """
    company_name = company.get("name", "Unknown")
    company_description = company.get("description", "")
    company_industry = company.get("industry", "")

    # Step 1: Quick check with known lists
    quick_result = _quick_intent_check(company_name, raw_term)
    if quick_result == "producer":
        logger.debug(f"[{thread_id}] Quick check: '{company_name}' is a known {raw_term} producer")
        return (True, "producer", 0.95)
    elif quick_result == "user":
        logger.info(f"[{thread_id}] Quick check: '{company_name}' is a known {raw_term} user (filtering out)")
        return (False, "user", 0.95)

    # Step 2: Check if the raw term appears in company name/industry
    term_lower = raw_term.lower()
    if term_lower in company_name.lower():
        logger.debug(f"[{thread_id}] Name match: '{company_name}' contains '{raw_term}'")
        return (True, "producer", 0.85)

    if term_lower in company_industry.lower():
        logger.debug(f"[{thread_id}] Industry match: '{company_name}' industry '{company_industry}' contains '{raw_term}'")
        return (True, "producer", 0.80)

    # Step 3: Check description for producer signals
    desc_lower = company_description.lower()
    producer_signals = [
        "manufactures", "designs", "develops", "produces", "creates",
        "pioneers", "specializes in", "leading provider of", "maker of",
        "builds", "invents", "engineers"
    ]
    user_signals = [
        "uses", "utilizes", "leverages", "integrates", "adopts",
        "deploys", "implements", "powered by"
    ]

    # Count signals
    producer_count = sum(1 for signal in producer_signals if signal in desc_lower)
    user_count = sum(1 for signal in user_signals if signal in desc_lower)

    # Check if term is in description with producer signals
    if term_lower in desc_lower:
        if producer_count > user_count:
            logger.debug(f"[{thread_id}] Description analysis: '{company_name}' appears to produce {raw_term}")
            return (True, "producer", 0.75)
        elif user_count > producer_count:
            logger.info(f"[{thread_id}] Description analysis: '{company_name}' appears to use {raw_term} (filtering)")
            return (False, "user", 0.70)

    # Step 4: LLM verification (if available and needed)
    if llm_client and company_description:
        try:
            result = await _llm_verify_intent(
                company_name, company_description, raw_term, llm_client, thread_id
            )
            return result
        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; LLM verification is best-effort.
            logger.warning(f"[{thread_id}] LLM verification failed for '{company_name}': {e}")

    # Default: Include but with low confidence (let the user decide)
    logger.debug(f"[{thread_id}] Unclear intent for '{company_name}', including with low confidence")
    return (True, "unclear", 0.50)


async def _llm_verify_intent(
    company_name: str,
    description: str,
    raw_term: str,
    llm_client: Any,
    thread_id: str
) -> Tuple[bool, str, float]:
    """
    Use LLM to verify if company's PRIMARY business is the searched term.

    This is more expensive but more accurate for edge cases.
    """
    prompt = f"""Determine if {raw_term} is this company's PRIMARY business.

Company: {company_name}
Description: {description}

Question: Is {raw_term} this company's PRIMARY business identity, or do they merely USE it?

Rules:
- "PRIMARY" = {raw_term} is what they ARE (core business, identity)
- "USER" = They USE {raw_term} but their core business is something else
- "UNCLEAR" = Not enough information

Examples:
- Intel + semiconductor → PRIMARY (they design/make chips)
- Dell + semiconductor → USER (they make computers using chips)
- OpenAI + AI → PRIMARY (AI is their identity)
- Salesforce + AI → USER (CRM company that added AI features)

Answer with ONE word: PRIMARY, USER, or UNCLEAR"""

    try:
        response = await llm_client.ainvoke(prompt)
        result = response.content.strip().upper() if hasattr(response, 'content') else str(response).strip().upper()

        if "PRIMARY" in result:
            logger.info(f"[{thread_id}] LLM verified: '{company_name}' PRIMARY business is {raw_term}")
            return (True, "producer", 0.90)
        elif "USER" in result:
            logger.info(f"[{thread_id}] LLM verified: '{company_name}' merely USES {raw_term} (filtering)")
            return (False, "user", 0.90)
        else:
            logger.debug(f"[{thread_id}] LLM unclear for '{company_name}', including")
            return (True, "unclear", 0.60)

    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; LLM verification errors are best-effort.
        logger.warning(f"[{thread_id}] LLM verification error: {e}")
        return (True, "unclear", 0.50)


async def filter_by_intent(
    companies: List[Dict[str, Any]],
    raw_term: str,
    llm_client: Any = None,
    thread_id: str = "unknown",
    use_llm_verification: bool = False,
    max_llm_verifications: int = 5
) -> List[Dict[str, Any]]:
    """
    Filter companies to only include those whose PRIMARY business matches the search term.

    This is the main entry point for intent filtering.

    Args:
        companies: List of company dictionaries
        raw_term: User's raw search term (e.g., "semiconductor")
        llm_client: Optional LLM client for verification
        thread_id: For logging
        use_llm_verification: Whether to use LLM for unclear cases
        max_llm_verifications: Max LLM calls to make (for cost control)

    Returns:
        Filtered list of companies with intent_match metadata added
    """
    if not companies:
        return []

    if not raw_term:
        logger.warning(f"[{thread_id}] No raw_term provided, skipping intent filter")
        return companies

    logger.info(f"[{thread_id}] 🎯 Intent filter: Verifying {len(companies)} companies match '{raw_term}'")

    # FIX (2024-12-03): Separate LLM-generated from database companies
    # Modern 2025 best practice: Treat LLM outputs as provisional but already validated
    llm_companies = [c for c in companies if c.get("source") == "llm"]
    db_companies = [c for c in companies if c.get("source") != "llm"]

    logger.info(f"[{thread_id}] Companies breakdown: {len(db_companies)} from DB, {len(llm_companies)} from LLM")

    verified = []
    filtered_out = []
    llm_calls_made = 0

    # CRITICAL FIX: Do NOT skip intent filter for LLM companies
    # The LLM generation prompt is good but Gemini doesn't always follow it correctly
    # We need to validate ALL companies to catch irrelevant ones like "Booking.com" for "fintech"

    # Combine all companies for filtering
    all_companies = db_companies + llm_companies

    # Apply intent filter to ALL companies
    for company in all_companies:
        # Decide whether to use LLM for this company
        use_llm_for_this = (
            use_llm_verification and
            llm_client and
            llm_calls_made < max_llm_verifications
        )

        should_include, match_type, confidence = await verify_company_intent(
            company=company,
            raw_term=raw_term,
            llm_client=llm_client if use_llm_for_this else None,
            thread_id=thread_id
        )

        if use_llm_for_this and match_type != "unclear":
            llm_calls_made += 1

        # Add metadata to company
        company["intent_match"] = match_type
        company["intent_confidence"] = confidence

        if should_include:
            verified.append(company)
        else:
            filtered_out.append(company)

    # Log summary
    if filtered_out:
        filtered_names = [c.get("name", "Unknown") for c in filtered_out]
        logger.info(f"[{thread_id}] 🚫 Intent filter removed {len(filtered_out)} companies: {filtered_names}")

    logger.info(f"[{thread_id}] ✅ Intent filter: {len(verified)}/{len(companies)} companies passed ({len(filtered_out)} removed)")

    return verified


def calculate_concept_match_rate(
    companies: List[Dict[str, Any]],
    raw_term: str
) -> float:
    """
    Calculate what percentage of companies match the user's specific concept.

    This is used for telemetry and alerting.

    Args:
        companies: List of company dictionaries with intent_match metadata
        raw_term: User's raw search term

    Returns:
        Match rate from 0.0 to 1.0
    """
    if not companies:
        return 0.0

    producer_count = sum(
        1 for c in companies
        if c.get("intent_match") == "producer"
    )

    return producer_count / len(companies)


__all__ = [
    "filter_by_intent",
    "verify_company_intent",
    "calculate_concept_match_rate"
]
