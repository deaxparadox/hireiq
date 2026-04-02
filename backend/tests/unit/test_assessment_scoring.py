"""SC-8: Tests for assessment-weighted scoring."""

from services.tiering.apply_now_composite_scoring import (
    _assessment_bonus_points,
    _credibility_threshold_adjustment,
)


class TestAssessmentBonusPoints:

    def test_tech_depth_high_tech_job_bonus(self):
        jobs = [{"categories": ["software_development", "engineering"]}]
        assessment = {"technical_depth": 0.85}
        assert _assessment_bonus_points(jobs, assessment) == 3

    def test_comm_clarity_high_client_facing_bonus(self):
        jobs = [{"categories": ["sales", "marketing"]}]
        assessment = {"communication_clarity": 0.80}
        assert _assessment_bonus_points(jobs, assessment) == 3

    def test_both_high_stacks(self):
        jobs = [{"categories": ["software_development", "sales"]}]
        assessment = {"technical_depth": 0.90, "communication_clarity": 0.80}
        assert _assessment_bonus_points(jobs, assessment) == 6

    def test_tech_depth_below_threshold(self):
        jobs = [{"categories": ["software_development"]}]
        assessment = {"technical_depth": 0.50}
        assert _assessment_bonus_points(jobs, assessment) == 0

    def test_tech_depth_high_but_non_tech_job(self):
        jobs = [{"categories": ["sales", "marketing"]}]
        assessment = {"technical_depth": 0.90}
        assert _assessment_bonus_points(jobs, assessment) == 0

    def test_comm_clarity_high_but_non_client_job(self):
        jobs = [{"categories": ["engineering", "devops"]}]
        assessment = {"communication_clarity": 0.90}
        assert _assessment_bonus_points(jobs, assessment) == 0

    def test_no_assessment_data_neutral(self):
        jobs = [{"categories": ["software_development"]}]
        assert _assessment_bonus_points(jobs, None) == 0

    def test_no_jobs_neutral(self):
        assessment = {"technical_depth": 0.90}
        assert _assessment_bonus_points([], assessment) == 0

    def test_empty_assessment_dict_neutral(self):
        jobs = [{"categories": ["software_development"]}]
        assert _assessment_bonus_points(jobs, {}) == 0

    def test_no_categories_neutral(self):
        jobs = [{"title": "Engineer"}]
        assessment = {"technical_depth": 0.90}
        assert _assessment_bonus_points(jobs, assessment) == 0

    def test_boundary_exactly_075(self):
        jobs = [{"categories": ["software_development"]}]
        assessment = {"technical_depth": 0.75}
        assert _assessment_bonus_points(jobs, assessment) == 3

    def test_boundary_just_below_075(self):
        jobs = [{"categories": ["software_development"]}]
        assessment = {"technical_depth": 0.74}
        assert _assessment_bonus_points(jobs, assessment) == 0


class TestCredibilityThresholdAdjustment:

    def test_high_credibility_adjustment(self):
        assert _credibility_threshold_adjustment({"overall_credibility": 0.90}) == 5

    def test_boundary_exactly_085(self):
        assert _credibility_threshold_adjustment({"overall_credibility": 0.85}) == 5

    def test_below_threshold_no_adjustment(self):
        assert _credibility_threshold_adjustment({"overall_credibility": 0.60}) == 0

    def test_just_below_085(self):
        assert _credibility_threshold_adjustment({"overall_credibility": 0.84}) == 0

    def test_no_assessment_data(self):
        assert _credibility_threshold_adjustment(None) == 0

    def test_no_credibility_key(self):
        assert _credibility_threshold_adjustment({"technical_depth": 0.90}) == 0

    def test_invalid_value_handled(self):
        assert _credibility_threshold_adjustment({"overall_credibility": "bad"}) == 0
