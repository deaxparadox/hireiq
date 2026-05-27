"""Tests for employer/routes/interest_routes.py — Story 11."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from employer.routes.interest_routes import (
    RespondToInterestRequest,
    _check_daily_limit,
    _generate_consent_token,
    DECLINE_REASONS,
)


class TestConsentToken:
    def test_token_is_url_safe_string(self):
        token = _generate_consent_token()
        assert isinstance(token, str)
        assert len(token) >= 32
        # No characters that break URLs
        assert " " not in token
        assert "\n" not in token

    def test_tokens_are_unique(self):
        tokens = {_generate_consent_token() for _ in range(20)}
        assert len(tokens) == 20


class TestDeclineReasons:
    def test_all_expected_reasons_present(self):
        expected = {
            "compensation_mismatch",
            "not_interested_role_type",
            "not_actively_looking",
            "location_doesnt_work",
            "prefer_not_to_say",
        }
        assert expected == DECLINE_REASONS

    def test_respond_request_valid_response_values(self):
        for resp in ("consented", "declined"):
            r = RespondToInterestRequest(response=resp)
            assert r.response == resp

    def test_respond_request_invalid_response_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            RespondToInterestRequest(response="maybe")


class TestCheckDailyLimit:
    @pytest.mark.asyncio
    async def test_under_limit_returns_true(self):
        mock_chain = MagicMock()
        mock_chain.execute = AsyncMock(return_value=MagicMock(count=5))
        for m in ("select", "eq", "gte", "limit"):
            getattr(mock_chain, m).return_value = mock_chain

        mock_db = MagicMock()
        mock_db.table.return_value = mock_chain

        result = await _check_daily_limit(mock_db, "org-1")
        assert result is True

    @pytest.mark.asyncio
    async def test_at_limit_returns_false(self):
        mock_chain = MagicMock()
        mock_chain.execute = AsyncMock(return_value=MagicMock(count=10))
        for m in ("select", "eq", "gte", "limit"):
            getattr(mock_chain, m).return_value = mock_chain

        mock_db = MagicMock()
        mock_db.table.return_value = mock_chain

        result = await _check_daily_limit(mock_db, "org-1")
        assert result is False

    @pytest.mark.asyncio
    async def test_db_error_fails_open(self):
        mock_chain = MagicMock()
        mock_chain.execute = AsyncMock(side_effect=RuntimeError("DB down"))
        for m in ("select", "eq", "gte", "limit"):
            getattr(mock_chain, m).return_value = mock_chain

        mock_db = MagicMock()
        mock_db.table.return_value = mock_chain

        result = await _check_daily_limit(mock_db, "org-1")
        assert result is True  # fail open — don't block on counter error


class TestGetInterestEndpoint:
    def _make_db(self, interest_row=None, role_row=None):
        db = MagicMock()

        def table_side_effect(name):
            c = MagicMock()
            for m in ("select", "eq", "limit"):
                getattr(c, m).return_value = c
            if name == "employer_interests":
                c.execute = AsyncMock(
                    return_value=MagicMock(data=[interest_row] if interest_row else [])
                )
            elif name == "employer_roles":
                c.execute = AsyncMock(
                    return_value=MagicMock(data=[role_row] if role_row else [])
                )
            return c

        db.table.side_effect = table_side_effect
        return db

    @pytest.mark.asyncio
    async def test_missing_interest_raises_404(self):
        from fastapi import HTTPException
        from employer.routes.interest_routes import get_interest

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=None)
            with pytest.raises(HTTPException) as exc:
                await get_interest("bad-id", token="tok")
            assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_wrong_token_raises_403(self):
        from fastapi import HTTPException
        from employer.routes.interest_routes import get_interest

        row = {"id": "int-1", "role_id": "r-1", "org_id": "o-1",
               "status": "interested", "consent_token": "correct-token",
               "candidate_hash": "h-1"}

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=row)
            with pytest.raises(HTTPException) as exc:
                await get_interest("int-1", token="wrong-token")
            assert exc.value.status_code == 403

    @pytest.mark.asyncio
    async def test_correct_token_returns_role_info(self):
        from employer.routes.interest_routes import get_interest

        row = {"id": "int-1", "role_id": "r-1", "org_id": "o-1",
               "status": "interested", "consent_token": "tok-abc",
               "candidate_hash": "h-1"}
        role = {"title": "Senior Engineer",
                "enriched_jd": {"location": "Amsterdam", "remote_policy": "hybrid"}}

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=row, role_row=role)
            result = await get_interest("int-1", token="tok-abc")

        assert result["role_title"] == "Senior Engineer"
        assert result["status"] == "interested"
        assert result["already_responded"] is False

    @pytest.mark.asyncio
    async def test_already_consented_returns_already_responded(self):
        from employer.routes.interest_routes import get_interest

        row = {"id": "int-1", "role_id": "r-1", "org_id": "o-1",
               "status": "consented", "consent_token": "tok-abc",
               "candidate_hash": "h-1"}

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=row)
            result = await get_interest("int-1", token="tok-abc")

        assert result["already_responded"] is True
        assert result["status"] == "consented"


class TestRespondEndpoint:
    def _make_db(self, interest_row=None):
        db = MagicMock()

        def table_side_effect(name):
            c = MagicMock()
            for m in ("select", "eq", "limit", "update"):
                getattr(c, m).return_value = c
            if name == "employer_interests":
                c.execute = AsyncMock(
                    return_value=MagicMock(data=[interest_row] if interest_row else [])
                )
            return c

        db.table.side_effect = table_side_effect
        return db

    def _row(self, status="candidate_notified"):
        return {
            "id": "int-1", "role_id": "r-1", "org_id": "o-1",
            "status": status, "consent_token": "tok-abc",
            "candidate_id": "user-xyz",
        }

    @pytest.mark.asyncio
    async def test_consent_accepted(self):
        from employer.routes.interest_routes import respond_to_interest

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=self._row())
            body = RespondToInterestRequest(response="consented")
            result = await respond_to_interest("int-1", body, token="tok-abc")

        assert result["ok"] is True
        assert result["response"] == "consented"

    @pytest.mark.asyncio
    async def test_decline_with_reason(self):
        from employer.routes.interest_routes import respond_to_interest

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=self._row())
            body = RespondToInterestRequest(
                response="declined", decline_reason="compensation_mismatch"
            )
            result = await respond_to_interest("int-1", body, token="tok-abc")

        assert result["response"] == "declined"

    @pytest.mark.asyncio
    async def test_invalid_decline_reason_raises_400(self):
        from fastapi import HTTPException
        from employer.routes.interest_routes import respond_to_interest

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=self._row())
            body = RespondToInterestRequest(response="declined", decline_reason="bad_reason")
            with pytest.raises(HTTPException) as exc:
                await respond_to_interest("int-1", body, token="tok-abc")
            assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_wrong_token_raises_403(self):
        from fastapi import HTTPException
        from employer.routes.interest_routes import respond_to_interest

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=self._row())
            body = RespondToInterestRequest(response="consented")
            with pytest.raises(HTTPException) as exc:
                await respond_to_interest("int-1", body, token="wrong")
            assert exc.value.status_code == 403

    @pytest.mark.asyncio
    async def test_already_responded_raises_409(self):
        from fastapi import HTTPException
        from employer.routes.interest_routes import respond_to_interest

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=self._row(status="consented"))
            body = RespondToInterestRequest(response="consented")
            with pytest.raises(HTTPException) as exc:
                await respond_to_interest("int-1", body, token="tok-abc")
            assert exc.value.status_code == 409

    @pytest.mark.asyncio
    async def test_missing_interest_raises_404(self):
        from fastapi import HTTPException
        from employer.routes.interest_routes import respond_to_interest

        with patch("employer.routes.interest_routes.db_auth_manager") as mock_mgr:
            mock_mgr.supabase = self._make_db(interest_row=None)
            body = RespondToInterestRequest(response="consented")
            with pytest.raises(HTTPException) as exc:
                await respond_to_interest("bad-id", body, token="tok")
            assert exc.value.status_code == 404
