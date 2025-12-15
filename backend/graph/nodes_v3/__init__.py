# backend/graph/nodes_v3/__init__.py
"""
Thin Node Wrappers (v3) - Orchestration Only

These node files contain ONLY orchestration logic:
- Read state
- Call domain services (from existing graph/nodes/* or domains/*)
- Write state
- Enforce budgets/timeouts
- Log telemetry

NO business logic should live here. All business logic stays in:
- backend/domains/* (after migration)
- backend/services/*
- backend/core/*

Import Rules (enforced by tests/invariants/test_import_boundaries.py):
- nodes_v3 can import from: domains/, core/, services/, graph/state.py
- nodes_v3 CANNOT import from: graph/nodes/* (old node structure)
- During migration: temporary imports from graph/nodes/* allowed until Phase 4
"""

from graph.nodes_v3.ingest_and_prepare import ingest_and_prepare_node
from graph.nodes_v3.extract_and_normalize import extract_and_normalize_node
from graph.nodes_v3.decide_route import decide_route_node
from graph.nodes_v3.execute_search import execute_search_node
from graph.nodes_v3.filter_context import filter_context_node
from graph.nodes_v3.clarify_user import clarify_user_node
from graph.nodes_v3.generate_response import generate_response_node

__all__ = [
    "ingest_and_prepare_node",
    "extract_and_normalize_node",
    "decide_route_node",
    "execute_search_node",
    "filter_context_node",
    "clarify_user_node",
    "generate_response_node",
]
