"""
LinkedIn Boolean Search Fallback.

Generates LinkedIn search URLs with proper Boolean operators when Apollo
returns no results or is unavailable.

LinkedIn Search Syntax:
- AND: Both terms must match
- OR: Either term matches
- "quotes": Exact phrase match
- (parentheses): Group terms together
"""

import logging
from typing import Optional, List
from urllib.parse import quote
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class LinkedInSearch:
    """LinkedIn search configuration for a contact type."""
    contact_type: str
    label: str
    query: str
    url: str


class LinkedInFallback:
    """
    Generates LinkedIn Boolean search URLs for contact discovery.

    Used as fallback when Apollo returns no results.

    Usage:
        fallback = LinkedInFallback()
        searches = fallback.get_searches_for_tier(
            tier="A",
            company_name="OpenAI",
            target_role="Software Engineer",
            user_location="San Francisco",
        )
    """

    BASE_URL = "https://www.linkedin.com/search/results/people/"

    def build_search_url(self, query: str) -> str:
        """
        Convert Boolean query to LinkedIn search URL.

        Args:
            query: Boolean search query

        Returns:
            LinkedIn search URL
        """
        encoded = quote(query)
        return f"{self.BASE_URL}?keywords={encoded}&origin=GLOBAL_SEARCH_HEADER"

    def build_query(
        self,
        contact_type: str,
        company_name: str,
        target_role: Optional[str] = None,
        target_function: Optional[str] = None,
        user_location: Optional[str] = None,
        industry: Optional[str] = None,
    ) -> str:
        """
        Build LinkedIn Boolean search query based on contact type.

        Args:
            contact_type: Type of contact (internal_recruiter, hiring_manager, etc.)
            company_name: Company name
            target_role: User's target job role
            target_function: Target department (Engineering, Product, etc.)
            user_location: User's location for external recruiter locality
            industry: Industry for external recruiter search

        Returns:
            Boolean search query string
        """
        if contact_type == "internal_recruiter":
            return f'("Recruiter" OR "Talent Acquisition" OR "TA" OR "HR" OR "People Operations") AND "{company_name}"'

        elif contact_type == "hiring_manager":
            # FIX #4: Use target_role and target_function for precision
            role_parts = []
            if target_function:
                role_parts.append(f'"{target_function} Manager"')
                role_parts.append(f'"Director of {target_function}"')
                role_parts.append(f'"Head of {target_function}"')
            if target_role:
                role_parts.append(f'"{target_role} Manager"')
                role_parts.append(f'"Lead {target_role}"')

            if role_parts:
                role_query = " OR ".join(role_parts)
                return f'({role_query}) AND "{company_name}"'
            else:
                return f'("Engineering Manager" OR "Director" OR "Team Lead" OR "Manager") AND "{company_name}"'

        elif contact_type == "peer":
            if target_role:
                return f'("{target_role}" OR "Senior {target_role}" OR "{target_role} II") AND "{company_name}"'
            return f'("Engineer" OR "Developer") AND "{company_name}"'

        elif contact_type == "founder":
            return f'("CEO" OR "CTO" OR "Founder" OR "Co-Founder" OR "Chief") AND "{company_name}"'

        elif contact_type == "dept_head":
            if target_function:
                return f'("Head of {target_function}" OR "VP {target_function}" OR "Director of {target_function}") AND "{company_name}"'
            return f'("Head of" OR "VP" OR "Director" OR "SVP") AND "{company_name}"'

        elif contact_type == "external_recruiter":
            # FIX #5: Add user_location for locality
            base = '("Recruiter" OR "Headhunter" OR "Executive Search" OR "Talent Partner")'
            industry_term = f'"{industry}"' if industry else '"technology"'

            if user_location:
                return f'{base} AND {industry_term} AND "{user_location}"'
            return f'{base} AND {industry_term}'

        # Default fallback
        return f'"{company_name}"'

    def get_search_for_type(
        self,
        contact_type: str,
        company_name: str,
        target_role: Optional[str] = None,
        target_function: Optional[str] = None,
        user_location: Optional[str] = None,
        industry: Optional[str] = None,
    ) -> LinkedInSearch:
        """
        Get a single LinkedIn search for a contact type.

        Args:
            contact_type: Type of contact
            company_name: Company name
            target_role: User's target role
            target_function: Target department
            user_location: User's location
            industry: Industry for external recruiter

        Returns:
            LinkedInSearch with query and URL
        """
        labels = {
            "internal_recruiter": "Find Recruiters",
            "hiring_manager": "Find Hiring Managers",
            "peer": "Find Team Members",
            "dept_head": "Find Department Heads",
            "founder": "Find Founders",
            "external_recruiter": "Find Local Tech Recruiters" if user_location else "Find External Recruiters",
        }

        query = self.build_query(
            contact_type=contact_type,
            company_name=company_name,
            target_role=target_role,
            target_function=target_function,
            user_location=user_location,
            industry=industry,
        )

        return LinkedInSearch(
            contact_type=contact_type,
            label=labels.get(contact_type, "Find Contacts"),
            query=query,
            url=self.build_search_url(query),
        )

    def get_searches_for_tier(
        self,
        tier: str,
        company_name: str,
        is_startup: bool = False,
        target_role: Optional[str] = None,
        target_function: Optional[str] = None,
        user_location: Optional[str] = None,
        industry: Optional[str] = None,
    ) -> List[LinkedInSearch]:
        """
        Get all LinkedIn searches for a tier.

        Args:
            tier: Company tier (A, B, C)
            company_name: Company name
            is_startup: Whether company is a startup (for Tier C)
            target_role: User's target role
            target_function: Target department
            user_location: User's location
            industry: Industry

        Returns:
            List of LinkedInSearch objects
        """
        # Determine contact types based on tier
        if tier == "A":
            contact_types = ["internal_recruiter", "hiring_manager"]
        elif tier == "B":
            contact_types = ["internal_recruiter", "peer"]
        else:  # Tier C
            if is_startup:
                contact_types = ["founder", "external_recruiter"]
            else:
                contact_types = ["dept_head", "external_recruiter"]

        searches = []
        for contact_type in contact_types:
            search = self.get_search_for_type(
                contact_type=contact_type,
                company_name=company_name,
                target_role=target_role,
                target_function=target_function,
                user_location=user_location,
                industry=industry,
            )
            searches.append(search)

        return searches


# Singleton instance
_linkedin_fallback: Optional[LinkedInFallback] = None


def get_linkedin_fallback() -> LinkedInFallback:
    """Get or create LinkedInFallback singleton."""
    global _linkedin_fallback
    if _linkedin_fallback is None:
        _linkedin_fallback = LinkedInFallback()
    return _linkedin_fallback
