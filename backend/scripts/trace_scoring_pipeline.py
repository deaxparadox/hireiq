#!/usr/bin/env python3
"""
End-to-end scoring pipeline validation script.

Traces real data through: Supabase -> Ontology -> Graph Ranking -> Composite Scoring -> Final Output.
No mocks — uses live Supabase data and real ontology files.

Usage:
    cd backend && source venv/bin/activate
    python scripts/trace_scoring_pipeline.py
    python scripts/trace_scoring_pipeline.py --user-id <uuid>
"""

import argparse
import asyncio
import importlib.util
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Ensure backend/ is on sys.path
_backend_dir = str(Path(__file__).resolve().parent.parent)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

# Load .env before anything else touches settings
from dotenv import load_dotenv
load_dotenv(os.path.join(_backend_dir, ".env"))

# Suppress noisy logs from embeddings/ontology — we only care about our own output
logging.basicConfig(level=logging.CRITICAL, format="%(levelname)s %(name)s: %(message)s")

DEFAULT_USER_ID = "3cb40cf2-6baf-4f18-b905-83ea04fc47ee"

SCORING_FIELDS = [
    "target_role", "target_industry", "target_location", "remote_preference",
    "min_salary_fulltime", "target_company_type", "resume_skills",
    "deal_breakers", "working_language_pref",
]


def _ensure_namespace(dotted: str):
    """Register a namespace package in sys.modules so sub-imports skip __init__.py."""
    import types
    parts = dotted.split(".")
    for i in range(len(parts)):
        key = ".".join(parts[: i + 1])
        if key not in sys.modules:
            pkg = types.ModuleType(key)
            pkg.__path__ = [os.path.join(_backend_dir, *parts[: i + 1])]
            sys.modules[key] = pkg


def _load_module(name: str, filepath: str, register_as: str = ""):
    """Import a module directly from file, bypassing __init__.py chains."""
    abs_path = os.path.join(_backend_dir, filepath)
    fqn = register_as or name
    spec = importlib.util.spec_from_file_location(fqn, abs_path)
    mod = importlib.util.module_from_spec(spec)
    if register_as:
        sys.modules[register_as] = mod
    spec.loader.exec_module(mod)
    return mod


# Pre-register namespace packages so internal `from X.Y import Z` calls
# skip heavy __init__.py files that pull in LLM / LangGraph dependencies.
_ensure_namespace("services.intelligence")
_ensure_namespace("services.search")
_ensure_namespace("services.tiering")
_ensure_namespace("graph.components.search.strategies")

# Pre-load modules needed by graph_ranking and composite_scoring internally
_load_module(
    "career_graph_service",
    "services/intelligence/career_graph_service.py",
    register_as="services.intelligence.career_graph_service",
)
_load_module(
    "job_matching_service",
    "services/search/job_matching_service.py",
    register_as="services.search.job_matching_service",
)


def _get_supabase_client():
    """Create a plain Supabase client (avoids ClientOptions version issues)."""
    from supabase import create_client
    from config.settings import settings
    if not settings.supabase_url or not settings.backend_database_key:
        return None
    return create_client(settings.supabase_url, settings.backend_database_key)


def banner(stage: int, title: str):
    print(f"\n{'='*70}")
    print(f"  STAGE {stage}: {title}")
    print(f"{'='*70}")


# ── Stage 1: Profile Inspection ─────────────────────────────────────

def stage_1_profile(client, user_id: str) -> Tuple[Optional[Dict], Optional[Dict]]:
    banner(1, "PROFILE INSPECTION")

    result = client.table("user_profiles").select("*").eq("user_id", user_id).execute()
    profile = result.data[0] if result.data else None
    if not profile:
        print(f"  FATAL: No profile found for user {user_id}")
        return None, None

    print(f"  User: {profile.get('resume_full_name', '(no name)')}")
    print(f"  Email: {profile.get('resume_email', '(none)')}")
    print()

    print("  Scoring-relevant fields:")
    populated, missing = [], []
    for f in SCORING_FIELDS:
        val = profile.get(f)
        if val is not None and val != "" and val != []:
            populated.append(f)
            display = str(val)[:60] + "..." if len(str(val)) > 60 else str(val)
            print(f"    [OK] {f:30s} = {display}")
        else:
            missing.append(f)
            print(f"    [--] {f:30s} = (empty)")

    print(f"\n  Populated: {len(populated)}/{len(SCORING_FIELDS)}  |  Missing: {len(missing)}")

    assess_result = (
        client.table("user_assessments")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )
    assessments = assess_result.data[0] if assess_result.data else None

    if assessments:
        print("\n  Assessment scores:")
        dims = [
            "technical_depth", "communication_clarity", "leadership_potential",
            "adaptability", "domain_expertise", "problem_solving",
            "collaboration", "overall_credibility",
        ]
        for d in dims:
            v = assessments.get(d)
            bar = "#" * int(float(v) * 20) if v is not None else "?"
            print(f"    {d:30s} = {v or 'NULL':>5}  |{bar}")
    else:
        print("\n  No assessment data found.")

    return profile, assessments


# ── Stage 2: Database Census ─────────────────────────────────────────

def stage_2_census(client):
    banner(2, "DATABASE CENSUS")

    total = client.table("companies").select("id", count="exact").execute()
    total_count = total.count if total.count is not None else len(total.data or [])
    print(f"  Total companies: {total_count}")

    jobs_q = client.table("jobs").select("company_id", count="exact").eq("status", "open").execute()
    jobs_count = jobs_q.count if jobs_q.count is not None else len(jobs_q.data or [])
    print(f"  Open jobs: {jobs_count}")

    unique_ids = {r["company_id"] for r in (jobs_q.data or []) if r.get("company_id")}
    print(f"  Companies with open jobs: {len(unique_ids)}")

    ind_q = client.table("companies").select("industry").not_.is_("industry", "null").limit(5000).execute()
    ind_counts: Dict[str, int] = {}
    for r in (ind_q.data or []):
        i = (r.get("industry") or "").strip()
        if i:
            ind_counts[i] = ind_counts.get(i, 0) + 1
    top_ind = sorted(ind_counts.items(), key=lambda x: -x[1])[:10]
    print("\n  Top 10 industries:")
    for name, cnt in top_ind:
        print(f"    {cnt:>4d}  {name}")

    loc_q = client.table("companies").select("location").not_.is_("location", "null").limit(5000).execute()
    loc_counts: Dict[str, int] = {}
    for r in (loc_q.data or []):
        loc = (r.get("location") or "").strip()
        if loc:
            loc_counts[loc] = loc_counts.get(loc, 0) + 1
    top_loc = sorted(loc_counts.items(), key=lambda x: -x[1])[:10]
    print("\n  Top 10 locations:")
    for name, cnt in top_loc:
        print(f"    {cnt:>4d}  {name}")


# ── Stage 3: Ontology Resolution ────────────────────────────────────

def stage_3_ontology(profile: Dict) -> Tuple[Optional[str], Optional[str]]:
    banner(3, "ONTOLOGY RESOLUTION")
    from core.ontology_cache import get_ontology_cache

    cache = get_ontology_cache()
    profession_key = None
    industry_key = None

    target_role = profile.get("target_role")
    if target_role:
        canonical, meta = cache.normalize_term(target_role, "profession")
        profession_key = meta.get("key")
        print(f"  target_role: \"{target_role}\"")
        print(f"    -> canonical: \"{canonical}\"")
        print(f"    -> key:       {profession_key}")
        print(f"    -> method:    {meta.get('method')}  confidence: {meta.get('confidence')}")
    else:
        print("  target_role: (empty) -- skipping profession resolution")

    target_industry = profile.get("target_industry")
    if target_industry:
        canonical, meta = cache.normalize_term(target_industry, "industry")
        industry_key = meta.get("key")
        print(f"\n  target_industry: \"{target_industry}\"")
        print(f"    -> canonical: \"{canonical}\"")
        print(f"    -> key:       {industry_key}")
        print(f"    -> method:    {meta.get('method')}  confidence: {meta.get('confidence')}")
    else:
        print("\n  target_industry: (empty) -- skipping industry resolution")

    return profession_key, industry_key


# ── Stage 4: Search Retrieval ────────────────────────────────────────

async def stage_4_search(client, profile: Dict) -> List[Dict]:
    banner(4, "SEARCH RETRIEVAL (text_search)")

    mod = _load_module("text_search", "graph/components/search/strategies/text_search.py")
    supabase_text_search = mod.supabase_text_search

    filters = {
        "target_industry": profile.get("target_industry"),
        "target_role": profile.get("target_role"),
        "target_location": profile.get("target_location"),
    }
    print(f"  Filters: {filters}")

    companies = await supabase_text_search(
        client=client, filters=filters, limit=30, offset=0, thread_id="trace-script"
    )
    print(f"  Retrieved: {len(companies)} companies")

    if not companies:
        print("  Retrying without location filter...")
        filters_no_loc = {k: v for k, v in filters.items() if k != "target_location"}
        companies = await supabase_text_search(
            client=client, filters=filters_no_loc, limit=30, offset=0, thread_id="trace-script-noloc"
        )
        print(f"  Retrieved (no location): {len(companies)} companies")

    if companies:
        print("\n  Sample (first 10):")
        print(f"    {'#':>3s}  {'Name':40s}  {'Industry':30s}  {'Location'}")
        for i, c in enumerate(companies[:10]):
            name = (c.get("name") or "?")[:40]
            ind = (c.get("industry") or "-")[:30]
            loc = (c.get("location") or "-")[:30]
            print(f"    {i+1:>3d}  {name:40s}  {ind:30s}  {loc}")

    return companies


# ── Stage 5: Graph Ranking ───────────────────────────────────────────

def stage_5_graph_ranking(companies: List[Dict], profession_key: Optional[str]) -> List[Dict]:
    banner(5, "GRAPH RANKING")

    mod = _load_module("graph_ranking", "services/intelligence/graph_ranking.py")
    apply_graph_ranking = mod.apply_graph_ranking

    if not profession_key:
        print("  Skipped: no profession_key from Stage 3")
        return companies

    result = apply_graph_ranking(
        companies=companies, profession_key=profession_key, thread_id="trace-script"
    )
    print(f"  Applied: {result.applied}  |  Matched: {result.matched_count}/{len(companies)}")
    print(f"  Reason: {result.reason}")

    scored = [c for c in result.companies if c.get("graph_score", 0) > 0]
    if scored:
        scores = [c["graph_score"] for c in scored]
        print(f"\n  Score stats (non-zero only, n={len(scored)}):")
        print(f"    min={min(scores):.3f}  max={max(scores):.3f}  avg={sum(scores)/len(scores):.3f}")

        print(f"\n  Top 5 by graph_score:")
        top5 = sorted(scored, key=lambda c: -c["graph_score"])[:5]
        for c in top5:
            name = (c.get("name") or "?")[:40]
            print(f"    {c['graph_score']:.3f}  {name:40s}  {c.get('graph_why', '')[:50]}")

    # Histogram
    buckets = [0]*5
    for c in result.companies:
        s = c.get("graph_score", 0)
        idx = min(int(s * 5), 4) if s > 0 else 0
        buckets[idx] += 1
    print(f"\n  Score histogram:")
    labels = ["0.0", "0.0-0.2", "0.2-0.4", "0.4-0.6", "0.6-1.0"]
    for label, cnt in zip(labels, buckets):
        bar = "#" * min(cnt, 50)
        print(f"    {label:>7s}  {cnt:>4d}  {bar}")

    return result.companies


# ── Stage 6: Composite Scoring ───────────────────────────────────────

def _enrich_companies_with_jobs(client, companies: List[Dict]) -> List[Dict]:
    """Attach jobs_by_class to companies so composite scoring has job signal."""
    company_ids = [c.get("id") or c.get("company_id") for c in companies if c.get("id") or c.get("company_id")]
    if not company_ids:
        return companies

    # Fetch open jobs for these companies
    jobs_result = client.table("jobs").select("*").eq("status", "open").in_("company_id", company_ids).execute()
    jobs = jobs_result.data or []

    # Group by company_id — put all in class A (no tiering logic here, just making them available)
    jobs_by_company: Dict[str, List[Dict]] = {}
    for j in jobs:
        cid = j.get("company_id")
        if cid:
            jobs_by_company.setdefault(cid, []).append(j)

    enriched = []
    for c in companies:
        c = dict(c)  # shallow copy
        cid = c.get("id") or c.get("company_id")
        cjobs = jobs_by_company.get(cid, [])
        if cjobs:
            c["jobs_by_class"] = {"A": cjobs, "B": []}
        enriched.append(c)

    with_jobs = sum(1 for c in enriched if c.get("jobs_by_class"))
    print(f"  Enriched {with_jobs}/{len(enriched)} companies with job data")
    return enriched


def stage_6_composite(
    client,
    companies: List[Dict],
    profile: Dict,
    assessments: Optional[Dict],
    profession_key: Optional[str],
) -> List[Tuple[Dict, int, Dict]]:
    banner(6, "COMPOSITE SCORING")

    # Enrich companies with their jobs so composite scoring has signal
    companies = _enrich_companies_with_jobs(client, companies)

    mod = _load_module("composite", "services/tiering/apply_now_composite_scoring.py")
    compute_apply_now_composite_score = mod.compute_apply_now_composite_score

    search_context = {
        "target_role": profile.get("target_role"),
        "target_industry": profile.get("target_industry"),
        "location": profile.get("target_location"),
        "skills": profile.get("resume_skills") or [],
    }

    results: List[Tuple[Dict, int, Dict]] = []
    scores: List[int] = []
    null_counts: List[int] = []

    for company in companies:
        score, breakdown = compute_apply_now_composite_score(
            company=company,
            search_context=search_context,
            user_profile=profile,
            market_view=None,
            profession_key=profession_key,
            assessment_data=assessments,
        )
        results.append((company, score, breakdown))
        scores.append(score)
        null_counts.append(breakdown.get("null_components", 0))

    if not results:
        print("  No companies to score.")
        return []

    print(f"  Scored: {len(results)} companies")
    print(f"\n  Score distribution:")
    print(f"    min={min(scores):>3d}  max={max(scores):>3d}  avg={sum(scores)/len(scores):.1f}")
    nonzero = [s for s in scores if s > 0]
    print(f"    non-zero: {len(nonzero)}/{len(scores)}")

    # Histogram
    bins = [(0, 0), (1, 20), (21, 40), (41, 60), (61, 80), (81, 100)]
    bin_labels = ["   0", " 1-20", "21-40", "41-60", "61-80", "81-100"]
    for (lo, hi), label in zip(bins, bin_labels):
        cnt = sum(1 for s in scores if lo <= s <= hi)
        bar = "#" * min(cnt, 50)
        print(f"    {label:>6s}  {cnt:>4d}  {bar}")

    # Null component distribution
    print(f"\n  Null component counts:")
    for n in range(9):
        cnt = sum(1 for nc in null_counts if nc == n)
        if cnt:
            bar = "#" * min(cnt, 50)
            print(f"    {n} nulls  {cnt:>4d}  {bar}")

    # Top 10 with full breakdown
    top10 = sorted(results, key=lambda x: -x[1])[:10]
    print(f"\n  Top 10 companies (full breakdown):")
    component_names = [
        "market_opportunity", "role_match", "location_match", "category_alignment",
        "freshness", "company_fit", "logistics_match", "industry_depth",
    ]
    header = f"  {'Score':>5s}  {'Nulls':>5s}  {'Name':30s}  " + "  ".join(f"{n[:6]:>6s}" for n in component_names)
    print(header)
    print("  " + "-" * len(header))
    for company, score, bd in top10:
        name = (company.get("name") or "?")[:30]
        nulls = bd.get("null_components", "?")
        vals = "  ".join(f"{bd.get(n, 0):>6.2f}" for n in component_names)
        print(f"  {score:>5d}  {nulls:>5}  {name:30s}  {vals}")

    return results


# ── Stage 7: Sanity Checks ──────────────────────────────────────────

def stage_7_sanity(
    results: List[Tuple[Dict, int, Dict]],
    profile: Dict,
):
    banner(7, "SANITY CHECKS")

    passed = 0
    failed = 0

    def check(name: str, condition: bool, detail: str = ""):
        nonlocal passed, failed
        if condition:
            passed += 1
            print(f"  [PASS] {name}")
        else:
            failed += 1
            print(f"  [FAIL] {name}  {detail}")

    # Check 1: At least some results
    check("Got search results", len(results) > 0, f"got {len(results)}")

    # Check 2: Non-zero scores exist
    nonzero = [(c, s, b) for c, s, b in results if s > 0]
    check("Non-zero scores exist", len(nonzero) > 0, f"{len(nonzero)}/{len(results)} non-zero")

    # Check 3: Companies with jobs should score > 0 (Bug #1 fix validation)
    with_jobs = [(c, s, b) for c, s, b in results if c.get("jobs_by_class")]
    with_jobs_nonzero = [(c, s, b) for c, s, b in with_jobs if s > 0]
    if with_jobs:
        check(
            "Companies with jobs have non-zero scores (Bug #1)",
            len(with_jobs_nonzero) == len(with_jobs),
            f"{len(with_jobs_nonzero)}/{len(with_jobs)} have score > 0"
        )
    else:
        check("Companies with jobs have non-zero scores (Bug #1)", True, "(no companies have jobs_by_class)")

    # Check 4: Scores within valid range
    out_of_range = [(c, s) for c, s, _ in results if s < 0 or s > 100]
    check("All scores in 0-100 range", len(out_of_range) == 0, f"{len(out_of_range)} out of range")

    # Check 5: Graph ranking resolved some companies (ontology alignment works)
    graph_matched = [c for c, s, _ in results if c.get("graph_score", 0) > 0]
    check(
        "Graph ranking resolved industries",
        len(graph_matched) > 0,
        f"{len(graph_matched)}/{len(results)} companies got graph_score > 0"
    )

    # Check 6: Location-matching companies score >= non-matching (on average)
    target_loc = (profile.get("target_location") or "").lower()
    if target_loc and len(results) > 5:
        loc_matching = [s for c, s, _ in results if target_loc in (c.get("location") or "").lower()]
        loc_non = [s for c, s, _ in results if target_loc not in (c.get("location") or "").lower()]
        if loc_matching and loc_non:
            avg_loc = sum(loc_matching) / len(loc_matching)
            avg_loc_non = sum(loc_non) / len(loc_non)
            check(
                "Location-match avg >= non-match avg",
                avg_loc >= avg_loc_non,
                f"match={avg_loc:.1f} vs non-match={avg_loc_non:.1f}"
            )
        else:
            check("Location-match avg >= non-match avg", True, "(insufficient data to compare)")
    else:
        check("Location-match avg >= non-match avg", True, "(no target_location or too few results)")

    # Check 7: No null_components >= 8 (at least some signal for every company)
    all_null = [b.get("null_components", 0) for _, _, b in results]
    full_null = sum(1 for n in all_null if n >= 8)
    check("No fully-null companies (8/8 null)", full_null == 0, f"{full_null} companies have all-null components")

    print(f"\n  SUMMARY: {passed} passed, {failed} failed out of {passed + failed} checks")
    return failed == 0


# ── Main ─────────────────────────────────────────────────────────────

async def main():
    parser = argparse.ArgumentParser(description="Trace scoring pipeline end-to-end")
    parser.add_argument("--user-id", default=DEFAULT_USER_ID, help="User UUID to trace")
    args = parser.parse_args()

    print(f"Scoring Pipeline Trace -- user: {args.user_id}")
    print(f"{'='*70}")

    client = _get_supabase_client()
    if not client:
        print("FATAL: Cannot create Supabase client. Check .env for SUPABASE_URL and key.")
        sys.exit(1)

    # Stage 1
    profile, assessments = stage_1_profile(client, args.user_id)
    if not profile:
        sys.exit(1)

    # Override location to Netherlands for this user (DB has London but user is NL-based)
    if profile.get("target_location") and "london" in str(profile["target_location"]).lower():
        print("\n  [OVERRIDE] target_location: London -> Netherlands")
        profile["target_location"] = "Netherlands"

    # Stage 2
    stage_2_census(client)

    # Stage 3
    profession_key, industry_key = stage_3_ontology(profile)

    # Stage 4
    companies = await stage_4_search(client, profile)
    if not companies:
        print("\n  WARNING: No companies retrieved. Remaining stages will have empty data.")

    # Stage 5
    ranked_companies = stage_5_graph_ranking(companies, profession_key)

    # Stage 6
    results = stage_6_composite(client, ranked_companies, profile, assessments, profession_key)

    # Stage 7
    all_passed = stage_7_sanity(results, profile)

    print(f"\n{'='*70}")
    if all_passed:
        print("  ALL CHECKS PASSED")
    else:
        print("  SOME CHECKS FAILED -- review output above")
    print(f"{'='*70}")

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    asyncio.run(main())
