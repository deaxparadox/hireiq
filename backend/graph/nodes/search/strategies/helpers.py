# backend/graph/nodes/search/strategies/helpers.py
"""
Search Strategy Helper Functions

LLM-based helper functions for generating:
- Industry variations for fuzzy matching
- Semantic keywords for semantic search

EXTRACTED FROM: legacy.py (functions: _get_industry_variations, _generate_semantic_keywords)
"""

import json
import logging
import re
from typing import List

from core.llm import llm

logger = logging.getLogger(__name__)


async def get_industry_variations(industry: str) -> List[str]:
    """
    Generate industry variations using LLM.

    Generates alternative terms, synonyms, and related industries
    for broader matching when exact search fails.

    Example:
        "AI" → ["Artificial Intelligence", "Machine Learning", "Deep Learning", "AI/ML", "Neural Networks"]

    Args:
        industry: The industry term to generate variations for

    Returns:
        List of 5 industry variations (includes original if LLM fails)
    """
    try:
        prompt = f"""Generate 5 variations for the industry: "{industry}"

Example: "AI" → ["Artificial Intelligence", "Machine Learning", "Deep Learning", "AI/ML", "Neural Networks"]

Return ONLY a JSON array of variations."""

        response = await llm.ainvoke(prompt)
        content = response.content

        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            variations = json.loads(json_match.group())
            return variations[:5]

    except Exception as e:
        logger.warning(f"Failed to get variations for '{industry}': {e}")

    return [industry]


async def generate_semantic_keywords(industry: str) -> List[str]:
    """
    Generate semantic keywords for enhanced search.

    Creates a broader set of keywords including:
    - Related technologies
    - Business models
    - Applications
    - Similar industries

    Args:
        industry: The industry term to generate keywords for

    Returns:
        List of 8-10 semantic keywords (includes fallbacks if LLM fails)
    """
    try:
        prompt = f"""Generate semantic keywords related to "{industry}" for company search.

Include: related technologies, business models, applications, similar industries

Return ONLY a JSON array of 8-10 keywords."""

        response = await llm.ainvoke(prompt)
        content = response.content

        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            keywords = json.loads(json_match.group())
            return keywords[:10]

    except Exception as e:
        logger.warning(f"Failed to generate semantic keywords for '{industry}': {e}")

    return [industry, f"{industry} technology", f"{industry} solutions"]


__all__ = ["get_industry_variations", "generate_semantic_keywords"]
