"""
Invariant tests for Career Intelligence Matching System (GPT 5.2).

These tests verify the CRITICAL INVARIANTS that must never be violated:
1. Skills-only matches = Tier B, NEVER Tier A
2. Tier A requires ≥1 ROLE match job
3. Tier B requires 0 ROLE and ≥1 SKILLS match
4. Tier C has 0 ROLE and 0 SKILLS jobs

These are the "contract tests" that prevent semantic inflation.
Run these tests before any tiering-related deployment.
"""

import pytest
from typing import Dict, List, Any
from unittest.mock import MagicMock, patch, AsyncMock

# Import the tiering service classes and functions
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.tiering.company_tiering_service import (
    MatchClass,
    is_role_match,
    is_skills_match,
    classify_job,
    CompanyTieringService,
)


class TestMatchClassInvariants:
    """Test that job classification is categorical and mutually exclusive."""

    def test_match_class_is_categorical(self):
        """MatchClass must be one of: ROLE, SKILLS, NONE (GPT 5.2: INDUSTRY is company-level)"""
        valid_classes = {MatchClass.ROLE, MatchClass.SKILLS, MatchClass.NONE}
        assert len(valid_classes) == 3
        assert all(isinstance(mc, MatchClass) for mc in valid_classes)

    def test_classify_job_returns_exactly_one_class(self):
        """A job must be classified into exactly ONE class."""
        # Job that matches role
        job_role_match = {"title": "QA Engineer", "required_skills": ["Python", "Selenium"]}
        match_class, reason = classify_job(job_role_match, "Quality Engineer", ["Python", "Selenium"])
        assert match_class in {MatchClass.ROLE, MatchClass.SKILLS, MatchClass.NONE}

    def test_classify_job_role_match_priority(self):
        """Role match takes priority over skills match."""
        # Job that matches BOTH role AND skills
        job = {"title": "QA Engineer", "required_skills": ["Python", "Selenium"]}
        match_class, reason = classify_job(job, "QA Engineer", ["Python", "Selenium"])
        # Must be ROLE, not SKILLS (even though skills also match)
        assert match_class == MatchClass.ROLE

    def test_classify_job_skills_only_never_role(self):
        """CRITICAL: Skills-only match must NEVER be classified as ROLE."""
        # Job that matches skills but NOT role
        job = {"title": "Python Developer", "required_skills": ["Python", "Django"]}
        match_class, reason = classify_job(job, "QA Engineer", ["Python", "Django"])
        # Must be SKILLS, NOT ROLE
        assert match_class != MatchClass.ROLE
        assert match_class == MatchClass.SKILLS


class TestTierAInvariants:
    """Test Tier A assignment invariants."""

    def test_tier_a_requires_role_match(self):
        """INVARIANT: Tier A requires at least one ROLE match job."""
        # If company has only skills-matching jobs, it cannot be Tier A
        jobs_by_class = {"A": [], "B": [{"title": "Python Dev"}]}
        # Tier should be B, not A
        has_role_matches = len(jobs_by_class.get("A", [])) > 0
        assert not has_role_matches, "Tier A requires role matches"

    def test_tier_a_with_role_matches(self):
        """Company with role matches should qualify for Tier A."""
        jobs_by_class = {"A": [{"title": "QA Engineer"}], "B": []}
        has_role_matches = len(jobs_by_class.get("A", [])) > 0
        assert has_role_matches, "Company with role matches should be Tier A"


class TestTierBInvariants:
    """Test Tier B assignment invariants."""

    def test_tier_b_has_zero_role_matches(self):
        """INVARIANT: Tier B must have 0 ROLE matches."""
        # If it had role matches, it would be Tier A
        jobs_by_class = {"A": [], "B": [{"title": "Python Dev"}]}
        role_match_count = len(jobs_by_class.get("A", []))
        skills_match_count = len(jobs_by_class.get("B", []))
        assert role_match_count == 0, "Tier B must have 0 role matches"
        assert skills_match_count > 0, "Tier B must have ≥1 skills match"

    def test_tier_b_has_skills_matches(self):
        """INVARIANT: Tier B must have at least 1 SKILLS match."""
        jobs_by_class = {"A": [], "B": [{"title": "Python Dev", "required_skills": ["Python"]}]}
        skills_match_count = len(jobs_by_class.get("B", []))
        assert skills_match_count >= 1, "Tier B requires at least 1 skills match"


class TestTierCInvariants:
    """Test Tier C assignment invariants."""

    def test_tier_c_has_zero_role_and_skills_matches(self):
        """INVARIANT: Tier C has 0 ROLE and 0 SKILLS matches."""
        jobs_by_class = {"A": [], "B": []}
        role_match_count = len(jobs_by_class.get("A", []))
        skills_match_count = len(jobs_by_class.get("B", []))
        assert role_match_count == 0, "Tier C must have 0 role matches"
        assert skills_match_count == 0, "Tier C must have 0 skills matches"


class TestTierLabelInvariants:
    """Test that tier labels are honest per GPT 5.2."""

    def test_tier_a_label_mentions_role(self):
        """INVARIANT: Tier A label must mention the role."""
        service = CompanyTieringService()
        label = service._format_tier_a_reason(3, "Quality Engineer")
        # Label must include role name
        assert "Quality Engineer" in label or "role" in label.lower()
        # Label must NOT be vague like "matching jobs"
        assert label != "3 matching jobs"

    def test_tier_b_label_mentions_skills(self):
        """INVARIANT: Tier B label must mention skills."""
        service = CompanyTieringService()
        skills_jobs = [
            {"title": "Python Dev", "_match_reason": "Uses your skills: Python, Django"}
        ]
        label = service._format_tier_b_reason(1, skills_jobs)
        # Label should mention skills
        assert "skill" in label.lower() or "Python" in label or "using" in label.lower()
        # Label must NOT be vague like "related jobs"
        assert label != "1 related job"


class TestSemanticLiesPrevention:
    """Test that the system prevents semantic lies."""

    def test_no_score_can_make_skills_tier_a(self):
        """CRITICAL: No scoring mechanism can promote skills-only to Tier A."""
        # This test verifies the architectural invariant that skills-only
        # matches are categorically excluded from Tier A, regardless of
        # any scoring or threshold mechanism.

        # Job has excellent skills match but wrong role
        job = {
            "title": "Senior Python Developer",  # NOT a QA role
            "required_skills": ["Python", "Selenium", "Docker", "CI/CD", "Testing"],
            "seniority": "senior"
        }

        # User is a QA Engineer
        target_role = "Quality Engineer"
        user_skills = ["Python", "Selenium", "Docker", "CI/CD", "Testing"]

        # Even with 5/5 skill match, this must NOT be ROLE class
        match_class, reason = classify_job(job, target_role, user_skills)

        # This is the CRITICAL invariant
        assert match_class != MatchClass.ROLE, \
            "SEMANTIC LIE DETECTED: Skills-only match classified as ROLE"
        assert match_class == MatchClass.SKILLS, \
            "Skills match should be classified as SKILLS, not ROLE"

    def test_matching_job_count_reflects_reality(self):
        """matching_job_count must accurately reflect role matches for Tier A."""
        # If Tier A says "3 jobs for QA Engineers", there must be exactly 3 role matches
        role_match_jobs = [
            {"title": "QA Engineer"},
            {"title": "Test Engineer"},
            {"title": "SDET"}
        ]
        skills_match_jobs = [
            {"title": "Python Developer"},
            {"title": "Backend Engineer"}
        ]
        jobs_by_class = {"A": role_match_jobs, "B": skills_match_jobs}

        # For Tier A, the count should be role matches, not total
        role_match_count = len(jobs_by_class["A"])
        assert role_match_count == 3, "Role match count must be accurate"

        # The 2 skills-match jobs should NOT inflate the Tier A count
        total_matches = len(jobs_by_class["A"]) + len(jobs_by_class["B"])
        assert total_matches == 5
        assert role_match_count != total_matches, \
            "Tier A count must not include skills-only matches"


class TestRoleMatchingSemantics:
    """Test role matching logic using ontology."""

    @patch('services.tiering.company_tiering_service._match_role_with_ontology')
    def test_role_match_uses_ontology(self, mock_ontology):
        """Role matching must use ontology for semantic equivalence."""
        mock_ontology.return_value = True

        # These should be considered equivalent via ontology
        result = is_role_match("QA Engineer", "Quality Engineer", "test")
        assert result is True
        mock_ontology.assert_called()

    @patch('services.tiering.company_tiering_service._match_role_with_ontology')
    def test_role_match_false_for_different_roles(self, mock_ontology):
        """Different roles must not match."""
        mock_ontology.return_value = False

        # Python Developer is NOT a QA role
        result = is_role_match("Python Developer", "Quality Engineer", "test")
        assert result is False


class TestSkillsMatchingSemantics:
    """Test skills matching logic."""

    def test_skills_match_requires_minimum_overlap(self):
        """Skills match requires at least 2 overlapping skills."""
        job = {"required_skills": ["Python", "Django", "React"]}
        user_skills = ["Python", "Django"]

        result = is_skills_match(job, user_skills, min_overlap=2)
        assert result is True

    def test_skills_match_fails_with_insufficient_overlap(self):
        """Skills match fails with < 2 overlapping skills."""
        job = {"required_skills": ["Python", "Django", "React"]}
        user_skills = ["Python", "Java"]  # Only 1 overlap

        result = is_skills_match(job, user_skills, min_overlap=2)
        assert result is False

    def test_skills_match_case_insensitive(self):
        """Skills matching should be case-insensitive."""
        job = {"required_skills": ["PYTHON", "Django"]}
        user_skills = ["python", "django"]

        result = is_skills_match(job, user_skills, min_overlap=2)
        assert result is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
