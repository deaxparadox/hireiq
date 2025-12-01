# backend/graph/nodes/extraction/sanitize.py
"""
Centralized type sanitization for LLM extraction outputs.

This module handles common LLM output issues:
- List values where strings are expected
- None values that should be omitted
- Empty strings that should be filtered

The key insight is that LLMs (especially Gemini) sometimes return
list values for fields that downstream code expects as strings.
This caused the regression where .lower() was called on a list.
"""

from typing import Dict, Any, Set
import logging

logger = logging.getLogger(__name__)

# Fields that should be strings (not lists)
# Skills is intentionally NOT in this set - it's expected to be a list
STRING_FIELDS: Set[str] = {
    'target_industry',
    'current_role',
    'career_goal',
    'location',
    'education',
    'target_company_type',
    'company',
    'current_industry',
    'desired_role',
    'years_experience',
}


def sanitize_extraction(extracted_fields: Dict[str, Any]) -> Dict[str, Any]:
    """
    Centralized type sanitization for LLM outputs.

    Handles common LLM issues:
    - List values where strings expected -> comma-separated string
    - None values -> omitted from result
    - Empty strings -> omitted from result

    Args:
        extracted_fields: Raw extraction dict from LLM

    Returns:
        Sanitized dict with correct types

    Example:
        >>> sanitize_extraction({'target_industry': ['Fintech', 'Banking']})
        {'target_industry': 'Fintech, Banking'}

        >>> sanitize_extraction({'skills': ['Python', 'SQL']})
        {'skills': ['Python', 'SQL']}  # Skills stays as list
    """
    if not extracted_fields:
        return {}

    result = {}

    for key, value in extracted_fields.items():
        # Skip None values
        if value is None:
            continue

        # Handle list-to-string conversion for string fields
        if key in STRING_FIELDS and isinstance(value, list):
            # Convert list to comma-separated string
            converted = ', '.join(str(v) for v in value if v)
            if not converted:
                # Empty after conversion - skip
                continue
            value = converted
            logger.debug(f"Sanitized {key}: list -> string '{value}'")

        # Skip empty strings
        if isinstance(value, str) and not value.strip():
            continue

        result[key] = value

    return result


def sanitize_single_field(key: str, value: Any) -> Any:
    """
    Sanitize a single field value.

    Useful when you need to sanitize one field without the full dict.

    Args:
        key: Field name
        value: Field value

    Returns:
        Sanitized value, or None if should be omitted
    """
    if value is None:
        return None

    if key in STRING_FIELDS and isinstance(value, list):
        converted = ', '.join(str(v) for v in value if v)
        return converted if converted else None

    if isinstance(value, str) and not value.strip():
        return None

    return value
