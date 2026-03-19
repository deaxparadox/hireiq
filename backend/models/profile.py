# backend/models/profile.py
"""
Enhanced profile models with comprehensive validation and metadata
"""

from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional, Any, Union, Tuple
from datetime import datetime
from enum import Enum
import json

class ConversationPhase(Enum):
    """Conversation phases for better context understanding"""
    GREETING = "greeting"
    GATHERING_INFO = "gathering_info"
    SEARCHING = "searching"
    REFINING_RESULTS = "refining_results"
    EXPLORING_DETAILS = "exploring_details"
    FOLLOW_UP = "follow_up"

class ExtractionMethod(Enum):
    """Methods used for field extraction"""
    EXACT = "exact"
    FUZZY = "fuzzy"
    SEMANTIC = "semantic"
    CONTEXTUAL = "contextual"
    LLM = "llm"
    FALLBACK = "fallback"

class CompanyType(Enum):
    """Standardized company types"""
    STARTUP = "startup"
    SCALEUP = "scaleup"
    MID_SIZE = "mid-size"
    ENTERPRISE = "enterprise"
    PUBLIC = "public"
    PRIVATE = "private"

class WorkPreference(Enum):
    """Work preferences"""
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    FLEXIBLE = "flexible"

class ChatMessage(BaseModel):
    """Enhanced chat message model with validation"""
    content: str = Field(..., min_length=1, max_length=5000, description="Message content")
    session_id: str = Field(..., min_length=1, description="Session/thread identifier")
    timestamp: Optional[datetime] = Field(default_factory=datetime.now)
    message_type: Optional[str] = Field(default="user", description="Type of message")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)
    
    @validator('content')
    def validate_content(cls, v):
        """Validate message content"""
        if not v or not v.strip():
            raise ValueError("Message content cannot be empty")
        return v.strip()
    
    @validator('session_id')
    def validate_session_id(cls, v):
        """Validate session ID format"""
        if not v or len(v) < 8:
            raise ValueError("Session ID must be at least 8 characters")
        return v

class ExtractionMetadata(BaseModel):
    """Metadata for field extraction results"""
    success: bool = Field(default=False)
    method: ExtractionMethod = Field(default=ExtractionMethod.FALLBACK)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence_level: Optional[str] = None
    reasoning: Optional[str] = None
    gemini_calls: int = Field(default=0, ge=0)
    processing_time: float = Field(default=0.0, ge=0.0)
    fallback_used: bool = Field(default=False)
    validation_errors: List[str] = Field(default_factory=list)
    context_used: List[str] = Field(default_factory=list)
    ambiguities: List[str] = Field(default_factory=list)
    derived_info: Optional[Dict[str, Any]] = None

class NormalizationResult(BaseModel):
    """Result of field normalization"""
    original_value: Any
    normalized_value: Any
    confidence: float = Field(ge=0.0, le=1.0)
    method: str
    gics_code: Optional[str] = None
    parent_category: Optional[str] = None
    synonyms: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)

class CompanyInfo(BaseModel):
    """Enhanced company information model with Supabase enriched fields"""

    # ========================================================================
    # CORE FIELDS (Original Schema)
    # ========================================================================
    name: str = Field(..., min_length=1, description="Company name")

    # MIGRATION NOTE: 'industry' is kept for backward compatibility
    # Supabase has 'industries' (ARRAY), we'll handle both
    industry: Optional[str] = Field(None, description="Primary industry (legacy field)")
    industries: Optional[List[str]] = Field(default_factory=list, description="Industries (Supabase enriched)")

    location: Optional[str] = Field(None, description="Company location")
    company_type: Optional[str] = Field(None, description="Company type (private/public)")
    size: Optional[str] = Field(None, description="Company size (derived from employee_count)")
    description: Optional[str] = Field(None, description="Company description")
    website: Optional[str] = Field(None, description="Company website")
    founded: Optional[int] = Field(None, description="Year founded")

    # MIGRATION NOTE: 'employees' changed from string to integer in Supabase
    employees: Optional[str] = Field(None, description="Employee count (legacy string)")
    employee_count: Optional[int] = Field(None, description="Employee count (Supabase enriched)")

    # ========================================================================
    # CATEGORY 1: WORK ENVIRONMENT & CULTURE (5 fields - simplified)
    # Removed phantom fields: flexibility, engineering_culture, employee_benefits
    # Renamed: relocation_support → visa_sponsorship
    # ========================================================================
    work_env_type: Optional[str] = Field(None, description="Remote/Hybrid/Onsite")
    working_language: Optional[List[str]] = Field(default_factory=list, description="Working languages")
    culture_keywords: Optional[List[str]] = Field(default_factory=list, description="Culture descriptors")
    perks: Optional[List[str]] = Field(default_factory=list, description="Company perks")
    visa_sponsorship: Optional[str] = Field(None, description="Visa sponsorship and relocation support")

    # ========================================================================
    # CATEGORY 2: COMPENSATION (1 field - simplified)
    # Removed phantom fields: compensation_competitiveness_score
    # ========================================================================
    salary_ranges: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Salary data by role (JSONB)")

    # ========================================================================
    # CATEGORY 3: COMPANY HEALTH & STABILITY (3 fields - simplified)
    # Removed phantom fields: hiring_trends, layoff_risk_score, headcount_growth_rate
    # Renamed: revenue_growth_rate → revenue_band
    # ========================================================================
    funding_status: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Funding rounds (JSONB)")
    recent_layoffs: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Layoff history (JSONB)")
    revenue_band: Optional[str] = Field(None, description="Revenue band/category")

    # ========================================================================
    # CATEGORY 4: HIRING INTELLIGENCE (1 field - simplified)
    # Removed phantom fields: posting_frequency_30d, hiring_urgency_indicators,
    #   recent_job_postings, hiring_intent_score, hiring_process
    # ========================================================================
    active_job_count: Optional[int] = Field(None, description="Current job openings")

    # ========================================================================
    # CATEGORY 5: REVIEWS & REPUTATION (1 field - simplified)
    # Removed phantom fields: overall_sentiment, unique_value_props
    # ========================================================================
    review_scores: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Review ratings (JSONB)")

    # ========================================================================
    # CATEGORY 6: TECH & SKILLS (2 fields - simplified)
    # Removed phantom fields: skills_fingerprint
    # ========================================================================
    tech_stack: Optional[List[str]] = Field(default_factory=list, description="Technologies used")
    required_skills: List[str] = Field(default_factory=list, description="Required skills")

    # ========================================================================
    # CATEGORY 7: DIVERSITY & INCLUSION (1 field)
    # ========================================================================
    diversity_inclusion: Optional[Dict[str, Any]] = Field(default_factory=dict, description="D&I metrics (JSONB)")

    # ========================================================================
    # CATEGORY 8: METADATA & ASSETS (4 fields - simplified)
    # Removed phantom fields: market_position, competitor_intel
    # ========================================================================
    confidence_scores: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Data quality scores (JSONB)")
    data_sources: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Source tracking (JSONB)")
    logo_url: Optional[str] = Field(None, description="Company logo URL")
    career_page_urls: Optional[List[str]] = Field(default_factory=list, description="Career site links")

    # ========================================================================
    # CATEGORY 9: NORMALIZED KEY COLUMNS (Ontology-backed canonical keys)
    # Used for two-stage search: industry_key as hard filter, others for scoring
    # ========================================================================
    industry_key: Optional[str] = Field(None, description="Canonical industry key from ontology")
    location_key: Optional[str] = Field(None, description="Canonical location/region key from ontology")
    career_level_key: Optional[str] = Field(None, description="Career level key (e.g., senior, lead, manager)")
    profession_keys: Optional[List[str]] = Field(default_factory=list, description="Profession/role keys from ontology")
    language_keys: Optional[List[str]] = Field(default_factory=list, description="Working language keys")
    skill_ids: Optional[List[str]] = Field(default_factory=list, description="Skill IDs from ontology")

    # Timestamps
    created_at: Optional[datetime] = Field(None, description="Record creation timestamp")
    updated_at: Optional[datetime] = Field(None, description="Last update timestamp")

    # ========================================================================
    # LEGACY FIELDS (Keep for backward compatibility)
    # ========================================================================
    gics_code: Optional[str] = None
    product_or_technology_area: Optional[str] = None

    # ========================================================================
    # MATCHING METADATA (Generated by bot, not from Supabase)
    # ========================================================================
    relevance_score: Optional[float] = Field(default=0.0, ge=0.0, le=1.0)
    match_reasons: List[str] = Field(default_factory=list)
    insights: List[str] = Field(default_factory=list)
    search_strategy: Optional[str] = None
    strategy_weight: Optional[float] = None

class UserProfile(BaseModel):
    """
    User profile model - matches frontend ProfileModal fields exactly
    Only fields from the profile modal are stored - no auto-extraction from chat
    """

    # ========================================================================
    # ESSENTIAL INFO (aligned with user_profiles schema after 012 migration)
    # ========================================================================
    # Career goal (4)
    target_role: Optional[str] = Field(None, max_length=200, description="Target job title or role")
    target_industry: Optional[str] = Field(None, max_length=200, description="Target industry or sector")
    target_company_type: Optional[str] = Field(None, max_length=200, description="Preferred company size/stage: Startup, Scaleup, Mid-sized, Large, Enterprise")
    target_location: Optional[str] = Field(None, max_length=200, description="Preferred work location (city, country, or 'Remote')")

    # Compensation & availability (4)
    min_salary_fulltime: Optional[int] = Field(None, ge=0, description="Minimum full-time salary per year (floor)")
    availability_to_start: Optional[str] = Field(None, description="When user can start: immediately, 2_weeks, 1_month, 2_months, 3_months")
    visa_sponsorship_required: Optional[str] = Field(None, max_length=10, description="Visa sponsorship requirement: yes or no")
    working_language_pref: Optional[str] = Field(None, max_length=500, description="Preferred working languages (comma-separated)")

    # Career preference (1) — replaced 6 priority sliders with single choice
    career_priority: Optional[str] = Field(None, description="Career focus: growth, stability, or balanced")

    # New high-value fields (5)
    target_salary: Optional[int] = Field(None, ge=0, description="Target salary (min_salary_fulltime is floor)")
    deal_breakers: Optional[List[str]] = Field(default_factory=list, description="e.g. ['no fully onsite', 'no tobacco']")
    remote_preference: Optional[str] = Field(None, description="remote, hybrid, onsite, or flexible")
    quantified_achievements: Optional[List[str]] = Field(default_factory=list, description="e.g. ['17% YoY revenue', 'scaled to 2M users']")
    professional_summary: Optional[str] = Field(None, description="AI-generated narrative for outreach")

    # ========================================================================
    # RESUME DATA (6 fields; resume_certifications removed, use quantified_achievements)
    # ========================================================================
    current_role: Optional[str] = Field(None, max_length=200, description="Current or most recent job title")
    resume_full_name: Optional[str] = Field(None, max_length=100)
    resume_email: Optional[str] = Field(None, max_length=255)
    resume_education: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Array of education entries")
    resume_work_experience: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Array of work experience entries")
    resume_skills: Optional[List[str]] = Field(default_factory=list, description="Array of skills")

    @validator('availability_to_start')
    def validate_availability(cls, v):
        """Validate availability option"""
        valid_options = ['immediately', '2_weeks', '1_month', '2_months', '3_months']
        if v is not None and v not in valid_options:
            raise ValueError(f"availability_to_start must be one of: {valid_options}")
        return v

    @validator('resume_skills')
    def validate_resume_skills(cls, v):
        """Clean and validate resume skills list"""
        if v:
            return [skill.strip() for skill in v if skill and skill.strip()]
        return []

    def calculate_completeness(self) -> float:
        """
        Calculate profile completeness (20 fields, aligned with DB calculate_profile_completeness).
        """
        total_fields = 20
        filled_fields = 0

        # Career / role (2)
        if self.current_role: filled_fields += 1
        if self.target_role: filled_fields += 1
        # Target (3)
        if self.target_industry: filled_fields += 1
        if self.target_company_type: filled_fields += 1
        if self.target_location: filled_fields += 1
        # Compensation & availability (4)
        if self.min_salary_fulltime is not None: filled_fields += 1
        if self.target_salary is not None: filled_fields += 1
        if self.availability_to_start: filled_fields += 1
        if self.remote_preference: filled_fields += 1
        # Preferences (3)
        if self.visa_sponsorship_required: filled_fields += 1
        if self.working_language_pref: filled_fields += 1
        if self.career_priority: filled_fields += 1
        # Deal breakers (1)
        if self.deal_breakers and len(self.deal_breakers) > 0: filled_fields += 1
        # Resume (5)
        if self.resume_full_name: filled_fields += 1
        if self.resume_email: filled_fields += 1
        if self.resume_education: filled_fields += 1
        if self.resume_work_experience: filled_fields += 1
        if self.resume_skills: filled_fields += 1
        # New (2)
        if self.quantified_achievements and len(self.quantified_achievements) > 0: filled_fields += 1
        if self.professional_summary: filled_fields += 1

        return round(filled_fields / total_fields, 2)


# =============================================================================
# Story 7: Three-document logical split (Option A)
# CandidateProfile = public (employer agents after consent)
# SearchBrief = agent-facing (search/matching, never shared)
# PrivateFactSheet = candidate-only (never shared)
# =============================================================================


class CandidateProfile(BaseModel):
    """Public-facing profile — shared with employer agents after consent."""

    professional_summary: Optional[str] = Field(None, max_length=5000)
    current_role: Optional[str] = Field(None, max_length=200)
    resume_work_experience: Optional[List[Dict[str, Any]]] = None
    resume_education: Optional[List[Dict[str, Any]]] = None
    resume_skills: Optional[List[str]] = None
    quantified_achievements: Optional[List[str]] = None
    resume_full_name: Optional[str] = Field(None, max_length=100)
    resume_email: Optional[str] = Field(None, max_length=255)
    working_language_pref: Optional[str] = Field(None, max_length=500)

    @validator("resume_email")
    def validate_resume_email(cls, v):
        if v is None or not v or not str(v).strip():
            return v
        s = str(v).strip()
        if "@" not in s or len(s) > 255:
            raise ValueError("Invalid email")
        return s

    @validator("resume_work_experience", "resume_education")
    def validate_list_of_dicts(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        if len(v) > 50:
            raise ValueError("List too long")
        return v

    @validator("resume_skills", "quantified_achievements")
    def validate_list_of_strs(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        if len(v) > 200:
            raise ValueError("List too long")
        return [str(x).strip() for x in v if x is not None and str(x).strip()][:200]

    def to_dict(self) -> Dict[str, Any]:
        """Export as dict for API/DB merge (only non-None keys)."""
        return self.dict(exclude_none=True)


class SearchBrief(BaseModel):
    """Agent-facing brief — drives search and matching. Never shared with employers."""

    target_role: Optional[str] = Field(None, max_length=200)
    target_industry: Optional[str] = Field(None, max_length=200)
    target_location: Optional[str] = Field(None, max_length=200)
    target_company_type: Optional[str] = Field(None, max_length=200)
    target_salary: Optional[int] = Field(None, ge=0, le=10_000_000)
    min_salary_fulltime: Optional[int] = Field(None, ge=0, le=10_000_000)
    remote_preference: Optional[str] = Field(None, max_length=20)
    career_priority: Optional[str] = Field(None, max_length=20)
    deal_breakers: Optional[List[str]] = None
    visa_sponsorship_required: Optional[str] = Field(None, max_length=10)
    availability_to_start: Optional[str] = Field(None, max_length=20)

    @validator("remote_preference")
    def validate_remote_preference(cls, v):
        if v is None or not str(v).strip():
            return v
        allowed = ("remote", "hybrid", "onsite", "flexible")
        if str(v).strip().lower() not in allowed:
            raise ValueError(f"Must be one of: {allowed}")
        return str(v).strip().lower()

    @validator("career_priority")
    def validate_career_priority(cls, v):
        if v is None or not str(v).strip():
            return v
        allowed = ("growth", "stability", "balanced")
        if str(v).strip().lower() not in allowed:
            raise ValueError(f"Must be one of: {allowed}")
        return str(v).strip().lower()

    @validator("visa_sponsorship_required")
    def validate_visa(cls, v):
        if v is None or not str(v).strip():
            return v
        if str(v).strip().lower() not in ("yes", "no"):
            raise ValueError("Must be 'yes' or 'no'")
        return str(v).strip().lower()

    @validator("availability_to_start")
    def validate_availability_brief(cls, v):
        if v is None or not str(v).strip():
            return v
        allowed = ("immediately", "2_weeks", "1_month", "2_months", "3_months")
        if str(v).strip().lower() not in allowed:
            raise ValueError(f"Must be one of: {allowed}")
        return str(v).strip().lower()

    @validator("deal_breakers")
    def validate_deal_breakers(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        return [str(x).strip() for x in v if x is not None and str(x).strip()][:50]

    def to_dict(self) -> Dict[str, Any]:
        return self.dict(exclude_none=True)


class PrivateFactSheet(BaseModel):
    """Candidate-only facts — never shared, not even with employer agent."""

    other_applications: Optional[List[Dict[str, Any]]] = None
    negotiation_notes: Optional[str] = Field(None, max_length=5000)
    urgency_level: Optional[str] = Field(None, max_length=100)
    personal_context: Optional[str] = Field(None, max_length=5000)
    rejection_history: Optional[List[Dict[str, Any]]] = None

    @validator("other_applications", "rejection_history")
    def validate_list_of_dicts_private(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        if len(v) > 100:
            raise ValueError("List too long")
        return v

    def to_dict(self) -> Dict[str, Any]:
        return self.dict(exclude_none=True)


# Field names per document (for split/merge and consumer slicing)
CANDIDATE_PROFILE_KEYS = frozenset({
    "professional_summary", "current_role", "resume_work_experience", "resume_education",
    "resume_skills", "quantified_achievements", "resume_full_name", "resume_email",
    "working_language_pref",
})
SEARCH_BRIEF_KEYS = frozenset({
    "target_role", "target_industry", "target_location", "target_company_type",
    "target_salary", "min_salary_fulltime", "remote_preference", "career_priority",
    "deal_breakers", "visa_sponsorship_required", "availability_to_start",
})
PRIVATE_FACT_SHEET_KEYS = frozenset({
    "other_applications", "negotiation_notes", "urgency_level", "personal_context",
    "rejection_history",
})

# List fields that may be stored as strings (e.g. voice agent, legacy DB) — coerce to list for Pydantic
_LIST_OF_DICT_KEYS = frozenset({
    "resume_work_experience", "resume_education", "other_applications", "rejection_history",
})
_LIST_OF_STR_KEYS = frozenset({
    "resume_skills", "quantified_achievements", "deal_breakers",
})


def _coerce_list_fields(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce list-like profile fields that may be stored as strings (voice/legacy) so Pydantic accepts them."""
    out = dict(profile)
    for k in _LIST_OF_DICT_KEYS:
        if k not in out or out[k] is None:
            continue
        v = out[k]
        if isinstance(v, list):
            continue
        if isinstance(v, str):
            v = v.strip()
            if not v:
                out[k] = []
                continue
            try:
                parsed = json.loads(v)
                out[k] = parsed if isinstance(parsed, list) else [parsed] if isinstance(parsed, dict) else []
            except (json.JSONDecodeError, TypeError):
                out[k] = [{"raw": v}]
        else:
            out[k] = []
    for k in _LIST_OF_STR_KEYS:
        if k not in out or out[k] is None:
            continue
        v = out[k]
        if isinstance(v, list):
            continue
        if isinstance(v, str):
            v = v.strip()
            out[k] = [s.strip() for s in v.replace("\n", ",").split(",") if s.strip()] if v else []
    return out


def split_profile(full_profile: Dict[str, Any]) -> Tuple[CandidateProfile, SearchBrief, PrivateFactSheet]:
    """Split a full user_profiles row into three documents (Story 7). Coerces list fields from string when needed."""
    normalized = _coerce_list_fields(full_profile)
    cp = CandidateProfile(**{k: normalized.get(k) for k in CANDIDATE_PROFILE_KEYS if k in normalized})
    sb = SearchBrief(**{k: normalized.get(k) for k in SEARCH_BRIEF_KEYS if k in normalized})
    pf = PrivateFactSheet(**{k: normalized.get(k) for k in PRIVATE_FACT_SHEET_KEYS if k in normalized})
    return cp, sb, pf


def merge_profile(
    candidate: CandidateProfile,
    brief: SearchBrief,
    private: PrivateFactSheet,
) -> Dict[str, Any]:
    """Merge three documents back into a single dict for DB storage (Story 7)."""
    out: Dict[str, Any] = {}
    out.update(candidate.to_dict())
    out.update(brief.to_dict())
    out.update(private.to_dict())
    return out


def get_search_brief_from_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return only SearchBrief fields from a full profile (for search/tiering)."""
    return {k: profile[k] for k in SEARCH_BRIEF_KEYS if k in profile and profile.get(k) is not None}


def get_candidate_profile_from_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return only CandidateProfile fields (for public profile / outreach)."""
    return {k: profile[k] for k in CANDIDATE_PROFILE_KEYS if k in profile and profile.get(k) is not None}


def get_candidate_and_brief_from_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return CandidateProfile + SearchBrief (for persona). Never includes PrivateFactSheet."""
    out = get_candidate_profile_from_profile(profile)
    out.update(get_search_brief_from_profile(profile))
    return out



# =============================================================================
# Story 7: Three-document logical split (Option A)
# CandidateProfile = public (employer agents after consent)
# SearchBrief = agent-facing (search/matching, never shared)
# PrivateFactSheet = candidate-only (never shared)
# =============================================================================


class CandidateProfile(BaseModel):
    """Public-facing profile — shared with employer agents after consent."""

    professional_summary: Optional[str] = Field(None, max_length=5000)
    current_role: Optional[str] = Field(None, max_length=200)
    resume_work_experience: Optional[List[Dict[str, Any]]] = None
    resume_education: Optional[List[Dict[str, Any]]] = None
    resume_skills: Optional[List[str]] = None
    quantified_achievements: Optional[List[str]] = None
    resume_full_name: Optional[str] = Field(None, max_length=100)
    resume_email: Optional[str] = Field(None, max_length=255)
    working_language_pref: Optional[str] = Field(None, max_length=500)

    @validator("resume_email")
    def validate_resume_email(cls, v):
        if v is None or not v or not str(v).strip():
            return v
        s = str(v).strip()
        if "@" not in s or len(s) > 255:
            raise ValueError("Invalid email")
        return s

    @validator("resume_work_experience", "resume_education")
    def validate_list_of_dicts(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        if len(v) > 50:
            raise ValueError("List too long")
        return v

    @validator("resume_skills", "quantified_achievements")
    def validate_list_of_strs(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        if len(v) > 200:
            raise ValueError("List too long")
        return [str(x).strip() for x in v if x is not None and str(x).strip()][:200]

    def to_dict(self) -> Dict[str, Any]:
        """Export as dict for API/DB merge (only non-None keys)."""
        return self.dict(exclude_none=True)


class SearchBrief(BaseModel):
    """Agent-facing brief — drives search and matching. Never shared with employers."""

    target_role: Optional[str] = Field(None, max_length=200)
    target_industry: Optional[str] = Field(None, max_length=200)
    target_location: Optional[str] = Field(None, max_length=200)
    target_company_type: Optional[str] = Field(None, max_length=200)
    target_salary: Optional[int] = Field(None, ge=0, le=10_000_000)
    min_salary_fulltime: Optional[int] = Field(None, ge=0, le=10_000_000)
    remote_preference: Optional[str] = Field(None, max_length=20)
    career_priority: Optional[str] = Field(None, max_length=20)
    deal_breakers: Optional[List[str]] = None
    visa_sponsorship_required: Optional[str] = Field(None, max_length=10)
    availability_to_start: Optional[str] = Field(None, max_length=20)

    @validator("remote_preference")
    def validate_remote_preference(cls, v):
        if v is None or not str(v).strip():
            return v
        allowed = ("remote", "hybrid", "onsite", "flexible")
        if str(v).strip().lower() not in allowed:
            raise ValueError(f"Must be one of: {allowed}")
        return str(v).strip().lower()

    @validator("career_priority")
    def validate_career_priority(cls, v):
        if v is None or not str(v).strip():
            return v
        allowed = ("growth", "stability", "balanced")
        if str(v).strip().lower() not in allowed:
            raise ValueError(f"Must be one of: {allowed}")
        return str(v).strip().lower()

    @validator("visa_sponsorship_required")
    def validate_visa(cls, v):
        if v is None or not str(v).strip():
            return v
        if str(v).strip().lower() not in ("yes", "no"):
            raise ValueError("Must be 'yes' or 'no'")
        return str(v).strip().lower()

    @validator("availability_to_start")
    def validate_availability_brief(cls, v):
        if v is None or not str(v).strip():
            return v
        allowed = ("immediately", "2_weeks", "1_month", "2_months", "3_months")
        if str(v).strip().lower() not in allowed:
            raise ValueError(f"Must be one of: {allowed}")
        return str(v).strip().lower()

    @validator("deal_breakers")
    def validate_deal_breakers(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        return [str(x).strip() for x in v if x is not None and str(x).strip()][:50]

    def to_dict(self) -> Dict[str, Any]:
        return self.dict(exclude_none=True)


class PrivateFactSheet(BaseModel):
    """Candidate-only facts — never shared, not even with employer agent."""

    other_applications: Optional[List[Dict[str, Any]]] = None
    negotiation_notes: Optional[str] = Field(None, max_length=5000)
    urgency_level: Optional[str] = Field(None, max_length=100)
    personal_context: Optional[str] = Field(None, max_length=5000)
    rejection_history: Optional[List[Dict[str, Any]]] = None

    @validator("other_applications", "rejection_history")
    def validate_list_of_dicts_private(cls, v):
        if v is None:
            return v
        if not isinstance(v, list):
            raise ValueError("Must be a list")
        if len(v) > 100:
            raise ValueError("List too long")
        return v

    def to_dict(self) -> Dict[str, Any]:
        return self.dict(exclude_none=True)


# Field names per document (for split/merge and consumer slicing)
CANDIDATE_PROFILE_KEYS = frozenset({
    "professional_summary", "current_role", "resume_work_experience", "resume_education",
    "resume_skills", "quantified_achievements", "resume_full_name", "resume_email",
    "working_language_pref",
})
SEARCH_BRIEF_KEYS = frozenset({
    "target_role", "target_industry", "target_location", "target_company_type",
    "target_salary", "min_salary_fulltime", "remote_preference", "career_priority",
    "deal_breakers", "visa_sponsorship_required", "availability_to_start",
})
PRIVATE_FACT_SHEET_KEYS = frozenset({
    "other_applications", "negotiation_notes", "urgency_level", "personal_context",
    "rejection_history",
})

# List fields that may be stored as strings (e.g. voice agent, legacy DB) — coerce to list for Pydantic
_LIST_OF_DICT_KEYS = frozenset({
    "resume_work_experience", "resume_education", "other_applications", "rejection_history",
})
_LIST_OF_STR_KEYS = frozenset({
    "resume_skills", "quantified_achievements", "deal_breakers",
})


def _coerce_list_fields(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce list-like profile fields that may be stored as strings (voice/legacy) so Pydantic accepts them."""
    out = dict(profile)
    for k in _LIST_OF_DICT_KEYS:
        if k not in out or out[k] is None:
            continue
        v = out[k]
        if isinstance(v, list):
            continue
        if isinstance(v, str):
            v = v.strip()
            if not v:
                out[k] = []
                continue
            try:
                parsed = json.loads(v)
                out[k] = parsed if isinstance(parsed, list) else [parsed] if isinstance(parsed, dict) else []
            except (json.JSONDecodeError, TypeError):
                out[k] = [{"raw": v}]
        else:
            out[k] = []
    for k in _LIST_OF_STR_KEYS:
        if k not in out or out[k] is None:
            continue
        v = out[k]
        if isinstance(v, list):
            continue
        if isinstance(v, str):
            v = v.strip()
            out[k] = [s.strip() for s in v.replace("\n", ",").split(",") if s.strip()] if v else []
    return out


def split_profile(full_profile: Dict[str, Any]) -> Tuple[CandidateProfile, SearchBrief, PrivateFactSheet]:
    """Split a full user_profiles row into three documents (Story 7). Coerces list fields from string when needed."""
    normalized = _coerce_list_fields(full_profile)
    cp = CandidateProfile(**{k: normalized.get(k) for k in CANDIDATE_PROFILE_KEYS if k in normalized})
    sb = SearchBrief(**{k: normalized.get(k) for k in SEARCH_BRIEF_KEYS if k in normalized})
    pf = PrivateFactSheet(**{k: normalized.get(k) for k in PRIVATE_FACT_SHEET_KEYS if k in normalized})
    return cp, sb, pf


def merge_profile(
    candidate: CandidateProfile,
    brief: SearchBrief,
    private: PrivateFactSheet,
) -> Dict[str, Any]:
    """Merge three documents back into a single dict for DB storage (Story 7)."""
    out: Dict[str, Any] = {}
    out.update(candidate.to_dict())
    out.update(brief.to_dict())
    out.update(private.to_dict())
    return out


def get_search_brief_from_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return only SearchBrief fields from a full profile (for search/tiering)."""
    return {k: profile[k] for k in SEARCH_BRIEF_KEYS if k in profile and profile.get(k) is not None}


def get_candidate_profile_from_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return only CandidateProfile fields (for public profile / outreach)."""
    return {k: profile[k] for k in CANDIDATE_PROFILE_KEYS if k in profile and profile.get(k) is not None}


def get_candidate_and_brief_from_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return CandidateProfile + SearchBrief (for persona). Never includes PrivateFactSheet."""
    out = get_candidate_profile_from_profile(profile)
    out.update(get_search_brief_from_profile(profile))
    return out


class SearchResults(BaseModel):
    """Search results with comprehensive metadata"""
    companies: List[CompanyInfo] = Field(default_factory=list)
    total_count: int = Field(default=0, ge=0)
    search_params: Dict[str, Any] = Field(default_factory=dict)
    source: str = Field(default="unknown")
    success: bool = Field(default=False)
    
    # Performance metrics
    performance_metrics: Dict[str, Any] = Field(default_factory=dict)
    processing_info: Dict[str, Any] = Field(default_factory=dict)
    strategy_results: Dict[str, Any] = Field(default_factory=dict)
    
    # Error handling
    errors: List[str] = Field(default_factory=list)
    error_id: Optional[str] = None

class ConversationContext(BaseModel):
    """Enhanced conversation context model"""
    # Basic metadata
    turn_count: int = Field(default=0, ge=0)
    conversation_start: datetime = Field(default_factory=datetime.now)
    last_update: datetime = Field(default_factory=datetime.now)
    
    # Conversation flow
    conversation_phase: ConversationPhase = Field(default=ConversationPhase.GREETING)
    phase_history: List[Dict[str, Any]] = Field(default_factory=list)
    intent_sequence: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Search context
    search_history: List[Dict[str, Any]] = Field(default_factory=list)
    current_search: Optional[Dict[str, Any]] = None
    shown_companies: List[CompanyInfo] = Field(default_factory=list)
    shown_company_names: List[str] = Field(default_factory=list)  # Serializable set
    search_context_age: int = Field(default=0, ge=0)
    
    # User engagement
    user_engagement: Dict[str, int] = Field(default_factory=dict)
    
    # Memory optimization
    memory_version: str = Field(default="1.0")
    last_cleanup: datetime = Field(default_factory=datetime.now)
    context_warnings: List[str] = Field(default_factory=list)

class ChatResponse(BaseModel):
    """Enhanced chat response model"""
    message: str = Field(..., min_length=1)  # Primary response field
    extracted_fields: Dict[str, Any] = Field(default_factory=dict)
    profile_completion: Dict[str, Any] = Field(default_factory=dict)  # Compatibility
    show_value: bool = Field(default=False)  # Compatibility
    session_id: str = Field(...)
    
    @property
    def response(self) -> str:
        """API compatibility: map 'response' property to 'message' field"""
        return self.message
    
    # REMOVED: Pending suggestions field - simplified workflow
    
    # NEW: Panel data for company display
    panel_data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Data for side panel display (companies, etc.)"
    )
    
    # Enhanced response metadata
    response_type: Optional[str] = None
    response_metadata: Optional[Dict[str, Any]] = None
    
    # Search results if any
    companies: Optional[List[CompanyInfo]] = None
    search_metadata: Optional[Dict[str, Any]] = None
    
    # Conversation state
    conversation_phase: Optional[str] = None
    turn_count: Optional[int] = None

    # Extraction metadata (includes turn classification for multi-turn handling)
    extraction_metadata: Optional[Dict[str, Any]] = None

    # Debug information (only in debug mode)
    raw_extraction: Optional[Dict[str, Any]] = None
    processing_times: Optional[Dict[str, float]] = None
    
    @validator('message')
    def validate_message(cls, v):
        """Validate response message"""
        if not v or not v.strip():
            raise ValueError("Response message cannot be empty")
        return v.strip()

class InteractionFeedback(BaseModel):
    """Feedback data for learning and improvement"""
    thread_id: str
    timestamp: datetime = Field(default_factory=datetime.now)
    turn_count: int = Field(ge=0)
    conversation_phase: str
    
    # Extraction metrics
    intent: Optional[str] = None
    extraction_success: bool = Field(default=False)
    extraction_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    
    # Response metrics
    response_type: Optional[str] = None
    companies_shown: int = Field(default=0, ge=0)
    
    # Search metrics
    search_success: bool = Field(default=False)
    search_source: Optional[str] = None
    
    # User metrics
    profile_fields_count: int = Field(default=0, ge=0)
    routing_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    
    # Performance metrics
    processing_times: Dict[str, float] = Field(default_factory=dict)
    
    # User satisfaction (if available)
    user_satisfaction: Optional[float] = Field(None, ge=0.0, le=1.0)
    user_feedback: Optional[str] = None

class RoutingDecision(BaseModel):
    """Routing decision with comprehensive metadata"""
    route: str = Field(...)
    reason: str = Field(...)
    confidence: float = Field(ge=0.0, le=1.0)
    intent: str = Field(...)
    
    # Analysis details
    requirements_analysis: Dict[str, Any] = Field(default_factory=dict)
    confidence_factors: Dict[str, float] = Field(default_factory=dict)
    routing_rule_used: Dict[str, Any] = Field(default_factory=dict)
    
    # Route-specific parameters
    clarification_type: Optional[str] = None
    response_type: Optional[str] = None
    
    # Decision metadata
    decision_timestamp: datetime = Field(default_factory=datetime.now)
    adjustments: List[str] = Field(default_factory=list)

class ConversationSummary(BaseModel):
    """Summary of conversation for analytics"""
    thread_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    
    # Conversation metrics
    total_turns: int = Field(ge=0)
    successful_turns: int = Field(ge=0)
    failed_turns: int = Field(ge=0)
    
    # User engagement
    searches_performed: int = Field(default=0, ge=0)
    companies_explored: int = Field(default=0, ge=0)
    profile_fields_shared: int = Field(default=0, ge=0)
    
    # Success metrics
    extraction_success_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    search_success_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    
    # Final state
    final_phase: ConversationPhase
    profile_completeness: float = Field(default=0.0, ge=0.0, le=1.0)
    user_satisfaction: Optional[float] = Field(None, ge=0.0, le=1.0)

# Utility functions for model operations

def sanitize_for_frontend(data: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize data for frontend consumption"""
    sanitized = {}
    
    for key, value in data.items():
        # Skip internal fields
        if key.startswith('_') or key in ['thread_id', 'error_id']:
            continue
            
        # Convert sets to lists
        if isinstance(value, set):
            sanitized[key] = list(value)
        # Handle datetime objects
        elif isinstance(value, datetime):
            sanitized[key] = value.isoformat()
        # Handle nested dictionaries
        elif isinstance(value, dict):
            sanitized[key] = sanitize_for_frontend(value)
        # Handle lists
        elif isinstance(value, list):
            sanitized[key] = [
                sanitize_for_frontend(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            sanitized[key] = value
    
    return sanitized

def merge_profiles(existing: UserProfile, new_data: Dict[str, Any]) -> UserProfile:
    """
    Merge new profile data with existing profile
    NOTE: No auto-extraction from chat - only manual ProfileModal updates
    """

    profile_dict = existing.dict()

    # Merge fields - simple override for all fields
    for field, value in new_data.items():
        if value is None or value == "":
            continue

        # Handle array fields (resume_skills, etc.)
        if field in ['resume_skills'] and isinstance(value, list):
            # Merge lists
            existing_items = set(profile_dict.get(field, []))
            new_items = set(value)
            profile_dict[field] = list(existing_items | new_items)
        else:
            # Override other fields
            profile_dict[field] = value

    return UserProfile(**profile_dict)

def validate_extraction_fields(fields: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate and clean profile fields from ProfileModal
    NOTE: No auto-extraction - only validates manually entered fields
    """

    valid_fields = {}

    # Define field validators - only for ProfileModal fields (post 012 schema)
    field_validators = {
        # Essential
        'target_role': lambda x: isinstance(x, str) and len(x) > 0,
        'target_industry': lambda x: isinstance(x, str) and len(x) > 0,
        'target_company_type': lambda x: isinstance(x, str) and len(x) > 0,
        'target_location': lambda x: isinstance(x, str) and len(x) > 0,
        'min_salary_fulltime': lambda x: isinstance(x, (int, float)) and x >= 0,
        'target_salary': lambda x: isinstance(x, (int, float)) and x >= 0,
        'availability_to_start': lambda x: x in ['immediately', '2_weeks', '1_month', '2_months', '3_months'],
        'remote_preference': lambda x: x in ['remote', 'hybrid', 'onsite', 'flexible'],
        'visa_sponsorship_required': lambda x: x in ['yes', 'no'],
        'working_language_pref': lambda x: isinstance(x, str) and len(x) > 0,
        'career_priority': lambda x: isinstance(x, str) and x in ['growth', 'stability', 'balanced'],
        'deal_breakers': lambda x: isinstance(x, list),
        'quantified_achievements': lambda x: isinstance(x, list),
        'professional_summary': lambda x: isinstance(x, str) and len(x) > 0,
        # Resume
        'current_role': lambda x: isinstance(x, str) and len(x) > 0,
        'resume_full_name': lambda x: isinstance(x, str) and len(x) > 1,
        'resume_email': lambda x: isinstance(x, str) and '@' in x,
        'resume_education': lambda x: isinstance(x, list),
        'resume_work_experience': lambda x: isinstance(x, list),
        'resume_skills': lambda x: isinstance(x, list) and len(x) > 0,
    }
    
    for field, value in fields.items():
        if field in field_validators:
            try:
                if field_validators[field](value):
                    valid_fields[field] = value
            except:
                continue  # Skip invalid fields
        else:
            # Unknown field - include if it's a non-empty string
            if isinstance(value, str) and value.strip():
                valid_fields[field] = value.strip()
    
    return valid_fields