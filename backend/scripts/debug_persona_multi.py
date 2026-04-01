#!/usr/bin/env python3
"""
Debug script: Run 5 varied synthetic users through generate_persona_summary().
Shows raw profile → graph calls → mapped industries → final Persona JSON.

Usage: cd backend && source venv/bin/activate && python scripts/debug_persona_multi.py
"""

import asyncio
import json
import sys
import os
import time
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Dict, Any, Optional, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ═══════════════════════════════════════════════════════════════════════════════
# 5 Synthetic user profiles — varied backgrounds
# ═══════════════════════════════════════════════════════════════════════════════

USERS: List[Dict[str, Any]] = [
    {
        "label": "USER 1: ML Engineer (STEM edu + ML skills → should get STEM boost)",
        "profile": {
            "current_role": "Data Scientist",
            "target_role": "Machine Learning Engineer",
            "target_industry": "Technology",
            "resume_skills": ["Python", "TensorFlow", "PyTorch", "SQL", "Docker", "Kubernetes", "Spark"],
            "resume_education": [{"degree": "MSc in Computer Engineering", "field": "Computer Engineering"}],
            "resume_work_experience": [{"title": "Data Scientist", "company": "DataCorp"}],
            "resume_full_name": "Alice Zhang",
            "resume_email": "alice@example.com",
        },
        "assessment": {
            "communication_clarity": 0.82,
            "technical_depth": 0.91,
            "domain_expertise": 0.78,
            "problem_solving_rigor": 0.85,
            "ownership_accountability": 0.70,
            "experience_consistency": 0.65,
            "impact_evidence": 0.45,
            "overall_credibility": 0.80,
        },
    },
    {
        "label": "USER 2: Product Manager (non-STEM, no assessment)",
        "profile": {
            "current_role": "Business Analyst",
            "target_role": "Product Manager",
            "target_industry": "FinTech",
            "resume_skills": ["Product Strategy", "SQL", "Jira", "Agile", "Stakeholder Management"],
            "resume_education": [{"degree": "MBA", "field": "Business Administration"}],
            "resume_work_experience": [{"title": "Business Analyst", "company": "BigBank"}],
            "resume_full_name": "Carlos Reyes",
            "resume_email": "carlos@example.com",
        },
        "assessment": None,
    },
    {
        "label": "USER 3: UX Designer (design + tech crossover)",
        "profile": {
            "current_role": "UI Designer",
            "target_role": "UX Designer",
            "target_industry": "E-commerce",
            "resume_skills": ["Figma", "User Research", "Prototyping", "CSS", "React", "Design Systems"],
            "resume_education": [{"degree": "BFA in Graphic Design", "field": "Graphic Design"}],
            "resume_work_experience": [{"title": "UI Designer", "company": "ShopifyClone"}],
            "resume_full_name": "Priya Sharma",
            "resume_email": "priya@example.com",
        },
        "assessment": {
            "communication_clarity": 0.90,
            "technical_depth": 0.55,
            "domain_expertise": 0.72,
            "problem_solving_rigor": 0.68,
            "ownership_accountability": 0.80,
            "experience_consistency": 0.75,
            "impact_evidence": 0.60,
            "overall_credibility": 0.72,
        },
    },
    {
        "label": "USER 4: DevOps Engineer (STEM edu, infra skills)",
        "profile": {
            "current_role": "Systems Administrator",
            "target_role": "DevOps Engineer",
            "target_industry": None,
            "resume_skills": ["Linux", "Docker", "Kubernetes", "Terraform", "AWS", "Python", "CI/CD", "Ansible"],
            "resume_education": [{"degree": "BSc in Computer Science", "field": "Computer Science"}],
            "resume_work_experience": [{"title": "Sysadmin", "company": "HostingCo"}],
            "resume_full_name": "Jake Miller",
            "resume_email": "jake@example.com",
        },
        "assessment": None,
    },
    {
        "label": "USER 5: Career changer — teacher → data analyst (minimal skills)",
        "profile": {
            "current_role": "High School Teacher",
            "target_role": "Data Analyst",
            "target_industry": "Healthcare",
            "resume_skills": ["Excel", "Statistics", "Communication"],
            "resume_education": [{"degree": "BA in Mathematics", "field": "Mathematics"}],
            "resume_work_experience": [{"title": "Math Teacher", "company": "Lincoln High"}],
            "resume_full_name": "Dana Kim",
            "resume_email": "dana@example.com",
        },
        "assessment": None,
    },
]


def separator(title: str) -> str:
    return f"\n{'=' * 80}\n{title}\n{'=' * 80}"


def sub_header(title: str) -> str:
    return f"\n--- {title} ---"


async def debug_one_user(user: Dict[str, Any], index: int):
    """Run full debug pipeline for one synthetic user."""
    from services.user.portfolio_service import (
        _sanitize_skills,
        _build_headline,
        _build_interview_profile,
        _map_to_vertical,
        _should_boost_stem,
        PortfolioGeneratorService,
        INDUSTRY_VERTICAL_MAP,
    )
    from core.ontology_cache import get_ontology_cache
    from services.intelligence.career_graph_service import get_career_graph_service

    label = user["label"]
    profile = user["profile"]
    assessment = user["assessment"]

    print(separator(label))

    # ─── A. Raw profile ───────────────────────────────────────────────────
    print(sub_header("A. Raw profile data"))
    display_profile = {k: v for k, v in profile.items() if k not in ("resume_email",)}
    print(json.dumps(display_profile, indent=2, default=str))

    # ─── B. Assessment ────────────────────────────────────────────────────
    print(sub_header("B. Assessment scores"))
    if assessment:
        for dim, score in assessment.items():
            bar = "█" * int(score * 20) + "░" * (20 - int(score * 20))
            print(f"  {dim:30s} {score:.2f}  {bar}")
    else:
        print("  (no assessment — will get interview hints instead)")

    # ─── C. Headline ──────────────────────────────────────────────────────
    print(sub_header("C. Headline (pure)"))
    headline = _build_headline(
        profile.get("current_role"),
        profile.get("target_role"),
        profile.get("target_industry"),
    )
    print(f"  {headline}")

    # ─── D. STEM boost check ─────────────────────────────────────────────
    print(sub_header("D. STEM boost eligible?"))
    is_stem = _should_boost_stem(profile)
    print(f"  {is_stem}")

    # ─── E. Graph calls (P→I, E→I, E→P→I) ───────────────────────────────
    cache = get_ontology_cache()
    graph_svc = get_career_graph_service()
    target_role = profile.get("target_role")

    print(sub_header("E. Graph calls — raw results"))

    # P→I
    print("\n  >> P→I (profession → industries):")
    if target_role:
        _, role_meta = cache.normalize_term(target_role, "professions")
        p_key = role_meta.get("key", target_role)
        print(f"     profession_key = {p_key}")
        try:
            p2i = graph_svc.get_industries(p_key, limit=5)
            if not p2i:
                # Try alt key
                normalized_role, _ = cache.normalize_term(target_role, "professions")
                alt_key = normalized_role.lower().replace(" ", "_")
                if alt_key != p_key:
                    p2i = graph_svc.get_industries(alt_key, limit=5)
                    if p2i:
                        p_key = alt_key
                        print(f"     (fallback) profession_key = {alt_key}")
            for m in p2i:
                mapped_name, mapped_hint = _map_to_vertical(m.to_key, m.to_name)
                status = f"→ {mapped_name}" if mapped_name else "→ DROPPED (unmapped)"
                print(f"     [{m.rank}] {m.to_key}: \"{m.to_name}\" (w={m.weight:.3f}) {status}")
            if not p2i:
                print("     (no results)")
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; debug inspection is best-effort.
            print(f"     ERROR: {e}")
    else:
        print("     (skipped — no target_role)")

    # E→I
    print("\n  >> E→I (education → industries):")
    education = profile.get("resume_education")
    education_key = None
    if education and isinstance(education, list) and len(education) > 0:
        first = education[0]
        if isinstance(first, dict):
            field = first.get("field") or first.get("major")
            if field:
                _, edu_meta = cache.normalize_term(str(field), "education")
                education_key = edu_meta.get("key")
            if not education_key:
                degree = first.get("degree", "")
                import re
                match = re.search(r'(?:in|of)\s+(.+)', str(degree), re.IGNORECASE)
                if match:
                    _, edu_meta = cache.normalize_term(match.group(1).strip(), "education")
                    education_key = edu_meta.get("key")
    print(f"     education_key = {education_key}")
    if education_key:
        try:
            e2i = graph_svc.get_industries_from_education(education_key, limit=5)
            for item in e2i:
                key = item.get("industry_key", "")
                name = item.get("industry_name", key)
                mapped_name, _ = _map_to_vertical(key, name)
                status = f"→ {mapped_name}" if mapped_name else "→ DROPPED (unmapped)"
                print(f"     {key}: \"{name}\" {status}")
            if not e2i:
                print("     (no results)")
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; debug inspection is best-effort.
            print(f"     ERROR: {e}")
    else:
        print("     (skipped — no education_key)")

    # E→P→I
    print("\n  >> E→P→I (education → professions → industries):")
    if education_key:
        try:
            epi = graph_svc.get_education_career_path(education_key)
            if epi and not epi.get("error"):
                for prof in epi.get("professions", [])[:3]:
                    print(f"     Profession: {prof.get('profession_name', '?')}")
                    for ind in prof.get("industries", [])[:3]:
                        key = ind.get("to_key") or ind.get("industry_key", "")
                        name = ind.get("to_name") or ind.get("industry_name", key)
                        mapped_name, _ = _map_to_vertical(key, name)
                        status = f"→ {mapped_name}" if mapped_name else "→ DROPPED (unmapped)"
                        print(f"       {key}: \"{name}\" {status}")
            else:
                print(f"     (no data or error: {epi})")
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; debug inspection is best-effort.
            print(f"     ERROR: {e}")
    else:
        print("     (skipped — no education_key)")

    # ─── F. Full persona summary ─────────────────────────────────────────
    print(sub_header("F. Full persona summary JSON"))

    svc = PortfolioGeneratorService()

    # Mock LLM to avoid real API call
    mock_llm = AsyncMock()
    mock_llm.ainvoke.return_value = MagicMock(
        content=f"A results-driven {profile.get('current_role', 'professional')} transitioning to {profile.get('target_role', 'a new role')}."
    )
    svc.llm = mock_llm

    # Mock assessment fetch
    async def mock_get_assessments(uid):
        return assessment

    with patch("utils.db_auth.get_user_assessments", side_effect=mock_get_assessments):
        t0 = time.time()
        result = await svc.generate_persona_summary(
            profile_data=profile,
            user_id=f"synthetic_user_{index}",
        )
        elapsed = time.time() - t0

    result_dict = result.dict()
    print(json.dumps(result_dict, indent=2, default=str))

    # ─── G. Quick quality check ──────────────────────────────────────────
    print(sub_header("G. Quality check"))
    ti = result.transferable_industries
    if ti:
        print(f"  primary_fits ({len(ti.primary)}):")
        for f in ti.primary:
            print(f"    - {f.industry} [{f.source}] — {f.demand_hint or 'no hint'}")
        print(f"  also_fits ({len(ti.also_fits)}):")
        for f in ti.also_fits:
            print(f"    - {f.industry} [{f.source}] — {f.demand_hint or 'no hint'}")
        print(f"  primary capped at 3?  {'YES' if len(ti.primary) <= 3 else 'NO — BUG!'}")
        print(f"  also_fits capped at 4? {'YES' if len(ti.also_fits) <= 4 else 'NO — BUG!'}")

        # Check for garbage names
        all_names = [f.industry for f in ti.primary] + [f.industry for f in ti.also_fits]
        garbage = [n for n in all_names if len(n) > 30 or "&" in n and "/" in n]
        if garbage:
            print(f"  POSSIBLE GARBAGE NAMES: {garbage}")
        else:
            print(f"  All industry names look clean.")
    else:
        print("  transferable_industries = null")

    if result.skill_plan:
        sp = result.skill_plan
        print(f"  skill_plan: {sp.match_pct}% match ({sp.match_label}), {len(sp.hard_skill_gaps)} gaps")
    else:
        print("  skill_plan = null")

    print(f"  has_assessment: {result.metadata.has_assessment}")
    print(f"  interview_profile: {'present' if result.interview_profile else 'null (hints shown)'}")
    print(f"  generation_time: {elapsed:.2f}s")
    print(f"  llm_calls: {result.metadata.llm_calls}")


async def main():
    print("=" * 80)
    print("MULTI-USER PERSONA DEBUG REPORT")
    print(f"5 synthetic users × real graph/ontology × mocked LLM + assessment")
    print("=" * 80)

    for i, user in enumerate(USERS, 1):
        await debug_one_user(user, i)

    print("\n\n" + "=" * 80)
    print("END OF MULTI-USER DEBUG REPORT")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
