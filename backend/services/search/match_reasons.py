"""
Template-based match reason generator.

Runs inside the ranker after scoring — zero latency, no LLM calls.
Uses data already computed during Layer 3 scoring to produce 2-3
human-readable reasons per company.
"""

from typing import Any, Dict, List

from services.search.normalized_context import NormalizedContext


def generate_match_reasons(
    company: Dict[str, Any],
    ctx: NormalizedContext,
) -> List[str]:
    """Generate up to 3 template match reasons from scored data."""
    reasons: List[str] = []
    is_exploratory = company.get("_source_channel") == "C"

    # 1. Skills match
    matched_skills = company.get("matched_skills") or []
    if matched_skills:
        display = [s.title() for s in matched_skills[:4]]
        reasons.append(f"Your {', '.join(display)} skills match their tech stack")

    # 2. Role match
    matched_titles = company.get("matched_job_titles") or []
    if matched_titles and ctx.role.is_set:
        display = matched_titles[:2]
        if is_exploratory:
            reasons.append(f"Hiring for {', '.join(display)} \u2014 related industry, not your target")
        else:
            reasons.append(f"Hiring for {', '.join(display)} \u2014 matches your target role")

    # 3. Industry alignment
    company_industry = (company.get("industry") or "").strip()
    user_industry = (ctx.industry.value or "") if ctx.industry.is_set else ""
    industry_matched = False
    if company_industry and user_industry:
        if user_industry.lower() in company_industry.lower() or company_industry.lower() in user_industry.lower():
            reasons.append(f"In your target industry: {company_industry}")
            industry_matched = True

    # 4. Location match
    if ctx.location.is_set:
        breakdown = company.get("score_breakdown") or {}
        loc_score = breakdown.get("location_match", 0) if breakdown else 0
        if loc_score >= 0.7:
            raw_location = company.get("location") or ""
            city = raw_location.split(",")[0].strip() if raw_location else ""
            if city:
                reasons.append(f"Based in {city} \u2014 matches your preferred location")

    # 5. Career level fit
    if ctx.career_level.is_set:
        level = ctx.career_level.value
        jobs_by_class = company.get("jobs_by_class") or {}
        a_jobs = jobs_by_class.get("A", [])
        level_lower = str(level).lower()
        for j in a_jobs:
            seniority = (j.get("seniority") or "").lower()
            if seniority and level_lower in seniority:
                reasons.append(f"Roles match your {level}-level experience")
                break

    # 6. Hiring momentum
    job_count = company.get("role_match_job_count", 0) or 0
    breakdown = company.get("score_breakdown") or {}
    freshness = breakdown.get("freshness", 0) if breakdown else 0
    if job_count >= 5 and freshness >= 0.8:
        reasons.append(f"{job_count} open positions posted recently \u2014 actively hiring")
    elif job_count >= 10:
        reasons.append(f"{job_count} open positions \u2014 actively hiring")

    # 7. Industry trajectory (mutually exclusive with #3)
    if not industry_matched and company_industry:
        transferable = ctx.transferable_industries or []
        expanded = ctx.expanded_industry_terms or []
        company_lower = company_industry.lower()
        if company_lower in [t.lower() for t in transferable]:
            reasons.append(f"Your experience transfers well to {company_industry}")
        elif company_lower in [t.lower() for t in expanded]:
            reasons.append(f"Related to your target industry via {company_industry}")

    # 8. Tier C fallback: explain WHY this company is relevant to the user,
    #    not just what it is. Use source channel + user context.
    if not reasons:
        source_channel = company.get("_source_channel", "")
        target_role = (ctx.role.value or "") if ctx.role.is_set else ""

        if is_exploratory and company_industry and user_industry:
            reasons.append(
                f"Adjacent to your {user_industry} focus via {company_industry}"
            )
        elif source_channel == "B" and company_industry:
            reasons.append(
                f"Recommended for your career trajectory \u2014 {company_industry} is growing"
            )
        elif company_industry and user_industry:
            reasons.append(
                f"{company_industry} company \u2014 no {target_role} roles yet"
                if target_role
                else f"{company_industry} \u2014 aligned with your {user_industry} focus"
            )
        elif target_role:
            reasons.append(f"No {target_role} openings yet \u2014 worth watching")
        else:
            reasons.append("Profile-aligned company \u2014 no matching roles currently")

    # Return top 3
    return reasons[:3]
