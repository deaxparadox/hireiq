"""
Prospeo.io People Search & Enrichment API Client.

Prospeo is used as a secondary/fallback source in waterfall enrichment.
Apollo is tried first, then Prospeo fills gaps.

API Docs: https://prospeo.io/api-docs
Endpoints:
- POST /search-person - Find people by company + filters (1 credit = 25 results)
- POST /enrich-person - Get email/phone from person data (1 credit = email, 10 = mobile)
- POST /domain-search - Find all emails at a domain (1 credit = 50 emails)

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
RETRY_DELAY_BASE = 1.0
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


@dataclass
class ProspeoContact:
    """Contact data from Prospeo API."""
    prospeo_person_id: str
    first_name: str
    last_name: str
    full_name: str
    title: Optional[str]
    linkedin_url: Optional[str]
    email: Optional[str]
    email_verified: Optional[bool]
    phone: Optional[str]
    organization_name: Optional[str]
    organization_domain: Optional[str]
    city: Optional[str]
    country: Optional[str]
    seniority: Optional[str]
    source: str = "prospeo"
    raw_response: Dict[str, Any] = None

    def __post_init__(self):
        if self.raw_response is None:
            self.raw_response = {}


class ProspeoClient:
    """
    Client for Prospeo.io People Search & Enrichment API.

    Used as secondary source in waterfall enrichment after Apollo.

    Usage:
        client = ProspeoClient()  # Uses PROSPEO_API_KEY env var

        # Search for people at a company
        results = await client.search_people(
            company_domains=["stripe.com"],
            person_titles=["Recruiter", "Engineering Manager"],
        )

        # Enrich a person to get email
        enriched = await client.enrich_person(
            first_name="John",
            last_name="Doe",
            company_domain="stripe.com"
        )
    """

    BASE_URL = "https://api.prospeo.io"

    # Endpoints
    SEARCH_PERSON_PATH = "/search-person"
    ENRICH_PERSON_PATH = "/enrich-person"
    DOMAIN_SEARCH_PATH = "/domain-search"

    def __init__(self, api_key: Optional[str] = None, timeout: float = DEFAULT_TIMEOUT):
        """
        Initialize Prospeo client.

        Args:
            api_key: Prospeo API key. If not provided, uses PROSPEO_API_KEY env var.
            timeout: Request timeout in seconds.
        """
        self.api_key = api_key or os.getenv("PROSPEO_API_KEY")
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None

        if not self.api_key:
            logger.warning("PROSPEO_API_KEY not set - Prospeo search will not work")

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client with connection pooling."""
        if self._client is None or self._client.is_closed:
            headers = {}
            if self.api_key:
                # Prospeo uses X-KEY header for authentication
                headers["X-KEY"] = self.api_key
                headers["Content-Type"] = "application/json"

            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
                headers=headers,
            )
        return self._client

    async def close(self) -> None:
        """Close the HTTP client. Call this when done with the client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def is_available(self) -> bool:
        """Check if Prospeo client is configured with an API key."""
        return bool(self.api_key)

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        json: Dict[str, Any],
    ) -> httpx.Response:
        """
        Make an HTTP request with automatic retry on transient failures.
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
                    f"Prospeo API returned {response.status_code}, "
                    f"attempt {attempt + 1}/{MAX_RETRIES}"
                )
                last_exception = httpx.HTTPStatusError(
                    f"HTTP {response.status_code}",
                    request=response.request,
                    response=response,
                )

            except (httpx.TimeoutException, httpx.ConnectError) as e:
                logger.warning(
                    f"Prospeo API connection error: {e}, "
                    f"attempt {attempt + 1}/{MAX_RETRIES}"
                )
                last_exception = e

            # Exponential backoff before retry
            if attempt < MAX_RETRIES - 1:
                delay = RETRY_DELAY_BASE * (2 ** attempt)
                await asyncio.sleep(delay)

        # All retries exhausted
        raise last_exception or Exception("Prospeo API request failed after all retries")

    # Valid Prospeo department values for common contact types
    DEPARTMENT_MAP = {
        # Recruiting/HR contacts
        "recruiter": "Recruiting & Talent Acquisition",
        "talent": "Recruiting & Talent Acquisition",
        "hr": "Human Resources",
        "people": "Human Resources",
        # Engineering/Technical contacts
        "engineering": "Engineering & Technical",
        "technical": "Engineering & Technical",
        "software": "Software Development",
        "product": "Product Management",
        # Leadership
        "executive": "C-Suite",
        "founder": "C-Suite",
        "ceo": "Chief Executive",
        "cto": "Information Technology Executive",
        # Sales
        "sales": "Sales",
        "business development": "Business Development",
        # Marketing
        "marketing": "Marketing",
    }

    async def search_people(
        self,
        company_names: Optional[List[str]] = None,
        company_domains: Optional[List[str]] = None,
        person_departments: Optional[List[str]] = None,
        person_seniorities: Optional[List[str]] = None,
        person_locations: Optional[List[str]] = None,
        industries: Optional[List[str]] = None,
        page: int = 1,
        per_page: int = 25,
    ) -> List[ProspeoContact]:
        """
        Search for people using Prospeo's search-person endpoint.

        Note: This endpoint returns person data but NOT email/phone.
        Use enrich_person() to get contact details.

        Args:
            company_names: List of company names to search (max 500)
            company_domains: List of company domains to search (max 500) - more accurate
            person_departments: List of departments (use DEPARTMENT_MAP keys or exact Prospeo values)
                               e.g., ["recruiter", "engineering"] or ["Recruiting & Talent Acquisition"]
            person_seniorities: founder, c_level, vp, director, manager, senior, entry
            person_locations: List of locations (city, country)
            industries: List of industries to filter
            page: Page number (1-indexed)
            per_page: Results per page (max 25)

        Returns:
            List of ProspeoContact objects (without email - need to enrich)
        """
        if not self.api_key:
            logger.warning("Prospeo API key not configured, returning empty results")
            return []

        # Build filters - Prospeo uses nested include/exclude format
        filters: Dict[str, Any] = {}

        # Company filters - MUST use nested include format
        if company_domains:
            filters["company"] = {"websites": {"include": company_domains[:500]}}
        elif company_names:
            filters["company"] = {"names": {"include": company_names[:500]}}

        # Department filter - map friendly names to Prospeo values
        if person_departments:
            mapped_depts = []
            for dept in person_departments:
                # Check if it's a shorthand key or already a valid Prospeo value
                mapped = self.DEPARTMENT_MAP.get(dept.lower(), dept)
                mapped_depts.append(mapped)
            filters["person_department"] = {"include": mapped_depts}

        if person_seniorities:
            # Map to Prospeo seniority values
            # Valid values: Founder/Owner, C-Suite, Partner, Vice President, Head, Director, Manager, Senior, Entry, Intern
            seniority_map = {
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
            mapped = [seniority_map.get(s.lower(), s) for s in person_seniorities]
            filters["person_seniority"] = {"include": mapped}

        if person_locations:
            filters["person_location"] = {"include": person_locations}

        if industries:
            filters["company_industry"] = {"include": industries}

        payload = {
            "page": page,
            "filters": filters,
        }

        try:
            logger.info(f"PROSPEO_SEARCH companies={company_names or company_domains} departments={person_departments}")

            response = await self._request_with_retry(
                method="POST",
                url=f"{self.BASE_URL}{self.SEARCH_PERSON_PATH}",
                json=payload,
            )
            data = response.json()

            # Check for API error
            if data.get("error"):
                logger.error(f"Prospeo API error: {data.get('message', 'Unknown error')}")
                return []

            # Parse results
            results = data.get("results", [])
            contacts = []

            for result in results:
                person = result.get("person", {})
                company = result.get("company", {})

                person_id = person.get("person_id", "")
                if not person_id:
                    continue

                # Get current job info from job_history if available
                current_job = None
                job_history = person.get("job_history", [])
                for job in job_history:
                    if job.get("current"):
                        current_job = job
                        break

                # Extract seniority from current job or person data
                seniority = None
                if current_job:
                    seniority = current_job.get("seniority")

                contact = ProspeoContact(
                    prospeo_person_id=person_id,
                    first_name=person.get("first_name", ""),
                    last_name=person.get("last_name", ""),
                    full_name=person.get("full_name", f"{person.get('first_name', '')} {person.get('last_name', '')}".strip()),
                    title=person.get("current_job_title") or (current_job.get("title") if current_job else None),
                    linkedin_url=person.get("linkedin_url"),
                    email=None,  # Not returned in search - need to enrich
                    email_verified=None,
                    phone=None,  # Not returned in search - need to enrich
                    organization_name=current_job.get("company_name") if current_job else company.get("name"),
                    organization_domain=company.get("website"),
                    city=person.get("city"),
                    country=person.get("country"),
                    seniority=seniority,
                    source="prospeo",
                    raw_response=result,
                )
                contacts.append(contact)

            logger.info(f"PROSPEO_RESULTS count={len(contacts)} companies={company_names or company_domains}")
            return contacts

        except httpx.HTTPStatusError as e:
            logger.error(f"Prospeo API error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Prospeo API error: {e}")
            raise

    async def enrich_person(
        self,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        full_name: Optional[str] = None,
        company_name: Optional[str] = None,
        company_domain: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        person_id: Optional[str] = None,
        include_mobile: bool = False,
        only_verified: bool = True,
    ) -> Optional[ProspeoContact]:
        """
        Enrich a person to get their email (and optionally phone).

        Must provide one of:
        - first_name + last_name + company info
        - full_name + company info
        - linkedin_url alone
        - person_id from search results

        Args:
            first_name: Person's first name
            last_name: Person's last name
            full_name: Person's full name (alternative to first+last)
            company_name: Company name
            company_domain: Company domain (more accurate)
            linkedin_url: LinkedIn profile URL
            person_id: Prospeo person ID from search results
            include_mobile: Include mobile number (costs 10 credits vs 1)
            only_verified: Only return if email is verified

        Returns:
            ProspeoContact with email populated, or None if not found
        """
        if not self.api_key:
            logger.warning("Prospeo API key not configured")
            return None

        # Build data payload
        data: Dict[str, Any] = {}

        if person_id:
            data["person_id"] = person_id
        elif linkedin_url:
            data["linkedin_url"] = linkedin_url
        elif full_name and (company_name or company_domain):
            data["full_name"] = full_name
            if company_domain:
                data["company_website"] = company_domain
            else:
                data["company_name"] = company_name
        elif first_name and last_name and (company_name or company_domain):
            data["first_name"] = first_name
            data["last_name"] = last_name
            if company_domain:
                data["company_website"] = company_domain
            else:
                data["company_name"] = company_name
        else:
            logger.warning("Insufficient data for Prospeo enrichment")
            return None

        payload: Dict[str, Any] = {"data": data}

        if only_verified:
            payload["only_verified_email"] = True
        if include_mobile:
            payload["enrich_mobile"] = True

        try:
            logger.info(f"PROSPEO_ENRICH name={first_name} {last_name} company={company_domain or company_name}")

            response = await self._request_with_retry(
                method="POST",
                url=f"{self.BASE_URL}{self.ENRICH_PERSON_PATH}",
                json=payload,
            )
            data = response.json()

            if data.get("error"):
                logger.warning(f"Prospeo enrich failed: {data.get('message', 'No match found')}")
                return None

            person = data.get("person", {})
            company = data.get("company", {})

            if not person:
                return None

            return ProspeoContact(
                prospeo_person_id=person.get("id", ""),
                first_name=person.get("first_name", ""),
                last_name=person.get("last_name", ""),
                full_name=person.get("full_name", ""),
                title=person.get("title"),
                linkedin_url=person.get("linkedin_url"),
                email=person.get("email"),
                email_verified=person.get("email_verified"),
                phone=person.get("mobile"),
                organization_name=company.get("name"),
                organization_domain=company.get("website"),
                city=person.get("city"),
                country=person.get("country"),
                seniority=person.get("seniority"),
                source="prospeo",
                raw_response=data,
            )

        except Exception as e:
            logger.error(f"Prospeo enrich error: {e}")
            return None

    async def domain_search(
        self,
        domain: str,
        limit: int = 50,
    ) -> List[ProspeoContact]:
        """
        Find all email addresses at a domain.

        This is useful when you want all contacts at a company,
        not just specific titles.

        Args:
            domain: Company domain (e.g., "stripe.com")
            limit: Max results to return (charged per 50)

        Returns:
            List of ProspeoContact objects with emails
        """
        if not self.api_key:
            logger.warning("Prospeo API key not configured")
            return []

        payload = {
            "domain": domain,
            "limit": min(limit, 100),
        }

        try:
            logger.info(f"PROSPEO_DOMAIN_SEARCH domain={domain}")

            response = await self._request_with_retry(
                method="POST",
                url=f"{self.BASE_URL}{self.DOMAIN_SEARCH_PATH}",
                json=payload,
            )
            data = response.json()

            if data.get("error"):
                logger.warning(f"Prospeo domain search failed: {data.get('message')}")
                return []

            emails = data.get("emails", [])
            contacts = []

            for item in emails:
                contact = ProspeoContact(
                    prospeo_person_id=item.get("id", ""),
                    first_name=item.get("first_name", ""),
                    last_name=item.get("last_name", ""),
                    full_name=f"{item.get('first_name', '')} {item.get('last_name', '')}".strip(),
                    title=item.get("title"),
                    linkedin_url=item.get("linkedin_url"),
                    email=item.get("email"),
                    email_verified=item.get("verified"),
                    phone=None,
                    organization_name=item.get("company_name"),
                    organization_domain=domain,
                    city=None,
                    country=None,
                    seniority=item.get("seniority"),
                    source="prospeo",
                    raw_response=item,
                )
                contacts.append(contact)

            logger.info(f"PROSPEO_DOMAIN_RESULTS count={len(contacts)} domain={domain}")
            return contacts

        except Exception as e:
            logger.error(f"Prospeo domain search error: {e}")
            return []


# Singleton instance
_prospeo_client: Optional[ProspeoClient] = None


def get_prospeo_client() -> ProspeoClient:
    """Get or create ProspeoClient singleton."""
    global _prospeo_client
    if _prospeo_client is None:
        _prospeo_client = ProspeoClient()
    return _prospeo_client
