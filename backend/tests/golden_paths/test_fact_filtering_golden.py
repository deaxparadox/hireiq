"""
Golden path tests for fact-based filtering.

These tests represent realistic, end-to-end scenarios with expected outputs.
Each test documents a complete use case that the system must support.

Unlike unit tests that verify individual functions, golden path tests
verify the entire filtering pipeline produces correct results for
real-world scenarios.
"""

import pytest

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.filtering.models import (
    Job,
    UserProfile,
    FilterFlag,
    RemovalReason,
    FlaggedJob,
)
from services.filtering.fact_filter import remove_impossible_jobs
from services.filtering.fact_filter_service import FactFilterService
from services.filtering.constants import (
    LANGUAGE_ALIASES,
    LEVEL_ORDER,
    LEVEL_ALIASES,
    MAX_LEVEL_DISTANCE,
    REGION_COUNTRIES,
    ONSITE_ARRANGEMENTS,
    REMOTE_ARRANGEMENTS,
    HYBRID_ARRANGEMENTS,
)


class TestGoldenPathEnglishSpeakerInAmsterdam:
    """
    Golden Path: English-speaking mid-level engineer in Amsterdam

    User Profile:
    - Language: English
    - Level: Mid
    - Location: Amsterdam, Netherlands

    This tests the most common scenario for our platform.
    """

    @pytest.fixture
    def user(self):
        return UserProfile(
            id="user_amsterdam_1",
            language="english",
            level="mid",
            location="amsterdam",
            country="netherlands",
        )

    @pytest.fixture
    def jobs(self):
        return (
            # KEEP: English, mid-level, remote
            Job(
                id="job_1",
                title="Software Engineer",
                language="english",
                level="mid",
                location="Remote",
                work_arrangement="remote",
            ),
            # REMOVE: Dutch only
            Job(
                id="job_2",
                title="Software Engineer",
                language="dutch",
                level="mid",
                location="Amsterdam",
                work_arrangement="hybrid",
            ),
            # KEEP: English or Dutch (user speaks English)
            Job(
                id="job_3",
                title="Backend Developer",
                language="English, Dutch",
                level="mid",
                location="Amsterdam",
                work_arrangement="hybrid",
            ),
            # REMOVE: VP level (too far from mid)
            Job(
                id="job_4",
                title="VP of Engineering",
                language="english",
                level="vp",
                location="Amsterdam",
                work_arrangement="onsite",
            ),
            # KEEP: Senior level (within +2 of mid)
            Job(
                id="job_5",
                title="Senior Engineer",
                language="english",
                level="senior",
                location="Amsterdam",
                work_arrangement="onsite",
            ),
            # FLAG: Language unknown
            Job(
                id="job_6",
                title="DevOps Engineer",
                language=None,
                level="mid",
                location="Amsterdam",
                work_arrangement="hybrid",
            ),
            # REMOVE: Onsite in London (wrong location)
            Job(
                id="job_7",
                title="Platform Engineer",
                language="english",
                level="mid",
                location="London",
                work_arrangement="onsite",
            ),
            # KEEP: Remote EMEA (Netherlands is in EMEA)
            Job(
                id="job_8",
                title="Cloud Engineer",
                language="english",
                level="mid",
                location="Remote",
                work_arrangement="remote",
                remote_region="EMEA",
            ),
            # REMOVE: Remote US only
            Job(
                id="job_9",
                title="Security Engineer",
                language="english",
                level="mid",
                location="Remote",
                work_arrangement="remote",
                remote_region="US Only",
            ),
            # FLAG: Remote but region unclear
            Job(
                id="job_10",
                title="Data Engineer",
                language="english",
                level="mid",
                location="Remote",
                work_arrangement="remote",
                remote_region=None,
            ),
        )

    def test_golden_path_filtering(self, jobs, user):
        """Test the complete filtering scenario."""
        result = remove_impossible_jobs(
            jobs=jobs,
            user=user,
            language_aliases=LANGUAGE_ALIASES,
            level_order=LEVEL_ORDER,
            level_aliases=LEVEL_ALIASES,
            max_level_distance=MAX_LEVEL_DISTANCE,
            region_countries=REGION_COUNTRIES,
            onsite_keywords=ONSITE_ARRANGEMENTS,
            remote_keywords=REMOTE_ARRANGEMENTS,
            hybrid_keywords=HYBRID_ARRANGEMENTS,
        )

        # Expected: 6 kept, 4 removed
        assert result.kept_count == 6, f"Expected 6 kept, got {result.kept_count}"
        assert result.removed_count == 4, f"Expected 4 removed, got {result.removed_count}"

        # Verify specific removals
        removed_ids = {r.job.id for r in result.removed_jobs}
        assert "job_2" in removed_ids, "Dutch-only job should be removed"
        assert "job_4" in removed_ids, "VP job should be removed (level mismatch)"
        assert "job_7" in removed_ids, "London onsite should be removed"
        assert "job_9" in removed_ids, "US-only remote should be removed"

        # Verify removal reasons
        removal_reasons = {r.job.id: r.reason for r in result.removed_jobs}
        assert removal_reasons["job_2"] == RemovalReason.LANGUAGE_MISMATCH
        assert removal_reasons["job_4"] == RemovalReason.LEVEL_MISMATCH
        assert removal_reasons["job_7"] == RemovalReason.LOCATION_MISMATCH
        assert removal_reasons["job_9"] == RemovalReason.REMOTE_REGION_MISMATCH

        # Verify flags
        assert "job_6" in result.flags, "Unknown language should be flagged"
        assert FilterFlag.LANGUAGE_UNKNOWN in result.flags["job_6"]

        assert "job_10" in result.flags, "Unclear remote region should be flagged"
        assert FilterFlag.REMOTE_REGION_UNCLEAR in result.flags["job_10"]

    def test_golden_path_via_service(self, user):
        """Test via service layer with dict input."""
        service = FactFilterService()

        jobs_dict = [
            {
                "id": "1",
                "title": "Engineer",
                "language": "english",
                "level": "mid",
            },
            {
                "id": "2",
                "title": "Engineer",
                "language": "dutch",
                "level": "mid",
            },
            {
                "id": "3",
                "title": "Engineer",
                "language": None,
                "level": "mid",
            },
        ]

        user_dict = {
            "id": "u1",
            "language": "english",
            "level": "mid",
            "location": "amsterdam",
            "country": "netherlands",
        }

        result = service.filter(jobs_dict, user_dict)

        assert result["stats"]["kept"] == 2  # Job 1 and 3
        assert result["stats"]["removed"] == 1  # Job 2
        assert result["stats"]["flagged"] == 1  # Job 3

        # Check warnings on flagged job
        flagged_job = next(j for j in result["kept_jobs"] if j["id"] == "3")
        assert "warnings" in flagged_job
        assert any("Language not specified" in w for w in flagged_job["warnings"])


class TestGoldenPathJuniorInLondon:
    """
    Golden Path: Junior developer in London looking to grow

    User Profile:
    - Language: English
    - Level: Junior
    - Location: London, UK

    Tests level filtering for someone early in career.
    """

    def test_level_filtering_for_junior(self):
        """Junior can apply to junior, mid, senior but not director+."""
        user = UserProfile(
            id="junior_london",
            language="english",
            level="junior",
            location="london",
            country="uk",
        )

        jobs = (
            # KEEP: Same level
            Job(id="1", title="Junior Dev", language="english", level="junior"),
            # KEEP: One level up
            Job(id="2", title="Mid Dev", language="english", level="mid"),
            # KEEP: Two levels up (at threshold)
            Job(id="3", title="Senior Dev", language="english", level="senior"),
            # REMOVE: Three levels up (beyond threshold)
            Job(id="4", title="Staff Dev", language="english", level="staff"),
            # REMOVE: Four levels up
            Job(id="5", title="Principal Dev", language="english", level="principal"),
            # REMOVE: Way beyond
            Job(id="6", title="CTO", language="english", level="c_level"),
        )

        result = remove_impossible_jobs(
            jobs=jobs,
            user=user,
            language_aliases=LANGUAGE_ALIASES,
            level_order=LEVEL_ORDER,
            level_aliases=LEVEL_ALIASES,
            max_level_distance=MAX_LEVEL_DISTANCE,
            region_countries=REGION_COUNTRIES,
            onsite_keywords=ONSITE_ARRANGEMENTS,
            remote_keywords=REMOTE_ARRANGEMENTS,
            hybrid_keywords=HYBRID_ARRANGEMENTS,
        )

        assert result.kept_count == 3  # Junior, Mid, Senior
        assert result.removed_count == 3  # Staff, Principal, CTO

        removed_ids = {r.job.id for r in result.removed_jobs}
        assert removed_ids == {"4", "5", "6"}


class TestGoldenPathMultiLanguageJobs:
    """
    Golden Path: Jobs that accept multiple languages

    Verifies that jobs accepting multiple languages are handled correctly.
    """

    def test_multi_language_job_kept_if_any_match(self):
        """Job accepting English or Dutch should be kept for English speaker."""
        user = UserProfile(id="u1", language="english", level="mid")

        jobs = (
            Job(id="1", title="Dev", language="Dutch, English", level="mid"),
            Job(id="2", title="Dev", language="Dutch or English", level="mid"),
            Job(id="3", title="Dev", language="Dutch/English", level="mid"),
            Job(id="4", title="Dev", language="Dutch and English", level="mid"),
        )

        result = remove_impossible_jobs(
            jobs=jobs,
            user=user,
            language_aliases=LANGUAGE_ALIASES,
            level_order=LEVEL_ORDER,
            level_aliases=LEVEL_ALIASES,
            max_level_distance=MAX_LEVEL_DISTANCE,
            region_countries=REGION_COUNTRIES,
            onsite_keywords=ONSITE_ARRANGEMENTS,
            remote_keywords=REMOTE_ARRANGEMENTS,
            hybrid_keywords=HYBRID_ARRANGEMENTS,
        )

        # All should be kept because English is in the accepted languages
        assert result.kept_count == 4
        assert result.removed_count == 0


class TestGoldenPathRemoteWorker:
    """
    Golden Path: Remote worker checking regional restrictions

    Tests remote job filtering by region.
    """

    def test_remote_region_filtering(self):
        """Remote jobs should filter by region restrictions."""
        user = UserProfile(
            id="remote_nl",
            language="english",
            level="mid",
            country="netherlands",
        )

        jobs = (
            # KEEP: EMEA (NL is in EMEA)
            Job(
                id="1",
                title="Dev",
                language="english",
                level="mid",
                work_arrangement="remote",
                remote_region="EMEA",
            ),
            # KEEP: EU (NL is in EU)
            Job(
                id="2",
                title="Dev",
                language="english",
                level="mid",
                work_arrangement="remote",
                remote_region="EU",
            ),
            # REMOVE: US only
            Job(
                id="3",
                title="Dev",
                language="english",
                level="mid",
                work_arrangement="remote",
                remote_region="US Only",
            ),
            # FLAG: No region specified
            Job(
                id="4",
                title="Dev",
                language="english",
                level="mid",
                work_arrangement="remote",
                remote_region=None,
            ),
        )

        result = remove_impossible_jobs(
            jobs=jobs,
            user=user,
            language_aliases=LANGUAGE_ALIASES,
            level_order=LEVEL_ORDER,
            level_aliases=LEVEL_ALIASES,
            max_level_distance=MAX_LEVEL_DISTANCE,
            region_countries=REGION_COUNTRIES,
            onsite_keywords=ONSITE_ARRANGEMENTS,
            remote_keywords=REMOTE_ARRANGEMENTS,
            hybrid_keywords=HYBRID_ARRANGEMENTS,
        )

        assert result.kept_count == 3  # EMEA, EU, and unknown region
        assert result.removed_count == 1  # US only

        # Unknown region should be flagged
        assert "4" in result.flags
        assert FilterFlag.REMOTE_REGION_UNCLEAR in result.flags["4"]


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
