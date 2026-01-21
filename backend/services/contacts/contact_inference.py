"""
Contact Inference Service.

Determines which contact types to fetch based on company tier and stage.
Uses deterministic logic - no LLM calls.

Contact Type Mapping:
- Tier A (role match): 2 recruiters + 1 hiring manager
- Tier B (skills match): 1 recruiter + 1 peer
- Tier C startup: 1 founder + 1 external recruiter
- Tier C established: 1 dept head + 1 external recruiter

Fixes Applied:
- FIX #4: Job context (job_id, target_role, target_function) for Tier A precision
- FIX #5: User location for external recruiter locality
"""

import dataclasses
from dataclasses import dataclass
from enum import Enum
from typing import List, Dict, Any, Optional, Literal, TYPE_CHECKING

if TYPE_CHECKING:
    from .job_signals import JobSignals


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
    why_them_template: str = ""  # UX label template (Perplexity feedback)

    # Signal-derived fields (Phase 2: Soft Influence)
    signal_source: Optional[str] = None       # "job_description", "tier_default"
    target_title_override: Optional[str] = None  # From reports_to_role
    target_name: Optional[str] = None         # From hiring_manager_name
    team_filter: Optional[str] = None         # From team_name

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

# Role/function to manager title mapping (domain-agnostic, not tech-biased)
# Used to derive hiring manager titles from job metadata instead of hardcoding
ROLE_TO_MANAGER_TITLES: Dict[str, List[str]] = {
    "engineering": [
        "Engineering Manager",
        "Director of Engineering",
        "VP Engineering",
        "Head of Engineering",
    ],
    "software": [
        "Engineering Manager",
        "Director of Engineering",
        "VP Engineering",
        "Head of Engineering",
    ],
    "data": [
        "Data Manager",
        "Director of Data",
        "Head of Data",
        "VP Data",
    ],
    "product": [
        "Product Manager",
        "Director of Product",
        "Head of Product",
        "VP Product",
    ],
    "design": [
        "Design Manager",
        "Director of Design",
        "Head of Design",
        "VP Design",
    ],
    "marketing": [
        "Marketing Manager",
        "Director of Marketing",
        "Head of Marketing",
        "VP Marketing",
    ],
    "sales": [
        "Sales Manager",
        "Director of Sales",
        "Head of Sales",
        "VP Sales",
    ],
    "operations": [
        "Operations Manager",
        "Director of Operations",
        "Head of Operations",
        "VP Operations",
    ],
    "finance": [
        "Finance Manager",
        "Director of Finance",
        "Head of Finance",
        "VP Finance",
    ],
    "hr": [
        "HR Manager",
        "Director of HR",
        "Head of HR",
        "VP Human Resources",
    ],
    "human resources": [
        "HR Manager",
        "Director of HR",
        "Head of HR",
        "VP Human Resources",
    ],
    "legal": [
        "Legal Manager",
        "Director of Legal",
        "Head of Legal",
        "General Counsel",
    ],
    "customer success": [
        "Customer Success Manager",
        "Director of Customer Success",
        "Head of Customer Success",
        "VP Customer Success",
    ],
    "support": [
        "Support Manager",
        "Director of Support",
        "Head of Support",
        "VP Support",
    ],
}


def is_startup(company: Dict[str, Any]) -> bool:
    """
    Determine if company is a startup (founder-reachable).

    This affects Tier C contact suggestions:
    - Startups: Returns founder/CEO contacts (founders are accessible)
    - Established: Returns dept_head contacts (founders too senior to contact)

    Heuristics (checked in order):
    1. Explicit company_type signals (startup, seed, series_a, series_b)
    2. Funding type signals (seed, series_a, angel, pre_seed)
    3. Employee count < 200
    4. Size field indicates small company

    Args:
        company: Company data dict (may contain company_type, employee_count, size)

    Returns:
        True if company appears to be a startup, False otherwise (conservative default)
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

        This method computes is_startup from company data. If you already have
        the is_startup value pre-computed, use get_contact_types_direct() instead.

        Args:
            tier: Company tier (A, B, or C)
            company: Company data dict (must have employee_count, company_type, etc.)
            user_target_role: User's target role (for peer matching)

        Returns:
            List of ContactTypeSpec with types and counts to fetch

        Mapping:
            Tier A: 2 internal recruiters + 1 hiring manager
            Tier B: 1 internal recruiter + 1 peer
            Tier C (startup): 1 founder + 1 external recruiter
            Tier C (established): 1 dept head + 1 external recruiter
        """
        startup_flag = is_startup(company) if tier == "C" else False
        return self.get_contact_types_direct(tier, startup_flag, user_target_role)

    def get_contact_types_direct(
        self,
        tier: Literal["A", "B", "C"],
        is_startup: bool,
        user_target_role: Optional[str] = None,
    ) -> List[ContactTypeSpec]:
        """
        Determine which contact types to fetch using pre-computed is_startup flag.

        Use this method when the is_startup value has already been computed
        (e.g., from company_data passed through the service layer).

        Args:
            tier: Company tier (A, B, or C)
            is_startup: Pre-computed flag indicating if company is a startup
            user_target_role: User's target role (for peer matching)

        Returns:
            List of ContactTypeSpec with types and counts to fetch
        """
        if tier == "A":
            return self._tier_a_contacts()
        elif tier == "B":
            return self._tier_b_contacts(user_target_role)
        else:  # Tier C
            if is_startup:
                return self._tier_c_startup_contacts()
            else:
                return self._tier_c_established_contacts()

    def get_contact_types_for_job(
        self,
        tier: Literal["A", "B", "C"],
        is_startup: bool,
        user_target_role: Optional[str] = None,
        job_signals: Optional["JobSignals"] = None,
    ) -> List[ContactTypeSpec]:
        """
        Get contact types, optionally augmented by job signals.

        Signal influence rules:
        1. hiring_manager_name -> OVERRIDE (not add) existing HIRING_MANAGER spec
        2. reports_to_role -> Override HIRING_MANAGER title
        3. team_name -> Add team filter to relevant specs

        CRITICAL: Named manager REPLACES generic hiring manager, never adds.

        Args:
            tier: Company tier (A, B, C)
            is_startup: Pre-computed flag indicating if company is a startup
            user_target_role: User's target role (for peer matching)
            job_signals: Optional extracted signals from job description

        Returns:
            List of ContactTypeSpec, optionally augmented with signal data
        """
        # Get base specs from tier
        base_specs = self.get_contact_types_direct(
            tier=tier,
            is_startup=is_startup,
            user_target_role=user_target_role,
        )

        # If no signals or extraction failed, return base specs unchanged
        if not job_signals or job_signals.is_empty:
            return base_specs

        # Augment specs with signals
        augmented_specs = []

        for spec in base_specs:
            # CRITICAL: Override existing hiring manager spec, don't add duplicate
            if spec.contact_type == ContactType.HIRING_MANAGER:
                if job_signals.has_hiring_manager:
                    # Replace with named hiring manager
                    augmented_specs.append(ContactTypeSpec(
                        contact_type=ContactType.HIRING_MANAGER,
                        count=1,
                        search_titles=spec.search_titles,
                        seniority_filter=spec.seniority_filter,
                        why_them_template="Named as hiring manager in job posting",
                        signal_source="job_description",
                        target_name=job_signals.hiring_manager_name,
                    ))
                elif job_signals.has_reporting_signal:
                    # Override title with reports_to_role
                    augmented_specs.append(dataclasses.replace(
                        spec,
                        target_title_override=job_signals.reports_to_role,
                        signal_source="job_description",
                        why_them_template=f"Listed as reporting line ({job_signals.reports_to_role})",
                    ))
                else:
                    # Keep original spec
                    augmented_specs.append(spec)
            else:
                # Apply team filter if present
                augmented = self._augment_spec_with_signals(spec, job_signals)
                augmented_specs.append(augmented)

        return augmented_specs

    def _augment_spec_with_signals(
        self,
        spec: ContactTypeSpec,
        signals: "JobSignals",
    ) -> ContactTypeSpec:
        """Augment a single spec with job signals (team filter only)."""
        if signals.has_team_signal:
            return dataclasses.replace(
                spec,
                team_filter=signals.team_name or signals.function,
                signal_source="job_description" if spec.signal_source is None else spec.signal_source,
            )
        return spec

    def _tier_a_contacts(self) -> List[ContactTypeSpec]:
        """Tier A: Active application - recruiters + hiring manager."""
        return [
            ContactTypeSpec(
                contact_type=ContactType.INTERNAL_RECRUITER,
                count=2,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.INTERNAL_RECRUITER],
                why_them_template="Recruiter for {function} roles",
            ),
            ContactTypeSpec(
                contact_type=ContactType.HIRING_MANAGER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.HIRING_MANAGER],
                seniority_filter="Manager,Director,VP",
                why_them_template="Likely hiring for {target_role} role",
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
                why_them_template="Recruiter at {company}",
            ),
            ContactTypeSpec(
                contact_type=ContactType.PEER,
                count=1,
                search_titles=peer_titles,
                why_them_template="Works as {target_role} at {company}",
            ),
        ]

    def _tier_c_startup_contacts(self) -> List[ContactTypeSpec]:
        """Tier C startup: Founder/C-suite + external recruiter."""
        return [
            ContactTypeSpec(
                contact_type=ContactType.FOUNDER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.FOUNDER],
                why_them_template="Founder/CEO at {company}",
            ),
            ContactTypeSpec(
                contact_type=ContactType.EXTERNAL_RECRUITER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.EXTERNAL_RECRUITER],
                why_them_template="Tech recruiter in {location}",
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
                why_them_template="Leads {function} at {company}",
            ),
            ContactTypeSpec(
                contact_type=ContactType.EXTERNAL_RECRUITER,
                count=1,
                search_titles=CONTACT_SEARCH_PATTERNS[ContactType.EXTERNAL_RECRUITER],
                why_them_template="Tech recruiter in {location}",
            ),
        ]

    def get_apollo_filters(
        self,
        contact_type: ContactType,
        company_name: str,
        company_domain: Optional[str] = None,
        target_role: Optional[str] = None,       # FIX #4
        target_function: Optional[str] = None,   # FIX #4: "Engineering", "Product", "Data"
        user_location: Optional[str] = None,     # FIX #5
        industry: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Convert contact type to Apollo API filters.

        FIX #4: Uses target_role and target_function for hiring manager precision.
        FIX #5: Uses user_location for external recruiter locality.

        Args:
            contact_type: Type of contact to search for
            company_name: Company name
            company_domain: Company domain (more reliable than name)
            target_role: User's target job role
            target_function: Target department (Engineering, Product, etc.)
            user_location: User's location for external recruiter locality
            industry: Industry for external recruiter search

        Returns:
            Dict of Apollo API filter parameters
        """
        # Base filter - prefer domain for accuracy
        base: Dict[str, Any] = {}
        if company_domain:
            base["organization_domain"] = company_domain
        elif company_name:
            base["organization_name"] = company_name

        if contact_type == ContactType.INTERNAL_RECRUITER:
            return {
                **base,
                "person_titles": [
                    "Recruiter", "Talent Acquisition", "TA",
                    "HR Business Partner", "People Operations",
                    "Head of Talent", "Recruiting Manager"
                ],
            }

        elif contact_type == ContactType.HIRING_MANAGER:
            # FIX #4: Use target_role and target_function for precision
            titles = []
            if target_function:
                titles.extend([
                    f"Head of {target_function}",
                    f"Director of {target_function}",
                    f"{target_function} Manager",
                    f"VP {target_function}",
                ])
            if target_role:
                titles.extend([
                    f"{target_role} Manager",
                    f"Senior {target_role}",
                    f"Lead {target_role}",
                ])
            if not titles:
                titles = ["Engineering Manager", "Director", "Team Lead"]
            return {
                **base,
                "person_titles": titles,
                "person_seniorities": ["manager", "director", "vp"],
            }

        elif contact_type == ContactType.PEER:
            titles = [target_role] if target_role else ["Engineer", "Developer"]
            return {
                **base,
                "person_titles": titles,
                "person_seniorities": ["entry", "senior"],
            }

        elif contact_type == ContactType.FOUNDER:
            return {
                **base,
                "person_titles": ["CEO", "CTO", "Founder", "Co-Founder", "Chief"],
                "person_seniorities": ["c_suite", "founder", "owner"],
            }

        elif contact_type == ContactType.DEPT_HEAD:
            titles = []
            if target_function:
                titles = [f"Head of {target_function}", f"VP {target_function}"]
            else:
                titles = ["Head of", "VP", "Director"]
            return {
                **base,
                "person_titles": titles,
                "person_seniorities": ["vp", "director", "c_suite"],
            }

        elif contact_type == ContactType.EXTERNAL_RECRUITER:
            # FIX #5: Add user_location for locality
            filters: Dict[str, Any] = {
                "person_titles": [
                    "Recruiter", "Executive Search", "Headhunter",
                    "Talent Partner", "Staffing"
                ],
                "keywords": industry or "technology",
            }
            if user_location:
                filters["person_locations"] = [user_location]
            return filters

        return base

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

    def get_default_hiring_manager_titles(
        self,
        *,
        job_function: Optional[str] = None,
        role_domain: Optional[str] = None,
    ) -> List[str]:
        """
        Derive hiring manager titles from job metadata.

        Uses job function and role domain to determine appropriate manager titles.
        This is metadata-driven, not hardcoded to any specific domain (e.g., not
        engineering-biased).

        Args:
            job_function: Explicit function from job/company (e.g., "Engineering", "Sales")
            role_domain: Role domain from job signals (e.g., "data", "product", "Platform Engineering")

        Returns:
            List of hiring manager titles appropriate for the role domain
        """
        # Helper: find matching key in ROLE_TO_MANAGER_TITLES (exact or substring)
        def find_matching_key(value: str) -> Optional[str]:
            value_lower = value.lower()
            # Exact match first
            if value_lower in ROLE_TO_MANAGER_TITLES:
                return value_lower
            # Substring match (e.g., "Platform Engineering" matches "engineering")
            for key in ROLE_TO_MANAGER_TITLES:
                if key in value_lower:
                    return key
            return None

        # Prefer explicit function (from job / company card)
        if job_function:
            key = find_matching_key(job_function)
            if key:
                return ROLE_TO_MANAGER_TITLES[key]

        # Fallback to role domain (platform, data, team name, etc.)
        if role_domain:
            key = find_matching_key(role_domain)
            if key:
                return ROLE_TO_MANAGER_TITLES[key]

        # Absolute last-resort fallback (generic, non-tech-biased)
        return [
            "Manager",
            "Director",
            "Head",
            "VP",
        ]
