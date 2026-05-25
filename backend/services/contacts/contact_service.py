"""
Contact Service - Provider-agnostic contact fetching and caching.

This service implements the waterfall enrichment strategy using a unified
ContactProvider interface. It has NO knowledge of provider-specific details.

Architecture:
- Uses ContactProvider protocol - no direct provider imports
- Checks result.status instead of catching exceptions
- One SearchRequest per contact spec (preserves intent)
- Waterfall: Provider 1 → Provider 2 → ... → LinkedIn fallback

Design Principles:
- Provider-agnostic: ContactService only knows ContactProvider interface
- No exception handling for provider mechanics (circuit breaker, rate limits)
- Each contact spec gets its own request (preserves "2 recruiters + 1 HM" intent)
- Graceful degradation to LinkedIn Boolean search fallback

Fixes Applied:
- FIX #2: Layered deduplication (provider_id primary, dedupe_key fallback)
- FIX #3: Cache lookup by company_id, not company_name
- FIX #4: Job context for Tier A precision
- FIX #5: User location for external recruiter locality
- FIX #6: Waterfall enrichment (provider-agnostic)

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

import asyncio
import logging
import uuid
import hashlib
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from .contact_inference import ContactInferenceService, ContactType, ContactTypeSpec
from .job_signals import JobSignals
from .provider_protocol import (
    ContactProvider,
    ProviderContact,
    ProviderResult,
    ProviderStatus,
    SearchRequest,
)
from .apollo_provider import get_apollo_provider
from .prospeo_provider import get_prospeo_provider
from .linkedin_fallback import LinkedInFallback, get_linkedin_fallback

logger = logging.getLogger(__name__)


@dataclass
class Contact:
    """
    Contact data structure for API responses.

    This is the business-level contact model returned to the frontend.
    It's distinct from ProviderContact which is the internal unified format.

    Attributes:
        id: Unique identifier (UUID)
        full_name: Contact's full name
        first_name: Contact's first name
        last_name: Contact's last name
        current_title: Current job title
        headline: LinkedIn headline
        linkedin_url: LinkedIn profile URL
        email: Contact's email address (enriched)
        contact_type: Type of contact (internal_recruiter, hiring_manager, etc.)
        relevance_reason: Why this contact is relevant
        why_them: UX label from Perplexity feedback
        seniority: Seniority level
        current_department: Current department
        apollo_person_id: Apollo ID (for deduplication)
        prospeo_person_id: Prospeo ID (for deduplication)
        source_provider: Source provider ("apollo", "prospeo", "manual")
    """
    id: str
    full_name: str
    first_name: str
    last_name: str
    current_title: Optional[str]
    headline: Optional[str]
    linkedin_url: Optional[str]
    email: Optional[str] = None  # Enriched email address
    contact_type: str = ""
    relevance_reason: Optional[str] = None
    why_them: Optional[str] = None
    seniority: Optional[str] = None
    current_department: Optional[str] = None
    apollo_person_id: Optional[str] = None
    prospeo_person_id: Optional[str] = None
    source_provider: Optional[str] = None
    signal_badge: Optional[str] = None  # Phase 2: Badge from job signal extraction

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for API response (excluding None values)."""
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class ContactsResponse:
    """
    Response structure for get_contacts_for_company.

    Contains the fetched contacts along with metadata about the source
    and any fallback information.
    """
    company_name: str
    company_id: Optional[str]
    contacts: List[Contact]
    source: Literal["cache", "apollo", "prospeo", "linkedin_fallback"]
    cached_at: Optional[str]
    expires_at: Optional[str]
    linkedin_searches: Optional[List[Dict[str, str]]] = None
    fallback_reason: Optional[str] = None
    waterfall_tried: Optional[List[str]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for API response."""
        result = {
            "company_name": self.company_name,
            "contacts": [c.to_dict() for c in self.contacts],
            "source": self.source,
        }
        if self.company_id:
            result["company_id"] = self.company_id
        if self.cached_at:
            result["cached_at"] = self.cached_at
        if self.expires_at:
            result["expires_at"] = self.expires_at
        if self.linkedin_searches:
            result["linkedin_searches"] = self.linkedin_searches
        if self.fallback_reason:
            result["fallback_reason"] = self.fallback_reason
        if self.waterfall_tried:
            result["waterfall_tried"] = self.waterfall_tried
        return result


def reset_contact_service() -> None:
    """
    Reset the ContactService singleton.

    Use for testing or when configuration changes.
    """
    global _contact_service
    _contact_service = None


class ContactService:
    """
    Service for managing company contacts using unified provider interface.

    This service is PROVIDER-AGNOSTIC. It:
    - Accepts List[ContactProvider] via dependency injection
    - Calls provider.search_people(request) → ProviderResult
    - Checks result.status (no exception catching for provider mechanics)
    - Has NO provider-specific code paths

    Usage:
        service = ContactService()
        response = await service.get_contacts_for_company(
            company_id="uuid",
            company_name="OpenAI",
            tier="A",
            target_role="Software Engineer",
        )
    """

    def __init__(
        self,
        providers: Optional[List[ContactProvider]] = None,
    ) -> None:
        """
        Initialize ContactService with providers.

        Args:
            providers: List of ContactProvider instances (default: Apollo, Prospeo)
        """
        self._inference = ContactInferenceService()
        self._linkedin = get_linkedin_fallback()

        # Default providers via dependency injection
        # Order matters: waterfall tries providers in this order
        self._providers: List[ContactProvider] = providers or [
            get_apollo_provider(),
            get_prospeo_provider(),
        ]

    async def close(self) -> None:
        """Close all provider HTTP clients (called from FastAPI shutdown)."""
        for provider in self._providers:
            close = getattr(provider, "close", None)
            if not callable(close):
                continue
            try:
                await close()
            except (
                httpx.HTTPError,
                ConnectionError,
                RuntimeError,
                asyncio.CancelledError,
            ) as e:
                # CR-3: provider close paths fail on transport / lifecycle
                # issues. A coding bug (e.g. close() raises AttributeError)
                # should still surface so shutdown ordering bugs aren't
                # hidden.
                logger.warning(
                    "ContactService.close: %s failed: %s",
                    type(provider).__name__, e,
                )

    async def get_contacts_for_company(
        self,
        company_name: str,
        tier: Literal["A", "B", "C"],
        company_id: Optional[str] = None,
        company_domain: Optional[str] = None,
        company_data: Optional[Dict[str, Any]] = None,
        target_role: Optional[str] = None,
        target_function: Optional[str] = None,
        user_location: Optional[str] = None,
        industry: Optional[str] = None,
        job_signals: Optional[JobSignals] = None,  # Phase 2: Job description signals
    ) -> ContactsResponse:
        """
        Get contacts for a company using cache, providers, or LinkedIn fallback.

        This is the main entry point for contact discovery. It implements a
        cache-first strategy with provider waterfall and LinkedIn Boolean
        search as the final fallback.

        Flow:
        1. Check cache by company_id (or company_name for LLM companies)
        2. If cache miss, try each provider in waterfall order
        3. If all providers fail/empty, return LinkedIn Boolean search fallback

        The tier determines WHAT contacts to fetch:
        - Tier A: 2 recruiters + 1 hiring manager (active application)
        - Tier B: 1 recruiter + 1 peer (speculative application)
        - Tier C: 1 founder/dept_head + 1 external recruiter (speculative outreach)

        Phase 2: When job_signals is provided, contact specs are augmented:
        - Named hiring manager -> direct name search
        - reports_to_role -> title override prepended to search
        - team_name -> team filter applied

        Args:
            company_name: Name of the company
            tier: Company tier (A, B, C)
            company_id: Company UUID (for verified companies)
            company_domain: Company domain (more reliable for API matching)
            company_data: Company data dict (for is_startup check)
            target_role: User's target role
            target_function: Target department
            user_location: User's location
            industry: Industry for external recruiter search
            job_signals: Optional extracted signals from job description (Phase 2)

        Returns:
            ContactsResponse with contacts or LinkedIn search fallback
        """
        # Import here to avoid circular imports
        from utils.db_auth import db_auth_manager, get_shared_supabase_service_role

        # Determine if this is a startup (affects Tier C contact types)
        is_startup = False
        if company_data:
            from .contact_inference import is_startup as check_startup
            is_startup = check_startup(company_data)

        # Check cache first
        service_client, _ = await get_shared_supabase_service_role()
        if db_auth_manager.is_available() and service_client is not None:
            try:
                cached_contacts = await self._get_cached_contacts(
                    service_client,
                    company_id=company_id,
                    company_name=company_name,
                )

                if cached_contacts:
                    cached_contacts = await self._filter_suppressed_contacts(
                        service_client, cached_contacts
                    )
                    logger.info(
                        f"CONTACTS_CACHE_HIT company_id={company_id} "
                        f"name={company_name} tier={tier} count={len(cached_contacts)}"
                    )
                    return ContactsResponse(
                        company_name=company_name,
                        company_id=company_id,
                        contacts=cached_contacts,
                        source="cache",
                        cached_at=datetime.now(timezone.utc).isoformat(),
                        expires_at=None,
                    )
            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; cache lookup can fail for expected transport/DB issues.
                logger.error(
                    f"CACHE_LOOKUP_ERROR company_id={company_id} "
                    f"name={company_name}: {e}",
                    exc_info=True
                )

        # Cache miss - try waterfall
        logger.info(
            f"CONTACTS_CACHE_MISS company_id={company_id} "
            f"name={company_name} tier={tier}"
        )

        waterfall_tried: List[str] = []
        fallback_reason: Optional[str] = None

        # Try each provider in waterfall order
        for provider in self._providers:
            if not provider.is_available():
                logger.info(
                    f"{provider.provider_name.upper()}_UNAVAILABLE "
                    f"company={company_name} - skipping"
                )
                continue

            waterfall_tried.append(provider.provider_name)

            # Fetch using unified interface
            contacts, result = await self._fetch_from_provider(
                provider=provider,
                company_name=company_name,
                company_domain=company_domain,
                tier=tier,
                is_startup=is_startup,
                target_role=target_role,
                target_function=target_function,
                user_location=user_location,
                industry=industry,
                job_signals=job_signals,  # Phase 2: Pass signals for augmented specs
            )

            # Check result status - NO exception catching!
            if result.status == ProviderStatus.OK and contacts:
                if db_auth_manager.is_available() and service_client is not None:
                    contacts = await self._filter_suppressed_contacts(
                        service_client, contacts
                    )
                # Store in cache (non-blocking)
                if db_auth_manager.is_available() and service_client is not None:
                    await self._store_contacts_to_cache(
                        service_client,
                        company_id=company_id,
                        company_name=company_name,
                        contacts=contacts,
                        tier=tier,
                        source_provider=provider.provider_name,
                    )

                return ContactsResponse(
                    company_name=company_name,
                    company_id=company_id,
                    contacts=contacts,
                    source=provider.provider_name,  # type: ignore
                    cached_at=datetime.now(timezone.utc).isoformat(),
                    expires_at=None,
                    waterfall_tried=waterfall_tried,
                )

            # Log status for telemetry, continue to next provider
            if result.status == ProviderStatus.OK:
                fallback_reason = "No contacts found for this company"
                logger.warning(
                    f"{provider.provider_name.upper()}_EMPTY_RESULTS "
                    f"company={company_name} tier={tier}"
                )
            else:
                fallback_reason = "Unable to find contacts right now"
                logger.warning(
                    f"{provider.provider_name.upper()}_{result.status.value.upper()} "
                    f"company={company_name}: {result.error_message}"
                )

        # All providers exhausted - LinkedIn fallback
        waterfall_tried.append("linkedin_fallback")
        return self._create_fallback_response(
            company_name=company_name,
            company_id=company_id,
            tier=tier,
            is_startup=is_startup,
            target_role=target_role,
            target_function=target_function,
            user_location=user_location,
            industry=industry,
            reason=fallback_reason or "All providers unavailable",
            waterfall_tried=waterfall_tried,
        )

    async def _filter_suppressed_contacts(self, supabase, contacts: List[Contact]) -> List[Contact]:
        """Remove contacts whose email hash is present in suppression list."""
        if not contacts:
            return contacts
        try:
            email_to_hash = {}
            for contact in contacts:
                email = (contact.email or "").strip().lower()
                if email:
                    email_to_hash[email] = hashlib.sha256(email.encode("utf-8")).hexdigest()
            if not email_to_hash:
                return contacts

            result = await supabase.table("suppression_list").select("email_hash").in_(
                "email_hash", list(email_to_hash.values())
            ).execute()
            suppressed_hashes = {row.get("email_hash") for row in (result.data or []) if row.get("email_hash")}
            if not suppressed_hashes:
                return contacts

            filtered: List[Contact] = []
            for contact in contacts:
                email = (contact.email or "").strip().lower()
                if not email:
                    filtered.append(contact)
                    continue
                email_hash = email_to_hash.get(email)
                if email_hash not in suppressed_hashes:
                    filtered.append(contact)
            return filtered
        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; suppression filtering is best-effort.
            logger.warning(f"SUPPRESSION_FILTER_ERROR: {e}")
            return contacts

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
        industry: Optional[str],
        job_signals: Optional[JobSignals] = None,  # Phase 2
    ) -> Tuple[List[Contact], ProviderResult]:
        """
        Fetch contacts from provider, iterating contact specs.

        ONE request per spec to preserve intent (e.g., "2 recruiters + 1 HM").
        Returns (contacts, last_result) for status checking.

        Phase 2: When job_signals is provided, uses get_contact_types_for_job()
        to augment specs with signal-derived fields.

        Args:
            provider: ContactProvider to fetch from
            company_name: Company name
            company_domain: Company domain (more reliable)
            tier: Company tier
            is_startup: Whether company is a startup
            target_role: User's target role
            target_function: Target department
            user_location: User's location
            industry: Industry for filtering
            job_signals: Optional job signals for augmented specs (Phase 2)

        Returns:
            Tuple of (contacts list, last ProviderResult)
        """
        # Phase 2: Use signal-augmented specs when signals are available
        if job_signals and job_signals.has_any_signal:
            contact_specs = self._inference.get_contact_types_for_job(
                tier=tier,
                is_startup=is_startup,
                user_target_role=target_role,
                job_signals=job_signals,
            )
            logger.info(
                f"CONTACT_SPECS_AUGMENTED company={company_name} "
                f"has_manager={job_signals.has_hiring_manager} "
                f"has_team={job_signals.has_team_signal} "
                f"has_reporting={job_signals.has_reporting_signal}"
            )
        else:
            # Fallback to tier-based specs (no signals)
            contact_specs = self._inference.get_contact_types_direct(
                tier=tier,
                is_startup=is_startup,
                user_target_role=target_role,
            )

        all_contacts: List[Contact] = []
        last_result = ProviderResult(
            contacts=[],
            status=ProviderStatus.OK,
        )

        for spec in contact_specs:
            # Build SearchRequest for this spec
            request = self._build_search_request(
                spec=spec,
                company_name=company_name,
                company_domain=company_domain,
                target_function=target_function,
                user_location=user_location,
            )

            # FIX 3: Hard guardrail - never send empty search
            # Reject specs that have no role constraints (titles, seniorities, departments)
            # This prevents title-less searches that return 0 results from Apollo/Prospeo
            if not request.titles and not request.seniorities and not request.departments:
                logger.error(
                    f"INVALID_CONTACT_SPEC spec={spec.contact_type.value} "
                    f"target_name={getattr(spec, 'target_name', None)} "
                    f"- missing all role constraints, skipping"
                )
                continue

            # Call unified interface
            result = await provider.search_people(request)
            last_result = result

            if result.status != ProviderStatus.OK:
                # Provider unhealthy - stop with this provider
                logger.warning(
                    f"{provider.provider_name} unhealthy during spec fetch: "
                    f"{result.status.value}"
                )
                break

            # Convert ProviderContact → Contact, slice to spec.count
            # Post-filter by title relevance (Prospeo doesn't filter by title)
            titles_for_spec = self._get_titles_for_spec(spec.contact_type, target_function)
            matched_count = 0
            for provider_contact in result.contacts:
                if matched_count >= spec.count:
                    break
                # Post-filter: check if title is relevant for this contact type
                if not self._is_title_relevant(provider_contact.title, spec.contact_type, titles_for_spec):
                    logger.debug(
                        f"CONTACT_FILTERED title='{provider_contact.title}' "
                        f"not relevant for {spec.contact_type.value}"
                    )
                    continue

                # Enrich to get full details if provider supports it
                # Apollo search returns partial data (no email, no linkedin_url, no last_name)
                # Prospeo search returns masked emails
                needs_enrichment = (
                    provider_contact.email is None or
                    provider_contact.linkedin_url is None or
                    not provider_contact.last_name  # Apollo search doesn't return last name
                )

                if needs_enrichment and hasattr(provider, 'enrich_person'):
                    # Try enrichment based on what we have
                    enriched_data = None

                    if provider.provider_name == "apollo":
                        # Apollo: use person ID for most reliable match
                        enriched_data = await provider.enrich_person(
                            apollo_id=provider_contact.provider_id,
                            first_name=provider_contact.first_name,
                            company_domain=company_domain,
                            company_name=company_name,
                        )
                    elif provider_contact.linkedin_url:
                        # Prospeo/others: use LinkedIn URL
                        enriched_data = await provider.enrich_person(
                            linkedin_url=provider_contact.linkedin_url,
                            first_name=provider_contact.first_name,
                            last_name=provider_contact.last_name,
                            company_domain=company_domain,
                        )

                    if enriched_data:
                        # Handle different return types (string for Prospeo, dict for Apollo)
                        if isinstance(enriched_data, str):
                            # Prospeo returns just email string
                            enriched_email = enriched_data
                            provider_contact = ProviderContact(
                                provider_id=provider_contact.provider_id,
                                provider_name=provider_contact.provider_name,
                                first_name=provider_contact.first_name,
                                last_name=provider_contact.last_name,
                                full_name=provider_contact.full_name,
                                title=provider_contact.title,
                                headline=provider_contact.headline,
                                linkedin_url=provider_contact.linkedin_url,
                                email=enriched_email,
                                organization_name=provider_contact.organization_name,
                                city=provider_contact.city,
                                country=provider_contact.country,
                                seniority=provider_contact.seniority,
                                departments=provider_contact.departments,
                            )
                        else:
                            # Apollo returns dict with multiple fields
                            provider_contact = ProviderContact(
                                provider_id=provider_contact.provider_id,
                                provider_name=provider_contact.provider_name,
                                first_name=enriched_data.get("first_name") or provider_contact.first_name,
                                last_name=enriched_data.get("last_name") or provider_contact.last_name,
                                full_name=enriched_data.get("full_name") or provider_contact.full_name,
                                title=provider_contact.title,
                                headline=enriched_data.get("headline") or provider_contact.headline,
                                linkedin_url=enriched_data.get("linkedin_url") or provider_contact.linkedin_url,
                                email=enriched_data.get("email") or provider_contact.email,
                                organization_name=provider_contact.organization_name,
                                city=enriched_data.get("city") or provider_contact.city,
                                country=enriched_data.get("country") or provider_contact.country,
                                seniority=provider_contact.seniority,
                                departments=provider_contact.departments,
                            )

                contact = self._convert_provider_contact(
                    provider_contact=provider_contact,
                    spec=spec,
                    company_name=company_name,
                    target_role=target_role,
                    target_function=target_function,
                    user_location=user_location,
                )
                all_contacts.append(contact)
                matched_count += 1

        return all_contacts, last_result

    def _build_search_request(
        self,
        spec: ContactTypeSpec,
        company_name: str,
        company_domain: Optional[str],
        target_function: Optional[str],
        user_location: Optional[str],
    ) -> SearchRequest:
        """
        Build a SearchRequest for a contact spec.

        Maps contact type to appropriate titles and departments.
        Includes both for provider flexibility.

        Phase 2: Uses signal-derived fields from spec:
        - target_title_override: PREPENDED to titles (not replaced)
        - target_name: Used as keyword search for named person
        - team_filter: Added to keywords for team filtering

        Args:
            spec: Contact type specification
            company_name: Company name
            company_domain: Company domain
            target_function: Target department
            user_location: User's location

        Returns:
            SearchRequest configured for this spec
        """
        # Get base titles and departments for this contact type
        titles = self._get_titles_for_spec(spec.contact_type, target_function)
        departments = self._get_departments_for_spec(spec.contact_type, target_function)
        seniorities = self._get_seniorities_for_spec(spec.contact_type)

        # FIX 1: Hiring manager must ALWAYS have title constraint
        # When target_name is set (from job signals), titles may be empty,
        # leading to title-less searches that return 0 results from Apollo/Prospeo
        # Uses metadata-driven approach: derives titles from job_function/role_domain
        if not titles and spec.contact_type == ContactType.HIRING_MANAGER:
            # NOTE: team_filter is a search keyword, not a semantic role_domain.
            # We use it here because team names often encode domain (e.g., "Platform Engineering").
            # Future: pass job_signals.role_domain directly when available for stricter semantics.
            titles = self._inference.get_default_hiring_manager_titles(
                job_function=target_function,
                role_domain=spec.team_filter,
            )
            logger.debug(
                f"SEARCH_FALLBACK_TITLES spec=HIRING_MANAGER "
                f"function={target_function} domain={spec.team_filter}"
            )

        # Phase 2: PREPEND title override (preserves recall while increasing precision)
        if spec.target_title_override:
            titles = [spec.target_title_override] + titles
            logger.debug(
                f"SEARCH_TITLE_OVERRIDE spec={spec.contact_type.value} "
                f"override={spec.target_title_override}"
            )

        # Phase 2: Build keywords from signal-derived fields
        keywords: Optional[str] = None
        if spec.target_name:
            # FIX 2: Named manager must ADD role constraint, not replace
            # Apollo works better with "Sarah Chen Engineering Manager" than just "Sarah Chen"
            # This ensures the search has both name specificity and role filtering
            role_hint = titles[0] if titles else "Manager"
            keywords = f"{spec.target_name} {role_hint}"
            logger.debug(
                f"SEARCH_NAME_WITH_ROLE spec={spec.contact_type.value} "
                f"name={spec.target_name} role={role_hint}"
            )
        elif spec.team_filter:
            # Team filter (e.g., "Platform Engineering" team)
            keywords = spec.team_filter
            logger.debug(
                f"SEARCH_TEAM_FILTER spec={spec.contact_type.value} "
                f"team={spec.team_filter}"
            )

        return SearchRequest(
            company_name=company_name,
            company_domain=company_domain,
            titles=tuple(titles) if titles else None,
            departments=tuple(departments) if departments else None,
            seniorities=tuple(seniorities) if seniorities else None,
            locations=tuple([user_location]) if user_location else None,
            keywords=keywords,  # Phase 2: name or team filter
            limit=spec.count,
        )

    def _get_titles_for_spec(
        self,
        contact_type: ContactType,
        target_function: Optional[str],
    ) -> List[str]:
        """Get job titles for a contact type (used by Apollo/Prospeo)."""
        title_map = {
            ContactType.INTERNAL_RECRUITER: [
                "Recruiter",
                "Talent Acquisition",
                "Technical Recruiter",
                "Recruiting Manager",
            ],
            # HIRING_MANAGER gets manager-only titles (not IC titles)
            ContactType.HIRING_MANAGER: self._inference.get_default_hiring_manager_titles(
                job_function=target_function,
            ),
            # PEER gets IC titles
            ContactType.PEER: self._function_to_ic_titles(target_function),
            ContactType.DEPT_HEAD: [
                f"VP {target_function or 'Engineering'}",
                f"Head of {target_function or 'Engineering'}",
                f"Director {target_function or 'Engineering'}",
            ],
            ContactType.FOUNDER: ["Founder", "CEO", "CTO", "Co-Founder"],
            ContactType.EXTERNAL_RECRUITER: [
                "Recruiter",
                "Executive Recruiter",
                "Technical Recruiter",
            ],
        }
        return title_map.get(contact_type, [])

    def _function_to_ic_titles(self, target_function: Optional[str]) -> List[str]:
        """Convert target function to IC (individual contributor) job titles for PEER search."""
        if not target_function:
            return ["Software Engineer", "Senior Engineer", "Staff Engineer"]

        function_lower = target_function.lower()
        if "engineer" in function_lower or "software" in function_lower:
            return [
                "Software Engineer",
                "Senior Software Engineer",
                "Staff Engineer",
                "Principal Engineer",
            ]
        elif "product" in function_lower:
            return [
                "Product Manager",
                "Senior Product Manager",
                "Group Product Manager",
            ]
        elif "design" in function_lower:
            return [
                "Design Manager",
                "Senior Designer",
                "Product Designer",
                "UX Designer",
            ]
        elif "data" in function_lower:
            return [
                "Data Scientist",
                "Data Engineer",
                "Analytics Manager",
                "Machine Learning Engineer",
            ]
        else:
            return [f"{target_function} Manager", f"Senior {target_function}"]

    def _get_departments_for_spec(
        self,
        contact_type: ContactType,
        target_function: Optional[str],
    ) -> List[str]:
        """Get departments for a contact type (used by Prospeo)."""
        department_map = {
            ContactType.INTERNAL_RECRUITER: ["Recruiting & Talent Acquisition"],
            ContactType.HIRING_MANAGER: self._function_to_departments(target_function),
            ContactType.PEER: self._function_to_departments(target_function),
            ContactType.DEPT_HEAD: self._function_to_departments(target_function),
            ContactType.FOUNDER: ["C-Suite"],
            ContactType.EXTERNAL_RECRUITER: ["Recruiting & Talent Acquisition"],
        }
        return department_map.get(contact_type, ["Human Resources"])

    def _function_to_departments(self, target_function: Optional[str]) -> List[str]:
        """Convert target function to departments."""
        if not target_function:
            return ["Engineering & Technical"]

        function_lower = target_function.lower()
        if "engineer" in function_lower or "technical" in function_lower:
            return ["Engineering & Technical", "Software Development"]
        elif "product" in function_lower:
            return ["Product Management", "Product Development"]
        elif "design" in function_lower:
            return ["All Design", "Graphic / Visual / Brand Design"]
        elif "data" in function_lower:
            return ["Data Science & Analysis", "Business Intelligence"]
        elif "sales" in function_lower:
            return ["Sales", "Business Development"]
        elif "marketing" in function_lower:
            return ["Marketing"]
        elif "finance" in function_lower:
            return ["Finance & Banking", "Accounting"]
        else:
            return ["Engineering & Technical"]

    def _get_seniorities_for_spec(
        self,
        contact_type: ContactType,
    ) -> Optional[List[str]]:
        """Get seniority levels for a contact type."""
        seniority_map = {
            ContactType.INTERNAL_RECRUITER: ["manager", "senior"],
            ContactType.HIRING_MANAGER: ["manager", "director"],
            ContactType.PEER: ["senior", "entry"],
            ContactType.DEPT_HEAD: ["director", "vp", "head"],
            ContactType.FOUNDER: ["founder", "c_suite"],
            ContactType.EXTERNAL_RECRUITER: None,
        }
        return seniority_map.get(contact_type)

    def _is_title_relevant(
        self,
        title: Optional[str],
        contact_type: ContactType,
        expected_titles: List[str],
    ) -> bool:
        """
        Check if a contact's title is relevant for the contact type.

        Prospeo returns contacts by department + seniority, not by title.
        This post-filter ensures we only return contacts with relevant titles.
        E.g., for HIRING_MANAGER + Engineering, we want "Engineering Manager"
        not "Project Manager" or "Account Manager".

        Args:
            title: Contact's job title
            contact_type: Expected contact type
            expected_titles: List of expected title patterns

        Returns:
            True if title is relevant, False otherwise
        """
        if not title:
            return True  # Allow if no title (can't filter)

        title_lower = title.lower()

        # For recruiters, any recruiter title is fine
        if contact_type == ContactType.INTERNAL_RECRUITER:
            recruiter_keywords = ["recruit", "talent", "ta ", "hr ", "people"]
            return any(kw in title_lower for kw in recruiter_keywords)

        # For hiring manager, check if title matches function-specific manager patterns
        if contact_type == ContactType.HIRING_MANAGER:
            # Must contain manager/director/head/vp/lead keywords
            manager_keywords = ["manager", "director", "head of", "vp ", "vice president", "lead"]
            has_manager_keyword = any(kw in title_lower for kw in manager_keywords)
            if not has_manager_keyword:
                return False
            # Exclude generic managers that aren't function-specific
            # E.g., "Project Manager", "Account Manager" should be excluded for Engineering
            exclude_patterns = ["project manager", "account manager", "office manager", "operations manager"]
            # But only exclude if we have specific expected titles
            if expected_titles and any(t.lower() not in ["manager", "director", "head", "vp"] for t in expected_titles):
                for pattern in exclude_patterns:
                    if pattern in title_lower:
                        return False
            return True

        # For peer, check if title matches expected IC patterns
        if contact_type == ContactType.PEER:
            # Check if any expected title word appears in the title
            for expected in expected_titles:
                if expected.lower() in title_lower:
                    return True
            # Fallback: allow if has "engineer" or "developer" for engineering peers
            return "engineer" in title_lower or "developer" in title_lower

        # For other types, allow all
        return True

    def _convert_provider_contact(
        self,
        provider_contact: ProviderContact,
        spec: ContactTypeSpec,
        company_name: str,
        target_role: Optional[str],
        target_function: Optional[str],
        user_location: Optional[str],
    ) -> Contact:
        """
        Convert unified ProviderContact to business Contact.

        Phase 2: Sets signal_badge based on spec's signal-derived fields.

        Args:
            provider_contact: Unified contact from provider
            spec: Contact type specification
            company_name: Company name for why_them template
            target_role: User's target role for template
            target_function: Target department for template
            user_location: User's location for template

        Returns:
            Business-level Contact object
        """
        # Generate "why them" label using spec template
        why_them = spec.why_them_template.format(
            function=target_function or "Engineering",
            target_role=target_role or "this role",
            company=company_name or "this company",
            location=user_location or "your area",
        )

        # Phase 2: Derive signal badge from spec fields
        signal_badge = self._derive_signal_badge(spec)

        return Contact(
            id=str(uuid.uuid4()),
            full_name=provider_contact.full_name,
            first_name=provider_contact.first_name,
            last_name=provider_contact.last_name,
            current_title=provider_contact.title,
            headline=provider_contact.headline,
            linkedin_url=provider_contact.linkedin_url,
            email=provider_contact.email,  # Enriched email
            contact_type=spec.contact_type.value,
            relevance_reason=why_them,
            why_them=why_them,
            seniority=provider_contact.seniority,
            current_department=(
                provider_contact.departments[0]
                if provider_contact.departments else None
            ),
            apollo_person_id=(
                provider_contact.provider_id
                if provider_contact.provider_name == "apollo" else None
            ),
            prospeo_person_id=(
                provider_contact.provider_id
                if provider_contact.provider_name == "prospeo" else None
            ),
            source_provider=provider_contact.provider_name,
            signal_badge=signal_badge,  # Phase 2
        )

    def _derive_signal_badge(self, spec: ContactTypeSpec) -> Optional[str]:
        """
        Derive signal badge from spec's signal-derived fields.

        Badge Taxonomy (Phase 2):
        - target_name -> "Named in job posting"
        - target_title_override -> "Reports to this role"
        - team_filter -> "Same team: {team_name}"
        - (none) -> None (tier-based default)
        """
        if spec.target_name:
            return "Named in job posting"
        elif spec.target_title_override:
            return "Reports to this role"
        elif spec.team_filter:
            return f"Same team: {spec.team_filter}"
        return None

    async def _get_cached_contacts(
        self,
        supabase,
        company_id: Optional[str] = None,
        company_name: Optional[str] = None,
    ) -> List[Contact]:
        """
        Fetch cached contacts from database.

        Lookup by company_id first, fallback to company_name for LLM companies.

        Args:
            supabase: Supabase client
            company_id: Company UUID (primary lookup key)
            company_name: Company name (fallback for LLM companies)

        Returns:
            List of Contact objects
        """
        try:
            query = supabase.table("company_contacts").select(
                "id, first_name, last_name, linkedin_url, headline, "
                "current_title, current_department, seniority, "
                "contact_type, relevance_reason, why_them, "
                "apollo_person_id, prospeo_person_id, source_provider, expires_at"
            )

            if company_id:
                query = query.eq("company_id", company_id)
            elif company_name:
                query = query.eq("company_name", company_name).is_("company_id", "null")
            else:
                return []

            # Only return non-expired contacts
            result = await query.gte(
                "expires_at", datetime.now(timezone.utc).isoformat()
            ).execute()

            if not result.data:
                return []

            contacts = []
            for row in result.data:
                contacts.append(Contact(
                    id=str(row["id"]),
                    first_name=row["first_name"],
                    last_name=row["last_name"],
                    full_name=f"{row['first_name']} {row['last_name']}",
                    current_title=row.get("current_title"),
                    headline=row.get("headline"),
                    linkedin_url=row.get("linkedin_url"),
                    contact_type=row["contact_type"],
                    relevance_reason=row.get("relevance_reason"),
                    why_them=row.get("why_them"),
                    seniority=row.get("seniority"),
                    current_department=row.get("current_department"),
                    apollo_person_id=row.get("apollo_person_id"),
                    prospeo_person_id=row.get("prospeo_person_id"),
                    source_provider=row.get("source_provider"),
                ))

            return contacts

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; cache query can fail for expected transport/DB issues.
            logger.error(f"Error querying cached contacts: {e}")
            return []

    async def _store_contacts_to_cache(
        self,
        supabase,
        company_id: Optional[str],
        company_name: str,
        contacts: List[Contact],
        tier: str,
        source_provider: str,
    ) -> int:
        """
        Store contacts in cache with deduplication.

        Args:
            supabase: Supabase client
            company_id: Company UUID (nullable for LLM companies)
            company_name: Company name
            contacts: List of Contact objects
            tier: Tier these contacts are for
            source_provider: Source provider name

        Returns:
            Number of contacts stored
        """
        stored = 0
        for contact in contacts:
            insert_data = {
                "company_name": company_name,
                "company_id": company_id,
                "first_name": contact.first_name,
                "last_name": contact.last_name,
                "linkedin_url": contact.linkedin_url,
                "headline": contact.headline,
                "current_title": contact.current_title,
                "current_department": contact.current_department,
                "seniority": contact.seniority,
                "contact_type": contact.contact_type,
                "relevance_tier": tier,
                "relevance_reason": contact.relevance_reason,
                "why_them": contact.why_them,
                "source_provider": source_provider,
                "apollo_person_id": contact.apollo_person_id,
                "prospeo_person_id": contact.prospeo_person_id,
                "expires_at": (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat(),
            }

            # Add fetch timestamp and cache expiry
            insert_data["expires_at"] = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
            if source_provider == "apollo":
                insert_data["apollo_fetched_at"] = datetime.now(timezone.utc).isoformat()
            elif source_provider == "prospeo":
                insert_data["prospeo_fetched_at"] = datetime.now(timezone.utc).isoformat()

            if await self._store_contact_to_db(
                supabase,
                insert_data,
                company_id,
                contact.apollo_person_id or contact.prospeo_person_id,
            ):
                stored += 1

        logger.info(
            f"CONTACTS_STORED company={company_name} "
            f"source={source_provider} count={stored}"
        )
        return stored

    async def _store_contact_to_db(
        self,
        supabase,
        insert_data: Dict[str, Any],
        company_id: Optional[str],
        person_id: Optional[str],
    ) -> bool:
        """
        Store a single contact to database with deduplication.

        Args:
            supabase: Supabase client
            insert_data: Contact data to insert
            company_id: Company UUID
            person_id: Provider person ID (for dedupe)

        Returns:
            True if stored successfully
        """
        try:
            if person_id and company_id:
                # Primary dedupe: company_id + provider_id
                result = await supabase.table("company_contacts").upsert(
                    insert_data,
                    on_conflict="company_id,apollo_person_id",
                ).execute()
            elif person_id:
                # LLM company fallback: company_name + provider_id
                result = await supabase.table("company_contacts").upsert(
                    insert_data,
                    on_conflict="company_name,apollo_person_id",
                ).execute()
            else:
                # No provider_id: insert without dedupe
                result = await supabase.table("company_contacts").insert(
                    insert_data,
                ).execute()

            return bool(result.data)

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; cache write is best-effort.
            logger.warning(f"Error storing contact: {e}")
            return False

    def _create_fallback_response(
        self,
        company_name: str,
        company_id: Optional[str],
        tier: str,
        is_startup: bool,
        target_role: Optional[str],
        target_function: Optional[str],
        user_location: Optional[str],
        industry: Optional[str],
        reason: str,
        waterfall_tried: Optional[List[str]] = None,
    ) -> ContactsResponse:
        """
        Create response with LinkedIn Boolean search fallback.

        Called after waterfall exhausts all providers.
        """
        searches = self._linkedin.get_searches_for_tier(
            tier=tier,
            company_name=company_name,
            is_startup=is_startup,
            target_role=target_role,
            target_function=target_function,
            user_location=user_location,
            industry=industry,
        )

        linkedin_searches = [
            {
                "contact_type": s.contact_type,
                "label": s.label,
                "query": s.query,
                "url": s.url,
            }
            for s in searches
        ]

        return ContactsResponse(
            company_name=company_name,
            company_id=company_id,
            contacts=[],
            source="linkedin_fallback",
            cached_at=None,
            expires_at=None,
            linkedin_searches=linkedin_searches,
            fallback_reason=reason,
            waterfall_tried=waterfall_tried,
        )

    async def store_contacts(
        self,
        company_name: str,
        company_id: Optional[str],
        contacts: List[Dict[str, Any]],
        tier: str,
        source_provider: str = "manual",
    ) -> int:
        """
        Store contacts in the cache (public API for manual entry).

        Args:
            company_name: Company name
            company_id: Company UUID (optional)
            contacts: List of contact dicts to store
            tier: Tier these contacts are relevant for
            source_provider: Source of contacts

        Returns:
            Number of contacts stored
        """
        from utils.db_auth import db_auth_manager, get_shared_supabase_service_role

        service_client, _ = await get_shared_supabase_service_role()
        if not db_auth_manager.is_available() or service_client is None:
            logger.warning("Database unavailable, cannot store contacts")
            return 0

        stored = 0
        for contact in contacts:
            insert_data = {
                "company_name": company_name,
                "company_id": company_id,
                "first_name": contact["first_name"],
                "last_name": contact["last_name"],
                "linkedin_url": contact.get("linkedin_url"),
                "headline": contact.get("headline"),
                "current_title": contact.get("current_title"),
                "current_department": contact.get("current_department"),
                "seniority": contact.get("seniority"),
                "contact_type": contact["contact_type"],
                "relevance_tier": tier,
                "relevance_reason": contact.get("relevance_reason"),
                "why_them": contact.get("why_them"),
                "source_provider": source_provider,
                "apollo_person_id": contact.get("apollo_person_id"),
                "prospeo_person_id": contact.get("prospeo_person_id"),
            }

            person_id = contact.get("apollo_person_id") or contact.get("prospeo_person_id")
            if await self._store_contact_to_db(
                service_client, insert_data, company_id, person_id
            ):
                stored += 1

        logger.info(
            f"CONTACTS_STORED company={company_name} "
            f"source={source_provider} count={stored}"
        )
        return stored

    def get_contact_type_label(self, contact_type: str) -> str:
        """Get human-readable label for contact type."""
        labels = {
            "internal_recruiter": "Recruiter",
            "hiring_manager": "Hiring Manager",
            "peer": "Team Member",
            "dept_head": "Department Head",
            "founder": "Founder",
            "external_recruiter": "External Recruiter",
        }
        return labels.get(contact_type, contact_type.replace("_", " ").title())


# Singleton instance
_contact_service: Optional[ContactService] = None


def get_contact_service() -> ContactService:
    """Get or create ContactService singleton."""
    global _contact_service
    if _contact_service is None:
        _contact_service = ContactService()
    return _contact_service
