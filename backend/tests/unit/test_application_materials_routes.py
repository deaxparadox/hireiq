import httpx
import pytest
from httpx import ASGITransport

from middleware.auth import AuthenticatedUser


def _fake_user() -> AuthenticatedUser:
    return AuthenticatedUser(
        {
            "sub": "user-123",
            "email": "app-materials@example.com",
            "exp": 9999999999,
            "role": "authenticated",
        }
    )


@pytest.mark.asyncio
async def test_cover_letter_endpoint_returns_service_payload(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    async def _generate_cover_letter(**kwargs):
        assert kwargs["user_id"] == "user-123"
        assert kwargs["company_id"] == "company-456"
        assert kwargs["job_id"] == "job-789"
        assert kwargs["tone"] == "professional"
        return {
            "tone": "professional",
            "company_id": "company-456",
            "job_id": "job-789",
            "company_name": "Acme",
            "job_title": "Backend Engineer",
            "matched_skills": ["Python", "FastAPI"],
            "sections": {
                "opening": "Opening text.",
                "value_proposition": "Value text.",
                "achievements": "Achievement text.",
                "closing": "Closing text.",
            },
        }

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr(
        "routes.application_materials_routes.cover_letter_service.generate_cover_letter",
        _generate_cover_letter,
    )

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/apiv1/api/application-materials/cover-letter",
            headers={"Authorization": "Bearer fake-token"},
            json={
                "company_id": "company-456",
                "job_id": "job-789",
                "tone": "professional",
            },
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["company_name"] == "Acme"
    assert payload["sections"]["achievements"] == "Achievement text."


@pytest.mark.asyncio
async def test_cover_letter_endpoint_returns_400_for_invalid_context(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    async def _generate_cover_letter(**_kwargs):
        raise ValueError("Job does not belong to the requested company")

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr(
        "routes.application_materials_routes.cover_letter_service.generate_cover_letter",
        _generate_cover_letter,
    )

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/apiv1/api/application-materials/cover-letter",
            headers={"Authorization": "Bearer fake-token"},
            json={
                "company_id": "company-456",
                "job_id": "job-789",
                "tone": "formal",
            },
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "Job does not belong to the requested company"


@pytest.mark.asyncio
async def test_tailored_resume_endpoint_returns_service_payload(monkeypatch):
    from main import app

    async def _validate_token(_token: str):
        return _fake_user()

    async def _generate_tailored_resume(**kwargs):
        assert kwargs["user_id"] == "user-123"
        assert kwargs["company_id"] == "company-456"
        assert kwargs["job_id"] == "job-789"
        return {
            "company_id": "company-456",
            "job_id": "job-789",
            "company_name": "Acme",
            "job_title": "Backend Engineer",
            "match_score": 74,
            "changes": ["Moved backend experience to the top."],
            "highlighted_skills": ["Python", "FastAPI"],
            "missing_skills": ["Kubernetes"],
            "rendered_html": "<html><body>Resume</body></html>",
            "from_cache": False,
        }

    monkeypatch.setattr("middleware.auth.jwt_validator.validate_token", _validate_token)
    monkeypatch.setattr(
        "routes.application_materials_routes.tailored_resume_service.generate_tailored_resume",
        _generate_tailored_resume,
    )

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/apiv1/api/application-materials/resume",
            headers={"Authorization": "Bearer fake-token"},
            json={
                "company_id": "company-456",
                "job_id": "job-789",
            },
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["match_score"] == 74
    assert payload["highlighted_skills"] == ["Python", "FastAPI"]
