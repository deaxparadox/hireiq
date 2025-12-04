# backend/models/portfolio_schemas.py

from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from enum import Enum

class PortfolioTemplate(str, Enum):
    """Predefined portfolio templates for common professions"""
    ENGINEER = "engineer_profile"
    DESIGNER = "designer_profile"
    MANAGER = "manager_profile"
    LAWYER = "lawyer_profile"
    MARKETER = "marketer_profile"
    ANALYST = "analyst_profile"
    CONSULTANT = "consultant_profile"
    RESEARCHER = "researcher_profile"
    TEACHER = "teacher_profile"
    HEALTHCARE = "healthcare_profile"
    SALES = "sales_profile"
    FINANCE = "finance_profile"
    DYNAMIC = "dynamic_profile"  # Fallback for unknown roles

class PortfolioSection(BaseModel):
    """Individual section in the portfolio"""
    title: str  # e.g., "Technical Skills", "Professional Experience"
    fields: List[str]  # Profile field keys to display
    text: Optional[str] = None  # Optional narrative for this section
    layout: str = "list"  # "list", "grid", "narrative", "badges", "table", "matrix", "dna", "assets", "path"
    priority: int = 0  # Display order priority
    icon: Optional[str] = None  # Optional icon identifier
    data: Optional[Dict[str, Any]] = None  # Generated data for strategic sections

class PortfolioRequest(BaseModel):
    """Request model for portfolio generation"""
    profile_data: Dict[str, Any]  # Complete profile data
    session_id: Optional[str] = None
    include_narrative: bool = True
    template_override: Optional[str] = None  # Force specific template

class PortfolioResponse(BaseModel):
    """Response model for portfolio generation"""
    template: str = "dynamic_profile"  # Template identifier (default to dynamic)
    persona: str = "Professional"  # Detected persona/profession (default fallback)
    professional_summary: str = ""  # Main narrative/summary
    sections: List[PortfolioSection] = []  # Ordered sections
    field_order: List[str] = []  # Global field priority
    metadata: Dict[str, Any] = {}  # Additional metadata
    confidence: float = 0.0  # Confidence in persona detection
    
class FieldMapping(BaseModel):
    """Maps database fields to display labels"""
    field_key: str
    display_label: str
    field_type: str  # "text", "list", "date", "url", etc.
    format_hint: Optional[str] = None  # How to format display

# Field display mappings - NEW 27 FIELDS (aligned with UserProfile in models/profile.py)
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

# Template-specific default sections configuration
TEMPLATE_SECTIONS = {
    "engineer_profile": [
        {"title": "Technical Expertise", "fields": ["skills", "certifications", "languages"], "layout": "badges", "priority": 1},
        {"title": "Professional Experience", "fields": ["current_role", "current_company", "years_experience"], "layout": "list", "priority": 2},
        {"title": "Projects & Portfolio", "fields": ["project_experience", "portfolio_links", "published_works"], "layout": "narrative", "priority": 3},
        {"title": "Career Objectives", "fields": ["target_role", "target_industry"], "layout": "narrative", "priority": 4},
    ],
    "designer_profile": [
        {"title": "Creative Portfolio", "fields": ["portfolio_links", "project_experience"], "layout": "grid", "priority": 1},
        {"title": "Design Skills", "fields": ["skills", "adaptability_creativity"], "layout": "badges", "priority": 2},
        {"title": "Professional Background", "fields": ["current_role", "current_company", "years_experience"], "layout": "list", "priority": 3},
        {"title": "Career Vision", "fields": ["target_role", "interests_hobbies"], "layout": "narrative", "priority": 4},
    ],
    "manager_profile": [
        {"title": "Leadership Experience", "fields": ["current_role", "teamwork_leadership", "years_experience"], "layout": "narrative", "priority": 1},
        {"title": "Management Skills", "fields": ["communication_style", "problem_solving_approach", "work_style"], "layout": "list", "priority": 2},
        {"title": "Project Achievements", "fields": ["project_experience", "achievements"], "layout": "narrative", "priority": 3},
        {"title": "Strategic Goals", "fields": ["target_role", "motivation_drivers"], "layout": "narrative", "priority": 4},
    ],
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