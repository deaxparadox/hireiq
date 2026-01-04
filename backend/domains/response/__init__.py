# backend/domains/response/__init__.py
"""
Response Domain - Response Generation + Telemetry

MIGRATION STATUS:
- Logic should migrate to: services/response_service.py
- Current: nodes_v3 → services → domains (services delegate here)
- Target: nodes_v3 → services (services contain logic, domains deleted)

Files in this module:
- response.py: generate_contextual_response → ResponseService.generate_response
- enrichment.py: enrich_results → ResponseService.enrich_results
- feedback.py: process_feedback → ResponseService.process_feedback
- clarification.py: generate_clarification → ResponseService.generate_clarification

Phase 5: Implementations live here.
Phase 6: Logic should migrate to services/response_service.py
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
