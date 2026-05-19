"""
Search Pipeline Diagnostic — end-to-end trace through L1→L2→L3.

Picks real user profiles from Supabase, runs the full pipeline,
and reports what each stage returns/filters so you can verify
the search changes actually affect results.

Usage:
    source venv/bin/activate
    cd backend
    python tests/search_pipeline_diagnostic.py
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

# Project root on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"))

from supabase import create_client


# ── Helpers ──────────────────────────────────────────────────────────

def _sb():
    return create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


def _trunc(val, maxlen=80):
    s = repr(val)
    return s[:maxlen] + "..." if len(s) > maxlen else s


def _print_section(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")


def _print_subsection(title):
    print(f"\n  --- {title} ---")


# ── Data Quality Summary ─────────────────────────────────────────────

def data_quality_report(sb):
    _print_section("DATA QUALITY REPORT")

    # Companies
    r = sb.table("companies").select("id", count="exact").limit(0).execute()
    total_companies = r.count
    r2 = sb.table("companies").select(
        "industry,location,location_data,specialties,has_active_jobs"
    ).limit(1000).execute()
    sample = r2.data
    n = len(sample)
    print(f"\n  Companies: {total_companies} total (sampled {n})")
    for f in ["industry", "location", "location_data", "specialties"]:
        if f == "location_data":
            filled = sum(1 for c in sample if c.get(f) and isinstance(c[f], list) and len(c[f]) > 0)
        else:
            filled = sum(1 for c in sample if c.get(f) not in (None, "", []))
        print(f"    {f:20s}: {filled}/{n} ({filled*100//n}%)")
    active = sum(1 for c in sample if c.get("has_active_jobs") is True)
    print(f"    {'has_active_jobs':20s}: {active}/{n} ({active*100//n}%)")

    # Jobs (open only, small sample)
    r3 = sb.table("jobs").select(
        "seniority,location,location_data,salary_min,salary_max,"
        "extracted_skills,language,categories,onet_code"
    ).eq("status", "open").limit(500).execute()
    jobs = r3.data
    nj = len(jobs)
    print(f"\n  Open jobs: sampled {nj}")
    for f in ["seniority", "location", "salary_min", "extracted_skills", "language", "categories", "onet_code"]:
        if f in ("extracted_skills", "categories"):
            filled = sum(1 for j in jobs if j.get(f) and isinstance(j[f], list) and len(j[f]) > 0)
        elif f == "location_data":
            filled = sum(1 for j in jobs if j.get(f) and isinstance(j[f], list) and len(j[f]) > 0)
        else:
            filled = sum(1 for j in jobs if j.get(f) not in (None, ""))
        print(f"    {f:20s}: {filled}/{nj} ({filled*100//nj}%)")

    # User profiles
    r4 = sb.table("user_profiles").select(
        "target_role,target_industry,target_location,resume_skills,"
        "visa_sponsorship_required,experience_level"
    ).execute()
    profiles = r4.data
    np = len(profiles)
    print(f"\n  User profiles: {np} total")
    for f in ["target_role", "target_industry", "target_location", "resume_skills", "visa_sponsorship_required", "experience_level"]:
        filled = sum(1 for p in profiles if p.get(f) not in (None, "", []))
        print(f"    {f:25s}: {filled}/{np} ({filled*100//np if np else 0}%)")


# ── Pick Test Profiles ───────────────────────────────────────────────

def pick_test_profiles(sb, count=3):
    """Pick the most complete profiles for testing."""
    r = sb.table("user_profiles").select("*").not_.is_("target_role", "null").execute()
    profiles = r.data

    # Score by completeness
    key_fields = [
        "target_role", "target_industry", "target_location", "resume_skills",
        "visa_sponsorship_required", "remote_preference", "target_company_type",
        "career_priority", "deal_breakers", "target_salary", "min_salary_fulltime",
        "working_language_pref"
    ]
    scored = []
    for p in profiles:
        score = sum(1 for f in key_fields if p.get(f) not in (None, "", []))
        scored.append((score, p))
    scored.sort(key=lambda x: -x[0])

    selected = scored[:count]
    _print_section(f"SELECTED {len(selected)} TEST PROFILES")
    for i, (score, p) in enumerate(selected):
        print(f"\n  Profile {i+1} ({score}/{len(key_fields)} fields):")
        print(f"    user_id:          {p['user_id']}")
        for f in key_fields:
            val = p.get(f)
            if val not in (None, "", []):
                print(f"    {f:25s}: {_trunc(val)}")
    return [p for _, p in selected]


# ── Pipeline Trace ───────────────────────────────────────────────────

async def trace_pipeline(profile: Dict[str, Any], mode: str = "browse"):
    """Run the full L1→L2→L3 pipeline and report what each stage does."""
    user_id = profile["user_id"]
    _print_section(f"PIPELINE TRACE: {profile.get('target_role', '?')} | {profile.get('target_industry', '?')} | mode={mode}")

    # Build raw_fields as browse_service would
    from services.user.browse_service import _build_browse_explicitness

    # For diagnostic: simulate no UI filters, everything from profile
    ui_filters = {}
    raw_fields, explicit_fields = _build_browse_explicitness(ui_filters, profile)

    print(f"\n  raw_fields keys: {sorted(raw_fields.keys())}")
    for k, v in raw_fields.items():
        print(f"    {k:25s}: {_trunc(v)}")
    print(f"  explicit_fields (MUST): {explicit_fields or '{none}'}")

    # ── L1: Normalize ──
    _print_subsection("L1: NORMALIZER")
    from services.search.normalizer import normalize
    ctx = await normalize(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
        mode=mode,
        user_profile=profile,
    )

    # Report what normalizer produced
    key_ctx_fields = [
        ("industry", ctx.industry),
        ("location", ctx.location),
        ("role", ctx.role),
        ("skills", ctx.skills),
        ("visa_sponsorship", ctx.visa_sponsorship),
        ("career_level", ctx.career_level),
        ("working_language", ctx.working_language),
        ("work_env_type", ctx.work_env_type),
        ("min_salary", ctx.min_salary),
        ("target_salary", ctx.target_salary),
        ("company_type", ctx.company_type),
        ("career_priority", ctx.career_priority),
        ("deal_breakers", ctx.deal_breakers),
    ]
    for name, field in key_ctx_fields:
        if field and field.is_set:
            print(f"    {name:22s}: {_trunc(field.value, 60):62s} [source={field.source.name}]")
        else:
            print(f"    {name:22s}: (empty)")

    print(f"    normalized_keys:       {ctx.normalized_keys}")
    print(f"    profile_fallback:      {ctx.profile_fallback_fields}")
    print(f"    cached_lmr_industries: {ctx.cached_lmr_industries}")
    print(f"    labor_market_research: {'present' if ctx.labor_market_research else 'empty'}")

    # ── L2: Retrieve ──
    _print_subsection("L2: RETRIEVER")
    from services.search.retriever import retrieve

    retrieved = await retrieve(ctx, limit=50)
    print(f"    Retrieved: {len(retrieved)} companies")

    if retrieved:
        # Show top 10 with key fields
        print(f"\n    Top 10 retrieved companies:")
        for i, c in enumerate(retrieved[:10]):
            name = c.get("name") or c.get("company_name_full") or "?"
            industry = c.get("industry") or "?"
            location = c.get("location") or "?"
            active = c.get("has_active_jobs")
            print(f"      {i+1:2d}. {name[:30]:30s} | {industry[:25]:25s} | {location[:25]:25s} | jobs={active}")

        # Stats
        with_jobs = sum(1 for c in retrieved if c.get("has_active_jobs") is True)
        industries = set(c.get("industry", "?") for c in retrieved)
        print(f"\n    Stats: {with_jobs}/{len(retrieved)} have active jobs, {len(industries)} unique industries")

    # ── L3: Rank + Tier ──
    _print_subsection("L3: RANKER (scoring)")
    from services.search.ranker import compute_unified_score

    if retrieved:
        # Build user_profile dict as ranker expects
        from services.search.ranker import _build_user_profile
        user_prof = _build_user_profile(ctx)

        print(f"    User profile for scoring:")
        for k in ["target_role", "target_industry", "target_location", "resume_skills", "target_salary", "cached_lmr_industries"]:
            val = user_prof.get(k)
            if val not in (None, "", []):
                print(f"      {k:25s}: {_trunc(val, 60)}")

        # Score each company (simplified — need best_job which requires DB)
        # Instead, show what signals would fire
        print(f"\n    Signal coverage for retrieved companies:")
        industry_scores = []
        location_scores = []
        for c in retrieved[:20]:
            from services.search.ranker import _sig_industry_alignment, _sig_location_proximity
            ia_score, ia_neutral = _sig_industry_alignment(c, user_prof)
            lp_score, lp_neutral = _sig_location_proximity(c, user_prof)
            industry_scores.append((ia_score, ia_neutral))
            location_scores.append((lp_score, lp_neutral))

        ia_firing = sum(1 for _, n in industry_scores if not n)
        lp_firing = sum(1 for _, n in location_scores if not n)
        ia_avg = sum(s for s, _ in industry_scores) / len(industry_scores) if industry_scores else 0
        lp_avg = sum(s for s, _ in location_scores) / len(location_scores) if location_scores else 0

        print(f"      industry_alignment: {ia_firing}/{len(industry_scores)} fire (avg={ia_avg:.2f})")
        print(f"      location_proximity: {lp_firing}/{len(location_scores)} fire (avg={lp_avg:.2f})")

        # Show per-company detail for top 5
        print(f"\n    Per-company scores (top 5):")
        for i, c in enumerate(retrieved[:5]):
            name = (c.get("name") or "?")[:25]
            ia_s, ia_n = industry_scores[i]
            lp_s, lp_n = location_scores[i]
            c_ind = (c.get("industry") or "?")[:25]
            c_loc = (c.get("location") or "?")[:25]
            print(f"      {name:25s} | ind={ia_s:.1f}{'(N)' if ia_n else '':4s} [{c_ind}]")
            print(f"      {'':25s} | loc={lp_s:.1f}{'(N)' if lp_n else '':4s} [{c_loc}]")

    # ── Full pipeline via core_search_service ──
    _print_subsection("FULL PIPELINE (core_search_service)")
    from services.search.core_search_service import execute_core_search_with_retry

    result = await execute_core_search_with_retry(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
        mode=mode,
        user_profile=profile,
        limit=10,
        thread_id=f"diag_{user_id[:8]}",
    )

    print(f"    Success: {result.success}")
    print(f"    Companies returned: {len(result.companies)}")
    print(f"    Apply now: {result.apply_now_distribution}")
    print(f"    Profile fallback used: {result.profile_fallback_used}")
    print(f"    Profile fallback fields: {result.profile_fallback_fields}")

    if result.companies:
        print(f"\n    Final ranked companies:")
        for i, c in enumerate(result.companies):
            name = (c.get("name") or c.get("company_name_full") or "?")[:30]
            tier = c.get("tier", "?")
            score = c.get("composite_score") or c.get("match_score") or "?"
            has_jobs = c.get("has_matching_jobs") or c.get("has_open_jobs")
            industry = (c.get("industry") or "?")[:25]
            print(f"      {i+1:2d}. [{tier}] {name:30s} | score={score} | jobs={has_jobs} | {industry}")

    return result


# ── Comparison: what retriever misses ────────────────────────────────

async def check_retriever_misses(sb, profile: Dict[str, Any]):
    """Check if there are obviously relevant companies the retriever misses."""
    target_industry = profile.get("target_industry")
    target_role = profile.get("target_role")
    target_location = profile.get("target_location")

    if not target_industry:
        return

    _print_subsection("RETRIEVER MISS CHECK")
    print(f"    Looking for companies matching: industry={target_industry}, location={target_location}")

    # Direct SQL: companies with matching industry AND active jobs
    query = sb.table("companies").select(
        "id,name,industry,location,has_active_jobs"
    ).eq("has_active_jobs", True)

    # ILIKE for industry
    query = query.ilike("industry", f"%{target_industry.split(',')[0].strip()[:20]}%")
    r = query.limit(20).execute()

    direct_matches = r.data
    print(f"    Direct industry ILIKE matches (with active jobs): {len(direct_matches)}")
    for c in direct_matches[:10]:
        print(f"      {c['name'][:30]:30s} | {(c['industry'] or '?')[:30]:30s} | {(c['location'] or '?')[:25]}")


# ── Main ─────────────────────────────────────────────────────────────

async def main():
    sb = _sb()

    # 1. Data quality overview
    data_quality_report(sb)

    # 2. Pick test profiles
    profiles = pick_test_profiles(sb, count=3)

    if not profiles:
        print("\nNo profiles with target_role found. Cannot run pipeline trace.")
        return

    # 3. Trace pipeline for each profile
    for profile in profiles:
        try:
            await trace_pipeline(profile, mode="browse")
            await check_retriever_misses(sb, profile)
        except Exception as e:
            print(f"\n  ERROR tracing pipeline for {profile.get('target_role')}: {e}")
            import traceback
            traceback.print_exc()

    _print_section("DIAGNOSTIC COMPLETE")


if __name__ == "__main__":
    # Suppress noisy logs from supabase/httpx, keep our pipeline logs
    logging.basicConfig(level=logging.WARNING, format="%(name)s: %(message)s")
    # Enable INFO for our search modules only
    for mod in ["services.search.normalizer", "services.search.retriever", "services.search.ranker",
                 "services.search.core_search_service", "services.tiering"]:
        logging.getLogger(mod).setLevel(logging.INFO)

    asyncio.run(main())
