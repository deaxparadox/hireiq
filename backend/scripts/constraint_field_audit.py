#!/usr/bin/env python3
"""
Data audit for constraint field coverage.
Analyzes company_type, work_arrangement, and visa_sponsorship fields
to inform decisions about constraint strength (MUST vs PREFER).
"""

import os
import sys
from pathlib import Path
from collections import defaultdict

# Add backend to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv(backend_dir.parent / ".env")

from supabase import create_client

def get_client():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        raise ValueError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY")
    return create_client(url, key)


def run_audit():
    client = get_client()

    # Fetch all companies with relevant fields
    # NOTE: work_env_type is the actual column name (not work_arrangement)
    print("Fetching all companies...")
    result = client.table("companies").select(
        "id, name, company_type, work_env_type, visa_sponsorship, "
        "location_key, industry_key, active_job_count"
    ).execute()

    companies = result.data or []
    total = len(companies)
    print(f"\n{'='*80}")
    print(f"TOTAL COMPANIES IN DATABASE: {total}")
    print(f"{'='*80}")

    # =========================================================================
    # 1. OVERALL COMPANY_TYPE COVERAGE
    # =========================================================================
    print(f"\n{'='*80}")
    print("1. COMPANY_TYPE COVERAGE (Overall)")
    print(f"{'='*80}")

    company_type_counts = defaultdict(int)
    company_type_null = 0

    for c in companies:
        ct = c.get("company_type")
        if ct:
            company_type_counts[ct] += 1
        else:
            company_type_null += 1

    company_type_not_null = total - company_type_null
    print(f"\nCompanies with company_type NOT NULL: {company_type_not_null} / {total} ({100*company_type_not_null/total:.1f}%)")
    print(f"Companies with company_type NULL: {company_type_null} / {total} ({100*company_type_null/total:.1f}%)")

    print(f"\n{'company_type':<30} {'count':>8} {'percentage':>12}")
    print("-" * 52)
    for ct, count in sorted(company_type_counts.items(), key=lambda x: -x[1]):
        pct = 100 * count / company_type_not_null if company_type_not_null > 0 else 0
        print(f"{ct:<30} {count:>8} {pct:>11.1f}%")

    # =========================================================================
    # 2. OVERALL WORK_ENV_TYPE COVERAGE (remote/hybrid/onsite)
    # =========================================================================
    print(f"\n{'='*80}")
    print("2. WORK_ENV_TYPE COVERAGE (Overall)")
    print(f"{'='*80}")

    work_arr_counts = defaultdict(int)
    work_arr_null = 0

    for c in companies:
        wa = c.get("work_env_type")
        if wa:
            work_arr_counts[wa] += 1
        else:
            work_arr_null += 1

    work_arr_not_null = total - work_arr_null
    print(f"\nCompanies with work_env_type NOT NULL: {work_arr_not_null} / {total} ({100*work_arr_not_null/total:.1f}%)")
    print(f"Companies with work_env_type NULL: {work_arr_null} / {total} ({100*work_arr_null/total:.1f}%)")

    print(f"\n{'work_env_type':<30} {'count':>8} {'percentage':>12}")
    print("-" * 52)
    for wa, count in sorted(work_arr_counts.items(), key=lambda x: -x[1]):
        pct = 100 * count / work_arr_not_null if work_arr_not_null > 0 else 0
        print(f"{wa:<30} {count:>8} {pct:>11.1f}%")

    # =========================================================================
    # 3. VISA_SPONSORSHIP COVERAGE
    # =========================================================================
    print(f"\n{'='*80}")
    print("3. VISA_SPONSORSHIP COVERAGE (Overall)")
    print(f"{'='*80}")

    visa_counts = defaultdict(int)

    for c in companies:
        vs = c.get("visa_sponsorship")
        if vs is None:
            visa_counts["NULL"] += 1
        elif vs is True:
            visa_counts["true"] += 1
        elif vs is False:
            visa_counts["false"] += 1
        else:
            visa_counts[str(vs)] += 1

    print(f"\n{'visa_sponsorship':<30} {'count':>8} {'percentage':>12}")
    print("-" * 52)
    for vs, count in sorted(visa_counts.items(), key=lambda x: -x[1]):
        pct = 100 * count / total
        print(f"{vs:<30} {count:>8} {pct:>11.1f}%")

    # =========================================================================
    # 4. KEY MARKETS/LOCATIONS BREAKDOWN
    # =========================================================================
    key_locations = ['united_kingdom', 'california', 'new_york', 'berlin', 'germany']

    print(f"\n{'='*80}")
    print("4. KEY MARKETS/LOCATIONS BREAKDOWN")
    print(f"{'='*80}")

    for loc in key_locations:
        # Filter companies by location
        loc_companies = [c for c in companies if c.get("location_key") == loc]
        loc_total = len(loc_companies)

        if loc_total == 0:
            print(f"\n--- {loc.upper()} ---")
            print(f"No companies found with location_key = '{loc}'")
            continue

        print(f"\n--- {loc.upper()} ({loc_total} companies) ---")

        # Company type for this location
        loc_ct_counts = defaultdict(int)
        loc_ct_null = 0
        for c in loc_companies:
            ct = c.get("company_type")
            if ct:
                loc_ct_counts[ct] += 1
            else:
                loc_ct_null += 1

        loc_ct_not_null = loc_total - loc_ct_null
        print(f"\n  company_type NOT NULL: {loc_ct_not_null}/{loc_total} ({100*loc_ct_not_null/loc_total:.1f}%)")
        for ct, count in sorted(loc_ct_counts.items(), key=lambda x: -x[1])[:5]:
            print(f"    {ct}: {count}")

        # Work env type for this location
        loc_wa_counts = defaultdict(int)
        loc_wa_null = 0
        for c in loc_companies:
            wa = c.get("work_env_type")
            if wa:
                loc_wa_counts[wa] += 1
            else:
                loc_wa_null += 1

        loc_wa_not_null = loc_total - loc_wa_null
        print(f"\n  work_env_type NOT NULL: {loc_wa_not_null}/{loc_total} ({100*loc_wa_not_null/loc_total:.1f}%)")
        for wa, count in sorted(loc_wa_counts.items(), key=lambda x: -x[1])[:5]:
            print(f"    {wa}: {count}")

        # Visa sponsorship for this location
        loc_vs_counts = defaultdict(int)
        for c in loc_companies:
            vs = c.get("visa_sponsorship")
            if vs is None:
                loc_vs_counts["NULL"] += 1
            elif vs is True:
                loc_vs_counts["true"] += 1
            elif vs is False:
                loc_vs_counts["false"] += 1
            else:
                loc_vs_counts[str(vs)] += 1

        print(f"\n  visa_sponsorship breakdown:")
        for vs, count in sorted(loc_vs_counts.items(), key=lambda x: -x[1]):
            print(f"    {vs}: {count} ({100*count/loc_total:.1f}%)")

    # =========================================================================
    # 5. HIGH-INTEREST INDUSTRIES (AI, fintech, biotech)
    # =========================================================================
    high_interest_industries = ['artificial_intelligence', 'fintech', 'biotechnology',
                                'machine_learning', 'ai', 'financial_technology',
                                'healthcare_technology', 'saas', 'enterprise_software']

    print(f"\n{'='*80}")
    print("5. HIGH-INTEREST INDUSTRIES BREAKDOWN")
    print(f"{'='*80}")

    # First, let's see what industry_key values exist
    all_industry_keys = set()
    for c in companies:
        ik = c.get("industry_key")
        if ik:
            all_industry_keys.add(ik)

    print(f"\nAll unique industry_key values in database ({len(all_industry_keys)} total):")
    for ik in sorted(all_industry_keys)[:30]:
        print(f"  - {ik}")
    if len(all_industry_keys) > 30:
        print(f"  ... and {len(all_industry_keys) - 30} more")

    # Find matching industries (partial match)
    search_terms = ['ai', 'artificial', 'fintech', 'finance', 'biotech', 'health',
                    'machine_learning', 'ml', 'saas', 'software', 'tech']

    matched_industries = set()
    for ik in all_industry_keys:
        ik_lower = ik.lower()
        for term in search_terms:
            if term in ik_lower:
                matched_industries.add(ik)
                break

    print(f"\nIndustries matching high-interest terms: {matched_industries}")

    # Analyze companies in high-interest industries
    hi_companies = [c for c in companies if c.get("industry_key") in matched_industries]
    hi_total = len(hi_companies)

    if hi_total > 0:
        print(f"\n--- HIGH-INTEREST INDUSTRIES ({hi_total} companies) ---")

        # Company type breakdown
        hi_ct_counts = defaultdict(int)
        hi_ct_null = 0
        for c in hi_companies:
            ct = c.get("company_type")
            if ct:
                hi_ct_counts[ct] += 1
            else:
                hi_ct_null += 1

        hi_ct_not_null = hi_total - hi_ct_null
        print(f"\n  company_type NOT NULL: {hi_ct_not_null}/{hi_total} ({100*hi_ct_not_null/hi_total:.1f}%)")
        print(f"\n  {'company_type':<25} {'count':>8}")
        print("  " + "-" * 35)
        for ct, count in sorted(hi_ct_counts.items(), key=lambda x: -x[1]):
            print(f"  {ct:<25} {count:>8}")

        # Work env type breakdown
        hi_wa_counts = defaultdict(int)
        hi_wa_null = 0
        for c in hi_companies:
            wa = c.get("work_env_type")
            if wa:
                hi_wa_counts[wa] += 1
            else:
                hi_wa_null += 1

        hi_wa_not_null = hi_total - hi_wa_null
        print(f"\n  work_env_type NOT NULL: {hi_wa_not_null}/{hi_total} ({100*hi_wa_not_null/hi_total:.1f}%)")
        print(f"\n  {'work_env_type':<25} {'count':>8}")
        print("  " + "-" * 35)
        for wa, count in sorted(hi_wa_counts.items(), key=lambda x: -x[1]):
            print(f"  {wa:<25} {count:>8}")

        # Visa sponsorship breakdown
        hi_vs_counts = defaultdict(int)
        for c in hi_companies:
            vs = c.get("visa_sponsorship")
            if vs is None:
                hi_vs_counts["NULL"] += 1
            elif vs is True:
                hi_vs_counts["true"] += 1
            elif vs is False:
                hi_vs_counts["false"] += 1

        print(f"\n  visa_sponsorship breakdown:")
        for vs, count in sorted(hi_vs_counts.items(), key=lambda x: -x[1]):
            print(f"    {vs}: {count} ({100*count/hi_total:.1f}%)")

    # =========================================================================
    # SUMMARY
    # =========================================================================
    print(f"\n{'='*80}")
    print("SUMMARY: FIELD COVERAGE ASSESSMENT")
    print(f"{'='*80}")

    summary = []

    # Company type
    ct_pct = 100 * company_type_not_null / total if total > 0 else 0
    ct_status = "WELL-POPULATED (>50%)" if ct_pct > 50 else ("MODERATE (30-50%)" if ct_pct >= 30 else "SPARSE (<30%)")
    summary.append(("company_type", ct_pct, ct_status))

    # Work env type
    wa_pct = 100 * work_arr_not_null / total if total > 0 else 0
    wa_status = "WELL-POPULATED (>50%)" if wa_pct > 50 else ("MODERATE (30-50%)" if wa_pct >= 30 else "SPARSE (<30%)")
    summary.append(("work_env_type", wa_pct, wa_status))

    # Visa sponsorship (count non-NULL)
    vs_not_null = total - visa_counts.get("NULL", 0)
    vs_pct = 100 * vs_not_null / total if total > 0 else 0
    vs_status = "WELL-POPULATED (>50%)" if vs_pct > 50 else ("MODERATE (30-50%)" if vs_pct >= 30 else "SPARSE (<30%)")
    summary.append(("visa_sponsorship", vs_pct, vs_status))

    print(f"\n{'Field':<25} {'Coverage %':>12} {'Status':<25}")
    print("-" * 65)
    for field, pct, status in summary:
        print(f"{field:<25} {pct:>11.1f}% {status:<25}")

    print("\n" + "="*80)
    print("RECOMMENDATIONS")
    print("="*80)

    for field, pct, status in summary:
        if "SPARSE" in status:
            print(f"\n{field}: SAFE to downgrade MUST -> PREFER")
            print(f"  - Only {pct:.1f}% populated - MUST constraint would exclude {100-pct:.1f}% of companies")
        elif "MODERATE" in status:
            print(f"\n{field}: CONSIDER downgrading MUST -> PREFER")
            print(f"  - {pct:.1f}% populated - MUST constraint would exclude {100-pct:.1f}% of companies")
        else:
            print(f"\n{field}: KEEP as MUST (or strong PREFER)")
            print(f"  - {pct:.1f}% populated - good data coverage")

    return {
        "total": total,
        "company_type_coverage": ct_pct,
        "work_env_type_coverage": wa_pct,
        "visa_sponsorship_coverage": vs_pct,
    }


if __name__ == "__main__":
    run_audit()
