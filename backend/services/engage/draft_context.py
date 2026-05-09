"""
Pure data builder for email draft context.

This module contains dataclasses for building deterministic context objects.
No LLM calls, no I/O - just structured data transformation.
"""

from dataclasses import dataclass, field
from typing import Optional, List


@dataclass(frozen=True)
class ContactContext:
    """Context about the contact being emailed. Immutable."""
    name: str
    contact_type: str
    title: Optional[str] = None
    email: Optional[str] = None
    linkedin_url: Optional[str] = None

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("Contact name is required and cannot be empty")
        if not self.contact_type:
            raise ValueError("Contact type is required")


@dataclass(frozen=True)
class JobContext:
    """Context about a specific job (for Tier A/B). Immutable."""
    job_id: str
    job_title: str
    description: Optional[str] = None
    role_domain: Optional[str] = None  # Engineering, Product, Data
    team_name: Optional[str] = None
    reports_to: Optional[str] = None

    def __post_init__(self):
        if not self.job_id:
            raise ValueError("Job ID is required")
        if not self.job_title or not self.job_title.strip():
            raise ValueError("Job title is required and cannot be empty")


@dataclass(frozen=True)
class CompanyContext:
    """Context about the target company. Immutable."""
    name: str
    company_id: Optional[str] = None
    domain: Optional[str] = None
    industry: Optional[str] = None
    location: Optional[str] = None
    signals: tuple = field(default_factory=tuple)  # Immutable sequence

    def __post_init__(self):
        if not self.name or not self.name.strip():
            raise ValueError("Company name is required and cannot be empty")


@dataclass(frozen=True)
class UserContext:
    """Context about the user sending the email. Immutable.

    Audit fix #4: persona pitch + matched_skills added so the LLM has
    real personalization material instead of generating generic prose.
    The base prompt previously got only name / current_role / target_role
    / top 6 skills / 3 achievements; now it also gets the user's
    recruiter-style pitch (from voice onboarding) and the subset of
    skills that overlap with the specific job (when known).
    """
    name: Optional[str] = None
    current_role: Optional[str] = None
    target_role: Optional[str] = None
    skills: tuple = field(default_factory=tuple)  # Immutable sequence
    quantified_achievements: tuple = field(default_factory=tuple)  # Immutable sequence
    # Audit fix #4 — persona-derived elevator pitch from voice onboarding.
    # Empty string when the user hasn't done voice or the persona pipeline
    # hasn't run yet; the prompt template handles either case.
    recruiter_pitch: Optional[str] = None
    # Audit fix #4 — skills that intersect with the specific job's
    # extracted_skills. Lets the email reference "your Python + Kubernetes
    # role" instead of dumping the user's whole skill list. Empty tuple
    # when no job context or no overlap was found.
    matched_skills: tuple = field(default_factory=tuple)


@dataclass(frozen=True)
class DraftContext:
    """
    Deterministic context object for email generation. Immutable.

    Built from input data without any LLM calls.
    Contains all information needed to generate an email draft.
    """
    tier: str  # A, B, C
    contact: ContactContext
    company: CompanyContext
    user: UserContext
    anchor_detail: str  # The ONE specific thing to mention
    tone: str  # "direct" or "warm"
    job: Optional[JobContext] = None  # None for Tier C

    def __post_init__(self):
        if self.tier not in ("A", "B", "C"):
            raise ValueError(f"Invalid tier: {self.tier}. Must be A, B, or C")
        if self.tone not in ("direct", "warm"):
            raise ValueError(f"Invalid tone: {self.tone}. Must be 'direct' or 'warm'")

    @classmethod
    def build(
        cls,
        tier: str,
        contact: ContactContext,
        company: CompanyContext,
        user: UserContext,
        job: Optional[JobContext] = None,
        tone: str = "warm",
    ) -> "DraftContext":
        """
        Build context with computed anchor detail.

        The anchor detail is the single most relevant thing to mention:
        - Tier A/B with job: Specific job or team name
        - Tier C or no job: Company signal or industry context

        Args:
            tier: Company tier (A, B, or C)
            contact: Contact information
            company: Company information
            user: User information
            job: Optional job context (for Tier A/B)
            tone: Email tone ("direct" or "warm")

        Returns:
            Immutable DraftContext instance

        Raises:
            ValueError: If tier or tone is invalid
        """
        # Validate tier early
        if tier not in ("A", "B", "C"):
            raise ValueError(f"Invalid tier: {tier}. Must be A, B, or C")

        # Pick ONE anchor detail based on tier and job availability
        anchor_detail = cls._compute_anchor_detail(tier, job, company, user)

        return cls(
            tier=tier,
            contact=contact,
            company=company,
            job=job,
            user=user,
            anchor_detail=anchor_detail,
            tone=tone,
        )

    @staticmethod
    def _compute_anchor_detail(
        tier: str,
        job: Optional[JobContext],
        company: CompanyContext,
        user: Optional["UserContext"] = None,
    ) -> str:
        """Compute the single anchor detail for the email."""
        if tier in ("A", "B") and job:
            if job.team_name:
                return f"the {job.job_title} role on the {job.team_name} team"
            return f"the {job.job_title} role"

        # Tier C or no job: try to match signal to user's target role / skills
        if company.signals:
            if user and (user.target_role or user.skills):
                profile_terms: set = set()
                if user.target_role:
                    profile_terms.update(user.target_role.lower().split())
                if user.skills:
                    for skill in list(user.skills)[:10]:
                        profile_terms.update(str(skill).lower().split())

                for signal in company.signals:
                    if any(term in signal.lower() for term in profile_terms if len(term) > 3):
                        return signal

            return company.signals[0]

        if company.industry:
            return f"your work in {company.industry}"
        return f"what you're building at {company.name}"

    def get_used_signals(self) -> List[str]:
        """
        Return signals used for UI personalization chips.

        Shows the user why this email is personalized.
        """
        signals: List[str] = []

        if self.job:
            signals.append(f"Role match: {self.job.job_title}")
            if self.job.reports_to:
                signals.append(f"Reports to: {self.job.reports_to}")

        # Contact type signals - maps to frontend ContactCard contact_type values
        contact_type_signals = {
            "hiring_manager": "Hiring manager for role",
            "internal_recruiter": "Internal recruiter at company",
            "external_recruiter": "External recruiter",
            "recruiter": "Recruiter",  # Fallback for generic recruiter
            "founder": "Startup founder/co-founder",
            "dept_head": "Department head",
            "peer": "Potential future colleague",
        }
        if self.contact.contact_type in contact_type_signals:
            signals.append(contact_type_signals[self.contact.contact_type])

        # Add company signals (up to 2)
        signals.extend(self.company.signals[:2])

        return signals

    def get_contact_first_name(self) -> str:
        """Extract first name from contact for email salutation."""
        # ContactContext validates name is not empty in __post_init__
        parts = self.contact.name.strip().split()
        return parts[0] if parts else "there"
