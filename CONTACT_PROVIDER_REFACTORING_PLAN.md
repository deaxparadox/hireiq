# Contact Service Refactoring Plan - Inheritance-Based (v2)

## Objective
Refactor contact providers using proper inheritance from BaseContactProvider, eliminating ALL code duplication and ensuring cross-cutting concerns live in ONE place.

## Non-Negotiables

### 1. BaseContactProvider MUST own ALL cross-cutting behavior
**No retry, timeout, circuit breaker, or HTTP logic in:**
- ContactService
- ApolloProvider
- ProspeoProvider

**Providers only implement:**
- `_build_search_payload()`
- `_parse_search_response()`
- Auth configuration (header or payload)

### 2. ContactService MUST NOT know provider quirks
ContactService should:
- Accept a ContactProvider interface
- Call `provider.search_people(request)` → returns `ProviderResult`
- Check `result.contacts` and `result.status` only
- **NO exception catching for provider mechanics (circuit breaker, rate limits, etc.)**

### 3. base_provider.py MUST be unavoidable
**Real litmus test (NOT import errors):**
- ApolloProvider does NOT implement retries/circuit/timeout/HTTP
- ApolloProvider does NOT override `search_people()`
- Removing BaseContactProvider breaks functionality because `search_people()` is inherited

---

## Architecture Fixes from GPT-5.2 Review

### Fix 1: ProviderResult instead of exceptions
**Problem:** ContactService catching `CircuitBreakerOpen` leaks provider mechanics.

**Solution:** `search_people()` returns `ProviderResult`, never raises for expected control flow.

```python
@dataclass
class ProviderResult:
    contacts: List[ProviderContact]
    status: Literal["ok", "unavailable", "circuit_open", "rate_limited", "error"]
    error_message: Optional[str] = None
```

### Fix 2: SearchRequest includes titles
**Problem:** Missing `titles` field causes functional regression for Apollo.

**Solution:** Include both titles and departments - let providers decide which to use.

```python
@dataclass
class SearchRequest:
    company_name: Optional[str] = None
    company_domain: Optional[str] = None
    titles: Optional[List[str]] = None        # Apollo uses this
    departments: Optional[List[str]] = None   # Prospeo uses this
    seniorities: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    keywords: Optional[str] = None
    limit: int = 5
```

### Fix 3: Remove raw_response from ProviderContact
**Problem:** `raw_response` leaks provider schemas and is expensive.

**Solution:** Gate it behind debug flag or log separately.

```python
@dataclass
class ProviderContact:
    provider_id: str
    provider_name: str
    first_name: str
    last_name: str
    full_name: str
    title: Optional[str]
    headline: Optional[str]
    linkedin_url: Optional[str]
    email: Optional[str]
    organization_name: Optional[str]
    city: Optional[str]
    country: Optional[str]
    seniority: Optional[str]
    departments: List[str]
    # NO raw_response - log separately if needed for debugging
```

### Fix 4: Support both header auth and payload auth
**Problem:** Apollo uses api_key in payload, Prospeo uses X-KEY header.

**Solution:** Add `_augment_payload_with_auth()` hook in BaseContactProvider.

```python
class BaseContactProvider(ABC):
    def _augment_payload_with_auth(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Override to add auth to payload (e.g., Apollo). Default: no-op."""
        return payload

    async def search_people(self, request: SearchRequest) -> ProviderResult:
        # ...
        payload = self._build_search_payload(request)
        payload = self._augment_payload_with_auth(payload)  # Hook for payload auth
        # ...
```

### Fix 5: Loop contact specs, one request per spec (CRITICAL)
**Problem:** Collapsing "2 recruiters + 1 hiring manager" into one broad request loses intent.

**Solution:** Keep `_fetch_from_provider()` that iterates specs and issues one request per spec.

```python
# ContactService._fetch_from_provider()
async def _fetch_from_provider(
    self,
    provider: ContactProvider,
    company_name: str,
    company_domain: Optional[str],
    tier: str,
    is_startup: bool,
    target_role: Optional[str],
    target_function: Optional[str],
    user_location: Optional[str],
) -> Tuple[List[Contact], ProviderResult]:
    """
    Fetch contacts from provider, iterating contact specs.

    Returns (contacts, last_result) where last_result indicates provider health.
    """
    contact_specs = self._inference.get_contact_types_direct(
        tier=tier, is_startup=is_startup, user_target_role=target_role
    )

    all_contacts = []
    last_result = None

    for spec in contact_specs:
        # Build one SearchRequest per spec (preserves intent)
        request = SearchRequest(
            company_name=company_name,
            company_domain=company_domain,
            titles=self._inference.get_titles_for_spec(spec, target_function),
            departments=self._inference.get_departments_for_spec(spec, target_function),
            seniorities=self._inference.get_seniorities_for_spec(spec),
            locations=[user_location] if user_location else None,
            limit=spec.count,
        )

        result = await provider.search_people(request)
        last_result = result

        if result.status != "ok":
            # Provider unhealthy - don't continue with this provider
            break

        # Slice to spec.count and convert to Contact
        for provider_contact in result.contacts[:spec.count]:
            contact = self._convert_to_contact(provider_contact, spec, ...)
            all_contacts.append(contact)

    return all_contacts, last_result
```

### Fix 6: Correct litmus tests
**Wrong:** "ApolloProvider cannot instantiate without BaseContactProvider (import error)"

**Correct:**
- [ ] ApolloProvider does NOT have `_request_with_retry()` method
- [ ] ApolloProvider does NOT have `_get_client()` method
- [ ] ApolloProvider does NOT import `httpx`
- [ ] ApolloProvider does NOT override `search_people()`
- [ ] ProspeoProvider same as above
- [ ] ContactService does NOT catch `CircuitBreakerOpen` or any provider exceptions

### Fix 7: Backwards compatibility via factory
**Problem:** `ApolloClient = ApolloProvider` alias may break if signatures changed.

**Solution:** Keep `get_apollo_client()` returning provider with new protocol. Deprecate direct instantiation.

```python
# __init__.py

# New exports (preferred)
from .apollo_provider import ApolloProvider, get_apollo_provider
from .prospeo_provider import ProspeoProvider, get_prospeo_provider

# Legacy compatibility - returns new provider implementing old interface
def get_apollo_client() -> ApolloProvider:
    """Deprecated: Use get_apollo_provider() instead."""
    import warnings
    warnings.warn("get_apollo_client() is deprecated, use get_apollo_provider()", DeprecationWarning)
    return get_apollo_provider()

# Keep ApolloContact/ProspeoContact as type aliases for gradual migration
```

---

## Target Architecture (Corrected)

```
┌─────────────────────────────────────────────────────────────────┐
│                       ContactService                             │
│  - Accepts List[ContactProvider]                                │
│  - Calls _fetch_from_provider() which loops contact_specs       │
│  - Each spec → one SearchRequest → one provider.search_people() │
│  - Checks result.contacts and result.status (NO exceptions)     │
│  - Handles: cache, fallback, business logic ONLY                │
└─────────────────────────────────────────────────────────────────┘
                              │
                    search_people(SearchRequest) → ProviderResult
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    BaseContactProvider (ABC)                     │
│  OWNS ALL CROSS-CUTTING CONCERNS:                               │
│  - HTTP client lifecycle (connection pooling)                   │
│  - Retry with exponential backoff                               │
│  - Circuit breaker state (internal, never exposed via exception)│
│  - Timeout handling                                             │
│  - Error logging                                                │
│                                                                 │
│  Template Method: search_people(SearchRequest) → ProviderResult │
│  1. Check circuit breaker → return ProviderResult(status="circuit_open") │
│  2. Call _build_search_payload(request)                         │
│  3. Call _augment_payload_with_auth(payload)                    │
│  4. Make HTTP request with retry                                │
│  5. Call _parse_search_response(data)                           │
│  6. Record success/failure to circuit breaker                   │
│  7. Return ProviderResult(contacts=[...], status="ok")          │
└─────────────────────────────────────────────────────────────────┘
                              │
               ┌──────────────┴──────────────┐
               │                             │
               ▼                             ▼
┌──────────────────────────┐   ┌──────────────────────────┐
│   ApolloProvider         │   │   ProspeoProvider        │
│   (extends Base)         │   │   (extends Base)         │
│                          │   │                          │
│   THIN - Only:           │   │   THIN - Only:           │
│   - provider_name        │   │   - provider_name        │
│   - base_url             │   │   - base_url             │
│   - _get_api_key_from_env│   │   - _get_api_key_from_env│
│   - _get_headers()       │   │   - _get_headers()       │
│   - _get_search_endpoint │   │   - _get_search_endpoint │
│   - _build_search_payload│   │   - _build_search_payload│
│   - _parse_search_resp   │   │   - _parse_search_resp   │
│   - _augment_payload_auth│   │                          │
│     (adds api_key)       │   │   (uses header auth)     │
│                          │   │                          │
│   NO retry, timeout,     │   │   NO retry, timeout,     │
│   circuit breaker, HTTP  │   │   circuit breaker, HTTP  │
└──────────────────────────┘   └──────────────────────────┘
```

---

## Implementation Steps

### Step 1: Create/Update provider_protocol.py

```python
# backend/services/contacts/provider_protocol.py
"""
Protocol types for contact providers.

These types define the contract between ContactService and providers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Protocol

from config.settings import settings


class ProviderStatus(str, Enum):
    """Provider health status."""
    OK = "ok"
    UNAVAILABLE = "unavailable"      # API key not configured
    CIRCUIT_OPEN = "circuit_open"    # Circuit breaker tripped
    RATE_LIMITED = "rate_limited"    # 429 response
    ERROR = "error"                  # Other errors


@dataclass
class SearchRequest:
    """
    Unified search request for all providers.

    Includes both titles (Apollo) and departments (Prospeo) to let
    each provider use what works best for their API.
    """
    company_name: Optional[str] = None
    company_domain: Optional[str] = None
    titles: Optional[List[str]] = None        # Apollo prefers this
    departments: Optional[List[str]] = None   # Prospeo prefers this
    seniorities: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    keywords: Optional[str] = None
    limit: int = 5


@dataclass
class ProviderContact:
    """
    Unified contact from any provider.

    Note: raw_response intentionally excluded to avoid leaking provider schemas.
    Debug info should be logged separately.
    """
    provider_id: str              # apollo_person_id or prospeo_person_id
    provider_name: str            # "apollo" or "prospeo"
    first_name: str
    last_name: str
    full_name: str
    title: Optional[str] = None
    headline: Optional[str] = None
    linkedin_url: Optional[str] = None
    email: Optional[str] = None
    organization_name: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    seniority: Optional[str] = None
    departments: List[str] = field(default_factory=list)


@dataclass
class ProviderResult:
    """
    Result from provider.search_people().

    Providers return this instead of raising exceptions for expected control flow.
    ContactService only checks contacts and status - no exception knowledge.
    """
    contacts: List[ProviderContact]
    status: ProviderStatus
    error_message: Optional[str] = None


class CircuitBreakerState:
    """
    Tracks circuit breaker state for a provider.

    Internal to BaseContactProvider - not exposed to ContactService.
    """
    def __init__(self):
        self.failure_count: int = 0
        self.is_open: bool = False
        self.opened_at: Optional[datetime] = None

    def should_allow_request(self, timeout_seconds: float) -> bool:
        """Check if circuit allows request (closed or half-open)."""
        if not self.is_open:
            return True

        # Check if timeout elapsed (half-open state)
        if self.opened_at:
            elapsed = (datetime.now() - self.opened_at).total_seconds()
            return elapsed >= timeout_seconds

        return False

    def record_success(self) -> None:
        """Record successful request - reset circuit."""
        self.failure_count = 0
        self.is_open = False
        self.opened_at = None

    def record_failure(self, threshold: int) -> None:
        """Record failed request - potentially trip circuit."""
        self.failure_count += 1
        if self.failure_count >= threshold:
            self.is_open = True
            self.opened_at = datetime.now()

    def get_retry_after(self, timeout_seconds: float) -> Optional[float]:
        """Get seconds until circuit allows retry."""
        if not self.is_open or not self.opened_at:
            return None
        elapsed = (datetime.now() - self.opened_at).total_seconds()
        remaining = timeout_seconds - elapsed
        return max(0, remaining)


@dataclass
class ProviderConfig:
    """Configuration for provider behavior."""
    timeout_seconds: float = 30.0
    max_retries: int = 3
    retry_delay_base: float = 1.0
    max_connections: int = 10
    max_keepalive_connections: int = 5
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: float = 60.0


def get_provider_config() -> ProviderConfig:
    """Get provider config from settings."""
    return ProviderConfig(
        timeout_seconds=getattr(settings, 'provider_timeout', 30.0),
        max_retries=getattr(settings, 'provider_max_retries', 3),
        circuit_breaker_threshold=getattr(settings, 'circuit_breaker_threshold', 5),
        circuit_breaker_timeout=getattr(settings, 'circuit_breaker_timeout', 60.0),
    )


class ContactProvider(Protocol):
    """
    Protocol for contact providers.

    ContactService depends on this interface, not concrete providers.
    """
    @property
    def provider_name(self) -> str: ...

    def is_available(self) -> bool: ...

    async def search_people(self, request: SearchRequest) -> ProviderResult: ...

    async def close(self) -> None: ...
```

### Step 2: Update base_provider.py

Key changes:
- `search_people()` returns `ProviderResult`, never raises for expected control flow
- Add `_augment_payload_with_auth()` hook for payload-based auth
- Circuit breaker status returned via `ProviderResult.status`, not exception

```python
# backend/services/contacts/base_provider.py (key changes only)

class BaseContactProvider(ABC):
    """
    Abstract base class for contact providers.

    OWNS ALL CROSS-CUTTING CONCERNS:
    - HTTP client lifecycle
    - Retry with exponential backoff
    - Circuit breaker (internal, returns status not exception)
    - Timeout handling
    """

    # ... existing __init__, abstract methods ...

    def _augment_payload_with_auth(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Override to add auth to payload (e.g., Apollo api_key).
        Default: no-op (auth via headers).
        """
        return payload

    async def search_people(self, request: SearchRequest) -> ProviderResult:
        """
        Search for people matching the request criteria.

        Returns ProviderResult with status - NEVER raises for expected control flow.
        """
        if not self.is_available():
            return ProviderResult(
                contacts=[],
                status=ProviderStatus.UNAVAILABLE,
                error_message=f"{self.provider_name} API key not configured"
            )

        # Check circuit breaker - return status, don't raise
        if not self._circuit_breaker.should_allow_request(
            self.config.circuit_breaker_timeout
        ):
            retry_after = self._circuit_breaker.get_retry_after(
                self.config.circuit_breaker_timeout
            )
            return ProviderResult(
                contacts=[],
                status=ProviderStatus.CIRCUIT_OPEN,
                error_message=f"Circuit open, retry after {retry_after:.0f}s"
            )

        try:
            # Build request
            payload = self._build_search_payload(request)
            payload = self._augment_payload_with_auth(payload)  # Auth hook
            endpoint = f"{self.base_url}{self._get_search_endpoint()}"

            logger.info(
                f"{self.provider_name.upper()}_SEARCH "
                f"company={request.company_domain or request.company_name}"
            )

            # Make request with retries
            response = await self._request_with_retry(
                method="POST",
                url=endpoint,
                json=payload,
            )
            response_data = response.json()

            # Check for API-level errors
            if response_data.get("error"):
                self._circuit_breaker.record_failure(
                    self.config.circuit_breaker_threshold
                )
                return ProviderResult(
                    contacts=[],
                    status=ProviderStatus.ERROR,
                    error_message=response_data.get("message", "Unknown error")
                )

            # Parse response
            contacts = self._parse_search_response(response_data)
            self._circuit_breaker.record_success()

            logger.info(
                f"{self.provider_name.upper()}_RESULTS "
                f"count={len(contacts)}"
            )

            return ProviderResult(
                contacts=contacts,
                status=ProviderStatus.OK
            )

        except httpx.HTTPStatusError as e:
            self._circuit_breaker.record_failure(
                self.config.circuit_breaker_threshold
            )
            if e.response.status_code == 429:
                return ProviderResult(
                    contacts=[],
                    status=ProviderStatus.RATE_LIMITED,
                    error_message="Rate limit exceeded"
                )
            return ProviderResult(
                contacts=[],
                status=ProviderStatus.ERROR,
                error_message=f"HTTP {e.response.status_code}"
            )

        except Exception as e:
            logger.error(f"{self.provider_name} error: {e}", exc_info=True)
            self._circuit_breaker.record_failure(
                self.config.circuit_breaker_threshold
            )
            return ProviderResult(
                contacts=[],
                status=ProviderStatus.ERROR,
                error_message=str(e)
            )
```

### Step 3: Create apollo_provider.py (thin)

```python
# backend/services/contacts/apollo_provider.py
"""
Apollo.io People Search Provider - THIN implementation.

Only implements:
- Provider metadata (name, base_url, endpoint)
- Auth configuration (api_key in payload)
- Request building (_build_search_payload)
- Response parsing (_parse_search_response)

NO retry, timeout, circuit breaker, or HTTP client code.
"""

import os
import logging
from typing import Any, Dict, List, Optional

from .base_provider import BaseContactProvider
from .provider_protocol import ProviderContact, SearchRequest

logger = logging.getLogger(__name__)


class ApolloProvider(BaseContactProvider):
    """Apollo.io People Search - thin provider extending BaseContactProvider."""

    @property
    def provider_name(self) -> str:
        return "apollo"

    @property
    def base_url(self) -> str:
        return "https://api.apollo.io"

    def _get_api_key_from_env(self) -> Optional[str]:
        return os.getenv("APOLLO_API_KEY")

    def _get_headers(self) -> Dict[str, str]:
        # Apollo uses api_key in payload, not headers
        return {"Content-Type": "application/json"}

    def _get_search_endpoint(self) -> str:
        return "/v1/mixed_people/search"

    def _augment_payload_with_auth(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Apollo requires api_key in the payload."""
        payload["api_key"] = self._api_key
        return payload

    def _build_search_payload(self, request: SearchRequest) -> Dict[str, Any]:
        """Convert unified SearchRequest to Apollo-specific payload."""
        payload: Dict[str, Any] = {
            "per_page": min(request.limit, 100),
        }

        # Company filter - prefer domain over name
        if request.company_domain:
            payload["q_organization_domains"] = [request.company_domain]
        elif request.company_name:
            payload["q_organization_name"] = request.company_name

        # Apollo uses person_titles (not departments)
        if request.titles:
            payload["person_titles"] = request.titles

        if request.seniorities:
            payload["person_seniorities"] = request.seniorities

        if request.locations:
            payload["person_locations"] = request.locations

        if request.keywords:
            payload["q_keywords"] = request.keywords

        return payload

    def _parse_search_response(
        self, response_data: Dict[str, Any]
    ) -> List[ProviderContact]:
        """Parse Apollo response into unified ProviderContact objects."""
        contacts = []

        for person in response_data.get("people", []):
            person_id = person.get("id", "")
            if not person_id:
                logger.debug("Skipping Apollo contact with empty ID")
                continue

            contacts.append(ProviderContact(
                provider_id=person_id,
                provider_name="apollo",
                first_name=person.get("first_name", ""),
                last_name=person.get("last_name", ""),
                full_name=person.get("name", f"{person.get('first_name', '')} {person.get('last_name', '')}"),
                title=person.get("title"),
                headline=person.get("headline"),
                linkedin_url=person.get("linkedin_url"),
                email=person.get("email"),
                organization_name=(
                    person.get("organization", {}).get("name")
                    if person.get("organization") else None
                ),
                city=person.get("city"),
                country=person.get("country"),
                seniority=person.get("seniority"),
                departments=person.get("departments", []),
            ))

        return contacts


# Singleton instance
_apollo_provider: Optional[ApolloProvider] = None


def get_apollo_provider() -> ApolloProvider:
    """Get or create ApolloProvider singleton."""
    global _apollo_provider
    if _apollo_provider is None:
        _apollo_provider = ApolloProvider()
    return _apollo_provider
```

### Step 4: Create prospeo_provider.py (thin)

```python
# backend/services/contacts/prospeo_provider.py
"""
Prospeo.io People Search Provider - THIN implementation.

Only implements:
- Provider metadata (name, base_url, endpoint)
- Auth configuration (X-KEY header)
- Request building (_build_search_payload)
- Response parsing (_parse_search_response)

NO retry, timeout, circuit breaker, or HTTP client code.
"""

import os
import logging
from typing import Any, Dict, List, Optional

from .base_provider import BaseContactProvider
from .provider_protocol import ProviderContact, SearchRequest

logger = logging.getLogger(__name__)


class ProspeoProvider(BaseContactProvider):
    """Prospeo.io People Search - thin provider extending BaseContactProvider."""

    # Department mapping from unified to Prospeo values
    DEPARTMENT_MAP = {
        "recruiting": "Recruiting & Talent Acquisition",
        "hr": "Human Resources",
        "engineering": "Engineering & Technical",
        "product": "Product Management",
        "sales": "Sales",
        "marketing": "Marketing",
        "executive": "C-Suite",
    }

    # Seniority mapping from unified to Prospeo values
    SENIORITY_MAP = {
        "founder": "Founder/Owner",
        "c_suite": "C-Suite",
        "vp": "Vice President",
        "director": "Director",
        "manager": "Manager",
        "senior": "Senior",
        "entry": "Entry",
    }

    @property
    def provider_name(self) -> str:
        return "prospeo"

    @property
    def base_url(self) -> str:
        return "https://api.prospeo.io"

    def _get_api_key_from_env(self) -> Optional[str]:
        return os.getenv("PROSPEO_API_KEY")

    def _get_headers(self) -> Dict[str, str]:
        # Prospeo uses X-KEY header for auth
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["X-KEY"] = self._api_key
        return headers

    def _get_search_endpoint(self) -> str:
        return "/search-person"

    def _build_search_payload(self, request: SearchRequest) -> Dict[str, Any]:
        """Convert unified SearchRequest to Prospeo-specific payload."""
        filters: Dict[str, Any] = {}

        # Company filter - Prospeo uses nested include format
        if request.company_domain:
            filters["company"] = {"websites": {"include": [request.company_domain]}}
        elif request.company_name:
            filters["company"] = {"names": {"include": [request.company_name]}}

        # Prospeo uses departments (not titles)
        if request.departments:
            mapped = [self.DEPARTMENT_MAP.get(d.lower(), d) for d in request.departments]
            filters["person_department"] = {"include": mapped}

        if request.seniorities:
            mapped = [self.SENIORITY_MAP.get(s.lower(), s) for s in request.seniorities]
            filters["person_seniority"] = {"include": mapped}

        if request.locations:
            filters["person_location"] = {"include": request.locations}

        return {"page": 1, "filters": filters}

    def _parse_search_response(
        self, response_data: Dict[str, Any]
    ) -> List[ProviderContact]:
        """Parse Prospeo response into unified ProviderContact objects."""
        contacts = []

        for result in response_data.get("results", []):
            person = result.get("person", {})
            company = result.get("company", {})

            person_id = person.get("person_id", "")
            if not person_id:
                logger.debug("Skipping Prospeo contact with empty ID")
                continue

            # Get current job info
            current_job = None
            for job in person.get("job_history", []):
                if job.get("current"):
                    current_job = job
                    break

            contacts.append(ProviderContact(
                provider_id=person_id,
                provider_name="prospeo",
                first_name=person.get("first_name", ""),
                last_name=person.get("last_name", ""),
                full_name=person.get("full_name", f"{person.get('first_name', '')} {person.get('last_name', '')}".strip()),
                title=person.get("current_job_title") or (current_job.get("title") if current_job else None),
                headline=None,  # Prospeo doesn't return headline
                linkedin_url=person.get("linkedin_url"),
                email=None,  # Not returned in search - need enrichment
                organization_name=current_job.get("company_name") if current_job else company.get("name"),
                city=person.get("city"),
                country=person.get("country"),
                seniority=current_job.get("seniority") if current_job else None,
                departments=[],
            ))

        return contacts


# Singleton instance
_prospeo_provider: Optional[ProspeoProvider] = None


def get_prospeo_provider() -> ProspeoProvider:
    """Get or create ProspeoProvider singleton."""
    global _prospeo_provider
    if _prospeo_provider is None:
        _prospeo_provider = ProspeoProvider()
    return _prospeo_provider
```

### Step 5: Update ContactService (no provider quirks)

```python
# backend/services/contacts/contact_service.py (key changes)

class ContactService:
    """
    Service for managing company contacts.

    Uses unified ContactProvider interface - NO provider-specific code.
    """

    def __init__(self, providers: Optional[List[ContactProvider]] = None):
        self._inference = ContactInferenceService()
        self._linkedin = get_linkedin_fallback()

        # Default providers if not injected (for testing)
        self._providers = providers or [
            get_apollo_provider(),
            get_prospeo_provider(),
        ]

    async def get_contacts_for_company(self, ...):
        # Check cache first
        cached = await self._get_cached_contacts(...)
        if cached:
            return cached

        # Try each provider in order (waterfall)
        waterfall_tried = []

        for provider in self._providers:
            if not provider.is_available():
                continue

            waterfall_tried.append(provider.provider_name)

            # Fetch using unified interface - loops contact specs internally
            contacts, result = await self._fetch_from_provider(
                provider=provider,
                company_name=company_name,
                company_domain=company_domain,
                tier=tier,
                is_startup=is_startup,
                target_role=target_role,
                target_function=target_function,
                user_location=user_location,
            )

            # Check result status - NO exception catching!
            if result.status == ProviderStatus.OK and contacts:
                # Cache and return
                await self._store_contacts_to_cache(...)
                return ContactsResponse(
                    contacts=contacts,
                    source=provider.provider_name,
                    waterfall_tried=waterfall_tried,
                    ...
                )

            # Log status for telemetry, continue to next provider
            if result.status != ProviderStatus.OK:
                logger.warning(
                    f"Provider {provider.provider_name} status={result.status}: "
                    f"{result.error_message}"
                )

        # All providers exhausted - LinkedIn fallback
        return self._create_fallback_response(...)

    async def _fetch_from_provider(
        self,
        provider: ContactProvider,
        company_name: str,
        company_domain: Optional[str],
        tier: str,
        is_startup: bool,
        target_role: Optional[str],
        target_function: Optional[str],
        user_location: Optional[str],
    ) -> Tuple[List[Contact], ProviderResult]:
        """
        Fetch contacts from provider, iterating contact specs.

        ONE request per spec to preserve intent (e.g., "2 recruiters + 1 HM").
        Returns (contacts, last_result) for status checking.
        """
        contact_specs = self._inference.get_contact_types_direct(
            tier=tier, is_startup=is_startup, user_target_role=target_role
        )

        all_contacts = []
        last_result = ProviderResult(contacts=[], status=ProviderStatus.OK)

        for spec in contact_specs:
            # Build one SearchRequest per spec (preserves intent)
            request = SearchRequest(
                company_name=company_name,
                company_domain=company_domain,
                titles=self._inference.get_titles_for_spec(spec, target_function),
                departments=self._inference.get_departments_for_spec(spec, target_function),
                seniorities=self._inference.get_seniorities_for_spec(spec),
                locations=[user_location] if user_location else None,
                limit=spec.count,
            )

            # Call unified interface
            result = await provider.search_people(request)
            last_result = result

            if result.status != ProviderStatus.OK:
                # Provider unhealthy - stop with this provider
                break

            # Convert ProviderContact → Contact, slice to spec.count
            for provider_contact in result.contacts[:spec.count]:
                contact = self._convert_provider_contact(
                    provider_contact=provider_contact,
                    spec=spec,
                    company_name=company_name,
                    target_role=target_role,
                    target_function=target_function,
                    user_location=user_location,
                )
                all_contacts.append(contact)

        return all_contacts, last_result

    def _convert_provider_contact(
        self,
        provider_contact: ProviderContact,
        spec: ContactTypeSpec,
        company_name: str,
        target_role: Optional[str],
        target_function: Optional[str],
        user_location: Optional[str],
    ) -> Contact:
        """Convert unified ProviderContact to business Contact."""
        import uuid

        why_them = spec.why_them_template.format(
            function=target_function or "Engineering",
            target_role=target_role or "this",
            company=company_name or "Unknown",
            location=user_location or "your area",
        )

        return Contact(
            id=str(uuid.uuid4()),  # Generate unique ID
            full_name=provider_contact.full_name,
            first_name=provider_contact.first_name,
            last_name=provider_contact.last_name,
            current_title=provider_contact.title,
            headline=provider_contact.headline,
            linkedin_url=provider_contact.linkedin_url,
            contact_type=spec.contact_type.value,
            relevance_reason=why_them,
            why_them=why_them,
            seniority=provider_contact.seniority,
            current_department=provider_contact.departments[0] if provider_contact.departments else None,
            apollo_person_id=provider_contact.provider_id if provider_contact.provider_name == "apollo" else None,
            prospeo_person_id=provider_contact.provider_id if provider_contact.provider_name == "prospeo" else None,
            source_provider=provider_contact.provider_name,
        )
```

### Step 6: Update __init__.py

```python
# backend/services/contacts/__init__.py
"""
Contact suggestion service for Connect & Engage.

Public API:
- ContactService: Main service (provider-agnostic)
- ContactProvider: Protocol for providers
- get_apollo_provider, get_prospeo_provider: Provider factories
"""

from .provider_protocol import (
    SearchRequest,
    ProviderContact,
    ProviderResult,
    ProviderStatus,
    ProviderConfig,
    ContactProvider,
    get_provider_config,
)
from .base_provider import BaseContactProvider
from .apollo_provider import ApolloProvider, get_apollo_provider
from .prospeo_provider import ProspeoProvider, get_prospeo_provider
from .contact_service import (
    ContactService,
    Contact,
    ContactsResponse,
    get_contact_service,
)
from .contact_inference import (
    ContactInferenceService,
    ContactType,
    ContactTypeSpec,
    is_startup,
)
from .linkedin_fallback import (
    LinkedInFallback,
    LinkedInSearch,
    get_linkedin_fallback,
)

# Legacy compatibility (deprecated)
import warnings

def get_apollo_client() -> ApolloProvider:
    """Deprecated: Use get_apollo_provider() instead."""
    warnings.warn(
        "get_apollo_client() is deprecated, use get_apollo_provider()",
        DeprecationWarning,
        stacklevel=2
    )
    return get_apollo_provider()

def get_prospeo_client() -> ProspeoProvider:
    """Deprecated: Use get_prospeo_provider() instead."""
    warnings.warn(
        "get_prospeo_client() is deprecated, use get_prospeo_provider()",
        DeprecationWarning,
        stacklevel=2
    )
    return get_prospeo_provider()

# Type aliases for migration
ApolloClient = ApolloProvider
ProspeoClient = ProspeoProvider
ApolloContact = ProviderContact
ProspeoContact = ProviderContact

__all__ = [
    # Protocol types
    "SearchRequest",
    "ProviderContact",
    "ProviderResult",
    "ProviderStatus",
    "ProviderConfig",
    "ContactProvider",
    "get_provider_config",
    # Base class
    "BaseContactProvider",
    # Providers
    "ApolloProvider",
    "get_apollo_provider",
    "ProspeoProvider",
    "get_prospeo_provider",
    # Service
    "ContactService",
    "Contact",
    "ContactsResponse",
    "get_contact_service",
    # Inference
    "ContactInferenceService",
    "ContactType",
    "ContactTypeSpec",
    "is_startup",
    # Fallback
    "LinkedInFallback",
    "LinkedInSearch",
    "get_linkedin_fallback",
    # Legacy (deprecated)
    "get_apollo_client",
    "get_prospeo_client",
    "ApolloClient",
    "ProspeoClient",
]
```

---

## Files Summary

| File | Action | Lines (approx) |
|------|--------|----------------|
| `provider_protocol.py` | **CREATE** | ~150 |
| `base_provider.py` | **UPDATE** - Add `_augment_payload_with_auth()`, return `ProviderResult` | ~400 |
| `apollo_provider.py` | **CREATE** (replaces `apollo_client.py`) | ~100 |
| `prospeo_provider.py` | **CREATE** (replaces `prospeo_client.py`) | ~120 |
| `contact_service.py` | **SIMPLIFY** - Remove `_fetch_from_apollo`, `_fetch_from_prospeo` | ~600 |
| `__init__.py` | **UPDATE** - New exports, deprecation warnings | ~80 |
| `apollo_client.py` | **DELETE** (replaced by `apollo_provider.py`) | - |
| `prospeo_client.py` | **DELETE** (replaced by `prospeo_provider.py`) | - |

---

## Verification Checklist

### Litmus Tests (CORRECT)
- [ ] `ApolloProvider` does NOT have `_request_with_retry()` method
- [ ] `ApolloProvider` does NOT have `_get_client()` method
- [ ] `ApolloProvider` does NOT import `httpx`
- [ ] `ApolloProvider` does NOT override `search_people()`
- [ ] `ProspeoProvider` same as above
- [ ] `ContactService` does NOT catch `CircuitBreakerOpen`
- [ ] `ContactService` does NOT check `if provider.provider_name == "apollo"`
- [ ] `ContactService` only checks `result.status` and `result.contacts`

### Functional Tests
```bash
cd backend && source venv/bin/activate
pytest tests/unit/services/contacts/ -v
```

### Integration Test
1. Start backend: `python main.py`
2. Click company card in frontend
3. Verify contacts display OR LinkedIn fallback buttons appear
4. Check logs show: `APOLLO_SEARCH` then `APOLLO_RESULTS count=X`

---

## Success Criteria

- [ ] ALL retry/timeout/circuit breaker logic lives in `BaseContactProvider`
- [ ] Providers return `ProviderResult`, never raise for expected control flow
- [ ] `ApolloProvider` < 100 lines (thin, declarative)
- [ ] `ProspeoProvider` < 120 lines (thin, declarative)
- [ ] `ContactService` has NO provider-specific code paths
- [ ] One SearchRequest per contact spec (preserves "2 recruiters + 1 HM" intent)
- [ ] Contacts display correctly (same as commit 353c8a2)
- [ ] All existing tests pass

---

## Rollback Plan

```bash
git checkout 353c8a2 -- backend/services/contacts/
```
