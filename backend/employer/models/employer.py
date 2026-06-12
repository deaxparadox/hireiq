from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field


class InterviewRound(BaseModel):
    id: Optional[str] = None
    role_id: str
    candidate_hash: str
    round_number: int = 1
    round_type: str = "phone_screen"
    interviewer_id: Optional[str] = None
    status: str = "assigned"
    flagged_gaps: List[str] = Field(default_factory=list)


class EmployerOrg(BaseModel):
    id: str
    name: str
    industry: str
    company_size: str
    website: Optional[str] = None
    logo_url: Optional[str] = None
    domain: Optional[str] = None
    location: Optional[str] = None
    contact_email: Optional[str] = None
    verification_status: str = "pending_review"
    require_role_approval: bool = False
    default_approver_id: Optional[str] = None
    verified_domain: Optional[str] = None
    enriched_company: Optional[Dict[str, Any]] = None


class EmployerTeamMember(BaseModel):
    id: str
    org_id: str
    user_id: str
    role: Literal['owner', 'admin', 'member']
    invited_by: Optional[str] = None
    email: Optional[str] = None
    name: Optional[str] = None
    preferred_channel: str = "web"


class EnrichedJD(BaseModel):
    title: str
    seniority_level: str
    employment_type: str
    location: str
    remote_policy: str
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    required_experience_years: int = 0
    required_industries: List[str] = Field(default_factory=list)
    salary_range: Optional[Dict[str, Any]] = None
    key_responsibilities: List[str] = Field(default_factory=list)
    dealbreakers: List[str] = Field(default_factory=list)
    culture_signals: List[str] = Field(default_factory=list)
    team_context: Optional[str] = None
    first_90_days: Optional[str] = None
    what_great_looks_like: Optional[str] = None
    intake_branch: str = "COLD_START"
    confidence: float = 0.0
    # v9: multi-stakeholder inputs (empty in MVP)
    stakeholder_inputs: List[Dict[str, Any]] = Field(default_factory=list)
    alignment_flags: List[Dict[str, Any]] = Field(default_factory=list)


class EmployerRole(BaseModel):
    id: str
    org_id: str
    created_by: str
    title: str
    status: Literal['draft', 'pending_review', 'active', 'paused', 'filled', 'closed']
    role_type: str = "hire"
    raw_jd: Optional[str] = None
    intake_branch: Optional[str] = None
    enriched_jd: Optional[EnrichedJD] = None
    source_role_id: Optional[str] = None
    # v9: multi-stakeholder fields (safe defaults for MVP)
    stakeholders: List[Dict[str, Any]] = Field(
        default_factory=lambda: [{"role": "OWNER"}]
    )
    alignment_status: str = "unreviewed"
    approval_status: str = "not_required"
    hiring_brief: Optional[Dict[str, Any]] = None


class HiringBriefRequest(BaseModel):
    hiring_reason: Optional[str] = None        # new_headcount | backfill | contractor_conversion | team_expansion
    employment_type: Optional[str] = None      # permanent | contract | contract_to_hire
    priority: Optional[str] = None             # critical | high | normal
    target_start_date: Optional[str] = None
    salary_band: Optional[str] = None
    hiring_urgency_note: Optional[str] = None


class RolePatchRequest(BaseModel):
    title: Optional[str] = None
    status: Optional[Literal['draft', 'pending_review', 'active', 'paused', 'filled', 'closed']] = None
    raw_jd: Optional[str] = None
    enriched_jd_updates: Optional[Dict[str, Any]] = None  # partial enriched_jd overrides for manual edit


# ── E-MVP-2 models ────────────────────────────────────────────────────────────

class AnonymizedCandidate(BaseModel):
    """Candidate profile with PII stripped. Per-employer hash prevents cross-org correlation."""
    candidate_hash: str
    skills: List[str] = Field(default_factory=list)
    experience_years: Optional[int] = None
    seniority: Optional[str] = None
    location: Optional[str] = None          # city only, no company/school
    languages: Optional[List[str]] = None
    assessment_summary: Optional[str] = None
    industry: Optional[str] = None
    work_mode: Optional[str] = None


class GapItem(BaseModel):
    field: str
    importance: Literal["high", "medium", "low"] = "medium"
    suggestion: str = ""


class JDConcern(BaseModel):
    issue: str
    suggestion: str = ""


class JDGapAnalysis(BaseModel):
    missing_fields: List[GapItem] = Field(default_factory=list)
    concerns: List[JDConcern] = Field(default_factory=list)
    extracted_fields: List[str] = Field(default_factory=list)


class RequirementVerdict(BaseModel):
    requirement: str
    verdict: Literal['full_match', 'partial_match', 'no_match']
    evidence: str = ""


class CandidateBrief(BaseModel):
    """AI-generated employer-facing brief. Cached per (candidate_hash, role_id)."""
    candidate_hash: str
    role_id: str
    why_relevant: str
    strengths: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    trajectory_summary: str = ""
    motivation_signals: str = ""
    compensation_alignment: str = ""
    availability: Optional[str] = None
    suggested_conversation_angle: str = ""
    requirement_match: List[RequirementVerdict] = Field(default_factory=list)
    match_score: float = 0.0
    suggested_roles: List[str] = Field(default_factory=list)
    communication_quality: Optional[str] = None
    timeline_fit: Optional[str] = None
    urgency: Optional[str] = None
    narrative_available: bool = False


class CandidateSignal(BaseModel):
    org_id: str
    role_id: str
    candidate_hash: str
    signal: Literal['interested', 'skipped', 'saved']
    skip_reason: Optional[str] = None


class InterestStatus(BaseModel):
    id: str
    org_id: str
    role_id: str
    candidate_hash: str
    candidate_id: Optional[str] = None
    status: Literal['interested', 'candidate_notified', 'consented', 'declined']
    decline_reason: Optional[str] = None


class ExpressInterestRequest(BaseModel):
    role_id: str
    candidate_hash: str


class RespondToInterestRequest(BaseModel):
    response: Literal['consented', 'declined']
    decline_reason: Optional[str] = None


# ── Auth models ───────────────────────────────────────────────────────────────

class EmployerSignupRequest(BaseModel):
    email: str
    password: str
    org_name: str
    industry: str
    company_size: str
    force_create: bool = False   # skip domain collision check and create a new org


class EmployerSignupResponse(BaseModel):
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user_id: str
    org_id: str
    domain_collision: bool = False
