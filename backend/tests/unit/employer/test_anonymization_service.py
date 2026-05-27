"""Tests for employer/services/anonymization_service.py — Story 7."""

import hashlib
import pytest
from employer.services.anonymization_service import (
    anonymize_profile,
    anonymize_profiles_bulk,
    resolve_candidate_id,
    _make_candidate_hash,
    _city_only,
)


def _profile(**kwargs):
    base = {
        "user_id": "user-abc-123",
        "full_name": "John Smith",
        "resume_full_name": "John Smith",
        "email": "john@example.com",
        "resume_email": "john@example.com",
        "phone": "+31612345678",
        "raw_cv_text": "John Smith CV text...",
        "linkedin_url": "https://linkedin.com/in/johnsmith",
        "resume_skills": ["Python", "SQL", "FastAPI"],
        "years_experience": 5,
        "experience_level": "senior",
        "target_location": "Amsterdam, Netherlands",
        "working_language_pref": "English",
        "target_industry": "Technology",
        "remote_preference": "hybrid",
    }
    base.update(kwargs)
    return base


ORG_A = "org-aaa-111"
ORG_B = "org-bbb-222"


class TestCandidateHash:
    def test_hash_is_deterministic(self):
        assert _make_candidate_hash("user-1", "org-1") == _make_candidate_hash("user-1", "org-1")

    def test_different_orgs_produce_different_hashes(self):
        h1 = _make_candidate_hash("user-1", ORG_A)
        h2 = _make_candidate_hash("user-1", ORG_B)
        assert h1 != h2

    def test_different_users_produce_different_hashes(self):
        h1 = _make_candidate_hash("user-1", ORG_A)
        h2 = _make_candidate_hash("user-2", ORG_A)
        assert h1 != h2

    def test_hash_is_sha256_hex(self):
        h = _make_candidate_hash("user-1", "org-1")
        assert len(h) == 64
        assert all(c in "0123456789abcdef" for c in h)

    def test_hash_matches_expected_formula(self):
        expected = hashlib.sha256("user-1:org-1".encode()).hexdigest()
        assert _make_candidate_hash("user-1", "org-1") == expected


class TestCityOnly:
    def test_city_extracted_from_city_country(self):
        assert _city_only("Amsterdam, Netherlands") == "Amsterdam"

    def test_single_city_returned_as_is(self):
        assert _city_only("Berlin") == "Berlin"

    def test_list_takes_first_element(self):
        assert _city_only(["London, UK", "Remote"]) == "London"

    def test_empty_string_returns_none(self):
        assert _city_only("") is None

    def test_none_returns_none(self):
        assert _city_only(None) is None

    def test_empty_list_returns_none(self):
        assert _city_only([]) is None

    def test_whitespace_stripped(self):
        assert _city_only("  Paris , France  ") == "Paris"


class TestAnonymizeProfile:
    def test_pii_fields_not_in_output(self):
        result = anonymize_profile(_profile(), ORG_A)
        result_dict = result.model_dump()
        pii_fields = {"full_name", "resume_full_name", "email", "resume_email",
                      "phone", "raw_cv_text", "linkedin_url"}
        for field in pii_fields:
            assert field not in result_dict, f"PII field '{field}' leaked into output"

    def test_skills_preserved(self):
        result = anonymize_profile(_profile(), ORG_A)
        assert result.skills == ["Python", "SQL", "FastAPI"]

    def test_experience_years_preserved(self):
        result = anonymize_profile(_profile(), ORG_A)
        assert result.experience_years == 5

    def test_seniority_preserved(self):
        result = anonymize_profile(_profile(), ORG_A)
        assert result.seniority == "senior"

    def test_location_is_city_only(self):
        result = anonymize_profile(_profile(target_location="Amsterdam, Netherlands"), ORG_A)
        assert result.location == "Amsterdam"
        assert "Netherlands" not in (result.location or "")

    def test_industry_preserved(self):
        result = anonymize_profile(_profile(), ORG_A)
        assert result.industry == "Technology"

    def test_work_mode_preserved(self):
        result = anonymize_profile(_profile(), ORG_A)
        assert result.work_mode == "hybrid"

    def test_same_user_same_org_same_hash(self):
        r1 = anonymize_profile(_profile(), ORG_A)
        r2 = anonymize_profile(_profile(), ORG_A)
        assert r1.candidate_hash == r2.candidate_hash

    def test_same_user_different_org_different_hash(self):
        r1 = anonymize_profile(_profile(), ORG_A)
        r2 = anonymize_profile(_profile(), ORG_B)
        assert r1.candidate_hash != r2.candidate_hash

    def test_missing_skills_returns_empty_list(self):
        result = anonymize_profile(_profile(resume_skills=None), ORG_A)
        assert result.skills == []

    def test_missing_location_returns_none(self):
        result = anonymize_profile(_profile(target_location=None), ORG_A)
        assert result.location is None

    def test_missing_experience_years_returns_none(self):
        result = anonymize_profile(_profile(years_experience=None), ORG_A)
        assert result.experience_years is None

    def test_raises_without_user_id(self):
        with pytest.raises(ValueError, match="user_id"):
            anonymize_profile(_profile(user_id=""), ORG_A)

    def test_raises_without_org_id(self):
        with pytest.raises(ValueError, match="org_id"):
            anonymize_profile(_profile(), "")

    def test_skills_list_cleaned(self):
        result = anonymize_profile(_profile(resume_skills=["Python", "", None, "SQL"]), ORG_A)
        assert result.skills == ["Python", "SQL"]

    def test_assessment_summary_high_score(self):
        profile = _profile(assessment_data={"overall_credibility": 0.9})
        result = anonymize_profile(profile, ORG_A)
        assert result.assessment_summary is not None
        assert "Strong" in result.assessment_summary

    def test_assessment_summary_no_data(self):
        result = anonymize_profile(_profile(), ORG_A)
        assert result.assessment_summary is None


class TestAnonymizeProfilesBulk:
    def test_processes_all_valid_profiles(self):
        profiles = [_profile(user_id=f"user-{i}") for i in range(5)]
        results = anonymize_profiles_bulk(profiles, ORG_A)
        assert len(results) == 5

    def test_skips_invalid_profiles_without_crashing(self):
        profiles = [
            _profile(user_id="user-1"),
            _profile(user_id=""),           # invalid — no user_id
            _profile(user_id="user-3"),
        ]
        results = anonymize_profiles_bulk(profiles, ORG_A)
        assert len(results) == 2

    def test_empty_list_returns_empty(self):
        assert anonymize_profiles_bulk([], ORG_A) == []


class TestResolveCandidateId:
    def test_correct_hash_resolves(self):
        user_id = "user-abc"
        h = _make_candidate_hash(user_id, ORG_A)
        assert resolve_candidate_id(h, ORG_A, user_id) == user_id

    def test_wrong_user_id_raises(self):
        h = _make_candidate_hash("user-abc", ORG_A)
        with pytest.raises(ValueError):
            resolve_candidate_id(h, ORG_A, "user-xyz")

    def test_wrong_org_raises(self):
        h = _make_candidate_hash("user-abc", ORG_A)
        with pytest.raises(ValueError):
            resolve_candidate_id(h, ORG_B, "user-abc")
