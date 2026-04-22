"""SC-8: Tests for assessment-weighted scoring via _company_fit_component."""

from services.tiering.apply_now_composite_scoring import _company_fit_component


class TestAssessmentBonusViaCompanyFit:
    """Assessment signals are now sub-signals inside _company_fit_component."""

    def test_tech_depth_high_tech_job(self):
        jobs = [{"categories": ["software_development", "engineering"]}]
        assessment = {"technical_depth": 0.85}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is False
        assert score == 0.5  # single assessment sub-signal at 0.5

    def test_comm_clarity_high_client_facing(self):
        jobs = [{"categories": ["sales", "marketing"]}]
        assessment = {"communication_clarity": 0.80}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is False
        assert score == 0.5

    def test_both_high_stacks(self):
        jobs = [{"categories": ["software_development", "sales"]}]
        assessment = {"technical_depth": 0.90, "communication_clarity": 0.80}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is False
        assert score == 1.0  # 0.5 + 0.5 = 1.0

    def test_tech_depth_below_threshold(self):
        jobs = [{"categories": ["software_development"]}]
        assessment = {"technical_depth": 0.50}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        # No signals fire -> neutral
        assert is_null is True
        assert score == 0.5

    def test_tech_depth_high_but_non_tech_job(self):
        jobs = [{"categories": ["sales", "marketing"]}]
        assessment = {"technical_depth": 0.90}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is True
        assert score == 0.5

    def test_comm_clarity_high_but_non_client_job(self):
        jobs = [{"categories": ["engineering", "devops"]}]
        assessment = {"communication_clarity": 0.90}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is True
        assert score == 0.5

    def test_no_assessment_data_neutral(self):
        jobs = [{"categories": ["software_development"]}]
        score, is_null = _company_fit_component({}, {}, None, jobs)
        assert is_null is True
        assert score == 0.5

    def test_no_jobs_neutral(self):
        assessment = {"technical_depth": 0.90}
        score, is_null = _company_fit_component({}, {}, assessment, [])
        # No matching jobs -> assessment bonus can't fire, but credibility not present
        assert is_null is True
        assert score == 0.5

    def test_empty_assessment_dict_neutral(self):
        jobs = [{"categories": ["software_development"]}]
        score, is_null = _company_fit_component({}, {}, {}, jobs)
        assert is_null is True
        assert score == 0.5

    def test_no_categories_neutral(self):
        jobs = [{"title": "Engineer"}]
        assessment = {"technical_depth": 0.90}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is True
        assert score == 0.5

    def test_boundary_exactly_075(self):
        jobs = [{"categories": ["software_development"]}]
        assessment = {"technical_depth": 0.75}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is False
        assert score == 0.5

    def test_boundary_just_below_075(self):
        jobs = [{"categories": ["software_development"]}]
        assessment = {"technical_depth": 0.74}
        score, is_null = _company_fit_component({}, {}, assessment, jobs)
        assert is_null is True
        assert score == 0.5


class TestCredibilityViaCompanyFit:
    """Credibility is now a sub-signal inside _company_fit_component."""

    def test_high_credibility(self):
        assessment = {"overall_credibility": 0.90}
        score, is_null = _company_fit_component({}, {}, assessment, [])
        assert is_null is False
        assert score == 1.0

    def test_boundary_exactly_085(self):
        assessment = {"overall_credibility": 0.85}
        score, is_null = _company_fit_component({}, {}, assessment, [])
        assert is_null is False
        assert score == 1.0

    def test_below_threshold(self):
        assessment = {"overall_credibility": 0.60}
        score, is_null = _company_fit_component({}, {}, assessment, [])
        assert is_null is False
        assert score == 0.0

    def test_just_below_085(self):
        assessment = {"overall_credibility": 0.84}
        score, is_null = _company_fit_component({}, {}, assessment, [])
        assert is_null is False
        assert score == 0.0

    def test_no_assessment_data(self):
        score, is_null = _company_fit_component({}, {}, None, [])
        assert is_null is True
        assert score == 0.5

    def test_no_credibility_key(self):
        assessment = {"technical_depth": 0.90}
        # No jobs means tech_depth can't fire, no credibility key -> neutral
        score, is_null = _company_fit_component({}, {}, assessment, [])
        assert is_null is True
        assert score == 0.5

    def test_invalid_value_handled(self):
        assessment = {"overall_credibility": "bad"}
        # "bad" triggers ValueError in float() -> no signal fires
        score, is_null = _company_fit_component({}, {}, assessment, [])
        assert is_null is True
        assert score == 0.5
