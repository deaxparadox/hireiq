# backend/domains/response/__init__.py
"""
Response Domain - Response Generation + Telemetry

Contains logic previously in:
- graph/nodes/response/ -> response.py
- graph/nodes/enrichment/ -> enrichment.py
- graph/nodes/feedback/ -> feedback.py
- graph/nodes/clarification/ -> clarification.py

Phase 5: Implementations now live here directly.
Old graph/nodes/*/ locations contain shims that re-export from here.
"""

# Response generation
from domains.response.response import (
    generate_contextual_response,
)

# Enrichment
from domains.response.enrichment import (
    enrich_results,
)

# Feedback/telemetry
from domains.response.feedback import (
    process_feedback,
)

# Clarification
from domains.response.clarification import (
    generate_clarification,
    generate_contextual_clarification,
    should_request_clarification,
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
    "generate_contextual_clarification",
    "should_request_clarification",
]
