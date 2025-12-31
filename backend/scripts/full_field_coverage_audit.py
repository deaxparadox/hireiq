#!/usr/bin/env python3
"""
Complete data coverage audit for ALL filterable fields in companies and jobs tables.
Determines which fields are safe for hard MUST filters vs which must stay soft.
"""

import os
import sys
from pathlib import Path
from collections import defaultdict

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


def analyze_field(data, field_name, is_array=False, is_dict_key=None):
    """Analyze a single field's coverage."""
    total = len(data)
    non_null = 0
    value_counts = defaultdict(int)

    for row in data:
        val = row.get(field_name)

        # Handle nested dict fields like funding_status.round
        if is_dict_key and isinstance(val, dict):
            val = val.get(is_dict_key)

        if val is None:
            continue

        if is_array:
            # For arrays, count as non-null if non-empty
            if isinstance(val, list) and len(val) > 0:
                non_null += 1
                for v in val[:3]:  # Sample first 3 values
                    value_counts[str(v)[:30]] += 1
        else:
            non_null += 1
            value_counts[str(val)[:30]] += 1

    pct = round(100.0 * non_null / total, 1) if total > 0 else 0
    top_values = sorted(value_counts.items(), key=lambda x: -x[1])[:5]

    return {
        "total": total,
        "non_null": non_null,
        "pct": pct,
        "top_values": top_values
    }


def run_full_audit():
    client = get_client()

    # ==========================================================================
    # PART 1: COMPANIES TABLE
    # ==========================================================================
    print("=" * 100)
    print("PART 1: COMPANIES TABLE - FIELD COVERAGE AUDIT")
    print("=" * 100)

    # Fetch all companies
    result = client.table("companies").select("*").execute()
    companies = result.data or []
    total_companies = len(companies)
    print(f"\nTotal companies: {total_companies}")

    # Define fields to audit (grouped by type)
    company_fields = {
        # Core filterable fields
        "company_type": {"type": "string", "critical": True},
        "work_env_type": {"type": "string", "critical": True},
        "visa_sponsorship": {"type": "boolean", "critical": True},

        # Business metadata
        "founded": {"type": "integer"},
        "employee_count": {"type": "integer"},
        "revenue_band": {"type": "string"},
        "funding_status": {"type": "dict", "dict_key": "round"},

        # Industry/Location (should be well-populated)
        "industry_key": {"type": "string", "critical": True},
        "location_key": {"type": "string", "critical": True},

        # Role/Skills metadata at company level
        "career_level_key": {"type": "string"},
        "profession_keys": {"type": "array"},
        "skill_ids": {"type": "array"},
        "required_skills": {"type": "array"},

        # Language fields
        "language_keys": {"type": "array"},
        "working_language": {"type": "array"},

        # Culture/Benefits
        "culture_keywords": {"type": "array"},
        "diversity_inclusion": {"type": "string"},
        "perks": {"type": "array"},
        "tech_stack": {"type": "array"},

        # Activity indicator
        "active_job_count": {"type": "integer"},
    }

    company_results = []

    print(f"\n{'Field':<25} {'Populated':>10} {'Pct':>8} {'Type':<10} {'Top Values'}")
    print("-" * 100)

    for field, config in company_fields.items():
        is_array = config.get("type") == "array"
        dict_key = config.get("dict_key")

        stats = analyze_field(companies, field, is_array=is_array, is_dict_key=dict_key)

        # Status indicator
        if stats["pct"] >= 80:
            status = "✅"
        elif stats["pct"] >= 50:
            status = "⚠️"
        elif stats["pct"] > 0:
            status = "🟡"
        else:
            status = "❌"

        top_vals = ", ".join([f"{v}({c})" for v, c in stats["top_values"][:3]])[:40]

        print(f"{status} {field:<23} {stats['non_null']:>10} {stats['pct']:>7.1f}% {config['type']:<10} {top_vals}")

        company_results.append({
            "table": "companies",
            "field": field,
            "non_null": stats["non_null"],
            "total": stats["total"],
            "pct": stats["pct"],
            "type": config["type"],
            "critical": config.get("critical", False),
            "top_values": stats["top_values"]
        })

    # ==========================================================================
    # PART 2: JOBS TABLE
    # ==========================================================================
    print("\n" + "=" * 100)
    print("PART 2: JOBS TABLE - FIELD COVERAGE AUDIT")
    print("=" * 100)

    # Fetch all jobs
    result = client.table("jobs").select("*").execute()
    jobs = result.data or []
    total_jobs = len(jobs)
    print(f"\nTotal jobs: {total_jobs}")

    # Count jobs by status
    status_counts = defaultdict(int)
    for job in jobs:
        status_counts[job.get("status", "NULL")] += 1
    print(f"Jobs by status: {dict(status_counts)}")

    # Define job fields to audit
    job_fields = {
        # Core filterable fields
        "title": {"type": "string", "critical": True},
        "seniority": {"type": "string", "critical": True},  # This is career_level
        "employment_type": {"type": "string"},
        "status": {"type": "string", "critical": True},

        # Location
        "location": {"type": "string"},

        # Skills
        "required_skills": {"type": "array"},

        # Salary
        "salary_min": {"type": "integer"},
        "salary_max": {"type": "integer"},
        "currency": {"type": "string"},
    }

    job_results = []

    print(f"\n{'Field':<25} {'Populated':>10} {'Pct':>8} {'Type':<10} {'Top Values'}")
    print("-" * 100)

    for field, config in job_fields.items():
        is_array = config.get("type") == "array"

        stats = analyze_field(jobs, field, is_array=is_array)

        # Status indicator
        if stats["pct"] >= 80:
            status = "✅"
        elif stats["pct"] >= 50:
            status = "⚠️"
        elif stats["pct"] > 0:
            status = "🟡"
        else:
            status = "❌"

        top_vals = ", ".join([f"{v}({c})" for v, c in stats["top_values"][:3]])[:40]

        print(f"{status} {field:<23} {stats['non_null']:>10} {stats['pct']:>7.1f}% {config['type']:<10} {top_vals}")

        job_results.append({
            "table": "jobs",
            "field": field,
            "non_null": stats["non_null"],
            "total": stats["total"],
            "pct": stats["pct"],
            "type": config["type"],
            "critical": config.get("critical", False),
            "top_values": stats["top_values"]
        })

    # ==========================================================================
    # PART 2B: JOBS - OPEN JOBS ONLY
    # ==========================================================================
    print("\n" + "-" * 100)
    print("JOBS TABLE - OPEN JOBS ONLY (status='open')")
    print("-" * 100)

    open_jobs = [j for j in jobs if j.get("status") == "open"]
    total_open = len(open_jobs)
    print(f"\nOpen jobs: {total_open}")

    if total_open > 0:
        print(f"\n{'Field':<25} {'Populated':>10} {'Pct':>8} {'Top Values'}")
        print("-" * 80)

        for field, config in job_fields.items():
            is_array = config.get("type") == "array"
            stats = analyze_field(open_jobs, field, is_array=is_array)

            if stats["pct"] >= 80:
                status = "✅"
            elif stats["pct"] >= 50:
                status = "⚠️"
            elif stats["pct"] > 0:
                status = "🟡"
            else:
                status = "❌"

            top_vals = ", ".join([f"{v}({c})" for v, c in stats["top_values"][:3]])[:40]
            print(f"{status} {field:<23} {stats['non_null']:>10} {stats['pct']:>7.1f}% {top_vals}")

    # ==========================================================================
    # PART 3: SUMMARY TABLE
    # ==========================================================================
    print("\n" + "=" * 100)
    print("PART 3: SUMMARY TABLE - CONSTRAINT SAFETY RECOMMENDATIONS")
    print("=" * 100)

    all_results = company_results + job_results

    def get_recommendation(row):
        pct = row["pct"]
        table = row["table"]

        if table == "jobs":
            # Job-level fields are safe - they only affect tiering, not retrieval
            if pct >= 50:
                return "✅ Safe as MUST (job-level, good coverage)"
            else:
                return "✅ Safe as MUST (job-level, affects Tier only)"
        else:
            # Company-level fields can kill retrieval
            if pct >= 80:
                return "✅ Safe for MUST/strong PREFER"
            elif pct >= 50:
                return "⚠️ Consider PREFER over MUST"
            elif pct > 0:
                return "⚠️ Downgrade to soft PREFER"
            else:
                return "❌ NEVER use as filter (0% data)"

    print(f"\n{'Table':<12} {'Field':<25} {'Populated':>10} {'Type':<10} {'Recommendation'}")
    print("-" * 100)

    for row in sorted(all_results, key=lambda x: (x["table"], -x["pct"])):
        rec = get_recommendation(row)
        print(f"{row['table']:<12} {row['field']:<25} {row['pct']:>9.1f}% {row['type']:<10} {rec}")

    # ==========================================================================
    # PART 4: FINAL RECOMMENDATIONS
    # ==========================================================================
    print("\n" + "=" * 100)
    print("PART 4: FINAL RECOMMENDATIONS")
    print("=" * 100)

    print("\n📊 COMPANY-LEVEL FIELDS (affect retrieval recall):")
    print("-" * 60)

    for row in company_results:
        if row["pct"] == 0:
            print(f"  ❌ {row['field']}: NEVER use as MUST (0% data)")
        elif row["pct"] < 50:
            print(f"  ⚠️ {row['field']}: Use as soft PREFER only ({row['pct']}%)")
        elif row["pct"] < 80:
            print(f"  🟡 {row['field']}: Consider PREFER over MUST ({row['pct']}%)")
        else:
            print(f"  ✅ {row['field']}: Safe for MUST ({row['pct']}%)")

    print("\n📊 JOB-LEVEL FIELDS (safe for all constraint types):")
    print("-" * 60)
    print("  All job-level fields are safe as hard constraints.")
    print("  They only affect Tier A vs Tier B classification,")
    print("  not company retrieval. Even 0% coverage won't cause zero-results.")

    for row in job_results:
        if row["pct"] >= 50:
            print(f"  ✅ {row['field']}: Good coverage ({row['pct']}%)")
        else:
            print(f"  🟡 {row['field']}: Low coverage but safe ({row['pct']}%)")

    # Critical fields summary
    print("\n" + "=" * 100)
    print("🚨 CRITICAL FINDINGS FOR CONSTRAINT SYSTEM:")
    print("=" * 100)

    empty_company_fields = [r["field"] for r in company_results if r["pct"] == 0]
    sparse_company_fields = [r["field"] for r in company_results if 0 < r["pct"] < 50]
    safe_company_fields = [r["field"] for r in company_results if r["pct"] >= 80]

    print(f"\n🔴 EMPTY company fields (0% - must NEVER be MUST):")
    print(f"   {', '.join(empty_company_fields) if empty_company_fields else 'None'}")

    print(f"\n🟡 SPARSE company fields (<50% - should be PREFER):")
    print(f"   {', '.join(sparse_company_fields) if sparse_company_fields else 'None'}")

    print(f"\n🟢 SAFE company fields (≥80% - can be MUST):")
    print(f"   {', '.join(safe_company_fields) if safe_company_fields else 'None'}")

    return {
        "company_results": company_results,
        "job_results": job_results,
        "total_companies": total_companies,
        "total_jobs": total_jobs
    }


if __name__ == "__main__":
    run_full_audit()
