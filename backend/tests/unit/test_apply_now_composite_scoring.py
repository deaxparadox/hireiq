"""Unit tests for Apply Now composite scoring (4-component weighted formula)."""

from types import SimpleNamespace

from services.tiering.apply_now_composite_scoring import (
    compute_apply_now_composite_score,
    _role_match_component_for_job,
    _role_match_component,
    _freshness_component,
    _skills_overlap_component,
    _company_fit_component,
    _logistics_match_component,
    _industry_depth_component,
    _is_seniority_misaligned,
)


def _mv_item(key: str, label: str) -> SimpleNamespace:
    return SimpleNamespace(
        industry_key=key,
        industry_name=key,
        opportunity_label=label,
    )


def test_no_jobs_returns_neutral_score():
    """With no jobs all 4 components return 0.5 neutral → score = 50."""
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
    assert score == 50
    assert br.get("insufficient_data") is False
    assert br.get("null_components") == 4  # all neutral, but not forced to 0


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


class TestSkillsOverlapComponent:
    """Tests for _skills_overlap_component — new 4-component formula."""

    def _job(self, extracted_skills=None, tags=None):
        return {"extracted_skills": extracted_skills, "tags": tags}

    def test_no_jobs_returns_neutral(self):
        score, is_null = _skills_overlap_component([], {"python", "sql"})
        assert score == 0.5
        assert is_null is True

    def test_no_user_skills_returns_neutral(self):
        score, is_null = _skills_overlap_component([self._job(["Python"])], set())
        assert score == 0.5
        assert is_null is True

    def test_no_skill_data_on_jobs_returns_neutral(self):
        score, is_null = _skills_overlap_component([self._job()], {"python"})
        assert score == 0.5
        assert is_null is True

    def test_zero_overlap_returns_low(self):
        score, is_null = _skills_overlap_component(
            [self._job(extracted_skills=["Java", "Scala"])], {"python", "sql"}
        )
        assert score == 0.2
        assert is_null is False

    def test_single_overlap_returns_mid(self):
        score, is_null = _skills_overlap_component(
            [self._job(extracted_skills=["Python", "Java"])], {"python", "sql"}
        )
        assert score == 0.5
        assert is_null is False

    def test_three_overlap_returns_high(self):
        score, is_null = _skills_overlap_component(
            [self._job(extracted_skills=["Python", "SQL", "Pandas", "Java"])],
            {"python", "sql", "pandas", "spark"},
        )
        assert score == 0.8
        assert is_null is False

    def test_five_overlap_returns_full(self):
        score, is_null = _skills_overlap_component(
            [self._job(extracted_skills=["Python", "SQL", "Pandas", "PyTorch", "Docker", "AWS"])],
            {"python", "sql", "pandas", "pytorch", "docker"},
        )
        assert score == 1.0
        assert is_null is False

    def test_falls_back_to_tags_when_no_extracted(self):
        score, is_null = _skills_overlap_component(
            [self._job(tags=["Python", "Django"])], {"python", "django"}
        )
        assert score == 0.5  # 2 overlap → mid
        assert is_null is False

    def test_uses_best_job_score(self):
        """Multiple jobs — best match wins."""
        jobs = [
            self._job(extracted_skills=["Java"]),       # 0 overlap
            self._job(extracted_skills=["Python", "SQL", "Pandas"]),  # 3 overlap
        ]
        score, is_null = _skills_overlap_component(jobs, {"python", "sql", "pandas"})
        assert score == 0.8
        assert is_null is False


class TestSkillsOnlyCompanyScoring:
    """Skills-only companies (no role match) score purely by numeric components.
    No tier-based caps — score is the single truth."""

    def _make_company(self, tier, onet_code="99-9999.00"):
        return {
            "name": "SkillsOnly Corp",
            "tier": tier,
            "location": "Amsterdam, Netherlands",
            "jobs_by_class": {
                "A": [],
                "B": [
                    {
                        "title": "Data Analyst",
                        "onet_code": onet_code,
                        "categories": ["data_science"],
                        "extracted_skills": ["Python", "SQL"],
                        "first_seen_at": "2026-04-10T00:00:00Z",
                        "location": "Amsterdam",
                    }
                ],
            },
        }

    def test_skills_only_scores_reasonably_via_skills_overlap(self):
        """Skills-only company: skills_overlap compensates even when role_match is partial.
        Overall score should be >= 35 (passing a 30 browse floor)."""
        company = self._make_company("B")
        score, br = compute_apply_now_composite_score(
            company,
            {"target_location": "Netherlands", "target_role": "Software Engineer"},
            {"resume_skills": ["Python", "SQL"]},
            None,
            "software_developers",
        )
        # skills overlap should be strong (Python, SQL match extracted_skills)
        assert br["skills_overlap"] >= 0.5, f"Expected skills match, got {br['skills_overlap']}"
        # overall score is reasonable despite partial role match
        assert score >= 35, f"Skills-only score too low: {score}, breakdown: {br}"

    def test_role_match_company_scores_higher_than_skills_only(self):
        """Role-match company should naturally outscore a skills-only company when
        both have similar skills — no artificial caps needed."""
        skills_only = self._make_company("B")
        role_match = self._make_company("A", onet_code="15-1252.00")
        role_match["jobs_by_class"]["A"] = role_match["jobs_by_class"].pop("B")
        role_match["jobs_by_class"]["B"] = []

        context = {"target_location": "Netherlands", "target_role": "Software Engineer"}
        profile = {"resume_skills": ["Python", "SQL"]}

        score_skills, _ = compute_apply_now_composite_score(
            skills_only, context, profile, None, "software_developers"
        )
        score_role, br_role = compute_apply_now_composite_score(
            role_match, context, profile, None, "software_developers"
        )
        assert br_role["role_match"] >= 0.8, f"onet exact match expected: {br_role}"
        assert score_role > score_skills, (
            f"Role match ({score_role}) should outscore skills-only ({score_skills})"
        )


def test_weighted_score_with_mock_market_view():
    company = {
        "name": "Beta Corp",
        "tier": "A",
        "has_matching_jobs": True,
        "industry": "Technology",
        "location": "Berlin, Germany",
        "location_data": [{"city": "Berlin", "country": "Germany"}],
        "graph_score": 0.35,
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
    assert "skills_overlap" in br
    assert "location_match" in br
    assert "freshness" in br


# ============================================
# SC-7: Company Fit Component (absorbs size + assessment + credibility)
# ============================================


class TestCompanyFitComponent:
    """Tests for _company_fit_component (replaces _company_size_bonus_points + assessment + credibility)."""

    def test_startup_employee_range_overlap(self):
        company = {"employees_min": 10, "employees_max": 50}
        profile = {"target_company_type": "startup"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 1.0  # exact band overlap

    def test_enterprise_employee_range_overlap(self):
        company = {"employees_min": 10000, "employees_max": 50000}
        profile = {"target_company_type": "enterprise"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 1.0

    def test_enterprise_company_type_fallback(self):
        company = {"company_type": "Public Company"}
        profile = {"target_company_type": "enterprise"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 0.6  # company_type string match

    def test_startup_privately_held_fallback(self):
        company = {"company_type": "Privately Held"}
        profile = {"target_company_type": "startup"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 0.6

    def test_startup_no_overlap_large_company(self):
        company = {"employees_min": 5000, "employees_max": 20000}
        profile = {"target_company_type": "startup"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 0.0

    def test_no_target_returns_neutral(self):
        company = {"employees_min": 50, "company_type": "Privately Held"}
        score, is_null = _company_fit_component(company, {}, None, [])
        assert is_null is True
        assert score == 0.5

    def test_empty_target_returns_neutral(self):
        company = {"employees_min": 50}
        profile = {"target_company_type": ""}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is True
        assert score == 0.5

    def test_no_employee_no_company_type_returns_zero(self):
        company = {"name": "Mystery Corp"}
        profile = {"target_company_type": "startup"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 0.0

    def test_mid_sized_employee_overlap(self):
        company = {"employees_min": 500, "employees_max": 2000}
        profile = {"target_company_type": "Mid-sized Tech Company"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 1.0

    def test_employee_overlap_takes_priority_over_company_type(self):
        company = {"employees_min": 10, "employees_max": 30, "company_type": "Privately Held"}
        profile = {"target_company_type": "startup"}
        score, is_null = _company_fit_component(company, profile, None, [])
        assert is_null is False
        assert score == 1.0  # band overlap (1.0)

    def test_mnc_no_match(self):
        company = {"company_type": "Public Company", "employees_min": 50000}
        profile = {"target_company_type": "MNC"}
        score, is_null = _company_fit_component(company, profile, None, [])
        # "MNC" doesn't match any band key -> no size signal fires -> neutral
        assert is_null is True
        assert score == 0.5

    def test_flexible_no_match(self):
        company = {"company_type": "Privately Held"}
        profile = {"target_company_type": "Flexible"}
        score, is_null = _company_fit_component(company, profile, None, [])
        # "Flexible" doesn't match any band key -> no size signal fires -> neutral
        assert is_null is True
        assert score == 0.5

    def test_assessment_tech_depth_bonus(self):
        company = {}
        profile = {}
        jobs = [{"categories": ["software_development", "engineering"]}]
        assessment = {"technical_depth": 0.85}
        score, is_null = _company_fit_component(company, profile, assessment, jobs)
        assert is_null is False
        assert score == 0.5  # 0.5 from tech_depth match

    def test_assessment_both_high(self):
        company = {}
        profile = {}
        jobs = [{"categories": ["software_development", "sales"]}]
        assessment = {"technical_depth": 0.90, "communication_clarity": 0.80}
        score, is_null = _company_fit_component(company, profile, assessment, jobs)
        assert is_null is False
        assert score == 1.0  # 0.5 + 0.5 = 1.0

    def test_credibility_high(self):
        company = {}
        profile = {}
        assessment = {"overall_credibility": 0.90}
        score, is_null = _company_fit_component(company, profile, assessment, [])
        assert is_null is False
        assert score == 1.0

    def test_credibility_below_threshold(self):
        company = {}
        profile = {}
        assessment = {"overall_credibility": 0.60}
        score, is_null = _company_fit_component(company, profile, assessment, [])
        assert is_null is False
        assert score == 0.0

    def test_size_plus_credibility_averaged(self):
        company = {"employees_min": 10, "employees_max": 50}
        profile = {"target_company_type": "startup"}
        assessment = {"overall_credibility": 0.90}
        score, is_null = _company_fit_component(company, profile, assessment, [])
        assert is_null is False
        assert score == 1.0  # avg(1.0 size, 1.0 cred) = 1.0

    def test_no_assessment_no_target_neutral(self):
        score, is_null = _company_fit_component({}, {}, None, [])
        assert is_null is True
        assert score == 0.5


# ============================================
# SC-3: Seniority Alignment (via _role_match_component)
# ============================================


class TestSeniorityAlignment:
    """SC-3: seniority alignment via _is_seniority_misaligned + _role_match_component."""

    def test_senior_matches_senior_no_misalignment(self):
        jobs = [{"seniority": "senior"}, {"seniority": "senior"}]
        assert _is_seniority_misaligned(jobs, "senior") is False

    def test_senior_vs_intern_misaligned(self):
        jobs = [{"seniority": "intern"}, {"seniority": "intern"}]
        assert _is_seniority_misaligned(jobs, "senior") is True

    def test_director_matches_executive_no_misalignment(self):
        jobs = [{"seniority": "executive"}]
        assert _is_seniority_misaligned(jobs, "director") is False

    def test_no_seniority_data_no_misalignment(self):
        jobs = [{"title": "Engineer"}, {"title": "Dev"}]
        assert _is_seniority_misaligned(jobs, "senior") is False

    def test_no_career_level_no_misalignment(self):
        jobs = [{"seniority": "intern"}]
        assert _is_seniority_misaligned(jobs, None) is False

    def test_empty_jobs_no_misalignment(self):
        assert _is_seniority_misaligned([], "senior") is False

    def test_mixed_seniority_majority_aligned(self):
        jobs = [{"seniority": "senior"}, {"seniority": "mid"}, {"seniority": "intern"}]
        assert _is_seniority_misaligned(jobs, "senior") is False

    def test_mixed_seniority_majority_misaligned(self):
        jobs = [{"seniority": "intern"}, {"seniority": "intern"}, {"seniority": "senior"}]
        assert _is_seniority_misaligned(jobs, "senior") is True

    def test_unknown_career_level_no_misalignment(self):
        jobs = [{"seniority": "intern"}]
        assert _is_seniority_misaligned(jobs, "wizard") is False

    def test_misalignment_applies_06_multiplier(self):
        jobs = [
            {
                "seniority": "intern",
                "onet_code": "15-1252.00",
                "categories": ["software_development"],
                "tags": [],
            },
            {
                "seniority": "intern",
                "onet_code": "15-1252.00",
                "categories": ["software_development"],
                "tags": [],
            },
        ]
        score_no_level, _ = _role_match_component(
            jobs, "software_developers", None, set(), career_level=None
        )
        score_misaligned, _ = _role_match_component(
            jobs, "software_developers", None, set(), career_level="senior"
        )
        assert score_misaligned < score_no_level
        assert abs(score_misaligned - score_no_level * 0.6) < 0.01


# ============================================
# SC-6: Logistics Match Component (absorbs remote + salary)
# ============================================


class TestLogisticsMatchComponent:
    """SC-6: remote/hybrid preference + salary match via _logistics_match_component."""

    def test_remote_pref_remote_job(self):
        jobs = [{"employment_type": "Remote"}]
        profile = {"remote_preference": "remote"}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0

    def test_remote_pref_onsite_job(self):
        jobs = [{"employment_type": "onsite"}]
        profile = {"remote_preference": "remote"}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 0.0

    def test_hybrid_pref_remote_job(self):
        jobs = [{"employment_type": "remote"}]
        profile = {"remote_preference": "hybrid"}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0

    def test_flexible_pref_always_aligned(self):
        jobs = [{"employment_type": "onsite"}]
        profile = {"remote_preference": "flexible"}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0

    def test_no_employment_type_neutral(self):
        jobs = [{"title": "Engineer"}]
        profile = {"remote_preference": "remote"}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is True
        assert score == 0.5

    def test_no_preference_neutral(self):
        jobs = [{"employment_type": "remote"}]
        score, is_null = _logistics_match_component(jobs, {})
        assert is_null is True
        assert score == 0.5

    def test_remote_in_location_detected(self):
        jobs = [{"location": "Remote - US", "employment_type": ""}]
        profile = {"remote_preference": "remote"}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0

    def test_hybrid_in_location_detected(self):
        jobs = [{"location": "Hybrid - Amsterdam", "employment_type": ""}]
        profile = {"remote_preference": "hybrid"}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0

    def test_salary_covers_minimum(self):
        jobs = [{"salary_max_usd": 100000}]
        profile = {"min_salary_fulltime": 90000}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0

    def test_salary_below_minimum(self):
        jobs = [{"salary_max_usd": 50000}]
        profile = {"min_salary_fulltime": 90000}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 0.0

    def test_monthly_annualized(self):
        jobs = [{"salary_max": 8000, "salary_time_unit": "month"}]
        profile = {"min_salary_fulltime": 90000}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0  # 8000*12=96000 >= 90000

    def test_monthly_annualized_still_below(self):
        jobs = [{"salary_max": 5000, "salary_time_unit": "monthly"}]
        profile = {"min_salary_fulltime": 90000}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 0.0  # 5000*12=60000 < 90000

    def test_no_salary_data_fails_match(self):
        jobs = [{"title": "Engineer"}]
        profile = {"min_salary_fulltime": 90000}
        score, is_null = _logistics_match_component(jobs, profile)
        # User wants 90k, no jobs have salary data -> salary_matched=False -> 0.0
        assert is_null is False
        assert score == 0.0

    def test_no_min_salary_neutral(self):
        jobs = [{"salary_max_usd": 100000}]
        score, is_null = _logistics_match_component(jobs, {})
        assert is_null is True
        assert score == 0.5

    def test_remote_plus_salary_averaged(self):
        jobs = [{"employment_type": "Remote", "salary_max_usd": 100000}]
        profile = {"remote_preference": "remote", "min_salary_fulltime": 90000}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 1.0  # avg(1.0, 1.0) = 1.0

    def test_remote_aligned_salary_below_averaged(self):
        jobs = [{"employment_type": "Remote", "salary_max_usd": 50000}]
        profile = {"remote_preference": "remote", "min_salary_fulltime": 90000}
        score, is_null = _logistics_match_component(jobs, profile)
        assert is_null is False
        assert score == 0.5  # avg(1.0, 0.0) = 0.5


# ============================================
# Story 3: Industry Depth Component (reads graph_score)
# ============================================


class TestIndustryDepthComponent:

    def test_graph_score_present(self):
        score, is_null = _industry_depth_component({"graph_score": 0.75})
        assert is_null is False
        assert score == 0.75

    def test_graph_score_zero(self):
        score, is_null = _industry_depth_component({"graph_score": 0.0})
        assert is_null is False
        assert score == 0.0

    def test_graph_score_one(self):
        score, is_null = _industry_depth_component({"graph_score": 1.0})
        assert is_null is False
        assert score == 1.0

    def test_no_graph_score_neutral(self):
        score, is_null = _industry_depth_component({})
        assert is_null is True
        assert score == 0.5

    def test_graph_score_none_neutral(self):
        score, is_null = _industry_depth_component({"graph_score": None})
        assert is_null is True
        assert score == 0.5

    def test_graph_score_clamped_above(self):
        score, is_null = _industry_depth_component({"graph_score": 1.5})
        assert is_null is False
        assert score == 1.0

    def test_graph_score_clamped_below(self):
        score, is_null = _industry_depth_component({"graph_score": -0.3})
        assert is_null is False
        assert score == 0.0

    def test_graph_score_invalid_string(self):
        score, is_null = _industry_depth_component({"graph_score": "bad"})
        assert is_null is True
        assert score == 0.5


# ============================================
# Deal Breaker Tests
# ============================================


class TestDealBreaker:
    """Tests for _deal_breaker_hit forcing score to 0."""

    def test_deal_breaker_forces_zero(self):
        # SC-5: Updated to use structured field matching
        # "gambling" must appear in specialties or description, not just company name
        company = {
            "name": "Gambling Corp",
            "industry": "Entertainment",
            "location": "Las Vegas",
            "specialties": ["Gambling", "Casino Operations"],  # SC-5: Added specialties
            "description": "Leading gambling and entertainment company",  # SC-5: Added description
            "jobs_by_class": {
                "A": [
                    {
                        "title": "Engineer",
                        "onet_code": "15-1252.00",
                        "categories": ["software_development"],
                        "tags": ["Python"],
                        "first_seen_at": "2026-03-27T00:00:00Z",
                    }
                ],
                "B": [],
            },
        }
        mv = SimpleNamespace(industries=[_mv_item("entertainment", "high_leverage")])
        user_profile = {"deal_breakers": ["gambling"]}
        score, br = compute_apply_now_composite_score(
            company, {}, user_profile, mv, "software_developers"
        )
        assert score == 0
        assert br.get("deal_breaker") is True

    def test_no_deal_breaker_scores_normally(self):
        company = {
            "name": "Good Corp",
            "industry": "Technology",
            "location": "Berlin",
            "graph_score": 0.6,
            "jobs_by_class": {
                "A": [
                    {
                        "title": "Engineer",
                        "onet_code": "15-1252.00",
                        "categories": ["software_development"],
                        "tags": [],
                        "first_seen_at": "2026-03-27T00:00:00Z",
                        "employment_type": "Remote",
                    }
                ],
                "B": [],
            },
        }
        mv = SimpleNamespace(industries=[_mv_item("information", "sweet_spot")])
        user_profile = {"deal_breakers": ["gambling"], "remote_preference": "remote"}
        score, br = compute_apply_now_composite_score(
            company, {"target_location": "Berlin"}, user_profile, mv, "software_developers"
        )
        assert score > 0
        assert br.get("deal_breaker") is not True
