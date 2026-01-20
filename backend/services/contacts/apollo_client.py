"""
Apollo.io People Search API Client.

FIX #1: All Apollo API calls isolated here. If endpoint changes,
only this file needs updating.

API Docs: https://apolloio.github.io/apollo-api-docs/
Endpoint: POST /v1/mixed_people/search (verified 2026-01)

Features:
- HTTP client connection pooling for efficiency
- Automatic retry with exponential backoff for transient failures
- Configurable timeouts
"""

import os
import logging
import asyncio
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

# Configuration constants
DEFAULT_TIMEOUT = 30.0
MAX_RETRIES = 3
RETRY_DELAY_BASE = 1.0  # Base delay in seconds for exponential backoff
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


@dataclass
class ApolloContact:
    """Contact data from Apollo API."""
    apollo_person_id: str
    first_name: str
    last_name: str
    full_name: str
    title: Optional[str]
    headline: Optional[str]
    linkedin_url: Optional[str]
    email: Optional[str]
    email_status: Optional[str]
    organization_name: Optional[str]
    city: Optional[str]
    country: Optional[str]
    seniority: Optional[str]
    departments: List[str]
    raw_response: Dict[str, Any]


class ApolloClient:
    """
    Client for Apollo.io People Search API.

    FIX #1: All Apollo API calls isolated here. If endpoint changes,
    only this file needs updating.

    Features:
    - Connection pooling via reusable httpx.AsyncClient
    - Automatic retry with exponential backoff
    - Configurable timeouts

    Usage:
        client = ApolloClient()  # Uses APOLLO_API_KEY env var
        result = await client.search_people(
            organization_name="OpenAI",
            person_titles=["Recruiter", "Talent Acquisition"],
        )
    """

    # FIX #1: Centralized endpoint - change here if Apollo updates API
    BASE_URL = "https://api.apollo.io"
    PEOPLE_SEARCH_PATH = "/v1/mixed_people/search"  # Verify against Apollo docs

    def __init__(self, api_key: Optional[str] = None, timeout: float = DEFAULT_TIMEOUT):
        """
        Initialize Apollo client.

        Args:
            api_key: Apollo API key. If not provided, uses APOLLO_API_KEY env var.
            timeout: Request timeout in seconds.
        """
        self.api_key = api_key or os.getenv("APOLLO_API_KEY")
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

        if not self.api_key:
            logger.warning("APOLLO_API_KEY not set - Apollo search will not work")

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client with connection pooling."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client. Call this when done with the client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def is_available(self) -> bool:
        """Check if Apollo client is configured with an API key."""
        return bool(self.api_key)

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        json: Dict[str, Any],
    ) -> httpx.Response:
        """
        Make an HTTP request with automatic retry on transient failures.

        Args:
            method: HTTP method (GET, POST, etc.)
            url: Full URL to request
            json: JSON payload

        Returns:
            httpx.Response on success

        Raises:
            httpx.HTTPStatusError: On non-retryable error
            Exception: On connection failure after all retries
        """
        client = await self._get_client()
        last_exception: Optional[Exception] = None

        for attempt in range(MAX_RETRIES):
            try:
                response = await client.request(method, url, json=json)

                # Success or non-retryable error
                if response.status_code not in RETRYABLE_STATUS_CODES:
                    response.raise_for_status()
                    return response

                # Retryable error - log and retry
                logger.warning(
                    f"Apollo API returned {response.status_code}, "
                    f"attempt {attempt + 1}/{MAX_RETRIES}"
                )
                last_exception = httpx.HTTPStatusError(
                    f"HTTP {response.status_code}",
                    request=response.request,
                    response=response,
                )

            except (httpx.TimeoutException, httpx.ConnectError) as e:
                logger.warning(
                    f"Apollo API connection error: {e}, "
                    f"attempt {attempt + 1}/{MAX_RETRIES}"
                )
                last_exception = e

            # Exponential backoff before retry
            if attempt < MAX_RETRIES - 1:
                delay = RETRY_DELAY_BASE * (2 ** attempt)
                await asyncio.sleep(delay)

        # All retries exhausted
        raise last_exception or Exception("Apollo API request failed after all retries")

    async def search_people(
        self,
        organization_name: Optional[str] = None,
        organization_domain: Optional[str] = None,
        person_titles: Optional[List[str]] = None,
        person_seniorities: Optional[List[str]] = None,
        person_locations: Optional[List[str]] = None,  # FIX #5: Location filter
        keywords: Optional[str] = None,
        per_page: int = 5,
    ) -> List[ApolloContact]:
        """
        Search for people using Apollo's mixed_people/search endpoint.

        Args:
            organization_name: Company name (use domain when possible for accuracy)
            organization_domain: Company domain (e.g., "openai.com") - more reliable
            person_titles: List of job titles to match
            person_seniorities: entry, senior, manager, director, vp, c_suite, founder, owner
            person_locations: FIX #5 - List of locations (city, country) for locality
            keywords: Free-text search (industry, skills, etc.)
            per_page: Number of results (1-100)

        Returns:
            List of ApolloContact objects

        Raises:
            httpx.HTTPStatusError: If API returns error status
            Exception: For connection errors
        """
        if not self.api_key:
            logger.warning("Apollo API key not configured, returning empty results")
            return []

        # Build payload - only include non-None fields
        payload: Dict[str, Any] = {
            "api_key": self.api_key,
            "per_page": min(per_page, 100),
        }

        # Prefer domain over name for accuracy
        # Note: Apollo API expects q_organization_domains as a list
        if organization_domain:
            payload["q_organization_domains"] = [organization_domain]
        elif organization_name:
            payload["q_organization_name"] = organization_name

        if person_titles:
            payload["person_titles"] = person_titles
        if person_seniorities:
            payload["person_seniorities"] = person_seniorities
        if person_locations:
            payload["person_locations"] = person_locations  # FIX #5
        if keywords:
            payload["q_keywords"] = keywords

        try:
            logger.info(f"APOLLO_SEARCH org={organization_name or organization_domain} titles={person_titles}")

            response = await self._request_with_retry(
                method="POST",
                url=f"{self.BASE_URL}{self.PEOPLE_SEARCH_PATH}",
                json=payload,
            )
            data = response.json()

            # Parse response
            people = data.get("people", [])
            contacts = []

            for person in people:
                # Skip contacts with empty ID (would cause deduplication issues)
                person_id = person.get("id", "")
                if not person_id:
                    logger.warning(f"Skipping contact with empty Apollo ID: {person.get('name', 'unknown')}")
                    continue

                contact = ApolloContact(
                    apollo_person_id=person_id,
                    first_name=person.get("first_name", ""),
                    last_name=person.get("last_name", ""),
                    full_name=person.get("name", f"{person.get('first_name', '')} {person.get('last_name', '')}"),
                    title=person.get("title"),
                    headline=person.get("headline"),
                    linkedin_url=person.get("linkedin_url"),
                    email=person.get("email"),
                    email_status=person.get("email_status"),
                    organization_name=person.get("organization", {}).get("name") if person.get("organization") else None,
                    city=person.get("city"),
                    country=person.get("country"),
                    seniority=person.get("seniority"),
                    departments=person.get("departments", []),
                    raw_response=person,
                )
                contacts.append(contact)

            logger.info(f"APOLLO_RESULTS count={len(contacts)} org={organization_name or organization_domain}")
            return contacts

        except httpx.HTTPStatusError as e:
            logger.error(f"Apollo API error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Apollo API error: {e}")
            raise

    async def get_person_by_id(self, person_id: str) -> Optional[ApolloContact]:
        """
        Get a specific person by Apollo ID.

        Args:
            person_id: Apollo person ID

        Returns:
            ApolloContact or None if not found
        """
        if not self.api_key:
            return None

        try:
            response = await self._request_with_retry(
                method="POST",
                url=f"{self.BASE_URL}/v1/people/match",
                json={
                    "api_key": self.api_key,
                    "id": person_id,
                },
            )
            data = response.json()

            person = data.get("person")
            if not person:
                return None

            return ApolloContact(
                apollo_person_id=person.get("id", ""),
                first_name=person.get("first_name", ""),
                last_name=person.get("last_name", ""),
                full_name=person.get("name", ""),
                title=person.get("title"),
                headline=person.get("headline"),
                linkedin_url=person.get("linkedin_url"),
                email=person.get("email"),
                email_status=person.get("email_status"),
                organization_name=person.get("organization", {}).get("name") if person.get("organization") else None,
                city=person.get("city"),
                country=person.get("country"),
                seniority=person.get("seniority"),
                departments=person.get("departments", []),
                raw_response=person,
            )

        except Exception as e:
            logger.error(f"Apollo get_person error: {e}")
            return None


# Singleton instance
_apollo_client: Optional[ApolloClient] = None


def get_apollo_client() -> ApolloClient:
    """Get or create ApolloClient singleton."""
    global _apollo_client
    if _apollo_client is None:
        _apollo_client = ApolloClient()
    return _apollo_client
