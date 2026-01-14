# backend/tests/validation/diff_reporter.py
"""
Diff Reporter for Tiering Validation

Produces structured reports from comparison results:
- Summary statistics
- Detailed diffs with categorization
- Performance metrics
- Pass/fail determination

Usage:
    reporter = DiffReporter(results)
    report = reporter.generate_report()
    reporter.save_report(report, "validation_report.json")
"""

import json
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
from datetime import datetime
from collections import Counter

from tests.validation.harness_runner import ComparisonResult


@dataclass
class DiffCategory:
    """Categorized diff with examples."""
    category: str
    count: int
    description: str
    examples: List[str] = field(default_factory=list)
    is_critical: bool = False


@dataclass
class PerformanceMetrics:
    """Performance comparison metrics."""
    path_a_avg_ms: float = 0.0
    path_a_p50_ms: float = 0.0
    path_a_p95_ms: float = 0.0
    path_a_p99_ms: float = 0.0

    path_b_avg_ms: float = 0.0
    path_b_p50_ms: float = 0.0
    path_b_p95_ms: float = 0.0
    path_b_p99_ms: float = 0.0

    avg_diff_ms: float = 0.0
    avg_ratio: float = 1.0
    regression_detected: bool = False
    regression_threshold: float = 1.2  # 20% slower = regression


@dataclass
class ValidationReport:
    """Complete validation report."""
    # Metadata
    generated_at: str = ""
    seed: int = 0
    total_inputs: int = 0

    # Summary
    passed: bool = True
    pass_rate: float = 0.0
    total_diffs: int = 0

    # Breakdown
    inputs_with_diffs: int = 0
    inputs_with_tier_mismatch: int = 0
    inputs_with_job_mismatch: int = 0
    inputs_with_mutations: int = 0
    inputs_with_errors: int = 0

    # By input type
    by_input_type: Dict[str, Dict[str, int]] = field(default_factory=dict)

    # Categorized diffs
    diff_categories: List[DiffCategory] = field(default_factory=list)

    # Performance
    performance: PerformanceMetrics = field(default_factory=PerformanceMetrics)

    # Detailed results (for debugging)
    failed_inputs: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "generated_at": self.generated_at,
            "seed": self.seed,
            "total_inputs": self.total_inputs,
            "passed": self.passed,
            "pass_rate": self.pass_rate,
            "total_diffs": self.total_diffs,
            "inputs_with_diffs": self.inputs_with_diffs,
            "inputs_with_tier_mismatch": self.inputs_with_tier_mismatch,
            "inputs_with_job_mismatch": self.inputs_with_job_mismatch,
            "inputs_with_mutations": self.inputs_with_mutations,
            "inputs_with_errors": self.inputs_with_errors,
            "by_input_type": self.by_input_type,
            "diff_categories": [asdict(c) for c in self.diff_categories],
            "performance": asdict(self.performance),
            "failed_inputs": self.failed_inputs,
        }


class DiffReporter:
    """
    Generates structured reports from comparison results.
    """

    # Diff categories with criticality
    DIFF_PATTERNS = {
        "TIER_MISMATCH": ("Tier assignment differs between paths", True),
        "JOB_MISMATCH": ("Matching jobs differ between paths", True),
        "MUTATION_A_INFO": ("Path A mutated input (expected - authority path)", False),  # Not critical per G4
        "MUTATION_B": ("Path B mutated input (G4 violation)", True),
        "PATH_A_ERROR": ("Path A execution failed", True),
        "PATH_B_ERROR": ("Path B execution failed", True),
        "EXECUTION_ERROR": ("Harness execution failed", False),
        "NO_COMPANIES": ("No companies fetched for input", False),
        "MISSING_IN_A": ("Company in B but not in A", True),
        "MISSING_IN_B": ("Company in A but not in B", True),
    }

    def __init__(self, results: List[ComparisonResult], seed: int = 0):
        self.results = results
        self.seed = seed

    def _percentile(self, values: List[float], p: float) -> float:
        """Calculate percentile."""
        if not values:
            return 0.0
        sorted_values = sorted(values)
        idx = int(len(sorted_values) * p / 100)
        return sorted_values[min(idx, len(sorted_values) - 1)]

    def _calculate_performance_metrics(self) -> PerformanceMetrics:
        """Calculate performance comparison metrics."""
        metrics = PerformanceMetrics()

        latencies_a = []
        latencies_b = []
        ratios = []
        diffs = []

        for result in self.results:
            if result.path_a and result.path_a.success and result.path_a.latency_ms > 0:
                latencies_a.append(result.path_a.latency_ms)
            if result.path_b and result.path_b.success and result.path_b.latency_ms > 0:
                latencies_b.append(result.path_b.latency_ms)
            if result.latency_ratio > 0:
                ratios.append(result.latency_ratio)
                diffs.append(result.latency_diff_ms)

        if latencies_a:
            metrics.path_a_avg_ms = sum(latencies_a) / len(latencies_a)
            metrics.path_a_p50_ms = self._percentile(latencies_a, 50)
            metrics.path_a_p95_ms = self._percentile(latencies_a, 95)
            metrics.path_a_p99_ms = self._percentile(latencies_a, 99)

        if latencies_b:
            metrics.path_b_avg_ms = sum(latencies_b) / len(latencies_b)
            metrics.path_b_p50_ms = self._percentile(latencies_b, 50)
            metrics.path_b_p95_ms = self._percentile(latencies_b, 95)
            metrics.path_b_p99_ms = self._percentile(latencies_b, 99)

        if ratios:
            metrics.avg_ratio = sum(ratios) / len(ratios)
            metrics.avg_diff_ms = sum(diffs) / len(diffs)
            # Regression if Path B is 20% slower on average
            metrics.regression_detected = metrics.avg_ratio > metrics.regression_threshold

        return metrics

    def _categorize_diffs(self) -> List[DiffCategory]:
        """Categorize all diffs by type."""
        diff_counter = Counter()
        diff_examples = {}

        for result in self.results:
            for diff in result.diffs:
                # Extract category from diff string
                category = diff.split(":")[0] if ":" in diff else "UNKNOWN"
                diff_counter[category] += 1

                if category not in diff_examples:
                    diff_examples[category] = []
                if len(diff_examples[category]) < 5:  # Keep up to 5 examples
                    diff_examples[category].append(f"{result.input_id}: {diff}")

        categories = []
        for category, count in diff_counter.most_common():
            description, is_critical = self.DIFF_PATTERNS.get(
                category, (f"Unknown diff type: {category}", False)
            )
            categories.append(DiffCategory(
                category=category,
                count=count,
                description=description,
                examples=diff_examples.get(category, []),
                is_critical=is_critical,
            ))

        return categories

    def _get_failed_inputs(self) -> List[Dict[str, Any]]:
        """Get detailed info for failed inputs."""
        failed = []

        for result in self.results:
            if result.diffs:
                failed.append({
                    "input_id": result.input_id,
                    "input_type": result.input_type,
                    "mode": result.mode,
                    "diffs": result.diffs,
                    "tiers_match": result.tiers_match,
                    "jobs_match": result.jobs_match,
                    "path_a_latency_ms": result.path_a.latency_ms if result.path_a else None,
                    "path_b_latency_ms": result.path_b.latency_ms if result.path_b else None,
                    "path_a_tier_dist": result.path_a.tier_distribution if result.path_a else None,
                    "path_b_tier_dist": result.path_b.tier_distribution if result.path_b else None,
                })

        return failed

    def _count_by_input_type(self) -> Dict[str, Dict[str, int]]:
        """Count results by input type."""
        by_type = {}

        for result in self.results:
            input_type = result.input_type
            if input_type not in by_type:
                by_type[input_type] = {"total": 0, "passed": 0, "failed": 0}

            by_type[input_type]["total"] += 1
            if result.diffs:
                by_type[input_type]["failed"] += 1
            else:
                by_type[input_type]["passed"] += 1

        return by_type

    def generate_report(self) -> ValidationReport:
        """Generate complete validation report."""
        report = ValidationReport(
            generated_at=datetime.utcnow().isoformat(),
            seed=self.seed,
            total_inputs=len(self.results),
        )

        # Count issues
        for result in self.results:
            if result.diffs:
                report.inputs_with_diffs += 1
                report.total_diffs += len(result.diffs)

            if not result.tiers_match:
                report.inputs_with_tier_mismatch += 1

            if not result.jobs_match:
                report.inputs_with_job_mismatch += 1

            # Check mutations
            if result.path_a and result.path_a.mutation_detected:
                report.inputs_with_mutations += 1
            if result.path_b and result.path_b.mutation_detected:
                report.inputs_with_mutations += 1

            # Check errors
            if any("ERROR" in d for d in result.diffs):
                report.inputs_with_errors += 1

        # Calculate pass rate
        passed_count = len(self.results) - report.inputs_with_diffs
        report.pass_rate = passed_count / len(self.results) if self.results else 0.0

        # Determine overall pass/fail
        # Pass requires: 100% pass rate, no mutations, no critical errors
        report.passed = (
            report.pass_rate == 1.0 and
            report.inputs_with_mutations == 0
        )

        # Categorize diffs
        report.diff_categories = self._categorize_diffs()

        # Check for critical diffs
        has_critical_diffs = any(c.is_critical and c.count > 0 for c in report.diff_categories)
        if has_critical_diffs:
            report.passed = False

        # Performance metrics
        report.performance = self._calculate_performance_metrics()
        if report.performance.regression_detected:
            report.passed = False

        # By input type
        report.by_input_type = self._count_by_input_type()

        # Failed inputs (limit to first 50)
        report.failed_inputs = self._get_failed_inputs()[:50]

        return report

    def save_report(self, report: ValidationReport, filepath: str):
        """Save report to JSON file."""
        with open(filepath, "w") as f:
            json.dump(report.to_dict(), f, indent=2)

    def print_summary(self, report: ValidationReport):
        """Print human-readable summary."""
        print("\n" + "=" * 70)
        print("TIERING VALIDATION REPORT")
        print("=" * 70)

        status = "✅ PASSED" if report.passed else "❌ FAILED"
        print(f"\nStatus: {status}")
        print(f"Generated: {report.generated_at}")
        print(f"Seed: {report.seed}")

        print(f"\n--- Summary ---")
        print(f"Total Inputs: {report.total_inputs}")
        print(f"Pass Rate: {report.pass_rate * 100:.1f}%")
        print(f"Inputs with Diffs: {report.inputs_with_diffs}")
        print(f"Total Diffs: {report.total_diffs}")

        if report.inputs_with_tier_mismatch:
            print(f"⚠️  Tier Mismatches: {report.inputs_with_tier_mismatch}")
        if report.inputs_with_job_mismatch:
            print(f"⚠️  Job Mismatches: {report.inputs_with_job_mismatch}")
        if report.inputs_with_mutations:
            print(f"🚨 Mutations Detected: {report.inputs_with_mutations}")
        if report.inputs_with_errors:
            print(f"❌ Errors: {report.inputs_with_errors}")

        print(f"\n--- By Input Type ---")
        for input_type, counts in report.by_input_type.items():
            status = "✅" if counts["failed"] == 0 else "❌"
            print(f"  {status} {input_type}: {counts['passed']}/{counts['total']} passed")

        if report.diff_categories:
            print(f"\n--- Diff Categories ---")
            for cat in report.diff_categories:
                icon = "🚨" if cat.is_critical else "⚠️"
                print(f"  {icon} {cat.category}: {cat.count} ({cat.description})")
                if cat.examples:
                    for ex in cat.examples[:2]:
                        print(f"      - {ex}")

        print(f"\n--- Performance ---")
        perf = report.performance
        print(f"  Path A avg: {perf.path_a_avg_ms:.1f}ms (p50={perf.path_a_p50_ms:.1f}, p95={perf.path_a_p95_ms:.1f})")
        print(f"  Path B avg: {perf.path_b_avg_ms:.1f}ms (p50={perf.path_b_p50_ms:.1f}, p95={perf.path_b_p95_ms:.1f})")
        print(f"  Avg Ratio (B/A): {perf.avg_ratio:.2f}x")
        if perf.regression_detected:
            print(f"  🚨 PERFORMANCE REGRESSION DETECTED (>{perf.regression_threshold}x threshold)")

        print("\n" + "=" * 70)

        if not report.passed:
            print("\n❌ VALIDATION FAILED - Do NOT proceed with Step 5 (Canonicalize)")
            print("   Fix the issues above and re-run validation.\n")
        else:
            print("\n✅ VALIDATION PASSED - Safe to proceed with Step 5 (Canonicalize)")
            print("   Both paths produce identical results with no regressions.\n")


if __name__ == "__main__":
    # Quick test with mock data
    from tests.validation.harness_runner import ComparisonResult, PathResult

    mock_results = [
        ComparisonResult(
            input_id="test_1",
            input_type="chat_single",
            mode="chat",
            tiers_match=True,
            jobs_match=True,
            diffs=[],
            path_a=PathResult(path_name="A", input_id="test_1", latency_ms=50.0),
            path_b=PathResult(path_name="B", input_id="test_1", latency_ms=55.0),
            latency_ratio=1.1,
        ),
        ComparisonResult(
            input_id="test_2",
            input_type="browse_single",
            mode="browse",
            tiers_match=False,
            jobs_match=True,
            diffs=["TIER_MISMATCH: company_1 A=A B=B"],
            path_a=PathResult(path_name="A", input_id="test_2", latency_ms=45.0),
            path_b=PathResult(path_name="B", input_id="test_2", latency_ms=48.0),
            latency_ratio=1.07,
        ),
    ]

    reporter = DiffReporter(mock_results, seed=42)
    report = reporter.generate_report()
    reporter.print_summary(report)
