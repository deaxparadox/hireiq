"""
Typed models for fact-based filtering.

This module defines the data structures used in fact filtering.
All models are immutable (frozen dataclasses) to prevent accidental mutation.

Responsibility: Data structures only. No logic.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Set


class FilterFlag(str, Enum):
    """Flags for jobs with uncertain data. Flagged jobs are KEPT, not removed."""

    LANGUAGE_UNKNOWN = "language_unknown"
    LOCATION_UNKNOWN = "location_unknown"
    LEVEL_UNKNOWN = "level_unknown"
    REMOTE_REGION_UNCLEAR = "remote_region_unclear"
    WORK_ARRANGEMENT_UNKNOWN = "work_arrangement_unknown"
    SALARY_UNKNOWN = "salary_unknown"


class RemovalReason(str, Enum):
    """Reasons why a job was removed. Only facts can be removal reasons."""

    LANGUAGE_MISMATCH = "language_mismatch"
    LEVEL_MISMATCH = "level_mismatch"
    LOCATION_MISMATCH = "location_mismatch"
    REMOTE_REGION_MISMATCH = "remote_region_mismatch"
    DEAL_BREAKER = "deal_breaker"  # Story 6: user deal-breaker (e.g. no onsite, no startups)


@dataclass(frozen=True)
class Job:
    """
    Immutable job data for filtering.

    All fields that could affect filtering are explicit.
    Optional fields use None, not empty strings.
    """

    id: str
    title: str
    language: str | None = None
    level: str | None = None
    location: str | None = None
    work_arrangement: str | None = None  # "onsite" | "remote" | "hybrid"
    remote_region: str | None = None  # "EMEA" | "US" | etc.
    salary_min: int | None = None
    salary_max: int | None = None
    # Pass-through fields for job display (not used in filtering logic)
    source_url: str | None = None  # LinkedIn/external URL for Apply & Track
    posted_at: str | None = None  # When job was originally posted
    last_seen_at: str | None = None  # When PredictLeads last verified job is open
    # Story 7 (Sprint 2c): jobs schema uses `tags` for skill/tech keywords.
    tags: List[str] | None = None
    # SC-1: Real skills extracted from job description (preferred over tags)
    extracted_skills: List[str] | None = None
    # Story 6: company-level data for deal-breaker filtering (e.g. "no startups")
    company_size: str | None = None  # "startup" | "small" | "medium" | "enterprise" etc.

    def with_flag(self, flag: FilterFlag) -> "FlaggedJob":
        """Create a flagged version of this job."""
        return FlaggedJob(job=self, flags=frozenset([flag]))


@dataclass(frozen=True)
class FlaggedJob:
    """A job with one or more uncertainty flags."""

    job: Job
    flags: frozenset[FilterFlag] = field(default_factory=frozenset)

    def add_flag(self, flag: FilterFlag) -> "FlaggedJob":
        """Return new FlaggedJob with additional flag."""
        return FlaggedJob(job=self.job, flags=self.flags | {flag})


@dataclass(frozen=True)
class RemovedJob:
    """A job that was removed with the reason."""

    job: Job
    reason: RemovalReason
    detail: str  # Human-readable detail, e.g., "Required: Dutch, User: English"


@dataclass(frozen=True)
class UserProfile:
    """
    User profile data relevant for fact filtering.

    Only includes fields that affect fact-based filtering.
    Preferences (salary expectations, culture fit) are NOT here.

    REMOVED (not needed - fields don't exist in DB):
    - level: career_level doesn't exist in user_profiles
    - country: target_country doesn't exist in user_profiles
    """

    id: str
    language: str | None = None
    location: str | None = None
    deal_breakers: tuple[str, ...] = ()  # Story 6: e.g. ("no fully onsite", "no startups")


@dataclass(frozen=True)
class FilterResult:
    """
    Result of fact filtering.

    Separates jobs into three categories:
    - kept: Jobs that passed all filters (may include flagged jobs)
    - removed: Jobs that failed a fact check (with reason)
    - flags: Mapping of job_id to flags for uncertainty warnings
    """

    kept_jobs: tuple[Job | FlaggedJob, ...]
    removed_jobs: tuple[RemovedJob, ...]
    flags: Dict[str, Set[FilterFlag]]  # job_id -> flags

    @property
    def kept_count(self) -> int:
        return len(self.kept_jobs)

    @property
    def removed_count(self) -> int:
        return len(self.removed_jobs)

    @property
    def flagged_count(self) -> int:
        return len([j for j in self.kept_jobs if isinstance(j, FlaggedJob)])


@dataclass(frozen=True)
class LanguageMappings:
    """
    Language compatibility mappings.

    Injected as explicit dependency, not read from global state.
    """

    aliases: Dict[str, str]  # "en" -> "english", "nl" -> "dutch"
    bilingual_languages: Set[str]  # Languages that imply English fluency


@dataclass(frozen=True)
class LevelMappings:
    """
    Career level ordering and groupings.

    Injected as explicit dependency, not read from global state.
    """

    level_order: tuple[str, ...]  # ("intern", "junior", "mid", "senior", ...)
    level_aliases: Dict[str, str]  # "sr" -> "senior", "jr" -> "junior"


@dataclass(frozen=True)
class RegionMappings:
    """
    Geographic region mappings for remote job filtering.

    Injected as explicit dependency, not read from global state.
    """

    region_countries: Dict[str, Set[str]]  # "EMEA" -> {"netherlands", "germany", ...}
