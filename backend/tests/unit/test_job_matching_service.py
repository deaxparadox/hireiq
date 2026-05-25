"""
Unit tests for job_matching_service.py

Run with: pytest tests/unit/test_job_matching_service.py -v
"""

import pytest
from services.search.job_matching_service import (
    extract_keywords,
    find_keyword_matches,
    compute_job_relevance_reason,
    compute_batch_relevance_reasons,
    _match_role_with_ontology,
)


class TestExtractKeywords:
    """Tests for keyword extraction."""

    def test_basic_extraction(self):
        """Extract keywords from a simple query."""
        keywords = extract_keywords("software engineer python")
        assert "software" in keywords
        assert "engineer" in keywords
        assert "python" in keywords

    def test_filters_stopwords(self):
        """Stopwords should be filtered out."""
        keywords = extract_keywords("show me companies in the technology industry")
        assert "show" not in keywords
        assert "the" not in keywords
        assert "technology" in keywords

    def test_max_keywords(self):
        """Should limit to max_keywords."""
        keywords = extract_keywords("one two three four five six seven eight", max_keywords=3)
        assert len(keywords) <= 3

    def test_empty_input(self):
        """Empty input should return empty list."""
        assert extract_keywords("") == []
        assert extract_keywords(None) == []

    def test_deduplication(self):
        """Duplicate words should be removed."""
        keywords = extract_keywords("python python python developer")
        assert keywords.count("python") == 1


class TestFindKeywordMatches:
    """Tests for keyword matching."""

    def test_finds_matches(self):
        """Should find keywords in text."""
        matches = find_keyword_matches(["python", "java"], "We need a Python developer")
        assert "python" in matches

    def test_partial_match(self):
        """Should match partial keywords (e.g., engineer in engineering)."""
        matches = find_keyword_matches(["engineer"], "Software Engineering position")
        assert "engineer" in matches

    def test_no_matches(self):
        """Should return empty when no matches."""
        matches = find_keyword_matches(["rust", "golang"], "Python developer needed")
        assert matches == []

    def test_empty_inputs(self):
        """Empty inputs should return empty list."""
        assert find_keyword_matches([], "some text") == []
        assert find_keyword_matches(["python"], "") == []


class TestComputeJobRelevanceReason:
    """Tests for the main relevance computation function."""

    def test_chat_origin_matches_title(self):
        """Chat origin should match against search query keywords."""
        job = {"title": "Senior Python Developer", "requirements": "3+ years", "description": "Build APIs"}
        search_context = {"query": "python developer jobs", "origin": "chat"}

        reason = compute_job_relevance_reason(
            job=job,
            origin="chat",
            search_context=search_context,
            user_profile=None
        )

        assert "python" in reason.lower() or "developer" in reason.lower()
        assert "Matches your search" in reason or "Related to" in reason

    def test_matches_origin_uses_target_role(self):
        """Matches origin should use target_role from profile."""
        job = {"title": "Data Scientist", "requirements": "ML experience", "description": ""}
        user_profile = {"target_role": "Data Scientist", "resume_skills": ["Python", "ML"]}

        reason = compute_job_relevance_reason(
            job=job,
            origin="matches",
            search_context=None,
            user_profile=user_profile
        )

        assert "Data Scientist" in reason or "target role" in reason.lower()

    def test_matches_origin_uses_skills(self):
        """Matches origin should fall back to skills if no target_role match."""
        # Note: code uses 'required_skills' (list) not 'requirements' (string)
        job = {"title": "Backend Engineer", "required_skills": ["Python", "Django"], "description": ""}
        user_profile = {"target_role": "Frontend Developer", "resume_skills": ["Python", "Django", "FastAPI"]}

        reason = compute_job_relevance_reason(
            job=job,
            origin="matches",
            search_context=None,
            user_profile=user_profile
        )

        assert "Python" in reason or "Django" in reason or "skills" in reason.lower()

    def test_fallback_when_no_match(self):
        """Should return fallback message when nothing matches."""
        job = {"title": "Underwater Basket Weaving", "requirements": "", "description": ""}
        search_context = {"query": "software engineering", "origin": "chat"}

        reason = compute_job_relevance_reason(
            job=job,
            origin="chat",
            search_context=search_context,
            user_profile=None
        )

        assert "Active role" in reason or "jobs database" in reason

    def test_inferred_chat_origin(self):
        """Should infer chat origin when query is present but origin is not."""
        job = {"title": "ML Engineer", "requirements": "TensorFlow", "description": ""}
        search_context = {"query": "machine learning engineer"}

        reason = compute_job_relevance_reason(
            job=job,
            origin=None,
            search_context=search_context,
            user_profile=None
        )

        # Should match against the query even without explicit origin
        # Note: "engineer" is a valid match from the query
        assert "Matches your search" in reason or "Related to" in reason or "Active role" in reason

    def test_inferred_matches_origin(self):
        """Should infer matches origin when profile present but no query."""
        job = {"title": "DevOps Engineer", "requirements": "AWS, Docker", "description": ""}
        user_profile = {"target_role": "DevOps Engineer", "resume_skills": ["AWS", "Docker", "Kubernetes"]}

        reason = compute_job_relevance_reason(
            job=job,
            origin=None,
            search_context=None,
            user_profile=user_profile
        )

        assert "DevOps" in reason or "AWS" in reason or "Docker" in reason


class TestComputeBatchRelevanceReasons:
    """Tests for batch processing."""

    def test_batch_processing(self):
        """Should add relevance_reason to all jobs."""
        jobs = [
            {"title": "Python Developer", "requirements": "", "description": ""},
            {"title": "Java Developer", "requirements": "", "description": ""},
        ]
        search_context = {"query": "python jobs", "origin": "chat"}

        result = compute_batch_relevance_reasons(
            jobs=jobs,
            origin="chat",
            search_context=search_context,
            user_profile=None
        )

        assert len(result) == 2
        assert all("relevance_reason" in job for job in result)
        # First job should match "python"
        assert "python" in result[0]["relevance_reason"].lower() or "Active role" in result[0]["relevance_reason"]


class TestOriginValidation:
    """Tests for origin validation (only accept 'chat' or 'matches')."""

    def test_invalid_origin_ignored(self):
        """Invalid origin values should be treated as None."""
        job = {"title": "Developer", "requirements": "Python", "description": ""}

        # Invalid origin should not crash and should fallback gracefully
        reason = compute_job_relevance_reason(
            job=job,
            origin="invalid_origin",
            search_context={"query": "python developer"},
            user_profile=None
        )

        # Should still match via inferred origin from query
        assert "python" in reason.lower() or "developer" in reason.lower() or "Matches" in reason

    def test_malicious_origin_sanitized(self):
        """Potentially malicious origin strings should be sanitized."""
        job = {"title": "Engineer", "requirements": "", "description": ""}

        reason = compute_job_relevance_reason(
            job=job,
            origin="<script>alert('xss')</script>",
            search_context=None,
            user_profile={"target_role": "Engineer"}
        )

        # Should not crash, should fallback to profile matching
        assert isinstance(reason, str)
        assert "Engineer" in reason or "Active role" in reason


class TestChatFallbackToProfile:
    """Tests for fallback to profile skills when chat query yields zero matches."""

    def test_chat_fallback_to_skills(self):
        """When chat query doesn't match, should try profile skills."""
        # Note: code uses 'required_skills' (list) not 'requirements' (string)
        job = {"title": "Backend Developer", "required_skills": ["Python", "Django"], "description": ""}
        search_context = {"query": "underwater basket weaving", "origin": "chat"}
        user_profile = {"resume_skills": ["Python", "Django"]}

        reason = compute_job_relevance_reason(
            job=job,
            origin="chat",
            search_context=search_context,
            user_profile=user_profile
        )

        # Query won't match, but skills should
        assert "Python" in reason or "Django" in reason or "skills" in reason.lower()

    def test_chat_no_fallback_when_query_matches(self):
        """When chat query matches, should NOT fallback to profile."""
        job = {"title": "Python Developer", "requirements": "", "description": ""}
        search_context = {"query": "python developer", "origin": "chat"}
        user_profile = {"resume_skills": ["Java", "Kotlin"]}  # Different skills

        reason = compute_job_relevance_reason(
            job=job,
            origin="chat",
            search_context=search_context,
            user_profile=user_profile
        )

        # Should match query, not fall back to profile
        assert "python" in reason.lower() or "developer" in reason.lower()
        assert "Java" not in reason and "Kotlin" not in reason


class TestWordBoundaryMatching:
    """Tests for word boundary matching to prevent false positives."""

    def test_short_skill_no_false_match(self):
        """Short skills like 'go' should not match 'google'."""
        job = {"title": "Software Engineer at Google", "requirements": "", "description": ""}
        user_profile = {"resume_skills": ["Go"]}  # Go language

        reason = compute_job_relevance_reason(
            job=job,
            origin="matches",
            search_context=None,
            user_profile=user_profile
        )

        # "Go" should NOT match "Google" - should fall back to generic
        assert "Go" not in reason or "Active role" in reason

    def test_short_skill_valid_match(self):
        """Short skills should match when they appear as whole words."""
        job = {"title": "Go Developer", "requirements": "Go, Python", "description": ""}
        user_profile = {"resume_skills": ["Go"]}

        reason = compute_job_relevance_reason(
            job=job,
            origin="matches",
            search_context=None,
            user_profile=user_profile
        )

        # "Go" should match "Go Developer"
        assert "Go" in reason

    def test_allowlisted_short_skills(self):
        """Allowlisted short skills (ai, ml, etc.) should match."""
        job = {"title": "ML Engineer", "requirements": "AI/ML experience", "description": ""}
        user_profile = {"resume_skills": ["ML", "AI"]}

        reason = compute_job_relevance_reason(
            job=job,
            origin="matches",
            search_context=None,
            user_profile=user_profile
        )

        assert "ML" in reason or "AI" in reason


class TestEdgeCases:
    """Edge case tests."""

    def test_missing_job_fields(self):
        """Should handle missing job fields gracefully."""
        job = {}  # Empty job
        reason = compute_job_relevance_reason(job=job, origin="chat", search_context={"query": "test"}, user_profile=None)
        assert isinstance(reason, str)

    def test_skills_not_list(self):
        """Should handle skills that aren't a list."""
        job = {"title": "Developer", "requirements": "", "description": ""}
        user_profile = {"resume_skills": "Python, Java"}  # String instead of list

        # Should not crash
        reason = compute_job_relevance_reason(
            job=job,
            origin="matches",
            search_context=None,
            user_profile=user_profile
        )
        assert isinstance(reason, str)

    def test_none_values(self):
        """Should handle None values gracefully."""
        job = {"title": None, "requirements": None, "description": None}
        reason = compute_job_relevance_reason(job=job, origin=None, search_context=None, user_profile=None)
        assert isinstance(reason, str)


class TestMatchRoleWithOntologyRoleKey:
    """Tests for _match_role_with_ontology with pre-resolved role_key parameter."""

    def test_role_key_skips_lookup(self):
        """When role_key is provided, should use ontology expansion directly."""
        result = _match_role_with_ontology(
            "", "Software Engineer", role_key="software_engineer"
        )
        assert result is True

    def test_role_key_none_uses_raw_text(self):
        """When role_key=None, should fall back to raw text lookup."""
        result = _match_role_with_ontology(
            "Software Engineer", "Software Engineer", role_key=None
        )
        assert result is True

    def test_role_key_no_match(self):
        """Role key that doesn't match the job title should return False."""
        result = _match_role_with_ontology(
            "", "Product Designer", role_key="software_engineer"
        )
        assert result is False

    def test_role_key_with_empty_target_role(self):
        """Empty target_role but valid role_key should still match via expansion."""
        result = _match_role_with_ontology(
            "", "Data Analyst", role_key="data_analyst"
        )
        assert result is True
