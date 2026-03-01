"""
Coverage stats audit — prints taxonomy/mapping coverage for manual
inspection in CI logs and local runs.

No hard thresholds enforced; only basic sanity checks that node
counts are non-zero. Extend with thresholds later as needed.
"""

import pytest

from core.knowledge_graph import get_knowledge_graph, compute_coverage_stats


@pytest.fixture(scope="module")
def kg():
    return get_knowledge_graph()


@pytest.fixture(scope="module")
def stats(kg):
    return compute_coverage_stats(kg)


class TestCoverageStatsReport:
    """Run coverage audit and print results for inspection."""

    def test_coverage_stats_report(self, stats):
        """Print full coverage stats and verify non-zero node counts."""
        print("\n=== Coverage Stats ===")
        for section, values in stats.items():
            if isinstance(values, dict):
                print(f"\n  {section}:")
                for k, v in values.items():
                    print(f"    {k}: {v}")
            else:
                print(f"  {section}: {values}")

        # Basic sanity — every taxonomy type must have at least one node
        assert stats["counts"]["total_professions"] > 0
        assert stats["counts"]["total_industries"] > 0
        assert stats["counts"]["total_education_fields"] > 0
        assert stats["counts"]["total_skills"] > 0

    def test_percentages_are_valid(self, stats):
        """All percentage values must be in [0.0, 100.0]."""
        for section in (
            "profession_coverage",
            "industry_coverage",
            "education_coverage",
            "skill_coverage",
        ):
            for key, value in stats[section].items():
                if key.endswith("_pct"):
                    assert 0.0 <= value <= 100.0, (
                        f"{section}.{key} = {value} is out of range"
                    )

    def test_counts_do_not_exceed_totals(self, stats):
        """Coverage counts must not exceed their category totals."""
        c = stats["counts"]

        for key, value in stats["profession_coverage"].items():
            if key.endswith("_count"):
                assert value <= c["total_professions"], (
                    f"profession_coverage.{key} ({value}) > "
                    f"total_professions ({c['total_professions']})"
                )

        for key, value in stats["industry_coverage"].items():
            if key.endswith("_count"):
                assert value <= c["total_industries"], (
                    f"industry_coverage.{key} ({value}) > "
                    f"total_industries ({c['total_industries']})"
                )

        for key, value in stats["education_coverage"].items():
            if key.endswith("_count"):
                assert value <= c["total_education_fields"], (
                    f"education_coverage.{key} ({value}) > "
                    f"total_education_fields ({c['total_education_fields']})"
                )

        for key, value in stats["skill_coverage"].items():
            if key.endswith("_count"):
                assert value <= c["total_skills"], (
                    f"skill_coverage.{key} ({value}) > "
                    f"total_skills ({c['total_skills']})"
                )
