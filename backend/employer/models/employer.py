from pydantic import BaseModel
from typing import Optional


class EmployerSignupRequest(BaseModel):
    email: str
    password: str
    org_name: str
    industry: str
    company_size: str


class EmployerProfile(BaseModel):
    user_id: str
    org_id: Optional[str] = None
    org_name: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    role: str = "employer"
