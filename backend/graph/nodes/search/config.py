# backend/graph/nodes/search/config.py
"""
Search Configuration

PHASE 2 REFACTOR: Simplified scoring system based on REAL data fields.
- Simple scoring: 6 weighted factors (industry, location, tech, reviews, work env, maturity)
- Multi-strategy search: Exact match, fuzzy search, semantic search, LLM generation
- LLM generation: Industry-agnostic prompts with balanced agency/hiring company mix
"""

# ============================================
# SEARCH CONFIGURATION
# ============================================

# Maximum companies to return per search
MAX_COMPANIES_PER_SEARCH = 10

# P2 FIX: Minimum DB results before triggering LLM fallback
# Only invoke LLM when DB returns fewer than this many companies
# This prevents Tier C (LLM) companies from diluting good Tier A/B (DB) results
MIN_DB_RESULTS_BEFORE_LLM_FALLBACK = 2

# Company matching thresholds (used by simple scoring)
MATCHING_THRESHOLDS = {
    "excellent_match": 0.85,
    "good_match": 0.70,
    "decent_match": 0.55,
    "poor_match": 0.40,
    "minimum_relevance": 0.25
}

# ============================================
# SEARCH STRATEGIES
# ============================================

# Search strategy configuration with weights and timeouts
# REFACTORED (2024-12-30): text_search is now PRIMARY strategy
# - Uses ontology synonyms+keywords for text matching
# - Location: MUST filter (key-based)
# - Industry: Soft filter via text search
SEARCH_STRATEGIES = {
    "text_search": {"weight": 1.0, "timeout": 5.0, "enabled": True},  # PRIMARY
    "exact_match": {"weight": 0.9, "timeout": 5.0, "enabled": True},
    "fuzzy_match": {"weight": 0.7, "timeout": 7.0, "enabled": True},
    "semantic_search": {"weight": 0.5, "timeout": 10.0, "enabled": False},  # DISABLED: redundant with text_search
    "broad_search": {"weight": 0.4, "timeout": 5.0, "enabled": False}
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

For each company provide EXACTLY this JSON structure:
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
  "working_language": ["English", "Spanish"],
  "culture_keywords": ["innovative", "collaborative", "fast-paced"],
  "perks": ["unlimited-pto", "gym-membership", "remote-work"],
  "visa_sponsorship": "Yes/No/Details",

  "tech_stack": ["Python", "React", "AWS"],
  "active_job_count": 25
}}

CRITICAL DATA TYPE REQUIREMENTS:
- "industries" MUST be an ARRAY of the company's actual business industries (e.g., ["Manufacturing", "Technology"] for Apple)
- "employee_count" MUST be a number representing approximate headcount
- "company_type" MUST be a single string: "private" or "public" (NO ARRAYS/LISTS)
- "location" MUST be a single string: "City, Country" format (NO ARRAYS/LISTS)
- "work_env_type" MUST be one of: Remote, Hybrid, Onsite
- "tech_stack" MUST be an ARRAY of specific technologies used
- "culture_keywords" MUST be an ARRAY of adjectives describing culture
- "perks" MUST be an ARRAY of specific perks offered
- "working_language" MUST be an ARRAY of languages used at work
- "active_job_count" MUST be a number (0 if not hiring)
- "visa_sponsorship" MUST be Yes/No or details about visa support

IMPORTANT:
- Do NOT include match_reasons, relevance_score, or any other fields
- Match reasons will be generated separately by our matching system
- Return ONLY a JSON array of {limit} companies with the fields above
- Prioritize accuracy over completeness - omit fields if data is unknown"""

# Company type constraints for LLM prompts
COMPANY_TYPE_CONSTRAINTS = {
    "startup": "\n\nCONSTRAINT: ONLY STARTUPS/EARLY-STAGE COMPANIES\nInclude: Early-stage companies, startups, small innovative firms\nExclude: Large corporations, public companies, established enterprises",
    "scaleup": "\n\nCONSTRAINT: ONLY SCALEUPS\nInclude: Fast-growing companies beyond startup stage but not yet enterprise\nExclude: Early startups and large established companies",
    "large": "\n\nCONSTRAINT: ONLY LARGE COMPANIES\nInclude: Established corporations, large enterprises, public companies\nExclude: Startups and small companies",
    "mid": "\n\nCONSTRAINT: ONLY MID-SIZED COMPANIES\nInclude: Medium-sized companies, established firms that are not huge corporations\nExclude: Early startups and massive enterprises\nFocus on: Professional services, specialized firms, regional leaders",
    "small": "\n\nCONSTRAINT: ONLY SMALL COMPANIES\nInclude: Small established firms, boutique companies, specialized small businesses\nExclude: Large corporations and enterprises"
}