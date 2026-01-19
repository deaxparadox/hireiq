"""
Contact Service - CRUD operations for company_contacts table.

Handles:
- Fetching cached contacts for a company
- Storing new contacts (from Apollo or manual entry)
- Cache expiration (30-day TTL)
- LinkedIn search URL generation as fallback

Phase 1 (MVP): Manual contacts + LinkedIn search fallback
Phase 2: Apollo API integration
"""

import logging
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Literal
from uuid import UUID

from .contact_inference import ContactType, ContactInferenceService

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
    seniority: Optional[str] = None
    current_department: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for API response (excluding None values)."""
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class ContactsResponse:
    """Response structure for get_contacts_for_company."""
    company_name: str
    contacts: List[Contact]
    source: Literal["cache", "fresh"]
    cached_at: Optional[str]
    expires_at: Optional[str]
    linkedin_search_url: Optional[str] = None
    fallback_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for API response."""
        result = {
            "company_name": self.company_name,
            "contacts": [c.to_dict() for c in self.contacts],
            "source": self.source,
        }
        if self.cached_at:
            result["cached_at"] = self.cached_at
        if self.expires_at:
            result["expires_at"] = self.expires_at
        if self.linkedin_search_url:
            result["linkedin_search_url"] = self.linkedin_search_url
        if self.fallback_reason:
            result["fallback_reason"] = self.fallback_reason
        return result


class ContactService:
    """
    Service for managing company contacts.

    Handles caching, retrieval, and LinkedIn search fallbacks.

    Usage:
        from utils.db_auth import db_auth_manager

        service = ContactService()
        response = await service.get_contacts_for_company(
            company_name="OpenAI",
            tier="A",
            company_data={"size": "Large"},
        )
    """

    def __init__(self):
        self._inference = ContactInferenceService()

    async def get_contacts_for_company(
        self,
        company_name: str,
        tier: Literal["A", "B", "C"],
        company_id: Optional[str] = None,
        company_data: Optional[Dict[str, Any]] = None,
        user_target_role: Optional[str] = None,
    ) -> ContactsResponse:
        """
        Get contacts for a company, using cache or generating fallback.

        Flow:
        1. Check cache for non-expired contacts
        2. If found, return cached contacts
        3. If not found, return LinkedIn search URL as fallback

        Args:
            company_name: Name of the company
            tier: Company tier (A, B, C)
            company_id: Optional company UUID (for verified companies)
            company_data: Company data dict (for is_startup check)
            user_target_role: User's target role (for peer matching in Tier B)

        Returns:
            ContactsResponse with contacts or fallback URL
        """
        # Import here to avoid circular imports
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            logger.warning("Database unavailable, returning LinkedIn search fallback")
            return self._create_fallback_response(company_name, tier, "Database unavailable")

        try:
            # Check cache for non-expired contacts
            cached_contacts = await self._get_cached_contacts(
                db_auth_manager.supabase,
                company_name,
                tier,
            )

            if cached_contacts:
                logger.info(
                    f"CONTACTS_CACHE_HIT company={company_name} tier={tier} count={len(cached_contacts)}"
                )
                return ContactsResponse(
                    company_name=company_name,
                    contacts=cached_contacts,
                    source="cache",
                    cached_at=datetime.now(timezone.utc).isoformat(),
                    expires_at=None,  # Would need to fetch from DB
                )

            # No cached contacts - return fallback
            logger.info(
                f"CONTACTS_CACHE_MISS company={company_name} tier={tier}"
            )
            return self._create_fallback_response(
                company_name,
                tier,
                "No cached contacts for this company",
            )

        except Exception as e:
            logger.error(f"Error fetching contacts for {company_name}: {e}")
            return self._create_fallback_response(
                company_name,
                tier,
                f"Error: {str(e)}",
            )

    async def _get_cached_contacts(
        self,
        supabase,
        company_name: str,
        tier: str,
    ) -> List[Contact]:
        """
        Fetch cached contacts from database.

        Only returns non-expired contacts (expires_at > now).

        Args:
            supabase: Supabase client
            company_name: Company name to search for
            tier: Tier to filter by (optional)

        Returns:
            List of Contact objects
        """
        try:
            # Query for non-expired contacts
            # Using case-insensitive match on company_name
            result = supabase.table("company_contacts").select(
                "id, first_name, last_name, linkedin_url, headline, "
                "current_title, current_department, seniority, "
                "contact_type, relevance_reason, expires_at"
            ).ilike(
                "company_name", company_name
            ).gte(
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
                    seniority=row.get("seniority"),
                    current_department=row.get("current_department"),
                ))

            return contacts

        except Exception as e:
            logger.error(f"Error querying cached contacts: {e}")
            return []

    async def store_contacts(
        self,
        company_name: str,
        company_id: Optional[str],
        contacts: List[Dict[str, Any]],
        tier: str,
        source_provider: str = "manual",
    ) -> int:
        """
        Store contacts in the cache.

        Args:
            company_name: Company name
            company_id: Company UUID (optional)
            contacts: List of contact dicts to store
            tier: Tier these contacts are relevant for
            source_provider: Source of contacts (manual, apollo, linkedin_search_link)

        Returns:
            Number of contacts stored
        """
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            logger.warning("Database unavailable, cannot store contacts")
            return 0

        stored = 0
        for contact in contacts:
            try:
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
                    "source_provider": source_provider,
                }

                # Use upsert to handle duplicates
                result = db_auth_manager.supabase.table("company_contacts").upsert(
                    insert_data,
                    on_conflict="company_name,linkedin_url",
                ).execute()

                if result.data:
                    stored += 1

            except Exception as e:
                logger.error(f"Error storing contact {contact.get('first_name', 'unknown')}: {e}")

        logger.info(f"CONTACTS_STORED company={company_name} count={stored}")
        return stored

    def _create_fallback_response(
        self,
        company_name: str,
        tier: str,
        reason: str,
    ) -> ContactsResponse:
        """Create a response with LinkedIn search fallback."""
        return ContactsResponse(
            company_name=company_name,
            contacts=[],
            source="fresh",
            cached_at=None,
            expires_at=None,
            linkedin_search_url=self._inference.get_fallback_search_url(company_name, tier),
            fallback_reason=reason,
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
