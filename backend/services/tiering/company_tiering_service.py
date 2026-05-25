"""
Company Tiering Service - CANONICAL tiering engine for all surfaces.

This is the SINGLE SOURCE OF TRUTH for company tier assignments.
Used by /chat, /browse, and saved companies.

CAREER INTELLIGENCE MATCHING SYSTEM (2026-01-15)
================================================

Philosophical Shift:
- Old question: "Can this person apply to this job?"
- New question: "Where is this person advantaged?"

Tier Definitions (Eligibility Class-Based):
- Tier A: "Jobs For You" - Company has jobs matching TARGET ROLE via ontology
- Tier B: "Jobs Using Your Skills" - Company has jobs using skills, different role
- Tier C: "Companies to Explore" - Career intelligence (industry adjacency)

CRITICAL INVARIANTS:
1. MatchClass is CATEGORICAL: A job is ROLE or SKILLS or INDUSTRY - never multiple
2. Tier = Highest Present Class: company.tier = max(job.match_class for job in jobs)
3. No Score Can Fix a Semantic Lie: Skills-only matches NEVER become Tier A
4. Tier Labels Are Honest: "3 jobs for QA Engineers" not "3 matching jobs"

NOTE (Sprint 2b): target_company_type, visa_sponsorship_required, and remote_preference
have no matching company/job columns after Sprint 2b drops them. Use these as LLM 
reranking context only (Story 16), not as database WHERE filters. See PRIORITIZATION.md.

Created: 2024-12-24
Consolidated: 2026-01-14 (became single tiering engine)
Career Intelligence Refactor: 2026-01-15 (eligibility classes replace point scoring)
"""

import logging
import re
from typing import Dict, List, Optional, Any, TypedDict, Literal, Tuple, Set
from datetime import datetime, timedelta, timezone
from enum import Enum

import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from services.search.job_matching_service import (
    compute_job_relevance_reason,
    _match_role_with_ontology,  # Shared role matching logic (ontology-based)
)
from services.tiering.apply_now_composite_scoring import compute_apply_now_composite_score
from config.search_config import TIERING_MAX_TOTAL_JOBS, TIERING_MAX_JOBS_PER_COMPANY

logger = logging.getLogger(__name__)


def _strip_placeholder(val: Optional[str]) -> Optional[str]:
    """Return None for bracket-wrapped template placeholders like '[Your Preferred Language]'."""
    if not val:
        return None
    v = val.strip()
    return None if v.startswith("[") else v


# =============================================================================
# ELIGIBILITY CLASS SYSTEM (Career Intelligence Matching)
# =============================================================================
# A job is classified into ONE eligibility class based on categorical matching.
# This replaces the point-based scoring system that allowed semantic inflation.
# =============================================================================

class MatchClass(Enum):
    """
    Categorical JOB-LEVEL match classification.

    GPT 5.2 INVARIANT: job.match_class is categorical truth: ROLE | SKILLS | NONE
    Industry relevance is COMPANY-LEVEL, not job-level.

    INVARIANT: A job is ONE class. Period. Never multiple.
    This prevents semantic lies like "kind of a role match".

    Priority order: ROLE > SKILLS > NONE
    - ROLE match = Tier A
    - SKILLS match (no role) = Tier B
    - NONE = not counted for tiering
    """
    ROLE = "role"           # Job title matches user's target_role via ontology
    SKILLS = "skills"       # Job requires 2+ of user's skills, different role
    NONE = "none"           # No match - job doesn't contribute to tier


def is_role_match(
    job_title: str,
    target_role: str,
    thread_id: str = "unknown",
    *,
    target_role_keys: Optional[List[str]] = None,
) -> bool:
    """
    Determine if job title matches user's target role via ontology.

    This is the CATEGORICAL gate for Tier A. A job either IS or ISN'T a role match.
    No partial matches, no "close enough" - binary truth.

    Uses ontology synonyms for semantic matching:
    - "Quality Engineer" matches "QA Engineer", "Test Engineer", "SDET"
    - Does NOT match "Backend Engineer", "Android Engineer"

    Multi-role: comma-separated roles use OR semantics — a job matching
    ANY of the listed roles qualifies. Consistent with how
    _sig_industry_alignment splits comma-separated industries.

    Args:
        job_title: The job's title
        target_role: User's target role(s) from profile (may be comma-separated)
        thread_id: For logging
        target_role_keys: Pre-resolved ontology keys from L1 normalization.
                          When provided, iterates over keys directly (no comma-split)
                          and passes each to _match_role_with_ontology(role_key=...).

    Returns:
        True if job title semantically matches any target role
    """
    if not job_title or (not target_role and not target_role_keys):
        return False

    # Structured path: iterate over pre-resolved keys (no comma-split needed)
    if target_role_keys:
        return any(
            _match_role_with_ontology(
                target_role or "", job_title, thread_id, role_key=key
            )
            for key in target_role_keys
        )

    # Fallback: comma-split raw string (backward compat)
    parts = [p.strip() for p in target_role.split(",") if p.strip()]
    return any(_match_role_with_ontology(part, job_title, thread_id) for part in parts)


# ---------------------------------------------------------------------------
# Profession adjacency gate for Tier B
# ---------------------------------------------------------------------------
# ISCO 2-digit groups that represent the same business domain across
# the manager (1xxx) and professional (2xxx) / technician (3xxx) tracks.
#
# NOTE: {12, 24} (Commercial managers ↔ Business professionals) was
# intentionally REMOVED — it bridged unrelated roles like Marketing
# Manager (1221) ↔ Energy Trader (2411).  Narrower 4-digit pairs below
# replace it for genuine adjacencies.
_ISCO_CROSS_TRACK = {
    frozenset({"13", "21"}),  # Production managers ↔ Engineering professionals
    frozenset({"13", "31"}),  # Production managers ↔ Engineering technicians
    frozenset({"25", "35"}),  # ICT professionals ↔ ICT technicians
    frozenset({"11", "12"}),  # Chief executives ↔ Administrative managers
    frozenset({"22", "32"}),  # Health professionals ↔ Health technicians
}

# Narrow 4-digit ISCO pairs for commercial/business roles.
# Only genuine function-adjacent pairs — e.g. Marketing Manager (1221)
# ↔ Marketing Professional (2431), NOT Marketing Manager ↔ Energy Trader.
_ISCO_4DIGIT_CROSS_TRACK = {
    frozenset({"1221", "2431"}),  # Marketing/Sales managers ↔ Marketing/Sales professionals
    frozenset({"1221", "2432"}),  # Marketing managers ↔ PR/Communications professionals
    frozenset({"1221", "2422"}),  # Marketing managers ↔ Market research analysts
    frozenset({"1219", "2421"}),  # Operations/Project managers ↔ Management consultants/analysts
    frozenset({"1212", "2423"}),  # HR managers ↔ HR professionals
    frozenset({"1213", "2421"}),  # Strategy/Product managers ↔ Business analysts
}


def _get_isco_code(profession_key: str) -> Optional[str]:
    """Return the full ISCO code for a profession ontology key, or None."""
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            return None
        entry = cache.profession_taxonomy.get("professions", {}).get(profession_key)
        if entry:
            code = entry.get("isco_code", "")
            return code if len(code) >= 2 else None
    except (ImportError, AttributeError, RuntimeError):
        pass
    return None


def _get_isco_prefix(profession_key: str) -> Optional[str]:
    """Return the 2-digit ISCO prefix for a profession ontology key, or None."""
    code = _get_isco_code(profession_key)
    return code[:2] if code else None


def _resolve_job_to_profession_key(job_title: str) -> Optional[str]:
    """Try to resolve a free-text job title to an ontology profession key."""
    try:
        from core.ontology_cache import get_ontology_cache
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            return None
        result = cache.lookup_term(job_title, "profession")
        if result and result.get("key"):
            return result["key"]
    except (ImportError, AttributeError, RuntimeError):
        pass
    return None


def is_profession_adjacent(
    job_title: str,
    target_role_keys: Optional[List[str]],
    target_role: Optional[str] = None,
) -> bool:
    """
    Check if a job title is in the same profession family as the target role.

    Uses ISCO 2-digit codes: same group OR compatible cross-track pair
    (e.g., marketing managers 12xx ↔ marketing professionals 24xx).

    Returns True if adjacent, False if not (or if either side can't be resolved).
    When target_role_keys is empty/None and target_role is empty, returns True
    (no gate to apply).
    """
    # No target role → skip the gate entirely
    if not target_role_keys and not target_role:
        return True

    # Resolve job title to profession key → ISCO codes
    job_prof_key = _resolve_job_to_profession_key(job_title)
    if not job_prof_key:
        return False  # Can't identify the job's profession → deny

    job_isco_full = _get_isco_code(job_prof_key)
    if not job_isco_full:
        return False
    job_isco = job_isco_full[:2]

    # Collect ISCO codes (both 2-digit prefixes and full codes) for target roles
    target_iscos: Set[str] = set()
    target_iscos_full: Set[str] = set()
    if target_role_keys:
        for key in target_role_keys:
            full = _get_isco_code(key)
            if full:
                target_iscos.add(full[:2])
                target_iscos_full.add(full)

    # Fallback: resolve raw target_role string
    if not target_iscos and target_role:
        for part in target_role.split(","):
            part = part.strip()
            if not part:
                continue
            resolved_key = _resolve_job_to_profession_key(part)
            if resolved_key:
                full = _get_isco_code(resolved_key)
                if full:
                    target_iscos.add(full[:2])
                    target_iscos_full.add(full)

    if not target_iscos:
        return True  # Can't resolve target role → skip gate (don't block)

    # Check: same 2-digit ISCO group
    if job_isco in target_iscos:
        return True

    # Check: compatible 2-digit cross-track pair
    for t_isco in target_iscos:
        if frozenset({job_isco, t_isco}) in _ISCO_CROSS_TRACK:
            return True

    # Check: compatible 4-digit cross-track pair (narrower commercial/business)
    for t_full in target_iscos_full:
        if frozenset({job_isco_full, t_full}) in _ISCO_4DIGIT_CROSS_TRACK:
            return True

    return False


def get_adjacent_skills(skill: str) -> Dict[str, Any]:
    """
    Get adjacent/related skills from the ontology.

    Uses ontology.lookup_term() which returns:
    - related_skills: directly adjacent skills (Python → Django, Flask)
    - synonyms: same skill, different names (Python → Python3, Py)
    - category/subcategory: for category-based adjacency

    Args:
        skill: The skill to look up

    Returns:
        Dict with:
        - exact: normalized skill name
        - related: List of related skills (adjacency weight: 0.5)
        - synonyms: List of synonyms (adjacency weight: 1.0, same as exact)
        - category: skill category for fallback matching
    """
    try:
        from core.ontology_cache import get_ontology_cache
        ontology = get_ontology_cache()

        result = ontology.lookup_term(skill, ontology_type='skill')
        if not result:
            return {
                "exact": skill.lower(),
                "related": [],
                "synonyms": [],
                "category": None
            }

        return {
            "exact": result.get("canonical", skill).lower(),
            "related": [s.lower() for s in result.get("related_skills", [])],
            "synonyms": [s.lower() for s in result.get("synonyms", [])],
            "category": result.get("category")
        }
    except (ImportError, AttributeError, KeyError, TypeError, ValueError) as e:
        # TD1-2: Ontology cache is best-effort; suppress expected dependency/shape failures.
        logger.debug(f"Skill adjacency lookup failed for {skill}: {e}")
        return {
            "exact": skill.lower(),
            "related": [],
            "synonyms": [],
            "category": None
        }


def compute_skill_match_score(
    user_skills: List[str],
    job_skills: List[str]
) -> Dict[str, Any]:
    """
    Compute skill match score using ontology adjacency.

    Scoring:
    - Exact match: 1.0 (user has Python, job needs Python)
    - Synonym match: 1.0 (user has Python, job needs Python3)
    - Adjacent match: 0.5 (user has Python, job needs Django)

    Args:
        user_skills: User's skills list
        job_skills: Job's required skills

    Returns:
        Dict with:
        - score: float - total weighted score
        - exact_matches: List[str] - exact skill matches
        - adjacent_matches: List[Tuple[str, str]] - (user_skill, job_skill) pairs
        - match_count: int - equivalent match count (for threshold)
    """
    if not user_skills or not job_skills:
        return {
            "score": 0.0,
            "exact_matches": [],
            "adjacent_matches": [],
            "match_count": 0
        }

    # Normalize job skills
    job_skills_set = set(str(s).lower() for s in job_skills if s)

    exact_matches = []
    adjacent_matches = []
    total_score = 0.0

    # Two-pass approach: exact/synonym matches first, then adjacent.
    # This prevents adjacent matches from consuming job skills that
    # are exact matches for other user skills (iteration order bug).

    # Pre-compute adjacency info for all user skills
    adjacency_map = {}
    for user_skill in user_skills:
        if user_skill:
            adjacency_map[user_skill] = get_adjacent_skills(user_skill)

    # Pass 1: exact + synonym matches (score: 1.0 each)
    matched_job_skills = set()
    matched_user_skills = set()

    for user_skill, adjacency in adjacency_map.items():
        user_skill_lower = adjacency["exact"]
        if user_skill_lower in job_skills_set and user_skill_lower not in matched_job_skills:
            exact_matches.append(user_skill)
            matched_job_skills.add(user_skill_lower)
            matched_user_skills.add(user_skill)
            total_score += 1.0
            continue

        for synonym in adjacency["synonyms"]:
            if synonym in job_skills_set and synonym not in matched_job_skills:
                exact_matches.append(user_skill)
                matched_job_skills.add(synonym)
                matched_user_skills.add(user_skill)
                total_score += 1.0
                break

    # Pass 2: adjacent/related matches (score: 0.5 each)
    # Only for user skills that didn't match in Pass 1
    for user_skill, adjacency in adjacency_map.items():
        if user_skill in matched_user_skills:
            continue
        for related in adjacency["related"]:
            if related in job_skills_set and related not in matched_job_skills:
                adjacent_matches.append((user_skill, related))
                matched_job_skills.add(related)
                total_score += 0.5
                break

    # Calculate equivalent match count (for threshold comparison)
    # 2 adjacent matches = 1 exact match
    match_count = len(exact_matches) + (len(adjacent_matches) // 2)

    return {
        "score": total_score,
        "exact_matches": exact_matches,
        "adjacent_matches": adjacent_matches,
        "match_count": match_count
    }


def is_skills_match(
    job: Dict[str, Any],
    user_skills: List[str],
    min_overlap: int = 2
) -> bool:
    """
    Determine if job requires user's skills (but isn't a role match).

    IMPORTANT: This should only be called for jobs that FAILED is_role_match().
    Skills-only matches are explicitly Tier B, never Tier A.

    SKILL ADJACENCY (2026-01-15):
    Uses ontology to find related skills. A user with "Python" gets credit
    for jobs requiring "Django" or "Flask" (adjacent skills).

    Scoring:
    - Exact match: 1.0 points
    - Adjacent match: 0.5 points
    - Threshold: score >= min_overlap (default: 2.0)

    Args:
        job: Job dict with descriptive text fields
        user_skills: User's skills list
        min_overlap: Minimum skill score required (default: 2)

    Returns:
        True if job skill score >= min_overlap
    """
    if not user_skills:
        return False

    # Get job's required skills (SC-1: prefer extracted_skills, fallback to tags)
    # extracted_skills = real skills from description via Gemini
    # tags = PredictLeads keywords (low quality, mostly garbage)
    job_skills = job.get("extracted_skills") or job.get("tags") or job.get("required_skills") or []
    if not job_skills:
        return False

    # Compute skill match score using ontology adjacency
    match_result = compute_skill_match_score(user_skills, job_skills)

    # Use score for threshold (allows adjacent matches to contribute)
    return match_result["score"] >= min_overlap


def classify_job(
    job: Dict[str, Any],
    target_role: Optional[str],
    user_skills: List[str],
    thread_id: str = "unknown",
    *,
    target_role_keys: Optional[List[str]] = None,
    career_level: Optional[str] = None,
) -> Tuple[MatchClass, str]:
    """
    Classify a single job into exactly ONE eligibility class.

    INVARIANT: Returns ONE class. The order of checks enforces priority:
    1. Role match → CLASS A (Tier A)
    2. Skills match → CLASS B (Tier B)
    3. Otherwise → CLASS NONE (not shown)

    Args:
        job: Job dict with title/description fields.
        target_role: User's target role (can be None)
        user_skills: User's skills list
        thread_id: For logging
        target_role_keys: Pre-resolved ontology keys from L1 normalization.
                          Passed through to is_role_match() to skip redundant lookups.
        career_level: User's career level (e.g. "director", "senior").
                      Used for seniority caveat on Tier A — does NOT block,
                      only adjusts reason text.

    Returns:
        Tuple of (MatchClass, human-readable match reason)
    """
    job_title = job.get("title", "")

    # Priority 1: Role match → Tier A
    if (target_role or target_role_keys) and is_role_match(
        job_title, target_role or "", thread_id,
        target_role_keys=target_role_keys,
    ):
        reason = f"Matches your target role: {target_role or 'target role'}"
        # Seniority caveat: if job level is lower than user level, flag it.
        # Does NOT block Tier A — only adds informational caveat.
        job_seniority = job.get("seniority")
        if career_level and job_seniority:
            user_idx = _resolve_level_idx(career_level)
            job_idx = _resolve_level_idx(job_seniority)
            if user_idx >= 0 and job_idx >= 0 and job_idx < user_idx - 1:
                reason += " (may be below your target level)"
        return MatchClass.ROLE, reason

    # Priority 2: Skills match (no role) → Tier B
    # Gate: skill overlap AND profession adjacency (same ISCO family)
    # Threshold >= 2: requires at least 2 exact matches (or 4 adjacent).
    # Prevents a single generic skill (Market Analysis, Risk Management,
    # Project Management) from creating Tier B on its own.
    job_skills = job.get("extracted_skills") or job.get("tags") or []
    if job_skills and user_skills:
        match_result = compute_skill_match_score(user_skills, job_skills)
        if match_result["score"] >= 2:
            # Profession adjacency gate: job must be in the same business
            # function as target role.  Without this, a Sales Trader with
            # overlapping "Market Analysis" skill gets Tier B for a
            # Marketing Director — misleading.
            if not is_profession_adjacent(job_title, target_role_keys, target_role):
                logger.debug(
                    "[%s] Tier B denied for '%s': skills overlap but different profession family",
                    thread_id, job_title,
                )
                return MatchClass.NONE, ""

            # Build reason string with exact and adjacent matches
            skills_parts = []
            if match_result["exact_matches"]:
                skills_parts.extend(match_result["exact_matches"][:2])
            if match_result["adjacent_matches"]:
                # Show adjacent as "Python→Django"
                for user_skill, job_skill in match_result["adjacent_matches"][:2]:
                    if len(skills_parts) < 3:
                        skills_parts.append(f"{user_skill}→{job_skill}")
            skills_str = ", ".join(skills_parts[:3])
            return MatchClass.SKILLS, f"Uses your skills: {skills_str}"

    # Priority 3: No match
    return MatchClass.NONE, ""


def _get_matched_skills(job: Dict[str, Any], user_skills: List[str]) -> List[str]:
    """
    Get the list of skills that overlap between job and user.

    SKILL ADJACENCY (2026-01-15): Now includes adjacent matches.
    """
    job_skills = job.get("extracted_skills") or job.get("tags") or []  # SC-1: prefer extracted_skills
    if not job_skills or not user_skills:
        return []

    match_result = compute_skill_match_score(user_skills, job_skills)

    # Return exact matches first, then adjacent
    matched = list(match_result["exact_matches"])
    for user_skill, job_skill in match_result["adjacent_matches"]:
        matched.append(f"{user_skill}→{job_skill}")
    return matched


# =============================================================================
# CAREER LEVEL COMPATIBILITY
# =============================================================================
from services.filtering.constants import LEVEL_ORDER, LEVEL_ALIASES


def _resolve_level_idx(raw: str) -> int:
    """Resolve a level string to its LEVEL_ORDER index. Returns -1 if unresolvable."""
    # Normalise separators to hyphen (unifies c_level, c level, c-level → c-level)
    norm = str(raw).lower().strip().replace("_", "-").replace(" ", "-")
    norm = re.sub(r"-+", "-", norm)

    # 1. Exact match in LEVEL_ORDER
    if norm in LEVEL_ORDER:
        return LEVEL_ORDER.index(norm)

    # 2. LEVEL_ALIASES lookup — try hyphenated form, then original space-form.
    #    Multi-word aliases ("engineering manager", "head of") use spaces as keys.
    space_form = str(raw).lower().strip().replace("_", " ")
    space_form = re.sub(r"\s+", " ", space_form)
    for candidate in (norm, space_form):
        if candidate in LEVEL_ALIASES:
            target = LEVEL_ALIASES[candidate]
            if target in LEVEL_ORDER:
                return LEVEL_ORDER.index(target)

    # 3. Token-based scan — whole words only (prevents "lead" matching in "leader")
    #    Sorted longest-first so "c-level" wins over "lead" on short inputs.
    tokens = set(re.findall(r"[a-z0-9-]+", str(raw).lower()))
    for level in sorted(LEVEL_ORDER, key=len, reverse=True):
        if level in tokens:
            return LEVEL_ORDER.index(level)

    return -1


def _is_level_compatible(user_level: str, job_level: str) -> bool:
    """Return True if user's career level is compatible with a job's seniority level.

    Compatible means: same level OR within one step in LEVEL_ORDER.
    """
    if not user_level or not job_level:
        return False
    if str(user_level).lower().strip() == str(job_level).lower().strip():
        return True
    user_idx = _resolve_level_idx(user_level)
    job_idx = _resolve_level_idx(job_level)
    if user_idx >= 0 and job_idx >= 0:
        return abs(user_idx - job_idx) <= 1
    return False


# =============================================================================
# SOURCE NORMALIZATION (Fix for "database" vs "db" mismatch bug)
# =============================================================================
# Canonical source values used in the tiering contract
DB_SOURCE = "db"
LLM_SOURCE = "llm"

# Recognized DB source variants (for backward compatibility)
# NOTE: grounded_search kept separate to preserve provenance
_DB_SOURCE_VARIANTS = {"db", "database", "grounded_search", "supabase"}

# Explicit LLM source values (these should NEVER be treated as DB)
_LLM_SOURCE_EXPLICIT = {"llm", "llm_generated"}


def _normalize_source(source: str | None, has_company_id: bool = False) -> str:
    """
    Normalize source to canonical 'db' or 'llm'.

    Logic priority:
    1. If source explicitly indicates LLM → return 'llm'
    2. If source is a known DB variant → return 'db'
    3. If source is unknown + has_company_id → return 'db' (trust the ID)
    4. If source is unknown + no company_id → return 'llm'
    5. If source is None + has_company_id → return 'db'
    6. If source is None + no company_id → return 'llm'

    Args:
        source: Raw source value from company dict
        has_company_id: Whether the company has a valid company_id/id

    Returns:
        'db' or 'llm'
    """
    if source is None:
        return DB_SOURCE if has_company_id else LLM_SOURCE

    source_lower = source.lower()

    # Explicit LLM sources always return LLM (even if company_id exists)
    if source_lower in _LLM_SOURCE_EXPLICIT:
        return LLM_SOURCE

    # Known DB sources return DB
    if source_lower in _DB_SOURCE_VARIANTS:
        return DB_SOURCE

    # Unknown source - trust company_id presence
    return DB_SOURCE if has_company_id else LLM_SOURCE


def assign_tier_label(
    company: Dict[str, Any],
    has_matching_jobs: bool = False
) -> str:
    """
    Assign tier label to a single company.

    Tier Definitions (same as compute_company_tiers):
    - Tier A: DB company + ≥1 matching job
    - Tier B: DB company + 0 matching jobs
    - Tier C: LLM company (no company_id)

    Args:
        company: Company dict with id/company_id and source fields
        has_matching_jobs: Whether the company has jobs matching user's criteria

    Returns:
        "A", "B", or "C"
    """
    company_id = company.get("id") or company.get("company_id")
    raw_source = company.get("source")
    normalized_source = _normalize_source(raw_source, has_company_id=bool(company_id))

    # Tier C: LLM-generated companies (no company_id or explicit LLM source)
    if not company_id or normalized_source != DB_SOURCE:
        return "C"

    # Tier A: DB company with matching jobs
    # Tier B: DB company without matching jobs
    return "A" if has_matching_jobs else "B"


# Type definitions for the backend contract
class MatchingContext(TypedDict, total=False):
    """Context used for matching jobs to user intent."""
    origin: Literal["chat", "matches"]
    query: Optional[str]
    intent: Optional[str]
    filters: Optional[Dict[str, Any]]
    user_profile: Optional[Dict[str, Any]]


class TieredCompany(TypedDict, total=False):
    """
    Backend contract for company cards with tier information.

    CAREER INTELLIGENCE MATCHING (2026-01-15):
    - tier_reason: Human-readable, honest tier explanation
    - jobs_by_class: Jobs grouped by eligibility class (A=role, B=skills)

    Tier Definitions (Eligibility Class-Based):
    - Tier A: "Jobs For You" - has role-matching jobs
    - Tier B: "Jobs Using Your Skills" - has skills-matching jobs (no role match)
    - Tier C: "Companies to Explore" - career intelligence only
    """
    # Core company fields
    company_id: Optional[str]
    name: str
    website: Optional[str]
    location: Optional[str]
    industries: Optional[List[str]]
    categories: Optional[List[str]]
    open_job_count: Optional[int]
    salary_range: Optional[str]
    description: Optional[str]

    # Tier fields (REQUIRED)
    tier: Literal["A", "B", "C"]
    # Sprint 3b Story 1: public match quality (no Tier letters in HTTP payloads)
    match_quality: Optional[Literal["role_match", "skills_match"]]
    composite_score: Optional[int]  # Story 11: 0-100 score used for threshold actions
    score_breakdown: Optional[Dict[str, Any]]  # Sprint 3b Story 2 weighted components
    agent_action: Optional[Literal["auto_draft", "recommend", "watchlist", "ignore"]]
    tier_reason: Optional[str]  # Human-readable reason (e.g., "3 jobs for QA Engineers")
    is_verified: bool
    has_matching_jobs: bool
    matching_job_count: int  # DEPRECATED: Use role_match_job_count + skills_match_job_count
    matching_jobs: Optional[List[Dict[str, Any]]]  # Actual matching job objects for saving
    has_open_jobs: bool  # Whether company has any open jobs (not just matching)

    # Eligibility class job counts (NEW - GPT 5.2 recommendation)
    # These replace the vague "matching_job_count" with honest, categorical counts
    role_match_job_count: int  # Jobs matching user's target ROLE (Tier A qualifier)
    skills_match_job_count: int  # Jobs using user's SKILLS, different role (Tier B qualifier)

    # Jobs by eligibility class (NEW - Career Intelligence Matching)
    # A = role-matching jobs, B = skills-matching jobs
    jobs_by_class: Optional[Dict[str, List[Dict[str, Any]]]]

    # Source/origin tracking
    source: Literal["db", "llm"]
    origin: Optional[Literal["chat", "matches"]]

    # Pass-through fields (preserved from input)
    industry: Optional[str]
    specialties: Optional[List[str]]
    employees_min: Optional[int]
    employees_max: Optional[int]
    location_data: Optional[List[Dict[str, Any]]]
    company_name_full: Optional[str]
    description_short: Optional[str]
    ticker: Optional[str]
    language: Optional[str]
    match_reasons: Optional[List[str]]
    positioning_advice: Optional[List[str]]
    career_intelligence: Optional[Dict[str, Any]]
    relevance_score: Optional[float]

    # Graph ranking fields (Week 1 - ontology-powered P→I traversal)
    graph_score: Optional[float]  # Employment share weight (e.g., 0.25 = 25%)
    graph_why: Optional[str]  # Human-readable explanation


# Fallback message from job_matching_service when no specific match is found
GENERIC_JOB_FALLBACK = "Active role at this company (from our jobs database)"


class CompanyTieringService:
    """
    Centralized service for computing company tiers.

    Uses the SAME job matching logic as View Jobs endpoint.
    """

    def __init__(self, supabase_client=None):
        """
        Initialize tiering service.

        Args:
            supabase_client: Optional Supabase client. If not provided,
                           will attempt to get from db_auth_manager.
        """
        self._supabase = supabase_client
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")

    @property
    def supabase(self):
        """Lazy-load Supabase client."""
        if self._supabase is None:
            from utils.db_auth import db_auth_manager
            if db_auth_manager.is_available():
                self._supabase = db_auth_manager.supabase
        return self._supabase

    async def compute_company_tiers(
        self,
        companies: List[Dict[str, Any]],
        matching_context: MatchingContext,
        explicit_fields: Optional[Set[str]] = None,
        max_companies: int = 10
    ) -> List[TieredCompany]:
        """
        Compute tiers for a list of candidate companies.

        CAREER INTELLIGENCE MATCHING (2026-01-15): Now uses ELIGIBILITY CLASSES
        instead of point-based scoring.

        TIER ASSIGNMENT (Eligibility Class-Based):
        - Tier A: "Jobs For You" - Company has ≥1 job matching user's TARGET ROLE
        - Tier B: "Jobs Using Your Skills" - Company has jobs using skills (no role match)
        - Tier C: "Companies to Explore" - No jobs OR career intelligence only

        CRITICAL INVARIANT: Skills-only matches = Tier B, NEVER Tier A.
        This prevents the semantic lie of "73 matching jobs" when none match the role.

        Args:
            companies: List of company dicts (mix of DB companies + LLM fallback)
            matching_context: Context for job matching (origin, query, profile)
            explicit_fields: Deprecated - kept for API compatibility
            max_companies: Maximum number of companies to return

        Returns:
            List of TieredCompany objects, sorted A -> B -> C
        """
        if not companies:
            return []

        origin = matching_context.get("origin", "matches")
        user_profile = matching_context.get("user_profile")

        # Extract criteria from BOTH root level AND filters dict
        filters = matching_context.get("filters") or {}
        search_context = {
            "query": matching_context.get("query"),
            "intent": matching_context.get("intent"),
            "filters": filters,
            "target_industry": matching_context.get("target_industry") or filters.get("target_industry"),
            "target_role": matching_context.get("target_role") or filters.get("target_role"),
            "career_level": matching_context.get("career_level") or filters.get("career_level"),
            "skills": matching_context.get("skills") or filters.get("skills"),
            "location": matching_context.get("location") or filters.get("location"),
            "visa_support_required": matching_context.get("visa_support_required") or filters.get("visa_support_required"),
            "work_env_type": matching_context.get("work_env_type") or filters.get("work_env_type"),
            "languages": matching_context.get("languages") or filters.get("languages"),
            "origin": origin
        }

        # Get target_role for tier labels
        target_role = search_context.get("target_role")
        if not target_role and user_profile:
            target_role = user_profile.get("target_role")

        self.logger.info(f"Computing tiers for {len(companies)} companies (origin={origin}, target_role='{target_role}')")

        # Note: there used to be a get_user_assessments fetch here, plumbed
        # through to compute_apply_now_composite_score. The receiving
        # function accepted the parameter but never read it — pure dead
        # I/O on every tiering request. The unified scorer in
        # services/search/ranker.py:~898 does its own assessments fetch
        # for the components that actually use it (overall_credibility,
        # technical_depth, communication_clarity feed into the
        # seniority_role signal there).

        # Separate verified (DB) companies from unverified (LLM) companies
        verified_companies = []
        unverified_companies = []

        for c in companies:
            company_id = c.get("id") or c.get("company_id")
            raw_source = c.get("source")
            normalized_source = _normalize_source(raw_source, has_company_id=bool(company_id))

            if company_id and normalized_source == DB_SOURCE:
                verified_companies.append(c)
            else:
                unverified_companies.append(c)

        self.logger.info(f"  - Verified (DB): {len(verified_companies)}")
        self.logger.info(f"  - Unverified (LLM): {len(unverified_companies)}")

        # Batch fetch jobs for all verified companies
        jobs_by_company = await self._batch_fetch_jobs(verified_companies)

        # =================================================================
        # HARD CONSTRAINT FILTERING (before classification)
        # Remove impossible jobs based on language and location.
        # Note: Level/country filtering removed - fields don't exist in user_profiles.
        # =================================================================
        from services.filtering import FactFilterService

        filter_service = FactFilterService()

        # Build user profile dict for filtering
        # Only use fields that actually exist in the user_profiles database table
        #
        # SIGNAL QUALITY - LANGUAGE FILTERING:
        # - Primary: job.language (from PredictLeads "Job Language" column)
        # - If job.language is NULL: job is FLAGGED as LANGUAGE_UNKNOWN, NOT removed
        # - company.working_language is used for SCORING (job_matching_service), not filtering
        # - After re-ingestion, expect ~99% job.language population
        #
        # SIGNAL QUALITY - SKILLS MATCHING:
        # - required_skills contains PredictLeads Keywords (tags like "Internship")
        # - NOT real skills extracted from job descriptions
        # - Treat skill matching as approximate, not precise
        user_for_filtering = {
            "id": user_profile.get("id", "") if user_profile else "",
            "language": _strip_placeholder(user_profile.get("working_language_pref")) if user_profile else None,
            "location": user_profile.get("target_location") if user_profile else None,
            # Story 6: deal-breakers for fact filter (no onsite, no startups, etc.)
            "deal_breakers": user_profile.get("deal_breakers") if user_profile else None,
        }

        # Story 6: Enrich jobs with company_size for deal-breaker filtering ("no startups")
        company_by_id = {(c.get("id") or c.get("company_id")): c for c in verified_companies if (c.get("id") or c.get("company_id"))}
        for cid, company_jobs in jobs_by_company.items():
            company = company_by_id.get(cid) or {}
            # Sprint 2b: derive size category from employees_min/max
            emp_min = company.get("employees_min") or 0
            size_cat = "enterprise" if emp_min > 1000 else "mid_market" if emp_min > 200 else "startup" if emp_min > 0 else None
            for job in company_jobs:
                if size_cat and "company_size" not in job:
                    job["company_size"] = size_cat

        # Filter each company's jobs
        total_removed = 0
        original_job_counts: Dict[str, int] = {}
        for company_id in list(jobs_by_company.keys()):
            company_jobs = jobs_by_company[company_id]
            original_job_counts[company_id] = len(company_jobs)
            filter_result = filter_service.filter(company_jobs, user_for_filtering)
            jobs_by_company[company_id] = filter_result["kept_jobs"]
            total_removed += filter_result["stats"]["removed"]

        if total_removed > 0:
            self.logger.info(f"[filtering] Removed {total_removed} impossible jobs across all companies")

        # =================================================================
        # HARD COMPANY-LEVEL PRE-FILTERS (language + visa)
        # Applied after job filtering. Companies excluded here are dropped
        # entirely — not assigned Tier C — because no applicable job exists.
        # =================================================================
        _visa_required = (str(user_profile.get("visa_sponsorship_required") or "").strip().lower() == "yes") if user_profile else False
        _raw_lang = (user_profile.get("working_language_pref") or "").strip() if user_profile else ""
        _user_lang = "" if _raw_lang.startswith("[") else _raw_lang

        if _visa_required or _user_lang:
            pre_filter_excluded: Set[str] = set()
            for _company in verified_companies:
                _cid = str(_company.get("id") or _company.get("company_id"))
                _remaining = jobs_by_company.get(_cid, [])
                _orig = original_job_counts.get(_cid, 0)

                # Language: company had jobs but all were language-filtered out → hard exclude
                if _user_lang and _orig > 0 and len(_remaining) == 0:
                    pre_filter_excluded.add(_cid)
                    continue

                # Visa: user needs sponsorship and every remaining job explicitly denies it
                if _visa_required and _remaining:
                    if all(j.get("visa_sponsorship") is False for j in _remaining):
                        pre_filter_excluded.add(_cid)
                        continue

            if pre_filter_excluded:
                self.logger.info(
                    f"[pre-filter] Hard excluded {len(pre_filter_excluded)} companies "
                    f"(language/visa incompatible)"
                )
                verified_companies = [
                    c for c in verified_companies
                    if str(c.get("id") or c.get("company_id")) not in pre_filter_excluded
                ]

        # =================================================================
        # ELIGIBILITY CLASS-BASED TIER ASSIGNMENT
        # =================================================================
        # Tier A: Has ≥1 ROLE MATCH job (job title matches target_role)
        # Tier B: Has ≥1 SKILLS MATCH job (uses skills, different role)
        #         OR has jobs but none match (has_open_jobs=True)
        # Tier C: No jobs at all
        # =================================================================
        tier_a_companies = []
        tier_b_companies = []
        tier_c_no_jobs = []

        for company in verified_companies:
            company_id = str(company.get("id") or company.get("company_id"))
            company_jobs = jobs_by_company.get(company_id, [])
            total_job_count = len(company_jobs)

            # If company has NO jobs, assign Tier C
            if total_job_count == 0:
                tiered = self._build_tiered_company(
                    company=company,
                    tier="C",
                    is_verified=True,
                    has_matching_jobs=False,
                    matching_job_count=0,
                    matching_jobs=None,
                    has_open_jobs=False,
                    source="db",
                    origin=origin,
                    tier_reason="No active job listings found"
                )
                tier_c_no_jobs.append(tiered)
                continue

            # Classify jobs by eligibility class (ROLE vs SKILLS)
            total_count, all_matching, jobs_by_class = self._get_matching_jobs(
                jobs=company_jobs,
                origin=origin,
                search_context=search_context,
                user_profile=user_profile,
                explicit_fields=explicit_fields
            )

            role_match_jobs = jobs_by_class.get("A", [])
            skills_match_jobs = jobs_by_class.get("B", [])

            # TIER ASSIGNMENT LOGIC (Eligibility Class-Based)
            # ------------------------------------------------
            # Priority 1: Has role matches → Tier A
            # Priority 2: Has skills matches (no role) → Tier B
            # Priority 3: Has jobs but no matches → Tier C (no actionable jobs)

            if role_match_jobs:
                # TIER A: "Jobs For You" - has role-matching jobs
                tier_reason = self._format_tier_a_reason(len(role_match_jobs), target_role)
                tiered = self._build_tiered_company(
                    company=company,
                    tier="A",
                    is_verified=True,
                    has_matching_jobs=True,
                    matching_job_count=len(role_match_jobs),
                    matching_jobs=role_match_jobs,
                    has_open_jobs=True,
                    source="db",
                    origin=origin,
                    tier_reason=tier_reason,
                    jobs_by_class=jobs_by_class
                )
                tier_a_companies.append(tiered)

            elif skills_match_jobs:
                # TIER B: "Jobs Using Your Skills" - has skills matches, no role match
                tier_reason = self._format_tier_b_reason(len(skills_match_jobs), skills_match_jobs)
                tiered = self._build_tiered_company(
                    company=company,
                    tier="B",
                    is_verified=True,
                    has_matching_jobs=True,  # Has skills-matching jobs
                    matching_job_count=len(skills_match_jobs),
                    matching_jobs=skills_match_jobs,
                    has_open_jobs=True,
                    source="db",
                    origin=origin,
                    tier_reason=tier_reason,
                    jobs_by_class=jobs_by_class
                )
                tier_b_companies.append(tiered)

            else:
                # TIER C: Has jobs but none match user's criteria (neither role nor skills)
                # These companies are "interesting" but have no actionable jobs for the user
                tier_reason = f"{total_job_count} jobs available (none match your profile)"
                tiered = self._build_tiered_company(
                    company=company,
                    tier="C",
                    is_verified=True,
                    has_matching_jobs=False,
                    matching_job_count=0,
                    matching_jobs=None,
                    has_open_jobs=True,
                    source="db",
                    origin=origin,
                    tier_reason=tier_reason,
                    jobs_by_class={"A": [], "B": []}
                )
                tier_c_no_jobs.append(tiered)

        # Build Tier C for unverified (LLM) companies
        tier_c_companies = []
        for company in unverified_companies:
            tiered = self._build_tiered_company(
                company=company,
                tier="C",
                is_verified=False,
                has_matching_jobs=False,
                matching_job_count=0,
                matching_jobs=None,
                has_open_jobs=False,
                source="llm",
                origin=origin,
                tier_reason="Unverified company (career intelligence)"
            )
            tier_c_companies.append(tiered)

        self.logger.info(
            f"Tier results (eligibility-based): "
            f"A={len(tier_a_companies)} (role match), "
            f"B={len(tier_b_companies)} (skills match), "
            f"C={len(tier_c_no_jobs) + len(tier_c_companies)} (no match/no jobs/unverified)"
        )

        # Market view + profession_key for Apply Now composite scoring.
        story2_market_view = None
        story2_profession_key = None
        target_role_for_market = search_context.get("target_role") or (user_profile.get("target_role") if user_profile else None)
        if target_role_for_market:
            try:
                from services.user.portfolio_service import portfolio_service
                from core.ontology_cache import get_ontology_cache
                from services.hiring_signals_service import get_hiring_signals_service

                cache = get_ontology_cache()
                _, role_meta = cache.normalize_term(target_role_for_market, "profession")
                profession_key = role_meta.get("key", target_role_for_market)
                if not profession_key:
                    profession_key = str(target_role_for_market).lower().replace(" ", "_")
                story2_profession_key = profession_key
                market_view = await portfolio_service._build_market_view(
                    target_role_for_market, profession_key, target_role_for_market,
                    hs_service=await get_hiring_signals_service(),
                )
                story2_market_view = market_view
                if market_view and market_view.industries:
                    opportunity_score_map = {
                        "sweet_spot": 6, "high_leverage": 5, "niche": 4,
                        "competitive": 3, "hot_crowded": 2, "tough": 1,
                    }
                    industry_to_opportunity: Dict[str, int] = {}
                    for item in market_view.industries:
                        score = opportunity_score_map.get(item.opportunity_label, 3)
                        industry_to_opportunity[item.industry_key] = score
                        industry_to_opportunity[item.industry_name] = score

                    def assign_opportunity(c: Dict) -> None:
                        key = c.get("industry") or (c.get("industries") or [None])[0]
                        score = industry_to_opportunity.get(key, 3) if key else 3
                        c["opportunity_score"] = score
                        if key and key in industry_to_opportunity:
                            for it in market_view.industries:
                                if it.industry_key == key or it.industry_name == key:
                                    c["opportunity_label"] = it.opportunity_label
                                    break

                    for lst in (tier_a_companies, tier_b_companies, tier_c_no_jobs, tier_c_companies):
                        for c in lst:
                            assign_opportunity(c)
                    self.logger.info("Applied market opportunity scoring within tiers")
            except (KeyError, TypeError, ValueError) as e:
                self.logger.warning("Market opportunity scoring skipped: %s", e)

        # Split Tier B: companies with open jobs first, then those without
        # Within each group, already sorted by score
        tier_b_with_jobs = [c for c in tier_b_companies if c.get("has_open_jobs")]
        tier_b_no_jobs = [c for c in tier_b_companies if not c.get("has_open_jobs")]

        self.logger.info(f"  Tier B breakdown: {len(tier_b_with_jobs)} with jobs, {len(tier_b_no_jobs)} without")
        self.logger.info(f"  Tier C: {len(tier_c_no_jobs)} verified with no jobs, {len(tier_c_companies)} unverified")

        # Log top scores per tier for debugging
        if tier_a_companies:
            top_a_score = tier_a_companies[0].get("composite_score") or tier_a_companies[0].get("relevance_score") or 0
            self.logger.info(f"  Tier A top score: {top_a_score}")
        if tier_b_companies:
            top_b_score = tier_b_companies[0].get("composite_score") or tier_b_companies[0].get("relevance_score") or 0
            self.logger.info(f"  Tier B top score: {top_b_score}")

        # Combine in tier order: A → B(with jobs) → B(no jobs) → C(no jobs DB) → C(unverified)
        result = []
        result.extend(tier_a_companies)
        result.extend(tier_b_with_jobs)
        result.extend(tier_b_no_jobs)
        result.extend(tier_c_no_jobs)  # Verified companies with 0 jobs
        result.extend(tier_c_companies)  # Unverified (LLM) companies

        # Story 11 + Sprint 3b Story 2: composite score (weighted formula for Apply Now A/B).
        for tiered_company in result:
            if tiered_company.get("tier") in ("A", "B") and tiered_company.get("has_matching_jobs"):
                # CI-2: Build context dict with user_preferences for scoring
                scoring_context = {
                    "user_preferences": matching_context.get("user_preferences", [])
                }
                score, breakdown = compute_apply_now_composite_score(
                    tiered_company,
                    search_context,
                    user_profile or {},
                    story2_market_view,
                    story2_profession_key,
                    context=scoring_context,  # CI-2: Pass preferences for exclusion logic
                )
                tiered_company["composite_score"] = score
                tiered_company["score_breakdown"] = breakdown
            else:
                tiered_company["composite_score"] = self._compute_composite_score_legacy(
                    company=tiered_company,
                    search_context=search_context,
                    user_profile=user_profile or {},
                )
                tiered_company["score_breakdown"] = None

        # Shim: downstream consumers expect relevance_score (0-1 float)
        for c in result:
            c["relevance_score"] = (c.get("composite_score") or 0) / 100.0

        # Sort by (tier_priority, -composite_score)
        def _final_apply_now_sort_key(c: Dict[str, Any]) -> Tuple[int, int]:
            tier_pri = {"A": 0, "B": 1, "C": 2}.get(str(c.get("tier", "C")), 2)
            return tier_pri, -(int(c.get("composite_score") or 0))

        result.sort(key=_final_apply_now_sort_key)

        # Apply max_companies limit
        return result[:max_companies]

    async def _batch_fetch_jobs(
        self,
        companies: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Batch-fetch jobs for all verified companies in one DB query.

        Jobs come ONLY from the jobs table - no fallback to active_job_count.

        Args:
            companies: List of verified company dicts with id field

        Returns:
            Dict mapping company_id -> list of jobs
        """
        if not companies or not self.supabase:
            return {}

        # Extract company IDs
        company_ids = []
        for c in companies:
            cid = c.get("id") or c.get("company_id")
            if cid:
                company_ids.append(str(cid))

        if not company_ids:
            return {}

        try:
            # Job query configuration:
            # - No 60-day last_seen_at filter (include all open jobs)
            # - Total job limit: 1000 (increased from 500 to handle larger result sets)
            # - Per-company limit: 100 (ensures fair distribution)
            MAX_TOTAL_JOBS = TIERING_MAX_TOTAL_JOBS
            MAX_JOBS_PER_COMPANY = TIERING_MAX_JOBS_PER_COMPANY

            # SIGNAL QUALITY NOTE:
            # - language: Job-specific language requirement
            # - salary_min/max: Available for future salary filtering
            # Sprint 3b Story 2: onet + first_seen_at + structured job locations for composite scoring.
            # SC-1: Added extracted_skills column for real skills (not PredictLeads keywords)
            result = await self.supabase.table('jobs').select(
                'id, company_id, title, description, seniority, location, location_data, status, '
                'posted_at, last_seen_at, first_seen_at, language, salary_min, salary_max, '
                'salary_min_usd, salary_max_usd, salary_time_unit, employment_type, '
                'categories, tags, extracted_skills, onet_code, onet_family, '
                'onet_occupation, source_url'
            ).in_('company_id', company_ids).eq(
                'status', 'open'
            ).limit(MAX_TOTAL_JOBS).execute()

            jobs = result.data if result.data else []
            self.logger.info(f"Fetched {len(jobs)} jobs for {len(company_ids)} companies (limit={MAX_TOTAL_JOBS})")

            # Group by company_id with per-company cap
            jobs_by_company: Dict[str, List[Dict]] = {}
            for job in jobs:
                cid = str(job.get("company_id", ""))
                if cid not in jobs_by_company:
                    jobs_by_company[cid] = []
                if len(jobs_by_company[cid]) < MAX_JOBS_PER_COMPANY:
                    jobs_by_company[cid].append(job)

            return jobs_by_company

        except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; job fetch should only degrade on expected DB/transport/shape errors.
            self.logger.exception("Failed to batch-fetch jobs")
            return {}

    def _classify_jobs_by_eligibility(
        self,
        jobs: List[Dict[str, Any]],
        target_role: Optional[str],
        user_skills: List[str],
        user_location: Optional[str] = None,
        thread_id: str = "unknown"
    ) -> Dict[MatchClass, List[Dict[str, Any]]]:
        """
        Classify jobs into eligibility classes using CATEGORICAL matching.

        CAREER INTELLIGENCE MATCHING SYSTEM (2026-01-15)
        ================================================

        This replaces the old point-based scoring system that allowed semantic inflation.
        A job is classified into EXACTLY ONE class based on categorical truth:

        1. Role Match (CLASS A) → job title matches target_role via ontology
        2. Skills Match (CLASS B) → job requires 2+ user skills, NOT a role match
        3. None → job doesn't qualify for either class

        CRITICAL INVARIANT: Skills-only matches NEVER become Tier A.

        Args:
            jobs: List of job dicts
            target_role: User's target role (from profile)
            user_skills: User's skills list (from profile)
            user_location: Optional location filter
            thread_id: For logging

        Returns:
            Dict mapping MatchClass to list of jobs in that class
        """
        if not jobs:
            return {MatchClass.ROLE: [], MatchClass.SKILLS: [], MatchClass.NONE: []}

        # Apply location filter first if specified.
        #
        # CA (matches): user_location can arrive as a string ("Netherlands",
        # "Amsterdam, Netherlands") OR as a list after country-expansion
        # normalization (["Amsterdam, Netherlands", "Rotterdam, Netherlands",
        # ...]). Previously this did `str(user_location).lower()` which on a
        # list produces the Python repr "['amsterdam, netherlands', ...]"
        # whose first `split(",")[0]` is "['amsterdam" -- matches nothing.
        # Result: every job got filtered out before classification, matches
        # page showed zero.
        if user_location:
            if isinstance(user_location, (list, tuple)):
                location_strings = [str(loc).lower() for loc in user_location if loc]
            else:
                location_strings = [str(user_location).lower()]

            # Build the set of (full_str, city_part, country_part) tuples we
            # accept as a location match. Country expansion gives us both
            # cities AND the trailing country in each entry, so split each
            # "City, Country" and collect BOTH parts.
            accept_terms: set[str] = set()
            for loc in location_strings:
                for part in loc.split(","):
                    p = part.strip()
                    if p:
                        accept_terms.add(p)

            filtered_jobs = []
            for job in jobs:
                job_location = str(job.get("location", "")).lower()
                if not job_location:
                    continue
                # Split job location too; match if ANY job part matches ANY
                # accept term (substring match either direction).
                job_parts = {p.strip() for p in job_location.split(",") if p.strip()}

                match = False
                for jp in job_parts:
                    for at in accept_terms:
                        if jp == at or at in jp or jp in at:
                            match = True
                            break
                    if match:
                        break

                if match:
                    filtered_jobs.append(job)

            if len(filtered_jobs) < len(jobs):
                self.logger.info(
                    f"[{thread_id}] Location filter: {len(filtered_jobs)}/{len(jobs)} jobs match "
                    f"(terms={sorted(accept_terms)[:5]}{'...' if len(accept_terms) > 5 else ''})"
                )
            jobs = filtered_jobs

        # Classify each job into exactly one eligibility class
        classified: Dict[MatchClass, List[Dict[str, Any]]] = {
            MatchClass.ROLE: [],
            MatchClass.SKILLS: [],
            MatchClass.NONE: []
        }

        for job in jobs:
            match_class, match_reason = classify_job(
                job=job,
                target_role=target_role,
                user_skills=user_skills,
                thread_id=thread_id
            )

            # Add match metadata to job
            job_with_class = {
                **job,
                "_match_class": match_class.value,
                "_match_reason": match_reason,
                "relevance_reason": match_reason if match_reason else "Active role at this company"
            }

            classified[match_class].append(job_with_class)

        # Log classification results
        self.logger.info(
            f"[{thread_id}] Job classification: "
            f"ROLE={len(classified[MatchClass.ROLE])}, "
            f"SKILLS={len(classified[MatchClass.SKILLS])}, "
            f"NONE={len(classified[MatchClass.NONE])}"
        )

        return classified

    def _get_matching_jobs(
        self,
        jobs: List[Dict[str, Any]],
        origin: str,
        search_context: Dict[str, Any],
        user_profile: Optional[Dict[str, Any]],
        explicit_fields: Optional[Set[str]] = None
    ) -> Tuple[int, List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
        """
        Get matching jobs classified by eligibility class.

        CAREER INTELLIGENCE MATCHING (2026-01-15): Now uses categorical eligibility
        classes instead of point-based scoring.

        TIER ASSIGNMENT LOGIC:
        - If ANY job is CLASS A (role match) → Company is Tier A
        - Else if ANY job is CLASS B (skills match) → Company is Tier B
        - Else → Company is Tier B (has jobs, none match) or Tier C (no jobs)

        CRITICAL INVARIANT: Skills-only matches result in Tier B, NEVER Tier A.
        This prevents the semantic lie of "73 matching jobs" when none match the role.

        Args:
            jobs: List of job dicts
            origin: "chat" or "matches"
            search_context: Search context with query, intent, filters
            user_profile: User's profile dict
            explicit_fields: Set of field names for MUST filtering (deprecated)

        Returns:
            Tuple of:
            - total_matching_count: Count of role + skills matches
            - matching_jobs: List of ALL matching jobs (role + skills)
            - jobs_by_class: Dict with "A" and "B" keys mapping to job lists
        """
        if not jobs:
            return 0, [], {"A": [], "B": []}

        # === EXTRACT USER CRITERIA ===
        target_role = None
        user_skills = []
        user_location = None

        if search_context:
            target_role = search_context.get("target_role") or search_context.get("profession")
            user_skills = search_context.get("skills") or []
            user_location = search_context.get("location")
            if not user_location and search_context.get("filters"):
                user_location = search_context["filters"].get("location")

        if user_profile:
            target_role = target_role or user_profile.get("target_role")
            # SCHEMA: user_profiles.resume_skills contains user's skills
            user_skills = user_skills or user_profile.get("resume_skills") or []
            # SCHEMA: user_profiles.target_location contains user's target location
            user_location = user_location or user_profile.get("target_location")

        # Normalize skills to list
        if isinstance(user_skills, str):
            user_skills = [user_skills]

        # === EXTRACT ADDITIONAL CRITERIA FOR HARD FILTER ===
        visa_required = None
        career_level = None
        work_env = None
        target_industry = None
        target_salary: Optional[int] = None

        if search_context:
            visa_required = search_context.get("visa_support_required") or search_context.get("visa")
            career_level = search_context.get("career_level")
            work_env = search_context.get("work_env_type")
            target_industry = search_context.get("target_industry") or search_context.get("industry")

        if user_profile:
            # Story 6: profile field is visa_sponsorship_required.
            visa_required = visa_required or user_profile.get("visa_sponsorship_required")
            # career_level: comes from LLM extraction only (not a user_profiles column).
            work_env = work_env or user_profile.get("remote_preference")
            raw_target_salary = user_profile.get("target_salary")
            if raw_target_salary is not None and raw_target_salary != "":
                try:
                    v = int(raw_target_salary)
                    if v > 0:
                        target_salary = v
                except (TypeError, ValueError):
                    target_salary = None

        explicit_fields = explicit_fields or set()

        self.logger.info(
            f"Eligibility classification: target_role='{target_role}', "
            f"skills={len(user_skills)}, location='{user_location}', "
            f"explicit_fields={explicit_fields}"
        )

        # ============================================================
        # STAGE 0: SALARY FILTER (SC-2)
        # Uses min_salary_fulltime as floor. Annualizes monthly salaries.
        # Prefers salary_min_usd (normalized) over salary_min (local currency).
        # Jobs with no salary data are KEPT (only ~48% of jobs have salary).
        # ============================================================
        min_salary = None
        if user_profile:
            raw_min = user_profile.get("min_salary_fulltime")
            if raw_min is not None and raw_min != "":
                try:
                    v = int(raw_min)
                    if v > 0:
                        min_salary = v
                except (TypeError, ValueError):
                    pass
        if not min_salary and target_salary:
            min_salary = int(target_salary * 0.8)

        if min_salary and jobs:
            kept = []
            excluded = 0
            for job in jobs:
                job_max = job.get("salary_max_usd") or job.get("salary_max")
                try:
                    job_max_v = int(job_max) if job_max is not None and job_max != "" else None
                except (TypeError, ValueError):
                    job_max_v = None

                if job_max_v is not None:
                    time_unit = str(job.get("salary_time_unit") or "").lower()
                    if time_unit in ("monthly", "month", "per_month"):
                        job_max_v = job_max_v * 12

                    if job_max_v < min_salary:
                        excluded += 1
                        continue

                kept.append(job)

            if excluded:
                self.logger.info(
                    f"Salary filter: excluded {excluded}/{len(jobs)} jobs "
                    f"(annualized salary_max < {min_salary}, min_salary_fulltime)"
                )
            jobs = kept

        # ============================================================
        # STAGE 1: HARD FILTER - Explicit fields are MUST constraints
        # Parity with job_matching_service._score_jobs_by_context
        # ============================================================
        if explicit_fields:
            filtered_jobs = []

            for job in jobs:
                exclude = False

                # Visa: MUST if explicit
                if ("visa_support_required" in explicit_fields or "visa" in explicit_fields) and visa_required:
                    if job.get("visa_sponsorship") is False:
                        exclude = True

                # Career level: MUST if explicit
                if not exclude and "career_level" in explicit_fields and career_level:
                    job_level = job.get("seniority")
                    if not _is_level_compatible(career_level, job_level):
                        exclude = True

                # work_arrangement: removed — jobs table has no such column. See M0a SC-5.

                # Target role: MUST if explicit
                if not exclude and "target_role" in explicit_fields and target_role:
                    job_title = str(job.get("title", "")).lower()
                    target_role_lower = str(target_role).lower()
                    if target_role_lower not in job_title and not any(
                        word in job_title for word in target_role_lower.split() if len(word) > 3
                    ):
                        exclude = True

                # Location: MUST if explicit
                if not exclude and "location" in explicit_fields and user_location:
                    job_location = str(job.get("location", "")).lower()
                    if isinstance(user_location, (list, tuple)):
                        user_location_lower = ", ".join(str(l).lower() for l in user_location if l)
                    else:
                        user_location_lower = str(user_location).lower()
                    if user_location_lower not in job_location and job_location not in user_location_lower:
                        user_city = user_location_lower.split(",")[0].strip()
                        job_city = job_location.split(",")[0].strip() if job_location else ""
                        if not (user_city and job_city and (user_city in job_city or job_city in user_city)):
                            exclude = True

                if not exclude:
                    filtered_jobs.append(job)

            if len(filtered_jobs) < len(jobs):
                self.logger.info(
                    f"HARD FILTER: {len(filtered_jobs)}/{len(jobs)} jobs pass MUST constraints"
                )
            jobs = filtered_jobs

        if not jobs:
            return 0, [], {"A": [], "B": []}

        # === INDUSTRY-FOCUSED QUERY (no role criteria) ===
        # Parity with job_matching_service: if user asked for companies in an
        # industry with no role/skills criteria, all jobs are relevant
        has_role_criteria = bool(target_role or career_level or user_skills)
        is_industry_focused = bool(target_industry) and not has_role_criteria

        if is_industry_focused:
            self.logger.info(f"Industry-focused query - all {len(jobs)} jobs are relevant")
            for job in jobs:
                job["_match_class"] = "A"
                job["_match_reason"] = f"role at {target_industry} company"
                job["relevance_reason"] = f"role at {target_industry} company"
            return len(jobs), jobs, {"A": jobs, "B": []}

        # Classify jobs by eligibility class
        classified = self._classify_jobs_by_eligibility(
            jobs=jobs,
            target_role=target_role,
            user_skills=user_skills,
            user_location=user_location,
            thread_id="tiering"
        )

        # Extract role matches (Tier A jobs) and skills matches (Tier B jobs)
        role_matches = classified[MatchClass.ROLE]
        skills_matches = classified[MatchClass.SKILLS]

        # Build jobs_by_class for the new data model
        jobs_by_class = {
            "A": role_matches,   # Jobs matching target role
            "B": skills_matches  # Jobs using skills (different role)
        }

        # Total matching = role + skills (for backward compatibility)
        all_matching = role_matches + skills_matches
        total_count = len(all_matching)

        self.logger.info(
            f"Eligibility results: {len(role_matches)} role matches (Tier A jobs), "
            f"{len(skills_matches)} skills matches (Tier B jobs)"
        )

        return total_count, all_matching, jobs_by_class

    def _format_tier_a_reason(self, count: int, target_role: Optional[str]) -> str:
        """
        Format tier A reason with honest, role-specific label.

        INVARIANT: Tier A label MUST mention the role.
        Good: "3 jobs for Quality Engineers"
        Bad: "3 matching jobs" (vague, hides what actually matched)
        """
        if target_role:
            # Pluralize role if needed
            role_display = target_role
            if not role_display.endswith("s") and count > 1:
                role_display = f"{role_display}s"
            return f"{count} job{'s' if count > 1 else ''} for {role_display}"
        else:
            return f"{count} role-matching job{'s' if count > 1 else ''}"

    def _format_tier_b_reason(
        self,
        count: int,
        skills_jobs: List[Dict[str, Any]]
    ) -> str:
        """
        Format tier B reason with honest, skills-specific label.

        INVARIANT: Tier B label MUST mention skills.
        Good: "5 jobs using Python, Selenium"
        Bad: "5 related jobs" (misleading, sounds like role match)
        """
        # Extract skills from job match reasons
        skills_mentioned = set()
        for job in skills_jobs[:5]:  # Sample first 5 jobs
            reason = job.get("_match_reason", "")
            if "Uses your skills:" in reason:
                skills_part = reason.replace("Uses your skills:", "").strip()
                for skill in skills_part.split(","):
                    skill = skill.strip()
                    if skill:
                        skills_mentioned.add(skill)

        if skills_mentioned:
            skills_str = ", ".join(list(skills_mentioned)[:3])
            return f"{count} job{'s' if count > 1 else ''} using {skills_str}"
        else:
            return f"{count} job{'s' if count > 1 else ''} using your skills"

    def _build_tiered_company(
        self,
        company: Dict[str, Any],
        tier: Literal["A", "B", "C"],
        is_verified: bool,
        has_matching_jobs: bool,
        matching_job_count: int,
        matching_jobs: Optional[List[Dict[str, Any]]],
        source: Literal["db", "llm"],
        origin: Optional[str],
        has_open_jobs: bool = False,
        tier_reason: Optional[str] = None,
        jobs_by_class: Optional[Dict[str, List[Dict[str, Any]]]] = None
    ) -> TieredCompany:
        """
        Build a TieredCompany dict with all required fields.

        CAREER INTELLIGENCE MATCHING (2026-01-15): Added tier_reason and jobs_by_class
        for honest, categorical tier labeling.

        Preserves pass-through fields from input company.
        """
        # Get company_id (None for Tier C)
        company_id = None
        if is_verified:
            company_id = company.get("id") or company.get("company_id")
            if company_id:
                company_id = str(company_id)

        # Extract industries array
        industries = company.get("industries")
        if not industries and company.get("industry"):
            industries = [company["industry"]]

        # Extract job counts by eligibility class
        role_match_count = len(jobs_by_class.get("A", [])) if jobs_by_class else 0
        skills_match_count = len(jobs_by_class.get("B", [])) if jobs_by_class else 0

        # Sprint 3b Story 1: surface match quality for Apply Now (parallel to internal tier)
        match_quality: Optional[str] = None
        if tier == "A":
            match_quality = "role_match"
        elif tier == "B":
            match_quality = "skills_match"

        # Build the tiered company
        tiered: TieredCompany = {
            # Core fields
            "company_id": company_id,
            "name": company.get("name", "Unknown"),
            "website": company.get("website"),
            "location": company.get("location"),
            "industries": industries,
            "description": company.get("description"),

            # Tier fields (REQUIRED by contract)
            "tier": tier,
            "tier_reason": tier_reason or "",  # Human-readable reason (NEW)
            "is_verified": is_verified,
            "has_matching_jobs": has_matching_jobs,
            "matching_job_count": matching_job_count,  # DEPRECATED: kept for backward compatibility
            "matching_jobs": matching_jobs,  # Actual job objects for saving with company
            "has_open_jobs": has_open_jobs,

            # Eligibility class job counts (GPT 5.2 recommendation - PREFERRED)
            "role_match_job_count": role_match_count,
            "skills_match_job_count": skills_match_count,

            # Jobs by eligibility class (NEW - Career Intelligence Matching)
            "jobs_by_class": jobs_by_class or {"A": [], "B": []},

            # Source/origin tracking
            "source": source,
            "origin": origin,

            # Pass-through fields
            "industry": company.get("industry") or (industries[0] if industries else None),
            "categories": company.get("categories"),
            "specialties": company.get("specialties"),
            "employees_min": company.get("employees_min"),
            "employees_max": company.get("employees_max"),
            "company_type": company.get("company_type"),
            "location_data": company.get("location_data"),
            "company_name_full": company.get("company_name_full"),
            "description_short": company.get("description_short"),
            "ticker": company.get("ticker"),
            "match_reasons": company.get("match_reasons"),
            "positioning_advice": company.get("positioning_advice"),
            "career_intelligence": company.get("career_intelligence"),
            "relevance_score": company.get("relevance_score"),

            # Graph ranking fields (Week 1 - ontology-powered P→I traversal)
            "graph_score": company.get("graph_score"),
            "graph_why": company.get("graph_why"),
        }

        if match_quality is not None:
            tiered["match_quality"] = match_quality

        # CONTRACT ASSERTION: Verify tier fields in dev/test only
        self._assert_tier_contract(tiered)

        return tiered

    def _compute_composite_score_legacy(
        self,
        company: Dict[str, Any],
        search_context: Dict[str, Any],
        user_profile: Dict[str, Any],
    ) -> int:
        """
        Story 11 legacy additive score for Tier C / non-Apply-Now rows.
        Apply Now (Tier A/B with matching jobs) uses Sprint 3b Story 2 weighted formula instead.
        Formula:
        tier_base + graph_score + skill_overlap + location_match + salary_fit
        If any deal-breaker triggers, return 0.
        """
        # Tier base gives coarse quality buckets.
        tier_base = {"A": 80, "B": 60, "C": 40}.get(str(company.get("tier", "C")), 40)
        score = float(tier_base)

        # Graph score contributes up to 10 points.
        raw_graph = company.get("graph_score")
        try:
            graph_value = float(raw_graph) if raw_graph is not None else 0.0
        except (TypeError, ValueError):
            graph_value = 0.0
        if graph_value > 0:
            score += max(0.0, min(10.0, graph_value * 10.0 if graph_value <= 1.0 else graph_value))

        # Skill overlap contributes up to 10 points, using job tags/categories + user resume_skills.
        user_skills = (search_context.get("skills") or user_profile.get("resume_skills") or [])
        user_skill_terms = {
            str(s).strip().lower() for s in user_skills
            if s is not None and str(s).strip()
        }
        skill_overlap_points = 0.0
        if user_skill_terms:
            job_terms: Set[str] = set()
            jobs_by_class = company.get("jobs_by_class") or {}
            jobs = list(jobs_by_class.get("A", [])) + list(jobs_by_class.get("B", []))
            for job in jobs:
                # SC-1: prefer extracted_skills (real skills) over tags (PL keywords)
                for tag in (job.get("extracted_skills") or job.get("tags") or []):
                    t = str(tag).strip().lower()
                    if t:
                        job_terms.add(t)
                for category in (job.get("categories") or []):
                    c = str(category).strip().lower()
                    if c:
                        job_terms.add(c)
                        job_terms.add(c.replace("_", " "))
            category_terms = company.get("categories") or []
            for category in category_terms:
                c = str(category).strip().lower()
                if c:
                    job_terms.add(c)
                    job_terms.add(c.replace("_", " "))
            overlap = len(user_skill_terms.intersection(job_terms))
            if overlap > 0:
                skill_overlap_points = min(10.0, overlap * 2.5)
                score += skill_overlap_points

        # Location match contributes up to 10 points.
        location_points = 0.0
        target_location = (
            search_context.get("location")
            or search_context.get("target_location")
            or user_profile.get("target_location")
            or ""
        )
        target_location_l = str(target_location).strip().lower()
        if target_location_l:
            location_blobs: List[str] = []
            if company.get("location"):
                location_blobs.append(str(company.get("location")).lower())
            for loc in (company.get("location_data") or []):
                if isinstance(loc, dict):
                    city = str(loc.get("city") or "").lower()
                    country = str(loc.get("country") or "").lower()
                    region = str(loc.get("region") or "").lower()
                    location_blobs.append(" ".join([city, country, region]).strip())
            merged_location = " ".join(location_blobs)
            if "remote" in target_location_l and "remote" in merged_location:
                location_points = 7.0
            elif target_location_l and target_location_l in merged_location:
                location_points = 10.0
            else:
                target_country = target_location_l.split(",")[-1].strip() if "," in target_location_l else ""
                if target_country and target_country in merged_location:
                    location_points = 5.0
            score += location_points

        # Salary fit contributes up to 10 points using jobs salary bands.
        salary_points = 0.0
        raw_min_salary = user_profile.get("min_salary_fulltime") or search_context.get("min_salary_fulltime")
        try:
            min_salary = int(raw_min_salary) if raw_min_salary not in (None, "") else None
        except (TypeError, ValueError):
            min_salary = None
        if min_salary:
            jobs_by_class = company.get("jobs_by_class") or {}
            jobs = list(jobs_by_class.get("A", [])) + list(jobs_by_class.get("B", []))
            best_max = None
            for job in jobs:
                raw_max = job.get("salary_max_usd") or job.get("salary_max")
                try:
                    val = int(raw_max) if raw_max not in (None, "") else None
                except (TypeError, ValueError):
                    val = None
                if val is not None and (best_max is None or val > best_max):
                    best_max = val
            if best_max is not None:
                salary_points = 10.0 if best_max >= min_salary else 0.0
                score += salary_points

        # Sprint 3b Story 1: job freshness via first_seen_at / posted_at (runtime only)
        freshness_points = 0.0
        jobs_by_class_f = company.get("jobs_by_class") or {}
        jobs_f = list(jobs_by_class_f.get("A", [])) + list(jobs_by_class_f.get("B", []))
        now = datetime.now(timezone.utc)
        for job in jobs_f[:8]:
            raw_ts = job.get("first_seen_at") or job.get("posted_at") or job.get("last_seen_at")
            if not raw_ts or not isinstance(raw_ts, str):
                continue
            try:
                ts = raw_ts.replace("Z", "+00:00")
                dt = datetime.fromisoformat(ts)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age = now - dt
                if age <= timedelta(days=2):
                    freshness_points = max(freshness_points, 5.0)
                elif age <= timedelta(days=7):
                    freshness_points = max(freshness_points, 2.0)
            except (ValueError, TypeError):
                continue
        score += freshness_points

        # Growth signal: funded companies (Sprint 2c funding_stage on company row)
        fs = str(company.get("funding_stage") or "").strip().lower()
        if fs and fs not in ("unknown", "n/a", "none"):
            score += min(3.0, 3.0)

        # Deal-breaker is a hard exclusion if triggered.
        deal_breakers = user_profile.get("deal_breakers") or []
        if deal_breakers:
            company_blob = " ".join([
                str(company.get("name") or "").lower(),
                str(company.get("description") or "").lower(),
                str(company.get("location") or "").lower(),
                str(company.get("company_type") or "").lower(),
                str(company.get("funding_stage") or "").lower(),
            ])
            for breaker in deal_breakers:
                b = str(breaker).strip().lower()
                if b and b in company_blob:
                    return 0

        return max(0, min(100, int(round(score))))

    def _assert_tier_contract(self, company: TieredCompany) -> None:
        """
        Assert that a company satisfies the tier contract invariants.

        In dev/test (DEBUG=True): Raises AssertionError on violations
        In prod (DEBUG=False): Logs error only, does NOT mutate data

        This is a runtime safety net - violations indicate bugs in the tiering logic.
        """
        from config.settings import settings

        errors = []

        # Required field checks
        if company.get("tier") not in ("A", "B", "C"):
            errors.append(f"tier must be A/B/C, got: {company.get('tier')}")
        if not isinstance(company.get("is_verified"), bool):
            errors.append(f"is_verified must be bool, got: {type(company.get('is_verified'))}")
        if not isinstance(company.get("has_open_jobs"), bool):
            errors.append(f"has_open_jobs must be bool, got: {type(company.get('has_open_jobs'))}")
        if not isinstance(company.get("has_matching_jobs"), bool):
            errors.append(f"has_matching_jobs must be bool, got: {type(company.get('has_matching_jobs'))}")
        if not (isinstance(company.get("matching_job_count"), int) and company.get("matching_job_count", -1) >= 0):
            errors.append(f"matching_job_count must be int >= 0, got: {company.get('matching_job_count')}")
        if company.get("source") not in ("db", "llm"):
            errors.append(f"source must be db/llm, got: {company.get('source')}")

        # Tier semantic invariants
        tier = company.get("tier")
        if tier == "A":
            # Tier A: Role-matching jobs (job title matches user's target_role)
            if company.get("is_verified") is not True:
                errors.append("Tier A must be verified")
            if company.get("has_matching_jobs") is not True:
                errors.append("Tier A must have matching jobs")
            if not company.get("matching_job_count", 0) > 0:
                errors.append("Tier A must have matching_job_count > 0")
        elif tier == "B":
            # Tier B: Skills-matching jobs (job uses user's skills but different role)
            if company.get("is_verified") is not True:
                errors.append("Tier B must be verified")
            if company.get("has_matching_jobs") is not True:
                errors.append("Tier B must have skills-matching jobs")
            if not company.get("matching_job_count", 0) > 0:
                errors.append("Tier B must have matching_job_count > 0")
        elif tier == "C":
            # Tier C includes:
            # 1. Unverified (LLM) companies (is_verified=False)
            # 2. Verified companies with 0 jobs (is_verified=True, has_open_jobs=False)
            # 3. Verified companies with jobs but NO matches (has_open_jobs=True, has_matching_jobs=False)
            if company.get("has_matching_jobs") is not False:
                errors.append("Tier C must have has_matching_jobs=False")

        # Sprint 3b Story 1: match_quality aligns with internal eligibility tier
        mq = company.get("match_quality")
        if tier == "A" and mq != "role_match":
            errors.append("Tier A must set match_quality=role_match")
        elif tier == "B" and mq != "skills_match":
            errors.append("Tier B must set match_quality=skills_match")
        elif tier == "C" and mq is not None:
            errors.append("Tier C must not set match_quality")

        if errors:
            # Log minimal info: company_id + name + error list (no full payload/PII)
            company_id = company.get("company_id", "unknown")
            company_name = company.get("name", "Unknown")[:50]  # Truncate name
            error_msg = f"company_id={company_id}, name={company_name}, errors={errors}"

            if settings.debug:
                # In dev/test: Hard crash to catch bugs early
                raise AssertionError(f"Tier contract violations: {error_msg}")
            else:
                # In prod: Log error only, do NOT mutate data
                self.logger.error(f"🚨 TIER CONTRACT VIOLATION: {error_msg}")


# Global service instance
company_tiering_service = CompanyTieringService()


def assert_tier_contract(company: Dict[str, Any]) -> None:
    """
    Public function to assert tier contract invariants.

    IMPORTANT: Only call this on objects where tier fields have been set
    (tier, is_verified, has_matching_jobs, matching_job_count, has_open_jobs, source).
    Do NOT call on raw DB rows - it will produce noisy logs.

    Use case: Legacy backfill in saved companies endpoint after setting tier fields.

    Behavior:
    - In dev/test (DEBUG=True): Raises AssertionError on violations
    - In prod (DEBUG=False): Logs error only (company_id + name + errors), does NOT mutate
    """
    company_tiering_service._assert_tier_contract(company)  # type: ignore


async def compute_company_tiers(
    companies: List[Dict[str, Any]],
    matching_context: MatchingContext,
    explicit_fields: Optional[Set[str]] = None,
    max_companies: int = 10
) -> List[TieredCompany]:
    """
    Convenience function to compute company tiers.

    UPDATED (2025-01-14): Added explicit_fields parameter for parity with job_matching_service.

    Args:
        companies: List of candidate companies
        matching_context: Context for matching (origin, query, profile)
        explicit_fields: Set of field names that are MUST constraints (e.g., {"location"}).
                        If None, no hard filtering is applied - all constraints are soft.
        max_companies: Maximum companies to return

    Returns:
        List of TieredCompany dicts, sorted A -> B -> C
    """
    return await company_tiering_service.compute_company_tiers(
        companies=companies,
        matching_context=matching_context,
        explicit_fields=explicit_fields,
        max_companies=max_companies
    )
