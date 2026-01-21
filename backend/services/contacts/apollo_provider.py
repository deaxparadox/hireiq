"""
Apollo.io People Search Provider - THIN implementation.

This provider implements ONLY Apollo-specific logic:
- Provider metadata (name, base_url, endpoint)
- Auth configuration (api_key in payload via _augment_payload_with_auth)
- Request building (_build_search_payload)
- Response parsing (_parse_search_response)

All cross-cutting concerns are inherited from BaseContactProvider:
- HTTP client lifecycle
- Retry with exponential backoff
- Circuit breaker
- Timeout handling

LITMUS TESTS - This file must NOT have:
- _request_with_retry() method
- _get_client() method
- httpx import
- search_people() override

API Docs: https://apolloio.github.io/apollo-api-docs/
Endpoint: POST /v1/mixed_people/search

Usage:
    provider = get_apollo_provider()
    result = await provider.search_people(SearchRequest(
        company_domain="openai.com",
        titles=("Recruiter", "Talent Acquisition"),
        limit=5
    ))
    if result.is_success:
        for contact in result.contacts:
            print(contact.full_name)
"""

import logging
import os
from typing import Any, Dict, List, Optional

from .base_provider import BaseContactProvider
from .provider_protocol import ProviderContact, SearchRequest

logger = logging.getLogger(__name__)


class ApolloProvider(BaseContactProvider):
    """
    Apollo.io People Search - thin provider extending BaseContactProvider.

    Apollo API Specifics:
    - Auth: api_key in request payload (not headers)
    - Endpoint: POST /v1/mixed_people/search
    - Titles: Uses person_titles field
    - Seniority: Uses person_seniorities field

    This class implements ONLY Apollo-specific logic. All cross-cutting
    concerns (HTTP, retry, circuit breaker) are inherited from base class.

    Example:
        provider = ApolloProvider()
        result = await provider.search_people(SearchRequest(
            company_domain="stripe.com",
            titles=("Engineering Manager",),
            limit=3,
        ))
    """

    @property
    def provider_name(self) -> str:
        """Unique identifier for Apollo provider."""
        return "apollo"

    @property
    def base_url(self) -> str:
        """Apollo API base URL."""
        return "https://api.apollo.io"

    def _get_api_key_from_env(self) -> Optional[str]:
        """Get Apollo API key from environment."""
        return os.getenv("APOLLO_API_KEY")

    def _get_headers(self) -> Dict[str, str]:
        """
        Get HTTP headers for Apollo API.

        Apollo uses api_key in payload, not headers, so we only need
        Content-Type here.
        """
        return {"Content-Type": "application/json"}

    def _get_search_endpoint(self) -> str:
        """Get Apollo people search endpoint."""
        return "/v1/mixed_people/search"

    def _augment_payload_with_auth(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Add Apollo API key to payload.

        Apollo requires api_key in the request body, not headers.
        This is called by BaseContactProvider.search_people() after
        _build_search_payload().
        """
        payload["api_key"] = self._api_key
        return payload

    def _build_search_payload(self, request: SearchRequest) -> Dict[str, Any]:
        """
        Convert unified SearchRequest to Apollo-specific payload.

        Apollo Field Mappings:
        - company_domain -> q_organization_domains (list)
        - company_name -> q_organization_name (string)
        - titles -> person_titles (list)
        - seniorities -> person_seniorities (list)
        - locations -> person_locations (list)
        - keywords -> q_keywords (string)
        - limit -> per_page (max 100)

        Args:
            request: Unified SearchRequest

        Returns:
            Apollo-specific payload dict (without api_key, added later)
        """
        payload: Dict[str, Any] = {
            "per_page": min(request.limit, 100),
        }

        # Company filter - prefer domain over name for accuracy
        # Apollo expects q_organization_domains as a list
        if request.company_domain:
            payload["q_organization_domains"] = [request.company_domain]
        elif request.company_name:
            payload["q_organization_name"] = request.company_name

        # Apollo uses person_titles (prefer over departments)
        if request.titles:
            payload["person_titles"] = list(request.titles)

        # Seniority filter
        if request.seniorities:
            payload["person_seniorities"] = list(request.seniorities)

        # Location filter
        if request.locations:
            payload["person_locations"] = list(request.locations)

        # Keyword search
        if request.keywords:
            payload["q_keywords"] = request.keywords

        return payload

    def _parse_search_response(
        self,
        response_data: Dict[str, Any]
    ) -> List[ProviderContact]:
        """
        Parse Apollo response into unified ProviderContact objects.

        Apollo Response Structure:
        {
            "people": [
                {
                    "id": "...",
                    "first_name": "...",
                    "last_name": "...",
                    "name": "...",
                    "title": "...",
                    "headline": "...",
                    "linkedin_url": "...",
                    "email": "...",
                    "seniority": "...",
                    "departments": [...],
                    "organization": {"name": "..."},
                    "city": "...",
                    "country": "..."
                }
            ]
        }

        Args:
            response_data: Raw JSON response from Apollo API

        Returns:
            List of ProviderContact objects
        """
        contacts = []

        for person in response_data.get("people", []):
            # Skip contacts with empty ID (would cause deduplication issues)
            person_id = person.get("id", "")
            if not person_id:
                logger.debug(
                    f"Skipping Apollo contact with empty ID: "
                    f"{person.get('name', 'unknown')}"
                )
                continue

            first_name = person.get("first_name", "")
            last_name = person.get("last_name", "")

            # Extract organization name from nested structure
            organization = person.get("organization") or {}
            organization_name = organization.get("name")

            contacts.append(ProviderContact(
                provider_id=person_id,
                provider_name="apollo",
                first_name=first_name,
                last_name=last_name,
                full_name=person.get("name") or f"{first_name} {last_name}".strip(),
                title=person.get("title"),
                headline=person.get("headline"),
                linkedin_url=person.get("linkedin_url"),
                email=person.get("email"),
                organization_name=organization_name,
                city=person.get("city"),
                country=person.get("country"),
                seniority=person.get("seniority"),
                departments=person.get("departments") or [],
            ))

        return contacts


# Module-level singleton for performance (connection pooling)
_apollo_provider: Optional[ApolloProvider] = None


def get_apollo_provider() -> ApolloProvider:
    """
    Get or create ApolloProvider singleton.

    Using a singleton ensures connection pooling benefits are realized
    across multiple requests within the same process.

    Returns:
        Configured ApolloProvider instance
    """
    global _apollo_provider
    if _apollo_provider is None:
        _apollo_provider = ApolloProvider()
    return _apollo_provider


def reset_apollo_provider() -> None:
    """
    Reset the Apollo provider singleton.

    Use for testing or when configuration changes.
    """
    global _apollo_provider
    _apollo_provider = None
