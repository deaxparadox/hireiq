"""Audit fix #3 — salary benchmark on the persona market view.

Background — _compute_market_signals_live computed activity / employers
/ fill_speed but had no salary aggregation. The audit found "no query
against jobs.salary_min_usd / salary_max_usd exists anywhere"; the
ranker's salary_match signal was the only consumer of those columns.
Users had no salary benchmark surfaced on the persona page.

Fix: aggregate p25/p50/p75 of midpoint(salary_min_usd, salary_max_usd)
from the same job pull that powers hiring signals — no new DB
round-trip. Reports None when the priced-job sample is below the
audit-prescribed minimum so we don't quote a misleading median.

These tests pin:
1. The percentile helper handles min+max midpoint, min-only, max-only,
   and skips both-null jobs.
2. Below the minimum sample size, the helper returns None values.
3. p25 ≤ p50 ≤ p75 always.
4. The MarketViewItem schema exposes the salary fields.
"""

from services.hiring_signals_service import (
    _SALARY_MIN_SAMPLE,
    _aggregate_salary_percentiles,
)


# ---------------------------------------------------------------------------
# Helper invariants
# ---------------------------------------------------------------------------


def test_below_min_sample_returns_none_values():
    """Fewer than _SALARY_MIN_SAMPLE priced jobs → None percentiles."""
    jobs = [{"salary_min_usd": 100000, "salary_max_usd": 120000}] * (_SALARY_MIN_SAMPLE - 1)
    p25, p50, p75, n = _aggregate_salary_percentiles(jobs)
    assert (p25, p50, p75) == (None, None, None)
    assert n == _SALARY_MIN_SAMPLE - 1


def test_no_priced_jobs_returns_none():
    jobs = [
        {"salary_min_usd": None, "salary_max_usd": None},
        {"salary_min_usd": None, "salary_max_usd": None},
    ]
    p25, p50, p75, n = _aggregate_salary_percentiles(jobs)
    assert (p25, p50, p75) == (None, None, None)
    assert n == 0


def test_quartile_ordering_invariant():
    """p25 ≤ p50 ≤ p75 must always hold."""
    jobs = [
        {"salary_min_usd": 50000, "salary_max_usd": 70000},
        {"salary_min_usd": 60000, "salary_max_usd": 80000},
        {"salary_min_usd": 80000, "salary_max_usd": 100000},
        {"salary_min_usd": 100000, "salary_max_usd": 130000},
        {"salary_min_usd": 150000, "salary_max_usd": 200000},
        {"salary_min_usd": 200000, "salary_max_usd": 250000},
    ]
    p25, p50, p75, n = _aggregate_salary_percentiles(jobs)
    assert n == 6
    assert p25 is not None and p50 is not None and p75 is not None
    assert p25 <= p50 <= p75


def test_uses_midpoint_when_both_min_and_max_present():
    """Per-job sample = (min + max) / 2 when both sides present."""
    # 5 identical jobs all midpoint 100k
    jobs = [{"salary_min_usd": 90000, "salary_max_usd": 110000}] * 5
    p25, p50, p75, n = _aggregate_salary_percentiles(jobs)
    assert n == 5
    # All samples equal → all percentiles equal the midpoint
    assert p25 == p50 == p75 == 100000


def test_falls_back_to_min_or_max_alone_when_one_side_missing():
    """salary_max_usd present but salary_min_usd None → use the max."""
    jobs = [
        {"salary_min_usd": None, "salary_max_usd": 100000},
        {"salary_min_usd": None, "salary_max_usd": 100000},
        {"salary_min_usd": None, "salary_max_usd": 100000},
        {"salary_min_usd": None, "salary_max_usd": 100000},
        {"salary_min_usd": None, "salary_max_usd": 100000},
    ]
    p25, p50, p75, n = _aggregate_salary_percentiles(jobs)
    assert n == 5
    # All samples 100k → all percentiles 100k
    assert p25 == p50 == p75 == 100000


def test_skips_zero_or_negative_salaries():
    """Bad data (0 or negative) must be filtered out, not averaged in."""
    jobs = (
        [{"salary_min_usd": 0, "salary_max_usd": 0}] * 3  # discarded
        + [{"salary_min_usd": -5, "salary_max_usd": -10}] * 2  # discarded
        + [{"salary_min_usd": 100000, "salary_max_usd": 120000}] * 5  # kept
    )
    p25, p50, p75, n = _aggregate_salary_percentiles(jobs)
    assert n == 5  # only the priced ones counted
    assert p50 == 110000


def test_handles_non_numeric_values_gracefully():
    """A corrupt string in salary_min_usd must not crash the helper."""
    jobs = [
        {"salary_min_usd": "bad", "salary_max_usd": 100000},
        {"salary_min_usd": 80000, "salary_max_usd": 120000},
        {"salary_min_usd": 90000, "salary_max_usd": 110000},
        {"salary_min_usd": 95000, "salary_max_usd": 115000},
        {"salary_min_usd": 100000, "salary_max_usd": 120000},
    ]
    p25, p50, p75, n = _aggregate_salary_percentiles(jobs)
    # First job's min is bad but max=100k is usable → 5 priced samples.
    assert n == 5
    assert p25 is not None and p50 is not None and p75 is not None


# ---------------------------------------------------------------------------
# Schema invariant
# ---------------------------------------------------------------------------


def test_market_view_item_exposes_salary_fields():
    """The persona MarketViewItem must accept the salary fields so the
    portfolio service can populate them without raising."""
    from models.portfolio_schemas import MarketViewItem

    item = MarketViewItem(
        industry_key="information",
        industry_name="Information & Technology",
        activity="active_hiring",
        opportunity_label="sweet_spot",
        market_hint="Strong hiring with reasonable competition.",
        salary_p25_usd=80000,
        salary_p50_usd=110000,
        salary_p75_usd=140000,
        salary_sample_size=42,
    )
    assert item.salary_p25_usd == 80000
    assert item.salary_p50_usd == 110000
    assert item.salary_p75_usd == 140000
    assert item.salary_sample_size == 42


def test_market_view_item_salary_fields_default_to_none():
    """Backward compat — older callers building MarketViewItem without
    salary fields should still construct cleanly with None defaults."""
    from models.portfolio_schemas import MarketViewItem

    item = MarketViewItem(
        industry_key="x",
        industry_name="X",
        activity="no_data",
        opportunity_label="no_data",
        market_hint="No data yet.",
    )
    assert item.salary_p25_usd is None
    assert item.salary_p50_usd is None
    assert item.salary_p75_usd is None
    assert item.salary_sample_size == 0


def test_min_sample_constant_is_five():
    """Audit-prescribed minimum sample to publish a benchmark.
    Pinning so a future bump is intentional (with a test diff)."""
    assert _SALARY_MIN_SAMPLE == 5
