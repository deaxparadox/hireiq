"""
Contact Inference Service.

Determines which contact types to fetch based on company tier and stage.
Uses deterministic logic - no LLM calls.

Contact Type Mapping:
- Tier A (role match): 2 recruiters + 1 hiring manager
- Tier B (skills match): 1 recruiter + 1 peer
- Tier C startup: 1 founder + 1 external recruiter
- Tier C established: 1 dept head + 1 external recruiter
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Any, Optional, Literal


class ContactType(str, Enum):
    """Types of contacts that can be suggested."""
    INTERNAL_RECRUITER = "internal_recruiter"
    HIRING_MANAGER = "hiring_manager"
    PEER = "peer"
    DEPT_HEAD = "dept_head"
    FOUNDER = "founder"
    EXTERNAL_RECRUITER = "external_recruiter"


@dataclass(frozen=True)
class ContactTypeSpec:
    """Specification for a contact type to fetch."""
    contact_type: ContactType
    count: int
    search_titles: tuple[str, ...]  # Titles to search for in Apollo/LinkedIn
    seniority_filter: Optional[str] = None  # Optional seniority constraint

    def __post_init__(self):
        if self.count < 1:
            raise ValueError("count must be at least 1")


# Search title patterns for each contact type
CONTACT_SEARCH_PATTERNS: Dict[ContactType, tuple[str, ...]] = {
    ContactType.INTERNAL_RECRUITER: (
        "Recruiter",
        "Talent Acquisition",
        "Technical Recruiter",
        "Engineering Recruiter",
        "Recruiting",
        "TA Partner",
        "Talent Partner",
    ),
    ContactType.HIRING_MANAGER: (
        "Engineering Manager",
        "Manager",
        "Director",
        "Head of",
        "Team Lead",
        "Principal",
    ),
    ContactType.PEER: (
        # Will be filled dynamically based on user's target_role
    ),
    ContactType.DEPT_HEAD: (
        "Head of",
        "Director",
        "VP",
        "Vice President",
        "Senior Director",
    ),
    ContactType.FOUNDER: (
        "Founder",
        "Co-Founder",
        "CEO",
        "CTO",
        "Chief Executive",
        "Chief Technology",
    ),
    ContactType.EXTERNAL_RECRUITER: (
        "Recruiter",
        "Technical Recruiter",
        "Senior Recruiter",
        "Executive Recruiter",
        "Agency Recruiter",
    ),
}


def is_startup(company: Dict[str, Any]) -> bool:
    """
    Determine if company is a startup (founder-reachable).

    Heuristics:
    1. Explicit company_type signals (startup, seed, series_a, series_b)
    2. Employee count < 200
    3. Size field indicates small company

    Args:
        company: Company data dict

    Returns:
        True if company appears to be a startup
    """
    # Check explicit company type
    company_type = (company.get("company_type") or "").lower()
    if company_type in ("startup", "seed", "series_a", "series_b", "early_stage"):
        return True

    # Check funding type if available
    funding_type = (company.get("funding_type") or "").lower()
    if funding_type in ("seed", "series_a", "series_b", "angel", "pre_seed"):
        return True

    # Check employee count
    employee_count = company.get("employee_count") or company.get("size")

    if isinstance(employee_count, int):
        return employee_count < 200

    if isinstance(employee_count, str):
        employee_str = employee_count.lower()
        # Handle common size strings
        if any(x in employee_str for x in ["1-", "11-", "51-", "small", "1 -", "11 -", "51 -"]):
            return True
        # Try to parse numeric values
        try:
            # Handle ranges like "50-200"
            if "-" in employee_str:
                parts = employee_str.replace(",", "").split("-")
                max_count = int(parts[-1].strip().split()[0])  # Handle "200 employees"
                return max_count < 200
            # Handle plain numbers
            num = int(employee_str.replace(",", "").split()[0])
            return num < 200
        except (ValueError, IndexError):
            pass

    # Check size field
    size = (company.get("size") or "").lower()
    if size in ("small", "micro", "startup", "tiny"):
        return True

    # Default: assume not a startup (conservative)
    return False


class ContactInferenceService:
    """
    Determines which contact types to fetch based on company tier and stage.

    This is pure business logic with no IO - it just applies the mapping rules.

    Usage:
        inference = ContactInferenceService()
        specs = inference.get_contact_types(tier="A", company={"size": "Large"})
        # Returns [ContactTypeSpec(internal_recruiter, 2), ContactTypeSpec(hiring_manager, 1)]
    """

    def get_contact_types(
        self,
        tier: Literal["A", "B", "C"],
        company: Dict[str, Any],
        user_target_role: Optional[str] = None,
    ) -> List[ContactTypeSpec]:
        """
        Determine which contact types to fetch based on tier + company stage.

        Args:
            tier: Company tier (A, B, or C)
            company: Company data dict
            user_target_role: User's target role (for peer matching)

        Returns:
            List of ContactTypeSpec with types and counts to fetch

        Mapping:
            Tier A: 2 internal recruiters + 1 hiring manager
            Tier B: 1 internal recruiter + 1 peer
            Tier C (startup): 1 founder + 1 external recruiter
            Tier C (established): 1 dept head + 1 external recruiter
        """
        if tier == "A":
            return self._tier_a_contacts()
        elif tier == "B":
            return self._tier_b_contacts(user_target_role)
        else:  # Tier C
            if is_startup(company):
                return self._tier_c_startup_contacts()
            else:
                return self._tier_c_established_contacts()

    def _tier_a_contacts(self) -> List[ContactTypeSpec]:
        """Tier A: Active application - recruiters + hiring manager."""
        return [
            ContactTypeSpec(
                contact_type=ContactType.INTERNAL_RECRUITER,
                count=2,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.INTERNAL_RECRUITER],
            ),
            ContactTypeSpec(
                contact_type=ContactType.HIRING_MANAGER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.HIRING_MANAGER],
                seniority_filter="Manager,Director,VP",
            ),
        ]

    def _tier_b_contacts(self, user_target_role: Optional[str] = None) -> List[ContactTypeSpec]:
        """Tier B: Speculative application - recruiter + peer."""
        peer_titles = (user_target_role,) if user_target_role else ("Engineer", "Developer")

        return [
            ContactTypeSpec(
                contact_type=ContactType.INTERNAL_RECRUITER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.INTERNAL_RECRUITER],
            ),
            ContactTypeSpec(
                contact_type=ContactType.PEER,
                count=1,
                search_titles=peer_titles,
            ),
        ]

    def _tier_c_startup_contacts(self) -> List[ContactTypeSpec]:
        """Tier C startup: Founder/C-suite + external recruiter."""
        return [
            ContactTypeSpec(
                contact_type=ContactType.FOUNDER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.FOUNDER],
            ),
            ContactTypeSpec(
                contact_type=ContactType.EXTERNAL_RECRUITER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.EXTERNAL_RECRUITER],
            ),
        ]

    def _tier_c_established_contacts(self) -> List[ContactTypeSpec]:
        """Tier C established: Dept head + external recruiter."""
        return [
            ContactTypeSpec(
                contact_type=ContactType.DEPT_HEAD,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.DEPT_HEAD],
                seniority_filter="Director,VP,Head",
            ),
            ContactTypeSpec(
                contact_type=ContactType.EXTERNAL_RECRUITER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.EXTERNAL_RECRUITER],
            ),
        ]

    def get_linkedin_search_url(
        self,
        company_name: str,
        contact_type: ContactType,
    ) -> str:
        """
        Generate LinkedIn search URL for a contact type at a company.

        Used as fallback when no cached contacts are available.

        Args:
            company_name: Name of the company
            contact_type: Type of contact to search for

        Returns:
            LinkedIn search URL
        """
        import urllib.parse

        # Get search keywords based on contact type
        keywords = []
        if contact_type == ContactType.INTERNAL_RECRUITER:
            keywords = ["recruiter", company_name]
        elif contact_type == ContactType.HIRING_MANAGER:
            keywords = ["engineering manager", company_name]
        elif contact_type == ContactType.PEER:
            keywords = ["engineer", company_name]
        elif contact_type == ContactType.DEPT_HEAD:
            keywords = ["director", company_name]
        elif contact_type == ContactType.FOUNDER:
            keywords = ["founder", company_name]
        elif contact_type == ContactType.EXTERNAL_RECRUITER:
            keywords = ["recruiter", "tech"]  # No company filter for external

        query = " ".join(keywords)
        encoded_query = urllib.parse.quote(query)

        return f"https://www.linkedin.com/search/results/people/?keywords={encoded_query}&origin=GLOBAL_SEARCH_HEADER"

    def get_fallback_search_url(self, company_name: str, tier: str) -> str:
        """
        Generate a generic LinkedIn search URL based on tier.

        Args:
            company_name: Name of the company
            tier: Company tier (A, B, C)

        Returns:
            LinkedIn search URL with appropriate keywords
        """
        import urllib.parse

        if tier == "C":
            # For Tier C, search for founders
            query = f"founder {company_name}"
        else:
            # For Tier A/B, search for recruiters
            query = f"recruiter {company_name}"

        encoded_query = urllib.parse.quote(query)
        return f"https://www.linkedin.com/search/results/people/?keywords={encoded_query}&origin=GLOBAL_SEARCH_HEADER"
