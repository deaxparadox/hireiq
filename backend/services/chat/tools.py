from typing import Optional
from pydantic import BaseModel, Field
from langchain_core.tools import StructuredTool


class SearchCompaniesInput(BaseModel):
    target_role: Optional[str] = Field(default=None, description="Job title or role (e.g. 'Software Engineer', 'Product Manager'). Job titles only — never put a business sector here.")
    target_industry: Optional[str] = Field(default=None, description="Business sector (e.g. 'Fintech', 'Healthcare', 'Manufacturing'). Business sectors only — never put a job title here.")
    location: Optional[str] = Field(default=None, description="City or country (e.g. 'Amsterdam', 'Netherlands')")
    skills: Optional[list[str]] = Field(default=None, description="Specific technical or domain skills mentioned by the user")
    exclude_ids: Optional[list[str]] = Field(default=None, description="Company IDs already shown to the user — used for 'show me more' requests")


class GetCompanyDetailsInput(BaseModel):
    company_name: str = Field(description="Exact name of the company the user is asking about")


class ClarifyInput(BaseModel):
    question: str = Field(description="The clarifying question to ask the user. Use ONLY when there is no role, no industry, AND no location to search with.")


def _noop_search(**kwargs) -> str:
    return ""

def _noop_details(**kwargs) -> str:
    return ""

def _noop_clarify(**kwargs) -> str:
    return ""


search_companies_tool = StructuredTool.from_function(
    func=_noop_search,
    name="search_companies",
    description="Search for companies hiring for specific roles in specific industries and locations. Extract role, industry, location from the user's current message.",
    args_schema=SearchCompaniesInput,
)

get_company_details_tool = StructuredTool.from_function(
    func=_noop_details,
    name="get_company_details",
    description="Get detailed information about a specific company. Use when the user asks about a company by name.",
    args_schema=GetCompanyDetailsInput,
)

clarify_tool = StructuredTool.from_function(
    func=_noop_clarify,
    name="clarify",
    description="Ask the user for more information when their query is too vague to search. Use ONLY when there is no role, no industry, AND no location.",
    args_schema=ClarifyInput,
)

CHAT_TOOLS = [search_companies_tool, get_company_details_tool, clarify_tool]
