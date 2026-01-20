"""
Contact suggestion service for Connect & Engage.

This module provides cached, intent-aware contact suggestions for saved companies.
Contacts are fetched on-demand based on company tier and stage.

Architecture (Apollo-first with LinkedIn fallback):
1. Check cache by company_id (30-day TTL)
2. If cache miss, fetch from Apollo API
3. If Apollo fails/empty, return LinkedIn Boolean search URLs

Fixes Applied:
- FIX #1: Apollo endpoint isolated in ApolloClient
- FIX #2: Layered deduplication (apollo_person_id primary, dedupe_key fallback)
- FIX #3: Cache lookup by company_id (not company_name)
- FIX #4: Job context for Tier A precision
- FIX #5: User location for external recruiter locality
- FIX #6: Apollo-first with LinkedIn fallback

Public API:
- ContactService: Main service for fetching/caching contacts
- ContactInferenceService: Determines which contacts to fetch based on tier + stage
- ApolloClient: Apollo.io People Search API client
- LinkedInFallback: LinkedIn Boolean search URL builder

Models:
- Contact: Contact data structure
- ContactType: Enum for contact types
- ContactTypeSpec: Specification for contact fetching
- ApolloContact: Contact from Apollo API
- LinkedInSearch: LinkedIn search configuration

Usage:
    from services.contacts import get_contact_service

    service = get_contact_service()
    response = await service.get_contacts_for_company(
        company_name="OpenAI",
        tier="A",
        company_id="uuid",
        target_role="Software Engineer",
    )
"""

from .contact_inference import (
    ContactInferenceService,
    ContactType,
    ContactTypeSpec,
    is_startup,
)
from .contact_service import (
    ContactService,
    Contact,
    ContactsResponse,
    get_contact_service,
)
from .apollo_client import (
    ApolloClient,
    ApolloContact,
    get_apollo_client,
)
from .linkedin_fallback import (
    LinkedInFallback,
    LinkedInSearch,
    get_linkedin_fallback,
)

__all__ = [
    # Main Service
    "ContactService",
    "Contact",
    "ContactsResponse",
    "get_contact_service",
    # Inference
    "ContactInferenceService",
    "ContactType",
    "ContactTypeSpec",
    "is_startup",
    # Apollo
    "ApolloClient",
    "ApolloContact",
    "get_apollo_client",
    # LinkedIn Fallback
    "LinkedInFallback",
    "LinkedInSearch",
    "get_linkedin_fallback",
]
