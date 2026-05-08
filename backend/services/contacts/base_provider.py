"""
Base Contact Provider - Shared infrastructure for all contact providers.

This module implements the Template Method pattern where:
- BaseContactProvider handles ALL cross-cutting concerns
- Concrete providers (Apollo, Prospeo) implement ONLY API-specific logic

Cross-Cutting Concerns Owned by BaseContactProvider:
- HTTP client lifecycle management (connection pooling, cleanup)
- Retry logic with exponential backoff
- Circuit breaker state management
- Timeout handling
- Consistent error handling and logging

LITMUS TESTS - Concrete providers must NOT have:
- _request_with_retry() method - lives here only
- _get_client() method - lives here only
- httpx import - only BaseContactProvider imports this
- search_people() override - providers inherit the template method

Design Principles:
- Template Method pattern: search_people() orchestrates, subclasses customize
- Composition over inheritance for HTTP client (lazy initialization)
- Dependency injection for configuration (testability)
- ProviderResult instead of exceptions for expected control flow

Usage:
    # Creating a new provider
    class MyProvider(BaseContactProvider):
        @property
        def provider_name(self) -> str:
            return "my_provider"

        @property
        def base_url(self) -> str:
            return "https://api.myprovider.com"

        def _get_api_key_from_env(self) -> Optional[str]:
            return os.getenv("MY_PROVIDER_API_KEY")

        def _get_headers(self) -> Dict[str, str]:
            return {"Authorization": f"Bearer {self._api_key}"}

        def _get_search_endpoint(self) -> str:
            return "/v1/search"

        def _build_search_payload(self, request: SearchRequest) -> Dict[str, Any]:
            return {"query": request.company_name}

        def _parse_search_response(self, data: Dict[str, Any]) -> List[ProviderContact]:
            return [ProviderContact(...) for item in data.get("results", [])]
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import httpx

from .provider_protocol import (
    CircuitBreakerState,
    ProviderConfig,
    ProviderContact,
    ProviderResult,
    ProviderStatus,
    SearchRequest,
    get_provider_config,
)

logger = logging.getLogger(__name__)

# HTTP status codes that trigger retry (transient failures)
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


class BaseContactProvider(ABC):
    """
    Abstract base class for contact providers.

    OWNS ALL CROSS-CUTTING CONCERNS:
    - HTTP client lifecycle (connection pooling, cleanup)
    - Retry logic with exponential backoff
    - Circuit breaker state management (returns status, never raises)
    - Consistent logging

    Subclasses must implement:
    - provider_name property: Unique identifier (e.g., 'apollo', 'prospeo')
    - base_url property: API base URL
    - _get_api_key_from_env(): Get API key from environment
    - _get_headers(): HTTP headers for requests
    - _get_search_endpoint(): API endpoint path for search
    - _build_search_payload(): Convert SearchRequest to API payload
    - _parse_search_response(): Convert API response to ProviderContact list

    Optional overrides:
    - _augment_payload_with_auth(): For payload-based auth (e.g., Apollo api_key)

    Template Method:
    search_people() orchestrates the flow, calling abstract methods for
    provider-specific logic. Returns ProviderResult, never raises for
    expected control flow.

    Example:
        class ApolloProvider(BaseContactProvider):
            @property
            def provider_name(self) -> str:
                return "apollo"

            def _build_search_payload(self, request: SearchRequest) -> Dict:
                return {"q_organization_name": request.company_name, ...}
    """

    def __init__(
        self,
        config: Optional[ProviderConfig] = None,
        api_key: Optional[str] = None,
    ) -> None:
        """
        Initialize the provider.

        Args:
            config: Provider configuration. Uses settings-based config if None.
            api_key: API key. Falls back to environment variable if None.
        """
        self.config = config or get_provider_config()
        self._api_key = api_key or self._get_api_key_from_env()
        self._client: Optional[httpx.AsyncClient] = None
        self._circuit_breaker = CircuitBreakerState()

        if not self._api_key:
            logger.warning(
                f"{self.provider_name.upper()}_API_KEY not set - "
                f"{self.provider_name} search will not work"
            )

    # =========================================================================
    # ABSTRACT METHODS - Must be implemented by subclasses
    # =========================================================================

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """
        Unique identifier for this provider.

        Examples: 'apollo', 'prospeo', 'clearbit'
        Used for logging, metrics, and provider identification.

        Returns:
            Provider name string
        """
        ...

    @property
    @abstractmethod
    def base_url(self) -> str:
        """
        Base URL for the provider's API.

        Example: 'https://api.apollo.io'
        Should NOT include trailing slash.

        Returns:
            API base URL string
        """
        ...

    @abstractmethod
    def _get_api_key_from_env(self) -> Optional[str]:
        """
        Get API key from environment variable.

        Returns:
            API key string or None if not configured
        """
        ...

    @abstractmethod
    def _get_headers(self) -> Dict[str, str]:
        """
        Get HTTP headers for API requests.

        Should include:
        - Content-Type (usually 'application/json')
        - Authentication headers (if using header-based auth)

        Returns:
            Dict of header name -> value
        """
        ...

    @abstractmethod
    def _get_search_endpoint(self) -> str:
        """
        Get the API endpoint path for people search.

        Example: '/v1/mixed_people/search'
        Should include leading slash.

        Returns:
            Endpoint path string
        """
        ...

    @abstractmethod
    def _build_search_payload(self, request: SearchRequest) -> Dict[str, Any]:
        """
        Build the API-specific payload for a search request.

        This is where provider-specific field mappings occur.
        Convert the unified SearchRequest to the provider's API format.

        Args:
            request: Unified SearchRequest with search criteria

        Returns:
            Dict payload to send to the API
        """
        ...

    @abstractmethod
    def _parse_search_response(
        self,
        response_data: Dict[str, Any]
    ) -> List[ProviderContact]:
        """
        Parse the API response into ProviderContact objects.

        Convert provider-specific response format to unified ProviderContact.
        Should handle missing fields gracefully with sensible defaults.

        Args:
            response_data: Raw JSON response from API

        Returns:
            List of ProviderContact objects (may be empty)
        """
        ...

    # =========================================================================
    # OPTIONAL HOOKS - Can be overridden by subclasses
    # =========================================================================

    def _augment_payload_with_auth(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Override to add auth to payload (for payload-based auth).

        Some APIs (e.g., Apollo) require the API key in the request body
        rather than headers. Override this method to add it.

        Default behavior: return payload unchanged (auth via headers).

        Args:
            payload: The search payload

        Returns:
            Payload with auth added (or unchanged if using header auth)
        """
        return payload

    # =========================================================================
    # PROTOCOL IMPLEMENTATION
    # =========================================================================

    def is_available(self) -> bool:
        """
        Check if provider is configured with an API key.

        This is a cheap operation (no network calls) used to skip
        unavailable providers in the waterfall.

        Returns:
            True if API key is configured
        """
        return bool(self._api_key)

    def get_status(self) -> ProviderStatus:
        """
        Get current provider health status.

        Used for health check endpoints and monitoring.

        Returns:
            ProviderStatus indicating current health
        """
        if not self.is_available():
            return ProviderStatus.UNAVAILABLE

        if self._circuit_breaker.is_open:
            if self._circuit_breaker.should_allow_request(
                self.config.circuit_breaker_timeout
            ):
                return ProviderStatus.DEGRADED
            return ProviderStatus.CIRCUIT_OPEN

        if self._circuit_breaker.failure_count > 0:
            return ProviderStatus.DEGRADED

        return ProviderStatus.HEALTHY

    async def search_people(self, request: SearchRequest) -> ProviderResult:
        """
        Search for people matching the request criteria.

        This is the TEMPLATE METHOD that orchestrates:
        1. Availability check
        2. Circuit breaker check
        3. Build provider-specific request
        4. Make HTTP request with retries
        5. Parse response

        Returns ProviderResult with status - NEVER raises for expected control flow.

        Args:
            request: SearchRequest with search criteria

        Returns:
            ProviderResult with contacts and status
        """
        # Check availability
        if not self.is_available():
            logger.warning(f"{self.provider_name} API key not configured")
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
            msg = f"Circuit open, retry after {retry_after:.0f}s" if retry_after else "Circuit open"
            logger.info(f"{self.provider_name.upper()}_CIRCUIT_OPEN {msg}")
            return ProviderResult(
                contacts=[],
                status=ProviderStatus.CIRCUIT_OPEN,
                error_message=msg
            )

        # Build request using template methods
        payload = self._build_search_payload(request)
        payload = self._augment_payload_with_auth(payload)
        endpoint = f"{self.base_url}{self._get_search_endpoint()}"

        # Log search attempt
        company_identifier = request.company_domain or request.company_name
        logger.info(
            f"{self.provider_name.upper()}_SEARCH "
            f"company={company_identifier} "
            f"titles={list(request.titles) if request.titles else None} "
            f"departments={list(request.departments) if request.departments else None}"
        )

        try:
            # Make request with retries (cross-cutting concern)
            response = await self._request_with_retry(
                method="POST",
                url=endpoint,
                json=payload,
            )
            response_data = response.json()

            # Check for API-level errors in response body
            if response_data.get("error"):
                error_msg = response_data.get("message", "Unknown API error")
                logger.error(f"{self.provider_name} API error: {error_msg}")
                self._circuit_breaker.record_failure(
                    self.config.circuit_breaker_threshold
                )
                return ProviderResult(
                    contacts=[],
                    status=ProviderStatus.ERROR,
                    error_message=error_msg
                )

            # Parse response using template method
            contacts = self._parse_search_response(response_data)

            # Record success - reset circuit breaker
            self._circuit_breaker.record_success()

            logger.info(
                f"{self.provider_name.upper()}_RESULTS "
                f"count={len(contacts)} company={company_identifier}"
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
                logger.warning(f"{self.provider_name} rate limited")
                return ProviderResult(
                    contacts=[],
                    status=ProviderStatus.RATE_LIMITED,
                    error_message="Rate limit exceeded"
                )
            error_msg = f"HTTP {e.response.status_code}"
            logger.error(f"{self.provider_name} API error: {error_msg}")
            return ProviderResult(
                contacts=[],
                status=ProviderStatus.ERROR,
                error_message=error_msg
            )

        except (httpx.HTTPError, asyncio.TimeoutError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; provider call should degrade on expected transport/shape errors.
            logger.error(f"{self.provider_name} API error: {e}", exc_info=True)
            self._circuit_breaker.record_failure(
                self.config.circuit_breaker_threshold
            )
            return ProviderResult(
                contacts=[],
                status=ProviderStatus.ERROR,
                error_message=str(e)
            )

    async def close(self) -> None:
        """Close the HTTP client and clean up resources."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
            logger.debug(f"{self.provider_name} HTTP client closed")

    # =========================================================================
    # HTTP CLIENT MANAGEMENT - Cross-cutting concern, lives here only
    # =========================================================================

    async def _get_client(self) -> httpx.AsyncClient:
        """
        Get or create the HTTP client with connection pooling.

        Uses lazy initialization to create client only when needed.
        Client is reused across requests for connection pooling benefits.

        Returns:
            Configured httpx.AsyncClient instance
        """
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.config.timeout_seconds,
                limits=httpx.Limits(
                    max_connections=self.config.max_connections,
                    max_keepalive_connections=self.config.max_keepalive_connections,
                ),
                headers=self._get_headers(),
            )
        return self._client

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        json: Dict[str, Any],
        timeout: Optional[float] = None,
    ) -> httpx.Response:
        """
        Make an HTTP request with automatic retry on transient failures.

        Uses exponential backoff for retries. This is a CROSS-CUTTING CONCERN
        that lives only in BaseContactProvider, never in concrete providers.

        Args:
            method: HTTP method (GET, POST, etc.)
            url: Full URL to request
            json: JSON payload
            timeout: Optional per-call timeout in seconds. Falls back to the
                client's configured timeout when not provided. Use this for
                enrichment endpoints that should fail faster than the search
                default (e.g. 15s Apollo, 10s Prospeo).

        Returns:
            httpx.Response on success

        Raises:
            httpx.HTTPStatusError: On non-retryable error after all retries
            Exception: On connection failure after all retries
        """
        client = await self._get_client()
        last_exception: Optional[Exception] = None
        request_kwargs: Dict[str, Any] = {"json": json}
        if timeout is not None:
            request_kwargs["timeout"] = timeout

        for attempt in range(self.config.max_retries):
            try:
                response = await client.request(method, url, **request_kwargs)

                # Handle rate limiting specially
                if response.status_code == 429:
                    logger.warning(
                        f"{self.provider_name} rate limited, "
                        f"attempt {attempt + 1}/{self.config.max_retries}"
                    )
                    if attempt == self.config.max_retries - 1:
                        response.raise_for_status()
                    # Fall through to retry

                # Success or non-retryable error
                elif response.status_code not in RETRYABLE_STATUS_CODES:
                    response.raise_for_status()
                    return response

                # Retryable error - log and continue
                else:
                    logger.warning(
                        f"{self.provider_name} API returned {response.status_code}, "
                        f"attempt {attempt + 1}/{self.config.max_retries}"
                    )
                    last_exception = httpx.HTTPStatusError(
                        f"HTTP {response.status_code}",
                        request=response.request,
                        response=response,
                    )

            except (httpx.TimeoutException, httpx.ConnectError) as e:
                logger.warning(
                    f"{self.provider_name} connection error: {e}, "
                    f"attempt {attempt + 1}/{self.config.max_retries}"
                )
                last_exception = e

            # Exponential backoff before retry (not on last attempt)
            if attempt < self.config.max_retries - 1:
                delay = self.config.retry_delay_base * (2 ** attempt)
                await asyncio.sleep(delay)

        # All retries exhausted
        if last_exception:
            raise last_exception
        raise Exception(f"{self.provider_name} request failed after all retries")

    # =========================================================================
    # CIRCUIT BREAKER HELPERS - For monitoring and testing
    # =========================================================================

    def reset_circuit_breaker(self) -> None:
        """
        Manually reset the circuit breaker.

        Use for testing or admin operations. In production, circuit breaker
        should reset automatically based on timeout.
        """
        self._circuit_breaker = CircuitBreakerState()
        logger.info(f"{self.provider_name} circuit breaker reset")

    def get_circuit_breaker_state(self) -> Dict[str, Any]:
        """
        Get circuit breaker state for monitoring.

        Returns:
            Dict with circuit breaker metrics
        """
        return {
            "provider": self.provider_name,
            "failure_count": self._circuit_breaker.failure_count,
            "is_open": self._circuit_breaker.is_open,
            "opened_at": (
                self._circuit_breaker.opened_at.isoformat()
                if self._circuit_breaker.opened_at else None
            ),
            "retry_after": self._circuit_breaker.get_retry_after(
                self.config.circuit_breaker_timeout
            ),
        }
