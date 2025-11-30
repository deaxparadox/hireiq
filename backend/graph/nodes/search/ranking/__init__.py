# backend/graph/nodes/search/ranking/__init__.py
"""
Search Ranking Module

Company ranking and scoring functions:
- Multi-dimensional scoring (14 dimensions)
- Priority-based weight adjustment
- Enriched data scoring
- Profile alignment bonuses
- Match explanation generation

NOTE: Most ranking functions are already extracted in scoring.py.
This module provides a clean interface for future organization.
"""

# Re-export from existing scoring module
from graph.nodes.search.scoring import (
    adjust_weights_by_priorities,
    calculate_enriched_score,
    calculate_dimension_alignment,
    calculate_multi_dimensional_score,
    calculate_profile_alignment_bonus,
    determine_match_quality,
    generate_score_explanation,
    generate_comprehensive_explanation,
)

__all__ = [
    "adjust_weights_by_priorities",
    "calculate_enriched_score",
    "calculate_dimension_alignment",
    "calculate_multi_dimensional_score",
    "calculate_profile_alignment_bonus",
    "determine_match_quality",
    "generate_score_explanation",
    "generate_comprehensive_explanation",
]
