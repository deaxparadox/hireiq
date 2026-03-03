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

class InterviewProfile(BaseModel):
    """Assessment-powered interview readiness block"""
    strengths: List[StrengthItem]          # Top 2-3 dimensions (score >= 0.7)
    growth_edge: Optional[GrowthEdge] = None  # Lowest dimension (score <= 0.6)

class SkillGapItem(BaseModel):
    """A single missing skill from GraphInsightsService"""
    skill: str                             # From missing_skills[].name
    reason: str                            # Templated reason
    suggested_providers: List[str]         # e.g. ["Coursera", "Udemy"]

class SkillPlan(BaseModel):
    """Skill gap analysis from GraphInsightsService.skill_gap()"""
    target_role: str
    match_pct: float                       # From skill_gap().match_pct
    hard_skill_gaps: List[SkillGapItem]    # Top 2-5 missing skills

class IndustryFit(BaseModel):
    """A single transferable industry from graph traversal"""
    industry: str
    reason: str
    source: str                            # "profession" | "education" | "education_career_path"

class TransferableIndustries(BaseModel):
    """Graph-derived industry recommendations"""
    primary: List[IndustryFit]             # From P→I (profession-based)
    also_fits: List[IndustryFit]           # From E→I / E→P→I (education-based)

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
    skill_plan: Optional[SkillPlan] = None                 # None if no target_role
    transferable_industries: Optional[TransferableIndustries] = None  # None if graph fails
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