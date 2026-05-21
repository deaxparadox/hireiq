"""
Gray box tests for E-MVP-1 — service layer with mocked Supabase.

Combines knowledge of internal implementation (query patterns,
confidence thresholds, field names) with externally-visible behavior
(return values, raised errors).

Coverage:
  - OrgService.get_org_for_user: no team member, orphaned member
  - RoleService.get_role: missing role
  - RoleService.patch_role: invalid transitions, empty patch, valid transition
  - RoleService.update_enriched_jd: confidence threshold → status
"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))


def _make_db_builder():
    """
    Returns (db_mock, builder_mock) where db_mock.table() always returns builder.
    builder.execute is an AsyncMock — override its return_value per test.
    """
    builder = MagicMock()
    builder.select.return_value = builder
    builder.insert.return_value = builder
    builder.update.return_value = builder
    builder.eq.return_value = builder
    builder.order.return_value = builder
    builder.limit.return_value = builder
    builder.execute = AsyncMock()

    db = MagicMock()
    db.table.return_value = builder
    return db, builder


def _base_role_row(**overrides):
    row = {
        "id": "r1", "org_id": "o1", "created_by": "u1",
        "title": "SWE", "status": "draft",
        "raw_jd": None, "intake_branch": None, "enriched_jd": None,
    }
    row.update(overrides)
    return row


def _make_enriched_jd(confidence: float):
    from employer.models.employer import EnrichedJD
    return EnrichedJD(
        title="SWE", seniority_level="senior", employment_type="full_time",
        location="London", remote_policy="hybrid",
        required_skills=["Python"], preferred_skills=[],
        required_experience_years=5, required_industries=[],
        key_responsibilities=[], intake_branch="new_role",
        confidence=confidence,
    )


# ---------------------------------------------------------------------------
# OrgService.get_org_for_user
# ---------------------------------------------------------------------------

class TestOrgServiceGetOrgForUser:

    async def test_returns_none_when_no_team_member_row(self):
        from employer.services.org_service import OrgService

        db, builder = _make_db_builder()
        builder.execute.return_value.data = []

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            OrgService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await OrgService().get_org_for_user("user-unknown")
        assert result is None

    async def test_returns_none_when_org_row_missing(self):
        """Team member exists but org was deleted (orphaned member)."""
        from employer.services.org_service import OrgService

        db = MagicMock()
        builder = MagicMock()
        builder.select.return_value = builder
        builder.eq.return_value = builder
        builder.limit.return_value = builder

        member_result = MagicMock()
        member_result.data = [{"org_id": "org-gone"}]
        org_result = MagicMock()
        org_result.data = []
        builder.execute = AsyncMock(side_effect=[member_result, org_result])
        db.table.return_value = builder

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            OrgService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await OrgService().get_org_for_user("user-orphaned")
        assert result is None

    async def test_returns_org_when_found(self):
        from employer.services.org_service import OrgService

        db = MagicMock()
        builder = MagicMock()
        builder.select.return_value = builder
        builder.eq.return_value = builder
        builder.limit.return_value = builder

        member_result = MagicMock()
        member_result.data = [{"org_id": "org-1"}]
        org_result = MagicMock()
        org_result.data = [{
            "id": "org-1", "name": "Acme", "industry": "tech",
            "company_size": "50", "website": None, "logo_url": None,
        }]
        builder.execute = AsyncMock(side_effect=[member_result, org_result])
        db.table.return_value = builder

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            OrgService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await OrgService().get_org_for_user("user-1")

        assert result is not None
        assert result.id == "org-1"
        assert result.name == "Acme"


# ---------------------------------------------------------------------------
# RoleService.get_role
# ---------------------------------------------------------------------------

class TestRoleServiceGetRole:

    async def test_returns_none_for_missing_role(self):
        from employer.services.role_service import RoleService

        db, builder = _make_db_builder()
        builder.execute.return_value.data = []

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await RoleService().get_role("nonexistent-id")
        assert result is None

    async def test_returns_role_when_found(self):
        from employer.services.role_service import RoleService

        db, builder = _make_db_builder()
        builder.execute.return_value.data = [_base_role_row()]

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await RoleService().get_role("r1")
        assert result is not None
        assert result.id == "r1"
        assert result.status == "draft"


# ---------------------------------------------------------------------------
# RoleService.patch_role — transition validation
# ---------------------------------------------------------------------------

class TestRoleServicePatchRole:

    async def test_invalid_transition_draft_to_filled(self):
        """draft → filled is not in _VALID_TRANSITIONS['draft']."""
        from employer.services.role_service import RoleService
        from employer.models.employer import RolePatchRequest

        db, builder = _make_db_builder()
        builder.execute.return_value.data = [_base_role_row(status="draft")]

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            with pytest.raises(ValueError, match="Invalid status transition"):
                await RoleService().patch_role("r1", RolePatchRequest(status="filled"))

    async def test_terminal_filled_cannot_transition(self):
        """filled is terminal — any transition raises ValueError."""
        from employer.services.role_service import RoleService
        from employer.models.employer import RolePatchRequest

        db, builder = _make_db_builder()
        builder.execute.return_value.data = [_base_role_row(status="filled")]

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            with pytest.raises(ValueError, match="Invalid status transition"):
                await RoleService().patch_role("r1", RolePatchRequest(status="closed"))

    async def test_terminal_closed_cannot_transition(self):
        """closed is terminal — any transition raises ValueError."""
        from employer.services.role_service import RoleService
        from employer.models.employer import RolePatchRequest

        db, builder = _make_db_builder()
        builder.execute.return_value.data = [_base_role_row(status="closed")]

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            with pytest.raises(ValueError, match="Invalid status transition"):
                await RoleService().patch_role("r1", RolePatchRequest(status="draft"))

    async def test_empty_patch_returns_current_role_without_update(self):
        """RolePatchRequest() with no fields set → no UPDATE query issued."""
        from employer.services.role_service import RoleService
        from employer.models.employer import RolePatchRequest

        db, builder = _make_db_builder()
        builder.execute.return_value.data = [_base_role_row()]

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await RoleService().patch_role("r1", RolePatchRequest())

        assert result.title == "SWE"
        # Only one execute: the get_role lookup. No update() called.
        assert builder.execute.call_count == 1

    async def test_valid_transition_draft_to_active(self):
        """draft → active is valid; update is applied and returned."""
        from employer.services.role_service import RoleService
        from employer.models.employer import RolePatchRequest

        db = MagicMock()
        builder = MagicMock()
        builder.select.return_value = builder
        builder.update.return_value = builder
        builder.eq.return_value = builder
        builder.limit.return_value = builder
        builder.order.return_value = builder

        get_result = MagicMock()
        get_result.data = [_base_role_row(status="draft")]
        update_result = MagicMock()
        update_result.data = [_base_role_row(status="active")]
        builder.execute = AsyncMock(side_effect=[get_result, update_result])
        db.table.return_value = builder

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await RoleService().patch_role("r1", RolePatchRequest(status="active"))
        assert result.status == "active"

    async def test_title_patch_does_not_trigger_transition_check(self):
        """Patching only title should not fetch current role for transition validation."""
        from employer.services.role_service import RoleService
        from employer.models.employer import RolePatchRequest

        db, builder = _make_db_builder()
        # Only one execute: the update. No get_role needed for title-only patch.
        builder.execute.return_value.data = [_base_role_row(title="New Title")]

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            result = await RoleService().patch_role("r1", RolePatchRequest(title="New Title"))

        assert result.title == "New Title"
        assert builder.execute.call_count == 1


# ---------------------------------------------------------------------------
# RoleService.update_enriched_jd — confidence threshold
# ---------------------------------------------------------------------------

class TestUpdateEnrichedJDConfidence:

    async def _run(self, confidence: float):
        """Helper: call update_enriched_jd and return the captured updates dict."""
        from employer.services.role_service import RoleService

        db, builder = _make_db_builder()
        builder.execute.return_value.data = [_base_role_row()]

        captured: dict = {}

        original_update = builder.update

        def _capture(updates):
            captured.update(updates)
            return builder

        builder.update = MagicMock(side_effect=_capture)

        jd = _make_enriched_jd(confidence)

        with __import__("unittest.mock", fromlist=["patch"]).patch.object(
            RoleService, "_client", new=AsyncMock(return_value=db)
        ):
            await RoleService().update_enriched_jd("r1", jd)

        return captured

    async def test_high_confidence_sets_active_status(self):
        updates = await self._run(confidence=0.9)
        assert updates["status"] == "active"

    async def test_low_confidence_keeps_draft_status(self):
        updates = await self._run(confidence=0.5)
        assert updates["status"] == "draft"

    async def test_boundary_0_7_is_active(self):
        """Exactly 0.7 satisfies confidence >= 0.7."""
        updates = await self._run(confidence=0.7)
        assert updates["status"] == "active"

    async def test_just_below_boundary_is_draft(self):
        """0.69 is below the 0.7 threshold."""
        updates = await self._run(confidence=0.69)
        assert updates["status"] == "draft"

    async def test_enriched_jd_written_atomically(self):
        """enriched_jd, intake_branch, and status are all set in one update call."""
        updates = await self._run(confidence=0.8)
        assert "enriched_jd" in updates
        assert "intake_branch" in updates
        assert "status" in updates
        assert "updated_at" in updates
