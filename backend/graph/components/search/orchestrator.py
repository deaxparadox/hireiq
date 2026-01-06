# backend/graph/nodes/search/orchestrator.py
"""
Search Orchestrator - Main Entry Point

REFACTOR PHASE 9: Will contain:
- search_companies_supabase() - MAIN NODE FUNCTION
- _execute_multi_strategy_search_simplified()
- _search_supabase_multi_strategy()
- _calculate_performance_metrics()

This is the main entry point for the search node, coordinating:
1. Context gathering
2. Multi-strategy search execution (text_search -> exact_match -> fuzzy_match)
3. LLM fallback when needed
4. Post-processing and tiering
5. State update

PUBLIC API (called by execute_search.py, domains/search):
- search_companies_supabase(state) -> ConversationState

Placeholder - functions will be moved from legacy.py in Phase 9.
"""

# Placeholder - will be populated in Phase 9
__all__ = []
