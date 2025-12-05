# backend/models/profile.py
"""
Enhanced profile models with comprehensive validation and metadata
"""

from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
from enum import Enum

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
    # CATEGORY 1: WORK ENVIRONMENT & CULTURE (8 fields)
    # ========================================================================
    work_env_type: Optional[str] = Field(None, description="Remote/Hybrid/Onsite")
    flexibility: Optional[str] = Field(None, description="Work flexibility policies")
    working_language: Optional[List[str]] = Field(default_factory=list, description="Working languages")
    culture_keywords: Optional[List[str]] = Field(default_factory=list, description="Culture descriptors")
    engineering_culture: Optional[List[str]] = Field(default_factory=list, description="Engineering practices")
    perks: Optional[List[str]] = Field(default_factory=list, description="Company perks")
    employee_benefits: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Structured benefits (JSONB)")
    relocation_support: Optional[str] = Field(None, description="Relocation assistance")

    # ========================================================================
    # CATEGORY 2: CAREER & FUNCTIONS (2 fields)
    # ========================================================================
    career_growth: Optional[str] = Field(None, description="Career growth opportunities")
    functions: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Available roles/functions (JSONB)")

    # ========================================================================
    # CATEGORY 3: COMPENSATION (2 fields)
    # ========================================================================
    salary_ranges: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Salary data by role (JSONB)")
    compensation_competitiveness_score: Optional[float] = Field(None, description="Compensation benchmarking score")

    # ========================================================================
    # CATEGORY 4: COMPANY HEALTH & STABILITY (6 fields)
    # ========================================================================
    funding_status: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Funding rounds (JSONB)")
    recent_layoffs: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Layoff history (JSONB)")
    hiring_trends: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Hiring patterns (JSONB)")
    layoff_risk_score: Optional[float] = Field(None, description="Layoff risk assessment")
    revenue_growth_rate: Optional[str] = Field(None, description="Revenue growth trajectory")
    headcount_growth_rate: Optional[str] = Field(None, description="Headcount growth trajectory")

    # ========================================================================
    # CATEGORY 5: HIRING INTELLIGENCE (6 fields)
    # ========================================================================
    active_job_count: Optional[int] = Field(None, description="Current job openings")
    posting_frequency_30d: Optional[int] = Field(None, description="Job postings in last 30 days")
    hiring_urgency_indicators: Optional[List[str]] = Field(default_factory=list, description="Hiring urgency signals")
    recent_job_postings: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Recent job listings (JSONB)")
    hiring_intent_score: Optional[float] = Field(None, description="Hiring likelihood score")
    hiring_process: Optional[List[str]] = Field(default_factory=list, description="Interview process steps")

    # ========================================================================
    # CATEGORY 6: REVIEWS & REPUTATION (3 fields)
    # ========================================================================
    review_scores: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Review ratings (JSONB)")
    overall_sentiment: Optional[str] = Field(None, description="Overall sentiment rating")
    unique_value_props: Optional[List[str]] = Field(default_factory=list, description="Unique differentiators")

    # ========================================================================
    # CATEGORY 7: TECH & SKILLS (3 fields)
    # ========================================================================
    tech_stack: Optional[List[str]] = Field(default_factory=list, description="Technologies used")
    required_skills: List[str] = Field(default_factory=list, description="Required skills")
    skills_fingerprint: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Skill distribution (JSONB)")

    # ========================================================================
    # CATEGORY 8: DIVERSITY & INCLUSION (1 field)
    # ========================================================================
    diversity_inclusion: Optional[Dict[str, Any]] = Field(default_factory=dict, description="D&I metrics (JSONB)")

    # ========================================================================
    # CATEGORY 9: METADATA & ASSETS (7 fields)
    # ========================================================================
    confidence_scores: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Data quality scores (JSONB)")
    data_sources: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Source tracking (JSONB)")
    logo_url: Optional[str] = Field(None, description="Company logo URL")
    career_page_urls: Optional[List[str]] = Field(default_factory=list, description="Career site links")
    market_position: Optional[str] = Field(None, description="Market standing")
    competitor_intel: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Competitive landscape (JSONB)")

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
    # ESSENTIAL INFO (10 fields)
    # ========================================================================
    # Career Goal fields (4 fields - role, industry, company type, location)
    target_role: Optional[str] = Field(None, max_length=200, description="Target job title or role")
    target_industry: Optional[str] = Field(None, max_length=200, description="Target industry or sector")
    target_company_type: Optional[str] = Field(None, max_length=200, description="Preferred company size/stage: Startup, Scaleup, Mid-sized, Large, Enterprise")
    target_location: Optional[str] = Field(None, max_length=200, description="Preferred work location (city, country, or 'Remote')")

    # Other Essential fields (6 fields)
    min_salary_fulltime: Optional[int] = Field(None, ge=0, description="Minimum full-time salary per year")
    min_salary_parttime: Optional[int] = Field(None, ge=0, description="Minimum part-time hourly rate")
    availability_to_start: Optional[str] = Field(None, description="When user can start: immediately, 2_weeks, 1_month, 2_months, 3_months")
    preferred_hours_per_week: Optional[int] = Field(None, ge=0, le=168, description="Preferred weekly work hours")
    visa_sponsorship_required: Optional[str] = Field(None, max_length=10, description="Visa sponsorship requirement: yes or no")
    working_language_pref: Optional[str] = Field(None, max_length=500, description="Preferred working languages (comma-separated)")

    # ========================================================================
    # CAREER PRIORITIES (6 fields - stored as text labels in database)
    # Frontend sends numbers (1-5), backend converts to text before saving
    # ========================================================================
    purpose_culture_priority: Optional[Union[int, str]] = Field(None, description="Mission-driven work, company values")
    diversity_inclusion_priority: Optional[Union[int, str]] = Field(None, description="Diverse teams, inclusive environment")
    career_growth_priority: Optional[Union[int, str]] = Field(None, description="Learning opportunities, mentorship")
    work_life_balance_priority: Optional[Union[int, str]] = Field(None, description="Flexible hours, reasonable workload")
    tech_stack_priority: Optional[Union[int, str]] = Field(None, description="Modern technologies, cutting-edge tools")
    location_flexibility_priority: Optional[Union[int, str]] = Field(None, description="Remote work, hybrid options")

    # ========================================================================
    # SOFT SKILLS (4 fields)
    # ========================================================================
    communication_style: Optional[str] = Field(None, max_length=200, description="Self-assessed communication style")
    teamwork_leadership: Optional[str] = Field(None, max_length=200, description="Teamwork and leadership approach")
    adaptability_creativity: Optional[str] = Field(None, max_length=200, description="Adaptability and problem-solving style")
    personality_type: Optional[str] = Field(None, max_length=100, description="Personality type (e.g., MBTI)")

    # ========================================================================
    # RESUME DATA (7 fields - removed resume_city, resume_country)
    # ========================================================================
    current_role: Optional[str] = Field(None, max_length=200, description="Current or most recent job title")
    resume_full_name: Optional[str] = Field(None, max_length=100)
    resume_email: Optional[str] = Field(None, max_length=255)
    resume_education: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Array of education entries")
    resume_work_experience: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Array of work experience entries")
    resume_skills: Optional[List[str]] = Field(default_factory=list, description="Array of skills")
    resume_certifications: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Array of certifications")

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
        Calculate profile completeness score based on frontend ALL_PROFILE_FIELDS
        Total: 28 fields (Essential: 10, Career Priorities: 6, Soft Skills: 4, Resume: 7)
        """
        total_fields = 27
        filled_fields = 0

        # Essential Info (10 fields)
        # Career Goal fields (4 - role, industry, company type, location)
        if self.target_role: filled_fields += 1
        if self.target_industry: filled_fields += 1
        if self.target_company: filled_fields += 1
        if self.target_location: filled_fields += 1
        # Other Essential fields (6)
        if self.min_salary_fulltime is not None: filled_fields += 1
        if self.min_salary_parttime is not None: filled_fields += 1
        if self.availability_to_start: filled_fields += 1
        if self.preferred_hours_per_week is not None: filled_fields += 1
        if self.visa_sponsorship_required: filled_fields += 1
        if self.working_language_pref: filled_fields += 1

        # Career Priorities (6 fields)
        if self.purpose_culture_priority is not None: filled_fields += 1
        if self.diversity_inclusion_priority is not None: filled_fields += 1
        if self.career_growth_priority is not None: filled_fields += 1
        if self.work_life_balance_priority is not None: filled_fields += 1
        if self.tech_stack_priority is not None: filled_fields += 1
        if self.location_flexibility_priority is not None: filled_fields += 1

        # Soft Skills (4 fields)
        if self.communication_style: filled_fields += 1
        if self.teamwork_leadership: filled_fields += 1
        if self.adaptability_creativity: filled_fields += 1
        if self.personality_type: filled_fields += 1

        # Resume Data (7 fields - removed resume_city, resume_country)
        if self.current_role: filled_fields += 1
        if self.resume_full_name: filled_fields += 1
        if self.resume_email: filled_fields += 1
        if self.resume_education: filled_fields += 1
        if self.resume_work_experience: filled_fields += 1
        if self.resume_skills: filled_fields += 1
        if self.resume_certifications: filled_fields += 1

        return round(filled_fields / total_fields, 2)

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

    # Define field validators - only for ProfileModal fields
    field_validators = {
        # Essential fields
        'career_goal': lambda x: isinstance(x, str) and len(x) > 1,
        'min_salary_fulltime': lambda x: isinstance(x, (int, float)) and x >= 0,
        'min_salary_parttime': lambda x: isinstance(x, (int, float)) and x >= 0,
        'availability_to_start': lambda x: x in ['immediately', '2_weeks', '1_month', '2_months', '3_months'],
        'preferred_hours_per_week': lambda x: isinstance(x, (int, float)) and 0 <= x <= 168,
        'timezone': lambda x: isinstance(x, str) and len(x) > 1,
        'visa_sponsorship_required': lambda x: x in ['yes', 'no'],
        'working_language_pref': lambda x: isinstance(x, str) and len(x) > 0,
        # Career priorities (1-5 rating)
        'purpose_culture_priority': lambda x: isinstance(x, int) and 1 <= x <= 5,
        'diversity_inclusion_priority': lambda x: isinstance(x, int) and 1 <= x <= 5,
        'career_growth_priority': lambda x: isinstance(x, int) and 1 <= x <= 5,
        'work_life_balance_priority': lambda x: isinstance(x, int) and 1 <= x <= 5,
        'tech_stack_priority': lambda x: isinstance(x, int) and 1 <= x <= 5,
        'location_flexibility_priority': lambda x: isinstance(x, int) and 1 <= x <= 5,
        # Soft skills
        'communication_style': lambda x: isinstance(x, str) and len(x) > 1,
        'teamwork_leadership': lambda x: isinstance(x, str) and len(x) > 1,
        'adaptability_creativity': lambda x: isinstance(x, str) and len(x) > 1,
        'personality_type': lambda x: isinstance(x, str) and len(x) > 1,
        # Resume fields
        'resume_full_name': lambda x: isinstance(x, str) and len(x) > 1,
        'resume_email': lambda x: isinstance(x, str) and '@' in x,
        'resume_city': lambda x: isinstance(x, str) and len(x) > 1,
        'resume_country': lambda x: isinstance(x, str) and len(x) > 1,
        'resume_education': lambda x: isinstance(x, list),
        'resume_work_experience': lambda x: isinstance(x, list),
        'resume_skills': lambda x: isinstance(x, list) and len(x) > 0,
        'resume_certifications': lambda x: isinstance(x, list)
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