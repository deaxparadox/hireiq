"""
Sprint 3b Story 1: Apply Now public types (Pydantic).

HTTP payloads use match_quality and apply_now_distribution — not internal tier letters.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

MatchQualityPublic = Literal["role_match", "skills_match", "explore"]


class ApplyNowDistribution(BaseModel):
    """Browse / chat search: counts for role vs skills matches (no explore in list)."""

    role_match: int = 0
    skills_match: int = 0


class MatchQualityBreakdown(BaseModel):
    """Saved companies dashboard: includes explore (networking / legacy)."""

    role_match: int = 0
    skills_match: int = 0
    explore: int = 0


class MatchingJob(BaseModel):
    """
    Minimum job shape that ranker/tiering surfaces emit on
    ApplyNowCompanyCard.matching_jobs. Extras are tolerated (some callers
    push category, score, urls) via `extra="allow"`, but the named fields
    are the documented contract.
    """

    class Config:
        extra = "allow"

    id: Optional[str] = None
    title: Optional[str] = None
    company_id: Optional[str] = None
    last_seen_at: Optional[str] = None
    category: Optional[str] = Field(None, description="A/B/C class assigned by the tiering pass")
    extracted_skills: Optional[List[str]] = None
    url: Optional[str] = None
    location: Optional[str] = None


class ApplyNowCompanyCard(BaseModel):
    """
    Subset of company JSON guaranteed for Apply Now surfaces after sanitization.

    Full company dicts may include more fields; this documents the Story 1 contract.
    """

    class Config:
        extra = "allow"

    name: str
    company_id: Optional[str] = None
    match_quality: MatchQualityPublic
    tier_reason: Optional[str] = Field(None, description="Why this company matched (human-readable)")
    has_matching_jobs: Optional[bool] = None
    role_match_job_count: Optional[int] = None
    skills_match_job_count: Optional[int] = None
    matching_jobs: Optional[List[MatchingJob]] = Field(
        None,
        description=(
            "Job rows attached to this card. Order is rank-descending. "
            "Capped to ~10 by the ranker; over-large lists indicate a bug."
        ),
        max_length=50,
    )
