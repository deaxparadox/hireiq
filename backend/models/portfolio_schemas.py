# backend/models/portfolio_schemas.py

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class PortfolioRequest(BaseModel):
    """Request model for persona summary generation.

    profile_data is the candidate's full UserProfile JSON. Pydantic's
    `Dict[str, Any]` accepts it but doesn't cap shape — set a reasonable
    upper bound so a malformed/bombed payload doesn't get past validation
    and into the LLM prompt. The hot path lives in routes/portfolio_routes
    which then slices fields via pii.prepare_profile_for_llm, so over-
    permissive nested shapes don't reach the model — but defence in depth
    is cheap.
    """

    class Config:
        extra = "allow"

    profile_data: Dict[str, Any] = Field(
        ...,
        description="Candidate UserProfile JSON. ≤200 keys at the top level.",
        max_length=200,
    )
    session_id: Optional[str] = Field(None, max_length=128)


# ═══════════════════════════════════════════════════════════════════════════════
# Persona Summary models
# ═══════════════════════════════════════════════════════════════════════════════

class PersonaBlock(BaseModel):
    """Top-level pitch block: headline + LLM pitch + credibility badge"""
    headline: str                          # e.g. "Operations Director → CTO in Deep Tech"
    pitch: str                             # Sprint 3c Story 4: 4-6 sentence recruiter-style brief
    skills_identity: Optional[str] = None  # 1-sentence skills archetype (ontology-derived, no LLM)
    experience_level: Optional[str] = None  # Human-readable seniority line
    experience_level_tag: Optional[str] = None  # Machine tag: early_career | mid_level | senior_ic | manager | director | vp | c_level
    ai_verified: bool                      # True if user has assessment data
    credibility_score: Optional[float] = None  # overall_credibility score, None if no assessment
    ai_verified_description: Optional[str] = None  # Explains what AI Verified means

class StrengthItem(BaseModel):
    """A single interview strength derived from assessment scores"""
    label: str                             # From DIMENSION_TEMPLATES strength_label
    description: str                       # From DIMENSION_TEMPLATES strength_desc
    dimension: str                         # e.g. "communication_clarity"
    score: float                           # 0.0-1.0

class GrowthEdge(BaseModel):
    """Single weakest dimension with actionable coaching tip"""
    label: str                             # From DIMENSION_TEMPLATES weak_label
    diagnosis: str                         # From DIMENSION_TEMPLATES weak_diagnosis
    tip: str                               # From DIMENSION_TEMPLATES weak_tip
    dimension: str
    score: float

class RecruiterView(BaseModel):
    """Structured recruiter perspective: strengths + concerns"""
    key_strengths: List[str]               # 1-2 bullets, max 80 chars each
    concerns: List[str]                    # 0-1 bullets

class InterviewProfile(BaseModel):
    """Assessment-powered interview readiness block"""
    strengths: List[StrengthItem]          # Top 2-3 dimensions (score >= 0.7)
    growth_edge: Optional[GrowthEdge] = None  # Lowest dimension (score <= 0.6)
    summary: Optional[str] = None          # 1 sentence recruiter-language summary
    recruiter_view: Optional[RecruiterView] = None  # Structured strengths/concerns

class InterviewProfileHint(BaseModel):
    """Generic interview tip when no assessment is available"""
    tip: str

class SkillGapItem(BaseModel):
    """A single missing skill from GraphInsightsService"""
    skill: str                             # From missing_skills[].name
    reason: str                            # Templated reason
    why_it_matters: str = ""               # 1 sentence about why this skill matters
    suggested_providers: List[str]         # e.g. ["Coursera", "Udemy"]

class SkillPlan(BaseModel):
    """Skill gap analysis from GraphInsightsService.skill_gap()"""
    target_role: str                       # Human-readable, not ontology key
    match_pct: float                       # From skill_gap().match_pct
    match_label: str = ""                  # "Early in journey" / "Developing fit" / "Strong emerging fit" / "High fit"
    hard_skill_gaps: List[SkillGapItem]    # Top 2-5 missing skills
    external_demand_level: Optional[str] = None  # Stub: "high" / "medium" / "low" / null
    external_sources: Optional[List[str]] = None  # Stub: ["ESCO", "EMSI"] / null

class TransferableStrength(BaseModel):
    """A user skill that matches the target role's requirements"""
    skill: str
    category: Optional[str] = None         # e.g. "Engineering", "Data & Analytics"
    weight: float                          # KG edge weight (relevance to target)
    verified: bool = False                 # True if assessment technical_depth >= 0.7

class CriticalGap(BaseModel):
    """Must-have skill with no current evidence (no adjacent skill in same category)"""
    skill: str
    weight: float
    why_it_matters: str                    # Skill-specific explanation
    suggested_providers: List[str]

class ProofGap(BaseModel):
    """Missing skill where user has adjacent evidence in same ontology category"""
    skill: str
    weight: float
    adjacent_skill: str                    # User's existing skill in same category
    evidence_hint: str                     # e.g. "Your Python experience suggests familiarity"

class NextMove(BaseModel):
    """A single action in the 30/60/90 day plan"""
    timeframe: str                         # "30 days" | "60 days" | "90 days"
    action_type: str                       # "learn" | "build_proof" | "validate" | "apply"
    action: str                            # Actionable instruction
    target_skill: str                      # Which gap this addresses

class CareerIntelligence(BaseModel):
    """4-block career intelligence: strengths, critical gaps, proof gaps, next moves"""
    target_role: str
    current_role: Optional[str] = None
    readiness_pct: float                   # Blended: skill match + assessment signals
    readiness_label: str                   # "Early in journey" / "Developing fit" / etc.
    transition_type: Optional[str] = None  # "pivot" | "lateral" | None
    has_assessment: bool = False
    transferable_strengths: List[TransferableStrength]
    critical_gaps: List[CriticalGap]
    proof_gaps: List[ProofGap]
    next_moves: List[NextMove]


class IndustryFit(BaseModel):
    """A single transferable industry from graph traversal"""
    industry: str
    reason: str
    source: str                            # "profession" | "education" | "education_career_path"
    demand_hint: Optional[str] = None      # e.g. "High demand globally"
    demand_level: Optional[str] = None     # Stub: "high" / "medium" / "low" / null
    example_roles: Optional[List[str]] = None  # Stub: role titles / null

class TransferableIndustries(BaseModel):
    """Graph-derived industry recommendations"""
    primary: List[IndustryFit]             # From P→I (profession-based)
    also_fits: List[IndustryFit]           # From E→I / E→P→I (education-based)


class MarketViewItem(BaseModel):
    """Single industry in the market heatmap — three honest axes from PredictLeads data.

    Activity: job count in last 90 days.
    Employer breadth: distinct companies with open jobs.
    Fill speed: median days to close/fill.

    Audit fix #3: salary fields below are populated from the same job
    pull as the hiring signals. None when fewer than 5 priced jobs are
    available for the industry (insufficient signal — frontend should
    hide rather than render a misleading p50 from 1-2 outliers).
    """
    industry_key: str                      # KG node key, e.g. "information"
    industry_name: str                     # Display name, e.g. "Information & Technology"
    activity: str                          # "active_hiring" | "some_hiring" | "limited" | "no_data"
    job_count_90d: int = 0                 # Raw job count for transparency
    employer_count: Optional[int] = None   # Distinct companies with open jobs (None if 0)
    fill_speed: Optional[str] = None       # "fast" | "normal" | "slow" | None
    opportunity_label: str                 # "sweet_spot" | "hot_crowded" | "high_leverage" | "competitive" | "niche" | "no_data"
    market_hint: str                       # 1 plain-language sentence (template-based, no LLM)
    # Salary benchmark (USD) computed across the same companies as the
    # hiring-signals query. All None when the priced sample is < 5.
    salary_p25_usd: Optional[int] = None
    salary_p50_usd: Optional[int] = None
    salary_p75_usd: Optional[int] = None
    salary_sample_size: int = 0


class MarketView(BaseModel):
    """Market heatmap: where the user has the best odds given demand vs competition.

    Computed deterministically from KG edges — no LLM calls.
    """
    target_role: str                       # Human-readable role name
    industries: List[MarketViewItem]       # Up to 5 items, sorted by opportunity
    recommendation: str                    # 1-2 sentence strategic advice


class PersonaMetadata(BaseModel):
    """Generation metadata for observability"""
    has_assessment: bool
    profile_completion: float              # 0.0-1.0
    llm_calls: int                         # Should always be 1
    generation_time_ms: int
    resolved_profession_key: Optional[str] = None  # ontology key for salary benchmark

class PersonaSummaryResponse(BaseModel):
    """Persona summary response for the Persona tab"""
    persona: PersonaBlock
    interview_profile: Optional[InterviewProfile] = None   # None if no assessment
    interview_profile_hints: Optional[List[InterviewProfileHint]] = None  # When no assessment
    skill_plan: Optional[SkillPlan] = None                 # None if no target_role (legacy)
    career_intelligence: Optional[CareerIntelligence] = None  # None if no target_role
    transferable_industries: Optional[TransferableIndustries] = None  # None if graph fails
    market_view: Optional[MarketView] = None               # None if no target_role or KG fails
    metadata: PersonaMetadata

# Field display mappings (aligned with UserProfile after 012 profile schema migration)
FIELD_DISPLAY_MAP = {
    # ========================================================================
    # ESSENTIAL (career goal, compensation, availability)
    # ========================================================================
    "target_role": {"label": "Target Role", "type": "text", "icon": "briefcase"},
    "target_industry": {"label": "Target Industry", "type": "text", "icon": "building"},
    "target_company_type": {"label": "Preferred Company Type", "type": "text", "icon": "office"},
    "target_location": {"label": "Preferred Location", "type": "text", "icon": "map-pin"},
    "min_salary_fulltime": {"label": "Min Full-Time Salary", "type": "currency", "icon": "currency-dollar"},
    "target_salary": {"label": "Target Salary", "type": "currency", "icon": "currency-dollar"},
    "availability_to_start": {"label": "Availability", "type": "text", "icon": "clock"},
    "remote_preference": {"label": "Remote Preference", "type": "text", "icon": "map"},
    "visa_sponsorship_required": {"label": "Visa Sponsorship", "type": "text", "icon": "document"},
    "working_language_pref": {"label": "Working Languages", "type": "text", "icon": "language"},
    "career_priority": {"label": "Career Priority", "type": "text", "icon": "chart-bar"},
    "deal_breakers": {"label": "Deal Breakers", "type": "list", "icon": "x-circle"},

    # ========================================================================
    # RESUME & NARRATIVE
    # ========================================================================
    "current_role": {"label": "Current Role", "type": "text", "icon": "briefcase"},
    "resume_full_name": {"label": "Name", "type": "text", "icon": "user"},
    "resume_email": {"label": "Email", "type": "text", "icon": "mail"},
    "resume_education": {"label": "Education", "type": "list", "icon": "graduation"},
    "resume_work_experience": {"label": "Work Experience", "type": "list", "icon": "briefcase"},
    "resume_skills": {"label": "Skills", "type": "badges", "icon": "tools"},
    "quantified_achievements": {"label": "Quantified Achievements", "type": "list", "icon": "trophy"},
    "professional_summary": {"label": "Professional Summary", "type": "text", "icon": "document-text"},
}

# Field validation rules
FIELD_VALIDATION = {
    "email": {"pattern": r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", "required": False},
    "years_experience": {"pattern": r"^\d+(\.\d+)?$", "required": False},
    "portfolio_links": {"pattern": r"^https?://.*", "required": False, "is_array": True},
    "skills": {"max_items": 20, "required": False, "is_array": True},
    "certifications": {"max_items": 10, "required": False, "is_array": True},
    "languages": {"max_items": 10, "required": False, "is_array": True},
}