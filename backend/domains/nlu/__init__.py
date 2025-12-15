# backend/domains/nlu/__init__.py
"""
NLU Domain - Natural Language Understanding

FACADE: Re-exports from graph/nodes/* (implementations not moved).

Like the Search domain, NLU stays in place due to complexity.
The extraction and normalization modules have deep internal
dependencies that make physical migration risky.

Contains:
- Extraction (graph/nodes/extraction/)
- Normalization (graph/nodes/normalization/)
"""

# FACADE: Re-export from existing locations
# NLU stays in place due to internal complexity (similar to Search domain)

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
