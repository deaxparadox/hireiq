# backend/graph/nodes/normalization/normalization_enrichment.py
"""
Cross-industry enrichment functions.

Handles:
- Profession to industry mapping
- Industry to related industries
- Education to career paths
"""

import logging
from typing import Dict, Any, Optional
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)


async def apply_cross_industry_enrichments(field_name: str, normalized_value: str, context: Dict, thread_id: str) -> Optional[Dict[str, Any]]:
    """
    Apply cross-industry enrichments based on profession-to-industry mappings.

    This follows Claude 4.5's architecture:
    - Normalization enriches the state with cross-industry data
    - Search reads the enriched state (doesn't load files directly)
    """
    try:
        from ontologies.schema_manager import get_cached_cross_industry_schema_manager

        cross_industry_manager = get_cached_cross_industry_schema_manager()

        # Handle current_role enrichment
        if field_name == "current_role" and normalized_value:
            return await enrich_profession_with_industries(normalized_value, cross_industry_manager, thread_id)

        # Handle target_industry enrichment
        elif field_name == "target_industry" and normalized_value:
            return await enrich_industry_with_related(normalized_value, cross_industry_manager, thread_id)

        # Future: Add education enrichment
        elif field_name == "education" and normalized_value:
            return await enrich_education_with_career_paths(normalized_value, cross_industry_manager, thread_id)

        return None

    except (ImportError, AttributeError, KeyError, TypeError, ValueError, PostgrestAPIError) as e:
        # TD1-2: Cross-industry enrichment is best-effort; suppress expected dependency/shape failures.
        logger.error(f"[{thread_id}] Error in cross-industry enrichment for {field_name}: {e}")
        return None


async def enrich_profession_with_industries(profession_canonical: str, cross_industry_manager, thread_id: str) -> Optional[Dict[str, Any]]:
    """
    Enrich profession with industry distribution data.

    Returns:
    {
        "industries_to_search": [
            {"name": "Manufacturing", "weight": 0.35, "type": "primary"},
            {"name": "Specialized Design Services", "weight": 0.25, "type": "primary"},
            ...
        ]
    }
    """
    try:
        # Get profession industry data from profession_to_industries.json
        profession_industry_data = cross_industry_manager.get_profession_industry_data(profession_canonical)

        if not profession_industry_data:
            logger.debug(f"[{thread_id}] No cross-industry data found for profession: {profession_canonical}")
            return None

        # Flatten the primary_industries[] and secondary_industries[] structure
        flattened_industries = cross_industry_manager.flatten_industry_data_for_search(profession_industry_data)

        if not flattened_industries:
            return None

        logger.info(f"[{thread_id}] Profession '{profession_canonical}' -> {len(flattened_industries)} industries for cross-industry search")

        return {
            "industries_to_search": flattened_industries
        }

    except (AttributeError, KeyError, TypeError, ValueError, PostgrestAPIError) as e:
        # TD1-2: Cross-industry enrichment is best-effort; suppress expected shape failures.
        logger.error(f"[{thread_id}] Error enriching profession '{profession_canonical}' with industries: {e}")
        return None


async def enrich_industry_with_related(industry_canonical: str, cross_industry_manager, thread_id: str) -> Optional[Dict[str, Any]]:
    """
    Enrich target_industry with related industries where this work happens.

    Returns:
    {
        "related_industries": ["Manufacturing", "Specialized Design Services", "Technology"]
    }
    """
    try:
        # Get related industries from industries.json subcategories
        related_industries = cross_industry_manager.get_industry_related_industries(industry_canonical)

        if len(related_industries) <= 1:  # Only the original industry
            logger.debug(f"[{thread_id}] No related industries found for: {industry_canonical}")
            return None

        logger.info(f"[{thread_id}] Industry '{industry_canonical}' -> {len(related_industries)} related industries")

        return {
            "related_industries": related_industries
        }

    except (AttributeError, KeyError, TypeError, ValueError, PostgrestAPIError) as e:
        # TD1-2: Cross-industry enrichment is best-effort; suppress expected shape failures.
        logger.error(f"[{thread_id}] Error enriching industry '{industry_canonical}' with related industries: {e}")
        return None


async def enrich_education_with_career_paths(education_canonical: str, cross_industry_manager, thread_id: str) -> Optional[Dict[str, Any]]:
    """
    Future: Enrich education with typical professions and industries.

    This would use education_to_professions.json and education_to_industries.json
    """
    # Deferred: education→profession enrichment (not required for current pipeline)
    logger.debug(f"[{thread_id}] Education enrichment not yet implemented for: {education_canonical}")
    return None


__all__ = [
    'apply_cross_industry_enrichments',
    'enrich_profession_with_industries',
    'enrich_industry_with_related',
    'enrich_education_with_career_paths',
]
