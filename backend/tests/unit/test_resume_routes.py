import httpx
import pytest
from httpx import ASGITransport

from middleware.auth import AuthenticatedUser


def _fake_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        {
            "sub": "user-123",
            "email": "resume@example.com",
            "exp": 9999999999,
            "role": "authenticated",
        }
    )


@pytest.mark.asyncio
async def test_raw_cv_download_returns_text_attachment(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    async def _get_user_profile(_user_id: str):
        return {
            "raw_cv_text": "Example raw CV text",
            "raw_cv_filename": "candidate_resume.pdf",
        }

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr("routes.resume_routes.get_user_profile", _get_user_profile)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/apiv1/user/raw-cv",
            headers={"Authorization": "Bearer fake-token"},
        )

    assert response.status_code == 200
    assert response.text == "Example raw CV text"
    assert 'attachment; filename="candidate_resume-raw.txt"' == response.headers["content-disposition"]


@pytest.mark.asyncio
async def test_raw_cv_download_returns_404_when_missing(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    async def _get_user_profile(_user_id: str):
        return {
            "raw_cv_text": "",
            "raw_cv_filename": "candidate_resume.pdf",
        }

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr("routes.resume_routes.get_user_profile", _get_user_profile)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/apiv1/user/raw-cv",
            headers={"Authorization": "Bearer fake-token"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "No raw CV is available for download"
