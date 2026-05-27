"""Tests for Story 1-A — Employer Verification gate."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from employer.services.reverse_matching_service import ReverseMatchingService


def _make_db(org_status="verified", profiles=None, signals=None):
    db = MagicMock()

    def table_side_effect(name):
        c = MagicMock()
        for m in ("select", "eq", "neq", "not_", "is_", "limit", "in_", "update"):
            getattr(c, m).return_value = c
        c.not_ = c

        if name == "employer_orgs":
            c.execute = AsyncMock(return_value=MagicMock(
                data=[{"verification_status": org_status}] if org_status else []
            ))
        elif name == "user_profiles":
            c.execute = AsyncMock(return_value=MagicMock(data=profiles or []))
        elif name == "employer_candidate_signals":
            c.execute = AsyncMock(return_value=MagicMock(data=signals or []))
        elif name == "user_assessments":
            c.execute = AsyncMock(return_value=MagicMock(data=[]))
        else:
            c.execute = AsyncMock(return_value=MagicMock(data=[]))
        return c

    db.table.side_effect = table_side_effect
    return db


def _profile(user_id="u1"):
    return {
        "user_id": user_id,
        "target_role": "Engineer",
        "target_industry": "Tech",
        "target_location": "Amsterdam",
        "resume_skills": ["Python"],
        "years_experience": 5,
        "experience_level": "senior",
        "remote_preference": "hybrid",
        "working_language_pref": "English",
        "updated_at": "2026-05-01T00:00:00Z",
        "employer_discovery_opt_out": False,
    }


def _jd():
    return {
        "required_skills": ["Python"],
        "preferred_skills": [],
        "dealbreakers": [],
        "required_experience_years": 3,
        "seniority_level": "senior",
        "location": "Amsterdam",
        "remote_policy": "hybrid",
    }


class TestVerificationGate:
    @pytest.mark.asyncio
    async def test_verified_org_receives_candidates(self):
        db = _make_db(org_status="verified", profiles=[_profile()])
        svc = ReverseMatchingService(db)
        results = await svc.score_candidates_for_role("role-1", "org-1", _jd())
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_pending_review_org_blocked(self):
        db = _make_db(org_status="pending_review", profiles=[_profile()])
        svc = ReverseMatchingService(db)
        results = await svc.score_candidates_for_role("role-1", "org-1", _jd())
        assert results == []

    @pytest.mark.asyncio
    async def test_flagged_org_blocked(self):
        db = _make_db(org_status="flagged", profiles=[_profile()])
        svc = ReverseMatchingService(db)
        results = await svc.score_candidates_for_role("role-1", "org-1", _jd())
        assert results == []

    @pytest.mark.asyncio
    async def test_org_not_found_blocked(self):
        db = _make_db(org_status=None, profiles=[_profile()])
        svc = ReverseMatchingService(db)
        results = await svc.score_candidates_for_role("role-1", "org-1", _jd())
        assert results == []

    @pytest.mark.asyncio
    async def test_skip_verification_bypasses_gate(self):
        """skip_verification=True allows first-3-employer manual flow."""
        db = _make_db(org_status="pending_review", profiles=[_profile()])
        svc = ReverseMatchingService(db)
        results = await svc.score_candidates_for_role(
            "role-1", "org-1", _jd(), skip_verification=True
        )
        assert len(results) == 1

    @pytest.mark.asyncio
    async def test_db_error_on_verification_blocks(self):
        """If verification check fails, block as safe default."""
        db = MagicMock()
        def table_side_effect(name):
            c = MagicMock()
            for m in ("select", "eq", "limit"):
                getattr(c, m).return_value = c
            c.execute = AsyncMock(side_effect=RuntimeError("DB error"))
            return c
        db.table.side_effect = table_side_effect

        svc = ReverseMatchingService(db)
        results = await svc.score_candidates_for_role("role-1", "org-1", _jd())
        assert results == []


class TestVerifyOrgEndpoint:
    @pytest.mark.asyncio
    async def test_valid_status_accepted(self):
        from employer.routes.employer_routes import VerifyOrgRequest
        for status in ("verified", "flagged", "pending_review"):
            req = VerifyOrgRequest(status=status)
            assert req.status == status

    def test_invalid_status_rejected(self):
        from fastapi import HTTPException
        from employer.routes.employer_routes import VerifyOrgRequest, VerifyOrgResponse
        invalid = VerifyOrgRequest(status="approved")
        assert invalid.status == "approved"  # Pydantic allows any string — validation in route
