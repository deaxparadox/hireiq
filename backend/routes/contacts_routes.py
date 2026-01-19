"""
Contacts routes - Company contact suggestions for Connect & Engage.

Provides cached, intent-aware contact suggestions for saved companies.
Contacts are fetched on-demand based on company tier and stage.

Endpoints:
- GET /api/companies/{company_name}/contacts - Get contacts for a company
- POST /api/contacts/seed - Seed test contacts (dev only)
"""

import logging
from typing import Any, Dict, List, Optional, Literal

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel, Field

from config.settings import settings
from middleware.auth import get_current_user
from services.contacts import ContactService, get_contact_service

logger = logging.getLogger(__name__)

# Initialize router
router = APIRouter(tags=["contacts"])


# ============================================
# REQUEST/RESPONSE MODELS
# ============================================

class ContactResponse(BaseModel):
    """Single contact in API response."""
    id: str
    full_name: str
    current_title: Optional[str] = None
    headline: Optional[str] = None
    linkedin_url: Optional[str] = None
    contact_type: str
    contact_type_label: str = Field(..., description="Human-readable contact type")
    relevance_reason: Optional[str] = None


class ContactsListResponse(BaseModel):
    """Response for GET /contacts endpoint."""
    company_name: str
    contacts: List[ContactResponse]
    source: Literal["cache", "fresh"]
    cached_at: Optional[str] = None
    expires_at: Optional[str] = None
    linkedin_search_url: Optional[str] = None
    fallback_reason: Optional[str] = None


class SeedContactRequest(BaseModel):
    """Request to seed test contacts."""
    company_name: str
    company_id: Optional[str] = None
    tier: Literal["A", "B", "C"]
    contacts: List[Dict[str, Any]]


# ============================================
# ENDPOINTS
# ============================================

@router.get("/api/companies/{company_name}/contacts", response_model=ContactsListResponse)
async def get_company_contacts(
    company_name: str,
    request: Request,
    tier: Literal["A", "B", "C"] = Query(..., description="Company tier"),
    company_id: Optional[str] = Query(None, description="Company UUID if verified"),
    job_id: Optional[str] = Query(None, description="Related job ID"),
):
    """
    Get contact suggestions for a company.

    Returns cached contacts if available, otherwise returns LinkedIn search fallback.

    Contact types returned depend on tier:
    - Tier A: 2 recruiters + 1 hiring manager
    - Tier B: 1 recruiter + 1 peer
    - Tier C (startup): 1 founder + 1 external recruiter
    - Tier C (established): 1 dept head + 1 external recruiter

    Args:
        company_name: Name of the company
        tier: Company tier (A, B, C)
        company_id: Optional company UUID for verified companies
        job_id: Optional job ID for job-specific contacts

    Returns:
        ContactsListResponse with contacts or fallback URL
    """
    try:
        logger.info(
            f"CONTACTS_REQUEST company={company_name} tier={tier} job_id={job_id}"
        )

        # Get contact service
        service = get_contact_service()

        # Fetch contacts
        response = await service.get_contacts_for_company(
            company_name=company_name,
            tier=tier,
            company_id=company_id,
        )

        # Convert to API response format
        contacts_response = []
        for contact in response.contacts:
            contacts_response.append(ContactResponse(
                id=contact.id,
                full_name=contact.full_name,
                current_title=contact.current_title,
                headline=contact.headline,
                linkedin_url=contact.linkedin_url,
                contact_type=contact.contact_type,
                contact_type_label=service.get_contact_type_label(contact.contact_type),
                relevance_reason=contact.relevance_reason,
            ))

        return ContactsListResponse(
            company_name=response.company_name,
            contacts=contacts_response,
            source=response.source,
            cached_at=response.cached_at,
            expires_at=response.expires_at,
            linkedin_search_url=response.linkedin_search_url,
            fallback_reason=response.fallback_reason,
        )

    except Exception as e:
        logger.error(f"Error fetching contacts for {company_name}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch contacts: {str(e)}",
        )


@router.post("/api/contacts/seed")
async def seed_contacts(
    seed_request: SeedContactRequest,
    request: Request,
):
    """
    Seed test contacts for a company (development only).

    This endpoint allows seeding contacts manually for testing purposes.
    In production, contacts would come from Apollo API.

    Args:
        seed_request: Company info and contacts to seed

    Returns:
        Count of contacts stored
    """
    # Only allow in debug mode
    if not settings.debug:
        raise HTTPException(
            status_code=403,
            detail="Contact seeding is only available in debug mode",
        )

    try:
        service = get_contact_service()

        stored = await service.store_contacts(
            company_name=seed_request.company_name,
            company_id=seed_request.company_id,
            contacts=seed_request.contacts,
            tier=seed_request.tier,
            source_provider="manual",
        )

        return {
            "success": True,
            "company_name": seed_request.company_name,
            "contacts_stored": stored,
        }

    except Exception as e:
        logger.error(f"Error seeding contacts: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to seed contacts: {str(e)}",
        )


@router.get("/api/contacts/linkedin-search")
async def get_linkedin_search_url(
    company_name: str = Query(..., description="Company name"),
    tier: Literal["A", "B", "C"] = Query(..., description="Company tier"),
    contact_type: Optional[str] = Query(None, description="Specific contact type"),
):
    """
    Generate LinkedIn search URL for a company.

    Used as fallback when no cached contacts are available.

    Args:
        company_name: Company name
        tier: Company tier
        contact_type: Optional specific contact type

    Returns:
        LinkedIn search URL
    """
    from services.contacts import ContactInferenceService, ContactType

    inference = ContactInferenceService()

    if contact_type:
        try:
            ct = ContactType(contact_type)
            url = inference.get_linkedin_search_url(company_name, ct)
        except ValueError:
            url = inference.get_fallback_search_url(company_name, tier)
    else:
        url = inference.get_fallback_search_url(company_name, tier)

    return {
        "company_name": company_name,
        "linkedin_search_url": url,
    }
