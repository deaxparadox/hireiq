"""
Company Tiering Service - Unified backend contract for company tiers.

Implements Tier A/B/C logic that is used consistently by:
1) Matches (browse)
2) Chat Explore (company panel)
3) Saved Kanban

Tier Definitions:
- Tier A: Verified company with >=1 matching job (intent-aligned)
- Tier B: Verified company with jobs, but none match intent
- Tier C: Unverified prospect OR verified company with 0 jobs

Created: 2024-12-24
"""

import logging
from typing import Dict, List, Optional, Any, TypedDict, Literal, Tuple, Set
from datetime import datetime  # timedelta removed: 60-day filter disabled for parity

from services.search.job_matching_service import (
    compute_job_relevance_reason,
    _match_role_with_ontology,  # PARITY: Use same role matching as Path A
)
from utils.company_size import employee_count_to_size_category

logger = logging.getLogger(__name__)


# =============================================================================
# CAREER LEVEL COMPATIBILITY (parity with job_matching_service)
# =============================================================================
LEVEL_ORDER = ["junior", "intern", "entry", "mid", "senior", "staff", "principal", "lead", "director", "vp", "c-level", "executive"]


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


async def assign_tier_labels_to_companies(
    companies: List[Dict[str, Any]],
    matching_context: Optional[Dict[str, Any]] = None,
    supabase_client: Optional[Any] = None,
    thread_id: Optional[str] = None,
    trace_id: Optional[str] = None,
    turn: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Assign tier labels to a list of companies using the same logic as compute_company_tiers.

    This function adds a 'tier' field to each company WITHOUT transforming the company
    structure. Use this in /chat to surface tier semantics while preserving sort order.

    Args:
        companies: List of company dicts from search results
        matching_context: Optional context for job matching (origin, query, profile)
        supabase_client: Optional Supabase client for job fetching
        thread_id: Optional thread ID for flight recorder logging
        trace_id: Optional trace ID for flight recorder logging
        turn: Optional turn number for flight recorder logging

    Returns:
        Same companies with 'tier' field added to each

    .. deprecated::
        Use compute_company_tiers() instead for full tiering with job matching.
        This function is kept for backwards compatibility only.
    """
    import warnings
    warnings.warn(
        "assign_tier_labels_to_companies is deprecated. Use compute_company_tiers() instead.",
        DeprecationWarning,
        stacklevel=2
    )

    if not companies:
        return companies

    # Get Supabase client if not provided
    if supabase_client is None:
        from utils.db_auth import db_auth_manager
        if db_auth_manager.is_available():
            supabase_client = db_auth_manager.supabase

    # Separate verified (DB) companies from unverified (LLM) companies
    verified_ids = []
    for c in companies:
        company_id = c.get("id") or c.get("company_id")
        raw_source = c.get("source")
        normalized_source = _normalize_source(raw_source, has_company_id=bool(company_id))

        if company_id and normalized_source == DB_SOURCE:
            verified_ids.append(str(company_id))

    # Batch fetch jobs for verified companies (if we have a client and context)
    jobs_by_company: Dict[str, List[Dict]] = {}
    if supabase_client and verified_ids and matching_context:
        try:
            # PARITY FIX (2026-01-14): Remove 60-day filter (same as _batch_fetch_jobs)
            result = supabase_client.table('jobs').select(
                'id, company_id, title, required_skills, seniority, location, status, last_seen_at'
            ).in_('company_id', verified_ids).eq(
                'status', 'open'
            ).execute()

            jobs = result.data if result.data else []

            # Group by company_id
            for job in jobs:
                cid = str(job.get("company_id", ""))
                if cid not in jobs_by_company:
                    jobs_by_company[cid] = []
                jobs_by_company[cid].append(job)

            logger.info(f"assign_tier_labels: Fetched {len(jobs)} jobs for {len(verified_ids)} companies")

        except Exception as e:
            logger.warning(f"assign_tier_labels: Failed to fetch jobs: {e}")

    # Assign tier labels
    origin = matching_context.get("origin", "chat") if matching_context else "chat"
    search_context = {
        "query": matching_context.get("query") if matching_context else None,
        "intent": matching_context.get("intent") if matching_context else None,
        "filters": matching_context.get("filters") if matching_context else None,
        "target_industry": matching_context.get("target_industry") if matching_context else None,  # P3: For industry-based job matching
    }
    user_profile = matching_context.get("user_profile") if matching_context else None

    for company in companies:
        company_id = company.get("id") or company.get("company_id")
        raw_source = company.get("source")
        normalized_source = _normalize_source(raw_source, has_company_id=bool(company_id))

        # Tier C: LLM companies
        if not company_id or normalized_source != DB_SOURCE:
            company["tier"] = "C"
            company["is_verified"] = False
            company["has_matching_jobs"] = False
            continue

        # For DB companies, check job matching
        company_jobs = jobs_by_company.get(str(company_id), [])
        has_matching_jobs = False

        if company_jobs and matching_context:
            # Count matching jobs using the same logic as tiering service
            for job in company_jobs:
                relevance_reason = compute_job_relevance_reason(
                    job=job,
                    origin=origin,
                    search_context=search_context,
                    user_profile=user_profile
                )
                # A job is "matching" if it has a specific match reason
                from services.search.job_matching_service import GENERIC_JOB_FALLBACK
                if relevance_reason and relevance_reason != GENERIC_JOB_FALLBACK:
                    has_matching_jobs = True
                    break

        # Assign tier
        company["tier"] = "A" if has_matching_jobs else "B"
        company["is_verified"] = True
        company["has_matching_jobs"] = has_matching_jobs

    return companies


# Type definitions for the backend contract
class MatchingContext(TypedDict, total=False):
    """Context used for matching jobs to user intent."""
    origin: Literal["chat", "matches"]
    query: Optional[str]
    intent: Optional[str]
    filters: Optional[Dict[str, Any]]
    user_profile: Optional[Dict[str, Any]]


class TieredCompany(TypedDict, total=False):
    """Backend contract for company cards with tier information."""
    # Core company fields
    company_id: Optional[str]
    name: str
    website: Optional[str]
    location: Optional[str]
    industries: Optional[List[str]]
    description: Optional[str]

    # Tier fields (REQUIRED)
    tier: Literal["A", "B", "C"]
    is_verified: bool
    has_matching_jobs: bool
    matching_job_count: int
    matching_jobs: Optional[List[Dict[str, Any]]]  # Actual matching job objects for saving
    has_open_jobs: bool  # Whether company has any open jobs (not just matching)

    # Source/origin tracking
    source: Literal["db", "llm"]
    origin: Optional[Literal["chat", "matches"]]

    # Pass-through fields (preserved from input)
    industry: Optional[str]
    company_type: Optional[str]
    size: Optional[str]
    employee_count: Optional[str]
    founded: Optional[int]
    tech_stack: Optional[List[str]]
    perks: Optional[List[str]]
    work_env_type: Optional[str]
    active_job_count: Optional[int]
    review_scores: Optional[Dict[str, Any]]
    match_reasons: Optional[List[str]]
    positioning_advice: Optional[List[str]]
    career_intelligence: Optional[Dict[str, Any]]
    relevance_score: Optional[float]

    # Normalized key columns (ontology-backed canonical keys for two-stage search)
    industry_key: Optional[str]
    location_key: Optional[str]
    career_level_key: Optional[str]
    profession_keys: Optional[List[str]]
    language_keys: Optional[List[str]]
    skill_ids: Optional[List[str]]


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

        UPDATED (2025-01-14): Added explicit_fields parameter for parity with job_matching_service.
        When explicit_fields is provided, jobs that don't match MUST constraints are excluded
        before relevance scoring.

        Args:
            companies: List of company dicts (mix of DB companies + LLM fallback)
            matching_context: Context for job matching (origin, query, profile)
            explicit_fields: Set of field names that are MUST constraints (e.g., {"location", "visa_sponsorship"}).
                           If None, no hard filtering is applied - all constraints are soft.
            max_companies: Maximum number of companies to return

        Returns:
            List of TieredCompany objects, sorted A -> B -> C
        """
        if not companies:
            return []

        origin = matching_context.get("origin", "matches")
        user_profile = matching_context.get("user_profile")

        # BUG FIX (2026-01-14): Extract criteria from BOTH root level AND filters dict
        # This ensures parity with Path A (job_matching_service) which uses flat query_context
        filters = matching_context.get("filters") or {}
        search_context = {
            "query": matching_context.get("query"),
            "intent": matching_context.get("intent"),
            "filters": filters,
            # Extract from root level first, fallback to filters dict
            "target_industry": matching_context.get("target_industry") or filters.get("target_industry"),
            "target_role": matching_context.get("target_role") or filters.get("target_role"),
            "career_level": matching_context.get("career_level") or filters.get("career_level"),
            "skills": matching_context.get("skills") or filters.get("skills"),
            "location": matching_context.get("location") or filters.get("location"),
            "visa_sponsorship": matching_context.get("visa_sponsorship") or filters.get("visa_sponsorship"),
            "work_env_type": matching_context.get("work_env_type") or filters.get("work_env_type"),
            "languages": matching_context.get("languages") or filters.get("languages"),
            "origin": origin
        }

        self.logger.info(f"Computing tiers for {len(companies)} companies (origin={origin})")

        # Separate verified (DB) companies from unverified (LLM) companies
        verified_companies = []
        unverified_companies = []

        for c in companies:
            company_id = c.get("id") or c.get("company_id")
            raw_source = c.get("source")
            # Use normalization to handle "database" vs "db" mismatch
            normalized_source = _normalize_source(raw_source, has_company_id=bool(company_id))

            if company_id and normalized_source == DB_SOURCE:
                verified_companies.append(c)
            else:
                unverified_companies.append(c)

        self.logger.info(f"  - Verified (DB): {len(verified_companies)}")
        self.logger.info(f"  - Unverified (LLM): {len(unverified_companies)}")

        # Batch fetch jobs for all verified companies (from jobs table only)
        jobs_by_company = await self._batch_fetch_jobs(verified_companies)

        # Compute tier for each verified company
        # BUG FIX (2026-01-14): Align with Path A (job_matching_service) tier logic:
        # - Tier A: verified + ≥1 matching job
        # - Tier B: verified + has jobs, but none match intent
        # - Tier C: verified but NO jobs at all (was incorrectly Tier B before)
        tier_a_companies = []
        tier_b_companies = []
        tier_c_no_jobs = []  # Verified companies with 0 jobs -> Tier C (parity with Path A)

        for company in verified_companies:
            company_id = str(company.get("id") or company.get("company_id"))
            company_jobs = jobs_by_company.get(company_id, [])
            total_job_count = len(company_jobs)

            # BUG FIX: If company has NO jobs, assign Tier C (matches Path A behavior)
            # Path A assigns Tier C with reason "No active job listings found"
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
                    origin=origin
                )
                tier_c_no_jobs.append(tiered)
                continue

            # Get matching jobs using the SAME logic as View Jobs
            # Returns both count AND actual job objects for saving
            # UPDATED: Now passes explicit_fields for MUST constraint filtering
            matching_count, matching_jobs = self._get_matching_jobs(
                jobs=company_jobs,
                origin=origin,
                search_context=search_context,
                user_profile=user_profile,
                explicit_fields=explicit_fields
            )

            # Determine tier based on matching jobs
            # Tier A: has ≥1 matching job
            # Tier B: has jobs but none match intent
            has_matching = matching_count > 0

            # Build tiered company object with matching jobs included
            tiered = self._build_tiered_company(
                company=company,
                tier="A" if has_matching else "B",
                is_verified=True,
                has_matching_jobs=has_matching,
                matching_job_count=matching_count,
                matching_jobs=matching_jobs if has_matching else None,
                has_open_jobs=True,  # We know total_job_count > 0 here
                source="db",
                origin=origin
            )

            if has_matching:
                tier_a_companies.append(tiered)
            else:
                tier_b_companies.append(tiered)

        # Build Tier C for unverified companies
        tier_c_companies = []
        for company in unverified_companies:
            tiered = self._build_tiered_company(
                company=company,
                tier="C",
                is_verified=False,
                has_matching_jobs=False,
                matching_job_count=0,
                matching_jobs=None,  # Tier C companies have no verified job data
                has_open_jobs=False,
                source="llm",
                origin=origin
            )
            tier_c_companies.append(tiered)

        self.logger.info(f"Tier results: A={len(tier_a_companies)}, B={len(tier_b_companies)}, C={len(tier_c_companies)}")

        # Sort within each tier by overall_score DESC (best fit rises to top)
        # This ensures best-matching companies appear first within their tier
        def score_sort_key(c):
            return -(c.get("overall_score") or c.get("relevance_score") or 0)

        tier_a_companies.sort(key=score_sort_key)
        tier_b_companies.sort(key=score_sort_key)
        tier_c_companies.sort(key=score_sort_key)

        # Split Tier B: companies with open jobs first, then those without
        # Within each group, already sorted by score
        tier_b_with_jobs = [c for c in tier_b_companies if c.get("has_open_jobs")]
        tier_b_no_jobs = [c for c in tier_b_companies if not c.get("has_open_jobs")]

        self.logger.info(f"  Tier B breakdown: {len(tier_b_with_jobs)} with jobs, {len(tier_b_no_jobs)} without")
        self.logger.info(f"  Tier C: {len(tier_c_no_jobs)} verified with no jobs, {len(tier_c_companies)} unverified")

        # Log top scores per tier for debugging
        if tier_a_companies:
            top_a_score = tier_a_companies[0].get("overall_score") or tier_a_companies[0].get("relevance_score") or 0
            self.logger.info(f"  Tier A top score: {top_a_score:.2f}")
        if tier_b_companies:
            top_b_score = tier_b_companies[0].get("overall_score") or tier_b_companies[0].get("relevance_score") or 0
            self.logger.info(f"  Tier B top score: {top_b_score:.2f}")

        # Combine in tier order: A → B(with jobs) → B(no jobs) → C(no jobs DB) → C(unverified)
        result = []
        result.extend(tier_a_companies)
        result.extend(tier_b_with_jobs)
        result.extend(tier_b_no_jobs)
        result.extend(tier_c_no_jobs)  # Verified companies with 0 jobs
        result.extend(tier_c_companies)  # Unverified (LLM) companies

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
            # PARITY FIX (2026-01-14): Match Path A job query exactly
            # - No 60-day last_seen_at filter (Path A doesn't have it)
            # - Same total job limit (500) as Path A
            # - Same per-company job limit (100) as Path A
            MAX_TOTAL_JOBS = 500  # Same as job_matching_service
            MAX_JOBS_PER_COMPANY = 100  # Same as job_matching_service

            result = self.supabase.table('jobs').select(
                'id, company_id, title, required_skills, seniority, location, status, posted_at, last_seen_at'
            ).in_('company_id', company_ids).eq(
                'status', 'open'
            ).limit(MAX_TOTAL_JOBS).execute()

            jobs = result.data if result.data else []
            self.logger.info(f"Fetched {len(jobs)} jobs for {len(company_ids)} companies (limit={MAX_TOTAL_JOBS})")

            # Group by company_id (with per-company cap matching Path A)
            jobs_by_company: Dict[str, List[Dict]] = {}
            for job in jobs:
                cid = str(job.get("company_id", ""))
                if cid not in jobs_by_company:
                    jobs_by_company[cid] = []
                if len(jobs_by_company[cid]) < MAX_JOBS_PER_COMPANY:
                    jobs_by_company[cid].append(job)

            return jobs_by_company

        except Exception as e:
            self.logger.error(f"Failed to batch-fetch jobs: {e}")
            return {}

    def _get_matching_jobs(
        self,
        jobs: List[Dict[str, Any]],
        origin: str,
        search_context: Dict[str, Any],
        user_profile: Optional[Dict[str, Any]],
        explicit_fields: Optional[Set[str]] = None
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """
        Get matching jobs with their relevance reasons using point-based scoring.

        UPDATED (2025-01-14): Full parity with job_matching_service._score_jobs_by_context().

        TWO-STAGE PROCESS:
        1. HARD FILTER: If a field is EXPLICIT (in explicit_fields set), jobs that
           don't match are EXCLUDED entirely. This ensures explicit constraints
           are treated as MUST requirements, not soft preferences.
        2. POINT SCORING: After filtering, remaining jobs are scored for ranking.
           Jobs with score >= 2 are considered "matching".

        HARD FILTER RULES (explicit fields only):
        - location EXPLICIT → jobs in wrong locations EXCLUDED
        - visa_sponsorship EXPLICIT + user wants visa → jobs without visa EXCLUDED
        - career_level EXPLICIT → incompatible level jobs EXCLUDED
        - work_env_type EXPLICIT → non-matching arrangement EXCLUDED
        - target_role EXPLICIT → jobs with no role match EXCLUDED

        POINT SCORING:
        - Role match: 2 points
        - Career level compatible: 1 point
        - Skills overlap: 1-2 points
        - Language match: 1-2 points
        - Visa match: 1-2 points
        - Work arrangement match: 2 points

        Threshold: score >= 2 = matching job

        Args:
            jobs: List of job dicts
            origin: "chat" or "matches"
            search_context: Search context with query, intent, filters, target_industry
            user_profile: User's profile dict
            explicit_fields: Set of field names that are MUST constraints.
                           If None, no hard filtering is applied.

        Returns:
            Tuple of (matching_count, list of matching job dicts with _match_score and _match_reasons)
        """
        if not jobs:
            return 0, []

        explicit_fields = explicit_fields or set()

        # === EXTRACT ALL QUERY CRITERIA ===
        # Role-level criteria
        target_role = None
        career_level = None
        user_skills = []

        if search_context:
            target_role = search_context.get("target_role") or search_context.get("profession")
            career_level = search_context.get("career_level")
            user_skills = search_context.get("skills") or search_context.get("skill_ids") or []

        if user_profile:
            target_role = target_role or user_profile.get("target_role")
            career_level = career_level or user_profile.get("career_level")
            user_skills = user_skills or user_profile.get("skills") or []

        # Company-level criteria
        target_industry = search_context.get("target_industry") if search_context else None
        user_languages = []
        visa_required = None
        work_env = None
        user_location = None

        if search_context:
            user_languages = search_context.get("languages") or search_context.get("working_language") or []
            visa_required = search_context.get("visa_sponsorship") or search_context.get("visa")
            work_env = search_context.get("work_env_type") or search_context.get("work_arrangement")
            user_location = search_context.get("location")
            if not user_location and search_context.get("filters"):
                user_location = search_context["filters"].get("location")

        if user_profile:
            user_languages = user_languages or user_profile.get("working_languages") or []
            visa_required = visa_required or user_profile.get("visa_required")
            work_env = work_env or user_profile.get("work_env_type")
            user_location = user_location or user_profile.get("location")

        # Normalize to sets
        if isinstance(user_skills, str):
            user_skills = [user_skills]
        if isinstance(user_languages, str):
            user_languages = [user_languages]

        user_skills_set = set(str(s).lower() for s in user_skills if s)
        user_languages_set = set(str(l).lower() for l in user_languages if l)

        # === DETERMINE QUERY TYPE ===
        has_role_criteria = bool(target_role or career_level or user_skills_set)
        is_industry_focused = bool(target_industry) and not has_role_criteria
        is_visa_focused = bool(visa_required)
        is_language_focused = bool(user_languages_set)

        self.logger.info(
            f"Job matching criteria: industry={bool(target_industry)}, role={has_role_criteria}, "
            f"visa={is_visa_focused}, language={is_language_focused}, location={user_location}"
        )
        if explicit_fields:
            self.logger.info(f"Explicit fields for MUST filtering: {explicit_fields}")

        # ============================================================
        # STAGE 1: HARD FILTER - Explicit fields are MUST constraints
        # Jobs that fail explicit constraints are EXCLUDED entirely
        # ============================================================
        if explicit_fields:
            filtered_jobs = []
            excluded_count = {"visa": 0, "career_level": 0, "work_arrangement": 0, "target_role": 0, "location": 0}

            for job in jobs:
                exclude = False
                exclude_reason = None

                # Location: MUST if explicit
                if not exclude and "location" in explicit_fields and user_location:
                    job_location = str(job.get("location", "")).lower()
                    user_location_lower = str(user_location).lower()
                    user_city = user_location_lower.split(",")[0].strip()
                    job_city = job_location.split(",")[0].strip() if job_location else ""

                    location_match = (
                        user_location_lower in job_location or
                        job_location in user_location_lower or
                        (user_city and job_city and (user_city in job_city or job_city in user_city))
                    )
                    if not location_match:
                        exclude = True
                        exclude_reason = f"location mismatch ({job_location} vs {user_location})"
                        excluded_count["location"] += 1

                # Visa: MUST if explicit
                if not exclude and ("visa_sponsorship" in explicit_fields or "visa" in explicit_fields) and visa_required:
                    if not job.get("visa_sponsorship"):
                        exclude = True
                        exclude_reason = "no visa sponsorship"
                        excluded_count["visa"] += 1

                # Career level: MUST if explicit
                if not exclude and "career_level" in explicit_fields and career_level:
                    job_level = job.get("seniority_level") or job.get("seniority") or job.get("career_level")
                    if not _is_level_compatible(career_level, job_level):
                        exclude = True
                        exclude_reason = f"level incompatible ({job_level} vs {career_level})"
                        excluded_count["career_level"] += 1

                # Work arrangement: MUST if explicit
                if not exclude and ("work_env_type" in explicit_fields or "work_arrangement" in explicit_fields) and work_env:
                    job_arrangement = str(job.get("work_arrangement", "")).lower()
                    work_env_lower = str(work_env).lower()
                    if work_env_lower not in job_arrangement and job_arrangement not in work_env_lower:
                        exclude = True
                        exclude_reason = f"work arrangement mismatch ({job_arrangement} vs {work_env})"
                        excluded_count["work_arrangement"] += 1

                # Target role: MUST if explicit
                if not exclude and "target_role" in explicit_fields and target_role:
                    job_title = str(job.get("title", "")).lower()
                    target_role_lower = str(target_role).lower()
                    role_match = (
                        target_role_lower in job_title or
                        any(word in job_title for word in target_role_lower.split() if len(word) > 3)
                    )
                    if not role_match:
                        exclude = True
                        exclude_reason = f"role mismatch ({job_title})"
                        excluded_count["target_role"] += 1

                if not exclude:
                    filtered_jobs.append(job)

            # Log hard filter results
            total_excluded = sum(excluded_count.values())
            if total_excluded > 0:
                self.logger.info(
                    f"HARD FILTER: {len(filtered_jobs)}/{len(jobs)} jobs pass MUST constraints "
                    f"(excluded: location={excluded_count['location']}, visa={excluded_count['visa']}, "
                    f"level={excluded_count['career_level']}, work_arr={excluded_count['work_arrangement']}, "
                    f"role={excluded_count['target_role']})"
                )

            jobs = filtered_jobs

        # === SOFT LOCATION FILTER (when not explicit) ===
        # Filter by location even if not in explicit_fields
        if user_location and jobs and "location" not in explicit_fields:
            user_location_lower = str(user_location).lower()
            user_city = user_location_lower.split(",")[0].strip()

            location_filtered_jobs = []
            for job in jobs:
                job_location = str(job.get("location", "")).lower()
                job_city = job_location.split(",")[0].strip() if job_location else ""

                if (user_location_lower in job_location or
                    job_location in user_location_lower or
                    (user_city and job_city and (user_city in job_city or job_city in user_city))):
                    location_filtered_jobs.append(job)

            if len(location_filtered_jobs) < len(jobs):
                self.logger.info(
                    f"SOFT location filter: {len(location_filtered_jobs)}/{len(jobs)} jobs in '{user_location}'"
                )
            jobs = location_filtered_jobs

        # === INDUSTRY-FOCUSED QUERY (no role criteria) ===
        # User asked for companies in an industry → all jobs there are relevant
        if is_industry_focused and jobs:
            self.logger.info(f"Industry-focused query - all {len(jobs)} jobs are relevant")
            matching_jobs = []
            for job in jobs:
                job_with_score = {
                    **job,
                    "_match_score": 2,
                    "_match_reasons": [f"role at {target_industry} company"],
                    "relevance_reason": f"Role at {target_industry} company"
                }
                matching_jobs.append(job_with_score)
            return len(matching_jobs), matching_jobs

        # ============================================================
        # STAGE 2: POINT-BASED SCORING
        # Score remaining jobs and return those with score >= 2
        # ============================================================
        matching_jobs = []

        for job in jobs:
            score = 0
            reasons = []

            # 1. Role/profession match (2 points)
            # PARITY FIX: Use same ontology-based matching as Path A
            if target_role:
                job_title = str(job.get("title", ""))
                if _match_role_with_ontology(target_role, job_title):
                    score += 2
                    reasons.append("role match")

            # 2. Career level compatibility (1 point)
            if career_level:
                job_level = job.get("seniority_level") or job.get("seniority") or job.get("career_level")
                if _is_level_compatible(career_level, job_level):
                    score += 1
                    reasons.append("level match")

            # 3. Skills overlap (2 points for 2+, 1 for 1)
            job_skills = job.get("tech_stack", []) or job.get("required_skills", []) or []
            job_skills_set = set(str(s).lower() for s in job_skills if s)

            if user_skills_set and job_skills_set:
                overlap = len(user_skills_set & job_skills_set)
                if overlap >= 2:
                    score += 2
                    reasons.append(f"{overlap} skills match")
                elif overlap >= 1:
                    score += 1
                    reasons.append("1 skill match")

            # 4. Language match (2 points if explicit, 1 otherwise)
            job_languages = job.get("working_languages", []) or []
            job_languages_set = set(str(l).lower() for l in job_languages if l)

            if user_languages_set and job_languages_set:
                if user_languages_set & job_languages_set:
                    score += 2 if is_language_focused else 1
                    reasons.append("language match")

            # 5. Visa sponsorship (2 points if explicit, 1 otherwise)
            if visa_required and job.get("visa_sponsorship"):
                score += 2 if is_visa_focused else 1
                reasons.append("visa sponsorship")

            # 6. Work environment match (2 points)
            if work_env:
                job_arrangement = str(job.get("work_arrangement", "")).lower()
                work_env_lower = str(work_env).lower()
                if work_env_lower in job_arrangement or job_arrangement in work_env_lower:
                    score += 2
                    reasons.append("work arrangement match")

            # Job matches if score >= 2
            if score >= 2:
                job_with_score = {
                    **job,
                    "_match_score": score,
                    "_match_reasons": reasons,
                    "relevance_reason": ", ".join(reasons) if reasons else "Matching job"
                }
                matching_jobs.append(job_with_score)

        self.logger.info(f"Point-based scoring: {len(matching_jobs)}/{len(jobs)} jobs match (score >= 2)")
        return len(matching_jobs), matching_jobs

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
        has_open_jobs: bool = False
    ) -> TieredCompany:
        """
        Build a TieredCompany dict with all required fields.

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
            "is_verified": is_verified,
            "has_matching_jobs": has_matching_jobs,
            "matching_job_count": matching_job_count,
            "matching_jobs": matching_jobs,  # Actual job objects for saving with company
            "has_open_jobs": has_open_jobs,

            # Source/origin tracking
            "source": source,
            "origin": origin,

            # Pass-through fields
            "industry": company.get("industry") or (industries[0] if industries else None),
            "company_type": company.get("company_type"),
            "size": employee_count_to_size_category(company.get("employee_count")),
            "employee_count": company.get("employee_count"),
            "founded": company.get("founded"),
            "tech_stack": company.get("tech_stack"),
            "perks": company.get("perks"),
            "work_env_type": company.get("work_env_type"),
            "active_job_count": company.get("active_job_count"),
            "review_scores": company.get("review_scores"),
            "match_reasons": company.get("match_reasons"),
            "positioning_advice": company.get("positioning_advice"),
            "career_intelligence": company.get("career_intelligence"),
            "relevance_score": company.get("relevance_score"),

            # Normalized key columns (ontology-backed, used for two-stage search scoring)
            "industry_key": company.get("industry_key"),
            "location_key": company.get("location_key"),
            "career_level_key": company.get("career_level_key"),
            "profession_keys": company.get("profession_keys"),
            "language_keys": company.get("language_keys"),
            "skill_ids": company.get("skill_ids"),
        }

        # CONTRACT ASSERTION: Verify tier fields in dev/test only
        self._assert_tier_contract(tiered)

        return tiered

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
            if company.get("is_verified") is not True:
                errors.append("Tier A must be verified")
            if company.get("has_matching_jobs") is not True:
                errors.append("Tier A must have matching jobs")
            if not company.get("matching_job_count", 0) > 0:
                errors.append("Tier A must have matching_job_count > 0")
        elif tier == "B":
            if company.get("is_verified") is not True:
                errors.append("Tier B must be verified")
            if company.get("has_matching_jobs") is not False:
                errors.append("Tier B must not have matching jobs")
        elif tier == "C":
            # UPDATED (2026-01-14): Tier C now includes:
            # 1. Unverified (LLM) companies (is_verified=False)
            # 2. Verified companies with 0 jobs (is_verified=True, has_open_jobs=False)
            # This aligns with Path A behavior where companies with no jobs get Tier C
            is_verified = company.get("is_verified", False)
            has_open_jobs = company.get("has_open_jobs", False)

            if is_verified and has_open_jobs:
                # Verified company WITH jobs should not be Tier C
                errors.append("Tier C verified company must have has_open_jobs=False")
            if company.get("has_matching_jobs") is not False:
                errors.append("Tier C must have has_matching_jobs=False")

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
