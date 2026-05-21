"""
Black box tests for E-MVP-1 — API contracts via FastAPI TestClient.

Tests all employer endpoints from the outside: request shapes, response shapes,
status codes, and error bodies. Auth and DB calls are fully mocked — no real
Supabase or LiveKit connections.

Auth is mocked by overriding the require_employer dependency.
DB is mocked by patching OrgService / RoleService at the route import level.
"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from employer.routes.employer_routes import router
from middleware.auth import require_employer, AuthenticatedUser


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _employer_user(user_id: str = "user-test-001", email: str = "employer@test.com"):
    return AuthenticatedUser({
        "sub": user_id,
        "email": email,
        "exp": 9999999999,
        "app_metadata": {"role": "employer"},
        "user_metadata": {},
    })


def _make_org(org_id: str = "org-001"):
    from employer.models.employer import EmployerOrg
    return EmployerOrg(id=org_id, name="Acme Corp", industry="tech", company_size="50")


def _make_role(
    role_id: str = "role-001",
    org_id: str = "org-001",
    status: str = "draft",
    title: str = "Backend Engineer",
):
    from employer.models.employer import EmployerRole
    return EmployerRole(
        id=role_id, org_id=org_id, created_by="user-test-001",
        title=title, status=status,
    )


def _build_app(user=None):
    """Create a test FastAPI app with the employer router and optional auth override."""
    app = FastAPI()
    app.include_router(router)
    if user is not None:
        _u = user

        def _override():
            return _u

        app.dependency_overrides[require_employer] = _override
    return app


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

class TestHealthEndpoint:

    def test_health_returns_ok_without_auth(self):
        app = _build_app()
        with TestClient(app, raise_server_exceptions=True) as client:
            resp = client.get("/api/employer/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["context"] == "employer"


# ---------------------------------------------------------------------------
# Auth guard behavior
# ---------------------------------------------------------------------------

class TestAuthGuards:

    def test_no_auth_returns_401(self):
        app = _build_app()  # no override → require_employer will 401

        def _raise_401():
            raise HTTPException(status_code=401, detail="Authentication required")

        app.dependency_overrides[require_employer] = _raise_401
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/employer/me")
        assert resp.status_code == 401

    def test_non_employer_returns_403(self):
        app = _build_app()

        def _raise_403():
            raise HTTPException(status_code=403, detail="Employer access required")

        app.dependency_overrides[require_employer] = _raise_403
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.get("/api/employer/me")
        assert resp.status_code == 403

    def test_employer_token_can_reach_me(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            resp = client.get("/api/employer/me")
        assert resp.status_code == 200
        data = resp.json()
        assert data["user_id"] == "user-test-001"
        assert data["email"] == "employer@test.com"
        assert data["org"]["id"] == "org-001"


# ---------------------------------------------------------------------------
# GET /me
# ---------------------------------------------------------------------------

class TestGetMe:

    def test_me_with_no_org(self):
        """User authenticated as employer but has no org yet."""
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=None)
            resp = client.get("/api/employer/me")
        assert resp.status_code == 200
        assert resp.json()["org"] is None


# ---------------------------------------------------------------------------
# POST /roles
# ---------------------------------------------------------------------------

class TestCreateRole:

    def test_creates_role_with_draft_status(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_role,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_role.return_value.create_role = AsyncMock(return_value=_make_role())
            resp = client.post("/api/employer/roles", json={"title": "Backend Engineer"})

        assert resp.status_code == 200
        body = resp.json()
        assert body["title"] == "Backend Engineer"
        assert body["status"] == "draft"
        assert body["org_id"] == "org-001"

    def test_missing_title_returns_422(self):
        app = _build_app(_employer_user())
        with TestClient(app) as client:
            resp = client.post("/api/employer/roles", json={})
        assert resp.status_code == 422

    def test_empty_title_returns_422(self):
        """Pydantic rejects empty-string title (min_length=1 via str type)."""
        app = _build_app(_employer_user())
        with TestClient(app) as client:
            # Title is provided but as empty string — Pydantic should reject
            resp = client.post("/api/employer/roles", json={"title": ""})
        # FastAPI / Pydantic validates required non-empty — 422 or 400 acceptable
        # but at minimum must not be 200
        assert resp.status_code in (400, 422)

    def test_no_org_returns_400(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=None)
            resp = client.post("/api/employer/roles", json={"title": "SWE"})
        assert resp.status_code == 400
        assert "org" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# GET /roles
# ---------------------------------------------------------------------------

class TestListRoles:

    def test_returns_role_list(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_role,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_role.return_value.get_roles_for_org = AsyncMock(
                return_value=[_make_role(), _make_role(role_id="role-002", title="DevOps")]
            )
            resp = client.get("/api/employer/roles")

        assert resp.status_code == 200
        body = resp.json()
        assert isinstance(body, list)
        assert len(body) == 2
        assert body[0]["id"] == "role-001"

    def test_no_org_returns_empty_list(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=None)
            resp = client.get("/api/employer/roles")

        assert resp.status_code == 200
        assert resp.json() == []


# ---------------------------------------------------------------------------
# GET /roles/{role_id}
# ---------------------------------------------------------------------------

class TestGetRole:

    def test_returns_owned_role(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_role,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_role.return_value.get_role = AsyncMock(return_value=_make_role())
            resp = client.get("/api/employer/roles/role-001")

        assert resp.status_code == 200
        assert resp.json()["id"] == "role-001"

    def test_unknown_role_returns_404(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_role,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_role.return_value.get_role = AsyncMock(return_value=None)
            resp = client.get("/api/employer/roles/nonexistent")

        assert resp.status_code == 404

    def test_cross_org_role_returns_404(self):
        """Org isolation: a role owned by org-other must return 404 for org-mine."""
        from employer.models.employer import EmployerOrg, EmployerRole

        my_org = EmployerOrg(id="org-mine", name="Mine", industry="tech", company_size="10")
        other_role = EmployerRole(
            id="role-other", org_id="org-other",
            created_by="user-other", title="Secret Role", status="draft",
        )

        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_role,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=my_org)
            mock_role.return_value.get_role = AsyncMock(return_value=other_role)
            resp = client.get("/api/employer/roles/role-other")

        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# PATCH /roles/{role_id}
# ---------------------------------------------------------------------------

class TestPatchRole:

    def test_title_patch_returns_updated_role(self):
        updated = _make_role(title="Senior Backend Engineer")
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_svc,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_svc.return_value.get_role = AsyncMock(return_value=_make_role())
            mock_svc.return_value.patch_role = AsyncMock(return_value=updated)
            resp = client.patch(
                "/api/employer/roles/role-001",
                json={"title": "Senior Backend Engineer"},
            )

        assert resp.status_code == 200
        assert resp.json()["title"] == "Senior Backend Engineer"

    def test_invalid_status_transition_returns_400(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_svc,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_svc.return_value.get_role = AsyncMock(return_value=_make_role())
            mock_svc.return_value.patch_role = AsyncMock(
                side_effect=ValueError("Invalid status transition: draft → filled")
            )
            resp = client.patch(
                "/api/employer/roles/role-001",
                json={"status": "filled"},
            )

        assert resp.status_code == 400
        assert "transition" in resp.json()["detail"].lower()

    def test_unknown_role_returns_404(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_svc,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_svc.return_value.get_role = AsyncMock(return_value=None)
            resp = client.patch("/api/employer/roles/nonexistent", json={"title": "X"})

        assert resp.status_code == 404

    def test_cross_org_patch_returns_404(self):
        """Employer cannot PATCH another org's role."""
        from employer.models.employer import EmployerOrg, EmployerRole

        my_org = EmployerOrg(id="org-mine", name="Mine", industry="tech", company_size="10")
        other_role = EmployerRole(
            id="role-other", org_id="org-other",
            created_by="user-other", title="Other", status="draft",
        )

        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_svc,
            TestClient(app) as client,
        ):
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=my_org)
            mock_svc.return_value.get_role = AsyncMock(return_value=other_role)
            resp = client.patch("/api/employer/roles/role-other", json={"title": "Hijack"})

        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# POST /livekit/token
# ---------------------------------------------------------------------------

class TestLiveKitToken:

    def test_missing_role_id_returns_422(self):
        app = _build_app(_employer_user())
        with TestClient(app) as client:
            resp = client.post("/api/employer/livekit/token", json={})
        assert resp.status_code == 422

    def test_unknown_role_returns_404(self):
        app = _build_app(_employer_user())
        # settings is imported inside the function body, so patch the module object
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.OrgService"
            ) as mock_org,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "employer.routes.employer_routes.RoleService"
            ) as mock_svc,
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "config.settings.settings"
            ) as mock_settings,
            TestClient(app, raise_server_exceptions=False) as client,
        ):
            mock_settings.LIVEKIT_API_KEY = "test-key"
            mock_settings.LIVEKIT_API_SECRET = "test-secret"
            mock_org.return_value.get_org_for_user = AsyncMock(return_value=_make_org())
            mock_svc.return_value.get_role = AsyncMock(return_value=None)
            resp = client.post("/api/employer/livekit/token", json={"role_id": "nonexistent"})

        assert resp.status_code == 404

    def test_no_livekit_credentials_returns_503(self):
        app = _build_app(_employer_user())
        with (
            __import__("unittest.mock", fromlist=["patch"]).patch(
                "config.settings.settings"
            ) as mock_settings,
            TestClient(app, raise_server_exceptions=False) as client,
        ):
            mock_settings.LIVEKIT_API_KEY = ""
            mock_settings.LIVEKIT_API_SECRET = ""
            resp = client.post("/api/employer/livekit/token", json={"role_id": "role-001"})

        assert resp.status_code == 503
