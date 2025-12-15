# backend/domains/__init__.py
"""
Domain Layer - Business Logic Organization

This layer provides domain-organized business logic that nodes_v3 can import from.
Currently re-exports from existing graph/nodes/* locations.

Domains:
- conversation/ - Turn classification, routing, context, user identity
- response/ - Response generation, telemetry, panel building
- nlu/ - Extraction and normalization
- search/ - Facade only (implementation stays in graph/nodes/search/)

Import Rules:
- nodes_v3 imports from domains/
- domains/ does NOT import from graph/nodes_v3/
- domains/ may import from graph/nodes/* (during migration)
- domains/ may import from services/, core/
"""

from domains import conversation
from domains import response
from domains import nlu
from domains import search

__all__ = ["conversation", "response", "nlu", "search"]
