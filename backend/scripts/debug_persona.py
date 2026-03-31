#!/usr/bin/env python3
"""
Debug script: Full inspection of generate_persona_summary() for a specific user.
Outputs all intermediate inputs, graph results, LLM prompt/response, and final output.

Usage: cd backend && source venv/bin/activate && python scripts/debug_persona.py
"""

import asyncio
import json
import sys
import os
import time
import httpx

# Ensure backend is on the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

USER_ID = "3cb40cf2-6baf-4f18-b905-83ea04fc47ee"


def redact(profile: dict) -> dict:
    """Redact PII from profile for display."""
    redacted = dict(profile)
    for key in ("email", "resume_email", "resume_full_name", "id", "user_id"):
        if key in redacted:
            redacted[key] = "[REDACTED]"
    return redacted


async def main():
    print("=" * 80)
    print("PERSONA SUMMARY DEBUG REPORT")
    print("=" * 80)

    # ─── SECTION 1: Raw inputs ───────────────────────────────────────────

    print("\n\n" + "=" * 80)
    print("SECTION 1: FULL BACKEND INPUTS AND OUTPUTS")
    print("=" * 80)

    # 1a. User profile from DB
    print("\n--- 1a. user_profiles row ---")
    from utils.db_auth import get_user_profile, get_user_assessments
    profile = await get_user_profile(USER_ID)
    if profile:
        print(json.dumps(redact(profile), indent=2, default=str))
    else:
        print("ERROR: No profile found for user_id:", USER_ID)
        return

    # 1b. Assessment scores
    print("\n--- 1b. user_assessments row ---")
    assessment = await get_user_assessments(USER_ID)
    if assessment:
        print(json.dumps(assessment, indent=2, default=str))
    else:
        print("No assessment row found for this user_id.")

    # Clean profile for service input
    profile_data = dict(profile)
    for field in ('id', 'user_id', 'created_at', 'updated_at', 'email'):
        profile_data.pop(field, None)

    # 1c. Sanitized skills
    print("\n--- 1c. Sanitized resume_skills ---")
    from services.user.portfolio_service import _sanitize_skills, _build_headline, _build_interview_profile
    raw_skills = profile_data.get("resume_skills")
    print(f"Raw: {raw_skills}")
    sanitized_skills = _sanitize_skills(raw_skills)
    print(f"Sanitized: {sanitized_skills}")

    # 1d. Headline
    print("\n--- 1d. Headline ---")
    headline = _build_headline(
        profile_data.get("current_role"),
        profile_data.get("target_role"),
        profile_data.get("target_industry"),
    )
    print(f"Headline: {headline}")

    # 1e. GraphInsightsService.skill_gap()
    print("\n--- 1e. GraphInsightsService.skill_gap() ---")
    target_role = profile_data.get("target_role")
    if target_role:
        try:
            from core.ontology_cache import get_ontology_cache
            from services.intelligence.graph_insights_service import get_graph_insights_service

            cache = get_ontology_cache()
            normalized_role, role_meta = cache.normalize_term(target_role, "professions")
            profession_key = role_meta.get("key", normalized_role)
            print(f"Target role: {target_role}")
            print(f"Normalized: {normalized_role}")
            print(f"Profession key: {profession_key}")
            print(f"User skills (sanitized): {sanitized_skills}")

            svc = get_graph_insights_service()
            gap_result = svc.skill_gap(
                user_skills=sanitized_skills,
                target_role_key=profession_key,
            )
            print(f"\nFull skill_gap() result:")
            print(json.dumps(gap_result, indent=2, default=str))
        except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; debug script should be explicit about expected dependency/transport/shape errors.
            print(f"ERROR: {e}")
            import traceback
            traceback.print_exc()
            profession_key = None
    else:
        print("No target_role — skill_gap not called.")
        profession_key = None

    # 1f. Career graph service calls
    print("\n--- 1f. Career graph service calls ---")
    try:
        from core.ontology_cache import get_ontology_cache
        from services.intelligence.career_graph_service import get_career_graph_service

        cache = get_ontology_cache()
        graph_svc = get_career_graph_service()

        # P→I
        print("\n>> get_industries(profession_key):")
        if target_role:
            _, role_meta2 = cache.normalize_term(target_role, "professions")
            p_key = role_meta2.get("key", target_role)
            print(f"   profession_key = {p_key}")
            try:
                p2i = graph_svc.get_industries(p_key, limit=10)
                print(f"   Returned {len(p2i)} industries:")
                for m in p2i:
                    print(f"     - {m.to_key}: {m.to_name} (weight={m.weight:.3f}, rank={m.rank})")
            except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; graph call debug is best-effort.
                print(f"   ERROR: {e}")
        else:
            print("   Skipped (no target_role)")

        # E→I
        print("\n>> get_industries_from_education(education_key):")
        education = profile_data.get("resume_education")
        education_key = None
        if education and isinstance(education, list) and len(education) > 0:
            first = education[0]
            if isinstance(first, dict):
                field = first.get("field") or first.get("degree") or first.get("major")
                if field:
                    _, edu_meta = cache.normalize_term(str(field), "education")
                    education_key = edu_meta.get("key", str(field))
        print(f"   education_key = {education_key}")
        if education_key:
            try:
                e2i = graph_svc.get_industries_from_education(education_key, limit=10)
                print(f"   Returned {len(e2i)} industries:")
                for item in e2i:
                    print(f"     - {item.get('industry_key')}: {item.get('industry_name')} "
                          f"(relevance={item.get('relevance')}, why={item.get('why', 'N/A')})")
            except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; graph call debug is best-effort.
                print(f"   ERROR: {e}")
        else:
            print("   Skipped (no education_key)")

        # E→P→I
        print("\n>> get_education_career_path(education_key):")
        if education_key:
            try:
                epi = graph_svc.get_education_career_path(education_key)
                print(json.dumps(epi, indent=2, default=str))
            except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; graph call debug is best-effort.
                print(f"   ERROR: {e}")
        else:
            print("   Skipped (no education_key)")

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; debug script should be explicit about expected dependency/shape errors.
        print(f"ERROR in graph calls: {e}")
        import traceback
        traceback.print_exc()

    # ─── SECTION 2: LLM interaction ─────────────────────────────────────

    print("\n\n" + "=" * 80)
    print("SECTION 2: LLM INTERACTION (GEMINI PROMPT & RESPONSE)")
    print("=" * 80)

    from services.user.portfolio_service import PortfolioGeneratorService
    svc_instance = PortfolioGeneratorService()

    profile_summary = svc_instance._create_profile_summary(profile_data)
    print("\n--- 2a. _create_profile_summary() output ---")
    print(profile_summary)

    prompt = (
        f"Write a 2-3 sentence professional pitch for this person. "
        f"Be specific, no fluff. Do not use first person.\n\n"
        f"Profile:\n{profile_summary}\n\nPitch:"
    )
    print("\n--- 2b. Exact prompt sent to LLM ---")
    print(prompt)

    print("\n--- 2c. Raw LLM response ---")
    try:
        from core.llm import llm
        response = await llm.ainvoke(prompt)
        raw_content = response.content
        print(f"Raw content ({len(raw_content)} chars):")
        print(raw_content)
        print(f"\nStripped content:")
        print(raw_content.strip())
    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; LLM call debug should be explicit about expected transport/runtime failures.
        print(f"ERROR: {e}")

    # ─── SECTION 3: Interview profile behavior ──────────────────────────

    print("\n\n" + "=" * 80)
    print("SECTION 3: SOFT-SKILL / INTERVIEW PROFILE BEHAVIOR")
    print("=" * 80)

    print("\n--- 3a. Assessment data ---")
    if assessment:
        dims = [
            "communication_clarity", "technical_depth", "domain_expertise",
            "problem_solving_rigor", "ownership_accountability",
            "experience_consistency", "impact_evidence", "overall_credibility",
        ]
        for dim in dims:
            val = assessment.get(dim)
            print(f"  {dim}: {val}")
    else:
        print("  No assessment row found for this user_id.")

    print("\n--- 3b. _build_interview_profile() output ---")
    if assessment:
        ip = _build_interview_profile(assessment)
        if ip:
            print("Strengths:")
            for s in ip.strengths:
                print(f"  - {s.dimension}: {s.score} → {s.label}: {s.description}")
            if ip.growth_edge:
                print(f"Growth edge:")
                print(f"  - {ip.growth_edge.dimension}: {ip.growth_edge.score} → {ip.growth_edge.label}")
                print(f"    Diagnosis: {ip.growth_edge.diagnosis}")
                print(f"    Tip: {ip.growth_edge.tip}")
            else:
                print("Growth edge: None (all scores > 0.6)")
        else:
            print("Returns None — reason: < 2 valid scores >= 0.7 or < 2 valid dimensions total")
    else:
        print("No assessment → interview_profile = null")

    print("\n--- 3c. Frontend behavior when interview_profile is null ---")
    print("When interview_profile is null, the frontend shows:")
    print('  <AcademicCapIcon /> + "Complete a voice conversation with Akira to get your interview profile"')
    print("No soft-skill hints are shown. Only the Akira CTA.")

    # ─── SECTION 4: Full persona summary output ─────────────────────────

    print("\n\n" + "=" * 80)
    print("SECTION 4: FULL PERSONA SUMMARY RESPONSE")
    print("=" * 80)

    print("\n--- 4a. generate_persona_summary() result ---")
    try:
        t0 = time.time()
        result = await svc_instance.generate_persona_summary(
            profile_data=profile_data,
            user_id=USER_ID,
        )
        elapsed = time.time() - t0
        result_dict = result.dict()
        print(json.dumps(result_dict, indent=2, default=str))
        print(f"\nGeneration time: {elapsed:.2f}s")
        print(f"LLM calls: {result.metadata.llm_calls}")
        print(f"has_assessment: {result.metadata.has_assessment}")
    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; persona generation debug should be explicit about expected dependency/transport issues.
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()

    # ─── SECTION 5: Cross-industry analysis ─────────────────────────────

    print("\n\n" + "=" * 80)
    print("SECTION 5: CROSS-INDUSTRY FIT ANALYSIS")
    print("=" * 80)

    cross_industry_keywords = [
        "oil", "gas", "chemical", "bio", "pharma", "energy",
        "mining", "agriculture", "aerospace", "defense", "maritime",
    ]

    print("\nChecking if cross-industry domains are present in raw graph results:")
    # Re-check from P→I results
    if target_role:
        try:
            p2i = graph_svc.get_industries(p_key, limit=20)
            for m in p2i:
                name_lower = m.to_name.lower()
                for kw in cross_industry_keywords:
                    if kw in name_lower:
                        print(f"  FOUND in P→I: {m.to_name} (key={m.to_key}, weight={m.weight:.3f}, rank={m.rank})")
            if not any(
                any(kw in m.to_name.lower() for kw in cross_industry_keywords)
                for m in p2i
            ):
                print("  No cross-industry domains found in P→I results.")
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; debug inspection is best-effort.
            print(f"  P→I error: {e}")

    if education_key:
        try:
            e2i = graph_svc.get_industries_from_education(education_key, limit=20)
            for item in e2i:
                name_lower = item.get("industry_name", "").lower()
                for kw in cross_industry_keywords:
                    if kw in name_lower:
                        print(f"  FOUND in E→I: {item.get('industry_name')} (key={item.get('industry_key')})")
            if not any(
                any(kw in item.get("industry_name", "").lower() for kw in cross_industry_keywords)
                for item in e2i
            ):
                print("  No cross-industry domains found in E→I results.")
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; debug inspection is best-effort.
            print(f"  E→I error: {e}")

    print("\nFiltering logic in _build_transferable_industries():")
    print("  - P→I: top 3 by weight (limit=3)")
    print("  - E→I: top 3 by relevance (limit=3)")
    print("  - E→P→I: top 2 professions × top 2 industries each")
    print("  - Deduplication: seen_keys set prevents same industry appearing in both primary and also_fits")
    print("  - No explicit category exclusion — if an industry appears in graph, it will be included")

    print("\n" + "=" * 80)
    print("END OF DEBUG REPORT")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
