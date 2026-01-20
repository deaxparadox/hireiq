"""
Contact Service - CRUD operations for company_contacts table.

Handles:
- Fetching cached contacts for a company
- Storing new contacts (from Apollo, Prospeo, or manual entry)
- Cache expiration (30-day TTL)
- LinkedIn search URL generation as fallback

Waterfall Enrichment Strategy:
1. Check cache first
2. Try Apollo (primary source)
3. Try Prospeo (secondary source / fallback)
4. LinkedIn Boolean search (fallback when APIs fail)

Fixes Applied:
- FIX #2: Layered deduplication (apollo_person_id primary, dedupe_key fallback)
- FIX #3: Cache lookup by company_id, not company_name
- FIX #4: Job context for Tier A precision
- FIX #5: User location for external recruiter locality
- FIX #6: Waterfall enrichment (Apollo → Prospeo → LinkedIn)
"""

import logging
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Literal

from .contact_inference import ContactType, ContactInferenceService
from .apollo_client import ApolloClient, ApolloContact, get_apollo_client
from .prospeo_client import ProspeoClient, ProspeoContact, get_prospeo_client
from .linkedin_fallback import LinkedInFallback, LinkedInSearch, get_linkedin_fallback

logger = logging.getLogger(__name__)


@dataclass
class Contact:
    """Contact data structure for API responses."""
    id: str
    full_name: str
    first_name: str
    last_name: str
    current_title: Optional[str]
    headline: Optional[str]
    linkedin_url: Optional[str]
    contact_type: str
    relevance_reason: Optional[str]
    why_them: Optional[str] = None  # UX label from Perplexity feedback
    seniority: Optional[str] = None
    current_department: Optional[str] = None
    apollo_person_id: Optional[str] = None  # FIX #2: For deduplication
    prospeo_person_id: Optional[str] = None  # FIX #6: Prospeo waterfall support
    source_provider: Optional[str] = None  # "apollo", "prospeo", "manual"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for API response (excluding None values)."""
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class ContactsResponse:
    """Response structure for get_contacts_for_company."""
    company_name: str
    company_id: Optional[str]  # FIX #3: Include company_id in response
    contacts: List[Contact]
    source: Literal["cache", "apollo", "prospeo", "linkedin_fallback"]  # FIX #6: Added prospeo
    cached_at: Optional[str]
    expires_at: Optional[str]
    linkedin_searches: Optional[List[Dict[str, str]]] = None  # Multiple targeted searches
    fallback_reason: Optional[str] = None
    waterfall_tried: Optional[List[str]] = None  # FIX #6: Track which sources were tried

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


class ContactService:
    """
    Service for managing company contacts.

    Handles caching, Apollo fetching, and LinkedIn search fallbacks.

    FIX #3: Uses company_id for cache lookup (not company_name).
    FIX #4: Accepts job context for Tier A precision.
    FIX #5: Accepts user_location for external recruiter locality.

    Usage:
        from utils.db_auth import db_auth_manager

        service = ContactService()
        response = await service.get_contacts_for_company(
            company_id="uuid",
            company_name="OpenAI",
            tier="A",
            target_role="Software Engineer",
        )
    """

    def __init__(self):
        self._inference = ContactInferenceService()
        self._apollo = get_apollo_client()
        self._prospeo = get_prospeo_client()  # FIX #6: Waterfall secondary source
        self._linkedin = get_linkedin_fallback()

    async def get_contacts_for_company(
        self,
        company_name: str,
        tier: Literal["A", "B", "C"],
        company_id: Optional[str] = None,  # FIX #3: Primary lookup key
        company_domain: Optional[str] = None,
        company_data: Optional[Dict[str, Any]] = None,
        target_role: Optional[str] = None,       # FIX #4
        target_function: Optional[str] = None,   # FIX #4
        user_location: Optional[str] = None,     # FIX #5
        industry: Optional[str] = None,
    ) -> ContactsResponse:
        """
        Get contacts for a company, using cache, Apollo, or LinkedIn fallback.

        This is the main entry point for contact discovery. It implements a
        cache-first strategy with Apollo API as the primary data source and
        LinkedIn Boolean search as the fallback.

        Flow (FIX #3):
        1. Check cache by company_id (or company_name for LLM companies)
        2. If cache hit and not expired, return cached contacts
        3. If cache miss, try Apollo API
        4. If Apollo returns results, cache and return
        5. If Apollo fails/empty, return LinkedIn Boolean search fallback

        The tier determines WHAT contacts to fetch:
        - Tier A: 2 recruiters + 1 hiring manager (active application)
        - Tier B: 1 recruiter + 1 peer (speculative application)
        - Tier C: 1 founder/dept_head + 1 external recruiter (speculative outreach)

        Args:
            company_name: Name of the company
            tier: Company tier (A, B, C)
            company_id: Company UUID (for verified companies) - FIX #3
            company_domain: Company domain (more reliable for Apollo)
            company_data: Company data dict (for is_startup check)
            target_role: User's target role (FIX #4)
            target_function: Target department (FIX #4)
            user_location: User's location (FIX #5)
            industry: Industry for external recruiter search

        Returns:
            ContactsResponse with contacts or LinkedIn search fallback
        """
        # Import here to avoid circular imports
        from utils.db_auth import db_auth_manager

        # Determine if this is a startup (affects Tier C contact types)
        # - Startups (<200 employees) → founder + external recruiter
        # - Established (200+ employees) → dept head + external recruiter
        is_startup = False
        if company_data:
            from .contact_inference import is_startup as check_startup
            is_startup = check_startup(company_data)

        # FIX #3: Check cache by company_id first
        if db_auth_manager.is_available():
            try:
                cached_contacts = await self._get_cached_contacts(
                    db_auth_manager.supabase,
                    company_id=company_id,
                    company_name=company_name,
                )

                if cached_contacts:
                    logger.info(
                        f"CONTACTS_CACHE_HIT company_id={company_id} name={company_name} tier={tier} count={len(cached_contacts)}"
                    )
                    return ContactsResponse(
                        company_name=company_name,
                        company_id=company_id,
                        contacts=cached_contacts,
                        source="cache",
                        cached_at=datetime.now(timezone.utc).isoformat(),
                        expires_at=None,
                    )
            except Exception as e:
                # Log with stack trace but continue to Apollo (cache is optional)
                logger.error(
                    f"CACHE_LOOKUP_ERROR company_id={company_id} name={company_name}: {e}",
                    exc_info=True
                )

        # Cache miss - try waterfall: Apollo → Prospeo → LinkedIn
        logger.info(f"CONTACTS_CACHE_MISS company_id={company_id} name={company_name} tier={tier}")

        # Track which sources were tried for debugging
        waterfall_tried = []
        fallback_reason = None

        # ========================================
        # WATERFALL STEP 1: Try Apollo (primary)
        # ========================================
        if self._apollo.is_available():
            waterfall_tried.append("apollo")
            try:
                apollo_contacts = await self._fetch_from_apollo(
                    company_name=company_name,
                    company_domain=company_domain,
                    tier=tier,
                    is_startup=is_startup,
                    target_role=target_role,
                    target_function=target_function,
                    user_location=user_location,
                    industry=industry,
                )

                if apollo_contacts:
                    # Store in cache (non-blocking - don't fail if cache write fails)
                    if db_auth_manager.is_available():
                        await self._store_contacts_to_cache(
                            db_auth_manager.supabase,
                            company_id=company_id,
                            company_name=company_name,
                            contacts=apollo_contacts,
                            tier=tier,
                            source_provider="apollo",
                        )

                    return ContactsResponse(
                        company_name=company_name,
                        company_id=company_id,
                        contacts=apollo_contacts,
                        source="apollo",
                        cached_at=datetime.now(timezone.utc).isoformat(),
                        expires_at=None,
                        waterfall_tried=waterfall_tried,
                    )
                else:
                    fallback_reason = f"Apollo returned no contacts for {company_name}"
                    logger.warning(
                        f"APOLLO_EMPTY_RESULTS company={company_name} tier={tier} "
                        f"domain={company_domain} - trying Prospeo"
                    )

            except Exception as e:
                fallback_reason = f"Apollo API error: {str(e)}"
                logger.error(
                    f"APOLLO_FETCH_ERROR company={company_name} tier={tier} error={e} - trying Prospeo",
                    exc_info=True
                )
        else:
            fallback_reason = "Apollo API key not configured"
            logger.info(f"APOLLO_UNAVAILABLE company={company_name} - trying Prospeo")

        # ========================================
        # WATERFALL STEP 2: Try Prospeo (secondary)
        # ========================================
        if self._prospeo.is_available():
            waterfall_tried.append("prospeo")
            try:
                prospeo_contacts = await self._fetch_from_prospeo(
                    company_name=company_name,
                    company_domain=company_domain,
                    tier=tier,
                    is_startup=is_startup,
                    target_role=target_role,
                    target_function=target_function,
                    user_location=user_location,
                    industry=industry,
                )

                if prospeo_contacts:
                    # Store in cache
                    if db_auth_manager.is_available():
                        await self._store_contacts_to_cache(
                            db_auth_manager.supabase,
                            company_id=company_id,
                            company_name=company_name,
                            contacts=prospeo_contacts,
                            tier=tier,
                            source_provider="prospeo",
                        )

                    return ContactsResponse(
                        company_name=company_name,
                        company_id=company_id,
                        contacts=prospeo_contacts,
                        source="prospeo",
                        cached_at=datetime.now(timezone.utc).isoformat(),
                        expires_at=None,
                        waterfall_tried=waterfall_tried,
                    )
                else:
                    fallback_reason = f"Prospeo also returned no contacts for {company_name}"
                    logger.warning(
                        f"PROSPEO_EMPTY_RESULTS company={company_name} tier={tier} "
                        f"domain={company_domain} - falling back to LinkedIn"
                    )

            except Exception as e:
                fallback_reason = f"Prospeo API error: {str(e)}"
                logger.error(
                    f"PROSPEO_FETCH_ERROR company={company_name} tier={tier} error={e} - falling back to LinkedIn",
                    exc_info=True
                )
        else:
            logger.info(f"PROSPEO_UNAVAILABLE company={company_name} - falling back to LinkedIn")

        # ========================================
        # WATERFALL STEP 3: LinkedIn fallback
        # ========================================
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
            reason=fallback_reason or "All API sources failed",
            waterfall_tried=waterfall_tried,
        )

    async def _fetch_from_apollo(
        self,
        company_name: str,
        company_domain: Optional[str],
        tier: str,
        is_startup: bool,
        target_role: Optional[str],
        target_function: Optional[str],
        user_location: Optional[str],
        industry: Optional[str],
    ) -> List[Contact]:
        """
        Fetch contacts from Apollo based on tier and company stage.

        Args:
            company_name: Company name for Apollo search
            company_domain: Company domain (more reliable for Apollo matching)
            tier: Company tier (A, B, C) determines contact types
            is_startup: Pre-computed startup flag for Tier C routing
            target_role: User's target role for hiring manager precision
            target_function: Target department (Engineering, Product, etc.)
            user_location: User's location for external recruiter locality
            industry: Industry for external recruiter search

        Returns:
            List of Contact objects from Apollo, empty list if no results
        """
        # Get contact type specifications based on tier
        # Note: is_startup is pre-computed by caller, we pass a minimal dict
        # that signals startup status without re-computing
        contact_specs = self._inference.get_contact_types_direct(
            tier=tier,
            is_startup=is_startup,
            user_target_role=target_role,
        )

        all_contacts = []

        for spec in contact_specs:
            filters = self._inference.get_apollo_filters(
                contact_type=spec.contact_type,
                company_name=company_name,
                company_domain=company_domain,
                target_role=target_role,
                target_function=target_function,
                user_location=user_location,
                industry=industry,
            )

            apollo_results = await self._apollo.search_people(
                organization_name=filters.get("organization_name"),
                organization_domain=filters.get("organization_domain"),
                person_titles=filters.get("person_titles"),
                person_seniorities=filters.get("person_seniorities"),
                person_locations=filters.get("person_locations"),
                keywords=filters.get("keywords"),
                per_page=spec.count,
            )

            # Convert Apollo results to Contact objects
            for apollo_contact in apollo_results[:spec.count]:
                # Generate "why them" label
                # Note: Use "or" to handle both None and empty strings
                why_them = spec.why_them_template.format(
                    function=target_function or "Engineering",
                    target_role=target_role or "this",
                    company=company_name or "Unknown",
                    location=user_location or "your area",
                )

                contact = Contact(
                    id="",  # Will be set by DB
                    full_name=apollo_contact.full_name,
                    first_name=apollo_contact.first_name,
                    last_name=apollo_contact.last_name,
                    current_title=apollo_contact.title,
                    headline=apollo_contact.headline,
                    linkedin_url=apollo_contact.linkedin_url,
                    contact_type=spec.contact_type.value,
                    relevance_reason=why_them,
                    why_them=why_them,
                    seniority=apollo_contact.seniority,
                    current_department=apollo_contact.departments[0] if apollo_contact.departments else None,
                    apollo_person_id=apollo_contact.apollo_person_id,
                    source_provider="apollo",
                )
                all_contacts.append(contact)

        return all_contacts

    async def _fetch_from_prospeo(
        self,
        company_name: str,
        company_domain: Optional[str],
        tier: str,
        is_startup: bool,
        target_role: Optional[str],
        target_function: Optional[str],
        user_location: Optional[str],
        industry: Optional[str],
    ) -> List[Contact]:
        """
        Fetch contacts from Prospeo based on tier and company stage.

        FIX #6: Waterfall secondary source - called when Apollo fails/empty.

        Args:
            company_name: Company name for Prospeo search
            company_domain: Company domain (more reliable for Prospeo matching)
            tier: Company tier (A, B, C) determines contact types
            is_startup: Pre-computed startup flag for Tier C routing
            target_role: User's target role for hiring manager precision
            target_function: Target department (Engineering, Product, etc.)
            user_location: User's location for external recruiter locality
            industry: Industry for external recruiter search

        Returns:
            List of Contact objects from Prospeo, empty list if no results
        """
        # Get contact type specifications based on tier
        contact_specs = self._inference.get_contact_types_direct(
            tier=tier,
            is_startup=is_startup,
            user_target_role=target_role,
        )

        all_contacts = []

        for spec in contact_specs:
            # Map contact type to Prospeo department filter
            departments = self._get_prospeo_departments(spec.contact_type, target_function)
            seniorities = self._get_prospeo_seniorities(spec.contact_type)

            # Prospeo search - prefer domain over name
            prospeo_results = await self._prospeo.search_people(
                company_domains=[company_domain] if company_domain else None,
                company_names=[company_name] if not company_domain else None,
                person_departments=departments,
                person_seniorities=seniorities,
                person_locations=[user_location] if user_location else None,
                page=1,
            )

            # Convert Prospeo results to Contact objects
            for prospeo_contact in prospeo_results[:spec.count]:
                # Generate "why them" label
                why_them = spec.why_them_template.format(
                    function=target_function or "Engineering",
                    target_role=target_role or "this",
                    company=company_name or "Unknown",
                    location=user_location or "your area",
                )

                contact = Contact(
                    id="",  # Will be set by DB
                    full_name=prospeo_contact.full_name,
                    first_name=prospeo_contact.first_name,
                    last_name=prospeo_contact.last_name,
                    current_title=prospeo_contact.title,
                    headline=None,  # Prospeo doesn't return headline in search
                    linkedin_url=prospeo_contact.linkedin_url,
                    contact_type=spec.contact_type.value,
                    relevance_reason=why_them,
                    why_them=why_them,
                    seniority=prospeo_contact.seniority,
                    current_department=None,  # Would need enrichment
                    prospeo_person_id=prospeo_contact.prospeo_person_id,
                    source_provider="prospeo",
                )
                all_contacts.append(contact)

        return all_contacts

    def _get_prospeo_departments(
        self,
        contact_type: ContactType,
        target_function: Optional[str] = None,
    ) -> List[str]:
        """Map contact type to Prospeo department values."""
        # Map contact types to Prospeo departments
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
        """Convert target function to Prospeo department values."""
        if not target_function:
            return ["Engineering & Technical"]

        function_lower = target_function.lower()
        if "engineer" in function_lower or "technical" in function_lower or "software" in function_lower:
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
        elif "hr" in function_lower or "people" in function_lower:
            return ["Human Resources"]
        else:
            return ["Engineering & Technical"]

    def _get_prospeo_seniorities(self, contact_type: ContactType) -> Optional[List[str]]:
        """Map contact type to Prospeo seniority filter.

        Valid Prospeo seniority values:
        - Founder/Owner, C-Suite, Partner, Vice President, Head, Director, Manager, Senior, Entry, Intern
        """
        seniority_map = {
            ContactType.INTERNAL_RECRUITER: ["Manager", "Senior"],
            ContactType.HIRING_MANAGER: ["Manager", "Director"],
            ContactType.PEER: ["Senior", "Entry"],
            ContactType.DEPT_HEAD: ["Director", "Vice President", "Head"],
            ContactType.FOUNDER: ["Founder/Owner", "C-Suite"],
            ContactType.EXTERNAL_RECRUITER: None,  # Don't filter - external recruiters vary
        }
        return seniority_map.get(contact_type)

    async def _get_cached_contacts(
        self,
        supabase,
        company_id: Optional[str] = None,  # FIX #3: Primary lookup key
        company_name: Optional[str] = None,
    ) -> List[Contact]:
        """
        Fetch cached contacts from database.

        FIX #3: Lookup by company_id first, fallback to company_name for LLM companies.

        Args:
            supabase: Supabase client
            company_id: Company UUID (primary lookup key)
            company_name: Company name (fallback for LLM companies)

        Returns:
            List of Contact objects
        """
        try:
            # Build query - FIX #3: Use company_id when available
            query = supabase.table("company_contacts").select(
                "id, first_name, last_name, linkedin_url, headline, "
                "current_title, current_department, seniority, "
                "contact_type, relevance_reason, why_them, apollo_person_id, expires_at"
            )

            if company_id:
                # Primary lookup by company_id (preferred - exact match)
                query = query.eq("company_id", company_id)
            elif company_name:
                # Fallback for LLM companies (no company_id)
                # Use exact match (eq) instead of ilike to avoid matching wrong companies
                # e.g., "Open" should not match "OpenAI" and "OpenTable"
                query = query.eq("company_name", company_name).is_("company_id", "null")
            else:
                return []

            # Only return non-expired contacts
            result = query.gte(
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
                ))

            return contacts

        except Exception as e:
            logger.error(f"Error querying cached contacts: {e}")
            return []

    async def _store_contact_to_db(
        self,
        supabase,
        insert_data: Dict[str, Any],
        company_id: Optional[str],
        apollo_person_id: Optional[str],
    ) -> bool:
        """
        Store a single contact to the database with FIX #2 deduplication.

        Args:
            supabase: Supabase client
            insert_data: Contact data to insert
            company_id: Company UUID (for determining dedupe strategy)
            apollo_person_id: Apollo person ID (primary dedupe key)

        Returns:
            True if stored successfully, False otherwise
        """
        try:
            # FIX #2: Layered deduplication strategy
            if apollo_person_id and company_id:
                # Primary dedupe: company_id + apollo_person_id
                result = supabase.table("company_contacts").upsert(
                    insert_data,
                    on_conflict="company_id,apollo_person_id",
                ).execute()
            elif apollo_person_id:
                # LLM company fallback: company_name + apollo_person_id
                result = supabase.table("company_contacts").upsert(
                    insert_data,
                    on_conflict="company_name,apollo_person_id",
                ).execute()
            else:
                # No apollo_id: dedupe_key handles it at DB level
                result = supabase.table("company_contacts").insert(
                    insert_data,
                ).execute()

            return bool(result.data)

        except Exception as e:
            # Could be a duplicate - log but don't fail
            logger.warning(f"Error storing contact: {e}")
            return False

    async def _store_contacts_to_cache(
        self,
        supabase,
        company_id: Optional[str],
        company_name: str,
        contacts: List[Contact],
        tier: str,
        source_provider: str = "apollo",
    ) -> int:
        """
        Store contacts in cache with FIX #2 deduplication.

        FIX #6: Unified storage for both Apollo and Prospeo contacts.

        Args:
            supabase: Supabase client
            company_id: Company UUID (nullable for LLM companies)
            company_name: Company name
            contacts: List of Contact objects
            tier: Tier these contacts are for
            source_provider: "apollo" or "prospeo"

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
            }

            # Add timestamp based on source
            if source_provider == "apollo":
                insert_data["apollo_fetched_at"] = datetime.now(timezone.utc).isoformat()
            elif source_provider == "prospeo":
                insert_data["prospeo_fetched_at"] = datetime.now(timezone.utc).isoformat()

            # Use appropriate person_id for deduplication
            person_id = contact.apollo_person_id or contact.prospeo_person_id
            if await self._store_contact_to_db(
                supabase, insert_data, company_id, person_id
            ):
                stored += 1

        logger.info(f"CONTACTS_STORED company={company_name} source={source_provider} count={stored}")
        return stored

    async def store_contacts(
        self,
        company_name: str,
        company_id: Optional[str],
        contacts: List[Dict[str, Any]],
        tier: str,
        source_provider: str = "manual",
    ) -> int:
        """
        Store contacts in the cache with FIX #2 deduplication.

        FIX #2: Uses layered deduplication:
        - Primary: apollo_person_id when available
        - Fallback: dedupe_key (name+title hash) when no apollo_person_id

        Args:
            company_name: Company name
            company_id: Company UUID (optional)
            contacts: List of contact dicts to store
            tier: Tier these contacts are relevant for
            source_provider: Source of contacts (manual, apollo, linkedin_fallback)

        Returns:
            Number of contacts stored
        """
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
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
            }

            apollo_id = contact.get("apollo_person_id")
            if await self._store_contact_to_db(
                db_auth_manager.supabase, insert_data, company_id, apollo_id
            ):
                stored += 1

        logger.info(f"CONTACTS_STORED company={company_name} source={source_provider} count={stored}")
        return stored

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
        Create a response with LinkedIn Boolean search fallback.

        FIX #6: Called after waterfall exhausts Apollo and Prospeo.

        Uses LinkedInFallback to generate multiple targeted search URLs
        based on tier and contact types.
        """
        # Get targeted LinkedIn Boolean searches
        searches = self._linkedin.get_searches_for_tier(
            tier=tier,
            company_name=company_name,
            is_startup=is_startup,
            target_role=target_role,
            target_function=target_function,
            user_location=user_location,
            industry=industry,
        )

        # Convert LinkedInSearch objects to dicts for API response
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
