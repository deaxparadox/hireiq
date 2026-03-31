# backend/graph/nodes/normalization/normalization_strategies.py
"""
Normalization strategy application and field processing.

Handles:
- Strategy batching and routing
- Single field normalization
- Enum/geographic/company/skills normalization
- Field validation
"""

import logging
from typing import Dict, Any, List

import httpx
from graph.components.normalization.normalization_types import (
    NORMALIZATION_STRATEGIES,
    FIELD_NORMALIZATION_RULES,
)
from graph.components.normalization.normalization_cached import (
    process_cached_batch,
    cached_normalization,
    cached_location_normalization,
)

logger = logging.getLogger(__name__)


def _get_schema_manager():
    """Get schema manager instance with cached data if available"""
    try:
        from ontologies.schema_manager import get_cached_schema_manager
        return get_cached_schema_manager()
    except ImportError:
        logger.warning("Schema manager not available - using fallback")
        try:
            # Final fallback to basic schema manager
            from ontologies.schema_manager import industry_schema
            return industry_schema
        except ImportError:
            return None


async def group_fields_by_strategy(extracted_fields: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Group fields by their primary normalization strategy for batch processing"""

    strategy_batches = {}

    for field_name, field_value in extracted_fields.items():
        if not field_value:  # Skip empty values
            continue

        # Get the primary strategy for this field
        field_rules = FIELD_NORMALIZATION_RULES.get(field_name, {})
        strategies = field_rules.get("strategies", ["fallback_preservation"])
        primary_strategy = strategies[0] if strategies else "fallback_preservation"

        # Group by strategy for batch processing
        if primary_strategy not in strategy_batches:
            strategy_batches[primary_strategy] = {}
        strategy_batches[primary_strategy][field_name] = field_value

    return strategy_batches


async def process_strategy_batch(strategy_name: str, field_batch: Dict[str, Any], context: Dict, schema_manager, thread_id: str) -> Dict[str, Dict[str, Any]]:
    """Process a batch of fields using the same normalization strategy"""

    batch_results = {}

    # Cached strategies can be processed more efficiently
    if strategy_name == "schema_exact" and context.get("ontology_cache"):
        batch_results = await process_cached_batch(field_batch, context["ontology_cache"], thread_id)
    else:
        # Process each field individually for other strategies
        for field_name, field_value in field_batch.items():
            try:
                result = await apply_normalization_strategy(
                    strategy_name, field_name, field_value, context, schema_manager, thread_id
                )
                batch_results[field_name] = result
            except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; batch normalization should degrade on expected transport/shape errors.
                logger.warning(f"[{thread_id}] Batch processing failed for {field_name}: {e}")
                batch_results[field_name] = {
                    "success": False,
                    "normalized_value": field_value,
                    "confidence": 0.5,
                    "metadata": {"method": "batch_fallback", "error": str(e)}
                }

    return batch_results


async def apply_normalization_strategy(strategy_name: str, field_name: str, field_value: Any, context: Dict, schema_manager, thread_id: str) -> Dict[str, Any]:
    """Apply a specific normalization strategy"""

    if strategy_name == "schema_exact":
        ontology_cache = context.get("ontology_cache")
        return await schema_exact_normalization(field_name, field_value, schema_manager, thread_id, ontology_cache)

    elif strategy_name == "schema_fuzzy":
        return await schema_fuzzy_normalization(field_name, field_value, schema_manager, thread_id)

    elif strategy_name == "llm_assisted":
        from graph.components.normalization.normalization_llm import llm_assisted_normalization
        return await llm_assisted_normalization(field_name, field_value, context, thread_id)

    elif strategy_name == "enum_normalization":
        return await enum_normalization(field_name, field_value, thread_id)

    elif strategy_name == "geographic_normalization":
        return await geographic_normalization(field_value, thread_id)

    elif strategy_name == "company_name_normalization":
        return await company_name_normalization(field_value, thread_id)

    elif strategy_name == "skills_normalization":
        return await skills_normalization(field_value, thread_id)

    elif strategy_name == "fallback_preservation":
        return await fallback_preservation(field_value, thread_id)

    else:
        raise ValueError(f"Unknown normalization strategy: {strategy_name}")


async def schema_exact_normalization(field_name: str, field_value: Any, schema_manager, thread_id: str, ontology_cache=None) -> Dict[str, Any]:
    """Exact schema-based normalization with cached ontologies and specificity preservation"""

    try:
        # Try cached normalization first for better performance
        if ontology_cache and ontology_cache.is_loaded():
            result = await cached_normalization(field_name, field_value, ontology_cache, thread_id)
            if result["success"]:
                return result

        # LOCATION FIELDS: Use location schema manager when cache is not available
        if field_name == "location":
            logger.info(f"[{thread_id}] Using location schema for field: {field_name}")
            return await cached_location_normalization(str(field_value).lower(), field_value, ontology_cache)

        # Fallback to schema manager for exact normalization (non-location fields)
        if hasattr(schema_manager, 'normalize'):
            normalization_result = schema_manager.normalize(str(field_value))

            # CRITICAL FIX: Check for over-generalization
            if field_name == "target_industry":
                original_lower = str(field_value).lower()
                normalized_lower = normalization_result.normalized.lower()

                # Detect over-generalization patterns
                specific_terms = ['fintech', 'healthtech', 'edtech', 'proptech', 'legaltech',
                                'insurtech', 'cleantech', 'regtech', 'foodtech', 'agtech']

                # If input was specific but result is generic "technology", reject
                if (any(term in original_lower for term in specific_terms) and
                    normalized_lower == 'technology'):
                    logger.info(f"[{thread_id}] Schema over-generalization detected: '{field_value}' -> '{normalization_result.normalized}' - Rejecting")
                    return {"success": False, "reason": "Schema over-generalization detected"}

            if normalization_result.confidence >= 0.9:  # High confidence threshold for exact match
                return {
                    "success": True,
                    "normalized_value": normalization_result.normalized,
                    "confidence": normalization_result.confidence,
                    "metadata": {
                        "method": normalization_result.method,
                        "gics_code": getattr(normalization_result, 'gics_code', None),
                        "synonyms": getattr(normalization_result, 'synonyms', [])
                    }
                }

        return {"success": False, "reason": "No exact schema match found"}

    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; schema exact normalization is best-effort.
        logger.debug(f"[{thread_id}] Schema exact normalization failed: {e}")
        return {"success": False, "reason": str(e)}


async def schema_fuzzy_normalization(field_name: str, field_value: Any, schema_manager, thread_id: str) -> Dict[str, Any]:
    """Fuzzy schema-based normalization with over-generalization protection"""

    try:
        if hasattr(schema_manager, 'normalize'):
            normalization_result = schema_manager.normalize(str(field_value))

            # CRITICAL FIX: Same over-generalization check for fuzzy matching
            if field_name == "target_industry":
                original_lower = str(field_value).lower()
                normalized_lower = normalization_result.normalized.lower()

                specific_terms = ['fintech', 'healthtech', 'edtech', 'proptech', 'legaltech',
                                'insurtech', 'cleantech', 'regtech', 'foodtech', 'agtech']

                if (any(term in original_lower for term in specific_terms) and
                    normalized_lower == 'technology'):
                    logger.info(f"[{thread_id}] Schema fuzzy over-generalization detected: '{field_value}' -> '{normalization_result.normalized}' - Rejecting")
                    return {"success": False, "reason": "Schema fuzzy over-generalization detected"}

            if normalization_result.confidence >= 0.7:  # Lower threshold for fuzzy
                return {
                    "success": True,
                    "normalized_value": normalization_result.normalized,
                    "confidence": normalization_result.confidence,
                    "metadata": {
                        "method": normalization_result.method,
                        "original_confidence": normalization_result.confidence
                    }
                }

        return {"success": False, "reason": "No fuzzy schema match found"}

    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; schema fuzzy normalization is best-effort.
        logger.debug(f"[{thread_id}] Schema fuzzy normalization failed: {e}")
        return {"success": False, "reason": str(e)}


async def enum_normalization(field_name: str, field_value: Any, thread_id: str) -> Dict[str, Any]:
    """Enumeration-based normalization"""

    enums = {
        "target_company_type": {
            "startup": ["startup", "start-up", "early-stage", "seed", "series-a"],
            "scaleup": ["scaleup", "scale-up", "growth-stage", "series-b", "series-c"],
            "mid-size": ["mid-size", "middle", "sme", "medium", "mid-market"],
            "enterprise": ["enterprise", "large", "corporate", "big-company", "corporation"],
            "public": ["public", "publicly-traded", "listed"],
            "private": ["private", "privately-held"]
        }
    }

    if field_name not in enums:
        return {"success": False, "reason": "No enum mapping for field"}

    field_value_lower = str(field_value).lower()

    for canonical, variations in enums[field_name].items():
        if field_value_lower in variations:
            return {
                "success": True,
                "normalized_value": canonical,
                "confidence": 0.95,
                "metadata": {"method": "enum_normalization", "matched_variation": field_value_lower}
            }

    return {"success": False, "reason": "No enum match found"}


async def geographic_normalization(field_value: str, thread_id: str) -> Dict[str, Any]:
    """Geographic location normalization"""

    # Simple geographic mappings
    geo_mappings = {
        "nyc": "New York",
        "sf": "San Francisco",
        "la": "Los Angeles",
        "chicago": "Chicago",
        "boston": "Boston",
        "london": "London, UK",
        "paris": "Paris, France",
        "berlin": "Berlin, Germany",
        "amsterdam": "Amsterdam, Netherlands",
        "tokyo": "Tokyo, Japan",
        "singapore": "Singapore",
        "sydney": "Sydney, Australia"
    }

    field_value_lower = field_value.lower().strip()

    if field_value_lower in geo_mappings:
        return {
            "success": True,
            "normalized_value": geo_mappings[field_value_lower],
            "confidence": 0.9,
            "metadata": {"method": "geographic_mapping"}
        }

    # Handle remote/hybrid
    if any(term in field_value_lower for term in ["remote", "anywhere", "distributed"]):
        return {
            "success": True,
            "normalized_value": "Remote",
            "confidence": 0.95,
            "metadata": {"method": "remote_detection"}
        }

    return {"success": False, "reason": "No geographic mapping found"}


async def company_name_normalization(field_value: str, thread_id: str) -> Dict[str, Any]:
    """Company name normalization"""

    # Basic company name cleaning
    normalized = field_value.strip()

    # Remove common suffixes for search purposes
    suffixes = [" Inc", " Inc.", " Corporation", " Corp", " Corp.", " Ltd", " Ltd.", " LLC", " Limited"]

    for suffix in suffixes:
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)].strip()
            break  # Only remove one suffix

    if normalized != field_value:
        return {
            "success": True,
            "normalized_value": normalized,
            "confidence": 0.8,
            "metadata": {"method": "company_name_cleaning", "removed_suffix": True}
        }

    return {
        "success": True,
        "normalized_value": normalized,
        "confidence": 0.9,
        "metadata": {"method": "company_name_preserved"}
    }


async def skills_normalization(field_value: Any, thread_id: str) -> Dict[str, Any]:
    """Skills normalization"""

    if isinstance(field_value, str):
        # Split comma-separated skills
        skills = [skill.strip() for skill in field_value.split(',')]
    elif isinstance(field_value, list):
        skills = [str(skill).strip() for skill in field_value]
    else:
        skills = [str(field_value)]

    # Basic skill normalization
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
        "metadata": {"method": "skills_normalization", "original_count": len(skills)}
    }


async def fallback_preservation(field_value: Any, thread_id: str) -> Dict[str, Any]:
    """Fallback strategy that preserves the original value"""

    # Clean up the value but preserve its essence
    if isinstance(field_value, str):
        normalized = field_value.strip()
        # Basic cleanup
        normalized = ' '.join(normalized.split())  # Normalize whitespace
        if normalized:
            return {
                "success": True,
                "normalized_value": normalized,
                "confidence": 0.6,
                "metadata": {"method": "fallback_preservation", "cleaned": normalized != field_value}
            }

    return {
        "success": True,
        "normalized_value": field_value,
        "confidence": 0.5,
        "metadata": {"method": "fallback_unchanged"}
    }


def validate_normalized_field(field_name: str, normalized_value: Any, validation_type: str, thread_id: str) -> Dict[str, Any]:
    """Validate normalized field value"""

    result = {
        "errors": [],
        "confidence_multiplier": 1.0
    }

    if not validation_type or validation_type == "basic_validation":
        # Basic validation - just check if value exists
        if not normalized_value:
            result["errors"].append("Empty normalized value")
            result["confidence_multiplier"] = 0.1
        return result

    # Field-specific validation
    if validation_type == "industry_validation":
        if isinstance(normalized_value, str) and len(normalized_value) > 2:
            # Valid industry name
            result["confidence_multiplier"] = 1.0
        else:
            result["errors"].append("Invalid industry format")
            result["confidence_multiplier"] = 0.5

    elif validation_type == "location_validation":
        if isinstance(normalized_value, str) and len(normalized_value) > 1:
            result["confidence_multiplier"] = 1.0
        else:
            result["errors"].append("Invalid location format")
            result["confidence_multiplier"] = 0.5

    elif validation_type == "company_type_validation":
        valid_types = ["startup", "scaleup", "mid-size", "enterprise", "public", "private"]
        if normalized_value in valid_types:
            result["confidence_multiplier"] = 1.0
        else:
            result["errors"].append(f"Invalid company type: {normalized_value}")
            result["confidence_multiplier"] = 0.7

    return result


async def apply_field_enhancements(field_name: str, normalized_value: Any, enhancements: List[str], schema_manager, thread_id: str) -> List[str]:
    """Apply enhancements to normalized fields"""

    applied_enhancements = []

    for enhancement in enhancements:
        try:
            if enhancement == "add_gics_code" and field_name == "target_industry":
                # Try to add GICS code
                if hasattr(schema_manager, 'get_gics_code'):
                    gics_code = schema_manager.get_gics_code(normalized_value)
                    if gics_code:
                        applied_enhancements.append(f"gics_code:{gics_code}")

            elif enhancement == "add_related_industries" and field_name == "target_industry":
                # Add related industries
                if hasattr(schema_manager, 'get_related_industries'):
                    related = schema_manager.get_related_industries(normalized_value)
                    if related:
                        applied_enhancements.append(f"related_industries:{','.join(related[:3])}")

            # Add more enhancements as needed

        except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; enrichments are best-effort.
            logger.debug(f"[{thread_id}] Enhancement {enhancement} failed: {e}")

    return applied_enhancements


async def normalize_single_field(field_name: str, field_value: Any, context: Dict, schema_manager, thread_id: str) -> Dict[str, Any]:
    """Normalize a single field using multiple strategies"""

    logger.debug(f"[{thread_id}] Processing field: {field_name}")

    # Get normalization rules for this field
    field_rules = FIELD_NORMALIZATION_RULES.get(field_name, {
        "strategies": ["llm_assisted", "fallback_preservation"],
        "validation": "basic_validation"
    })

    result = {
        "success": False,
        "original_value": field_value,
        "normalized_value": field_value,
        "normalized_key": None,  # Key for graph joins (from ontology node key)
        "confidence": 0.0,
        "strategy_used": None,
        "strategies_attempted": [],
        "strategies_used": [],
        "validation_errors": [],
        "enhancements": [],
        "metadata": {}
    }

    # Try each normalization strategy in order
    for strategy_name in field_rules["strategies"]:
        if strategy_name not in NORMALIZATION_STRATEGIES:
            continue

        try:
            logger.debug(f"[{thread_id}] Trying strategy: {strategy_name} for {field_name}")

            strategy_result = await apply_normalization_strategy(
                strategy_name, field_name, field_value, context, schema_manager, thread_id
            )

            result["strategies_attempted"].append(strategy_name)

            if strategy_result["success"]:
                result.update({
                    "success": True,
                    "normalized_value": strategy_result["normalized_value"],
                    "normalized_key": strategy_result.get("normalized_key"),  # Propagate key from strategy
                    "confidence": strategy_result["confidence"],
                    "strategy_used": strategy_name,
                    "metadata": strategy_result.get("metadata", {})
                })
                result["strategies_used"].append(strategy_name)

                logger.info(f"[{thread_id}] Strategy {strategy_name} succeeded for {field_name}: '{field_value}' -> '{strategy_result['normalized_value']}'")
                break

        except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; strategy failures should be explicit.
            logger.warning(f"[{thread_id}] Strategy {strategy_name} failed for {field_name}: {e}")
            continue

    # Validate normalized result
    if result["success"]:
        validation_result = validate_normalized_field(
            field_name, result["normalized_value"], field_rules.get("validation"), thread_id
        )
        result["validation_errors"] = validation_result["errors"]
        result["confidence"] *= validation_result["confidence_multiplier"]

    # Apply cross-industry enrichments (NEW for cross-industry discovery)
    if result["success"]:
        from graph.components.normalization.normalization_enrichment import apply_cross_industry_enrichments
        logger.info(f"[{thread_id}] CROSS-INDUSTRY DEBUG: Attempting enrichment for {field_name}='{result['normalized_value']}'")
        cross_industry_enrichments = await apply_cross_industry_enrichments(
            field_name, result["normalized_value"], context, thread_id
        )
        if cross_industry_enrichments:
            result["enrichments"] = cross_industry_enrichments
            logger.info(f"[{thread_id}] CROSS-INDUSTRY SUCCESS: Added enrichments for {field_name}: {cross_industry_enrichments}")
        else:
            logger.info(f"[{thread_id}] CROSS-INDUSTRY SKIP: No enrichments for {field_name}='{result['normalized_value']}'")

    # Apply regular enhancements
    if result["success"] and field_rules.get("enhancements"):
        regular_enhancements = await apply_field_enhancements(
            field_name, result["normalized_value"], field_rules["enhancements"], schema_manager, thread_id
        )
        # Merge with cross-industry enrichments
        if "enrichments" not in result:
            result["enrichments"] = {}
        if isinstance(result["enrichments"], dict) and isinstance(regular_enhancements, list):
            result["enrichments"]["regular_enhancements"] = regular_enhancements
        elif isinstance(regular_enhancements, list):
            result["enrichments"] = regular_enhancements

    return result


__all__ = [
    '_get_schema_manager',
    'group_fields_by_strategy',
    'process_strategy_batch',
    'apply_normalization_strategy',
    'schema_exact_normalization',
    'schema_fuzzy_normalization',
    'enum_normalization',
    'geographic_normalization',
    'company_name_normalization',
    'skills_normalization',
    'fallback_preservation',
    'validate_normalized_field',
    'apply_field_enhancements',
    'normalize_single_field',
]
