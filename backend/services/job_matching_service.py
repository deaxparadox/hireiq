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
from typing import Dict, List, Optional, Set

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
    # P3 FIX: Use actual column names from jobs table
    # The jobs table has 'required_skills' (list) not 'requirements' (text)
    job_required_skills = job.get("required_skills", []) or []
    if isinstance(job_required_skills, list):
        job_requirements_text = " ".join(str(s) for s in job_required_skills)
    else:
        job_requirements_text = str(job_required_skills)
    job_seniority = job.get("seniority", "") or ""

    # Combine job text for matching (prioritize title > skills > seniority)
    job_text = f"{job_title} {job_requirements_text} {job_seniority}".lower()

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
        if user_profile.get("target_role") or user_profile.get("skills"):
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

            # Then try required_skills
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
            skills = user_profile.get("skills", [])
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
        skills = user_profile.get("skills", [])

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

            skills = user_profile.get("skills", [])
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
