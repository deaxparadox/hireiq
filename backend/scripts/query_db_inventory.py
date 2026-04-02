#!/usr/bin/env python3
"""
Query database to get company/job inventory for test scenario design.

This script produces:
1. Industry key distribution with job counts
2. Location key distribution
3. Career level key distribution
4. Profession keys distribution
5. Language keys distribution
"""

import os
import sys
from pathlib import Path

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

def query_inventory():
    client = get_client()

    # Get all companies with their key columns
    print("=" * 80)
    print("STEP 1: DATABASE INVENTORY")
    print("=" * 80)

    # Query all companies
    result = client.table("companies").select(
        "id, name, industries, industry_key, location, location_key, "
        "career_level_key, profession_keys, language_keys, skill_ids, "
        "active_job_count, company_type"
    ).execute()

    companies = result.data or []
    print(f"\nTotal companies in DB: {len(companies)}")

    # Also check if there's a jobs table
    try:
        jobs_result = client.table("jobs").select("id, company_id, title").limit(5).execute()
        jobs_data = jobs_result.data or []
        print(f"Jobs table accessible: Yes (sample: {len(jobs_data)} rows)")

        # Get job count per company
        jobs_count_result = client.table("jobs").select("company_id").execute()
        jobs_by_company = {}
        for job in (jobs_count_result.data or []):
            cid = job.get("company_id")
            if cid:
                jobs_by_company[cid] = jobs_by_company.get(cid, 0) + 1
        print(f"Companies with jobs in jobs table: {len(jobs_by_company)}")
    except (AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; jobs table may be missing or inaccessible.
        print(f"Jobs table not accessible: {e}")
        jobs_by_company = {}

    # Analyze by industry_key
    print("\n" + "=" * 80)
    print("INDUSTRY_KEY DISTRIBUTION")
    print("=" * 80)

    industry_stats = {}
    for c in companies:
        ind_key = c.get("industry_key") or "NULL"
        if ind_key not in industry_stats:
            industry_stats[ind_key] = {
                "count": 0,
                "with_active_jobs": 0,
                "with_jobs_table": 0,
                "locations": set(),
                "sample_names": []
            }
        industry_stats[ind_key]["count"] += 1

        # Check active_job_count
        active = c.get("active_job_count") or 0
        if active > 0:
            industry_stats[ind_key]["with_active_jobs"] += 1

        # Check jobs table
        if c.get("id") in jobs_by_company:
            industry_stats[ind_key]["with_jobs_table"] += 1

        # Track locations
        loc_key = c.get("location_key") or (c.get("location") or "")[:20]
        if loc_key:
            industry_stats[ind_key]["locations"].add(loc_key)

        # Sample names (first 3)
        if len(industry_stats[ind_key]["sample_names"]) < 3:
            industry_stats[ind_key]["sample_names"].append(c.get("name", "?")[:30])

    # Sort by count
    sorted_industries = sorted(industry_stats.items(), key=lambda x: x[1]["count"], reverse=True)

    print(f"\n{'industry_key':<35} {'total':>6} {'w/jobs':>7} {'jobs_tbl':>8} {'locations':<25} {'samples'}")
    print("-" * 120)
    for ind_key, stats in sorted_industries[:30]:
        locs = ", ".join(list(stats["locations"])[:3])
        samples = ", ".join(stats["sample_names"][:2])
        with_jobs = stats["with_active_jobs"] or stats["with_jobs_table"]
        print(f"{ind_key:<35} {stats['count']:>6} {stats['with_active_jobs']:>7} {stats['with_jobs_table']:>8} {locs:<25} {samples[:40]}")

    # Analyze by location_key
    print("\n" + "=" * 80)
    print("LOCATION_KEY DISTRIBUTION")
    print("=" * 80)

    location_stats = {}
    for c in companies:
        loc_key = c.get("location_key") or "NULL"
        if loc_key not in location_stats:
            location_stats[loc_key] = {"count": 0, "with_jobs": 0}
        location_stats[loc_key]["count"] += 1
        active = c.get("active_job_count") or 0
        if active > 0 or c.get("id") in jobs_by_company:
            location_stats[loc_key]["with_jobs"] += 1

    sorted_locations = sorted(location_stats.items(), key=lambda x: x[1]["count"], reverse=True)

    print(f"\n{'location_key':<35} {'total':>6} {'with_jobs':>10}")
    print("-" * 55)
    for loc_key, stats in sorted_locations[:20]:
        print(f"{loc_key:<35} {stats['count']:>6} {stats['with_jobs']:>10}")

    # Analyze career_level_key
    print("\n" + "=" * 80)
    print("CAREER_LEVEL_KEY DISTRIBUTION")
    print("=" * 80)

    career_stats = {}
    for c in companies:
        career_key = c.get("career_level_key") or "NULL"
        if career_key not in career_stats:
            career_stats[career_key] = {"count": 0, "with_jobs": 0}
        career_stats[career_key]["count"] += 1
        active = c.get("active_job_count") or 0
        if active > 0 or c.get("id") in jobs_by_company:
            career_stats[career_key]["with_jobs"] += 1

    sorted_careers = sorted(career_stats.items(), key=lambda x: x[1]["count"], reverse=True)

    print(f"\n{'career_level_key':<25} {'total':>6} {'with_jobs':>10}")
    print("-" * 45)
    for career_key, stats in sorted_careers:
        print(f"{career_key:<25} {stats['count']:>6} {stats['with_jobs']:>10}")

    # Analyze profession_keys (array field)
    print("\n" + "=" * 80)
    print("PROFESSION_KEYS DISTRIBUTION (array field)")
    print("=" * 80)

    prof_stats = {}
    null_prof_count = 0
    for c in companies:
        prof_keys = c.get("profession_keys") or []
        if not prof_keys:
            null_prof_count += 1
            continue
        for pk in prof_keys:
            if pk not in prof_stats:
                prof_stats[pk] = {"count": 0, "with_jobs": 0}
            prof_stats[pk]["count"] += 1
            active = c.get("active_job_count") or 0
            if active > 0 or c.get("id") in jobs_by_company:
                prof_stats[pk]["with_jobs"] += 1

    sorted_profs = sorted(prof_stats.items(), key=lambda x: x[1]["count"], reverse=True)

    print(f"\nCompanies with NULL profession_keys: {null_prof_count}")
    print(f"\n{'profession_key':<35} {'count':>6} {'with_jobs':>10}")
    print("-" * 55)
    for prof_key, stats in sorted_profs[:20]:
        print(f"{prof_key:<35} {stats['count']:>6} {stats['with_jobs']:>10}")

    # Analyze language_keys (array field)
    print("\n" + "=" * 80)
    print("LANGUAGE_KEYS DISTRIBUTION (array field)")
    print("=" * 80)

    lang_stats = {}
    null_lang_count = 0
    for c in companies:
        lang_keys = c.get("language_keys") or []
        if not lang_keys:
            null_lang_count += 1
            continue
        for lk in lang_keys:
            if lk not in lang_stats:
                lang_stats[lk] = {"count": 0, "with_jobs": 0}
            lang_stats[lk]["count"] += 1
            active = c.get("active_job_count") or 0
            if active > 0 or c.get("id") in jobs_by_company:
                lang_stats[lk]["with_jobs"] += 1

    sorted_langs = sorted(lang_stats.items(), key=lambda x: x[1]["count"], reverse=True)

    print(f"\nCompanies with NULL language_keys: {null_lang_count}")
    print(f"\n{'language_key':<25} {'count':>6} {'with_jobs':>10}")
    print("-" * 45)
    for lang_key, stats in sorted_langs[:15]:
        print(f"{lang_key:<25} {stats['count']:>6} {stats['with_jobs']:>10}")

    # Summary for test scenarios
    print("\n" + "=" * 80)
    print("RECOMMENDED TEST SCENARIOS (industries with density)")
    print("=" * 80)

    # Find industries with good test potential (has companies + has jobs)
    good_industries = []
    for ind_key, stats in sorted_industries:
        if ind_key == "NULL":
            continue
        with_jobs = stats["with_active_jobs"] or stats["with_jobs_table"]
        without_jobs = stats["count"] - with_jobs
        if with_jobs >= 1 and without_jobs >= 1:  # Has both Tier A and Tier B/C potential
            good_industries.append({
                "industry_key": ind_key,
                "total": stats["count"],
                "with_jobs": with_jobs,
                "without_jobs": without_jobs,
                "locations": list(stats["locations"])[:5],
                "samples": stats["sample_names"]
            })

    print("\nIndustries with Tier A + Tier B/C potential:")
    print(f"\n{'industry_key':<35} {'total':>6} {'w/jobs':>7} {'no_jobs':>8} {'locations'}")
    print("-" * 100)
    for ind in good_industries[:15]:
        locs = ", ".join(ind["locations"][:4])
        print(f"{ind['industry_key']:<35} {ind['total']:>6} {ind['with_jobs']:>7} {ind['without_jobs']:>8} {locs}")

    return {
        "total_companies": len(companies),
        "industry_stats": dict(sorted_industries),
        "location_stats": dict(sorted_locations),
        "career_stats": dict(sorted_careers),
        "profession_stats": dict(sorted_profs),
        "language_stats": dict(sorted_langs),
        "good_industries": good_industries,
        "jobs_by_company": jobs_by_company
    }

if __name__ == "__main__":
    inventory = query_inventory()
