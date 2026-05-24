"""
Shared company-to-frontend field transform.

Both /browse and /chat must return identical field sets so the same
OpportunityCard component renders correctly. This module is the single
source of truth for that mapping.
"""

from typing import Any, Dict


def transform_company_for_frontend(c: Dict[str, Any]) -> Dict[str, Any]:
    """Map a raw company dict (DB + ranker + enrichment) to the canonical
    frontend shape. Every key is always present (with a default) so the
    UI never has to guard against missing keys."""

    company_id = c.get("company_id") or c.get("id")

    tier = c.get("tier", "C")
    match_quality = c.get("match_quality")
    if not match_quality and tier == "A":
        match_quality = "role_match"
    elif not match_quality and tier == "B":
        match_quality = "skills_match"

    return {
        # Identity
        "id": company_id,
        "company_id": company_id,
        "name": c.get("name"),
        "industry": c.get("industry"),
        "categories": c.get("categories", []),
        "location": c.get("location"),
        "location_data": c.get("location_data", []),
        "description": c.get("description"),
        "website": c.get("website"),
        # Counts
        "open_job_count": c.get("open_job_count", 0),
        "salary_range": c.get("salary_range"),
        # Match / tier
        "tier": tier,
        "match_quality": match_quality,
        "tier_reason": c.get("tier_reason", ""),
        "has_matching_jobs": c.get("has_matching_jobs", tier in ("A", "B")),
        "matching_job_count": c.get("matching_job_count", 0),
        "matching_jobs": c.get("matching_jobs", []),
        "has_open_jobs": c.get("has_open_jobs", c.get("open_job_count", 0) > 0),
        "role_match_job_count": c.get("role_match_job_count", 0),
        "skills_match_job_count": c.get("skills_match_job_count", 0),
        "jobs_by_class": c.get("jobs_by_class", {"A": [], "B": []}),
        # Enrichment
        "match_reasons": c.get("match_reasons"),
        "positioning_advice": c.get("positioning_advice"),
        "career_intelligence": c.get("career_intelligence"),
        "skill_match_score": c.get("skill_match_score"),
        "industry_fit_score": c.get("industry_fit_score"),
        "overall_career_score": c.get("overall_career_score"),
        "key_insights": c.get("key_insights"),
        "why_this_company": c.get("why_this_company"),
        "opportunity_label": c.get("opportunity_label"),
        "transferable_why": c.get("transferable_why"),
        "insights": c.get("insights"),
        # Graph ranking
        "graph_score": c.get("graph_score"),
        "graph_why": c.get("graph_why"),
        # Scoring
        "composite_score": c.get("composite_score"),
        "score_breakdown": c.get("score_breakdown"),
        "match_percentage": c.get("match_percentage"),
        "matching_skills": c.get("matching_skills") or [],
        # Display fields
        "logo_url": c.get("logo_url"),
        "company_type": c.get("company_type"),
        "founded_year": c.get("founded_year"),
        "specialties": c.get("specialties"),
        "employees_min": c.get("employees_min"),
        "employees_max": c.get("employees_max"),
        "funding_stage": c.get("funding_stage"),
        "social_url": c.get("social_url"),
        # Intent scoring
        "intent_grade": c.get("intent_grade"),
        "intent_score": c.get("intent_score"),
        "intent_signals": c.get("intent_signals"),
        # Ranker provenance
        "agent_action": c.get("agent_action"),
        "tier_c_fallback": c.get("tier_c_fallback"),
        "_source_channel": c.get("_source_channel"),
        "is_verified": c.get("is_verified"),
        "source": c.get("source"),
        "origin": c.get("origin"),
        "relevance_score": c.get("relevance_score"),
    }
