"""
Protocol types for contact providers.

This module defines the contract between ContactService and contact providers.
It establishes a unified interface that enables:
- Provider-agnostic code in ContactService
- Easy addition of new providers
- Consistent error handling via ProviderResult (not exceptions)
- Type safety through Protocol-based interfaces

Design Principles:
1. ProviderResult instead of exceptions for expected control flow
2. Immutable data structures (frozen dataclasses with tuples)
3. Protocol-based interface for dependency injection
4. Clear separation between provider-specific and cross-cutting concerns

Usage:
    # Implementing a new provider
    class MyProvider(BaseContactProvider):
        @property
        def provider_name(self) -> str:
            return "my_provider"
        # ... implement abstract methods

    # Using providers in ContactService
    for provider in providers:
        result = await provider.search_people(request)
        if result.is_success:
            return result.contacts
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

from config.settings import settings


class ProviderStatus(str, Enum):
    """
    Provider operation status.

    Used in ProviderResult to communicate outcome without exceptions.
    ContactService checks this status to decide waterfall progression.

    Values:
        OK: Successful response with contacts
        UNAVAILABLE: Provider not configured (no API key)
        CIRCUIT_OPEN: Circuit breaker tripped, provider temporarily unavailable
        RATE_LIMITED: 429 response, should not retry immediately
        ERROR: Other errors (network, API errors, etc.)
        HEALTHY: Provider is healthy (for health check endpoint)
        DEGRADED: Provider has recent failures but is still operational
    """
    OK = "ok"
    UNAVAILABLE = "unavailable"
    CIRCUIT_OPEN = "circuit_open"
    RATE_LIMITED = "rate_limited"
    ERROR = "error"
    HEALTHY = "healthy"
    DEGRADED = "degraded"


@dataclass(frozen=True)
class SearchRequest:
    """
    Unified search request for all providers.

    This immutable data structure contains all parameters needed for
    people search across different provider APIs. Each provider's
    _build_search_payload() method converts this to their specific format.

    Design Notes:
    - Frozen (immutable) to prevent accidental modification
    - Uses tuples instead of lists for immutability
    - Contains both titles (Apollo) and departments (Prospeo) to let
      each provider use what works best for their API

    Attributes:
        company_name: Company name (fallback if domain not available)
        company_domain: Company domain (preferred - more accurate matching)
        titles: Job titles to match (Apollo uses this)
        departments: Departments to match (Prospeo uses this)
        seniorities: Seniority levels to filter
        locations: Geographic locations to filter
        keywords: Free-text search terms
        limit: Maximum results to return (default 5)

    Example:
        request = SearchRequest(
            company_domain="openai.com",
            titles=("Recruiter", "Talent Acquisition"),
            seniorities=("manager", "senior"),
            limit=5,
        )
    """
    company_name: Optional[str] = None
    company_domain: Optional[str] = None
    titles: Optional[tuple[str, ...]] = None
    departments: Optional[tuple[str, ...]] = None
    seniorities: Optional[tuple[str, ...]] = None
    locations: Optional[tuple[str, ...]] = None
    keywords: Optional[str] = None
    limit: int = 5


@dataclass
class ProviderContact:
    """
    Unified contact representation from any provider.

    This is the canonical contact format used throughout the system.
    Provider-specific response parsing converts to this format.

    Design Notes:
    - No raw_response field to avoid leaking provider schemas
    - provider_id uniquely identifies the contact within its provider
    - provider_name identifies which provider returned this contact
    - All optional fields have sensible defaults

    Attributes:
        provider_id: Unique ID within the provider (apollo_person_id, prospeo_person_id)
        provider_name: Source provider ("apollo", "prospeo")
        first_name: Contact's first name
        last_name: Contact's last name
        full_name: Contact's full name (may be constructed if not provided)
        title: Current job title
        headline: LinkedIn headline (if available)
        linkedin_url: LinkedIn profile URL
        email: Email address (may require enrichment for some providers)
        organization_name: Current company name
        city: City location
        country: Country location
        seniority: Seniority level (e.g., "senior", "manager", "director")
        departments: List of departments (e.g., ["Engineering", "Technical"])
    """
    provider_id: str
    provider_name: str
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

    This replaces exceptions for expected control flow (circuit open, rate limited, etc.).
    ContactService checks status to decide whether to continue waterfall.

    Design Notes:
    - Providers return this instead of raising exceptions
    - status indicates the outcome (OK, CIRCUIT_OPEN, RATE_LIMITED, etc.)
    - error_message provides details for logging/debugging
    - contacts may be empty even on OK status (no matches found)

    Properties:
        is_success: True if status is OK
        is_retriable: True if the operation might succeed later

    Example:
        result = await provider.search_people(request)
        if result.is_success:
            process_contacts(result.contacts)
        elif result.status == ProviderStatus.CIRCUIT_OPEN:
            log.info(f"Circuit open: {result.error_message}")
    """
    contacts: List[ProviderContact]
    status: ProviderStatus
    error_message: Optional[str] = None

    @property
    def is_success(self) -> bool:
        """True if the operation was successful."""
        return self.status == ProviderStatus.OK

    @property
    def is_retriable(self) -> bool:
        """True if the operation might succeed on retry."""
        return self.status in (
            ProviderStatus.RATE_LIMITED,
            ProviderStatus.ERROR,
        )


class CircuitBreakerState:
    """
    Tracks circuit breaker state for a provider.

    This is internal to BaseContactProvider - not exposed to ContactService.
    The circuit breaker pattern prevents cascading failures by temporarily
    stopping requests to an unhealthy service.

    States:
    - Closed: Normal operation, requests flow through
    - Open: Requests blocked, transitions to half-open after timeout
    - Half-open: One test request allowed, success closes circuit

    Attributes:
        failure_count: Number of consecutive failures
        is_open: True if circuit is open (blocking requests)
        opened_at: Timestamp when circuit opened (for timeout calculation)

    Example:
        cb = CircuitBreakerState()
        if not cb.should_allow_request(timeout=60):
            return ProviderResult([], ProviderStatus.CIRCUIT_OPEN)
        try:
            result = await make_request()
            cb.record_success()
        except (RuntimeError, ValueError, TypeError, KeyError):
            cb.record_failure(threshold=5)
    """

    def __init__(self) -> None:
        """Initialize circuit breaker in closed state."""
        self.failure_count: int = 0
        self.is_open: bool = False
        self.opened_at: Optional[datetime] = None

    def should_allow_request(self, timeout_seconds: float) -> bool:
        """
        Check if circuit allows request (closed or half-open).

        Args:
            timeout_seconds: Time after which open circuit transitions to half-open

        Returns:
            True if request should be allowed
        """
        if not self.is_open:
            return True

        # Check if timeout elapsed (half-open state)
        if self.opened_at:
            elapsed = (datetime.now(timezone.utc) - self.opened_at).total_seconds()
            return elapsed >= timeout_seconds

        return False

    def record_success(self) -> None:
        """Record successful request - reset circuit to closed state."""
        self.failure_count = 0
        self.is_open = False
        self.opened_at = None

    def record_failure(self, threshold: int) -> None:
        """
        Record failed request - potentially trip circuit.

        Args:
            threshold: Number of failures before circuit opens
        """
        self.failure_count += 1
        if self.failure_count >= threshold:
            self.is_open = True
            self.opened_at = datetime.now(timezone.utc)

    def get_retry_after(self, timeout_seconds: float) -> Optional[float]:
        """
        Get seconds until circuit allows retry.

        Args:
            timeout_seconds: Circuit breaker timeout in seconds

        Returns:
            Seconds until retry, or None if circuit is closed
        """
        if not self.is_open or not self.opened_at:
            return None
        elapsed = (datetime.now(timezone.utc) - self.opened_at).total_seconds()
        remaining = timeout_seconds - elapsed
        return max(0.0, remaining)


@dataclass
class ProviderConfig:
    """
    Configuration for provider behavior.

    Centralizes all configurable timeouts, retry counts, and limits.
    Can be overridden per-provider or globally via settings.

    Attributes:
        timeout_seconds: HTTP request timeout
        max_retries: Maximum retry attempts for transient failures
        retry_delay_base: Base delay for exponential backoff (delay = base * 2^attempt)
        max_connections: Maximum concurrent connections in pool
        max_keepalive_connections: Maximum keepalive connections in pool
        circuit_breaker_threshold: Failures before circuit opens
        circuit_breaker_timeout: Seconds before half-open state
    """
    timeout_seconds: float = 30.0
    max_retries: int = 3
    retry_delay_base: float = 1.0
    max_connections: int = 10
    max_keepalive_connections: int = 5
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: float = 60.0


def get_provider_config() -> ProviderConfig:
    """
    Get provider configuration from settings.

    Returns ProviderConfig with values from application settings,
    using defaults for any missing values.

    Returns:
        ProviderConfig instance
    """
    return ProviderConfig(
        timeout_seconds=getattr(settings, 'provider_timeout', 30.0),
        max_retries=getattr(settings, 'provider_max_retries', 3),
        retry_delay_base=getattr(settings, 'provider_retry_delay', 1.0),
        max_connections=getattr(settings, 'provider_max_connections', 10),
        max_keepalive_connections=getattr(settings, 'provider_max_keepalive', 5),
        circuit_breaker_threshold=getattr(settings, 'circuit_breaker_threshold', 5),
        circuit_breaker_timeout=getattr(settings, 'circuit_breaker_timeout', 60.0),
    )


@runtime_checkable
class ContactProvider(Protocol):
    """
    Protocol defining the interface for contact providers.

    ContactService depends on this interface, not concrete implementations.
    This enables dependency injection and makes testing straightforward.

    Protocol Methods:
        provider_name: Unique identifier for the provider
        is_available: Check if provider is configured (has API key)
        get_status: Get current provider health status
        search_people: Search for contacts matching criteria
        close: Clean up resources (HTTP client, etc.)

    Example Implementation:
        class MyProvider(BaseContactProvider):
            @property
            def provider_name(self) -> str:
                return "my_provider"

            # ... implement other abstract methods

    Example Usage:
        def process_providers(providers: List[ContactProvider]):
            for provider in providers:
                if provider.is_available():
                    result = await provider.search_people(request)
    """

    @property
    def provider_name(self) -> str:
        """Unique identifier for this provider (e.g., 'apollo', 'prospeo')."""
        ...

    def is_available(self) -> bool:
        """Check if provider is configured with an API key."""
        ...

    def get_status(self) -> ProviderStatus:
        """Get current provider health status."""
        ...

    async def search_people(self, request: SearchRequest) -> ProviderResult:
        """
        Search for people matching the request criteria.

        Returns ProviderResult with status - never raises for expected control flow.
        """
        ...

    async def close(self) -> None:
        """Close the HTTP client and clean up resources."""
        ...
