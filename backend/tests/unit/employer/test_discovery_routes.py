"""Tests for employer/routes/discovery_routes.py — Story 10 backend."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from employer.routes.discovery_routes import SignalRequest


class TestSignalRequest:
    def test_valid_signal_interested(self):
        r = SignalRequest(role_id="r-1", signal="interested")
        assert r.signal == "interested"

    def test_valid_signal_skipped(self):
        r = SignalRequest(role_id="r-1", signal="skipped", skip_reason="too_junior")
        assert r.skip_reason == "too_junior"

    def test_valid_signal_saved(self):
        r = SignalRequest(role_id="r-1", signal="saved")
        assert r.signal == "saved"

    def test_invalid_signal_rejected(self):
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            SignalRequest(role_id="r-1", signal="rejected_bad_value")


class TestRecordSignalEndpoint:
    def _mock_org(self):
        org = MagicMock()
        org.id = "org-test-123"
        return org

    def _mock_role(self, org_id="org-test-123"):
        role = MagicMock()
        role.org_id = org_id
        return role

    def _mock_user(self):
        user = MagicMock()
        user.id = "user-test-abc"
        return user

    @pytest.mark.asyncio
    async def test_valid_skip_signal_recorded(self):
        from employer.routes.discovery_routes import record_candidate_signal

        mock_chain = MagicMock()
        mock_chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        mock_chain.upsert.return_value = mock_chain

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc, \
             patch("employer.routes.discovery_routes.RoleService") as mock_role_svc, \
             patch("employer.routes.discovery_routes.db_auth_manager") as mock_db:

            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=self._mock_org())
            mock_role_svc.return_value.get_role = AsyncMock(return_value=self._mock_role())
            mock_db.supabase.table.return_value = mock_chain

            body = SignalRequest(role_id="role-1", signal="skipped", skip_reason="too_junior")
            result = await record_candidate_signal("hash-abc", body, self._mock_user())

        assert result["ok"] is True
        assert result["signal"] == "skipped"

    @pytest.mark.asyncio
    async def test_invalid_skip_reason_raises_400(self):
        from fastapi import HTTPException
        from employer.routes.discovery_routes import record_candidate_signal

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc, \
             patch("employer.routes.discovery_routes.RoleService") as mock_role_svc:

            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=self._mock_org())
            mock_role_svc.return_value.get_role = AsyncMock(return_value=self._mock_role())

            body = SignalRequest(role_id="role-1", signal="skipped", skip_reason="bad_reason")

            with pytest.raises(HTTPException) as exc:
                await record_candidate_signal("hash-abc", body, self._mock_user())
            assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_no_org_raises_400(self):
        from fastapi import HTTPException
        from employer.routes.discovery_routes import record_candidate_signal

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc:
            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=None)
            body = SignalRequest(role_id="role-1", signal="saved")

            with pytest.raises(HTTPException) as exc:
                await record_candidate_signal("hash-abc", body, self._mock_user())
            assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_role_not_in_org_raises_404(self):
        from fastapi import HTTPException
        from employer.routes.discovery_routes import record_candidate_signal

        wrong_org_role = self._mock_role(org_id="different-org")

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc, \
             patch("employer.routes.discovery_routes.RoleService") as mock_role_svc:

            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=self._mock_org())
            mock_role_svc.return_value.get_role = AsyncMock(return_value=wrong_org_role)

            body = SignalRequest(role_id="role-1", signal="saved")
            with pytest.raises(HTTPException) as exc:
                await record_candidate_signal("hash-abc", body, self._mock_user())
            assert exc.value.status_code == 404

    @pytest.mark.asyncio
    async def test_interested_signal_no_skip_reason(self):
        from employer.routes.discovery_routes import record_candidate_signal

        mock_chain = MagicMock()
        mock_chain.execute = AsyncMock(return_value=MagicMock(data=[{"id": "1"}]))
        mock_chain.upsert.return_value = mock_chain

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc, \
             patch("employer.routes.discovery_routes.RoleService") as mock_role_svc, \
             patch("employer.routes.discovery_routes.db_auth_manager") as mock_db:

            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=self._mock_org())
            mock_role_svc.return_value.get_role = AsyncMock(return_value=self._mock_role())
            mock_db.supabase.table.return_value = mock_chain

            body = SignalRequest(role_id="role-1", signal="interested")
            result = await record_candidate_signal("hash-abc", body, self._mock_user())

        assert result["ok"] is True


class TestDiscoverySearchEndpoint:
    def _mock_org(self):
        org = MagicMock()
        org.id = "org-123"
        return org

    def _mock_role_with_jd(self):
        from employer.models.employer import EnrichedJD
        role = MagicMock()
        role.org_id = "org-123"
        role.enriched_jd = EnrichedJD(
            title="Senior Engineer",
            seniority_level="senior",
            employment_type="full_time",
            location="Amsterdam",
            remote_policy="hybrid",
            required_skills=["Python"],
            preferred_skills=[],
            required_experience_years=4,
            required_industries=["Technology"],
            intake_branch="HAS_JD",
            confidence=0.9,
        )
        return role

    def _mock_role_no_jd(self):
        role = MagicMock()
        role.org_id = "org-123"
        role.enriched_jd = None
        return role

    def _mock_user(self):
        user = MagicMock()
        user.id = "user-abc"
        return user

    @pytest.mark.asyncio
    async def test_no_enriched_jd_raises_400(self):
        from fastapi import HTTPException
        from employer.routes.discovery_routes import discovery_search, DiscoverySearchRequest

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc, \
             patch("employer.routes.discovery_routes.RoleService") as mock_role_svc:

            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=self._mock_org())
            mock_role_svc.return_value.get_role = AsyncMock(return_value=self._mock_role_no_jd())

            body = DiscoverySearchRequest(role_id="role-1")
            with pytest.raises(HTTPException) as exc:
                await discovery_search(body, self._mock_user())
            assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_no_org_raises_400(self):
        from fastapi import HTTPException
        from employer.routes.discovery_routes import discovery_search, DiscoverySearchRequest

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc:
            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=None)

            body = DiscoverySearchRequest(role_id="role-1")
            with pytest.raises(HTTPException) as exc:
                await discovery_search(body, self._mock_user())
            assert exc.value.status_code == 400

    @pytest.mark.asyncio
    async def test_empty_match_results_returns_empty_list(self):
        from employer.routes.discovery_routes import discovery_search, DiscoverySearchRequest

        mock_matching_svc = MagicMock()
        mock_matching_svc.score_candidates_for_role = AsyncMock(return_value=[])

        with patch("employer.routes.discovery_routes.OrgService") as mock_org_svc, \
             patch("employer.routes.discovery_routes.RoleService") as mock_role_svc, \
             patch("employer.routes.discovery_routes.get_reverse_matching_service",
                   AsyncMock(return_value=mock_matching_svc)):

            mock_org_svc.return_value.get_org_for_user = AsyncMock(return_value=self._mock_org())
            mock_role_svc.return_value.get_role = AsyncMock(return_value=self._mock_role_with_jd())

            body = DiscoverySearchRequest(role_id="role-1")
            result = await discovery_search(body, self._mock_user())

        assert result.candidates == []
        assert result.total_pool == 0
