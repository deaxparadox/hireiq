"""
Contact suggestion service for Connect & Engage.

This module provides cached, intent-aware contact suggestions for saved companies.
Contacts are fetched on-demand based on company tier and user context.

Architecture (Waterfall with unified ContactProvider interface):
1. Check cache by company_id (30-day TTL)
2. Try providers in waterfall order (Apollo -> Prospeo)
3. LinkedIn Boolean search (fallback when APIs fail)

Design Principles:
- ContactService uses unified ContactProvider interface - no provider-specific code
- Providers extend BaseContactProvider for all cross-cutting concerns
- ProviderResult returned instead of exceptions for expected control flow
- One SearchRequest per contact spec (preserves intent)

Public API:
- ContactService: Main service (provider-agnostic)
- get_contact_service(): Get ContactService singleton
- ApolloProvider, ProspeoProvider: Concrete providers
- get_apollo_provider(), get_prospeo_provider(): Provider factories

Protocol Types:
- ContactProvider: Protocol for implementing new providers
- SearchRequest: Unified search request
- ProviderContact: Unified contact from providers
- ProviderResult: Result with status (no exceptions for control flow)

Models:
- Contact: Business-level contact model
- ContactsResponse: Response structure with metadata
- ContactType: Enum for contact types
- ContactTypeSpec: Specification for contact fetching

Usage:
    from services.contacts import get_contact_service

    service = get_contact_service()
    response = await service.get_contacts_for_company(
        company_name="OpenAI",
        tier="A",
        company_id="uuid",
        target_role="Software Engineer",
    )

    if response.contacts:
        for contact in response.contacts:
            print(f"{contact.full_name} - {contact.why_them}")
    else:
        # Use LinkedIn fallback
        for search in response.linkedin_searches:
            print(f"Search: {search['label']} - {search['url']}")
"""

import warnings

# Protocol types (new architecture)
from .provider_protocol import (
    ContactProvider,
    ProviderConfig,
    ProviderContact,
    ProviderResult,
    ProviderStatus,
    SearchRequest,
    get_provider_config,
)

# Base class for implementing providers
from .base_provider import BaseContactProvider

# Provider implementations (new thin providers)
from .apollo_provider import (
    ApolloProvider,
    get_apollo_provider,
    reset_apollo_provider,
)
from .prospeo_provider import (
    ProspeoProvider,
    get_prospeo_provider,
    reset_prospeo_provider,
)

# Main service
from .contact_service import (
    Contact,
    ContactService,
    ContactsResponse,
    get_contact_service,
    reset_contact_service,
)

# Contact inference
from .contact_inference import (
    ContactInferenceService,
    ContactType,
    ContactTypeSpec,
    is_startup,
)

# LinkedIn fallback
from .linkedin_fallback import (
    LinkedInFallback,
    LinkedInSearch,
    get_linkedin_fallback,
)

# Job signals extraction (Phase 1)
from .job_signals import (
    JobSignals,
    JobSignalExtractor,
    JobSignalTelemetry,
    get_job_signal_extractor,
    reset_job_signal_extractor,
    get_job_signal_telemetry,
    reset_job_signal_telemetry,
    VALID_ROLE_DOMAINS,
)


# =============================================================================
# BACKWARDS COMPATIBILITY - Deprecated aliases
# =============================================================================
# These are kept for backwards compatibility during migration.
# Use the new names in new code.

def get_apollo_client() -> ApolloProvider:
    """
    Deprecated: Use get_apollo_provider() instead.

    Returns an ApolloProvider instance for backwards compatibility.
    """
    warnings.warn(
        "get_apollo_client() is deprecated, use get_apollo_provider()",
        DeprecationWarning,
        stacklevel=2
    )
    return get_apollo_provider()


def get_prospeo_client() -> ProspeoProvider:
    """
    Deprecated: Use get_prospeo_provider() instead.

    Returns a ProspeoProvider instance for backwards compatibility.
    """
    warnings.warn(
        "get_prospeo_client() is deprecated, use get_prospeo_provider()",
        DeprecationWarning,
        stacklevel=2
    )
    return get_prospeo_provider()


# Type aliases for gradual migration
ApolloClient = ApolloProvider
ProspeoClient = ProspeoProvider
ApolloContact = ProviderContact
ProspeoContact = ProviderContact


__all__ = [
    # Protocol types
    "ContactProvider",
    "ProviderConfig",
    "ProviderContact",
    "ProviderResult",
    "ProviderStatus",
    "SearchRequest",
    "get_provider_config",
    # Base class
    "BaseContactProvider",
    # Providers (new names - preferred)
    "ApolloProvider",
    "get_apollo_provider",
    "reset_apollo_provider",
    "ProspeoProvider",
    "get_prospeo_provider",
    "reset_prospeo_provider",
    # Service
    "Contact",
    "ContactService",
    "ContactsResponse",
    "get_contact_service",
    "reset_contact_service",
    # Inference
    "ContactInferenceService",
    "ContactType",
    "ContactTypeSpec",
    "is_startup",
    # Fallback
    "LinkedInFallback",
    "LinkedInSearch",
    "get_linkedin_fallback",
    # Job signals (Phase 1)
    "JobSignals",
    "JobSignalExtractor",
    "JobSignalTelemetry",
    "get_job_signal_extractor",
    "reset_job_signal_extractor",
    "get_job_signal_telemetry",
    "reset_job_signal_telemetry",
    "VALID_ROLE_DOMAINS",
    # Legacy aliases (deprecated)
    "get_apollo_client",
    "get_prospeo_client",
    "ApolloClient",
    "ProspeoClient",
    "ApolloContact",
    "ProspeoContact",
]
