"""
Job Matching Service - Deterministic job relevance computation.

This service computes personalized relevance_reason for jobs WITHOUT using LLM.
It uses simple keyword matching and priority rules based on origin.

Priority Policy:
- origin == "chat": Prioritize search_context.query terms
- origin == "matches": Prioritize user profile (target_role, skills)
- Fallback: Generic but informative message

Created: 2024-12-24
"""

import re
import logging
from typing import Dict, List, Optional, Set, Any

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)

# Common English stopwords to filter from search queries
# Includes locations, visa terms, and generic job search terms that don't add signal
STOPWORDS: Set[str] = {
    # Standard English stopwords
    'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'been',
    'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
    'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare', 'ought',
    'used', 'i', 'me', 'my', 'myself', 'we', 'our', 'ours', 'ourselves', 'you',
    'your', 'yours', 'yourself', 'yourselves', 'he', 'him', 'his', 'himself',
    'she', 'her', 'hers', 'herself', 'it', 'its', 'itself', 'they', 'them',
    'their', 'theirs', 'themselves', 'what', 'which', 'who', 'whom', 'this',
    'that', 'these', 'those', 'am', 'being', 'having', 'doing', 'some', 'any',
    'no', 'not', 'only', 'same', 'so', 'than', 'too', 'very', 'just', 'also',
    'now', 'here', 'there', 'when', 'where', 'why', 'how', 'all', 'each',
    'every', 'both', 'few', 'more', 'most', 'other', 'such', 'into', 'through',
    'during', 'before', 'after', 'above', 'below', 'between', 'under', 'again',
    'further', 'then', 'once', 'show', 'find', 'looking', 'want', 'like',
    # Generic job search terms
    'companies', 'company', 'jobs', 'job', 'work', 'working', 'position',
    'positions', 'role', 'roles', 'opportunity', 'opportunities', 'hiring',
    'career', 'careers', 'openings', 'vacancies', 'vacancy', 'apply',
    # Locations (don't match jobs just because location appears)
    'netherlands', 'amsterdam', 'rotterdam', 'dutch', 'europe', 'european',
    'usa', 'uk', 'london', 'berlin', 'paris', 'remote', 'hybrid', 'onsite',
    'office', 'location', 'based', 'worldwide', 'global', 'international',
    # Visa/sponsorship terms (common in queries but not job differentiators)
    'visa', 'sponsorship', 'sponsor', 'sponsored', 'relocation', 'relocate',
    'permit', 'immigration', 'expat', 'foreigner', 'immigrant',
    # Other noise
    'looking', 'seeking', 'search', 'searching', 'need', 'needs', 'wanted'
}


# ============================================================================
# ROLE MATCHING WITH ONTOLOGY SYNONYMS
# Replaces naive word-splitting with semantic role matching.
# Uses profession ontology + boundary-aware regex for precision.
# ============================================================================

def _match_role_with_ontology(
    target_role: str,
    job_title: str,
    thread_id: str = "unknown",
    *,
    role_key: Optional[str] = None,
) -> bool:
    """
    Match job title against role using profession ontology synonyms.

    Uses boundary-aware matching (\b...\b regex) to prevent false positives.

    Example: "Quality Engineer" matches:
    - "QA Engineer" ✓ (synonym)
    - "Test Engineer" ✓ (synonym)
    - "SDET" ✓ (synonym)
    - "Quality Assurance Lead" ✓ (contains synonym phrase)

    Does NOT match:
    - "Backend Engineer" ✗ (no semantic relation)
    - "Android Engineer" ✗ (no semantic relation)

    Args:
        target_role: User's target role (e.g., "Quality Engineer")
        job_title: Job title to match against
        thread_id: For logging
        role_key: Pre-resolved ontology key from L1 normalization.
                  When provided, skips redundant cache.lookup_term() call.

    Returns:
        True if job title semantically matches the target role
    """
    if not job_title or (not target_role and not role_key):
        return False

    job_title_lower = job_title.lower()
    target_role_lower = target_role.lower() if target_role else ""

    # Fast path: exact role match (skip when target_role is empty but role_key is set)
    if target_role_lower and target_role_lower in job_title_lower:
        return True

    # QA/Testing role synonyms - hardcoded because ontology may be incomplete
    # These are known synonyms that should always match each other
    qa_terms = {
        "quality engineer", "qa engineer", "test engineer", "sdet",
        "quality assurance", "qa", "software test", "automation engineer",
        "test automation", "qa analyst", "testing engineer", "qe",
        "software quality", "quality assurance engineer", "quality assurance lead"
    }

    # Check if target role is QA-related FIRST
    # This ensures QA synonyms work even when ontology returns limited results
    is_qa_role = any(qa_term in target_role_lower for qa_term in qa_terms)

    if is_qa_role:
        # For QA roles, match against known QA job titles
        for qa_term in qa_terms:
            pattern = r'\b' + re.escape(qa_term) + r'\b'
            if re.search(pattern, job_title_lower):
                logger.debug(f"[{thread_id}] QA role match: '{qa_term}' in '{job_title}'")
                return True
        # QA role didn't match any QA job titles - this is NOT a match
        return False

    # For non-QA roles, use expand_for_search — the SAME function the retriever
    # uses to build role ILIKE terms. This ensures any job title the retriever
    # fetches will also be recognized here for Tier A classification.
    # 228/364 professions have db_labels (LinkedIn titles like "Data Scientists",
    # "Investment Banking Analyst") that aren't in the synonym map.
    try:
        from services.search.industry_expansion import expand_for_search

        effective_key = role_key  # Pre-resolved by L1, skip lookup
        synonyms_for_short_check: List[str] = []

        if effective_key:
            # Direct taxonomy access — no lookup_term needed
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            professions = cache.profession_taxonomy.get("professions", {})
            entry = professions.get(effective_key, {})
            synonyms_for_short_check = entry.get("synonyms", [])
        else:
            # Fallback: resolve key from raw text (backward compat)
            from core.ontology_cache import get_ontology_cache
            cache = get_ontology_cache()
            result = cache.lookup_term(target_role, "profession")
            if result and result.get("key"):
                effective_key = result["key"]
                synonyms_for_short_check = result.get("synonyms", [])

        if effective_key:
            # expand_for_search uses the taxonomy entry directly and returns
            # canonical + db_labels + synonyms (skipping terms < 4 chars)
            expanded = expand_for_search(effective_key, "profession")
            for term in expanded:
                if not term:
                    continue
                term_lower = term.lower()
                pattern = r'\b' + re.escape(term_lower) + r'\b'
                if re.search(pattern, job_title_lower):
                    logger.debug(f"[{thread_id}] Role match via ontology: '{term}' in '{job_title}'")
                    return True

            # Also check short synonyms (< 4 chars) that expand_for_search skips
            # e.g., "PM", "QE", "SWE" — these are valid role abbreviations
            for syn in synonyms_for_short_check:
                if not syn or len(syn) < 2:
                    continue
                syn_lower = syn.lower()
                if len(syn_lower) < 4:
                    # Short terms need exact word boundary match
                    pattern = r'\b' + re.escape(syn_lower) + r'\b'
                    if re.search(pattern, job_title_lower):
                        logger.debug(f"[{thread_id}] Role match via short synonym: '{syn}' in '{job_title}'")
                        return True

    except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
        logger.debug(f"[{thread_id}] Ontology lookup failed for '{target_role}': {e}")

    # Fallback: boundary-aware exact phrase match (no word splitting!)
    # Use regex \b to ensure we match whole phrases, not substrings
    if target_role_lower:
        pattern = r'\b' + re.escape(target_role_lower) + r'\b'
        if re.search(pattern, job_title_lower):
            return True

    # For non-QA roles, don't do word-splitting fallback
    # This prevents "engineer" from matching everything
    return False


def extract_keywords(text: str, max_keywords: int = 6) -> List[str]:
    """
    Extract meaningful keywords from text, filtering stopwords.

    Args:
        text: Input text (search query, etc.)
        max_keywords: Maximum number of keywords to return

    Returns:
        List of lowercase keywords
    """
    if not text:
        return []

    # Normalize: lowercase, remove special chars except spaces and hyphens
    normalized = re.sub(r'[^a-zA-Z0-9\s\-]', ' ', text.lower())

    # Split into words
    words = normalized.split()

    # Filter stopwords and short words, keep meaningful terms
    keywords = []
    for word in words:
        word = word.strip('-')
        if len(word) >= 3 and word not in STOPWORDS:
            keywords.append(word)

    # Deduplicate while preserving order
    seen = set()
    unique_keywords = []
    for kw in keywords:
        if kw not in seen:
            seen.add(kw)
            unique_keywords.append(kw)

    return unique_keywords[:max_keywords]


def find_keyword_matches(keywords: List[str], text: str) -> List[str]:
    """
    Find which keywords appear in the given text.

    Uses word boundary matching for short tokens (<=4 chars) to prevent
    false matches like "go" in "google" or "sql" in "postgresql".

    Args:
        keywords: List of keywords to search for
        text: Text to search in

    Returns:
        List of matched keywords
    """
    if not keywords or not text:
        return []

    text_lower = text.lower()
    matches = []

    for kw in keywords:
        kw_lower = kw.lower()

        # For short tokens (<=4 chars), use word boundary matching
        if len(kw_lower) <= 4:
            pattern = r'\b' + re.escape(kw_lower) + r'\b'
            if re.search(pattern, text_lower):
                matches.append(kw)
        else:
            # For longer tokens, substring match is fine
            # (e.g., "engineer" matches "engineering")
            if kw_lower in text_lower:
                matches.append(kw)

    return matches


def _skill_matches_text(skill: str, text: str) -> bool:
    """
    Check if a skill matches in text, using word boundaries for short skills.

    Prevents false matches like "go" in "google" or "c" in "company".
    For skills <=4 chars, always use word boundary matching.
    For longer skills, substring matching is OK (e.g., "python" in "python3").
    """
    if not skill or not text:
        return False

    skill_lower = skill.lower()
    text_lower = text.lower()

    # For short skills (<=4 chars), always use word boundary to prevent false matches
    # This includes "go" not matching "google", "sql" not matching "nosql", etc.
    if len(skill_lower) <= 4:
        pattern = r'\b' + re.escape(skill_lower) + r'\b'
        return bool(re.search(pattern, text_lower))
    else:
        # For longer skills, substring match is fine
        return skill_lower in text_lower


def compute_job_relevance_reason(
    job: Dict,
    origin: Optional[str] = None,
    search_context: Optional[Dict] = None,
    user_profile: Optional[Dict] = None
) -> str:
    """
    Compute a personalized relevance reason for a job.

    This is deterministic (no LLM) and follows priority policy:
    1. origin == "chat": Match against search_context.query keywords
    2. origin == "matches": Match against user profile target_role and skills
    3. Fallback: Generic message

    Args:
        job: Job dictionary with title, description, requirements
        origin: "chat" or "matches" indicating where the request came from
        search_context: Dict with query, intent, filters from saved company
        user_profile: User's profile dict with target_role, skills, etc.

    Returns:
        Personalized relevance reason string
    """
    job_title = job.get("title", "") or ""
    job_requirements_text = str(job.get("description", "") or "")
    job_seniority = job.get("seniority", "") or ""
    job_skills_list = job.get("tags") or job.get("required_skills") or []
    job_skills_text = " ".join(str(s) for s in job_skills_list if s)

    # Combine job text for matching
    job_text = f"{job_title} {job_requirements_text} {job_seniority} {job_skills_text}".lower()

    # Validate and determine effective origin (only accept "chat" or "matches")
    VALID_ORIGINS = {"chat", "matches"}
    effective_origin = origin if origin in VALID_ORIGINS else None

    # Try to derive from search_context if not valid
    if not effective_origin and search_context and isinstance(search_context, dict):
        ctx_origin = search_context.get("origin")
        if ctx_origin in VALID_ORIGINS:
            effective_origin = ctx_origin
        elif search_context.get("query"):
            effective_origin = "chat"

    # Fallback: derive from profile presence
    if not effective_origin and user_profile and isinstance(user_profile, dict):
        if user_profile.get("target_role") or user_profile.get("resume_skills"):
            effective_origin = "matches"

    logger.debug(f"Computing relevance for job '{job_title}' with origin='{effective_origin}'")

    # Priority 1: Chat origin - match against search query
    if effective_origin == "chat" and search_context:
        query = search_context.get("query", "")
        keywords = extract_keywords(query)

        if keywords:
            # Try to match against job title first (highest signal)
            title_matches = find_keyword_matches(keywords, job_title)
            if title_matches:
                matched_str = ", ".join(title_matches[:2])
                return f"Matches your search: {matched_str}"

            # Then try description text
            req_matches = find_keyword_matches(keywords, job_requirements_text)
            if req_matches:
                matched_str = ", ".join(req_matches[:2])
                return f"Mentions: {matched_str}"

            # Then try full job text (weakest signal)
            text_matches = find_keyword_matches(keywords, job_text)
            if text_matches:
                matched_str = ", ".join(text_matches[:2])
                return f"Relevant keywords: {matched_str}"

        # Chat query yielded zero matches - fallback to profile skills before generic fallback
        if user_profile and isinstance(user_profile, dict):
            skills = user_profile.get("resume_skills", [])
            if skills and isinstance(skills, list):
                matching_skills = []
                for skill in skills[:10]:
                    if isinstance(skill, str) and _skill_matches_text(skill, job_text):
                        matching_skills.append(skill)
                if matching_skills:
                    skills_str = ", ".join(matching_skills[:3])
                    return f"Uses your skills: {skills_str}"

    # Priority 2: Matches origin - match against user profile
    if effective_origin == "matches" and user_profile:
        target_role = user_profile.get("target_role", "")
        skills = user_profile.get("resume_skills", [])

        # Check if target_role matches job title
        if target_role:
            target_role_lower = target_role.lower()
            job_title_lower = job_title.lower()

            # Check if target role appears in job title (not reverse - avoids false positives
            # like "engineer" matching "Software Engineering Manager" target role)
            if target_role_lower in job_title_lower:
                return f"Matches your target role: {target_role}"

            # Check if target role keywords appear in title
            role_keywords = extract_keywords(target_role, max_keywords=3)
            title_matches = find_keyword_matches(role_keywords, job_title)
            if title_matches:
                return f"Aligns with your target: {target_role}"

        # Check skills match
        if skills and isinstance(skills, list):
            matching_skills = []
            for skill in skills[:10]:  # Check first 10 skills
                if isinstance(skill, str) and _skill_matches_text(skill, job_text):
                    matching_skills.append(skill)

            if matching_skills:
                skills_str = ", ".join(matching_skills[:3])
                return f"Uses your skills: {skills_str}"

    # Priority 3: Try both approaches if origin unclear
    if not effective_origin:
        # Try search context first
        if search_context and search_context.get("query"):
            query = search_context.get("query", "")
            keywords = extract_keywords(query)
            matches = find_keyword_matches(keywords, job_text)
            if matches:
                return f"Related to: {', '.join(matches[:2])}"

        # Try profile
        if user_profile:
            target_role = user_profile.get("target_role", "")
            if target_role and target_role.lower() in job_title.lower():
                return f"Matches role interest: {target_role}"

            skills = user_profile.get("resume_skills", [])
            if skills:
                for skill in skills[:5]:
                    if isinstance(skill, str) and _skill_matches_text(skill, job_text):
                        return f"Requires your skill: {skill}"

    # Priority 4: Industry-based matching (P3 FIX)
    # If the search is for a specific industry and this company is in that industry,
    # any job at this company is relevant by definition - user searched for companies
    # in this industry, so jobs here are what they're looking for.
    if search_context and isinstance(search_context, dict):
        # Check if filters contain target_industry
        filters = search_context.get("filters", {})
        target_industry = None

        if isinstance(filters, dict):
            target_industry = filters.get("target_industry") or filters.get("industry")

        # Also check direct target_industry field
        if not target_industry:
            target_industry = search_context.get("target_industry")

        if target_industry:
            # User was searching for companies in this industry, so jobs here are relevant
            return f"Role at {target_industry} company"

    # Fallback: Generic but informative
    return "Active role at this company (from our jobs database)"


def compute_batch_relevance_reasons(
    jobs: List[Dict],
    origin: Optional[str] = None,
    search_context: Optional[Dict] = None,
    user_profile: Optional[Dict] = None
) -> List[Dict]:
    """
    Compute relevance reasons for a batch of jobs.

    Args:
        jobs: List of job dictionaries
        origin: "chat" or "matches"
        search_context: Search context from saved company
        user_profile: User's profile

    Returns:
        Same job list with relevance_reason added to each
    """
    for job in jobs:
        job["relevance_reason"] = compute_job_relevance_reason(
            job=job,
            origin=origin,
            search_context=search_context,
            user_profile=user_profile
        )

    return jobs


# ============================================================================
# TIER A JOB MATCHING (Constraint Strength Plan - Step 6)
# Implements first-class Tier A job matching based on job-level constraints
# ============================================================================
#
# PURPOSE:
# - Tier A: Company has ≥1 open job matching query/profile (within constraints)
# - Tier B: Strong company match but no matching open jobs found
# - Tier C: Weaker/adjacent matches
#
# AC4 COMPLIANCE:
# - Batched: Single query for all candidate companies
# - Capped: Max companies (50) and max jobs per company (100)
# - Always return tiers: Every company gets Tier A/B/C with clear reason
# ============================================================================

from supabase import Client

# Caps for performance (AC4 Compliance)
MAX_COMPANIES_FOR_JOB_MATCHING = 50
from config.search_config import (
    JOB_MATCHING_MAX_JOBS_PER_COMPANY as MAX_JOBS_PER_COMPANY,
    JOB_MATCHING_MAX_TOTAL_JOBS as MAX_TOTAL_JOBS,
)


async def compute_tier_with_job_matching(
    companies: List[Dict],
    query_context: Dict[str, Any],
    client: Client,
    thread_id: str = "unknown"
) -> List[Dict]:
    """
    Compute tier based on actual job matching, not just company scoring.

    SIMPLIFIED (2024-12-30): Uses query_context instead of constraint_strength.
    Detailed job matching is PRESERVED for:
    - profession/target_role (substring match on job title)
    - career_level/seniority (level compatibility)
    - skills (tech stack overlap)
    - languages (working language match)
    - visa_sponsorship

    AC4 COMPLIANCE:
    - Batched: Single query for all candidate companies
    - Capped: Max companies and jobs per company
    - Every company gets tier and reason

    Tier Logic:
    - Tier A: Has jobs matching user's criteria (score >= 2)
    - Tier B: Has jobs but none match criteria
    - Tier C: No jobs

    Args:
        companies: List of company dicts to tier
        query_context: Normalized fields from user query/profile
            Contains: target_role, career_level, skills, languages, visa_sponsorship, etc.
        client: Supabase client
        thread_id: For logging

    Returns:
        Same companies list with tier, tier_reason, and matching_jobs added

    .. deprecated:: 2026-01-14
        Use :class:`services.tiering.company_tiering_service.CompanyTieringService` instead.
        This function is kept for safety rollback only.
    """
    import warnings
    warnings.warn(
        "compute_tier_with_job_matching is deprecated. "
        "Use CompanyTieringService.compute_company_tiers() instead.",
        DeprecationWarning,
        stacklevel=2
    )

    if not companies:
        return []

    # Cap companies
    companies = companies[:MAX_COMPANIES_FOR_JOB_MATCHING]
    company_ids = [c.get("id") for c in companies if c.get("id")]

    if not company_ids:
        # No valid company IDs - mark all as Tier C
        for company in companies:
            company["tier"] = "C"
            company["tier_reason"] = "Company ID missing"
        return companies

    logger.info(f"[{thread_id}] Computing tiers for {len(company_ids)} companies with query_context: {list(query_context.keys()) if query_context else 'empty'}")

    try:
        # Batched job fetch with cap
        jobs_query = client.table("jobs").select("*")
        jobs_query = jobs_query.in_("company_id", company_ids)
        jobs_query = jobs_query.eq("status", "open")
        jobs_query = jobs_query.limit(MAX_TOTAL_JOBS)
        jobs_result = await jobs_query.execute()
        all_jobs = jobs_result.data or []

        logger.info(f"[{thread_id}] Fetched {len(all_jobs)} open jobs for tiering")

    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError) as e:
        # TD1-2: Keep failures scoped to network/DB/shape issues; do not swallow interrupts.
        logger.warning(f"[{thread_id}] Job fetch failed: {e}. Marking all as Tier C.")
        for company in companies:
            company["tier"] = "C"
            company["tier_reason"] = "Job data unavailable"
        return companies

    # Group jobs by company (cap per company)
    jobs_by_company: Dict[str, List[Dict]] = {}
    for job in all_jobs:
        cid = str(job.get("company_id", ""))
        if cid and cid not in jobs_by_company:
            jobs_by_company[cid] = []
        if cid and len(jobs_by_company[cid]) < MAX_JOBS_PER_COMPANY:
            jobs_by_company[cid].append(job)

    # Compute tier for EVERY company using DETAILED job matching
    for company in companies:
        company_id = str(company.get("id", ""))
        company_jobs = jobs_by_company.get(company_id, [])

        if not company_jobs:
            company["tier"] = "C"
            company["tier_reason"] = "No active job listings found - check careers page"
            continue

        # Extract explicit_fields from query_context (set by core_search_service)
        explicit_fields_list = query_context.get("_explicit_fields", [])
        explicit_fields = set(explicit_fields_list) if explicit_fields_list else set()

        # Use detailed job matching with HARD MUST filtering for explicit fields
        matching_jobs = _score_jobs_by_context(
            company_jobs, query_context, thread_id, explicit_fields
        )

        if matching_jobs:
            # Sort by match score
            matching_jobs.sort(key=lambda j: j.get("_match_score", 0), reverse=True)
            company["tier"] = "A"
            company["tier_reason"] = f"Has {len(matching_jobs)} job(s) matching your criteria"
            company["matching_job_count"] = len(matching_jobs)
            company["matching_jobs"] = matching_jobs[:3]  # Top 3 for display
        else:
            company["tier"] = "B"
            company["tier_reason"] = f"Has {len(company_jobs)} jobs available (none match criteria)"
            company["total_job_count"] = len(company_jobs)

    # Validate all companies have tier and reason (AC4 guardrail)
    validate_tiered_companies(companies)

    # Log tier distribution
    tier_counts = {"A": 0, "B": 0, "C": 0}
    for c in companies:
        tier_counts[c.get("tier", "C")] += 1
    logger.info(f"[{thread_id}] Tier distribution: A={tier_counts['A']}, B={tier_counts['B']}, C={tier_counts['C']}")

    # Lazy import to avoid circular dependency
    from services.tiering.apply_now_composite_scoring import compute_apply_now_composite_score

    # Composite scoring for within-tier ordering (mirrors CompanyTieringService)
    search_context = {
        "target_role": query_context.get("target_role"),
        "career_level": query_context.get("career_level"),
        "skills": query_context.get("skills"),
        "target_industry": query_context.get("target_industry"),
        "location": query_context.get("location") or query_context.get("target_location"),
        "target_location": query_context.get("target_location"),
    }
    user_profile = query_context.get("_user_profile") or {}
    for c in companies:
        if c.get("tier") in ("A", "B"):
            matching = c.get("matching_jobs") or []
            score, breakdown = compute_apply_now_composite_score(
                c, search_context, user_profile, None, None,
            )
            c["composite_score"] = score
            c["score_breakdown"] = breakdown
        else:
            c["composite_score"] = 0
            c["score_breakdown"] = None
        c["relevance_score"] = (c.get("composite_score") or 0) / 100.0

    return companies


def filter_jobs_by_tier_constraints(
    jobs: List[Dict],
    constraints: Dict[str, Dict]
) -> List[Dict]:
    """
    Filter jobs by job-level MUST constraints for tiering.

    Args:
        jobs: List of job dicts
        constraints: Job-level MUST constraints from constraint_strength
            Format: {"visa": {"strength": "MUST", "layer": "job", "value": True}, ...}

    Returns:
        List of jobs that match all constraints
    """
    if not jobs:
        return []

    if not constraints:
        return jobs  # No constraints = all jobs match

    matching = []
    for job in jobs:
        matches = True

        # Visa constraint
        if "visa" in constraints or "visa_support_required" in constraints:
            visa_constraint = constraints.get("visa", constraints.get("visa_support_required", {}))
            required_value = visa_constraint.get("value")
            if required_value:
                # Sprint 2b: visa signal handled as soft preference, not hard job filter.
                pass

        # Career level constraint
        if "career_level" in constraints:
            required_level = constraints["career_level"].get("value")
            if required_level:
                job_level = str(job.get("seniority", "")).lower()
                required_level_lower = str(required_level).lower()
                if required_level_lower not in job_level and job_level not in required_level_lower:
                    matches = False

        # Role/title constraint
        if "target_role" in constraints:
            required_role = constraints["target_role"].get("value", "")
            if required_role:
                job_title = str(job.get("title", "")).lower()
                required_role_lower = str(required_role).lower()
                # Flexible matching - check if role appears in title
                if required_role_lower not in job_title:
                    matches = False

        # Profession constraint (similar to target_role)
        if "profession" in constraints or "current_role" in constraints:
            profession_constraint = constraints.get("profession", constraints.get("current_role", {}))
            required_prof = profession_constraint.get("value", "")
            if required_prof:
                job_title = str(job.get("title", "")).lower()
                required_prof_lower = str(required_prof).lower()
                if required_prof_lower not in job_title:
                    matches = False

        # Skills constraint
        if "skills" in constraints:
            required_skills = constraints["skills"].get("value", [])
            if required_skills:
                if isinstance(required_skills, str):
                    required_skills = [required_skills]
                # SC-1: prefer extracted_skills (real skills from description) over tags (PL keywords)
                job_skills = job.get("extracted_skills") or job.get("tags") or job.get("required_skills") or []
                job_skills_lower = [str(s).lower() for s in job_skills if s]
                required_skills_lower = [str(s).lower() for s in required_skills if s]
                # At least one skill must match
                if not any(rs in js or js in rs for rs in required_skills_lower for js in job_skills_lower):
                    matches = False

        # Languages constraint
        if "languages" in constraints:
            required_langs = constraints["languages"].get("value", [])
            if required_langs:
                if isinstance(required_langs, str):
                    required_langs = [required_langs]
                job_lang = job.get("language")
                job_langs = [job_lang] if job_lang else []
                job_langs_lower = [str(l).lower() for l in job_langs if l]
                required_langs_lower = [str(l).lower() for l in required_langs if l]
                if not any(rl in jl or jl in rl for rl in required_langs_lower for jl in job_langs_lower):
                    matches = False

        # work_arrangement: jobs table has no such column. Removed — was dropping ALL jobs.
        # M0a SC-5 will add work arrangement filtering via title/description inference.

        if matches:
            matching.append(job)

    return matching


# ============================================
# SIMPLIFIED JOB SCORING (2024-12-30)
# Uses query_context directly instead of constraint_strength
# ============================================

LEVEL_ORDER = ["junior", "intern", "entry", "mid", "senior", "staff", "principal", "lead", "director", "vp", "c-level", "executive"]


def _score_jobs_by_context(
    jobs: List[Dict],
    query_context: Dict[str, Any],
    thread_id: str = "unknown",
    explicit_fields: Set[str] = None
) -> List[Dict]:
    """
    Score jobs by how well they match user's query criteria.

    UPDATED (2025-01-05): Added HARD MUST FILTER stage for explicit fields.

    TWO-STAGE PROCESS:
    1. HARD FILTER: If a field is EXPLICIT (in explicit_fields set), jobs that
       don't match are EXCLUDED entirely. This ensures explicit constraints
       are treated as MUST requirements, not soft preferences.
    2. POINT SCORING: After filtering, remaining jobs are scored for ranking.

    HARD FILTER RULES (explicit fields only):
    - visa_sponsorship EXPLICIT + user wants visa → jobs without visa EXCLUDED
    - career_level EXPLICIT → incompatible level jobs EXCLUDED
    - work_env_type EXPLICIT → non-matching arrangement EXCLUDED

    POINT SCORING (unchanged):
    - Role match: 2 points
    - Career level compatible: 1 point
    - Skills overlap: 1-2 points
    - Language match: 1-2 points
    - Visa match: 1-2 points
    - Work arrangement match: 2 points

    Threshold: score >= 2 = Tier A (after hard filter)

    Args:
        jobs: List of job dicts
        query_context: Normalized fields from user query/profile
        thread_id: For logging
        explicit_fields: Set of field names that were explicitly set by user
            (MUST constraints). If None, no hard filtering is applied.

    Returns:
        List of jobs with score >= 2 (matching jobs) after hard filtering
    """
    if not jobs:
        return []

    if not query_context:
        # No context - return all jobs as matching (no filtering)
        return jobs

    explicit_fields = explicit_fields or set()

    # === EXTRACT ALL QUERY CRITERIA ===

    # Role-level criteria (existing)
    target_role = query_context.get("target_role") or query_context.get("profession")
    career_level = query_context.get("career_level")
    user_skills = query_context.get("skills") or []

    # Company-level criteria that affect job relevance (NEW)
    target_industry = query_context.get("target_industry") or query_context.get("industry")
    user_languages = query_context.get("languages") or query_context.get("work_language") or []
    visa_required = query_context.get("visa_support_required") or query_context.get("visa")
    work_env = query_context.get("work_env_type")

    # Location constraint (CRITICAL FIX: was being ignored entirely)
    user_location = query_context.get("location")

    # Normalize to lists/sets
    if isinstance(user_skills, str):
        user_skills = [user_skills]
    if isinstance(user_languages, str):
        user_languages = [user_languages]

    user_skills_set = set(str(s).lower() for s in user_skills if s)
    user_languages_set = set(str(l).lower() for l in user_languages if l)

    # === DETERMINE QUERY TYPE ===
    # What did the user explicitly focus on?

    has_role_criteria = bool(target_role or career_level or user_skills_set)
    is_industry_focused = bool(target_industry) and not has_role_criteria
    is_visa_focused = bool(visa_required)
    is_language_focused = bool(user_languages_set)
    is_work_env_focused = bool(work_env)
    is_location_focused = bool(user_location)  # CRITICAL: Location constraint

    logger.info(
        f"[{thread_id}] Query criteria: industry={bool(target_industry)}, "
        f"role={has_role_criteria}, visa={is_visa_focused}, "
        f"language={is_language_focused}, work_env={is_work_env_focused}, "
        f"location={user_location}"
    )
    logger.info(f"[{thread_id}] Explicit fields for MUST filtering: {explicit_fields}")

    # ============================================================
    # STAGE 1: HARD FILTER - Explicit fields are MUST constraints
    # Jobs that fail explicit constraints are EXCLUDED entirely
    # This ensures "visa required" actually requires visa, not just boosts it
    # ============================================================
    if explicit_fields:
        filtered_jobs = []
        excluded_count = {"visa": 0, "career_level": 0, "target_role": 0}

        for job in jobs:
            exclude = False
            exclude_reason = None

            # Visa: MUST if explicit
            if ("visa_support_required" in explicit_fields or "visa" in explicit_fields) and visa_required:
                if job.get("visa_sponsorship") is False:
                    exclude = True
                    exclude_reason = "no visa sponsorship"
                    excluded_count["visa"] += 1

            # Career level: MUST if explicit
            if not exclude and "career_level" in explicit_fields and career_level:
                job_level = job.get("seniority")
                if not _is_level_compatible(career_level, job_level):
                    exclude = True
                    exclude_reason = f"level incompatible ({job_level} vs {career_level})"
                    excluded_count["career_level"] += 1

            # work_arrangement: removed — jobs table has no such column. See M0a SC-5.

            # Target role: MUST if explicit (for strict role matching)
            if not exclude and "target_role" in explicit_fields and target_role:
                job_title = str(job.get("title", "")).lower()
                target_role_lower = str(target_role).lower()
                # Check if role appears in job title
                if target_role_lower not in job_title and not any(
                    word in job_title for word in target_role_lower.split() if len(word) > 3
                ):
                    exclude = True
                    exclude_reason = f"role mismatch ({job_title})"
                    excluded_count["target_role"] += 1

            # Location: MUST if explicit (CRITICAL FIX - was completely missing)
            # Exclude jobs in wrong locations (e.g., Nigeria job when user wants London)
            if not exclude and "location" in explicit_fields and user_location:
                job_location = str(job.get("location", "")).lower()
                user_location_lower = str(user_location).lower()
                # Flexible match: "London" matches "London, UK", "London, England", etc.
                if user_location_lower not in job_location and job_location not in user_location_lower:
                    # Also check for common variations
                    location_match = False
                    # Extract city name (first part before comma)
                    user_city = user_location_lower.split(",")[0].strip()
                    job_city = job_location.split(",")[0].strip() if job_location else ""
                    if user_city and job_city and (user_city in job_city or job_city in user_city):
                        location_match = True
                    if not location_match:
                        exclude = True
                        exclude_reason = f"location mismatch ({job_location} vs {user_location})"
                        excluded_count["location"] = excluded_count.get("location", 0) + 1

            if exclude:
                logger.debug(f"[{thread_id}] HARD FILTER: Excluding job '{job.get('title')}' - {exclude_reason}")
            else:
                filtered_jobs.append(job)

        # Log hard filter results
        total_excluded = sum(excluded_count.values())
        if total_excluded > 0:
            logger.info(
                f"[{thread_id}] HARD FILTER: {len(filtered_jobs)}/{len(jobs)} jobs pass MUST constraints "
                f"(excluded: visa={excluded_count['visa']}, level={excluded_count['career_level']}, "
                f"role={excluded_count['target_role']}, location={excluded_count.get('location', 0)})"
            )

        # Use filtered jobs for the rest of processing
        jobs = filtered_jobs

    # === LOCATION FILTER (even if not in explicit_fields) ===
    # If user specified a location, filter jobs by location regardless of explicit_fields
    # This handles the case where location comes from profile or is implicit in query
    if user_location and jobs:
        user_location_lower = str(user_location).lower()
        user_city = user_location_lower.split(",")[0].strip()

        location_filtered_jobs = []
        for job in jobs:
            job_location = str(job.get("location", "")).lower()
            job_city = job_location.split(",")[0].strip() if job_location else ""

            # Match if locations overlap
            if (user_location_lower in job_location or
                job_location in user_location_lower or
                (user_city and job_city and (user_city in job_city or job_city in user_city))):
                location_filtered_jobs.append(job)

        if len(location_filtered_jobs) < len(jobs):
            logger.info(
                f"[{thread_id}] LOCATION FILTER: {len(location_filtered_jobs)}/{len(jobs)} jobs in {user_location}"
            )
            jobs = location_filtered_jobs

    # === INDUSTRY-FOCUSED QUERY (no role criteria) ===
    # User asked for companies in an industry → all jobs there are relevant
    # This is the TIER A REGRESSION FIX
    if is_industry_focused:
        logger.info(f"[{thread_id}] Industry-focused query - all {len(jobs)} jobs are relevant (Tier A fix)")
        for job in jobs:
            job["_match_score"] = 2
            job["_match_reasons"] = [f"role at {target_industry} company"]
        return jobs

    # === SCORE EACH JOB ===
    matching_jobs = []

    for job in jobs:
        score = 0
        reasons = []

        # 1. Role/profession match (2 points)
        # Uses ontology synonyms + boundary-aware regex for precision
        # "Quality Engineer" matches "QA Engineer", "SDET" but NOT "Backend Engineer"
        if target_role:
            job_title = str(job.get("title", ""))
            if _match_role_with_ontology(target_role, job_title, thread_id):
                score += 2
                reasons.append("role match")

        # 2. Career level compatibility (1 point)
        if career_level:
            if _is_level_compatible(career_level, job.get("seniority")):
                score += 1
                reasons.append("level match")

        # 3. Skills overlap (2 points for 2+, 1 for 1)
        # SC-1: prefer extracted_skills (real skills from description) over tags (PL keywords)
        job_skills = job.get("extracted_skills") or job.get("tags") or job.get("required_skills") or []
        job_skills_set = set(str(s).lower() for s in job_skills if s)

        if user_skills_set and job_skills_set:
            overlap = len(user_skills_set & job_skills_set)
            if overlap >= 2:
                score += 2
                reasons.append(f"{overlap} skills match")
            elif overlap >= 1:
                score += 1
                reasons.append("1 skill match")

        # 4. Language match - NOW 2 POINTS when explicit (upgraded from 1)
        job_lang = job.get("language")
        job_languages = [job_lang] if job_lang else []
        job_languages_set = set(str(l).lower() for l in job_languages if l)

        if user_languages_set and job_languages_set:
            if user_languages_set & job_languages_set:
                # 2 points if language was explicit focus, 1 point otherwise
                score += 2 if is_language_focused else 1
                reasons.append("language match")

        # 5. Visa sponsorship - NOW 2 POINTS when explicit (upgraded from 1)
        if visa_required:
            # Sprint 2b: keep soft signal when visa is requested.
            score += 1 if is_visa_focused else 0

        # work_arrangement scoring: removed — jobs table has no such column. See M0a SC-5.

        # Job matches if score >= 2
        if score >= 2:
            job["_match_score"] = score
            job["_match_reasons"] = reasons
            matching_jobs.append(job)
            logger.debug(f"[{thread_id}] Job '{job.get('title')}' matches with score={score}: {reasons}")

    logger.info(f"[{thread_id}] Job matching: {len(matching_jobs)}/{len(jobs)} jobs match (score >= 2)")
    return matching_jobs


def _is_level_compatible(user_level: str, job_level: str) -> bool:
    """
    Check if user's career level is compatible with job level.

    Compatible means: same level OR within one level (user can apply to slightly higher).

    Args:
        user_level: User's career level
        job_level: Job's required level

    Returns:
        True if compatible
    """
    if not user_level or not job_level:
        return False

    # Normalize levels
    user_norm = str(user_level).lower().replace("_", " ")
    job_norm = str(job_level).lower().replace("_", " ")

    # Direct match
    if user_norm in job_norm or job_norm in user_norm:
        return True

    # Level hierarchy compatibility (user can apply to same or one level up/down)
    user_idx = next((i for i, l in enumerate(LEVEL_ORDER) if l in user_norm), -1)
    job_idx = next((i for i, l in enumerate(LEVEL_ORDER) if l in job_norm), -1)

    if user_idx >= 0 and job_idx >= 0:
        return abs(user_idx - job_idx) <= 1  # Within one level

    return False


def validate_tiered_companies(companies: List[Dict]) -> bool:
    """
    Validate output has tier + reason for all companies (AC4 guardrail).

    Args:
        companies: List of company dicts

    Returns:
        True if valid

    Raises:
        ValueError if any company missing tier or reason
    """
    for c in companies:
        company_name = c.get("name", c.get("id", "unknown"))
        if "tier" not in c:
            logger.error(f"Company '{company_name}' missing tier - adding default")
            c["tier"] = "C"
            c["tier_reason"] = "Tier not computed"
        elif c["tier"] not in {"A", "B", "C"}:
            logger.error(f"Invalid tier for '{company_name}': {c['tier']} - fixing to C")
            c["tier"] = "C"
            c["tier_reason"] = f"Invalid tier: {c.get('tier')}"
        if "tier_reason" not in c:
            c["tier_reason"] = "Reason not provided"
    return True


def sort_by_tier_then_score(companies: List[Dict]) -> List[Dict]:
    """
    Sort companies by tier (A > B > C) then by score (descending).

    Args:
        companies: List of company dicts with tier and composite_score/relevance_score

    Returns:
        Sorted list
    """
    tier_priority = {"A": 0, "B": 1, "C": 2}
    return sorted(
        companies,
        key=lambda c: (
            tier_priority.get(c.get("tier", "C"), 2),
            -(c.get("composite_score") or c.get("relevance_score") or c.get("overall_score") or 0)
        )
    )
