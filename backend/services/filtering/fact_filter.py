"""
Fact-based job filtering orchestrator.

Pure functions that combine language, level, and location filters
to remove impossible jobs and flag uncertain ones.

No side effects, no logging, no DB access.
Logging happens at the service layer (fact_filter_service.py).

Responsibility: Orchestrate fact filters, produce FilterResult.
"""

from typing import Dict, Set, Tuple

from .models import (
    Job,
    UserProfile,
    FilterResult,
    FilterFlag,
    RemovalReason,
    RemovedJob,
    FlaggedJob,
)
from .language_filter import (
    is_language_compatible,
    is_language_compatible_multi,
    parse_language_field,
)
from .location_filter import is_location_compatible


def remove_impossible_jobs(
    jobs: Tuple[Job, ...],
    user: UserProfile,
    language_aliases: Dict[str, str],
    region_countries: Dict[str, Set[str]],
    onsite_keywords: Set[str],
    remote_keywords: Set[str],
    hybrid_keywords: Set[str],
) -> FilterResult:
    """
    Remove jobs that are impossible for the user based on hard facts.

    Hard facts are things that make a job truly impossible:
    - Language: Job explicitly requires a language user doesn't speak
    - Location: Onsite job in wrong location

    REMOVED (not needed):
    - Level filtering: career_level field doesn't exist in user_profiles

    Jobs with missing data are FLAGGED, not filtered.

    This is a PURE FUNCTION:
    - Same inputs always produce same output
    - No side effects
    - No logging (caller handles that)
    - All dependencies explicitly injected

    Args:
        jobs: Tuple of jobs to filter
        user: User profile with language, location
        language_aliases: Language alias mappings
        region_countries: Region to countries mapping
        onsite_keywords: Keywords indicating onsite work
        remote_keywords: Keywords indicating remote work
        hybrid_keywords: Keywords indicating hybrid work

    Returns:
        FilterResult with kept jobs, removed jobs, and flags.

    Example:
        >>> result = remove_impossible_jobs(jobs, user, ...)
        >>> len(result.kept_jobs)  # Jobs that passed or were flagged
        >>> len(result.removed_jobs)  # Jobs that failed hard facts
    """
    kept_jobs: list[Job | FlaggedJob] = []
    removed_jobs: list[RemovedJob] = []
    flags: Dict[str, Set[FilterFlag]] = {}

    for job in jobs:
        job_flags: Set[FilterFlag] = set()
        should_remove = False
        removal_reason: RemovalReason | None = None
        removal_detail: str = ""

        # ─────────────────────────────────────────────────────────────
        # FACT 1: Language
        # ─────────────────────────────────────────────────────────────
        language_result = _check_language(
            job=job,
            user=user,
            language_aliases=language_aliases,
        )

        if language_result.should_remove:
            should_remove = True
            removal_reason = RemovalReason.LANGUAGE_MISMATCH
            removal_detail = language_result.detail
        elif language_result.flag:
            job_flags.add(language_result.flag)

        # FACT 2: Level - REMOVED (career_level doesn't exist in user_profiles)

        # ─────────────────────────────────────────────────────────────
        # FACT 2: Location (only check if not already removed)
        # ─────────────────────────────────────────────────────────────
        if not should_remove:
            location_result = _check_location(
                job=job,
                user=user,
                region_countries=region_countries,
                onsite_keywords=onsite_keywords,
                remote_keywords=remote_keywords,
                hybrid_keywords=hybrid_keywords,
            )

            if location_result.should_remove:
                should_remove = True
                removal_reason = location_result.removal_reason
                removal_detail = location_result.detail
            if location_result.flag:
                job_flags.add(location_result.flag)

        # ─────────────────────────────────────────────────────────────
        # FACT 3: Deal-breakers (Story 6 - user hard constraints)
        # Keyword match: e.g. "no fully onsite" -> remove if job is onsite
        # ─────────────────────────────────────────────────────────────
        if not should_remove and getattr(user, "deal_breakers", None):
            deal_result = _check_deal_breakers(job, user)
            if deal_result.should_remove:
                should_remove = True
                removal_reason = RemovalReason.DEAL_BREAKER
                removal_detail = deal_result.detail

        # ─────────────────────────────────────────────────────────────
        # Build result
        # ─────────────────────────────────────────────────────────────
        if should_remove and removal_reason:
            removed_jobs.append(
                RemovedJob(job=job, reason=removal_reason, detail=removal_detail)
            )
        else:
            # Job is kept - add flags if any
            if job_flags:
                kept_jobs.append(FlaggedJob(job=job, flags=frozenset(job_flags)))
                flags[job.id] = job_flags
            else:
                kept_jobs.append(job)

    return FilterResult(
        kept_jobs=tuple(kept_jobs),
        removed_jobs=tuple(removed_jobs),
        flags=flags,
    )


# =============================================================================
# Internal check result types
# =============================================================================


class _CheckResult:
    """Result of a single fact check."""

    def __init__(
        self,
        should_remove: bool = False,
        flag: FilterFlag | None = None,
        detail: str = "",
        removal_reason: RemovalReason | None = None,
    ):
        self.should_remove = should_remove
        self.flag = flag
        self.detail = detail
        self.removal_reason = removal_reason


# =============================================================================
# Individual fact checks (private, pure functions)
# =============================================================================


def _check_language(
    job: Job,
    user: UserProfile,
    language_aliases: Dict[str, str],
) -> _CheckResult:
    """
    Check language compatibility.

    - If job language is None: FLAG as unknown
    - If job language is explicit and doesn't match: REMOVE
    - If job accepts multiple languages including user's: KEEP
    """
    # Case: Job language unknown
    if job.language is None:
        return _CheckResult(flag=FilterFlag.LANGUAGE_UNKNOWN)

    # Case: User language unknown (can't filter)
    if user.language is None:
        return _CheckResult()  # Keep, no flag needed

    # SC-4: Parse user language (may be comma-separated: "English, Dutch")
    user_languages = parse_language_field(user.language)
    if not user_languages:
        return _CheckResult()  # No parseable user language — can't filter

    # Parse job language (might be "Dutch, English")
    job_languages = parse_language_field(job.language)

    if len(job_languages) == 0:
        return _CheckResult(flag=FilterFlag.LANGUAGE_UNKNOWN)

    # SC-4: Check if ANY user language matches ANY job language
    for user_lang in user_languages:
        if len(job_languages) == 1:
            if is_language_compatible(
                job_language=job_languages[0],
                user_language=user_lang,
                language_aliases=language_aliases,
            ):
                return _CheckResult()  # Compatible
        else:
            if is_language_compatible_multi(
                job_languages=job_languages,
                user_language=user_lang,
                language_aliases=language_aliases,
            ):
                return _CheckResult()  # Compatible

    # No user language matched any job language
    return _CheckResult(
        should_remove=True,
        detail=f"Required: {job.language}, User: {user.language}",
    )


def _check_location(
    job: Job,
    user: UserProfile,
    region_countries: Dict[str, Set[str]],
    onsite_keywords: Set[str],
    remote_keywords: Set[str],
    hybrid_keywords: Set[str],
) -> _CheckResult:
    """
    Check location compatibility.

    - Onsite job in wrong location: REMOVE
    - Remote job in wrong region: REMOVE
    - Hybrid with unclear location: FLAG
    - Unknown work arrangement: FLAG
    """
    compatible, reason = is_location_compatible(
        job_location=job.location,
        job_work_arrangement=job.work_arrangement,
        job_remote_region=job.remote_region,
        user_location=user.location,
        # SCHEMA: user_profiles.target_country doesn't exist - pass None
        user_country=None,
        region_countries=region_countries,
        onsite_keywords=onsite_keywords,
        remote_keywords=remote_keywords,
        hybrid_keywords=hybrid_keywords,
    )

    if not compatible:
        if reason == "onsite_mismatch":
            return _CheckResult(
                should_remove=True,
                removal_reason=RemovalReason.LOCATION_MISMATCH,
                detail=f"Onsite job in {job.location}, User in {user.location}",
            )
        if reason == "remote_region_mismatch":
            return _CheckResult(
                should_remove=True,
                removal_reason=RemovalReason.REMOTE_REGION_MISMATCH,
                # SCHEMA: user_profiles.target_country doesn't exist - use location
                detail=f"Remote restricted to {job.remote_region}, User in {user.location}",
            )

    # Handle flags for uncertainty
    if reason == "hybrid_location_unclear":
        return _CheckResult(flag=FilterFlag.LOCATION_UNKNOWN)

    if reason == "remote_region_unclear":
        return _CheckResult(flag=FilterFlag.REMOTE_REGION_UNCLEAR)

    if reason == "unknown":
        return _CheckResult(flag=FilterFlag.WORK_ARRANGEMENT_UNKNOWN)

    return _CheckResult()


def _check_deal_breakers(job: Job, user: UserProfile) -> _CheckResult:
    """
    SC-5: Check user deal-breakers at JOB level using structured field matching.

    IMPORTANT — Job model fields (from models.py):
      id, title, language, level, location, work_arrangement, remote_region,
      salary_min, salary_max, source_url, posted_at, last_seen_at, tags,
      extracted_skills, company_size
      
    SC-5 CHANGES:
      - work_arrangement field EXISTS in model but is always None (phantom column)
      - company_size field EXISTS in model but is always None (phantom column)
      - These fields are not populated from database, making deal-breakers no-ops
      - We now use work_arrangement field if populated, skip otherwise

    Supported deal-breaker patterns:
    - "no onsite" -> check work_arrangement field (if populated)
    - "no <location>" -> check job.location field
    - "visa required" -> informational only (no job field to match)
    - "no startups" -> check company_size field (if populated)
                       also handled at company level in _deal_breaker_hit()
    """
    deal_breakers = getattr(user, "deal_breakers", None) or ()
    if not deal_breakers:
        return _CheckResult()

    job_location = (job.location or "").strip().lower()
    job_wa = (job.work_arrangement or "").strip().lower()
    job_size = (job.company_size or "").strip().lower()

    for phrase in deal_breakers:
        p = (phrase or "").strip().lower()
        if not p:
            continue

        # --- Work arrangement (if populated in Job model) ---
        if "onsite" in p or "on-site" in p or "office" in p:
            # Check work_arrangement field (may be None if not populated)
            if job_wa in ("onsite", "on-site", "in-office", "in office"):
                return _CheckResult(
                    should_remove=True,
                    detail=f"User deal-breaker: {phrase.strip()} (work_arrangement: {job_wa})",
                )
            continue

        # --- Company size (if populated in Job model) ---
        # Check BEFORE location exclusions to catch "no startups" before "no <location>"
        if "startup" in p:
            if job_size == "startup":
                return _CheckResult(
                    should_remove=True,
                    detail=f"User deal-breaker: {phrase.strip()} (company_size: {job_size})",
                )
            continue

        # --- Location exclusions ---
        if p.startswith("no "):
            excluded_term = p[3:].strip()
            # Skip generic company-type terms that should be handled at company level
            if excluded_term in ("startups", "enterprise", "corporate"):
                continue
            if excluded_term and len(excluded_term) > 2:
                if excluded_term in job_location:
                    return _CheckResult(
                        should_remove=True,
                        detail=f"User deal-breaker: {phrase.strip()} (job in {job_location})",
                    )
            continue

        # --- Patterns handled ONLY at company level (skip here) ---
        # "no enterprise", "no corporate", "visa required", "no relocation"
        # These are handled in _deal_breaker_hit() at company level

    return _CheckResult()
