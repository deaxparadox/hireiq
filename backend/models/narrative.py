from __future__ import annotations

from pydantic import BaseModel, Field


class CandidateNarrative(BaseModel):
    user_id: str
    session_id: str | None = None
    systems: list[str] = Field(default_factory=list, description="Tools, platforms, technologies")
    scale: list[str] = Field(default_factory=list, description="Scope indicators (users, revenue, team size)")
    context: str = Field(default="", description="Operating environment")
    stakeholders: list[str] = Field(default_factory=list, description="Cross-functional relationships")
    outcomes: list[str] = Field(default_factory=list, description="Measurable business results")
    problems_solved: list[str] = Field(default_factory=list, description="Problems they were hired to solve")


class RoleNarrative(BaseModel):
    role_id: str
    session_id: str | None = None
    systems: list[str] = Field(default_factory=list, description="Tech stack, tools, platforms")
    scale: list[str] = Field(default_factory=list, description="Team size, user base, volume")
    context: str = Field(default="", description="Operating environment")
    stakeholders: list[str] = Field(default_factory=list, description="Cross-functional relationships")
    success_metrics: list[str] = Field(default_factory=list, description="What success looks like")
    business_problems: list[str] = Field(default_factory=list, description="Problems this hire will solve")
