"""
Sprint 3b Story 1: Apply Now public types (Pydantic).

HTTP payloads use match_quality and apply_now_distribution — not internal tier letters.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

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
    matching_jobs: Optional[List[Dict[str, Any]]] = None
