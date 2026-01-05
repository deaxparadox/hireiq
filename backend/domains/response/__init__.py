# backend/domains/response/__init__.py
"""
Response Domain - Response Generation + Telemetry

MIGRATION STATUS:
- feedback.py: ✅ MIGRATED - delegates to services/response_service.py
- response.py: ⏳ PENDING - generate_contextual_response → ResponseService.generate_response
- enrichment.py: ⏳ PENDING - enrich_results → ResponseService.enrich_results
- clarification.py: ⏳ PENDING - generate_clarification → ResponseService.generate_clarification

Current: nodes_v3 → services → domains (services delegate here)
Target: nodes_v3 → services (services contain logic, domains deleted)

Phase 5: Implementations live here.
Phase 6: Logic migrating to services/response_service.py (in progress)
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
    # Constants re-exported for backward compatibility
    MAX_MESSAGES_BEFORE_SUMMARIZATION,
    MESSAGES_TO_KEEP_FULL,
    MESSAGES_TO_SUMMARIZE,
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
    "MAX_MESSAGES_BEFORE_SUMMARIZATION",
    "MESSAGES_TO_KEEP_FULL",
    "MESSAGES_TO_SUMMARIZE",
    # Clarification
    "generate_clarification",
    "generate_contextual_clarification",
    "should_request_clarification",
]
