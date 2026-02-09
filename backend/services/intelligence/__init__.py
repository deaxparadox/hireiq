# services/intelligence/__init__.py
"""Career intelligence domain services."""

from services.intelligence.career_intelligence_service import compute_full_intelligence
from services.intelligence.career_graph_service import get_career_graph_service
from services.intelligence.positioning_advice_service import generate_positioning_advice_for_company
from services.intelligence.profession_suggestions import (
    suggest_professions_for_user,
    get_profession_suggestions_for_enrichment,
    ProfessionSuggestion,
)

__all__ = [
    "compute_full_intelligence",
    "get_career_graph_service",
    "generate_positioning_advice_for_company",
    # Week 2: S→P Reverse Index - Profession Suggestions
    "suggest_professions_for_user",
    "get_profession_suggestions_for_enrichment",
    "ProfessionSuggestion",
]
