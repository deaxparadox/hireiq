# backend/graph/nodes/search/ranking/__init__.py
"""
Search Ranking Module

PHASE 2 REFACTOR: Simplified scoring system.

Company ranking and scoring functions:
- Simple scoring (6 weighted factors based on real data)
- Match quality determination
- Score explanation generation
"""

# Re-export from existing scoring module
from graph.components.search.scoring import (
    calculate_simple_score,
    determine_match_quality,
    generate_score_explanation,
    generate_comprehensive_explanation,
)

__all__ = [
    "calculate_simple_score",
    "determine_match_quality",
    "generate_score_explanation",
    "generate_comprehensive_explanation",
]
