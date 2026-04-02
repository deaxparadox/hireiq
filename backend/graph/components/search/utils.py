# backend/graph/nodes/search_utils.py
"""
Search Utility Functions

Contains shared utility functions used across search modules:
- String/value normalization helpers
- Supabase client management
- Location and filter helpers
- Company name normalization for deduplication
- Semantic similarity computation

EXTRACTED FROM: search.py (Phase: Break up search.py into modular files)
"""

from typing import Dict, Any, List, Optional, Tuple
import os
import re
import logging
from supabase import create_client, Client
from config.settings import settings
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError
from utils.db_auth import get_shared_supabase

logger = logging.getLogger(__name__)

# ============================================
# BASIC UTILITY FUNCTIONS
# ============================================

def safe_lower(value) -> str:
    """Safely convert value to lowercase string, handling lists and arrays"""
    if value is None:
        return ""
    if isinstance(value, list):
        return " ".join(str(item) for item in value).lower().strip()
    return str(value).lower().strip()


def safe_str(value, default="") -> str:
    """Safely convert value to string"""
    if value is None:
        return default
    return str(value)


def normalize_company_name(name: str) -> str:
    """Aggressively normalize company name for duplicate detection"""
    normalized = safe_lower(name)

    suffixes = [
        "inc", "inc.", "corp", "corp.", "ltd", "ltd.", "llc", "llc.",
        "company", "co", "co.", "corporation", "incorporated", "limited",
        "technologies", "tech", "systems", "solutions", "services",
        "group", "holdings", "enterprises", "international", "intl"
    ]

    for suffix in suffixes:
        if normalized.endswith(f" {suffix}"):
            normalized = normalized[:-len(f" {suffix}")]
        elif normalized.endswith(suffix) and len(normalized) > len(suffix):
            normalized = normalized[:-len(suffix)]

    normalized = re.sub(r'[^a-z0-9\s]', '', normalized)
    normalized = re.sub(r'\s+', ' ', normalized).strip()

    return normalized


# ============================================
# SEMANTIC SIMILARITY SCORING (Embeddings-Based)
# ============================================
# Uses sentence-transformers (all-MiniLM-L6-v2) for true semantic matching
# This enables finding companies by meaning, not just keyword overlap
# Example: "sustainable companies" will match "green tech", "climate solutions", etc.

# Semantic similarity weight in final scoring (adjustable)
SEMANTIC_SIMILARITY_WEIGHT = 0.15  # 15% contribution to final score


def calculate_semantic_similarity_batch(
    query_text: str,
    companies: List[Dict],
    thread_id: str
) -> Dict[str, float]:
    """
    Calculate semantic similarity between user query and company descriptions.
    Uses sentence-transformers embeddings for true semantic matching.

    Returns: Dict mapping company name to semantic similarity score (0.0 to 1.0)
    """
    if not query_text or not companies:
        return {}

    try:
        from core.embeddings import get_embedding_generator
        embedding_generator = get_embedding_generator()

        # Build company texts for comparison (name + description + industry)
        company_texts = []
        company_names = []
        for company in companies:
            name = company.get("name", "")
            description = company.get("description", "")
            industry = company.get("industry", "")
            industries = company.get("industries", [])

            # Combine relevant fields for semantic matching
            combined_text = f"{name}. {description}. Industry: {industry}"
            if industries:
                combined_text += f". Sectors: {', '.join(industries[:3])}"

            company_texts.append(combined_text)
            company_names.append(name)

        # Compute batch similarities
        similarities = embedding_generator.compute_similarities_batch(query_text, company_texts)

        # Map to company names
        similarity_map = {}
        for name, sim in zip(company_names, similarities):
            # Normalize similarity to 0-1 range (cosine similarity can be -1 to 1)
            normalized_sim = max(0.0, min(1.0, (sim + 1) / 2)) if sim < 0 else min(1.0, sim)
            similarity_map[name] = normalized_sim

        logger.info(f"[{thread_id}] Computed semantic similarity for {len(companies)} companies")

        # Log top 3 semantic matches
        top_matches = sorted(similarity_map.items(), key=lambda x: x[1], reverse=True)[:3]
        for name, score in top_matches:
            logger.debug(f"[{thread_id}]   Semantic match: '{name}' = {score:.3f}")

        return similarity_map

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; embeddings dependencies/shape may be unavailable.
        logger.warning(f"[{thread_id}] Semantic similarity calculation failed: {e}")
        return {}


def build_semantic_query(context: Dict, params: Dict) -> str:
    """
    Build a semantic query string from user context and search parameters.
    This creates a rich query for embedding-based comparison.
    """
    parts = []

    # User's original message
    current_message = context.get("current_message", "")
    if current_message:
        parts.append(current_message)

    # Target industry/role from params
    if params.get("industry"):
        parts.append(f"Industry: {params['industry']}")

    if params.get("current_role"):
        parts.append(f"Role: {params['current_role']}")

    # User profile info
    # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
    profile = context.get("user_profile", {})
    if profile.get("resume_skills"):
        skills = profile["resume_skills"]
        if isinstance(skills, list):
            skills = ", ".join(skills[:5])
        parts.append(f"Skills: {skills}")

    if profile.get("target_industry"):
        parts.append(f"Target: {profile['target_industry']}")

    return " ".join(parts)


# ============================================
# SUPABASE CLIENT MANAGEMENT
# ============================================

_supabase_client = None
_client_initialized = False
_initialization_error = None


def get_supabase_client() -> Tuple[Optional[Client], Optional[str]]:
    """Get Supabase client with service role key for backend operations"""
    global _supabase_client, _client_initialized, _initialization_error

    if _client_initialized:
        return _supabase_client, _initialization_error

    try:
        # TD1-4: Prefer shared Supabase client to avoid new AsyncClient per request.
        _supabase_client, _initialization_error = get_shared_supabase()
        _client_initialized = True

        if _supabase_client:
            logger.info("Supabase client initialized successfully")
            return _supabase_client, None
        return None, _initialization_error

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
        # TD1-2: Avoid blind exception handling; Supabase init can fail for expected transport/config issues.
        _initialization_error = str(e)
        _client_initialized = True
        logger.error(f"Failed to initialize Supabase client: {e}")
        return None, _initialization_error


# ============================================
# FILTER HELPERS
# ============================================

def apply_location_filter(query, location_filter, thread_id: str):
    """Apply location filtering to Supabase query with flexible matching"""
    if not location_filter:
        return query

    # Normalize input - handle both string and list
    if isinstance(location_filter, str):
        locations = [location_filter]
    else:
        locations = location_filter

    # Filter out empty values
    locations = [loc for loc in locations if loc]

    if not locations:
        return query

    # Build location patterns for flexible matching
    location_patterns = []
    for loc in locations:
        loc_lower = loc.lower().strip()
        # Add variations for common location formats
        location_patterns.append(loc_lower)

        # Handle city/country variations
        if "," in loc_lower:
            city = loc_lower.split(",")[0].strip()
            location_patterns.append(city)

        # Handle UK variations
        if "uk" in loc_lower or "united kingdom" in loc_lower:
            location_patterns.extend(["uk", "united kingdom", "england", "london"])

        # Handle US variations
        if "usa" in loc_lower or "united states" in loc_lower:
            location_patterns.extend(["usa", "us", "united states"])

    logger.info(f"[{thread_id}] Applying location filter: {location_patterns[:5]}")

    # Use ilike for case-insensitive matching on location field
    # Build OR conditions for multiple location patterns
    for pattern in location_patterns[:3]:  # Limit to first 3 to avoid query complexity
        query = query.ilike("location", f"%{pattern}%")

    return query


def apply_enriched_filters(query, filters: Dict[str, Any], thread_id: str):
    """Apply enriched filters from search context"""
    if not filters:
        return query

    # Company size filter — map labels to employees_min ranges (matches company_tiering_service.py:700-701)
    if filters.get("company_size"):
        size = filters["company_size"]
        if not isinstance(size, list):
            size = [size]
        min_emp, max_emp = 0, None
        if "startup" in size:
            min_emp, max_emp = 1, 200
        elif "mid_market" in size:
            min_emp, max_emp = 201, 1000
        elif "enterprise" in size:
            min_emp = 1001
        if min_emp > 0:
            query = query.gte("employees_min", min_emp)
        if max_emp is not None:
            query = query.lte("employees_min", max_emp)
        logger.debug(f"[{thread_id}] Applied company_size filter: {size} (employees_min {min_emp}-{max_emp})")

    # Work environment filter
    if filters.get("work_env_type"):
        work_env = filters["work_env_type"]
        if isinstance(work_env, list):
            query = query.in_("work_env_type", work_env)
        else:
            query = query.eq("work_env_type", work_env)
        logger.debug(f"[{thread_id}] Applied work_env filter: {work_env}")

    # Industry filter (using array overlap)
    if filters.get("industries"):
        industries = filters["industries"]
        if isinstance(industries, list) and industries:
            query = query.overlaps("industries", industries)
            logger.debug(f"[{thread_id}] Applied industries filter: {industries[:3]}")

    return query


# ============================================
# DEDUPLICATION
# ============================================

def deduplicate_companies(companies: List[Dict], thread_id: str) -> List[Dict]:
    """Remove duplicate companies based on normalized name"""
    if not companies:
        return []

    seen_names = set()
    unique_companies = []

    for company in companies:
        name = company.get("name", company.get("company_name", ""))
        normalized = normalize_company_name(name)

        if normalized and normalized not in seen_names:
            seen_names.add(normalized)
            unique_companies.append(company)
        else:
            logger.debug(f"[{thread_id}] Filtered duplicate: {name}")

    logger.info(f"[{thread_id}] Deduplicated: {len(companies)} -> {len(unique_companies)} companies")
    return unique_companies


# ============================================
# ONTOLOGY FALLBACK TERMS
# ============================================
# REFACTOR PHASE 2: Moved from legacy.py

# Maximum fallback terms to use (prevents query explosion)
MAX_FALLBACK_TERMS = 15

# Job-level constraint fields (NOT applied as company hard filters)
JOB_LEVEL_CONSTRAINT_FIELDS = {
    "target_role", "profession", "current_role", "skills", "visa", "visa_sponsorship",
    "work_arrangement", "work_preferences", "salary", "career_level", "languages"
}


def get_ontology_fallback_terms(industry_key: str) -> List[str]:
    """
    Get synonyms + keywords from ontology for fallback text search.

    When key-based search returns 0 results, we drop the industry_key filter
    and search for these terms in industries/description/name fields.

    ENHANCED (2024-12-30): Also includes synonyms + keywords from subcategories.
    E.g., 'artificial_intelligence' also gets terms from 'machine_learning', 'deep_learning'.

    Args:
        industry_key: The normalized industry key (e.g., 'artificial_intelligence')

    Returns:
        Deduplicated list of terms, prioritizing synonyms then keywords.
        Capped at MAX_FALLBACK_TERMS to prevent query explosion.
    """
    if not industry_key:
        return []

    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        entry = cache.get_full_entry(industry_key, "industry")

        if not entry:
            logger.debug(f"📋 No ontology entry for '{industry_key}'")
            return []

        terms = []
        # Prioritize synonyms (high-precision names like "AI", "ML")
        synonyms = entry.get("synonyms", [])
        if synonyms:
            terms.extend(synonyms)

        # Then keywords (high-signal evidence terms like "deep learning")
        keywords = entry.get("keywords", [])
        if keywords:
            terms.extend(keywords)

        # Also add the canonical name
        canonical = entry.get("canonical_name", "")
        if canonical:
            terms.append(canonical)

        # ENHANCED: Also get synonyms + keywords from subcategories
        # E.g., for 'artificial_intelligence', also get terms from 'machine_learning', 'deep_learning'
        industries = cache.industry_taxonomy.get('industries', {})
        for child_key, child_entry in industries.items():
            if child_entry.get('parent_industry') == industry_key:
                # Add child synonyms
                child_synonyms = child_entry.get('synonyms', [])
                if child_synonyms:
                    terms.extend(child_synonyms)
                # Add child keywords
                child_keywords = child_entry.get('keywords', [])
                if child_keywords:
                    terms.extend(child_keywords)
                # Add child canonical name
                child_canonical = child_entry.get('canonical_name', '')
                if child_canonical:
                    terms.append(child_canonical)
                logger.debug(f"📋 Added {len(child_synonyms)} synonyms + {len(child_keywords)} keywords from subcategory '{child_key}'")

        # Dedupe while preserving order (synonyms first)
        seen = set()
        unique_terms = []
        for term in terms:
            term_lower = term.lower().strip()
            if term_lower and term_lower not in seen:
                seen.add(term_lower)
                unique_terms.append(term.strip())

        # Cap to prevent query explosion
        capped_terms = unique_terms[:MAX_FALLBACK_TERMS]

        if capped_terms:
            logger.info(f"📋 Ontology fallback terms for '{industry_key}': {capped_terms[:5]}... ({len(capped_terms)} total)")

        return capped_terms

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; ontology cache lookups are best-effort.
        logger.warning(f"⚠️ Failed to get ontology fallback terms for '{industry_key}': {e}")
        return []


def escape_supabase_term(term: str) -> str:
    """
    Escape special characters for Supabase OR syntax.

    Supabase PostgREST OR filters are comma-separated and can be picky
    about special characters.
    """
    if not term:
        return ""
    # Escape commas, parentheses, and special filter chars
    escaped = term.replace(",", "\\,").replace("(", "\\(").replace(")", "\\)")
    return escaped


def build_text_fallback_conditions(
    terms: List[str],
    thread_id: str
) -> List[str]:
    """
    Build Supabase OR conditions for text-based fallback search.

    Searches in:
    - industries array (containment check)
    - description (ilike)
    - name (ilike)

    Args:
        terms: List of ontology terms to search for
        thread_id: For logging

    Returns:
        List of Supabase filter conditions for OR query
    """
    if not terms:
        return []

    conditions = []
    for term in terms:
        escaped = escape_supabase_term(term)
        if not escaped:
            continue

        # Industries array containment
        conditions.append(f"industries.cs.{{{escaped}}}")
        # Description ilike
        conditions.append(f"description.ilike.%{escaped}%")
        # Name ilike
        conditions.append(f"name.ilike.%{escaped}%")

    logger.debug(f"[{thread_id}] Built {len(conditions)} text fallback conditions from {len(terms)} terms")
    return conditions


# ============================================
# LOGGING HELPERS
# ============================================

def log_search_context(context: Dict[str, Any], thread_id: str):
    """Log search context"""
    logger.info(f"[{thread_id}] SEARCH CONTEXT:")
    logger.info(f"  Intent: {context.get('intent', 'unknown')}")
    logger.info(f"  Industry: {context.get('target_industry', 'None')}")
    logger.info(f"  Location: {context.get('location', 'None')}")
    logger.info(f"  Is Continuation: {context.get('is_continuation', False)}")
    logger.info(f"  Shown Companies: {len(context.get('shown_companies', []))}")


def log_search_completion(results: Dict, search_time: float, thread_id: str):
    """Log search completion"""
    logger.info(f"\n{'='*60}")
    logger.info(f"SEARCH COMPLETION SUMMARY")
    logger.info(f"Thread ID: {thread_id}")
    logger.info(f"Success: {results.get('success', False)}")
    logger.info(f"Companies Found: {results.get('total_count', 0)}")
    logger.info(f"Total Time: {search_time:.3f}s")
    logger.info(f"Source: {results.get('source', 'unknown')}")
    logger.info(f"{'='*60}\n")
