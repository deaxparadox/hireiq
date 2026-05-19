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


class EmployerSignupRequest(BaseModel):
    email: str
    password: str
    org_name: str
    industry: str
    company_size: str


class EmployerSignupResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    org_id: str
