"""
Sprint 3b Story 1: Apply Now public API contract.

Internal tiering still uses eligibility classes A/B/C; HTTP responses must not
expose the `tier` field or tier_distribution with A/B/C keys. Clients use
match_quality and apply_now_distribution instead.

Public match_quality includes ``explore`` for saved/networking contexts that
map to internal tier C (no strong Apply Now job line-up).
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Literal, Optional

# Apply Now list (search/browse/chat): role vs skills only
MatchQuality = Literal["role_match", "skills_match"]
# Full public surface (saved CRM, contacts, email-draft): includes explore
MatchQualityPublic = Literal["role_match", "skills_match", "explore"]

MATCH_QUALITY_ROLE: MatchQuality = "role_match"
MATCH_QUALITY_SKILLS: MatchQuality = "skills_match"
MATCH_QUALITY_EXPLORE: Literal["explore"] = "explore"


def eligibility_tier_to_match_quality(tier: Optional[str]) -> Optional[MatchQuality]:
    """Map internal eligibility tier letter to Apply Now match_quality (A/B only)."""
    if tier == "A":
        return MATCH_QUALITY_ROLE
    if tier == "B":
        return MATCH_QUALITY_SKILLS
    return None


def eligibility_tier_to_public_match_quality(tier: Optional[str]) -> MatchQualityPublic:
    """Map internal tier to public match_quality including explore for tier C."""
    if tier == "A":
        return MATCH_QUALITY_ROLE
    if tier == "B":
        return MATCH_QUALITY_SKILLS
    return MATCH_QUALITY_EXPLORE


def internal_tier_from_public_match_quality(mq: Optional[str]) -> str:
    """Contacts / engage: map public match_quality to internal A/B/C for ContactService."""
    if mq == MATCH_QUALITY_ROLE:
        return "A"
    if mq == MATCH_QUALITY_SKILLS:
        return "B"
    return "C"


def compute_apply_now_distribution(companies: List[Dict[str, Any]]) -> Dict[str, int]:
    """Count Apply Now cards by match quality (no Tier letters in response keys)."""
    dist = {"role_match": 0, "skills_match": 0}
    for c in companies:
        mq = c.get("match_quality") or eligibility_tier_to_match_quality(c.get("tier"))
        if mq == MATCH_QUALITY_ROLE:
            dist["role_match"] += 1
        elif mq == MATCH_QUALITY_SKILLS:
            dist["skills_match"] += 1
    return dist


def compute_match_quality_breakdown_saved(company_data_list: List[Dict[str, Any]]) -> Dict[str, int]:
    """Counts for saved-company dashboard: role_match, skills_match, explore."""
    dist = {"role_match": 0, "skills_match": 0, "explore": 0}
    for cd in company_data_list:
        mq = cd.get("match_quality") or eligibility_tier_to_public_match_quality(cd.get("tier"))
        if mq == MATCH_QUALITY_ROLE:
            dist["role_match"] += 1
        elif mq == MATCH_QUALITY_SKILLS:
            dist["skills_match"] += 1
        else:
            dist["explore"] += 1
    return dist


def company_for_public_api(company: Dict[str, Any]) -> Dict[str, Any]:
    """
    Copy company dict for JSON responses: drop internal `tier`, ensure match_quality.
    Mutates no inputs.
    """
    out = deepcopy(company)
    internal_tier = out.pop("tier", None)
    if not out.get("match_quality"):
        out["match_quality"] = eligibility_tier_to_public_match_quality(internal_tier)
    return out


def company_data_for_public_api(company_data: Dict[str, Any]) -> Dict[str, Any]:
    """Sanitize nested company_data on saved_companies rows."""
    return company_for_public_api(company_data)


def saved_company_row_for_public_api(row: Dict[str, Any]) -> Dict[str, Any]:
    """Deep-copy a saved_companies DB row; sanitize company_data only."""
    out = deepcopy(row)
    cd = out.get("company_data")
    if isinstance(cd, dict):
        out["company_data"] = company_data_for_public_api(cd)
    return out


def sort_key_public_match_quality(company_data: Dict[str, Any]) -> int:
    """Sort order: role_match (0), skills_match (1), explore (2)."""
    mq = company_data.get("match_quality") or eligibility_tier_to_public_match_quality(
        company_data.get("tier")
    )
    if mq == MATCH_QUALITY_ROLE:
        return 0
    if mq == MATCH_QUALITY_SKILLS:
        return 1
    return 2


def sanitize_companies_for_public_api(companies: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [company_for_public_api(c) for c in companies]


def sanitize_panel_data_for_public_api(panel_data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Sanitize companies inside panel_data for chat HTTP responses."""
    if not panel_data or not isinstance(panel_data, dict):
        return panel_data
    out = deepcopy(panel_data)
    comps = out.get("companies")
    if isinstance(comps, list):
        out["companies"] = sanitize_companies_for_public_api(comps)
    return out


def sanitize_query_results_for_public_api(query_results: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Strip tier from companies and replace tier_distribution when serializing query_results."""
    if not query_results or not isinstance(query_results, dict):
        return query_results
    out = deepcopy(query_results)
    out.pop("tier_distribution", None)
    comps = out.get("companies")
    if isinstance(comps, list):
        sanitized = sanitize_companies_for_public_api(comps)
        out["companies"] = sanitized
        out["apply_now_distribution"] = compute_apply_now_distribution(sanitized)
    return out
