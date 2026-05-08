"""
Prospeo.io People Search Provider - THIN implementation.

This provider implements ONLY Prospeo-specific logic:
- Provider metadata (name, base_url, endpoint)
- Auth configuration (X-KEY header via _get_headers)
- Request building (_build_search_payload)
- Response parsing (_parse_search_response)

All cross-cutting concerns are inherited from BaseContactProvider:
- HTTP client lifecycle
- Retry with exponential backoff
- Circuit breaker
- Timeout handling

LITMUS TESTS - This file must NOT have direct HTTP infrastructure:
- _request_with_retry() method
- _get_client() method
- direct httpx request calls (client.post / client.get / etc.)
  — httpx exception types may be referenced for typed except blocks
- search_people() override

API Docs: https://prospeo.io/api-docs
Endpoint: POST /search-person

Key Differences from Apollo:
- Auth via X-KEY header (not payload)
- Uses departments field (not titles)
- Different nested filter structure
- Email not returned in search (requires enrichment)

Usage:
    provider = get_prospeo_provider()
    result = await provider.search_people(SearchRequest(
        company_domain="stripe.com",
        departments=("Recruiting & Talent Acquisition",),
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


class ProspeoProvider(BaseContactProvider):
    """
    Prospeo.io People Search - thin provider extending BaseContactProvider.

    Prospeo API Specifics:
    - Auth: X-KEY header
    - Endpoint: POST /search-person
    - Departments: Uses person_department filter (not titles like Apollo)
    - Filter Format: Nested {include: [...]} structure

    This class implements ONLY Prospeo-specific logic. All cross-cutting
    concerns (HTTP, retry, circuit breaker) are inherited from base class.

    Example:
        provider = ProspeoProvider()
        result = await provider.search_people(SearchRequest(
            company_domain="stripe.com",
            departments=("Recruiting & Talent Acquisition",),
            limit=3,
        ))
    """

    # Department mapping from unified values to Prospeo-specific values
    # This enables consistent input across providers
    DEPARTMENT_MAP: Dict[str, str] = {
        # Recruiting/HR
        "recruiting": "Recruiting & Talent Acquisition",
        "recruiter": "Recruiting & Talent Acquisition",
        "talent": "Recruiting & Talent Acquisition",
        "hr": "Human Resources",
        "human resources": "Human Resources",
        "people": "Human Resources",
        # Technical
        "engineering": "Engineering & Technical",
        "technical": "Engineering & Technical",
        "software": "Software Development",
        "product": "Product Management",
        # Leadership
        "executive": "C-Suite",
        "c-suite": "C-Suite",
        "founder": "C-Suite",
        # Sales/Marketing
        "sales": "Sales",
        "marketing": "Marketing",
        "business development": "Business Development",
    }

    # Seniority mapping from unified values to Prospeo-specific values
    # Valid Prospeo values: Founder/Owner, C-Suite, Partner, Vice President,
    # Head, Director, Manager, Senior, Entry, Intern
    SENIORITY_MAP: Dict[str, str] = {
        "founder": "Founder/Owner",
        "owner": "Founder/Owner",
        "c_suite": "C-Suite",
        "c_level": "C-Suite",
        "vp": "Vice President",
        "vice_president": "Vice President",
        "head": "Head",
        "director": "Director",
        "manager": "Manager",
        "senior": "Senior",
        "entry": "Entry",
        "partner": "Partner",
        "intern": "Intern",
    }

    @property
    def provider_name(self) -> str:
        """Unique identifier for Prospeo provider."""
        return "prospeo"

    @property
    def base_url(self) -> str:
        """Prospeo API base URL."""
        return "https://api.prospeo.io"

    def _get_api_key_from_env(self) -> Optional[str]:
        """Get Prospeo API key from environment."""
        return os.getenv("PROSPEO_API_KEY")

    def _get_headers(self) -> Dict[str, str]:
        """
        Get HTTP headers for Prospeo API.

        Prospeo uses X-KEY header for authentication.
        """
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-KEY"] = self._api_key
        return headers

    def _get_search_endpoint(self) -> str:
        """Get Prospeo people search endpoint."""
        return "/search-person"

    def _build_search_payload(self, request: SearchRequest) -> Dict[str, Any]:
        """
        Convert unified SearchRequest to Prospeo-specific payload.

        Prospeo uses a nested filter structure:
        {
            "page": 1,
            "filters": {
                "company": {"websites": {"include": [...]}},
                "person_department": {"include": [...]},
                "person_seniority": {"include": [...]}
            }
        }

        Args:
            request: Unified SearchRequest

        Returns:
            Prospeo-specific payload dict
        """
        filters: Dict[str, Any] = {}

        # Company filter - Prospeo uses nested include format
        if request.company_domain:
            filters["company"] = {"websites": {"include": [request.company_domain]}}
        elif request.company_name:
            filters["company"] = {"names": {"include": [request.company_name]}}

        # Prospeo uses departments (prefer over titles)
        if request.departments:
            mapped_depts = [
                self.DEPARTMENT_MAP.get(d.lower(), d)
                for d in request.departments
            ]
            filters["person_department"] = {"include": mapped_depts}

        # Seniority filter
        if request.seniorities:
            mapped_seniorities = [
                self.SENIORITY_MAP.get(s.lower(), s)
                for s in request.seniorities
            ]
            filters["person_seniority"] = {"include": mapped_seniorities}

        # Location filter
        if request.locations:
            filters["person_location"] = {"include": list(request.locations)}

        return {
            "page": 1,
            "filters": filters,
        }

    def _parse_search_response(
        self,
        response_data: Dict[str, Any]
    ) -> List[ProviderContact]:
        """
        Parse Prospeo response into unified ProviderContact objects.

        Prospeo Response Structure:
        {
            "results": [
                {
                    "person": {
                        "person_id": "...",
                        "first_name": "...",
                        "last_name": "...",
                        "full_name": "...",
                        "current_job_title": "...",
                        "linkedin_url": "...",
                        "city": "...",
                        "country": "...",
                        "job_history": [
                            {"title": "...", "company_name": "...", "seniority": "...", "current": true}
                        ]
                    },
                    "company": {"name": "...", "website": "..."}
                }
            ]
        }

        Note: Email is NOT returned in search results - requires enrichment.

        Args:
            response_data: Raw JSON response from Prospeo API

        Returns:
            List of ProviderContact objects
        """
        contacts = []

        for result in response_data.get("results", []):
            person = result.get("person", {})
            company = result.get("company", {})

            # Skip contacts with empty ID
            person_id = person.get("person_id", "")
            if not person_id:
                logger.debug("Skipping Prospeo contact with empty ID")
                continue

            # Extract current job info from job_history
            current_job = None
            for job in person.get("job_history", []):
                if job.get("current"):
                    current_job = job
                    break

            first_name = person.get("first_name", "")
            last_name = person.get("last_name", "")

            # Get title from current_job_title or current job in history
            title = person.get("current_job_title")
            if not title and current_job:
                title = current_job.get("title")

            # Get organization name from current job or company
            organization_name = None
            if current_job:
                organization_name = current_job.get("company_name")
            if not organization_name:
                organization_name = company.get("name")

            # Get seniority from current job
            seniority = None
            if current_job:
                seniority = current_job.get("seniority")

            contacts.append(ProviderContact(
                provider_id=person_id,
                provider_name="prospeo",
                first_name=first_name,
                last_name=last_name,
                full_name=person.get("full_name") or f"{first_name} {last_name}".strip(),
                title=title,
                headline=None,  # Prospeo doesn't return headline
                linkedin_url=person.get("linkedin_url"),
                email=None,  # Not returned in search - requires enrichment
                organization_name=organization_name,
                city=person.get("city"),
                country=person.get("country"),
                seniority=seniority,
                departments=[],  # Not directly returned
            ))

        return contacts

    async def enrich_person(
        self,
        linkedin_url: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        company_domain: Optional[str] = None,
    ) -> Optional[str]:
        """
        Enrich a person to get their full email address.

        Uses Prospeo's enrich-person endpoint. Costs 1 credit per match.
        LinkedIn URL is the most reliable identifier.

        Args:
            linkedin_url: Person's LinkedIn URL (preferred)
            first_name: Person's first name
            last_name: Person's last name
            company_domain: Company website domain

        Returns:
            Full email address if found, None otherwise
        """
        if not linkedin_url and not (first_name and last_name and company_domain):
            logger.warning("PROSPEO_ENRICH: Insufficient data for enrichment")
            return None

        # Build request data
        data: Dict[str, Any] = {"only_verified_email": True}

        if linkedin_url:
            data["data"] = {"linkedin_url": linkedin_url}
        else:
            data["data"] = {
                "first_name": first_name,
                "last_name": last_name,
                "company_website": company_domain,
            }

        # Audit fix: route enrichment through BaseContactProvider so it gets
        # the same retry-with-backoff and connection-pool resilience as
        # search_people(). The 10s per-call timeout is preserved as the
        # tighter enrichment SLA. Non-2xx and post-retry transport errors
        # return None to preserve the prior best-effort enrichment contract.
        try:
            response = await self._request_with_retry(
                method="POST",
                url=f"{self.base_url}/enrich-person",
                json=data,
                timeout=10.0,
            )
        except httpx.HTTPStatusError as e:
            logger.warning(f"PROSPEO_ENRICH_HTTP_ERROR status={e.response.status_code}")
            return None
        except (httpx.HTTPError, asyncio.TimeoutError, TimeoutError, OSError) as e:
            logger.warning(f"PROSPEO_ENRICH_TRANSPORT_ERROR: {e}")
            return None

        try:
            result = response.json()
            if result.get("error"):
                logger.warning(f"PROSPEO_ENRICH_API_ERROR: {result.get('message')}")
                return None
            person = result.get("person", {})
            email_data = person.get("email", {})
            email = email_data.get("email") if isinstance(email_data, dict) else email_data
            if email and "@" in str(email) and "*" not in str(email):
                logger.info(f"PROSPEO_ENRICH_SUCCESS email={email[:3]}***")
                return email
            logger.debug("PROSPEO_ENRICH: Email still masked or not found")
            return None
        except (ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; enrichment parsing can fail on expected shape errors.
            logger.warning(f"PROSPEO_ENRICH_PARSE_ERROR: {e}")
            return None


# Module-level singleton for performance (connection pooling)
_prospeo_provider: Optional[ProspeoProvider] = None


def get_prospeo_provider() -> ProspeoProvider:
    """
    Get or create ProspeoProvider singleton.

    Using a singleton ensures connection pooling benefits are realized
    across multiple requests within the same process.

    Returns:
        Configured ProspeoProvider instance
    """
    global _prospeo_provider
    if _prospeo_provider is None:
        _prospeo_provider = ProspeoProvider()
    return _prospeo_provider


def reset_prospeo_provider() -> None:
    """
    Reset the Prospeo provider singleton.

    Use for testing or when configuration changes.
    """
    global _prospeo_provider
    _prospeo_provider = None
