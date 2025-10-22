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
    """Enhanced company information model"""
    name: str = Field(..., min_length=1)
    industry: Optional[str] = None
    location: Optional[str] = None
    company_type: Optional[str] = None
    size: Optional[str] = None
    description: Optional[str] = None
    website: Optional[str] = None
    founded: Optional[int] = None
    employees: Optional[str] = None
    
    # Enhanced fields
    gics_code: Optional[str] = None
    product_or_technology_area: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    
    # Matching metadata
    relevance_score: Optional[float] = Field(default=0.0, ge=0.0, le=1.0)
    match_reasons: List[str] = Field(default_factory=list)
    insights: List[str] = Field(default_factory=list)
    search_strategy: Optional[str] = None
    strategy_weight: Optional[float] = None

class UserProfile(BaseModel):
    """Comprehensive user profile model"""
    # Basic information
    name: Optional[str] = Field(None, max_length=100)
    current_role: Optional[str] = Field(None, max_length=200)
    career_goal: Optional[str] = Field(None, max_length=200)

    # Experience and skills
    years_experience: Optional[int] = Field(None, ge=0, le=50)
    skills: List[str] = Field(default_factory=list)
    education: Optional[str] = Field(None, max_length=200)

    # Preferences
    location: Optional[str] = Field(None, max_length=100)
    work_preferences: Optional[str] = None
    target_industry: Optional[str] = Field(None, max_length=100)
    target_company_type: Optional[str] = None

    # Career Priorities (1-5 rating scale)
    purpose_culture_priority: Optional[int] = Field(None, ge=1, le=5)
    diversity_inclusion_priority: Optional[int] = Field(None, ge=1, le=5)
    career_growth_priority: Optional[int] = Field(None, ge=1, le=5)
    work_life_balance_priority: Optional[int] = Field(None, ge=1, le=5)
    tech_stack_priority: Optional[int] = Field(None, ge=1, le=5)
    location_flexibility_priority: Optional[int] = Field(None, ge=1, le=5)

    # Current context
    company: Optional[str] = Field(None, max_length=200)

    # Metadata
    profile_completeness: Optional[float] = Field(default=0.0, ge=0.0, le=1.0)
    last_updated: Optional[datetime] = Field(default_factory=datetime.now)
    confidence_scores: Dict[str, float] = Field(default_factory=dict)
    
    @validator('skills')
    def validate_skills(cls, v):
        """Clean and validate skills list"""
        if v:
            return [skill.strip() for skill in v if skill and skill.strip()]
        return []
    
    @validator('years_experience')
    def validate_experience(cls, v):
        """Validate years of experience"""
        if v is not None and (v < 0 or v > 50):
            raise ValueError("Years of experience must be between 0 and 50")
        return v
    
    def calculate_completeness(self) -> float:
        """Calculate profile completeness score"""
        total_fields = 8  # Key fields for completeness
        filled_fields = 0
        
        if self.name: filled_fields += 1
        if self.current_role: filled_fields += 1
        if self.career_goal: filled_fields += 1
        if self.years_experience is not None: filled_fields += 1
        if self.skills: filled_fields += 1
        if self.location: filled_fields += 1
        if self.work_preferences: filled_fields += 1
        if self.target_industry: filled_fields += 1
        
        return filled_fields / total_fields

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
    """Merge new profile data with existing profile"""
    
    profile_dict = existing.dict()
    
    # Merge fields with conflict resolution
    for field, value in new_data.items():
        if value is None or value == "":
            continue
            
        if field == 'skills':
            # Merge skills lists
            existing_skills = set(profile_dict.get('skills', []))
            new_skills = set(value if isinstance(value, list) else [value])
            profile_dict['skills'] = list(existing_skills | new_skills)
        else:
            # Override other fields
            profile_dict[field] = value
    
    profile_dict['last_updated'] = datetime.now()
    
    # Recalculate completeness
    temp_profile = UserProfile(**profile_dict)
    profile_dict['profile_completeness'] = temp_profile.calculate_completeness()
    
    return UserProfile(**profile_dict)

def validate_extraction_fields(fields: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and clean extraction fields"""
    
    valid_fields = {}
    
    # Define field validators
    field_validators = {
        'target_industry': lambda x: isinstance(x, str) and len(x) > 1,
        'location': lambda x: isinstance(x, str) and len(x) > 1,
        'target_company_type': lambda x: x in [t.value for t in CompanyType],
        'company': lambda x: isinstance(x, str) and len(x) > 1,
        'current_role': lambda x: isinstance(x, str) and len(x) > 1,
        'career_goal': lambda x: isinstance(x, str) and len(x) > 1,
        'years_experience': lambda x: isinstance(x, (int, float)) and 0 <= x <= 50,
        'skills': lambda x: isinstance(x, list) and len(x) > 0,
        'work_preferences': lambda x: x in [p.value for p in WorkPreference]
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