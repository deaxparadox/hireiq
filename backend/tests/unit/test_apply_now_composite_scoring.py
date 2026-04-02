"""Unit tests for Sprint 3b Story 2 Apply Now composite scoring."""

from types import SimpleNamespace

from services.tiering.apply_now_composite_scoring import (
    compute_apply_now_composite_score,
    _role_match_component_for_job,
    _freshness_component,
    _company_size_bonus_points,
    _seniority_penalty_points,
    _remote_preference_bonus_points,
    _salary_match_bonus_points,
)


def _mv_item(key: str, label: str) -> SimpleNamespace:
    return SimpleNamespace(
        industry_key=key,
        industry_name=key,
        opportunity_label=label,
    )


def test_insufficient_data_all_nulls_returns_zero():
    company = {
        "name": "Acme",
        "tier": "A",
        "has_matching_jobs": True,
        "jobs_by_class": {"A": [], "B": []},
    }
    score, br = compute_apply_now_composite_score(
        company,
        {},
        {},
        None,
        None,
    )
    assert score == 0
    assert br.get("insufficient_data") is True


def test_role_match_onet_exact():
    job = {
        "title": "Random",
        "onet_code": "15-1252.00",
        "categories": [],
        "tags": [],
    }
    s = _role_match_component_for_job(
        job,
        "software_developers",
        None,
        set(),
    )
    assert s == 1.0


def test_freshness_recent_job():
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    iso = now.isoformat().replace("+00:00", "Z")
    jobs = [{"first_seen_at": iso}]
    fscore, fnull = _freshness_component(jobs)
    assert fnull is False
    assert fscore == 1.0


def test_weighted_score_with_mock_market_view():
    company = {
        "name": "Beta Corp",
        "tier": "A",
        "has_matching_jobs": True,
        "industry": "Technology",
        "location": "Berlin, Germany",
        "location_data": [{"city": "Berlin", "country": "Germany"}],
        "jobs_by_class": {
            "A": [
                {
                    "title": "Software Engineer",
                    "onet_code": "15-1252.00",
                    "categories": ["software_development", "engineering"],
                    "tags": ["Python"],
                    "first_seen_at": "2026-03-27T00:00:00Z",
                    "location": "Berlin",
                }
            ],
            "B": [],
        },
    }
    mv = SimpleNamespace(
        industries=[
            _mv_item("information", "high_leverage"),
        ]
    )
    search_context = {"target_location": "Berlin", "target_industry": "Technology"}
    user_profile = {"resume_skills": ["Python"], "deal_breakers": []}
    score, br = compute_apply_now_composite_score(
        company,
        search_context,
        user_profile,
        mv,
        "software_developers",
    )
    assert br.get("insufficient_data") is False
    assert 40 <= score <= 100
    assert "role_match" in br
    assert "market_opportunity" in br


# ============================================
# SC-7: Company Type Preference Scoring
# ============================================


class TestCompanySizeBonusPoints:
    """SC-7: expanded company type/size bonus."""

    def test_startup_employee_range_overlap(self):
        company = {"employees_min": 10, "employees_max": 50}
        assert _company_size_bonus_points(company, "startup") == 5

    def test_enterprise_employee_range_overlap(self):
        company = {"employees_min": 10000, "employees_max": 50000}
        assert _company_size_bonus_points(company, "enterprise") == 5

    def test_enterprise_company_type_fallback(self):
        """No employee data -> falls back to company_type string match."""
        company = {"company_type": "Public Company"}
        assert _company_size_bonus_points(company, "enterprise") == 3

    def test_startup_privately_held_fallback(self):
        company = {"company_type": "Privately Held"}
        assert _company_size_bonus_points(company, "startup") == 3

    def test_startup_no_overlap_large_company(self):
        company = {"employees_min": 5000, "employees_max": 20000}
        assert _company_size_bonus_points(company, "startup") == 0

    def test_no_target_returns_zero(self):
        company = {"employees_min": 50, "company_type": "Privately Held"}
        assert _company_size_bonus_points(company, None) == 0

    def test_empty_target_returns_zero(self):
        company = {"employees_min": 50}
        assert _company_size_bonus_points(company, "") == 0

    def test_no_employee_no_company_type_returns_zero(self):
        company = {"name": "Mystery Corp"}
        assert _company_size_bonus_points(company, "startup") == 0

    def test_mid_sized_employee_overlap(self):
        company = {"employees_min": 500, "employees_max": 2000}
        assert _company_size_bonus_points(company, "Mid-sized Tech Company") == 5

    def test_employee_overlap_takes_priority_over_company_type(self):
        """Employee range match (+5) should win over company_type match (+3)."""
        company = {"employees_min": 10, "employees_max": 30, "company_type": "Privately Held"}
        assert _company_size_bonus_points(company, "startup") == 5

    def test_mnc_no_match(self):
        """C6: 'MNC' is not in _SIZE_TYPE_BANDS or _COMPANY_TYPE_TO_PREFERENCE -> 0."""
        company = {"company_type": "Public Company", "employees_min": 50000}
        assert _company_size_bonus_points(company, "MNC") == 0

    def test_flexible_no_match(self):
        """C6: 'Flexible' returns 0 — no false positives."""
        company = {"company_type": "Privately Held"}
        assert _company_size_bonus_points(company, "Flexible") == 0


# ============================================
# SC-3: Seniority Alignment Scoring
# ============================================


class TestSeniorityPenaltyPoints:
    """SC-3: seniority alignment penalty."""

    def test_senior_matches_senior_no_penalty(self):
        jobs = [{"seniority": "senior"}, {"seniority": "senior"}]
        assert _seniority_penalty_points(jobs, "senior") == 0

    def test_senior_vs_intern_penalized(self):
        jobs = [{"seniority": "intern"}, {"seniority": "intern"}]
        assert _seniority_penalty_points(jobs, "senior") == -5

    def test_director_matches_executive_no_penalty(self):
        jobs = [{"seniority": "executive"}]
        assert _seniority_penalty_points(jobs, "director") == 0

    def test_no_seniority_data_neutral(self):
        jobs = [{"title": "Engineer"}, {"title": "Dev"}]
        assert _seniority_penalty_points(jobs, "senior") == 0

    def test_no_career_level_neutral(self):
        jobs = [{"seniority": "intern"}]
        assert _seniority_penalty_points(jobs, None) == 0

    def test_empty_jobs_neutral(self):
        assert _seniority_penalty_points([], "senior") == 0

    def test_mixed_seniority_majority_aligned(self):
        jobs = [{"seniority": "senior"}, {"seniority": "mid"}, {"seniority": "intern"}]
        assert _seniority_penalty_points(jobs, "senior") == 0

    def test_mixed_seniority_majority_misaligned(self):
        jobs = [{"seniority": "intern"}, {"seniority": "intern"}, {"seniority": "senior"}]
        assert _seniority_penalty_points(jobs, "senior") == -5

    def test_unknown_career_level_neutral(self):
        jobs = [{"seniority": "intern"}]
        assert _seniority_penalty_points(jobs, "wizard") == 0


# ============================================
# SC-6: Remote/Hybrid Preference Scoring
# ============================================


class TestRemotePreferenceBonusPoints:
    """SC-6: remote/hybrid preference bonus."""

    def test_remote_pref_remote_job_bonus(self):
        jobs = [{"employment_type": "Remote"}]
        assert _remote_preference_bonus_points(jobs, "remote") == 3

    def test_remote_pref_onsite_job_penalty(self):
        jobs = [{"employment_type": "onsite"}]
        assert _remote_preference_bonus_points(jobs, "remote") == -3

    def test_hybrid_pref_remote_job_bonus(self):
        jobs = [{"employment_type": "remote"}]
        assert _remote_preference_bonus_points(jobs, "hybrid") == 3

    def test_flexible_pref_always_bonus(self):
        jobs = [{"employment_type": "onsite"}]
        assert _remote_preference_bonus_points(jobs, "flexible") == 3

    def test_no_employment_type_neutral(self):
        jobs = [{"title": "Engineer"}]
        assert _remote_preference_bonus_points(jobs, "remote") == 0

    def test_no_preference_neutral(self):
        jobs = [{"employment_type": "remote"}]
        assert _remote_preference_bonus_points(jobs, None) == 0

    def test_remote_in_location_detected(self):
        jobs = [{"location": "Remote - US", "employment_type": ""}]
        assert _remote_preference_bonus_points(jobs, "remote") == 3

    def test_hybrid_in_location_detected(self):
        jobs = [{"location": "Hybrid - Amsterdam", "employment_type": ""}]
        assert _remote_preference_bonus_points(jobs, "hybrid") == 3


# ============================================
# SC-2: Salary Match Scoring
# ============================================


class TestSalaryMatchBonusPoints:
    """SC-2: salary match bonus."""

    def test_salary_covers_minimum_bonus(self):
        jobs = [{"salary_max_usd": 100000}]
        assert _salary_match_bonus_points(jobs, 90000) == 3

    def test_salary_below_minimum_no_bonus(self):
        jobs = [{"salary_max_usd": 50000}]
        assert _salary_match_bonus_points(jobs, 90000) == 0

    def test_monthly_annualized(self):
        jobs = [{"salary_max": 8000, "salary_time_unit": "month"}]
        assert _salary_match_bonus_points(jobs, 90000) == 3  # 8000*12=96000 >= 90000

    def test_monthly_annualized_still_below(self):
        jobs = [{"salary_max": 5000, "salary_time_unit": "monthly"}]
        assert _salary_match_bonus_points(jobs, 90000) == 0  # 5000*12=60000 < 90000

    def test_no_salary_data_neutral(self):
        jobs = [{"title": "Engineer"}]
        assert _salary_match_bonus_points(jobs, 90000) == 0

    def test_no_min_salary_neutral(self):
        jobs = [{"salary_max_usd": 100000}]
        assert _salary_match_bonus_points(jobs, None) == 0

    def test_prefers_usd_over_local(self):
        jobs = [{"salary_max_usd": 100000, "salary_max": 50000}]
        assert _salary_match_bonus_points(jobs, 90000) == 3

    def test_falls_back_to_local_currency(self):
        jobs = [{"salary_max": 100000}]
        assert _salary_match_bonus_points(jobs, 90000) == 3
