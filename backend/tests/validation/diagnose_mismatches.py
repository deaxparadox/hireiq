#!/usr/bin/env python
# backend/tests/validation/diagnose_mismatches.py
"""
Tier Mismatch Diagnosis Tool

Traces job discovery through Path A and Path B to identify divergence points.
Produces a detailed diagnosis report without changing any code.

Usage:
    python -m tests.validation.diagnose_mismatches
"""

import asyncio
import copy
import json
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

# Add backend to path
backend_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_dir))


class JobDiscoveryTracer:
    """Traces job discovery through both tiering paths."""

    def __init__(self):
        self._initialized = False
        self.supabase_client = None

    async def init(self):
        if self._initialized:
            return
        from graph.components.search.utils import get_supabase_client
        self.supabase_client, _ = get_supabase_client()
        self._initialized = True

    async def fetch_companies(self, count: int = 20) -> List[Dict]:
        """Fetch sample companies for testing."""
        await self.init()
        response = self.supabase_client.table("companies").select("*").limit(count).execute()
        return response.data if response.data else []

    async def fetch_jobs_for_company(self, company_id: str) -> List[Dict]:
        """Fetch all jobs for a company."""
        await self.init()
        response = self.supabase_client.table("jobs").select("*").eq("company_id", company_id).execute()
        return response.data if response.data else []

    async def trace_path_a(
        self,
        companies: List[Dict],
        query_context: Dict[str, Any],
        thread_id: str
    ) -> Dict[str, Any]:
        """
        Trace Path A job discovery and tier assignment.
        Returns detailed trace information.
        """
        from services.search.job_matching_service import (
            compute_tier_with_job_matching,
        )

        trace = {
            "path": "A",
            "input_query_context": copy.deepcopy(query_context),
            "company_results": [],
        }

        # Run Path A
        companies_copy = copy.deepcopy(companies)
        result = await compute_tier_with_job_matching(
            companies=companies_copy,
            query_context=query_context,
            client=self.supabase_client,
            thread_id=thread_id
        )

        # Extract per-company results
        for company in result:
            company_id = company.get("company_id") or company.get("id")
            trace["company_results"].append({
                "company_id": company_id,
                "company_name": company.get("name"),
                "tier": company.get("tier"),
                "tier_reason": company.get("tier_reason"),
                "matching_job_count": company.get("matching_job_count", 0),
                "matching_jobs": [
                    {
                        "job_id": j.get("id") or j.get("job_id"),
                        "title": j.get("title"),
                        "location": j.get("location"),
                        "career_level": j.get("career_level"),
                    }
                    for j in (company.get("matching_jobs") or [])
                ],
                "has_matching_jobs": company.get("has_matching_jobs", False),
            })

        return trace

    async def trace_path_b(
        self,
        companies: List[Dict],
        query_context: Dict[str, Any],
        explicit_fields: set,
        user_profile: Optional[Dict],
        mode: str,
        thread_id: str
    ) -> Dict[str, Any]:
        """
        Trace Path B job discovery and tier assignment.
        Returns detailed trace information.
        """
        from services.tiering.company_tiering_service import CompanyTieringService
        from services.search.job_matching_service import sort_by_tier_then_score

        trace = {
            "path": "B",
            "input_matching_context": {},
            "input_explicit_fields": list(explicit_fields),
            "company_results": [],
        }

        # Build MatchingContext
        matching_context = {
            "origin": mode,
            "query": query_context.get("search_query") or query_context.get("target_industry"),
            "intent": "search",
            "filters": {
                "target_role": query_context.get("target_role"),
                "target_industry": query_context.get("target_industry"),
                "location": query_context.get("location"),
                "skills": query_context.get("skills"),
                "career_level": query_context.get("career_level"),
                "visa_sponsorship": query_context.get("visa_sponsorship"),
                "work_env_type": query_context.get("work_env_type"),
                "languages": query_context.get("languages"),
            },
            "user_profile": user_profile,
        }
        trace["input_matching_context"] = copy.deepcopy(matching_context)

        # Run Path B
        companies_copy = copy.deepcopy(companies)
        tiering_service = CompanyTieringService()
        result = await tiering_service.compute_company_tiers(
            companies=companies_copy,
            matching_context=matching_context,
            explicit_fields=explicit_fields,
            max_companies=len(companies_copy)
        )

        # Extract per-company results
        for company in result:
            company_id = company.get("company_id") or company.get("id")
            trace["company_results"].append({
                "company_id": company_id,
                "company_name": company.get("name"),
                "tier": company.get("tier"),
                "tier_reason": company.get("tier_reason"),
                "matching_job_count": company.get("matching_job_count", 0),
                "matching_jobs": [
                    {
                        "job_id": j.get("id") or j.get("job_id"),
                        "title": j.get("title"),
                        "location": j.get("location"),
                        "career_level": j.get("career_level"),
                    }
                    for j in (company.get("matching_jobs") or [])
                ],
                "has_matching_jobs": company.get("has_matching_jobs", False),
            })

        return trace

    def compare_traces(
        self,
        trace_a: Dict,
        trace_b: Dict,
        case_id: str
    ) -> Dict[str, Any]:
        """Compare traces and identify divergence points."""

        comparison = {
            "case_id": case_id,
            "divergences": [],
            "classification": None,
            "summary": "",
        }

        # Build lookup maps
        a_by_id = {c["company_id"]: c for c in trace_a["company_results"]}
        b_by_id = {c["company_id"]: c for c in trace_b["company_results"]}

        for company_id in set(a_by_id.keys()) | set(b_by_id.keys()):
            a_result = a_by_id.get(company_id, {})
            b_result = b_by_id.get(company_id, {})

            tier_a = a_result.get("tier", "?")
            tier_b = b_result.get("tier", "?")

            if tier_a != tier_b:
                # Analyze divergence
                jobs_a = set(j["job_id"] for j in a_result.get("matching_jobs", []) if j.get("job_id"))
                jobs_b = set(j["job_id"] for j in b_result.get("matching_jobs", []) if j.get("job_id"))

                only_in_a = jobs_a - jobs_b
                only_in_b = jobs_b - jobs_a
                common = jobs_a & jobs_b

                divergence = {
                    "company_id": company_id,
                    "company_name": a_result.get("company_name") or b_result.get("company_name"),
                    "tier_a": tier_a,
                    "tier_b": tier_b,
                    "tier_reason_a": a_result.get("tier_reason"),
                    "tier_reason_b": b_result.get("tier_reason"),
                    "jobs_count_a": len(jobs_a),
                    "jobs_count_b": len(jobs_b),
                    "jobs_only_in_a": list(only_in_a),
                    "jobs_only_in_b": list(only_in_b),
                    "jobs_common": list(common),
                    "divergence_point": self._identify_divergence_point(
                        tier_a, tier_b, jobs_a, jobs_b, a_result, b_result
                    ),
                }
                comparison["divergences"].append(divergence)

        return comparison

    def _identify_divergence_point(
        self,
        tier_a: str,
        tier_b: str,
        jobs_a: set,
        jobs_b: set,
        result_a: Dict,
        result_b: Dict
    ) -> str:
        """Identify where the paths diverge."""

        # Case 1: Path B finds jobs, Path A doesn't
        if len(jobs_b) > 0 and len(jobs_a) == 0:
            return "JOB_DISCOVERY: Path B finds jobs that Path A misses"

        # Case 2: Path A finds jobs, Path B doesn't
        if len(jobs_a) > 0 and len(jobs_b) == 0:
            return "JOB_DISCOVERY: Path A finds jobs that Path B misses"

        # Case 3: Both find jobs but different sets
        if jobs_a != jobs_b:
            only_in_b = jobs_b - jobs_a
            only_in_a = jobs_a - jobs_b
            if only_in_b and not only_in_a:
                return "JOB_FILTER: Path B includes jobs that Path A filters out"
            if only_in_a and not only_in_b:
                return "JOB_FILTER: Path A includes jobs that Path B filters out"
            return "JOB_FILTER: Different job filtering criteria"

        # Case 4: Same jobs but different tiers
        if jobs_a == jobs_b and tier_a != tier_b:
            return "TIER_ASSIGNMENT: Same jobs, different tier logic"

        # Case 5: No jobs, different tiers
        if len(jobs_a) == 0 and len(jobs_b) == 0:
            return "FALLBACK: Both have no jobs, different fallback logic"

        return "UNKNOWN"


async def run_diagnosis():
    """Run diagnosis on representative cases."""

    print("\n" + "=" * 70)
    print("TIER MISMATCH DIAGNOSIS REPORT")
    print("=" * 70)
    print(f"Generated: {datetime.utcnow().isoformat()}")
    print()

    tracer = JobDiscoveryTracer()
    await tracer.init()

    # Fetch companies
    companies = await tracer.fetch_companies(count=50)
    print(f"Fetched {len(companies)} companies for testing")

    # Define test cases with different query contexts
    test_cases = [
        # Case 1: Industry-focused query (no role)
        {
            "id": "case_01_industry_only",
            "description": "Industry-focused query without role criteria",
            "query_context": {
                "target_industry": "fintech",
                "_explicit_fields": ["target_industry"],
                "_mode": "chat",
            },
            "explicit_fields": {"target_industry"},
            "mode": "chat",
        },
        # Case 2: Role + Industry
        {
            "id": "case_02_role_industry",
            "description": "Role + Industry combination",
            "query_context": {
                "target_role": "software engineer",
                "target_industry": "fintech",
                "_explicit_fields": ["target_role", "target_industry"],
                "_mode": "chat",
            },
            "explicit_fields": {"target_role", "target_industry"},
            "mode": "chat",
        },
        # Case 3: Location explicit
        {
            "id": "case_03_location_explicit",
            "description": "Location as explicit MUST constraint",
            "query_context": {
                "target_industry": "technology",
                "location": "London",
                "_explicit_fields": ["target_industry", "location"],
                "_mode": "browse",
            },
            "explicit_fields": {"target_industry", "location"},
            "mode": "browse",
        },
        # Case 4: Career level explicit
        {
            "id": "case_04_career_level",
            "description": "Career level as explicit constraint",
            "query_context": {
                "target_role": "data scientist",
                "career_level": "senior",
                "_explicit_fields": ["target_role", "career_level"],
                "_mode": "chat",
            },
            "explicit_fields": {"target_role", "career_level"},
            "mode": "chat",
        },
        # Case 5: No explicit fields (profile only)
        {
            "id": "case_05_no_explicit",
            "description": "No explicit fields - soft preferences only",
            "query_context": {
                "target_role": "product manager",
                "target_industry": "saas",
                "_explicit_fields": [],
                "_mode": "browse",
            },
            "explicit_fields": set(),
            "mode": "browse",
        },
        # Case 6: Visa sponsorship explicit
        {
            "id": "case_06_visa_explicit",
            "description": "Visa sponsorship as MUST constraint",
            "query_context": {
                "target_industry": "technology",
                "visa_sponsorship": True,
                "_explicit_fields": ["target_industry", "visa_sponsorship"],
                "_mode": "chat",
            },
            "explicit_fields": {"target_industry", "visa_sponsorship"},
            "mode": "chat",
        },
        # Case 7: Work arrangement explicit
        {
            "id": "case_07_work_env",
            "description": "Work environment as MUST constraint",
            "query_context": {
                "target_industry": "technology",
                "work_env_type": "remote",
                "_explicit_fields": ["target_industry", "work_env_type"],
                "_mode": "browse",
            },
            "explicit_fields": {"target_industry", "work_env_type"},
            "mode": "browse",
        },
        # Case 8: Multiple explicit fields
        {
            "id": "case_08_multi_explicit",
            "description": "Multiple MUST constraints",
            "query_context": {
                "target_role": "backend developer",
                "location": "Berlin",
                "career_level": "mid",
                "_explicit_fields": ["target_role", "location", "career_level"],
                "_mode": "chat",
            },
            "explicit_fields": {"target_role", "location", "career_level"},
            "mode": "chat",
        },
        # Case 9: Skills-based query
        {
            "id": "case_09_skills",
            "description": "Skills-based matching",
            "query_context": {
                "target_industry": "technology",
                "skills": ["python", "aws", "kubernetes"],
                "_explicit_fields": ["target_industry"],
                "_mode": "chat",
            },
            "explicit_fields": {"target_industry"},
            "mode": "chat",
        },
        # Case 10: Browse with minimal filters
        {
            "id": "case_10_browse_minimal",
            "description": "Browse with single industry filter",
            "query_context": {
                "target_industry": "healthtech",
                "_explicit_fields": ["target_industry"],
                "_mode": "browse",
            },
            "explicit_fields": {"target_industry"},
            "mode": "browse",
        },
    ]

    diagnosis_results = []

    for case in test_cases:
        print(f"\n--- {case['id']}: {case['description']} ---")

        # Trace both paths
        trace_a = await tracer.trace_path_a(
            companies=companies[:20],
            query_context=case["query_context"],
            thread_id=case["id"]
        )

        trace_b = await tracer.trace_path_b(
            companies=companies[:20],
            query_context=case["query_context"],
            explicit_fields=case["explicit_fields"],
            user_profile=None,
            mode=case["mode"],
            thread_id=case["id"]
        )

        # Compare
        comparison = tracer.compare_traces(trace_a, trace_b, case["id"])

        # Count divergences
        tier_mismatches = len(comparison["divergences"])

        if tier_mismatches == 0:
            print(f"  ✅ NO DIVERGENCE - Both paths agree")
        else:
            print(f"  ❌ {tier_mismatches} TIER MISMATCHES")

            for div in comparison["divergences"][:3]:
                print(f"     Company: {div['company_name']} ({div['company_id'][:8]}...)")
                print(f"       Path A: tier={div['tier_a']}, jobs={div['jobs_count_a']}")
                print(f"       Path B: tier={div['tier_b']}, jobs={div['jobs_count_b']}")
                print(f"       Divergence: {div['divergence_point']}")
                if div['jobs_only_in_b']:
                    print(f"       Jobs only in B: {len(div['jobs_only_in_b'])}")

        diagnosis_results.append({
            "case": case,
            "trace_a": trace_a,
            "trace_b": trace_b,
            "comparison": comparison,
        })

    # Analyze patterns
    print("\n" + "=" * 70)
    print("DIVERGENCE PATTERN ANALYSIS")
    print("=" * 70)

    divergence_points = {}
    all_divergences = []

    for result in diagnosis_results:
        for div in result["comparison"]["divergences"]:
            point = div["divergence_point"]
            divergence_points[point] = divergence_points.get(point, 0) + 1
            all_divergences.append(div)

    print("\nDivergence Point Distribution:")
    for point, count in sorted(divergence_points.items(), key=lambda x: -x[1]):
        print(f"  {count:3d} - {point}")

    # Classify divergences
    print("\n" + "=" * 70)
    print("CLASSIFICATION OF DIVERGENCES")
    print("=" * 70)

    # Analyze specific patterns
    b_finds_more = sum(1 for d in all_divergences if d["jobs_count_b"] > d["jobs_count_a"])
    a_finds_more = sum(1 for d in all_divergences if d["jobs_count_a"] > d["jobs_count_b"])
    same_jobs_diff_tier = sum(1 for d in all_divergences
                              if d["jobs_count_a"] == d["jobs_count_b"] and d["tier_a"] != d["tier_b"])

    print(f"\nJob Discovery Patterns:")
    print(f"  Path B finds more jobs: {b_finds_more}")
    print(f"  Path A finds more jobs: {a_finds_more}")
    print(f"  Same jobs, different tier: {same_jobs_diff_tier}")

    # Detailed classification
    print("\n" + "-" * 70)
    print("DETAILED DIVERGENCE CLASSIFICATION")
    print("-" * 70)

    for i, div in enumerate(all_divergences[:10], 1):
        print(f"\n[{i}] {div['company_name']}")
        print(f"    Tier: A={div['tier_a']} vs B={div['tier_b']}")
        print(f"    Jobs: A={div['jobs_count_a']} vs B={div['jobs_count_b']}")
        print(f"    Reason A: {div['tier_reason_a']}")
        print(f"    Reason B: {div['tier_reason_b']}")
        print(f"    Point: {div['divergence_point']}")

        # Classification logic
        if div["jobs_count_b"] > div["jobs_count_a"] and div["tier_b"] < div["tier_a"]:
            # B finds more jobs and assigns better tier
            classification = "INVESTIGATE: Path B finds more jobs - check if B is more inclusive or A has bug"
        elif div["jobs_count_a"] > div["jobs_count_b"]:
            classification = "INVESTIGATE: Path A finds more jobs - check if A is more inclusive or B has bug"
        elif div["jobs_count_a"] == div["jobs_count_b"] == 0:
            classification = "FALLBACK_LOGIC: Both have no jobs but different tier assignment"
        else:
            classification = "FILTER_DIFFERENCE: Different filtering criteria"

        print(f"    Classification: {classification}")

    # Save full report
    report_path = Path(__file__).parent / "reports" / f"diagnosis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    report_path.parent.mkdir(exist_ok=True)

    with open(report_path, "w") as f:
        json.dump({
            "generated_at": datetime.utcnow().isoformat(),
            "summary": {
                "total_cases": len(test_cases),
                "cases_with_divergence": sum(1 for r in diagnosis_results if r["comparison"]["divergences"]),
                "total_divergences": len(all_divergences),
                "divergence_points": divergence_points,
                "b_finds_more_jobs": b_finds_more,
                "a_finds_more_jobs": a_finds_more,
                "same_jobs_diff_tier": same_jobs_diff_tier,
            },
            "cases": [
                {
                    "case_id": r["case"]["id"],
                    "description": r["case"]["description"],
                    "explicit_fields": list(r["case"]["explicit_fields"]),
                    "divergences": r["comparison"]["divergences"],
                }
                for r in diagnosis_results
            ],
        }, f, indent=2, default=str)

    print(f"\n\nFull report saved to: {report_path}")

    print("\n" + "=" * 70)
    print("DIAGNOSIS SUMMARY")
    print("=" * 70)
    print(f"""
Total test cases: {len(test_cases)}
Cases with divergence: {sum(1 for r in diagnosis_results if r["comparison"]["divergences"])}
Total tier mismatches: {len(all_divergences)}

Primary divergence pattern: {"Path B finds more jobs" if b_finds_more > a_finds_more else "Mixed"}

NEXT STEPS:
1. Examine the job matching logic in both paths
2. Check if _explicit_fields is handled differently
3. Compare the HARD FILTER vs SOFT FILTER logic
4. Verify the point-based scoring thresholds
""")


if __name__ == "__main__":
    asyncio.run(run_diagnosis())
