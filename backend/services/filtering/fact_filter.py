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
from .level_filter import is_level_compatible, compute_level_distance
from .location_filter import is_location_compatible


def remove_impossible_jobs(
    jobs: Tuple[Job, ...],
    user: UserProfile,
    language_aliases: Dict[str, str],
    level_order: Tuple[str, ...],
    level_aliases: Dict[str, str],
    max_level_distance: int,
    region_countries: Dict[str, Set[str]],
    onsite_keywords: Set[str],
    remote_keywords: Set[str],
    hybrid_keywords: Set[str],
) -> FilterResult:
    """
    Remove jobs that are impossible for the user based on hard facts.

    Hard facts are things that make a job truly impossible:
    - Language: Job explicitly requires a language user doesn't speak
    - Level: Job is too far above/below user's level
    - Location: Onsite job in wrong location, or remote job in wrong region

    Jobs with missing data are FLAGGED, not filtered.

    This is a PURE FUNCTION:
    - Same inputs always produce same output
    - No side effects
    - No logging (caller handles that)
    - All dependencies explicitly injected

    Args:
        jobs: Tuple of jobs to filter
        user: User profile with language, level, location
        language_aliases: Language alias mappings
        level_order: Ordered tuple of career levels
        level_aliases: Level alias mappings
        max_level_distance: Maximum allowed level distance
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

        # ─────────────────────────────────────────────────────────────
        # FACT 2: Level (only check if not already removed)
        # ─────────────────────────────────────────────────────────────
        if not should_remove:
            level_result = _check_level(
                job=job,
                user=user,
                level_order=level_order,
                level_aliases=level_aliases,
                max_distance=max_level_distance,
            )

            if level_result.should_remove:
                should_remove = True
                removal_reason = RemovalReason.LEVEL_MISMATCH
                removal_detail = level_result.detail
            elif level_result.flag:
                job_flags.add(level_result.flag)

        # ─────────────────────────────────────────────────────────────
        # FACT 3: Location (only check if not already removed)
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

    # Parse job language (might be "Dutch, English")
    job_languages = parse_language_field(job.language)

    if len(job_languages) == 0:
        return _CheckResult(flag=FilterFlag.LANGUAGE_UNKNOWN)

    if len(job_languages) == 1:
        # Single language required
        if not is_language_compatible(
            job_language=job_languages[0],
            user_language=user.language,
            language_aliases=language_aliases,
        ):
            return _CheckResult(
                should_remove=True,
                detail=f"Required: {job.language}, User: {user.language}",
            )
    else:
        # Multiple languages accepted
        if not is_language_compatible_multi(
            job_languages=job_languages,
            user_language=user.language,
            language_aliases=language_aliases,
        ):
            return _CheckResult(
                should_remove=True,
                detail=f"Required: {job.language}, User: {user.language}",
            )

    # Compatible
    return _CheckResult()


def _check_level(
    job: Job,
    user: UserProfile,
    level_order: Tuple[str, ...],
    level_aliases: Dict[str, str],
    max_distance: int,
) -> _CheckResult:
    """
    Check level compatibility.

    - If job level is None: FLAG as unknown
    - If level distance > max_distance: REMOVE
    - Otherwise: KEEP
    """
    # Case: Job level unknown
    if job.level is None:
        return _CheckResult(flag=FilterFlag.LEVEL_UNKNOWN)

    # Case: User level unknown (can't filter)
    if user.level is None:
        return _CheckResult()  # Keep, no flag needed

    # Compute distance
    distance = compute_level_distance(
        job_level=job.level,
        user_level=user.level,
        level_order=level_order,
        level_aliases=level_aliases,
    )

    # If distance can't be computed (unknown levels), don't filter
    if distance is None:
        return _CheckResult(flag=FilterFlag.LEVEL_UNKNOWN)

    # Check against threshold
    if distance > max_distance:
        return _CheckResult(
            should_remove=True,
            detail=f"Job: {job.level}, User: {user.level}, Distance: {distance}",
        )

    return _CheckResult()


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
        user_country=user.country,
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
                detail=f"Remote restricted to {job.remote_region}, User in {user.country}",
            )

    # Handle flags for uncertainty
    if reason == "hybrid_location_unclear":
        return _CheckResult(flag=FilterFlag.LOCATION_UNKNOWN)

    if reason == "remote_region_unclear":
        return _CheckResult(flag=FilterFlag.REMOTE_REGION_UNCLEAR)

    if reason == "unknown":
        return _CheckResult(flag=FilterFlag.WORK_ARRANGEMENT_UNKNOWN)

    return _CheckResult()
