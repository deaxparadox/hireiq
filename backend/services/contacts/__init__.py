"""
Contact suggestion service for Connect & Engage.

This module provides cached, intent-aware contact suggestions for saved companies.
Contacts are fetched on-demand based on company tier and stage.

Public API:
- ContactInferenceService: Determines which contacts to fetch based on tier + stage
- ContactService: CRUD operations for company_contacts table

Models:
- Contact: Contact data structure
- ContactType: Enum for contact types
- ContactTypeSpec: Specification for contact fetching

Usage:
    from services.contacts import ContactService, ContactInferenceService

    inference = ContactInferenceService()
    contact_types = inference.get_contact_types(tier="A", company=company_data)

    service = ContactService(supabase_client)
    contacts = await service.get_contacts_for_company(company_name, tier)
"""

from .contact_inference import (
    ContactInferenceService,
    ContactType,
    ContactTypeSpec,
    is_startup,
)
from .contact_service import (
    ContactService,
    Contact,
    get_contact_service,
)

__all__ = [
    # Inference
    "ContactInferenceService",
    "ContactType",
    "ContactTypeSpec",
    "is_startup",
    # Service
    "ContactService",
    "Contact",
    "get_contact_service",
]
