# backend/domains/__init__.py
"""
Domain Layer - Business Logic Organization

This layer provides domain-organized business logic that nodes_v3 can import from.

Domains:
- conversation/ - Turn classification, routing, context, user identity
- response/ - Response generation, telemetry, panel building

Removed (2025-01-03):
- nlu/ - Facade removed, import directly from graph/nodes/extraction, graph/nodes/normalization
- search/ - Facade removed, import directly from graph/nodes/search

Import Rules:
- nodes_v3 imports from domains/ OR directly from graph/nodes/
- domains/ does NOT import from graph/nodes_v3/
- domains/ may import from graph/nodes/* (during migration)
- domains/ may import from services/, core/
"""

from domains import conversation
from domains import response

__all__ = ["conversation", "response"]
