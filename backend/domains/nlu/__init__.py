# backend/domains/nlu/__init__.py
"""
NLU Domain - Natural Language Understanding

Re-exports from existing graph/nodes/* locations.
After migration, implementations will live here directly.

Contains:
- Extraction (extraction)
- Normalization (normalization)
"""

# Re-export from existing locations (Phase 3 - bridge layer)
# These imports will be updated in Phase 5 when files are moved

# Extraction
from graph.nodes.extraction import (
    extract_with_gemini,
)

# Normalization
from graph.nodes.normalization import (
    normalize_fields,
)

__all__ = [
    # Extraction
    "extract_with_gemini",
    # Normalization
    "normalize_fields",
]
