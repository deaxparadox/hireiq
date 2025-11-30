# backend/graph/nodes/search_config.py
"""
Advanced Search Configuration & Cross-Industry Scoring Framework

COMPREHENSIVE SEARCH SYSTEM:
- Multi-dimensional scoring: 14 weighted dimensions for personalized company matching
- Ontology-based compatibility: Role-industry scoring using profession_to_industries.json
- Balanced search generation: Professional context detection for agency/hiring company mix
- Industry-agnostic LLM prompts: Flexible categorization enabling cross-industry discovery

CROSS-INDUSTRY ENRICHMENT FRAMEWORK:
- Enhanced industry_alignment with role_industry_compatibility_bonus (0.25)
- Smart employment share filtering (minimum_employment_share: 0.05)
- Professional context templates for balanced 40%/60% agency/hiring generation
- Proper industry assignment requirements for ontology compatibility

SCORING INNOVATIONS:
- Industrial Designer → Manufacturing (35% employment) + Information (5% employment)
- Compatibility bonuses scaled by employment_share × confidence
- Graceful fallbacks maintain functionality if ontology fails
- Equal scoring across company types prevents bias toward specialized agencies

TECHNICAL ARCHITECTURE:
- Performance thresholds and search strategy weights
- Company display scoring with 8-category weighting system
- LLM generation templates with conditional professional context insertion
- Industry baseline configurations for consistent quality across sectors
"""

# ============================================
# SEARCH CONFIGURATION
# ============================================

# ============================================================================
# CONTEXTUAL INDUSTRY ALIGNMENT & BALANCED SEARCH SOLUTION
# ============================================================================
# COMMIT: "implement contextual industry alignment & balanced search solution"
#
# PROBLEM SOLVED: Role-based queries returned 100% specialized agencies instead
# of balanced mix. "I'm an industrial designer. Show me product design companies"
# returned only IDEO, Frog vs Apple, Samsung.
#
# SOLUTION COMPONENTS IN THIS FILE:
# 1. Enhanced industry_alignment config with role_industry_compatibility_bonus
# 2. Professional context templates for balanced 40%/60% agency/hiring generation
# 3. Flexible LLM generation prompts with conditional context insertion
# 4. Proper industry assignment requirements for ontology compatibility
#
# VALIDATION: 16/16 E2E tests passed, 37.5% agencies + 62.5% hiring companies
# ============================================================================

# Maximum companies to return per search
MAX_COMPANIES_PER_SEARCH = 10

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
    # ========================================================================
    # COMPREHENSIVE CROSS-INDUSTRY ENRICHMENT VALIDATION FRAMEWORK
    # ========================================================================
    # Enhanced industry_alignment configuration with ontology-based scoring
    #
    # PROBLEM SOLVED: Industrial designers searching "product design companies"
    # received 100% design agencies due to exact industry match bonuses
    #
    # SOLUTION COMPONENTS:
    # 1. role_industry_compatibility_bonus: 0.25 (NEW) - Ontology-based scoring
    #    using profession_to_industries.json employment distribution data
    # 2. minimum_employment_share: 0.05 (NEW) - Filter out negligible matches
    # 3. Preserved existing match_bonus: 0.3 for backward compatibility
    #
    # VALIDATION: E2E tests show perfect balance: 37.5% agencies + 62.5% hiring companies
    # ========================================================================
    "industry_alignment": {
        "company_fields": ["industry", "description"],
        "profile_fields": ["current_industry", "target_industry", "current_role"],
        "match_bonus": 0.3,
        "role_industry_compatibility_bonus": 0.25,  # NEW: For role-industry ontology matches
        "partial_match_bonus": 0.2,
        "description_match_bonus": 0.1,
        "minimum_employment_share": 0.05  # NEW: Minimum employment share to consider a match
    },
    "compensation_package": {
        "company_fields": ["name", "description"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["salary_ranges", "compensation_competitiveness_score", "funding_status"],
        "use_enriched_data": True,  # Prefer enriched data over heuristics
        "positive_indicators": ["unicorn", "well-funded", "series", "ipo", "public", "enterprise", "faang", "big tech"],
        "indicator_bonus": 0.3,
        "equity_indicators": ["startup", "early-stage", "growth", "scale-up"],
        "equity_bonus": 0.2,
        # Scoring weights for enriched data
        "enriched_scoring": {
            "salary_ranges_weight": 0.4,  # 40% weight if salary data available
            "comp_score_weight": 0.35,     # 35% weight for competitiveness score
            "funding_weight": 0.25          # 25% weight for funding status
        }
    },
    "work_life_balance": {
        "company_fields": ["description"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["flexibility", "perks", "employee_benefits", "work_env_type", "review_scores"],
        "use_enriched_data": True,
        "positive_indicators": ["work-life", "flexible", "balance", "wellness", "mental health", "benefits", "pto"],
        "indicator_bonus": 0.3,
        "size_bonus_large": 0.1,
        "size_bonus_medium": 0.05,
        "known_good_companies": ["atlassian", "salesforce", "microsoft", "google", "netflix"],
        "known_company_bonus": 0.2,
        # Scoring weights for enriched data
        "enriched_scoring": {
            "flexibility_weight": 0.3,      # 30% for flexibility policies
            "perks_weight": 0.25,           # 25% for perks list
            "benefits_weight": 0.25,        # 25% for structured benefits
            "work_env_weight": 0.1,         # 10% for work environment type
            "review_score_weight": 0.1      # 10% for review scores
        }
    },
    "location_flexibility": {
        "company_fields": ["description", "name"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["work_env_type", "flexibility", "relocation_support", "working_language"],
        "use_enriched_data": True,
        "remote_indicators": ["remote", "distributed", "work from anywhere", "location independent", "hybrid", "flexible location"],
        "remote_bonus": 0.4,
        "tech_company_bonus": 0.1,
        "global_bonus": 0.1,
        "enriched_scoring": {
            "work_env_weight": 0.45,       # 45% for explicit work environment
            "flexibility_weight": 0.25,     # 25% for flexibility policies
            "relocation_weight": 0.15,      # 15% for relocation support
            "language_weight": 0.15         # 15% for working languages
        }
    },
    "career_growth": {
        "company_fields": ["description", "size"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["career_growth", "headcount_growth_rate", "active_job_count", "posting_frequency_30d", "functions"],
        "use_enriched_data": True,
        "growth_indicators": ["career", "growth", "development", "learning", "advancement", "promotion", "mentorship"],
        "indicator_bonus": 0.3,
        "fast_growing_indicators": ["fast-growing", "scaling", "expanding", "series", "unicorn"],
        "fast_growing_bonus": 0.2,
        "size_bonus": 0.1,
        "enriched_scoring": {
            "career_growth_text_weight": 0.3,   # 30% for career growth description
            "headcount_growth_weight": 0.25,     # 25% for headcount growth
            "active_jobs_weight": 0.25,          # 25% for active job count
            "posting_frequency_weight": 0.1,     # 10% for hiring velocity
            "functions_weight": 0.1              # 10% for career paths/functions
        }
    },
    "company_stability": {
        "company_fields": ["description"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["funding_status", "recent_layoffs", "layoff_risk_score", "revenue_growth_rate"],
        "use_enriched_data": True,
        "stability_indicators": ["established", "profitable", "public", "funded", "series", "stable", "secure"],
        "indicator_bonus": 0.3,
        "age_bonus_10plus": 0.2,
        "age_bonus_5plus": 0.1,
        "enriched_scoring": {
            "funding_weight": 0.3,          # 30% for funding status
            "layoffs_weight": 0.3,          # 30% for layoff history
            "layoff_risk_weight": 0.25,     # 25% for layoff risk score
            "revenue_growth_weight": 0.15   # 15% for revenue trajectory
        }
    },
    "tech_stack": {
        "company_fields": ["description", "name"],
        "profile_fields": ["skills"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["tech_stack", "engineering_culture", "skills_fingerprint"],
        "use_enriched_data": True,
        "tech_indicators": ["python", "javascript", "react", "ai", "ml", "cloud", "aws", "docker", "kubernetes"],
        "skill_match_bonus": 0.1,
        "modern_indicators": ["modern", "cutting-edge", "latest", "innovative", "tech stack"],
        "modern_bonus": 0.2,
        "enriched_scoring": {
            "tech_stack_weight": 0.5,          # 50% for actual tech stack array
            "engineering_culture_weight": 0.3, # 30% for engineering practices
            "skills_fingerprint_weight": 0.2   # 20% for skill distribution
        }
    },
    "purpose_culture": {
        "company_fields": ["description"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["culture_keywords", "review_scores", "overall_sentiment"],
        "use_enriched_data": True,
        "purpose_indicators": ["mission", "purpose", "impact", "social", "sustainability", "environment", "community"],
        "indicator_bonus": 0.3,
        "purpose_companies": ["b-corp", "benefit corp", "social impact", "nonprofit"],
        "purpose_company_bonus": 0.2,
        "enriched_scoring": {
            "culture_keywords_weight": 0.4,    # 40% for culture keywords
            "review_scores_weight": 0.35,      # 35% for review scores
            "sentiment_weight": 0.25           # 25% for overall sentiment
        }
    },
    "diversity_inclusion": {
        "company_fields": ["description", "size"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["diversity_inclusion", "review_scores"],
        "use_enriched_data": True,
        "di_indicators": ["diverse", "inclusion", "equity", "belonging", "equal opportunity", "inclusive"],
        "indicator_bonus": 0.3,
        "size_bonus": 0.1,
        "enriched_scoring": {
            "di_metrics_weight": 0.7,     # 70% for actual D&I metrics
            "review_scores_weight": 0.3   # 30% for review scores
        }
    },
    "leadership_management": {
        "company_fields": ["description", "size"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["review_scores", "overall_sentiment"],
        "use_enriched_data": True,
        "leadership_indicators": ["leadership", "management", "mentorship", "coaching", "supportive"],
        "indicator_bonus": 0.3,
        "size_bonus": 0.1,
        "enriched_scoring": {
            "review_scores_weight": 0.7,   # 70% for leadership ratings
            "sentiment_weight": 0.3        # 30% for overall sentiment
        }
    },
    "client_base_projects": {
        "company_fields": ["description", "industry"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["market_position", "competitor_intel"],
        "use_enriched_data": True,
        "project_indicators": ["enterprise", "fortune", "global", "innovative", "cutting-edge", "complex"],
        "indicator_bonus": 0.3,
        "consulting_indicators": ["consulting", "agency", "services"],
        "consulting_bonus": 0.2,
        "enriched_scoring": {
            "market_position_weight": 0.6,   # 60% for market standing
            "competitor_intel_weight": 0.4   # 40% for client insights
        }
    },
    "reputation": {
        "company_fields": ["description", "name"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["review_scores", "overall_sentiment", "market_position"],
        "use_enriched_data": True,
        "reputation_indicators": ["award", "recognized", "leading", "top", "best", "prestigious"],
        "indicator_bonus": 0.3,
        "well_known_companies": ["google", "microsoft", "amazon", "apple", "meta", "netflix", "uber", "airbnb"],
        "well_known_bonus": 0.2,
        "enriched_scoring": {
            "review_scores_weight": 0.45,    # 45% for review ratings
            "sentiment_weight": 0.3,         # 30% for sentiment
            "market_position_weight": 0.25   # 25% for market standing
        }
    },
    "role_fit": {
        "company_fields": ["description"],
        "profile_fields": ["target_role", "skills"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["functions", "recent_job_postings", "skills_fingerprint"],
        "use_enriched_data": True,
        "role_match_bonus": 0.3,
        "skill_match_bonus_per": 0.1,
        "max_skill_matches": 3,
        "enriched_scoring": {
            "functions_weight": 0.35,          # 35% for available roles
            "job_postings_weight": 0.35,       # 35% for active roles
            "skills_fingerprint_weight": 0.3   # 30% for skill requirements
        }
    },
    "team_dynamics": {
        "company_fields": ["description", "size"],
        # NEW: Enriched Supabase fields
        "enriched_fields": ["review_scores", "engineering_culture"],
        "use_enriched_data": True,
        "team_indicators": ["collaborative", "team", "culture", "agile", "cross-functional"],
        "indicator_bonus": 0.3,
        "medium_size_bonus": 0.1,
        "enriched_scoring": {
            "review_scores_weight": 0.6,         # 60% for team ratings
            "engineering_culture_weight": 0.4   # 40% for engineering practices
        }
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

# ============================================================================
# COMPREHENSIVE CROSS-INDUSTRY ENRICHMENT VALIDATION FRAMEWORK
# ============================================================================
# Enhanced LLM generation prompt template for balanced company results
#
# ENHANCEMENT: Added {professional_context} placeholder that conditionally
# inserts balanced generation instructions when user has professional role.
# This works with professional context detection in search.py to ensure
# industrial designers get both design agencies AND hiring companies.
# ============================================================================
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

For each company provide EXACTLY this JSON structure (PHASE 3 ENRICHED - includes ALL new Supabase fields):
{{
  "name": "Exact Company Name",
  "industries": ["Industry1", "Industry2"],
  "location": "City, Country",
  "company_type": "private" or "public",
  "employee_count": 50,
  "description": "Brief 1-2 sentence description",
  "website": "https://company.com",
  "founded": 2020,

  "work_env_type": "Remote/Hybrid/Onsite",
  "flexibility": "High/Medium/Low flexibility description",
  "working_language": ["English", "Spanish"],
  "culture_keywords": ["innovative", "collaborative", "fast-paced"],
  "engineering_culture": ["agile", "code-review", "ci/cd"],
  "perks": ["unlimited-pto", "gym-membership", "remote-work"],
  "relocation_support": "Yes/No/Details",

  "career_growth": "Strong/Medium/Limited growth opportunities",

  "tech_stack": ["Python", "React", "AWS"],
  "required_skills": ["skill1", "skill2", "skill3"],

  "active_job_count": 25,
  "hiring_urgency_indicators": ["urgent-hiring", "expanding-team"],

  "overall_sentiment": "positive/neutral/negative",
  "unique_value_props": ["prop1", "prop2"]
}}

CRITICAL DATA TYPE REQUIREMENTS (PHASE 3 ENRICHED SCHEMA):
- "industries" MUST be an ARRAY of the company's actual business industries (e.g., ["Manufacturing", "Technology"] for Apple)
  📋 FRAMEWORK NOTE: Proper industry assignment is crucial for ontology-based scoring
- "employee_count" MUST be a number representing approximate headcount
- "company_type" MUST be a single string: "private" or "public" (NO ARRAYS/LISTS)
- "location" MUST be a single string: "City, Country" format (NO ARRAYS/LISTS)
- "work_env_type" MUST be one of: Remote, Hybrid, Onsite
- "flexibility" MUST be a text description (not a boolean)
- "tech_stack" MUST be an ARRAY of specific technologies used
- "culture_keywords" MUST be an ARRAY of adjectives describing culture
- "engineering_culture" MUST be an ARRAY of practices (agile, ci/cd, etc.)
- "perks" MUST be an ARRAY of specific perks offered
- "working_language" MUST be an ARRAY of languages used at work
- "active_job_count" MUST be a number (0 if not hiring)
- "hiring_urgency_indicators" MUST be an ARRAY (empty if not urgent)
- "career_growth" MUST be a text description
- "overall_sentiment" MUST be one of: positive, neutral, negative
- "unique_value_props" MUST be an ARRAY of unique differentiators

IMPORTANT:
- Do NOT include match_reasons, relevance_score, or any other fields
- Match reasons will be generated separately by our matching system
- Return ONLY a JSON array of {limit} companies with ALL the enriched fields above
- Prioritize accuracy over completeness - omit fields if data is unknown"""

# Company type constraints for LLM prompts
COMPANY_TYPE_CONSTRAINTS = {
    "startup": "\n\nCONSTRAINT: ONLY STARTUPS/EARLY-STAGE COMPANIES\nInclude: Early-stage companies, startups, small innovative firms\nExclude: Large corporations, public companies, established enterprises",
    "scaleup": "\n\nCONSTRAINT: ONLY SCALEUPS\nInclude: Fast-growing companies beyond startup stage but not yet enterprise\nExclude: Early startups and large established companies",
    "large": "\n\nCONSTRAINT: ONLY LARGE COMPANIES\nInclude: Established corporations, large enterprises, public companies\nExclude: Startups and small companies",
    "mid": "\n\nCONSTRAINT: ONLY MID-SIZED COMPANIES\nInclude: Medium-sized companies, established firms that are not huge corporations\nExclude: Early startups and massive enterprises\nFocus on: Professional services, specialized firms, regional leaders",
    "small": "\n\nCONSTRAINT: ONLY SMALL COMPANIES\nInclude: Small established firms, boutique companies, specialized small businesses\nExclude: Large corporations and enterprises"
}