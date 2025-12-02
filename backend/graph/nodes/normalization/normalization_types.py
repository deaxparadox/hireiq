# backend/graph/nodes/normalization/normalization_types.py
"""
Type definitions and constants for normalization module.
"""

from typing import Dict, Any, List

# Normalization strategies and their priorities
NORMALIZATION_STRATEGIES = {
    "schema_exact": {"priority": 1, "confidence": 1.0},
    "schema_fuzzy": {"priority": 2, "confidence": 0.9},
    "llm_assisted": {"priority": 3, "confidence": 0.8},
    "fallback_preservation": {"priority": 4, "confidence": 0.6}
}

# Field-specific normalization rules
FIELD_NORMALIZATION_RULES = {
    "target_industry": {
        "required": False,
        "strategies": ["schema_exact", "schema_fuzzy", "llm_assisted"],
        "validation": "industry_validation",
        "enhancements": ["add_gics_code", "add_related_industries"]
    },
    "location": {
        "required": False,
        "strategies": ["schema_exact", "geographic_normalization", "llm_assisted"],
        "validation": "location_validation",
        "enhancements": ["add_country_code", "add_region"]
    },
    "target_company_type": {
        "required": False,
        "strategies": ["enum_normalization", "llm_assisted"],
        "validation": "company_type_validation",
        "enhancements": []
    },
    "company": {
        "required": False,
        "strategies": ["company_name_normalization", "fuzzy_company_match"],
        "validation": "company_validation",
        "enhancements": ["add_company_info"]
    },
    "skills": {
        "required": False,
        "strategies": ["skills_normalization", "llm_assisted"],
        "validation": "skills_validation",
        "enhancements": ["add_skill_categories"]
    }
}


__all__ = [
    'NORMALIZATION_STRATEGIES',
    'FIELD_NORMALIZATION_RULES',
]
