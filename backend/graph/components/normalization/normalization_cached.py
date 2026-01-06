# backend/graph/nodes/normalization/normalization_cached.py
"""
High-performance cached normalization using pre-loaded ontologies.

Handles:
- Fast industry/education/profession lookups
- Batch processing with cached data
- Location normalization via LocationSchemaManager
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


def _get_cached_ontologies():
    """Get cached ontology data for high-performance access"""
    try:
        from core.ontology_cache import get_ontology_cache
        return get_ontology_cache()
    except Exception as e:
        logger.warning(f"Cached ontologies not available: {e} - using fallback")
        return None


async def process_cached_batch(field_batch: Dict[str, Any], ontology_cache, thread_id: str) -> Dict[str, Dict[str, Any]]:
    """High-performance batch processing using cached ontologies"""

    logger.info(f"BATCH DEBUG: Processing {len(field_batch)} fields: {list(field_batch.keys())}")
    batch_results = {}

    # Pre-load all cached taxonomies once for the entire batch
    industry_taxonomy = ontology_cache.get_industry_taxonomy()
    education_taxonomy = ontology_cache.get_education_taxonomy()
    profession_taxonomy = ontology_cache.get_profession_taxonomy()
    industries = industry_taxonomy.get('industries', {})
    education_fields = education_taxonomy.get('fields', {})
    professions = profession_taxonomy.get('professions', {})

    # Process all fields in the batch with pre-loaded data
    for field_name, field_value in field_batch.items():
        try:
            field_value_lower = str(field_value).lower().strip()

            # Fast lookup using pre-loaded taxonomies
            if field_name in ["target_industry", "industry"]:
                result = fast_industry_lookup(field_value_lower, field_value, industries)
            elif field_name in ["education", "degree"]:
                result = fast_education_lookup(field_value_lower, field_value, education_fields)
            elif field_name in ["profession", "job_title", "role", "target_role"]:
                result = fast_profession_lookup(field_value_lower, field_value, professions)
            elif field_name == "location":
                # LOCATION FIX: Use ontology-based location normalization
                logger.info(f"BATCH DEBUG: Processing location field '{field_value}' -> '{field_value_lower}'")
                result = await cached_location_normalization(field_value_lower, field_value, ontology_cache)
                logger.info(f"BATCH DEBUG: Location normalization result: {result}")
            else:
                result = {"success": False, "reason": "No batch processing for field type"}

            if not result.get("success"):
                # Fallback to individual processing
                result = {
                    "success": True,
                    "normalized_value": field_value,
                    "confidence": 0.6,
                    "metadata": {"method": "batch_fallback_preservation"}
                }

            batch_results[field_name] = result

        except Exception as e:
            logger.debug(f"[{thread_id}] Batch processing failed for {field_name}: {e}")
            batch_results[field_name] = {
                "success": True,
                "normalized_value": field_value,
                "confidence": 0.5,
                "metadata": {"method": "batch_error_fallback", "error": str(e)}
            }

    return batch_results


def fast_industry_lookup(field_value_lower: str, original_value: Any, industries: Dict[str, Any]) -> Dict[str, Any]:
    """Fast industry lookup using pre-loaded taxonomy data"""

    # Direct exact match
    for industry_key, industry_data in industries.items():
        canonical_name = industry_data.get('canonical_name', '')
        synonyms = industry_data.get('synonyms', [])

        # Direct key hit (user gives "finance_insurance" or "finance insurance")
        if field_value_lower.replace(" ", "_") == industry_key or field_value_lower.replace("_", " ") == industry_key.replace("_", " "):
            naics_codes = industry_data.get('naics_codes', [])
            nace_codes = industry_data.get('nace_codes', [])
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": industry_key,  # From dict key, NOT computed
                "confidence": 0.98,
                "metadata": {
                    "method": "fast_industry_key_hit",
                    "naics_code": naics_codes[0] if naics_codes else None,
                    "nace_code": nace_codes[0] if nace_codes else None,
                    "synonyms": synonyms
                }
            }

        if canonical_name.lower() == field_value_lower:
            # Safely get first element of naics_codes/nace_codes, handling empty lists
            naics_codes = industry_data.get('naics_codes', [])
            nace_codes = industry_data.get('nace_codes', [])
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": industry_key,  # From dict key, NOT computed
                "confidence": 0.95,
                "metadata": {
                    "method": "fast_industry_exact",
                    "naics_code": naics_codes[0] if naics_codes else None,
                    "nace_code": nace_codes[0] if nace_codes else None,
                    "synonyms": synonyms  # Include synonyms for query-time expansion
                }
            }

        # Check synonyms
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "normalized_key": industry_key,  # From dict key, NOT computed
                    "confidence": 0.90,
                    "metadata": {
                        "method": "fast_industry_synonym",
                        "matched_synonym": synonym,
                        "synonyms": synonyms  # Include synonyms for query-time expansion
                    }
                }

    return {
        "success": False,
        "normalized_value": original_value,  # Preserve original value when no match
        "normalized_key": None,  # No key found
        "confidence": 0.5,
        "metadata": {"method": "fast_industry_fallback", "reason": "No fast industry match found"}
    }


def fast_education_lookup(field_value_lower: str, original_value: Any, education_fields: Dict[str, Any]) -> Dict[str, Any]:
    """Fast education lookup using pre-loaded taxonomy data"""

    # Direct exact match
    for field_key, field_data in education_fields.items():
        canonical_name = field_data.get('canonical_name', '')
        synonyms = field_data.get('synonyms', [])

        # Direct key hit (user gives "computer_science" or "computer science")
        if field_value_lower.replace(" ", "_") == field_key or field_value_lower.replace("_", " ") == field_key.replace("_", " "):
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": field_key,  # From dict key, NOT computed
                "confidence": 0.98,
                "metadata": {
                    "method": "fast_education_key_hit",
                    "isced_code": field_data.get('isced_code')
                }
            }

        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": field_key,  # From dict key, NOT computed
                "confidence": 0.95,
                "metadata": {
                    "method": "fast_education_exact",
                    "isced_code": field_data.get('isced_code')
                }
            }

        # Check synonyms
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "normalized_key": field_key,  # From dict key, NOT computed
                    "confidence": 0.90,
                    "metadata": {
                        "method": "fast_education_synonym",
                        "matched_synonym": synonym
                    }
                }

    return {
        "success": False,
        "normalized_value": original_value,  # Preserve original value when no match
        "normalized_key": None,  # No key found
        "confidence": 0.5,
        "metadata": {"method": "fast_education_fallback", "reason": "No fast education match found"}
    }


def fast_profession_lookup(field_value_lower: str, original_value: Any, professions: Dict[str, Any]) -> Dict[str, Any]:
    """Fast profession lookup using pre-loaded taxonomy data"""

    # Direct exact match
    for profession_key, profession_data in professions.items():
        canonical_name = profession_data.get('canonical_name', '')
        synonyms = profession_data.get('synonyms', [])

        # Direct key hit (user gives "software_developer" or "software developer")
        if field_value_lower.replace(" ", "_") == profession_key or field_value_lower.replace("_", " ") == profession_key.replace("_", " "):
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": profession_key,  # From dict key, NOT computed
                "confidence": 0.98,
                "metadata": {
                    "method": "fast_profession_key_hit",
                    "isco_major_group": profession_data.get('isco_major_group'),
                    "isco_minor_group": profession_data.get('isco_minor_group')
                }
            }

        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": profession_key,  # From dict key, NOT computed
                "confidence": 0.95,
                "metadata": {
                    "method": "fast_profession_exact",
                    "isco_major_group": profession_data.get('isco_major_group'),
                    "isco_minor_group": profession_data.get('isco_minor_group')
                }
            }

        # Check synonyms
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "normalized_key": profession_key,  # From dict key, NOT computed
                    "confidence": 0.90,
                    "metadata": {
                        "method": "fast_profession_synonym",
                        "matched_synonym": synonym
                    }
                }

    return {
        "success": False,
        "normalized_value": original_value,  # Preserve original value when no match
        "normalized_key": None,  # No key found
        "confidence": 0.5,
        "metadata": {"method": "fast_profession_fallback", "reason": "No fast profession match found"}
    }


async def cached_location_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast location normalization using LocationSchemaManager"""

    logger.info(f"LOCATION DEBUG: Starting normalization for '{original_value}' -> '{field_value_lower}'")
    try:
        # Import location schema manager
        from ontologies.schema_manager import get_cached_location_schema_manager, LocationNormalizationResult

        # Get location schema manager (with cache if available)
        location_schema = get_cached_location_schema_manager()

        # Normalize using comprehensive schema
        logger.info(f"LOCATION DEBUG: About to call location_schema.normalize('{str(original_value)}')")
        result: LocationNormalizationResult = location_schema.normalize(str(original_value))

        logger.info(f"LOCATION DEBUG: Raw result - confidence: {result.confidence}, method: {result.method}, locations: {result.normalized_locations}")
        logger.info(f"LOCATION NORMALIZATION: '{original_value}' -> {len(result.normalized_locations)} locations, confidence: {result.confidence:.2f}, method: {result.method}")
        logger.info(f"Normalized locations: {result.normalized_locations[:3]}{'...' if len(result.normalized_locations) > 3 else ''}")

        if result.confidence >= 0.6:
            # For single location results, use the first normalized location
            # For multi-location results (like country searches), store as list for search node
            if len(result.normalized_locations) == 1:
                normalized_value = result.normalized_locations[0]
            elif len(result.normalized_locations) > 1:
                # For multi-location (like "Netherlands"), store list for search filtering
                normalized_value = result.normalized_locations
            else:
                # Handle remote/no-location-filter cases
                if result.metadata and result.metadata.get('no_location_filter'):
                    normalized_value = None  # No location filtering needed
                else:
                    normalized_value = str(original_value).title()

            # CRITICAL FIX: Use region_key directly from normalization result
            # Cities use city key (London → london)
            # Countries use country key (Netherlands → netherlands)
            # Remote/global → None (work_mode, not location anchor)
            # Only ontology-approved values become anchor keys
            location_key = None
            if result.metadata and result.metadata.get('no_location_filter'):
                # Remote/global is work_mode, NOT a location anchor
                location_key = None
                logger.info(f"LOCATION KEY: '{original_value}' -> None (remote/global is work_mode, not location anchor)")
            elif result.region_key:
                # Use the ontology key directly (e.g., 'london', 'silicon_valley', 'united_kingdom')
                location_key = result.region_key
                logger.info(f"LOCATION KEY: '{original_value}' -> key='{location_key}' (region_key from ontology, region_type={result.region_type})")
            elif result.country:
                # Fallback: derive key from country name (for backwards compatibility)
                location_key = result.country.lower().replace(" ", "_").replace("-", "_")
                logger.info(f"LOCATION KEY: '{original_value}' -> key='{location_key}' (fallback from country={result.country})")
            elif result.normalized_locations:
                # Ontology matched but no region_key or country - use first normalized location
                first_loc = result.normalized_locations[0] if isinstance(result.normalized_locations, list) else result.normalized_locations
                location_key = str(first_loc).lower().replace(" ", "_").replace("-", "_")
                logger.info(f"LOCATION KEY: '{original_value}' -> key='{location_key}' (from normalized_locations, no region_key)")

            return {
                "success": True,
                "normalized_value": normalized_value,
                "normalized_key": location_key,  # ADDED: Location anchor key
                "confidence": result.confidence,
                "metadata": {
                    "method": f"location_schema_{result.method}",
                    "region_type": result.region_type,
                    "country": result.country,
                    "synonyms": result.synonyms,
                    "original_locations_count": len(result.normalized_locations),
                    "no_location_filter": result.metadata.get('no_location_filter', False) if result.metadata else False
                }
            }

        # Fallback: ontology didn't match - do NOT create anchor key
        # Unknown terms should not become anchor keys (closed set principle)
        logger.info(f"LOCATION KEY (fallback): '{original_value}' -> None (ontology miss, not a valid anchor)")
        return {
            "success": True,
            "normalized_value": str(original_value).title(),
            "normalized_key": None,  # No anchor key - ontology miss
            "confidence": 0.5,
            "metadata": {
                "method": "location_fallback_title_case",
                "rejected_reason": "ontology_miss"
            }
        }

    except Exception as e:
        logger.error(f"Location normalization error: {e}")
        # Error: do NOT create anchor key
        return {
            "success": True,
            "normalized_value": str(original_value).title() if original_value else None,
            "normalized_key": None,  # No anchor key on error
            "confidence": 0.3,
            "metadata": {
                "method": "location_error_fallback",
                "error": str(e),
                "rejected_reason": "normalization_error"
            }
        }


async def cached_industry_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast industry normalization using cached taxonomy"""

    industry_taxonomy = ontology_cache.get_industry_taxonomy()
    industries = industry_taxonomy.get('industries', {})

    # Direct exact match
    for industry_key, industry_data in industries.items():
        canonical_name = industry_data.get('canonical_name', '')
        synonyms = industry_data.get('synonyms', [])

        # Direct key hit (user gives "finance_insurance" or "finance insurance")
        if field_value_lower.replace(" ", "_") == industry_key or field_value_lower.replace("_", " ") == industry_key.replace("_", " "):
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": industry_key,  # From dict key, NOT computed
                "confidence": 0.98,
                "metadata": {
                    "method": "cached_industry_key_hit",
                    "naics_code": industry_data.get('naics_codes', [])[0] if industry_data.get('naics_codes') else None,
                    "nace_code": industry_data.get('nace_codes', [])[0] if industry_data.get('nace_codes') else None
                }
            }

        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": industry_key,  # From dict key, NOT computed
                "confidence": 0.95,
                "metadata": {
                    "method": "cached_industry_exact",
                    # Safe array access: check if list has elements before indexing
                    "naics_code": industry_data.get('naics_codes', [])[0] if industry_data.get('naics_codes') else None,
                    "nace_code": industry_data.get('nace_codes', [])[0] if industry_data.get('nace_codes') else None
                }
            }

        # Check synonyms
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "normalized_key": industry_key,  # From dict key, NOT computed
                    "confidence": 0.90,
                    "metadata": {
                        "method": "cached_industry_synonym",
                        "matched_synonym": synonym
                    }
                }

    return {"success": False, "normalized_key": None, "reason": "No cached industry match found"}


async def cached_education_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast education normalization using cached taxonomy"""

    education_taxonomy = ontology_cache.get_education_taxonomy()
    fields = education_taxonomy.get('fields', {})

    # Direct exact match
    for field_key, field_data in fields.items():
        canonical_name = field_data.get('canonical_name', '')
        synonyms = field_data.get('synonyms', [])

        # Direct key hit (user gives "computer_science" or "computer science")
        if field_value_lower.replace(" ", "_") == field_key or field_value_lower.replace("_", " ") == field_key.replace("_", " "):
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": field_key,  # From dict key, NOT computed
                "confidence": 0.98,
                "metadata": {
                    "method": "cached_education_key_hit",
                    "isced_code": field_data.get('isced_code')
                }
            }

        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": field_key,  # From dict key, NOT computed
                "confidence": 0.95,
                "metadata": {
                    "method": "cached_education_exact",
                    "isced_code": field_data.get('isced_code')
                }
            }

        # Check synonyms
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "normalized_key": field_key,  # From dict key, NOT computed
                    "confidence": 0.90,
                    "metadata": {
                        "method": "cached_education_synonym",
                        "matched_synonym": synonym
                    }
                }

    return {"success": False, "normalized_key": None, "reason": "No cached education match found"}


async def cached_profession_normalization(field_value_lower: str, original_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast profession normalization using cached taxonomy"""

    profession_taxonomy = ontology_cache.get_profession_taxonomy()
    professions = profession_taxonomy.get('professions', {})

    # Direct exact match
    for profession_key, profession_data in professions.items():
        canonical_name = profession_data.get('canonical_name', '')
        synonyms = profession_data.get('synonyms', [])

        # Direct key hit (user gives "software_developer" or "software developer")
        if field_value_lower.replace(" ", "_") == profession_key or field_value_lower.replace("_", " ") == profession_key.replace("_", " "):
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": profession_key,  # From dict key, NOT computed
                "confidence": 0.98,
                "metadata": {
                    "method": "cached_profession_key_hit",
                    "isco_major_group": profession_data.get('isco_major_group'),
                    "isco_minor_group": profession_data.get('isco_minor_group')
                }
            }

        if canonical_name.lower() == field_value_lower:
            return {
                "success": True,
                "normalized_value": canonical_name,
                "normalized_key": profession_key,  # From dict key, NOT computed
                "confidence": 0.95,
                "metadata": {
                    "method": "cached_profession_exact",
                    "isco_major_group": profession_data.get('isco_major_group'),
                    "isco_minor_group": profession_data.get('isco_minor_group')
                }
            }

        # Check synonyms
        for synonym in synonyms:
            if synonym.lower() == field_value_lower:
                return {
                    "success": True,
                    "normalized_value": canonical_name,
                    "normalized_key": profession_key,  # From dict key, NOT computed
                    "confidence": 0.90,
                    "metadata": {
                        "method": "cached_profession_synonym",
                        "matched_synonym": synonym
                    }
                }

    return {"success": False, "normalized_key": None, "reason": "No cached profession match found"}


async def cached_skills_normalization(field_value: Any, ontology_cache) -> Dict[str, Any]:
    """Fast skills normalization using cached data"""

    # Extract skills from various formats
    if isinstance(field_value, str):
        skills = [skill.strip() for skill in field_value.split(',')]
    elif isinstance(field_value, list):
        skills = [str(skill).strip() for skill in field_value]
    else:
        skills = [str(field_value)]

    # Basic skill normalization (can be expanded with cached skills taxonomy)
    skill_mappings = {
        "js": "JavaScript",
        "ts": "TypeScript",
        "py": "Python",
        "react.js": "React",
        "node.js": "Node.js",
        "ml": "Machine Learning",
        "ai": "Artificial Intelligence"
    }

    normalized_skills = []
    for skill in skills:
        skill_lower = skill.lower()
        normalized_skill = skill_mappings.get(skill_lower, skill.title())
        normalized_skills.append(normalized_skill)

    return {
        "success": True,
        "normalized_value": normalized_skills,
        "confidence": 0.85,
        "metadata": {"method": "cached_skills_normalization", "original_count": len(skills)}
    }


async def cached_normalization(field_name: str, field_value: Any, ontology_cache, thread_id: str) -> Dict[str, Any]:
    """High-performance normalization using pre-loaded ontology cache"""

    try:
        field_value_str = str(field_value).lower().strip()

        # Handle different field types with cached data
        if field_name == "target_industry" or field_name == "industry":
            return await cached_industry_normalization(field_value_str, field_value, ontology_cache)
        elif field_name == "education" or field_name == "degree":
            return await cached_education_normalization(field_value_str, field_value, ontology_cache)
        elif field_name in ["profession", "job_title", "role", "target_role"]:
            return await cached_profession_normalization(field_value_str, field_value, ontology_cache)
        elif field_name == "location":
            return await cached_location_normalization(field_value_str, field_value, ontology_cache)
        elif field_name == "skills":
            return await cached_skills_normalization(field_value, ontology_cache)
        else:
            # Generic cached normalization
            return {
                "success": False,
                "normalized_value": field_value,  # Preserve original value
                "confidence": 0.5,
                "metadata": {"method": "cached_fallback"},
                "reason": "No cached normalization for field type"
            }

    except Exception as e:
        logger.debug(f"[{thread_id}] Cached normalization failed: {e}")
        return {
            "success": False,
            "normalized_value": field_value,  # Preserve original value
            "confidence": 0.5,
            "metadata": {"method": "cached_error_fallback"},
            "reason": str(e)
        }


__all__ = [
    '_get_cached_ontologies',
    'process_cached_batch',
    'fast_industry_lookup',
    'fast_education_lookup',
    'fast_profession_lookup',
    'cached_location_normalization',
    'cached_industry_normalization',
    'cached_education_normalization',
    'cached_profession_normalization',
    'cached_skills_normalization',
    'cached_normalization',
]
