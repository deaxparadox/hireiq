"""
Apollo.io People Search Provider - THIN implementation.

This provider implements ONLY Apollo-specific logic:
- Provider metadata (name, base_url, endpoint)
- Auth configuration (X-Api-Key header, API change 2025)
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
- direct httpx request calls (client.post / client.get / etc.)
  — httpx exception types may be referenced for typed except blocks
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

import asyncio
import logging
import os
from typing import Any, Dict, List, Optional

import httpx

from .base_provider import BaseContactProvider
from .provider_protocol import ProviderContact, SearchRequest

logger = logging.getLogger(__name__)


class ApolloProvider(BaseContactProvider):
    """
    Apollo.io People Search - thin provider extending BaseContactProvider.

    Apollo API Specifics:
    - Auth: X-Api-Key header (API change 2025, was payload-based)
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

        Apollo requires X-Api-Key header for authentication (API change 2025).
        """
        return {
            "Content-Type": "application/json",
            "X-Api-Key": self._api_key,
        }

    def _get_search_endpoint(self) -> str:
        """Get Apollo people search endpoint (updated 2025)."""
        return "/api/v1/mixed_people/api_search"

    def _augment_payload_with_auth(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apollo auth is now via X-Api-Key header (API change 2025).

        This method is kept for interface compatibility but does not
        modify the payload. Auth is handled in _get_headers().
        """
        # API key is in header, not payload
        return payload

    def _build_search_payload(self, request: SearchRequest) -> Dict[str, Any]:
        """
        Convert unified SearchRequest to Apollo-specific payload.

        Apollo Field Mappings (updated 2025):
        - company_domain -> q_organization_domains_list (array)
        - company_name -> q_organization_name (string)
        - titles -> person_titles (array)
        - seniorities -> person_seniorities (array)
        - locations -> person_locations (array)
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
        # Apollo uses q_organization_domains_list (updated 2025)
        if request.company_domain:
            payload["q_organization_domains_list"] = [request.company_domain]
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

        Apollo Search Response Structure (2025):
        {
            "people": [
                {
                    "id": "...",
                    "first_name": "...",
                    "last_name_obfuscated": "Sm***h",  # Search returns obfuscated
                    "title": "...",
                    "has_email": true,
                    "organization": {"name": "..."},
                    ...
                }
            ]
        }

        Note: Search returns partial data. Use enrich_person() for full details.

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
            # Search returns last_name_obfuscated (e.g., "Sm***h"), not full last_name
            last_name = person.get("last_name") or ""

            # Extract organization name from nested structure
            organization = person.get("organization") or {}
            organization_name = organization.get("name")

            contacts.append(ProviderContact(
                provider_id=person_id,
                provider_name="apollo",
                first_name=first_name,
                last_name=last_name,  # Will be empty from search, populated by enrichment
                full_name=person.get("name") or first_name,  # Search only gives first name
                title=person.get("title"),
                headline=person.get("headline"),
                linkedin_url=person.get("linkedin_url"),  # Not in search results
                email=person.get("email"),  # Not in search results
                organization_name=organization_name,
                city=person.get("city"),
                country=person.get("country"),
                seniority=person.get("seniority"),
                departments=person.get("departments") or [],
            ))

        return contacts

    async def enrich_person(
        self,
        apollo_id: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        company_domain: Optional[str] = None,
        company_name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Enrich a person to get full details (name, email, LinkedIn URL).

        Uses Apollo's People Match endpoint (/api/v1/people/match).
        Costs credits per match.

        Args:
            apollo_id: Apollo person ID (most reliable)
            linkedin_url: Person's LinkedIn URL
            first_name: Person's first name
            last_name: Person's last name (if known)
            company_domain: Company website domain
            company_name: Company name

        Returns:
            Dict with enriched fields (first_name, last_name, email, linkedin_url)
            or None if enrichment failed
        """
        # Need at least one identifier
        if not apollo_id and not linkedin_url and not (first_name and (company_domain or company_name)):
            logger.warning("APOLLO_ENRICH: Insufficient data for enrichment")
            return None

        # Build request payload
        data: Dict[str, Any] = {
            "reveal_personal_emails": True,
        }

        if apollo_id:
            data["id"] = apollo_id
        if linkedin_url:
            data["linkedin_url"] = linkedin_url
        if first_name:
            data["first_name"] = first_name
        if last_name:
            data["last_name"] = last_name
        if company_domain:
            data["domain"] = company_domain
        elif company_name:
            data["organization_name"] = company_name

        # Audit fix: route enrichment through BaseContactProvider so it gets
        # the same retry-with-backoff and connection-pool resilience as
        # search_people(). The per-call 15s timeout is preserved as the
        # tighter enrichment SLA. Non-retryable HTTP errors (4xx) and the
        # final failure after retries return None to preserve the prior
        # "best-effort enrichment" contract.
        try:
            response = await self._request_with_retry(
                method="POST",
                url=f"{self.base_url}/api/v1/people/match",
                json=data,
                timeout=15.0,
            )
        except httpx.HTTPStatusError as e:
            logger.warning(f"APOLLO_ENRICH_HTTP_ERROR status={e.response.status_code}")
            return None
        except (httpx.HTTPError, asyncio.TimeoutError, TimeoutError, OSError) as e:
            logger.warning(f"APOLLO_ENRICH_TRANSPORT_ERROR: {e}")
            return None

        try:
            result = response.json()
            person = result.get("person", {})

            if person and person.get("id"):
                enriched = {
                    "first_name": person.get("first_name"),
                    "last_name": person.get("last_name"),
                    "full_name": person.get("name"),
                    "email": person.get("email"),
                    "linkedin_url": person.get("linkedin_url"),
                    "headline": person.get("headline"),
                    "city": person.get("city"),
                    "country": person.get("country"),
                }
                logger.info(
                    f"APOLLO_ENRICH_SUCCESS id={apollo_id or 'N/A'} "
                    f"name={enriched.get('full_name', 'unknown')}"
                )
                return enriched
            logger.debug("APOLLO_ENRICH: No match found")
            return None
        except (ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; enrichment parsing can fail on expected shape errors.
            logger.warning(f"APOLLO_ENRICH_PARSE_ERROR: {e}")
            return None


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
