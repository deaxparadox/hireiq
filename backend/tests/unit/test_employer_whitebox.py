"""
White box tests for E-MVP-1 — internal code paths.

Tests internal functions and logic not covered by test_employer_stories_1_4.py.
No DB, no LLM, no external I/O.

Coverage:
  - _parse_room_name edge cases (arika_voice_agent)
  - RoleService._row_to_role with/without enriched_jd
  - require_employer dual metadata check (app_metadata vs user_metadata)
  - handle_session_end early-return guard (no role_id, no messages)
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))


# ---------------------------------------------------------------------------
# _parse_room_name
# ---------------------------------------------------------------------------

class TestParseRoomName:
    """Internal room-name parsing: employer-{org_id}-{role_id}."""

    def _fn(self, room_name: str):
        from employer.services.arika_voice_agent import _parse_room_name
        return _parse_room_name(room_name)

    def test_valid_simple_ids(self):
        org, role = self._fn("employer-org123-role456")
        assert org == "org123"
        assert role == "role456"

    def test_role_id_with_embedded_dashes(self):
        # UUIDs contain dashes; only the FIRST split should occur
        org, role = self._fn("employer-abc-550e8400-e29b-41d4-a716-446655440000")
        assert org == "abc"
        assert role == "550e8400-e29b-41d4-a716-446655440000"

    def test_full_uuid_org_and_role(self):
        # Both org and role are Supabase UUIDs (36 chars with embedded dashes).
        # The position-based parser must not confuse UUID dashes with the separator.
        org_id = "550e8400-e29b-41d4-a716-446655440000"
        role_id = "6ba7b810-9dad-11d1-80b4-00c04fd430c8"
        org, role = self._fn(f"employer-{org_id}-{role_id}")
        assert org == org_id, f"org_id parsed incorrectly: got {org!r}"
        assert role == role_id, f"role_id parsed incorrectly: got {role!r}"

    def test_wrong_prefix_returns_none_none(self):
        org, role = self._fn("candidate-org123-role456")
        assert org is None
        assert role is None

    def test_empty_string_returns_none_none(self):
        org, role = self._fn("")
        assert org is None
        assert role is None

    def test_prefix_plus_org_only(self):
        # Only one segment after prefix — no role_id present
        org, role = self._fn("employer-orgonly")
        assert org == "orgonly"
        assert role is None

    def test_prefix_only_no_segments(self):
        # "employer-" → parts = [""] which is a truthy single-element list
        org, role = self._fn("employer-")
        assert role is None


# ---------------------------------------------------------------------------
# RoleService._row_to_role
# ---------------------------------------------------------------------------

class TestRowToRole:
    """Internal row → model mapping: enriched_jd JSON dict is deserialized."""

    def _fn(self, row: dict):
        from employer.services.role_service import RoleService
        return RoleService()._row_to_role(row)

    def _base_row(self, **overrides):
        row = {
            "id": "r1", "org_id": "o1", "created_by": "u1",
            "title": "SWE", "status": "draft",
            "raw_jd": None, "intake_branch": None, "enriched_jd": None,
        }
        row.update(overrides)
        return row

    def test_null_enriched_jd_maps_to_none(self):
        role = self._fn(self._base_row())
        assert role.enriched_jd is None

    def test_enriched_jd_dict_is_parsed_into_model(self):
        jd_dict = {
            "title": "SWE", "seniority_level": "senior", "employment_type": "full_time",
            "location": "London", "remote_policy": "hybrid",
            "required_skills": ["Python"], "preferred_skills": [],
            "required_experience_years": 5, "required_industries": [],
            "key_responsibilities": [], "intake_branch": "new_role", "confidence": 0.9,
        }
        role = self._fn(self._base_row(enriched_jd=jd_dict))
        assert role.enriched_jd is not None
        assert role.enriched_jd.confidence == 0.9
        assert role.enriched_jd.seniority_level == "senior"

    def test_raw_jd_passed_through(self):
        role = self._fn(self._base_row(raw_jd="We need a Python dev"))
        assert role.raw_jd == "We need a Python dev"

    def test_intake_branch_passed_through(self):
        role = self._fn(self._base_row(intake_branch="has_jd"))
        assert role.intake_branch == "has_jd"

    def test_all_status_values_accepted(self):
        for status in ("draft", "active", "filled", "closed"):
            role = self._fn(self._base_row(status=status))
            assert role.status == status


# ---------------------------------------------------------------------------
# require_employer — dual metadata check
# ---------------------------------------------------------------------------

class TestRequireEmployer:
    """
    require_employer checks app_metadata.role (E-MVP-1+) and
    user_metadata.role (E-MVP-0 transitional accounts).
    """

    def _make_request(self, claims: dict):
        from fastapi import Request
        from middleware.auth import AuthenticatedUser
        user = AuthenticatedUser(claims)
        req = MagicMock(spec=Request)
        req.state.user = user
        return req

    def _call(self, request):
        from middleware.auth import require_employer
        return require_employer(request)

    def test_app_metadata_employer_accepted(self):
        req = self._make_request({
            "sub": "u1", "email": "e@e.com", "exp": 9999999999,
            "app_metadata": {"role": "employer"},
            "user_metadata": {},
        })
        user = self._call(req)
        assert user.id == "u1"

    def test_user_metadata_employer_rejected(self):
        """user_metadata is client-writable — must NOT grant employer access."""
        from fastapi import HTTPException
        req = self._make_request({
            "sub": "u1", "email": "e@e.com", "exp": 9999999999,
            "app_metadata": {},
            "user_metadata": {"role": "employer"},
        })
        with pytest.raises(HTTPException) as exc:
            self._call(req)
        assert exc.value.status_code == 403

    def test_candidate_role_rejected_with_403(self):
        from fastapi import HTTPException
        req = self._make_request({
            "sub": "u1", "email": "e@e.com", "exp": 9999999999,
            "app_metadata": {"role": "candidate"},
            "user_metadata": {},
        })
        with pytest.raises(HTTPException) as exc:
            self._call(req)
        assert exc.value.status_code == 403

    def test_no_role_claim_rejected_with_403(self):
        from fastapi import HTTPException
        req = self._make_request({
            "sub": "u1", "email": "e@e.com", "exp": 9999999999,
            "app_metadata": {},
            "user_metadata": {},
        })
        with pytest.raises(HTTPException) as exc:
            self._call(req)
        assert exc.value.status_code == 403

    def test_unauthenticated_rejected_with_401(self):
        from fastapi import HTTPException, Request
        req = MagicMock(spec=Request)
        req.state.user = None
        with pytest.raises(HTTPException) as exc:
            self._call(req)
        assert exc.value.status_code == 401

    def test_both_metadata_employer_accepted(self):
        """Both app_metadata and user_metadata have role=employer — still accepted."""
        req = self._make_request({
            "sub": "u1", "email": "e@e.com", "exp": 9999999999,
            "app_metadata": {"role": "employer"},
            "user_metadata": {"role": "employer"},
        })
        user = self._call(req)
        assert user.id == "u1"


# ---------------------------------------------------------------------------
# handle_session_end early-return guard
# ---------------------------------------------------------------------------

class TestHandleSessionEndGuard:
    """
    handle_session_end must skip extraction when role_id is None or
    messages list is empty — no LLM call should happen.
    """

    async def test_skips_when_no_role_id(self):
        from employer.services.arika_state import ArikaConversationState
        from employer.services.arika_voice_agent import handle_session_end

        state = ArikaConversationState(
            session_id="employer-o1-", employer_user_id="u1",
            org_id="o1", role_id=None,
        )
        state.messages.append({"role": "user", "content": "hello"})

        with patch("employer.services.arika_voice_agent.EnrichedJDExtractor") as mock_cls:
            await handle_session_end(state)
        mock_cls.assert_not_called()

    async def test_skips_when_no_messages(self):
        from employer.services.arika_state import ArikaConversationState
        from employer.services.arika_voice_agent import handle_session_end

        state = ArikaConversationState(
            session_id="employer-o1-r1", employer_user_id="u1",
            org_id="o1", role_id="r1",
        )
        # messages stays empty

        with patch("employer.services.arika_voice_agent.EnrichedJDExtractor") as mock_cls:
            await handle_session_end(state)
        mock_cls.assert_not_called()
