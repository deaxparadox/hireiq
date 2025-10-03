# backend/graph/nodes/search_config.py
"""
Centralized configuration for search functionality.
Extracted from search.py to reduce file size and improve maintainability.
"""

# ============================================
# SEARCH CONFIGURATION
# ============================================

# Maximum companies to return per search
MAX_COMPANIES_PER_SEARCH = 10

# 8-Category Company Display Score Configuration
COMPANY_DISPLAY_FIELDS = [
    'response_quality_score', 
    'application_ease_score',
    'candidate_respect_score',
    'fair_treatment_score',
    'communication_score',
    'response_time_score',
    'flexibility',
    'working_language'
]

# 8-Category Company Display Weights
COMPANY_CATEGORY_WEIGHTS = {
    'application_experience': {
        'application_ease_score': 0.25,
        'response_quality_score': 0.25,
        'response_time_score': 0.25,
        'communication_score': 0.25
    },
    'interview_experience': {
        'fair_treatment_score': 0.5,
        'communication_score': 0.5
    },
    'compensation_benefits': 1.0,
    'job_stability': 1.0,
    'career_growth': 1.0,
    'company_reputation': 1.0,
    'work_life_balance': {
        'work_env_type': 0.7,
        'flexibility': 0.3
    },
    'working_language': 1.0
}

# Industry-based categorical baselines for LLM-generated companies
INDUSTRY_CATEGORY_BASELINES = {
    'technology': {
        'response_quality_score': 4.0,
        'application_ease_score': 3.8,
        'candidate_respect_score': 4.1,
        'fair_treatment_score': 4.0,
        'communication_score': 4.3,
        'response_time_score': 4.1,
        'flexibility': 'high',
        'working_language': 'English'
    },
    'finance': {
        'response_quality_score': 4.2,
        'application_ease_score': 3.5,
        'candidate_respect_score': 3.9,
        'fair_treatment_score': 4.1,
        'communication_score': 4.0,
        'response_time_score': 3.6,
        'flexibility': 'medium',
        'working_language': 'English'
    },
    'healthcare': {
        'response_quality_score': 3.9,
        'application_ease_score': 3.4,
        'candidate_respect_score': 4.2,
        'fair_treatment_score': 4.3,
        'communication_score': 3.8,
        'response_time_score': 3.5,
        'flexibility': 'medium',
        'working_language': 'English'
    },
    'default': {
        'response_quality_score': 3.8,
        'application_ease_score': 3.6,
        'candidate_respect_score': 3.8,
        'fair_treatment_score': 3.9,
        'communication_score': 3.7,
        'response_time_score': 3.6,
        'flexibility': 'medium',
        'working_language': 'English'
    }
}

# ============================================
# MULTI-DIMENSIONAL SCORING SYSTEM
# ============================================

# 14-dimensional scoring weights for personalized company matching
DIMENSION_SCORING_WEIGHTS = {
    "industry_alignment": 0.18,
    "compensation_package": 0.12,
    "work_life_balance": 0.10,
    "location_flexibility": 0.09,
    "career_growth": 0.08,
    "company_stability": 0.08,
    "tech_stack": 0.07,
    "purpose_culture": 0.07,
    "diversity_inclusion": 0.06,
    "leadership_management": 0.05,
    "client_base_projects": 0.05,
    "reputation": 0.04,
    "role_fit": 0.04,
    "team_dynamics": 0.02
}

# Scoring algorithm configurations
SCORING_CONFIG = {
    "base_score": 0.5,
    "dimension_boost": 0.8,
    "confidence_weight": 0.3,
    "profile_alignment_bonus": 0.15,
    "multi_dimension_bonus": 0.1,
    "freshness_decay": 0.95
}

# Company matching thresholds
MATCHING_THRESHOLDS = {
    "excellent_match": 0.85,
    "good_match": 0.70,
    "decent_match": 0.55,
    "poor_match": 0.40,
    "minimum_relevance": 0.25
}

# ============================================
# DIMENSION SCORING CONFIGURATIONS
# ============================================

# Data-driven configuration for each dimension
# This replaces 14 separate hardcoded functions with a single configurable system
DIMENSION_SCORING_CONFIG = {
    "industry_alignment": {
        "company_fields": ["industry", "description"],
        "profile_fields": ["current_industry", "target_industry"],
        "match_bonus": 0.3,
        "partial_match_bonus": 0.2,
        "description_match_bonus": 0.1
    },
    "compensation_package": {
        "company_fields": ["name", "description"],
        "positive_indicators": ["unicorn", "well-funded", "series", "ipo", "public", "enterprise", "faang", "big tech"],
        "indicator_bonus": 0.3,
        "equity_indicators": ["startup", "early-stage", "growth", "scale-up"],
        "equity_bonus": 0.2
    },
    "work_life_balance": {
        "company_fields": ["description"],
        "positive_indicators": ["work-life", "flexible", "balance", "wellness", "mental health", "benefits", "pto"],
        "indicator_bonus": 0.3,
        "size_bonus_large": 0.1,
        "size_bonus_medium": 0.05,
        "known_good_companies": ["atlassian", "salesforce", "microsoft", "google", "netflix"],
        "known_company_bonus": 0.2
    },
    "location_flexibility": {
        "company_fields": ["description", "name"],
        "remote_indicators": ["remote", "distributed", "work from anywhere", "location independent", "hybrid", "flexible location"],
        "remote_bonus": 0.4,
        "tech_company_bonus": 0.1,
        "global_bonus": 0.1
    },
    "career_growth": {
        "company_fields": ["description", "size"],
        "growth_indicators": ["career", "growth", "development", "learning", "advancement", "promotion", "mentorship"],
        "indicator_bonus": 0.3,
        "fast_growing_indicators": ["fast-growing", "scaling", "expanding", "series", "unicorn"],
        "fast_growing_bonus": 0.2,
        "size_bonus": 0.1
    },
    "company_stability": {
        "company_fields": ["description"],
        "stability_indicators": ["established", "profitable", "public", "funded", "series", "stable", "secure"],
        "indicator_bonus": 0.3,
        "age_bonus_10plus": 0.2,
        "age_bonus_5plus": 0.1
    },
    "tech_stack": {
        "company_fields": ["description", "name"],
        "profile_fields": ["skills"],
        "tech_indicators": ["python", "javascript", "react", "ai", "ml", "cloud", "aws", "docker", "kubernetes"],
        "skill_match_bonus": 0.1,
        "modern_indicators": ["modern", "cutting-edge", "latest", "innovative", "tech stack"],
        "modern_bonus": 0.2
    },
    "purpose_culture": {
        "company_fields": ["description"],
        "purpose_indicators": ["mission", "purpose", "impact", "social", "sustainability", "environment", "community"],
        "indicator_bonus": 0.3,
        "purpose_companies": ["b-corp", "benefit corp", "social impact", "nonprofit"],
        "purpose_company_bonus": 0.2
    },
    "diversity_inclusion": {
        "company_fields": ["description", "size"],
        "di_indicators": ["diverse", "inclusion", "equity", "belonging", "equal opportunity", "inclusive"],
        "indicator_bonus": 0.3,
        "size_bonus": 0.1
    },
    "leadership_management": {
        "company_fields": ["description", "size"],
        "leadership_indicators": ["leadership", "management", "mentorship", "coaching", "supportive"],
        "indicator_bonus": 0.3,
        "size_bonus": 0.1
    },
    "client_base_projects": {
        "company_fields": ["description", "industry"],
        "project_indicators": ["enterprise", "fortune", "global", "innovative", "cutting-edge", "complex"],
        "indicator_bonus": 0.3,
        "consulting_indicators": ["consulting", "agency", "services"],
        "consulting_bonus": 0.2
    },
    "reputation": {
        "company_fields": ["description", "name"],
        "reputation_indicators": ["award", "recognized", "leading", "top", "best", "prestigious"],
        "indicator_bonus": 0.3,
        "well_known_companies": ["google", "microsoft", "amazon", "apple", "meta", "netflix", "uber", "airbnb"],
        "well_known_bonus": 0.2
    },
    "role_fit": {
        "company_fields": ["description"],
        "profile_fields": ["target_role", "skills"],
        "role_match_bonus": 0.3,
        "skill_match_bonus_per": 0.1,
        "max_skill_matches": 3
    },
    "team_dynamics": {
        "company_fields": ["description", "size"],
        "team_indicators": ["collaborative", "team", "culture", "agile", "cross-functional"],
        "indicator_bonus": 0.3,
        "medium_size_bonus": 0.1
    }
}

# ============================================
# SEARCH STRATEGIES
# ============================================

# Search strategy configuration with weights and timeouts
SEARCH_STRATEGIES = {
    "exact_match": {"weight": 1.0, "timeout": 5.0, "enabled": True},
    "fuzzy_match": {"weight": 0.8, "timeout": 7.0, "enabled": True},
    "semantic_search": {"weight": 0.9, "timeout": 10.0, "enabled": True},
    "broad_search": {"weight": 0.6, "timeout": 5.0, "enabled": False}  # Disabled by default
}

# Performance thresholds
PERFORMANCE_THRESHOLDS = {
    "fast_response": 2.0,
    "acceptable_response": 5.0,
    "slow_response": 10.0
}

# ============================================
# LLM GENERATION CONFIGURATION
# ============================================

# Base prompt template for LLM company generation
LLM_GENERATION_BASE_PROMPT = """Generate {limit} real companies that are specifically relevant to {industry}{location_text}.{location_constraint}{primary_constraint}{professional_context}{context_text}

Requirements:
1. FIRST AND MOST IMPORTANT: STRICTLY respect the location constraint above - NO EXCEPTIONS{location_verify}
2. MUST be real, currently operating companies
3. MUST be specifically relevant to {industry} field/industry (not random companies)
4. If {industry} is an academic field (like "product design", "physics", "engineering"), find companies that:
   - Hire people with that background
   - Work in that field
   - Are known for that specialization
5. STRICTLY respect the company size/type constraint above
6. Consider the user's professional background when selecting relevant companies
7. Diverse locations if no location specified{exclusions_text}

For each company provide EXACTLY this JSON structure (PHASE 2 ENHANCEMENT - now includes rich structured parameters):
{{
  "name": "Exact Company Name", 
  "industry": "{industry}",
  "location": "City, Country",
  "company_type": "private" or "public",
  "size": "startup" or "small" or "medium" or "large" or "enterprise",
  "employee_count": 50,
  "description": "Brief 1-2 sentence description",
  "website": "https://company.com",
  "tech_stack": ["technology1", "technology2", "technology3"],
  "required_skills": ["skill1", "skill2", "skill3"],
  "seniority_level": "junior/mid/senior",
  "experience_range": "2-5 years",
  "funding_status": {{"stage": "series-a/series-b/bootstrap", "amount": "funding amount if known"}},
  "employee_benefits": ["benefit1", "benefit2"],
  "work_arrangement": "remote/hybrid/onsite",
  "founded": 2020
}}

CRITICAL DATA TYPE REQUIREMENTS:
- "size" MUST be exactly one word: startup, small, medium, large, or enterprise (NO ARRAYS/LISTS)
- "employee_count" MUST be a number representing approximate headcount
- "company_type" MUST be a single string: private or public (NO ARRAYS/LISTS)
- "location" MUST be a single string: "City, Country" format (NO ARRAYS/LISTS)

IMPORTANT: 
- Do NOT include match_reasons, relevance_score, or any other fields
- Match reasons will be generated separately by our matching system
- Return ONLY a JSON array of {limit} companies with ALL the structured fields above for rich matching."""

# Company type constraints for LLM prompts
COMPANY_TYPE_CONSTRAINTS = {
    "startup": "\n\nCONSTRAINT: ONLY STARTUPS/EARLY-STAGE COMPANIES\nInclude: Early-stage companies, startups, small innovative firms\nExclude: Large corporations, public companies, established enterprises",
    "scaleup": "\n\nCONSTRAINT: ONLY SCALEUPS\nInclude: Fast-growing companies beyond startup stage but not yet enterprise\nExclude: Early startups and large established companies",
    "large": "\n\nCONSTRAINT: ONLY LARGE COMPANIES\nInclude: Established corporations, large enterprises, public companies\nExclude: Startups and small companies",
    "mid": "\n\nCONSTRAINT: ONLY MID-SIZED COMPANIES\nInclude: Medium-sized companies, established firms that are not huge corporations\nExclude: Early startups and massive enterprises\nFocus on: Professional services, specialized firms, regional leaders",
    "small": "\n\nCONSTRAINT: ONLY SMALL COMPANIES\nInclude: Small established firms, boutique companies, specialized small businesses\nExclude: Large corporations and enterprises"
}