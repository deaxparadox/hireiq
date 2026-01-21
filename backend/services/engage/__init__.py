"""
Email drafting service for Connect & Engage.

This module provides personalized email draft generation for outreach to contacts.
Emails are crafted based on company tier, contact type, and job context.

Architecture:
- DraftContext: Pure data class for deterministic context building
- PromptTemplates: Prompt strings with no logic
- EmailDraftService: Orchestration layer (context -> LLM -> response)

Public API:
- EmailDraftService: Main service for generating email drafts
- DraftContext: Context object for draft generation
- ContactContext, CompanyContext, JobContext, UserContext: Input types

Usage:
    from services.engage import EmailDraftService

    service = EmailDraftService()
    result = await service.generate_draft(
        tier="A",
        contact={"name": "Sarah Chen", "title": "Engineering Manager", "contact_type": "hiring_manager"},
        company={"name": "Stripe", "industry": "Fintech"},
        job={"job_id": "123", "job_title": "Senior Backend Engineer"},
        user={"name": "John Doe", "current_role": "Software Engineer"},
        tone="warm"
    )
"""

from .draft_context import (
    ContactContext,
    CompanyContext,
    JobContext,
    UserContext,
    DraftContext,
)

from .email_draft_service import EmailDraftService

__all__ = [
    "ContactContext",
    "CompanyContext",
    "JobContext",
    "UserContext",
    "DraftContext",
    "EmailDraftService",
]
