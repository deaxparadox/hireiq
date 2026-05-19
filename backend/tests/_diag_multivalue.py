"""
Multi-value equal-weight diagnostic.

Tests that each value in a multi-value field (industry, role, location,
company_type, language) gets full ontology treatment — not just the first.

For each test case:
  1. Run single-value-A alone → capture pipeline internals + results
  2. Run single-value-B alone → capture pipeline internals + results
  3. Run multi-value "A or B" → capture pipeline internals + results
  4. Verify multi-value >= union coverage of A and B
  5. Direct Supabase ILIKE for each part to confirm DB data exists

Usage:
    source venv/bin/activate && cd backend
    python tests/_diag_multivalue.py
"""
import asyncio
import logging
import os
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"))

from supabase import create_client

logging.basicConfig(level=logging.WARNING)
for mod in ["services.search.normalizer", "services.search.retriever"]:
    logging.getLogger(mod).setLevel(logging.INFO)


def _sb():
    return create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


# ── Test cases ──────────────────────────────────────────────────────────
# Each case has: label, base profile, field under test, single values, multi-value string
TEST_CASES = [
    # ── INDUSTRY: 3+ combos with different separators ────────────────
    {
        "label": "IND: Banking or IT Services",
        "field": "target_industry",
        "singles": ["Banking", "IT Services and IT Consulting"],
        "multi": "Banking or IT Services",
        "separator": "or",
        "base": {
            "target_role": "Analyst",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },
    {
        "label": "IND: Healthcare and Education",
        "field": "target_industry",
        "singles": ["Healthcare", "Education"],
        "multi": "Healthcare and Education",
        "separator": "and",
        "base": {
            "target_role": "Researcher",
            "target_location": "Netherlands",
            "remote_preference": "onsite",
            "working_language_pref": "English",
        },
    },
    {
        "label": "IND: Software Development / Finance",
        "field": "target_industry",
        "singles": ["Software Development", "Finance"],
        "multi": "Software Development / Finance",
        "separator": "/",
        "base": {
            "target_role": "Developer",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },
    {
        "label": "IND: Manufacturing or Automotive or Robotics",
        "field": "target_industry",
        "singles": ["Manufacturing", "Automotive", "Robotics"],
        "multi": "Manufacturing or Automotive or Robotics",
        "separator": "or",
        "base": {
            "target_role": "Engineer",
            "target_location": "Netherlands",
            "remote_preference": "onsite",
            "working_language_pref": "English",
        },
    },
    # Compound name — should NOT be split
    {
        "label": "IND: Staffing and Recruiting (compound, no split)",
        "field": "target_industry",
        "singles": ["Staffing and Recruiting"],
        "multi": "Staffing and Recruiting",
        "separator": "compound",
        "base": {
            "target_role": "Recruiter",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },
    # Ampersand — should NOT be split
    {
        "label": "IND: Finance & Insurance (ampersand, no split)",
        "field": "target_industry",
        "singles": ["Finance & Insurance"],
        "multi": "Finance & Insurance",
        "separator": "compound",
        "base": {
            "target_role": "Accountant",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },

    # ── LOCATION: multi-value ────────────────────────────────────────
    {
        "label": "LOC: Netherlands / Belgium",
        "field": "target_location",
        "singles": ["Netherlands", "Belgium"],
        "multi": "Netherlands / Belgium",
        "separator": "/",
        "base": {
            "target_role": "Software Engineer",
            "target_industry": "IT Services and IT Consulting",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },
    {
        "label": "LOC: Amsterdam / Rotterdam / Utrecht",
        "field": "target_location",
        "singles": ["Amsterdam", "Rotterdam", "Utrecht"],
        "multi": "Amsterdam / Rotterdam / Utrecht",
        "separator": "/",
        "base": {
            "target_role": "Marketing Manager",
            "target_industry": "Advertising Services",
            "remote_preference": "onsite",
            "working_language_pref": "English",
        },
    },
    {
        "label": "LOC: Germany or Netherlands",
        "field": "target_location",
        "singles": ["Germany", "Netherlands"],
        "multi": "Germany or Netherlands",
        "separator": "or",
        "base": {
            "target_role": "Data Scientist",
            "target_industry": "Software Development",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },

    # ── COMPANY TYPE: multi-value ────────────────────────────────────
    {
        "label": "CT: Startup or Scaleup",
        "field": "target_company_type",
        "singles": ["Startup", "Scaleup"],
        "multi": "Startup or Scaleup",
        "separator": "or",
        "base": {
            "target_role": "Product Manager",
            "target_industry": "Software Development",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },
    {
        "label": "CT: Enterprise / Corporate / Startup",
        "field": "target_company_type",
        "singles": ["Enterprise", "Corporate", "Startup"],
        "multi": "Enterprise / Corporate / Startup",
        "separator": "/",
        "base": {
            "target_role": "DevOps Engineer",
            "target_industry": "IT Services and IT Consulting",
            "target_location": "Netherlands",
            "remote_preference": "remote",
            "working_language_pref": "English",
        },
    },

    # ── LANGUAGE: multi-value ────────────────────────────────────────
    {
        "label": "LANG: English or Dutch",
        "field": "working_language_pref",
        "singles": ["English", "Dutch"],
        "multi": "English or Dutch",
        "separator": "or",
        "base": {
            "target_role": "Financial Analyst",
            "target_industry": "Banking",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
        },
    },
    {
        "label": "LANG: English or Dutch or German",
        "field": "working_language_pref",
        "singles": ["English", "Dutch", "German"],
        "multi": "English or Dutch or German",
        "separator": "or",
        "base": {
            "target_role": "Engineer",
            "target_industry": "Manufacturing",
            "target_location": "Netherlands",
            "remote_preference": "onsite",
        },
    },

    # ── SINGLE-VALUE REGRESSION (must still work identically) ─────
    {
        "label": "REGR: Banking alone",
        "field": "target_industry",
        "singles": ["Banking"],
        "multi": "Banking",
        "separator": "none",
        "base": {
            "target_role": "Financial Analyst",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },
    {
        "label": "REGR: Software Development alone",
        "field": "target_industry",
        "singles": ["Software Development"],
        "multi": "Software Development",
        "separator": "none",
        "base": {
            "target_role": "Developer",
            "target_location": "Netherlands",
            "remote_preference": "hybrid",
            "working_language_pref": "English",
        },
    },
    {
        "label": "REGR: Netherlands alone",
        "field": "target_location",
        "singles": ["Netherlands"],
        "multi": "Netherlands",
        "separator": "none",
        "base": {
            "target_role": "Engineer",
            "target_industry": "Manufacturing",
            "remote_preference": "onsite",
            "working_language_pref": "English",
        },
    },
]


def _direct_ilike(sb, field_value: str, field: str) -> int:
    """Direct Supabase ILIKE count for a single value against companies.industry."""
    if not field_value or field_value == "-":
        return 0
    term = field_value.strip()[:40]
    if field == "target_industry":
        r = sb.table("companies").select("id", count="exact").ilike(
            "industry", f"%{term}%"
        ).limit(0).execute()
        return r.count or 0
    elif field == "target_location":
        r = sb.table("companies").select("id", count="exact").ilike(
            "location", f"%{term}%"
        ).limit(0).execute()
        return r.count or 0
    return 0


async def _run_pipeline(profile: Dict, mode: str = "browse") -> Dict[str, Any]:
    """Run profile through normalize + retrieve and capture internals."""
    from services.user.browse_service import _build_browse_explicitness
    from services.search.normalizer import normalize
    from services.search.retriever import retrieve

    raw_fields, explicit_fields = _build_browse_explicitness({}, profile)
    ctx = await normalize(
        raw_fields=raw_fields,
        explicit_fields=explicit_fields,
        mode=mode,
        user_profile=profile,
    )

    companies = await retrieve(ctx, limit=20)

    return {
        "ctx": ctx,
        "companies": companies,
        "l2_count": len(companies),
        "l2_industries": set((c.get("industry") or "?") for c in companies),
        "industry_value": ctx.industry.value if ctx.industry.is_set else None,
        "industry_source": ctx.industry.source.value if ctx.industry.is_set else None,
        "nk_target_industry": ctx.normalized_keys.get("target_industry"),
        "nk_target_industry_keys": ctx.normalized_keys.get("target_industry_keys"),
        "nk_expanded": ctx.normalized_keys.get("target_industry_expanded", []),
        "expanded_terms": list(ctx.expanded_industry_terms),
        "raw_industry": ctx.raw_industry,
        "location_value": ctx.location.value if ctx.location.is_set else None,
        "raw_location": ctx.raw_location,
        "company_type_value": ctx.company_type.value if ctx.company_type.is_set else None,
        "language_value": ctx.working_language.value if ctx.working_language.is_set else None,
        "explicit_fields": set(ctx.explicit_fields),
    }


def _structural_check(case: Dict, single_results: List[Dict], multi_result: Dict) -> List[str]:
    """Structural checks on the pipeline internals. Returns list of issues."""
    issues = []
    field = case["field"]
    separator = case["separator"]

    # ── For multi-value industry cases ──
    if field == "target_industry" and separator not in ("compound", "none"):
        # CHECK 1: target_industry_keys should have one key per resolvable single value
        keys = multi_result["nk_target_industry_keys"]
        if keys is None and len(case["singles"]) > 1:
            # Could be that none resolved — check if single keys resolve
            single_keys = [r["nk_target_industry"] for r in single_results if r["nk_target_industry"]]
            if len(single_keys) > 1:
                issues.append(
                    f"MISSING target_industry_keys: singles resolve {single_keys} but multi has None"
                )
        elif keys and len(keys) < len([r for r in single_results if r["nk_target_industry"]]):
            resolvable = [r["nk_target_industry"] for r in single_results if r["nk_target_industry"]]
            issues.append(
                f"INCOMPLETE keys: expected {resolvable}, got {keys}"
            )

        # CHECK 2: expanded terms in multi should be superset of union of singles
        multi_exp = set(t.lower() for t in multi_result["expanded_terms"])
        for i, sr in enumerate(single_results):
            single_exp = set(t.lower() for t in sr["expanded_terms"])
            missing = single_exp - multi_exp
            if missing and len(missing) > 2:
                issues.append(
                    f"EXPANSION GAP: single[{i}] ({case['singles'][i]}) has {len(missing)} terms missing from multi: {sorted(missing)[:5]}"
                )

        # CHECK 3: canonical display name should have one part per resolvable single
        if multi_result["industry_value"] and len(case["singles"]) > 1:
            canon_parts = [p.strip() for p in multi_result["industry_value"].split(",") if p.strip()]
            resolvable_count = len([r for r in single_results if r["nk_target_industry"]])
            if len(canon_parts) < resolvable_count:
                issues.append(
                    f"CANONICAL PARTS: expected {resolvable_count} parts, got {len(canon_parts)} in '{multi_result['industry_value']}'"
                )

    # ── Compound names should NOT split ──
    if field == "target_industry" and separator == "compound":
        keys = multi_result["nk_target_industry_keys"]
        if keys and len(keys) > 1:
            issues.append(
                f"COMPOUND SPLIT: '{case['multi']}' produced {len(keys)} keys — should be 1"
            )

    # ── Single-value regression ──
    if separator == "none":
        if len(case["singles"]) == 1 and len(single_results) == 1:
            s = single_results[0]
            m = multi_result
            if s["l2_count"] != m["l2_count"]:
                issues.append(
                    f"REGRESSION: single L2={s['l2_count']} != multi L2={m['l2_count']}"
                )
            if s["nk_target_industry"] != m["nk_target_industry"]:
                issues.append(
                    f"REGRESSION: single key={s['nk_target_industry']} != multi key={m['nk_target_industry']}"
                )

    # ── Location multi-value ──
    if field == "target_location" and separator not in ("compound", "none"):
        # Multi location value should contain all parts
        loc_val = multi_result["location_value"] or ""
        for sv in case["singles"]:
            if sv.lower() not in loc_val.lower():
                # Could be normalized differently, just flag
                issues.append(
                    f"LOC CHECK: '{sv}' not in location_value '{loc_val}' (may be normal)"
                )

    return issues


async def run_test_case(case: Dict, sb, mode: str = "browse") -> Dict[str, Any]:
    """Run a single test case: singles + multi, compare."""
    label = case["label"]
    field = case["field"]
    singles = case["singles"]
    multi_str = case["multi"]

    print(f"\n{'='*100}")
    print(f"  [{mode.upper()}] {label}")
    print(f"  field={field} | singles={singles} | multi='{multi_str}' | sep={case['separator']}")
    print(f"{'='*100}")

    # Run each single value
    single_results = []
    for sv in singles:
        profile = dict(case["base"])
        profile["user_id"] = f"diag_mv_s_{sv[:10]}"
        profile[field] = sv
        r = await _run_pipeline(profile, mode)
        single_results.append(r)

        db_count = _direct_ilike(sb, sv, field) if field in ("target_industry", "target_location") else "-"
        print(f"  SINGLE '{sv}': L2={r['l2_count']}, key={r['nk_target_industry']}, "
              f"expanded={len(r['expanded_terms'])}, DB ILIKE={db_count}")
        if field == "target_industry" and r["expanded_terms"]:
            print(f"    expanded (first 8): {r['expanded_terms'][:8]}")

    # Run multi value
    profile = dict(case["base"])
    profile["user_id"] = f"diag_mv_m_{label[:10]}"
    profile[field] = multi_str
    multi_result = await _run_pipeline(profile, mode)

    db_parts = []
    if field in ("target_industry", "target_location"):
        for sv in singles:
            db_parts.append((sv, _direct_ilike(sb, sv, field)))

    print(f"\n  MULTI  '{multi_str}': L2={multi_result['l2_count']}, "
          f"key={multi_result['nk_target_industry']}, "
          f"keys={multi_result['nk_target_industry_keys']}, "
          f"expanded={len(multi_result['expanded_terms'])}")
    if multi_result["expanded_terms"]:
        print(f"    expanded (first 12): {multi_result['expanded_terms'][:12]}")
    print(f"    canonical industry: {multi_result['industry_value']}")
    if db_parts:
        for sv, cnt in db_parts:
            print(f"    DB ILIKE '{sv}': {cnt} companies")

    # L2 industry overlap analysis
    if len(singles) > 1:
        union_industries = set()
        for sr in single_results:
            union_industries |= sr["l2_industries"]
        multi_industries = multi_result["l2_industries"]
        only_in_singles = union_industries - multi_industries - {"?"}
        only_in_multi = multi_industries - union_industries - {"?"}
        overlap = union_industries & multi_industries - {"?"}
        print(f"\n  L2 INDUSTRY COVERAGE:")
        print(f"    Union of singles: {len(union_industries)} unique industries")
        print(f"    Multi result:     {len(multi_industries)} unique industries")
        print(f"    Overlap:          {len(overlap)}")
        if only_in_singles:
            print(f"    Only in singles (gap): {sorted(only_in_singles)[:5]}")
        if only_in_multi:
            print(f"    Only in multi (bonus): {sorted(only_in_multi)[:5]}")

    # Structural checks
    issues = _structural_check(case, single_results, multi_result)
    if issues:
        print(f"\n  STRUCTURAL ISSUES ({len(issues)}):")
        for iss in issues:
            print(f"    !! {iss}")
    else:
        print(f"\n  STRUCTURAL: OK")

    # Result assessment
    status = "OK"
    if multi_result["l2_count"] == 0 and any(sr["l2_count"] > 0 for sr in single_results):
        status = "FAIL"
    elif multi_result["l2_count"] == 0 and all(sr["l2_count"] == 0 for sr in single_results):
        status = "OK-0"
    elif issues:
        status = "WARN"

    print(f"\n  VERDICT: {status}")

    return {
        "label": label,
        "field": field,
        "separator": case["separator"],
        "mode": mode,
        "single_counts": [sr["l2_count"] for sr in single_results],
        "multi_count": multi_result["l2_count"],
        "single_keys": [sr["nk_target_industry"] for sr in single_results],
        "multi_keys": multi_result["nk_target_industry_keys"],
        "multi_key": multi_result["nk_target_industry"],
        "single_expanded": [len(sr["expanded_terms"]) for sr in single_results],
        "multi_expanded": len(multi_result["expanded_terms"]),
        "canonical": multi_result["industry_value"],
        "issues": issues,
        "status": status,
    }


async def main():
    sb = _sb()

    print(f"Multi-value equal-weight diagnostic")
    print(f"Testing {len(TEST_CASES)} cases in browse mode\n")

    results = []
    for case in TEST_CASES:
        try:
            r = await run_test_case(case, sb, mode="browse")
            results.append(r)
        except Exception as e:
            print(f"\n  ERROR: {case['label']}: {e}")
            import traceback
            traceback.print_exc()
            results.append({
                "label": case["label"], "field": case["field"],
                "separator": case["separator"], "mode": "browse",
                "single_counts": [], "multi_count": -1,
                "single_keys": [], "multi_keys": None, "multi_key": None,
                "single_expanded": [], "multi_expanded": 0,
                "canonical": None, "issues": [str(e)], "status": "ERR",
            })

    # ── Summary table ──
    print(f"\n\n{'='*130}")
    print(f"  SUMMARY")
    print(f"{'='*130}")
    print(f"  {'Label':50s} | {'Sep':8s} | {'Singles':20s} | Multi | {'Keys':25s} | {'Exp':10s} | Status")
    print(f"  {'-'*50}-+-{'-'*8}-+-{'-'*20}-+-------+-{'-'*25}-+-{'-'*10}-+-------")
    for r in results:
        label = r["label"][:50]
        sep = r["separator"][:8]
        singles_str = str(r["single_counts"])[:20]
        multi = r["multi_count"]
        keys_str = str(r["multi_keys"] or [r["multi_key"]])[:25]
        exp = f"{r['single_expanded']}→{r['multi_expanded']}"[:10]
        status = r["status"]
        print(f"  {label:50s} | {sep:8s} | {singles_str:20s} | {multi:5d} | {keys_str:25s} | {exp:10s} | {status}")

    # ── Aggregate ──
    total = len(results)
    ok = sum(1 for r in results if r["status"] == "OK")
    ok0 = sum(1 for r in results if r["status"] == "OK-0")
    warn = sum(1 for r in results if r["status"] == "WARN")
    fail = sum(1 for r in results if r["status"] == "FAIL")
    err = sum(1 for r in results if r["status"] == "ERR")
    print(f"\n  TOTAL: {total} cases | OK: {ok} | OK-0: {ok0} | WARN: {warn} | FAIL: {fail} | ERR: {err}")

    if fail > 0:
        print(f"\n  FAILURES:")
        for r in results:
            if r["status"] == "FAIL":
                print(f"    {r['label']}: singles={r['single_counts']} but multi={r['multi_count']}")

    if warn > 0:
        print(f"\n  WARNINGS:")
        for r in results:
            if r["status"] == "WARN":
                for iss in r["issues"]:
                    print(f"    {r['label']}: {iss}")


if __name__ == "__main__":
    asyncio.run(main())
