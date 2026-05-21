from typing import Optional, Literal
from pydantic import BaseModel


class EmployerOrg(BaseModel):
    id: str
    name: str
    industry: str
    company_size: str
    website: Optional[str] = None
    logo_url: Optional[str] = None


class EmployerTeamMember(BaseModel):
    id: str
    org_id: str
    user_id: str
    role: Literal['owner', 'admin', 'member']
    invited_by: Optional[str] = None  # null for org owner


class EnrichedJD(BaseModel):
    title: str
    seniority_level: str            # 'junior' | 'mid' | 'senior' | 'lead' | 'head'
    employment_type: str            # 'full_time' | 'part_time' | 'contract'
    location: str
    remote_policy: str              # 'onsite' | 'hybrid' | 'remote'
    required_skills: list[str]
    preferred_skills: list[str]
    required_experience_years: int
    required_industries: list[str]
    salary_range: Optional[dict] = None   # { min, max, currency }
    key_responsibilities: list[str]
    team_context: Optional[str] = None
    intake_branch: str
    confidence: float               # 0.0–1.0


class EmployerRole(BaseModel):
    id: str
    org_id: str
    created_by: str
    title: str
    status: Literal['draft', 'active', 'filled', 'closed']
    raw_jd: Optional[str] = None
    intake_branch: Optional[str] = None
    enriched_jd: Optional[EnrichedJD] = None


class RolePatchRequest(BaseModel):
    title: Optional[str] = None
    status: Optional[Literal['draft', 'active', 'filled', 'closed']] = None
    raw_jd: Optional[str] = None


class EmployerSignupRequest(BaseModel):
    email: str
    password: str
    org_name: str
    industry: str
    company_size: str


class EmployerSignupResponse(BaseModel):
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user_id: str
    org_id: str
