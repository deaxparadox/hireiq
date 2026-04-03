"""
Fact Filter Service.

Service layer that wraps pure filtering functions with:
- Logging at boundaries
- Configuration loading
- Dict-to-model conversion

This is the ONLY place where IO (logging) happens for filtering.
All business logic is delegated to pure functions.

Responsibility: Orchestration, logging, configuration.
"""

import logging
from typing import List, Dict, Any

from .models import (
    Job,
    UserProfile,
    FilterResult,
    FilterFlag,
)
from .fact_filter import remove_impossible_jobs
from .constants import (
    LANGUAGE_ALIASES,
    LEVEL_ORDER,
    LEVEL_ALIASES,
    MAX_LEVEL_DISTANCE,
    REGION_COUNTRIES,
    ONSITE_ARRANGEMENTS,
    REMOTE_ARRANGEMENTS,
    HYBRID_ARRANGEMENTS,
    FLAG_MESSAGES,
)


class FactFilterService:
    """
    Service for filtering impossible jobs based on hard facts.

    This service:
    - Converts raw dicts to typed models (at boundary)
    - Delegates to pure functions for logic
    - Handles logging (at boundary)
    - Provides clean interface for callers

    Usage:
        service = FactFilterService()
        result = service.filter(jobs_data, user_data)
    """

    def __init__(self, logger: logging.Logger | None = None):
        """
        Initialize the service.

        Args:
            logger: Optional logger instance. If None, creates one.
        """
        self._logger = logger or logging.getLogger(__name__)

    def filter(
        self,
        jobs: List[Dict[str, Any]],
        user: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Filter impossible jobs for a user.

        This is the main entry point. It:
        1. Converts dicts to typed models
        2. Calls pure filtering function
        3. Converts result back to dicts
        4. Logs the operation

        Args:
            jobs: List of job dicts from database/API
            user: User profile dict

        Returns:
            Dict with:
            - kept_jobs: List of jobs that passed filters
            - removed_jobs: List of removed jobs with reasons
            - flags: Dict of job_id to flag messages
            - stats: Summary statistics
        """
        # Log start
        self._logger.info(
            "FACT_FILTER_START",
            extra={
                "user_id": user.get("id"),
                "total_jobs": len(jobs),
            },
        )

        # Convert to typed models
        typed_jobs = self._convert_jobs(jobs)
        typed_user = self._convert_user(user)

        # Call pure function (no IO here)
        result = remove_impossible_jobs(
            jobs=typed_jobs,
            user=typed_user,
            language_aliases=LANGUAGE_ALIASES,
            region_countries=REGION_COUNTRIES,
            onsite_keywords=ONSITE_ARRANGEMENTS,
            remote_keywords=REMOTE_ARRANGEMENTS,
            hybrid_keywords=HYBRID_ARRANGEMENTS,
        )

        # Convert result to dict format
        output = self._convert_result(result)

        # Log completion
        self._logger.info(
            "FACT_FILTER_COMPLETE",
            extra={
                "user_id": user.get("id"),
                "total_jobs": len(jobs),
                "kept": result.kept_count,
                "removed": result.removed_count,
                "flagged": result.flagged_count,
            },
        )

        # Log removal details at debug level
        for removed in result.removed_jobs:
            self._logger.debug(
                "FACT_FILTER_REMOVED",
                extra={
                    "job_id": removed.job.id,
                    "job_title": removed.job.title,
                    "reason": removed.reason.value,
                    "detail": removed.detail,
                },
            )

        return output

    def filter_typed(
        self,
        jobs: tuple[Job, ...],
        user: UserProfile,
    ) -> FilterResult:
        """
        Filter with typed inputs (for internal use or testing).

        Skips dict conversion, useful when caller already has typed data.

        Args:
            jobs: Tuple of Job objects
            user: UserProfile object

        Returns:
            FilterResult object
        """
        self._logger.info(
            "FACT_FILTER_START",
            extra={
                "user_id": user.id,
                "total_jobs": len(jobs),
            },
        )

        result = remove_impossible_jobs(
            jobs=jobs,
            user=user,
            language_aliases=LANGUAGE_ALIASES,
            region_countries=REGION_COUNTRIES,
            onsite_keywords=ONSITE_ARRANGEMENTS,
            remote_keywords=REMOTE_ARRANGEMENTS,
            hybrid_keywords=HYBRID_ARRANGEMENTS,
        )

        self._logger.info(
            "FACT_FILTER_COMPLETE",
            extra={
                "user_id": user.id,
                "total_jobs": len(jobs),
                "kept": result.kept_count,
                "removed": result.removed_count,
                "flagged": result.flagged_count,
            },
        )

        return result

    def _convert_jobs(self, jobs: List[Dict[str, Any]]) -> tuple[Job, ...]:
        """Convert list of job dicts to tuple of Job objects."""
        return tuple(
            Job(
                id=str(job.get("id", "")),
                title=str(job.get("title", "")),
                language=job.get("language"),
                level=job.get("level") or job.get("seniority"),
                location=job.get("location"),
                work_arrangement=None,  # No work_arrangement field in jobs schema
                remote_region=None,  # No remote_region field in jobs schema
                salary_min=job.get("salary_min"),
                salary_max=job.get("salary_max"),
                # Pass-through fields for job display (Apply & Track functionality)
                source_url=job.get("source_url"),
                posted_at=job.get("posted_at"),
                last_seen_at=job.get("last_seen_at"),
                tags=job.get("tags"),
                extracted_skills=job.get("extracted_skills"),  # SC-1: Real skills from description
                # Story 6: company-level data for deal-breaker filtering (e.g. "no startups")
                company_size=job.get("company_size"),
            )
            for job in jobs
        )

    def _convert_user(self, user: Dict[str, Any]) -> UserProfile:
        """
        Convert user dict to UserProfile object.

        Language filtering uses user.working_language_pref matched against
        job.language (with company.working_language as fallback).

        REMOVED (not needed):
        - level: career_level field doesn't exist in user_profiles
        - country: target_country field doesn't exist in user_profiles
        """
        # Story 6: deal_breakers from user_profiles (list or tuple -> tuple)
        raw_db = user.get("deal_breakers")
        if isinstance(raw_db, (list, tuple)):
            deal_breakers = tuple(str(x).strip() for x in raw_db if x)
        else:
            deal_breakers = ()
        return UserProfile(
            id=str(user.get("id", "")),
            language=user.get("language") or user.get("working_language_pref"),
            location=user.get("location") or user.get("target_location"),
            deal_breakers=deal_breakers,
        )

    def _convert_result(self, result: FilterResult) -> Dict[str, Any]:
        """Convert FilterResult to dict format for API response."""
        kept_jobs = []
        for job_or_flagged in result.kept_jobs:
            if hasattr(job_or_flagged, "job"):
                # FlaggedJob
                job = job_or_flagged.job
                flags = job_or_flagged.flags
            else:
                # Plain Job
                job = job_or_flagged
                flags = frozenset()

            job_dict = {
                "id": job.id,
                "title": job.title,
                "language": job.language,
                "level": job.level,
                "location": job.location,
                "work_arrangement": job.work_arrangement,
                # Essential fields for job display and Apply & Track functionality
                "source_url": getattr(job, "source_url", None),
                "posted_at": getattr(job, "posted_at", None),
                "last_seen_at": getattr(job, "last_seen_at", None),
                "tags": getattr(job, "tags", None),
                "extracted_skills": getattr(job, "extracted_skills", None),  # SC-1: Real skills from description
            }

            # Add flag warnings if present
            if flags:
                job_dict["warnings"] = [
                    FLAG_MESSAGES.get(f.value, f.value) for f in flags
                ]

            kept_jobs.append(job_dict)

        removed_jobs = [
            {
                "id": r.job.id,
                "title": r.job.title,
                "reason": r.reason.value,
                "detail": r.detail,
            }
            for r in result.removed_jobs
        ]

        return {
            "kept_jobs": kept_jobs,
            "removed_jobs": removed_jobs,
            "flags": {
                job_id: [f.value for f in flags]
                for job_id, flags in result.flags.items()
            },
            "stats": {
                "total": result.kept_count + result.removed_count,
                "kept": result.kept_count,
                "removed": result.removed_count,
                "flagged": result.flagged_count,
            },
        }


# Convenience function for simple usage
def create_fact_filter_service(
    logger: logging.Logger | None = None,
) -> FactFilterService:
    """Create a FactFilterService with default configuration."""
    return FactFilterService(logger=logger)
