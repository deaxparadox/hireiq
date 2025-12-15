# backend/domains/response/__init__.py
"""
Response Domain - Response Generation + Telemetry

Re-exports from existing graph/nodes/* locations.
After migration, implementations will live here directly.

Contains:
- Response generation (response)
- Enrichment (enrichment)
- Feedback/telemetry (feedback)
- Clarification (clarification)
"""

# Re-export from existing locations (Phase 3 - bridge layer)
# These imports will be updated in Phase 5 when files are moved

# Response generation
from graph.nodes.response import (
    generate_contextual_response,
)

# Enrichment
from graph.nodes.enrichment import (
    enrich_results,
)

# Feedback/telemetry
from graph.nodes.feedback import (
    process_feedback,
)

# Clarification
from graph.nodes.clarification import (
    generate_clarification,
)

__all__ = [
    # Response generation
    "generate_contextual_response",
    # Enrichment
    "enrich_results",
    # Feedback/telemetry
    "process_feedback",
    # Clarification
    "generate_clarification",
]
