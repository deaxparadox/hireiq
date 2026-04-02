"""
Regression tests for pre-M0a audit findings.

Finding 1: Phantom field references — profile reads must use correct Supabase column names.
Finding 2: resolve_industry_key — LinkedIn industry strings must resolve to ontology keys.
Finding 3: work_arrangement — filter must not drop jobs when column is missing from jobs table.

NOTE: Uses importlib and file reads to avoid triggering deep dependency chains
(pydantic_settings, langgraph, langchain_google_genai) that require the backend venv.
"""

import importlib
import os
import pathlib
import re
import sys

import pytest

BACKEND_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BACKEND_ROOT))


def _import_module_directly(dotted_path: str):
    """Import a single .py file without triggering package __init__.py chains."""
    parts = dotted_path.split(".")
    file_path = BACKEND_ROOT / "/".join(parts[:-1]) / f"{parts[-1]}.py"
    if not file_path.exists():
        file_path = BACKEND_ROOT / "/".join(parts) / "__init__.py"
    spec = importlib.util.spec_from_file_location(dotted_path, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[dotted_path] = mod
    spec.loader.exec_module(mod)
    return mod


def _read_source(relative_path: str) -> str:
    """Read a source file as text for pattern matching."""
    return (BACKEND_ROOT / relative_path).read_text()


# ============================================================================
# Finding 2: resolve_industry_key
# ============================================================================

class TestResolveIndustryKey:
    """Regression tests for resolve_industry_key (commit 190689b)."""

    @pytest.fixture(autouse=True)
    def _load(self):
        mod = _import_module_directly("services.search.ontology_translator")
        self.resolve = mod.resolve_industry_key

    @pytest.mark.parametrize("linkedin_industry,expected_key", [
        ("Financial Services", "finance_insurance"),
        ("Banking", "finance_insurance"),
        ("Healthcare", "healthcare_social"),
    ])
    def test_known_linkedin_industries_resolve(self, linkedin_industry, expected_key):
        result = self.resolve(linkedin_industry)
        assert result is not None, f"'{linkedin_industry}' should resolve, got None"
        assert result == expected_key, f"'{linkedin_industry}' -> '{result}', expected '{expected_key}'"

    def test_none_returns_none(self):
        assert self.resolve(None) is None

    def test_empty_string_returns_none(self):
        assert self.resolve("") is None

    def test_unknown_industry_returns_none(self):
        assert self.resolve("Completely Made Up Industry ZZZZZ") is None

    def test_case_insensitivity(self):
        lower = self.resolve("financial services")
        title = self.resolve("Financial Services")
        assert lower == title, f"Case mismatch: lower={lower}, title={title}"


# ============================================================================
# Finding 3: work_arrangement must not drop jobs
# ============================================================================

class TestWorkArrangementNoJobDrop:
    """Regression: filter_jobs_by_tier_constraints must not drop all jobs
    when work_arrangement is in constraints but job data lacks the column."""

    @pytest.fixture(autouse=True)
    def _load(self):
        mod = _import_module_directly("services.search.job_matching_service")
        self.filter_fn = mod.filter_jobs_by_tier_constraints

    def _make_jobs(self):
        return [
            {"id": "j1", "title": "Engineer", "seniority": "mid", "location": "London"},
            {"id": "j2", "title": "Designer", "seniority": "mid", "location": "Berlin"},
            {"id": "j3", "title": "PM", "seniority": "senior", "location": "NYC"},
        ]

    def test_work_arrangement_constraint_does_not_drop_all_jobs(self):
        """CRITICAL: When user requests 'remote', jobs without work_arrangement
        column must NOT be dropped. Before fix, all jobs were dropped."""
        jobs = self._make_jobs()
        constraints = {
            "work_arrangement": {"strength": "MUST", "layer": "job", "value": "remote"},
        }
        result = self.filter_fn(jobs, constraints)
        assert len(result) == len(jobs), (
            f"work_arrangement constraint dropped jobs: {len(result)}/{len(jobs)}"
        )

    def test_work_preferences_constraint_does_not_drop_all_jobs(self):
        jobs = self._make_jobs()
        constraints = {
            "work_preferences": {"strength": "MUST", "layer": "job", "value": "hybrid"},
        }
        result = self.filter_fn(jobs, constraints)
        assert len(result) == len(jobs), (
            f"work_preferences constraint dropped jobs: {len(result)}/{len(jobs)}"
        )

    def test_no_constraints_returns_all_jobs(self):
        jobs = self._make_jobs()
        result = self.filter_fn(jobs, {})
        assert len(result) == len(jobs)


# ============================================================================
# Finding 1: Profile field names must match Supabase schema
# ============================================================================

class TestProfileFieldNames:
    """Regression: code must read resume_skills/resume_education from user_profiles,
    never the phantom names 'skills'/'education' when reading from DB profile dicts."""

    def test_no_phantom_profile_reads_in_core_search(self):
        src = _read_source("services/search/core_search_service.py")
        assert 'profile.get("career_level")' not in src, (
            "core_search_service still reads phantom 'career_level' from profile"
        )
        assert re.search(r'profile\.get\("skills"', src) is None, (
            "core_search_service still reads phantom 'skills' from profile"
        )

    def test_no_phantom_profile_reads_in_enrichment(self):
        src = _read_source("graph/components/enrichment/enrichment.py")
        assert 'fresh_db_profile.get("education")' not in src, (
            "enrichment.py still reads phantom 'education' from fresh_db_profile"
        )
        assert re.search(r'profile\.get\("education",', src) is None, (
            "enrichment.py still reads phantom 'education' from profile"
        )

    def test_no_phantom_profile_reads_in_career_intelligence(self):
        src = _read_source("services/intelligence/career_intelligence_service.py")
        assert 'user_profile.get("skills"' not in src, (
            "career_intelligence_service still reads phantom 'skills' from user_profile"
        )

    def test_no_phantom_profile_reads_in_search_engine(self):
        src = _read_source("graph/components/search/search_engine.py")
        assert re.search(r'user_profile\.get\("skills"', src) is None, (
            "search_engine.py still reads phantom 'skills' from user_profile"
        )

    def test_no_phantom_career_level_in_tiering(self):
        src = _read_source("services/tiering/company_tiering_service.py")
        assert 'user_profile.get("career_level")' not in src, (
            "company_tiering_service still reads phantom 'career_level' from user_profile"
        )

    def test_phantom_fields_constant_exists(self):
        from constants.profile_fields import PHANTOM_FIELDS
        assert "skills" in PHANTOM_FIELDS
        assert "education" in PHANTOM_FIELDS
        assert "career_level" in PHANTOM_FIELDS
        assert "current_industry" in PHANTOM_FIELDS
        assert "working_languages" in PHANTOM_FIELDS

    def test_correct_field_constants_exist(self):
        from constants.profile_fields import (
            RESUME_SKILLS, RESUME_EDUCATION, TARGET_INDUSTRY,
            WORKING_LANGUAGE_PREF, TARGET_LOCATION,
        )
        assert RESUME_SKILLS == "resume_skills"
        assert RESUME_EDUCATION == "resume_education"
        assert TARGET_INDUSTRY == "target_industry"
        assert WORKING_LANGUAGE_PREF == "working_language_pref"
        assert TARGET_LOCATION == "target_location"
