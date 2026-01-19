# backend/tests/validation/harness_runner.py
"""
Harness Runner for Tiering Validation

Executes both Path A and Path B on the same inputs and collects results
for comparison. Ensures:
- Deep copy of inputs (G4: zero mutation)
- Independent execution
- Performance timing
- State isolation

Usage:
    runner = HarnessRunner()
    results = await runner.run(inputs)
"""

import asyncio
import copy
import time
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from tests.validation.traffic_generator import SyntheticInput

logger = logging.getLogger(__name__)


@dataclass
class PathResult:
    """Result from executing one path."""
    path_name: str  # "A" or "B"
    input_id: str

    # Output
    companies: List[Dict[str, Any]] = field(default_factory=list)
    tier_distribution: Dict[str, int] = field(default_factory=dict)

    # Performance
    latency_ms: float = 0.0

    # Errors
    success: bool = True
    error: Optional[str] = None

    # State mutation check
    input_hash_before: str = ""
    input_hash_after: str = ""
    mutation_detected: bool = False


@dataclass
class ComparisonResult:
    """Result from comparing Path A and Path B."""
    input_id: str
    input_type: str
    mode: str

    # Path results
    path_a: PathResult = None
    path_b: PathResult = None

    # Comparison
    tiers_match: bool = True
    jobs_match: bool = True
    diffs: List[str] = field(default_factory=list)

    # Performance comparison
    latency_diff_ms: float = 0.0  # B - A (negative = B faster)
    latency_ratio: float = 1.0   # B / A (< 1 = B faster)

    # Metadata
    timestamp: str = ""


def _hash_input(inp: Dict[str, Any]) -> str:
    """Create deterministic hash of input for mutation detection."""
    import hashlib
    import json
    # Sort keys for determinism
    serialized = json.dumps(inp, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode()).hexdigest()[:16]


def _extract_tier_map(companies: List[Dict]) -> Dict[str, str]:
    """Extract company_id -> tier mapping."""
    return {
        c.get("company_id") or c.get("id"): c.get("tier", "C")
        for c in companies
    }


def _extract_job_map(companies: List[Dict]) -> Dict[str, set]:
    """Extract company_id -> set of matching job IDs."""
    result = {}
    for c in companies:
        company_id = c.get("company_id") or c.get("id")
        jobs = c.get("matching_jobs", [])
        if isinstance(jobs, list):
            job_ids = {j.get("id") or j.get("job_id") for j in jobs if isinstance(j, dict)}
        else:
            job_ids = set()
        result[company_id] = job_ids
    return result


class HarnessRunner:
    """
    Runs both tiering paths on synthetic inputs and collects results.

    Ensures:
    - G4 compliance: Deep copy before each path execution
    - Independent execution: No shared state between runs
    - Performance tracking: Latency measurement for each path
    """

    def __init__(self):
        self._initialized = False

    async def _init_services(self):
        """Lazy initialization of services."""
        if self._initialized:
            return

        # Import services
        from graph.components.search.utils import get_supabase_client
        self.get_supabase_client = get_supabase_client

        self._initialized = True

    async def _run_path_a(
        self,
        companies: List[Dict],
        query_context: Dict[str, Any],
        thread_id: str
    ) -> Tuple[List[Dict], float]:
        """
        Execute Path A (job_matching_service).

        Returns: (tiered_companies, latency_ms)
        """
        from services.search.job_matching_service import (
            compute_tier_with_job_matching,
            validate_tiered_companies,
            sort_by_tier_then_score
        )

        supabase_client, _ = self.get_supabase_client()

        start = time.perf_counter()

        tiered = await compute_tier_with_job_matching(
            companies=companies,
            query_context=query_context,
            client=supabase_client,
            thread_id=thread_id
        )

        validate_tiered_companies(tiered)
        sorted_companies = sort_by_tier_then_score(tiered)

        latency_ms = (time.perf_counter() - start) * 1000

        return sorted_companies, latency_ms

    async def _run_path_b(
        self,
        companies: List[Dict],
        query_context: Dict[str, Any],
        explicit_fields: set,
        user_profile: Optional[Dict],
        mode: str,
        thread_id: str
    ) -> Tuple[List[Dict], float]:
        """
        Execute Path B (CompanyTieringService).

        Returns: (tiered_companies, latency_ms)
        """
        from services.tiering.company_tiering_service import CompanyTieringService
        from services.search.job_matching_service import (
            validate_tiered_companies,
            sort_by_tier_then_score
        )

        # Build MatchingContext from query_context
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

        start = time.perf_counter()

        tiering_service = CompanyTieringService()
        tiered = await tiering_service.compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            explicit_fields=explicit_fields,
            max_companies=len(companies)
        )

        validate_tiered_companies(tiered)
        sorted_companies = sort_by_tier_then_score(tiered)

        latency_ms = (time.perf_counter() - start) * 1000

        return sorted_companies, latency_ms

    async def _fetch_companies_for_input(
        self,
        synthetic_input: SyntheticInput
    ) -> List[Dict]:
        """
        Fetch real companies from database for the given input.

        Uses direct Supabase query to get a mix of companies for tiering validation.
        We fetch companies randomly to ensure diverse test coverage.
        """
        supabase_client, error = self.get_supabase_client()
        if not supabase_client:
            logger.warning(f"Supabase client unavailable: {error}")
            return []

        try:
            # Fetch companies - use the input's seed for deterministic selection
            # Get more companies and select a subset based on input ID
            response = supabase_client.table("companies").select("*").limit(100).execute()

            if not response.data:
                return []

            # Use input ID hash to deterministically select 15-20 companies
            import hashlib
            hash_val = int(hashlib.md5(synthetic_input.id.encode()).hexdigest(), 16)
            companies = response.data

            # Deterministically shuffle using hash
            shuffled = sorted(companies, key=lambda c: hash_val ^ hash(c.get("id", "")))

            return shuffled[:20]

        except Exception as e:
            logger.warning(f"Company fetch failed for {synthetic_input.id}: {e}")
            return []

    async def run_single(self, synthetic_input: SyntheticInput) -> ComparisonResult:
        """
        Run both paths on a single input and compare results.
        """
        await self._init_services()

        thread_id = f"harness_{synthetic_input.id}"
        timestamp = datetime.utcnow().isoformat()

        # Fetch real companies
        companies = await self._fetch_companies_for_input(synthetic_input)

        if not companies:
            return ComparisonResult(
                input_id=synthetic_input.id,
                input_type=synthetic_input.input_type.value,
                mode=synthetic_input.mode,
                diffs=["NO_COMPANIES: Could not fetch companies for this input"],
                timestamp=timestamp,
            )

        # Build query_context
        # PARITY FIX: Merge user_profile into query_context so Path A sees the same
        # criteria as Path B. Path B uses user_profile as fallback for missing fields,
        # so Path A needs the same data in query_context.
        user_profile = synthetic_input.user_profile or {}
        query_context = {
            **synthetic_input.raw_fields,
            "_explicit_fields": list(synthetic_input.explicit_fields),
            "_mode": synthetic_input.mode,
            # Merge profile fields as fallback (same as Path B behavior)
            "target_role": synthetic_input.raw_fields.get("target_role") or user_profile.get("target_role"),
            "career_level": synthetic_input.raw_fields.get("career_level") or user_profile.get("career_level"),
            # SCHEMA: user_profiles.resume_skills contains user's skills (NOT "skills")
            "skills": synthetic_input.raw_fields.get("skills") or user_profile.get("resume_skills"),
            # SCHEMA: user_profiles.working_language_pref (NOT "working_languages")
            "languages": synthetic_input.raw_fields.get("languages") or user_profile.get("working_language_pref"),
            "visa_sponsorship": synthetic_input.raw_fields.get("visa_sponsorship") or user_profile.get("visa_sponsorship_required"),
            "work_env_type": synthetic_input.raw_fields.get("work_env_type") or user_profile.get("work_env_type"),
            # SCHEMA: user_profiles.target_location (NOT "location")
            "location": synthetic_input.raw_fields.get("location") or user_profile.get("target_location"),
        }

        # =====================================================================
        # PATH A EXECUTION
        # =====================================================================
        companies_a = copy.deepcopy(companies)
        query_context_a = copy.deepcopy(query_context)
        hash_before_a = _hash_input({"companies": companies_a, "context": query_context_a})

        path_a_result = PathResult(path_name="A", input_id=synthetic_input.id)
        path_a_result.input_hash_before = hash_before_a

        try:
            path_a_result.companies, path_a_result.latency_ms = await self._run_path_a(
                companies=companies_a,
                query_context=query_context_a,
                thread_id=f"{thread_id}_A"
            )
            path_a_result.tier_distribution = {
                "A": sum(1 for c in path_a_result.companies if c.get("tier") == "A"),
                "B": sum(1 for c in path_a_result.companies if c.get("tier") == "B"),
                "C": sum(1 for c in path_a_result.companies if c.get("tier") == "C"),
            }
        except Exception as e:
            path_a_result.success = False
            path_a_result.error = str(e)

        hash_after_a = _hash_input({"companies": companies_a, "context": query_context_a})
        path_a_result.input_hash_after = hash_after_a
        path_a_result.mutation_detected = hash_before_a != hash_after_a

        # =====================================================================
        # PATH B EXECUTION
        # =====================================================================
        companies_b = copy.deepcopy(companies)
        query_context_b = copy.deepcopy(query_context)
        hash_before_b = _hash_input({"companies": companies_b, "context": query_context_b})

        path_b_result = PathResult(path_name="B", input_id=synthetic_input.id)
        path_b_result.input_hash_before = hash_before_b

        try:
            path_b_result.companies, path_b_result.latency_ms = await self._run_path_b(
                companies=companies_b,
                query_context=query_context_b,
                explicit_fields=synthetic_input.explicit_fields,
                user_profile=synthetic_input.user_profile,
                mode=synthetic_input.mode,
                thread_id=f"{thread_id}_B"
            )
            path_b_result.tier_distribution = {
                "A": sum(1 for c in path_b_result.companies if c.get("tier") == "A"),
                "B": sum(1 for c in path_b_result.companies if c.get("tier") == "B"),
                "C": sum(1 for c in path_b_result.companies if c.get("tier") == "C"),
            }
        except Exception as e:
            path_b_result.success = False
            path_b_result.error = str(e)

        hash_after_b = _hash_input({"companies": companies_b, "context": query_context_b})
        path_b_result.input_hash_after = hash_after_b
        path_b_result.mutation_detected = hash_before_b != hash_after_b

        # =====================================================================
        # COMPARISON
        # =====================================================================
        comparison = ComparisonResult(
            input_id=synthetic_input.id,
            input_type=synthetic_input.input_type.value,
            mode=synthetic_input.mode,
            path_a=path_a_result,
            path_b=path_b_result,
            timestamp=timestamp,
        )

        # Check for errors
        if not path_a_result.success:
            comparison.diffs.append(f"PATH_A_ERROR: {path_a_result.error}")
        if not path_b_result.success:
            comparison.diffs.append(f"PATH_B_ERROR: {path_b_result.error}")

        # Check for mutations
        # NOTE: Per G4, only Path B (shadow) must not mutate. Path A (authority) can mutate.
        # MUTATION_A is informational only, not a parity failure.
        if path_a_result.mutation_detected:
            comparison.diffs.append("MUTATION_A_INFO: Path A mutated input (expected - authority path)")
        if path_b_result.mutation_detected:
            comparison.diffs.append("MUTATION_B: Path B mutated input (G4 VIOLATION)")

        # Compare tiers
        if path_a_result.success and path_b_result.success:
            tier_map_a = _extract_tier_map(path_a_result.companies)
            tier_map_b = _extract_tier_map(path_b_result.companies)

            for company_id in set(tier_map_a.keys()) | set(tier_map_b.keys()):
                tier_a = tier_map_a.get(company_id)
                tier_b = tier_map_b.get(company_id)

                if tier_a != tier_b:
                    comparison.tiers_match = False
                    comparison.diffs.append(f"TIER_MISMATCH: {company_id} A={tier_a} B={tier_b}")

            # Compare matching jobs
            job_map_a = _extract_job_map(path_a_result.companies)
            job_map_b = _extract_job_map(path_b_result.companies)

            for company_id in set(job_map_a.keys()) | set(job_map_b.keys()):
                jobs_a = job_map_a.get(company_id, set())
                jobs_b = job_map_b.get(company_id, set())

                if jobs_a != jobs_b:
                    comparison.jobs_match = False
                    only_in_a = jobs_a - jobs_b
                    only_in_b = jobs_b - jobs_a
                    if only_in_a or only_in_b:
                        comparison.diffs.append(
                            f"JOB_MISMATCH: {company_id} only_in_A={len(only_in_a)} only_in_B={len(only_in_b)}"
                        )

        # Performance comparison
        if path_a_result.latency_ms > 0 and path_b_result.latency_ms > 0:
            comparison.latency_diff_ms = path_b_result.latency_ms - path_a_result.latency_ms
            comparison.latency_ratio = path_b_result.latency_ms / path_a_result.latency_ms

        return comparison

    async def run(
        self,
        inputs: List[SyntheticInput],
        concurrency: int = 5,
        progress_callback=None
    ) -> List[ComparisonResult]:
        """
        Run both paths on all inputs with controlled concurrency.

        Args:
            inputs: List of synthetic inputs
            concurrency: Max concurrent executions
            progress_callback: Optional callback(completed, total)
        """
        await self._init_services()

        results = []
        semaphore = asyncio.Semaphore(concurrency)
        completed = 0

        async def run_with_semaphore(inp: SyntheticInput) -> ComparisonResult:
            nonlocal completed
            async with semaphore:
                result = await self.run_single(inp)
                completed += 1
                if progress_callback:
                    progress_callback(completed, len(inputs))
                return result

        tasks = [run_with_semaphore(inp) for inp in inputs]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Convert exceptions to error results
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                final_results.append(ComparisonResult(
                    input_id=inputs[i].id,
                    input_type=inputs[i].input_type.value,
                    mode=inputs[i].mode,
                    diffs=[f"EXECUTION_ERROR: {str(result)}"],
                    timestamp=datetime.utcnow().isoformat(),
                ))
            else:
                final_results.append(result)

        return final_results


if __name__ == "__main__":
    # Quick test
    import asyncio
    from tests.validation.traffic_generator import TrafficGenerator

    async def test():
        generator = TrafficGenerator(seed=42)
        inputs = generator.generate(count=5)

        runner = HarnessRunner()

        def progress(done, total):
            print(f"Progress: {done}/{total}")

        results = await runner.run(inputs, concurrency=2, progress_callback=progress)

        print(f"\nResults: {len(results)}")
        for r in results:
            status = "PASS" if not r.diffs else "DIFF"
            print(f"  {r.input_id}: {status} ({len(r.diffs)} diffs)")

    asyncio.run(test())
