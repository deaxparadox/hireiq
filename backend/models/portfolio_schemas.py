# backend/models/portfolio_schemas.py

from typing import List, Optional, Dict, Any
from pydantic import BaseModel

class PortfolioRequest(BaseModel):
    """Request model for persona summary generation"""
    profile_data: Dict[str, Any]  # Complete profile data
    session_id: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════════
# Persona Summary models
# ═══════════════════════════════════════════════════════════════════════════════

class PersonaBlock(BaseModel):
    """Top-level pitch block: headline + LLM pitch + credibility badge"""
    headline: str                          # e.g. "Operations Director → CTO in Deep Tech"
    pitch: str                             # 2-3 sentence LLM-generated pitch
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
    """Single industry in the market heatmap — demand vs competition for the user's role.

    Demand proxy: P→I edge weight (how much this industry needs your role).
    Competition proxy: I→P edge count (how many profession types target this industry).
    """
    industry_key: str                      # KG node key, e.g. "information"
    industry_name: str                     # Display name, e.g. "Information & Technology"
    demand_weight: float                   # Raw P→I edge weight [0.0–1.0]
    demand_level: str                      # "high" | "moderate" | "low"
    competition_count: int                 # I→P profession count
    competition_level: str                 # "high" | "moderate" | "low"
    role_type: str                         # "core" | "support" | "specialist"
    opportunity_label: str                 # "sweet_spot" | "hot_crowded" | "high_leverage" | "competitive" | "niche" | "tough"
    market_hint: str                       # 1 plain-language sentence (template-based, no LLM)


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

class PersonaSummaryResponse(BaseModel):
    """Persona summary response for the Persona tab"""
    persona: PersonaBlock
    interview_profile: Optional[InterviewProfile] = None   # None if no assessment
    interview_profile_hints: Optional[List[InterviewProfileHint]] = None  # When no assessment
    skill_plan: Optional[SkillPlan] = None                 # None if no target_role
    transferable_industries: Optional[TransferableIndustries] = None  # None if graph fails
    market_view: Optional[MarketView] = None               # None if no target_role or KG fails
    metadata: PersonaMetadata

# Field display mappings (aligned with UserProfile in models/profile.py)
FIELD_DISPLAY_MAP = {
    # ========================================================================
    # ESSENTIAL INFO (10 fields)
    # ========================================================================
    # Career Goal fields (4 - role, industry, company type, location)
    "target_role": {"label": "Target Role", "type": "text", "icon": "briefcase"},
    "target_industry": {"label": "Target Industry", "type": "text", "icon": "building"},
    "target_company": {"label": "Preferred Company Type", "type": "text", "icon": "office"},
    "target_location": {"label": "Preferred Location", "type": "text", "icon": "map-pin"},
    # Other Essential fields (6)
    "min_salary_fulltime": {"label": "Min Full-Time Salary", "type": "currency", "icon": "currency-dollar"},
    "min_salary_parttime": {"label": "Min Part-Time Rate", "type": "currency", "icon": "currency-dollar"},
    "availability_to_start": {"label": "Availability", "type": "text", "icon": "clock"},
    "preferred_hours_per_week": {"label": "Preferred Hours/Week", "type": "text", "icon": "clock"},
    "visa_sponsorship_required": {"label": "Visa Sponsorship", "type": "text", "icon": "document"},
    "working_language_pref": {"label": "Working Languages", "type": "text", "icon": "language"},

    # ========================================================================
    # CAREER PRIORITIES (6 fields - 1-5 rating scale)
    # ========================================================================
    "purpose_culture_priority": {"label": "Purpose & Culture Priority", "type": "rating", "icon": "heart"},
    "diversity_inclusion_priority": {"label": "Diversity & Inclusion Priority", "type": "rating", "icon": "users"},
    "career_growth_priority": {"label": "Career Growth Priority", "type": "rating", "icon": "chart-bar"},
    "work_life_balance_priority": {"label": "Work-Life Balance Priority", "type": "rating", "icon": "scale"},
    "tech_stack_priority": {"label": "Tech Stack Priority", "type": "rating", "icon": "code"},
    "location_flexibility_priority": {"label": "Location Flexibility Priority", "type": "rating", "icon": "map"},

    # ========================================================================
    # SOFT SKILLS (4 fields)
    # ========================================================================
    "communication_style": {"label": "Communication Style", "type": "text", "icon": "chat"},
    "teamwork_leadership": {"label": "Leadership Style", "type": "text", "icon": "users"},
    "adaptability_creativity": {"label": "Creativity", "type": "text", "icon": "lightbulb"},
    "personality_type": {"label": "Personality", "type": "text", "icon": "user"},

    # ========================================================================
    # RESUME DATA (7 fields - removed resume_city, resume_country)
    # ========================================================================
    "current_role": {"label": "Current Role", "type": "text", "icon": "briefcase"},
    "resume_full_name": {"label": "Name", "type": "text", "icon": "user"},
    "resume_email": {"label": "Email", "type": "text", "icon": "mail"},
    "resume_education": {"label": "Education", "type": "list", "icon": "graduation"},
    "resume_work_experience": {"label": "Work Experience", "type": "list", "icon": "briefcase"},
    "resume_skills": {"label": "Skills", "type": "badges", "icon": "tools"},
    "resume_certifications": {"label": "Certifications", "type": "badges", "icon": "certificate"},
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