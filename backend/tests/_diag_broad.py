"""
Broad diagnostic: synthetic + real profiles through L2 retriever + full pipeline.

Tests diverse Dutch-relevant sectors (teacher, lawyer, engineer, manufacturing,
photonics, healthcare, etc.) with both browse and chat modes.
Compares pipeline output against direct Supabase ILIKE queries.

Usage:
    source venv/bin/activate && cd backend
    python tests/_diag_broad.py

Last run: 2026-05-19 — 21 profiles x 2 modes (browse + chat), 0 errors, 0 MISS

BROWSE MODE RESULTS:
  Label                                         | L2  | Final | DB ind | DB+jobs | DB role | Match?
  ----------------------------------------------+-----+-------+--------+---------+---------+-------
  Teacher | Education | Netherlands             |  20 |    50 |   1191 |     417 |      27 | OK
  Nurse | Healthcare | Amsterdam                |   8 |     8 |      0 |       0 |      14 | EXTRA
  Architect | Architecture | Netherlands        |  20 |    50 |     70 |      22 |     465 | OK
  Accountant | Accounting | Netherlands         |  20 |    50 |     55 |      26 |     478 | OK
  Automotive Engineer | Automotive | Netherland |  20 |    38 |     55 |      27 |       2 | OK
  Biotech Researcher | Biotechnology | Netherla |  20 |    50 |     40 |      16 |       3 | OK
  Manufacturing Engineer | Manufacturing | Neth |  20 |    50 |   1982 |     851 |      33 | OK
  Photonics Engineer | Electronics Mfg | Neth.  |  20 |    50 |     97 |      37 |       1 | OK
  Journalist | Media/Publishing | Netherlands   |  20 |    50 |     55 |      15 |      10 | OK
  Construction Manager | Building | Netherlands |  20 |    50 |      6 |       2 |      10 | OK
  Pilot | Airlines & Aviation | Netherlands     |  19 |    19 |     49 |      19 |      19 | OK
  Marketing Manager | Advertising | Netherlands |  20 |    50 |    178 |      59 |      85 | OK
  Banking Analyst | Banking | Netherlands       |  20 |    50 |     54 |      16 |      21 | OK
  DevOps Engineer | IT | Netherlands            |  20 |    50 |    542 |     293 |     135 | OK
  Sales Director | Software | Remote            |  20 |    50 |    276 |     151 |       5 | OK
  Full Stack Dev | Finance & Insurance | NL     |  20 |    50 |      0 |       0 |      51 | EXTRA
  Corporate Lawyer | Legal | Open to various    |  20 |    50 |     56 |      15 |       2 | OK
  Product manager | Electric vehicle | NL       |  20 |    50 |      0 |       0 |     194 | EXTRA
  Wildlife Painter | Art and Creative | Flex.   |   0 |     0 |      0 |       0 |       0 | OK-0
  Java Developer | Software Dev, Airlines | -   |  20 |    50 |    276 |     151 |      49 | OK
  Director of Sales | Software Engineering | -  |  20 |    50 |      0 |       0 |       5 | EXTRA

BROWSE vs CHAT: all 21 profiles return identical counts in both modes.

AGGREGATE: 21 profiles, 0 errors, 0 MISS, 1 zero (Wildlife Painter — no art companies in DB).
4 EXTRA = pipeline finds results via ontology expansion even when naive ILIKE returns 0.

Legend:
  OK    = DB has industry data AND pipeline returns results
  OK-0  = DB has no industry data AND pipeline correctly returns 0
  EXTRA = DB naive ILIKE returns 0 but pipeline finds via ontology expansion (correct)
  MISS  = DB has industry data but pipeline returns 0 (bug — none found)
"""
import asyncio
import logging
import os
import sys
from typing import Any, Dict, List, Optional, Set

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"))

from supabase import create_client

logging.basicConfig(level=logging.WARNING)
for mod in ["services.search.retriever"]:
    logging.getLogger(mod).setLevel(logging.INFO)


def _sb():
    return create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


# ── Synthetic profiles mimicking user_profiles rows ──────────────────
# These cover Dutch-relevant sectors that real profiles don't have.
SYNTHETIC_PROFILES = [
    {
        "label": "Teacher | Education | Netherlands",
        "user_id": "synth_teacher",
        "target_role": "Teacher",
        "target_industry": "Education",
        "target_location": "Netherlands",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Nurse | Healthcare | Amsterdam",
        "user_id": "synth_nurse",
        "target_role": "Nurse",
        "target_industry": "Healthcare",
        "target_location": "Amsterdam",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Architect | Architecture | Netherlands",
        "user_id": "synth_architect",
        "target_role": "Architect",
        "target_industry": "Architecture and Planning",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "Accountant | Accounting | Netherlands",
        "user_id": "synth_accountant",
        "target_role": "Accountant",
        "target_industry": "Accounting",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "Automotive Engineer | Automotive | Netherlands",
        "user_id": "synth_automotive",
        "target_role": "Automotive Engineer",
        "target_industry": "Automotive",
        "target_location": "Netherlands",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Biotech Researcher | Biotechnology | Netherlands",
        "user_id": "synth_biotech",
        "target_role": "Research Scientist",
        "target_industry": "Biotechnology Research",
        "target_location": "Netherlands",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Manufacturing Engineer | Manufacturing | Netherlands",
        "user_id": "synth_manufacturing",
        "target_role": "Manufacturing Engineer",
        "target_industry": "Manufacturing",
        "target_location": "Netherlands",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Photonics Engineer | Electronics Manufacturing | Netherlands",
        "user_id": "synth_photonics",
        "target_role": "Photonics Engineer",
        "target_industry": "Appliances, Electrical, and Electronics Manufacturing",
        "target_location": "Netherlands",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Journalist | Media/Publishing | Netherlands",
        "user_id": "synth_journalist",
        "target_role": "Journalist",
        "target_industry": "Book and Periodical Publishing",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "Construction Manager | Building | Netherlands",
        "user_id": "synth_construction",
        "target_role": "Construction Manager",
        "target_industry": "Building Construction",
        "target_location": "Netherlands",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Pilot | Airlines & Aviation | Netherlands",
        "user_id": "synth_pilot",
        "target_role": "Pilot",
        "target_industry": "Airlines and Aviation",
        "target_location": "Netherlands",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "Marketing Manager | Advertising | Netherlands",
        "user_id": "synth_marketing",
        "target_role": "Marketing Manager",
        "target_industry": "Advertising Services",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "Banking Analyst | Banking | Netherlands",
        "user_id": "synth_banking",
        "target_role": "Financial Analyst",
        "target_industry": "Banking",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "DevOps Engineer | IT | Netherlands",
        "user_id": "synth_devops",
        "target_role": "DevOps Engineer",
        "target_industry": "IT Services and IT Consulting",
        "target_location": "Netherlands",
        "remote_preference": "remote",
        "working_language_pref": "English",
    },
    {
        "label": "Sales Director | Software | Remote",
        "user_id": "synth_sales",
        "target_role": "Director of Sales",
        "target_industry": "Software Development",
        "target_location": "Remote",
        "remote_preference": "remote",
        "working_language_pref": "English",
    },
    # ── Multi-value profiles (test separator normalization) ──────────
    {
        "label": "MV: Robotics or Finance | Netherlands",
        "user_id": "synth_mv_ind_or",
        "target_role": "Engineer",
        "target_industry": "Robotics or Finance",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "MV: Netherlands / Belgium | IT",
        "user_id": "synth_mv_loc_slash",
        "target_role": "Software Engineer",
        "target_industry": "IT Services and IT Consulting",
        "target_location": "Netherlands / Belgium",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "MV: English or Dutch | Banking | NL",
        "user_id": "synth_mv_lang_or",
        "target_role": "Financial Analyst",
        "target_industry": "Banking",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English or Dutch",
    },
    {
        "label": "MV: Startup or Scaleup | Software | NL",
        "user_id": "synth_mv_comptype",
        "target_role": "Product Manager",
        "target_industry": "Software Development",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
        "target_company_type": "Startup or Scaleup",
    },
    {
        "label": "MV: Healthcare and Education | Amsterdam",
        "user_id": "synth_mv_ind_and",
        "target_role": "Researcher",
        "target_industry": "Healthcare and Education",
        "target_location": "Amsterdam",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "MV: Amsterdam / Rotterdam / Utrecht",
        "user_id": "synth_mv_loc_multi",
        "target_role": "Marketing Manager",
        "target_industry": "Advertising Services",
        "target_location": "Amsterdam / Rotterdam / Utrecht",
        "remote_preference": "onsite",
        "working_language_pref": "English",
    },
    {
        "label": "MV: Staffing and Recruiting | NL",
        "user_id": "synth_mv_compound",
        "target_role": "Recruiter",
        "target_industry": "Staffing and Recruiting",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    {
        "label": "MV: Finance & Insurance | NL (ampersand)",
        "user_id": "synth_mv_ampersand",
        "target_role": "Accountant",
        "target_industry": "Finance & Insurance",
        "target_location": "Netherlands",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
    },
    # ── Multi-value COMBINATIONS (multiple fields multi-value at once) ──
    {
        "label": "COMBO: Banking or IT | NL / Belgium | EN or Dutch",
        "user_id": "synth_combo_1",
        "target_role": "Data Analyst or Financial Analyst",
        "target_industry": "Banking or IT Services",
        "target_location": "Netherlands / Belgium",
        "remote_preference": "hybrid",
        "working_language_pref": "English or Dutch",
        "target_company_type": "Startup or Corporate",
    },
    {
        "label": "COMBO: Manufacturing and Automotive | AMS / Rotterdam",
        "user_id": "synth_combo_2",
        "target_role": "Engineer or Project Manager",
        "target_industry": "Manufacturing and Automotive",
        "target_location": "Amsterdam / Rotterdam",
        "remote_preference": "onsite",
        "working_language_pref": "English or Dutch or German",
    },
    {
        "label": "COMBO: Healthcare or Education | NL / Germany | EN/Dutch",
        "user_id": "synth_combo_3",
        "target_role": "Researcher or Consultant",
        "target_industry": "Healthcare or Education",
        "target_location": "Netherlands / Germany",
        "remote_preference": "hybrid",
        "working_language_pref": "English / Dutch",
        "target_company_type": "Scaleup or Enterprise",
    },
    {
        "label": "COMBO: Software / Finance | AMS / Utrecht / Eindhoven",
        "user_id": "synth_combo_4",
        "target_role": "Developer or Architect",
        "target_industry": "Software Development / Finance",
        "target_location": "Amsterdam / Utrecht / Eindhoven",
        "remote_preference": "remote",
        "working_language_pref": "English",
        "target_company_type": "Startup / Scaleup",
    },
    {
        "label": "COMBO: Advertising or Media | NL / Belgium | EN or French",
        "user_id": "synth_combo_5",
        "target_role": "Marketing Manager or Content Strategist",
        "target_industry": "Advertising or Media and Publishing",
        "target_location": "Netherlands / Belgium",
        "remote_preference": "hybrid",
        "working_language_pref": "English or French",
    },
]

# Real profiles to also include (by user_id prefix)
REAL_UID_PREFIXES = [
    "10760957",  # Full Stack Dev | Finance & Insurance | Netherlands | onsite
    "bd22883a",  # Corporate Lawyer | Legal | Open to various locations or Remote
    "3cb40cf2",  # Product manager | Electric vehicle | Netherlands | remote
    "f039d539",  # Wildlife Painter | Art and Creative | Flexible
    "04c590b9",  # Java Developer | Software Development, Airlines | no loc | hybrid
    "a357e53f",  # Director of Sales | Software Engineering | no loc | hybrid
]


def _direct_supabase_check(sb, industry: str, role: str) -> Dict[str, Any]:
    """Direct ILIKE query against companies table for comparison."""
    result = {"industry_matches": 0, "industry_with_jobs": 0, "role_job_matches": 0}

    if industry and industry != "-":
        # First word/phrase of industry for ILIKE
        term = industry.split(",")[0].strip()[:30]
        r = sb.table("companies").select("id", count="exact").ilike(
            "industry", f"%{term}%"
        ).limit(0).execute()
        result["industry_matches"] = r.count or 0

        r2 = sb.table("companies").select("id", count="exact").ilike(
            "industry", f"%{term}%"
        ).eq("has_active_jobs", True).limit(0).execute()
        result["industry_with_jobs"] = r2.count or 0

    if role and role != "-":
        term = role.split(",")[0].strip()[:30]
        r3 = sb.table("jobs").select("id", count="exact").eq(
            "status", "open"
        ).ilike("title", f"%{term}%").limit(0).execute()
        result["role_job_matches"] = r3.count or 0

    return result


async def _run_profile(profile: Dict, sb, mode: str = "browse") -> Dict[str, Any]:
    """Run a single profile through L2 + full pipeline and direct DB check."""
    from services.user.browse_service import _build_browse_explicitness
    from services.search.normalizer import normalize
    from services.search.retriever import retrieve, _resolve_location
    from services.search.core_search_service import execute_core_search_with_retry

    role = profile.get("target_role", "-")
    ind = profile.get("target_industry", "-")
    loc = profile.get("target_location", "-")
    remote = profile.get("remote_preference", "-")
    label = profile.get("label", f"{role} | {ind}")

    print(f"\n{'='*80}")
    print(f"  [{mode.upper()}] {label}")
    print(f"  role={role} | industry={ind} | loc={loc} | remote={remote}")
    print(f"{'='*80}")

    # Build raw_fields
    raw_fields, explicit_fields = _build_browse_explicitness({}, profile)
    ctx = await normalize(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
        mode=mode,
        user_profile=profile,
    )

    resolved_loc = _resolve_location(ctx)
    print(f"  resolved location: {resolved_loc!r}")

    # L2 retriever
    companies = await retrieve(ctx, limit=20)
    l2_count = len(companies)
    l2_industries = set((c.get("industry") or "?")[:30] for c in companies[:20])
    print(f"  L2 retrieve: {l2_count} companies")
    if companies:
        print(f"  L2 industries: {sorted(l2_industries)[:5]}")

    # Full pipeline
    uid = profile.get("user_id", "synth")
    result = await execute_core_search_with_retry(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
        mode=mode,
        user_profile=profile,
        limit=10,
        thread_id=f"diag_{uid[:12]}",
    )
    n_final = len(result.companies)
    print(f"  Full pipeline ({mode}): {n_final} companies (success={result.success})")

    if result.companies:
        for j, c in enumerate(result.companies[:3]):
            name = (c.get("name") or c.get("company_name_full") or "?")[:30]
            tier = c.get("tier", "?")
            c_ind = (c.get("industry") or "?")[:25]
            score = c.get("composite_score") or c.get("match_score") or "?"
            print(f"    {j+1}. [{tier}] {name:30s} | {c_ind:25s} | score={score}")

    # Direct Supabase comparison
    direct = _direct_supabase_check(sb, ind, role)
    print(f"  Direct DB: industry_matches={direct['industry_matches']}, "
          f"with_jobs={direct['industry_with_jobs']}, role_job_matches={direct['role_job_matches']}")

    # Pipeline-found companies: check overlap with direct query
    pipeline_industries = set()
    if result.companies:
        pipeline_industries = set((c.get("industry") or "?") for c in result.companies)

    return {
        "label": label,
        "role": role,
        "industry": ind,
        "location": loc,
        "resolved_loc": resolved_loc,
        "mode": mode,
        "l2_count": l2_count,
        "final_count": n_final,
        "direct_ind_match": direct["industry_matches"],
        "direct_ind_jobs": direct["industry_with_jobs"],
        "direct_role_jobs": direct["role_job_matches"],
        "pipeline_industries": sorted(pipeline_industries)[:5],
    }


async def main():
    sb = _sb()

    # Load real profiles
    r = sb.table("user_profiles").select("*").not_.is_("target_role", "null").execute()
    by_uid = {p["user_id"]: p for p in r.data}

    real_profiles = []
    for uid_prefix in REAL_UID_PREFIXES:
        for full_uid, p in by_uid.items():
            if full_uid.startswith(uid_prefix):
                p["label"] = (
                    f"{p.get('target_role','-')} | "
                    f"{p.get('target_industry','-')} | "
                    f"{p.get('target_location','-')}"
                )
                real_profiles.append(p)
                break

    all_profiles = SYNTHETIC_PROFILES + real_profiles
    print(f"Testing {len(all_profiles)} profiles ({len(SYNTHETIC_PROFILES)} synthetic + {len(real_profiles)} real)")
    print(f"Each profile tested in BOTH browse and chat modes\n")

    results = []

    for profile in all_profiles:
        for mode in ["browse", "chat"]:
            try:
                r = await _run_profile(profile, sb, mode=mode)
                results.append(r)
            except Exception as e:
                label = profile.get("label", profile.get("target_role", "?"))
                print(f"\n  ERROR [{mode}] {label}: {e}")
                import traceback
                traceback.print_exc()
                results.append({
                    "label": label, "mode": mode, "role": profile.get("target_role", "-"),
                    "industry": profile.get("target_industry", "-"),
                    "location": profile.get("target_location", "-"),
                    "resolved_loc": "ERROR", "l2_count": -1, "final_count": -1,
                    "direct_ind_match": -1, "direct_ind_jobs": -1, "direct_role_jobs": -1,
                    "pipeline_industries": [],
                })

    # ── Summary tables ──
    print(f"\n{'='*120}")
    print(f"  SUMMARY — BROWSE MODE")
    print(f"{'='*120}")
    print(f"  {'Label':45s} | {'Resolved':15s} | L2  | Final | DB ind | DB+jobs | DB role | Match?")
    print(f"  {'-'*45}-+-{'-'*15}-+-----+-------+--------+---------+---------+-------")
    browse_results = [r for r in results if r["mode"] == "browse"]
    for r in browse_results:
        label = r["label"][:45]
        rloc = (r["resolved_loc"] or "(empty)")[:15]
        # "Match?" = pipeline found results AND direct DB has matching industry
        direct_has = r["direct_ind_match"] > 0
        pipe_has = r["final_count"] > 0
        if r["final_count"] < 0:
            match = "ERR"
        elif direct_has and pipe_has:
            match = "OK"
        elif not direct_has and not pipe_has:
            match = "OK-0"
        elif direct_has and not pipe_has:
            match = "MISS"
        else:
            match = "EXTRA"
        print(f"  {label:45s} | {rloc:15s} | {r['l2_count']:3d} | {r['final_count']:5d} | "
              f"{r['direct_ind_match']:6d} | {r['direct_ind_jobs']:7d} | {r['direct_role_jobs']:7d} | {match}")

    print(f"\n{'='*120}")
    print(f"  SUMMARY — CHAT MODE")
    print(f"{'='*120}")
    print(f"  {'Label':45s} | {'Resolved':15s} | L2  | Final | DB ind | DB+jobs | DB role | Match?")
    print(f"  {'-'*45}-+-{'-'*15}-+-----+-------+--------+---------+---------+-------")
    chat_results = [r for r in results if r["mode"] == "chat"]
    for r in chat_results:
        label = r["label"][:45]
        rloc = (r["resolved_loc"] or "(empty)")[:15]
        direct_has = r["direct_ind_match"] > 0
        pipe_has = r["final_count"] > 0
        if r["final_count"] < 0:
            match = "ERR"
        elif direct_has and pipe_has:
            match = "OK"
        elif not direct_has and not pipe_has:
            match = "OK-0"
        elif direct_has and not pipe_has:
            match = "MISS"
        else:
            match = "EXTRA"
        print(f"  {label:45s} | {rloc:15s} | {r['l2_count']:3d} | {r['final_count']:5d} | "
              f"{r['direct_ind_match']:6d} | {r['direct_ind_jobs']:7d} | {r['direct_role_jobs']:7d} | {match}")

    # ── Cross-mode comparison ──
    print(f"\n{'='*120}")
    print(f"  BROWSE vs CHAT COMPARISON")
    print(f"{'='*120}")
    print(f"  {'Label':45s} | Browse L2 | Browse Final | Chat L2 | Chat Final | Same?")
    print(f"  {'-'*45}-+-----------+--------------+---------+------------+------")
    labels_seen = []
    for br in browse_results:
        chat_r = next((c for c in chat_results if c["label"] == br["label"]), None)
        if not chat_r:
            continue
        same = "YES" if br["final_count"] == chat_r["final_count"] else "DIFF"
        label = br["label"][:45]
        print(f"  {label:45s} | {br['l2_count']:9d} | {br['final_count']:12d} | "
              f"{chat_r['l2_count']:7d} | {chat_r['final_count']:10d} | {same}")

    # ── Aggregate stats ──
    total = len(browse_results)
    b_zeros = sum(1 for r in browse_results if r["final_count"] == 0)
    c_zeros = sum(1 for r in chat_results if r["final_count"] == 0)
    b_errs = sum(1 for r in browse_results if r["final_count"] < 0)
    c_errs = sum(1 for r in chat_results if r["final_count"] < 0)
    misses_b = sum(1 for r in browse_results if r["direct_ind_match"] > 0 and r["final_count"] == 0)
    misses_c = sum(1 for r in chat_results if r["direct_ind_match"] > 0 and r["final_count"] == 0)

    print(f"\n{'='*120}")
    print(f"  AGGREGATE")
    print(f"{'='*120}")
    print(f"  Profiles tested: {total}")
    print(f"  Browse: {b_zeros} zeros, {b_errs} errors, {misses_b} MISS (DB has data but pipeline returns 0)")
    print(f"  Chat:   {c_zeros} zeros, {c_errs} errors, {misses_c} MISS (DB has data but pipeline returns 0)")


if __name__ == "__main__":
    asyncio.run(main())
