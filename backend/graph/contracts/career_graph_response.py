"""
Career Graph Response Contract v1.0

This module defines the stable JSON response schema for career graph features.
All graph-walk features MUST return data conforming to these Pydantic models.

DO NOT MODIFY without versioning. Breaking changes require a new version.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


# =============================================================================
# Industry Match (P→I)
# =============================================================================

class IndustryMatch(BaseModel):
    """A single industry matched from profession."""
    to_key: str = Field(..., description="Canonical industry key for traversal")
    to_name: str = Field(..., description="Human-readable industry name for UI")
    weight: float = Field(..., ge=0, le=1, description="Employment share weight (0-1)")
    rank: int = Field(..., ge=1, description="Rank position (1 = highest weight)")

    class Config:
        json_schema_extra = {
            "example": {
                "to_key": "information",
                "to_name": "Information Technology",
                "weight": 0.35,
                "rank": 1
            }
        }


# =============================================================================
# Company Match (P→I→Company)
# =============================================================================

class CompanyMatch(BaseModel):
    """A company matched via profession→industry path."""
    company_id: str = Field(..., description="Unique company identifier")
    company_name: str = Field(..., description="Company display name")
    industry_key: str = Field(..., description="Matched industry key")
    score: float = Field(..., ge=0, le=1, description="Match score from P→I weight")
    why: str = Field(..., description="Human-readable explanation of the match")

    class Config:
        json_schema_extra = {
            "example": {
                "company_id": "C001",
                "company_name": "TechCorp Inc",
                "industry_key": "information",
                "score": 0.35,
                "why": "Your profession (Software Developer) has 35% employment in Information Technology"
            }
        }


# =============================================================================
# Adjacent Role (P→I→P)
# =============================================================================

class AdjacentRole(BaseModel):
    """A profession reachable via shared industry."""
    to_key: str = Field(..., description="Canonical profession key")
    to_name: str = Field(..., description="Human-readable profession name")
    score: float = Field(..., ge=0, description="Adjacency score (product of weights)")
    via_industry: str = Field(..., description="Industry key that connects the professions")
    via_industry_name: str = Field(..., description="Industry name for display")
    why: str = Field(..., description="Human-readable explanation of the connection")

    class Config:
        json_schema_extra = {
            "example": {
                "to_key": "data_scientists",
                "to_name": "Data Scientists & Analysts",
                "score": 0.05,
                "via_industry": "information",
                "via_industry_name": "Information Technology",
                "why": "Data Scientists work in Information Technology (where 35% of Software Developers work)"
            }
        }


# =============================================================================
# Full Response Contract
# =============================================================================

class CareerGraphResponse(BaseModel):
    """
    Complete response for career graph features.

    This is the stable contract for the response node output.
    Frontend can rely on this structure.
    """

    # Input echo (for debugging/verification)
    profession_key: str = Field(..., description="Input profession key")
    profession_name: Optional[str] = Field(None, description="Resolved profession name")

    # P→I results
    industries: List[IndustryMatch] = Field(
        default_factory=list,
        description="Top industries for this profession (P→I walk)"
    )

    # P→I→Company results
    companies: List[CompanyMatch] = Field(
        default_factory=list,
        description="Companies ranked by industry match (P→I→Company)"
    )

    # P→I→P results
    adjacent_roles: List[AdjacentRole] = Field(
        default_factory=list,
        description="Related professions via shared industries (P→I→P walk)"
    )

    # Metadata
    version: str = Field(default="1.0", description="Response contract version")

    class Config:
        json_schema_extra = {
            "example": {
                "profession_key": "software_developers",
                "profession_name": "Software & Applications Developers",
                "industries": [
                    {"to_key": "information", "to_name": "Information Technology", "weight": 0.35, "rank": 1}
                ],
                "companies": [
                    {"company_id": "C001", "company_name": "TechCorp", "industry_key": "information",
                     "score": 0.35, "why": "35% of Software Developers work in Information Technology"}
                ],
                "adjacent_roles": [
                    {"to_key": "data_scientists", "to_name": "Data Scientists", "score": 0.05,
                     "via_industry": "information", "via_industry_name": "Information Technology",
                     "why": "Both roles are common in Information Technology"}
                ],
                "version": "1.0"
            }
        }


# =============================================================================
# Validation Helpers
# =============================================================================

def validate_response(data: dict) -> CareerGraphResponse:
    """Validate a dict against the response contract."""
    return CareerGraphResponse.model_validate(data)


def response_schema() -> dict:
    """Get JSON schema for the response contract."""
    return CareerGraphResponse.model_json_schema()
