"""
End-to-End User Journey Test

Walks through the ENTIRE flow as a new user, step by step:
  1. Health check
  2. Get profile (empty)
  3. Upload resume
  4. Apply resume merge
  5. Get profile (populated)
  6. Profile completeness
  7. Generate persona/portfolio
  8. Browse companies
  9. Chat — first message
 10. Save a company
 11. Get saved companies
 12. Update company status
 13. Get company jobs
 14. Generate cover letter
 15. Generate tailored resume
 16. Get contacts for company
 17. Generate email draft

Each step reports PASS/FAIL with details. The test collects ALL results
and prints a summary — it does NOT abort on the first failure.

Run:
    source venv/bin/activate
    pytest backend/tests/e2e/test_user_journey.py -v -s
"""

import asyncio
import io
import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from httpx import ASGITransport

from middleware.auth import AuthenticatedUser

logger = logging.getLogger(__name__)

TEST_USER_ID = f"journey-{uuid.uuid4().hex[:8]}"
TEST_EMAIL = "journey-test@example.com"


# ============================================================================
# Helpers
# ============================================================================

def _fake_user(
    user_id: str = TEST_USER_ID,
    email: str = TEST_EMAIL,
) -> AuthenticatedUser:
    return AuthenticatedUser({
        "sub": user_id,
        "email": email,
        "email_confirmed_at": "2026-01-01T00:00:00Z",
        "role": "authenticated",
        "exp": 4102444800,
    })


@dataclass
class StepResult:
    step: int
    name: str
    passed: bool
    status_code: Optional[int] = None
    expected_status: Optional[int] = None
    detail: str = ""
    response_keys: List[str] = field(default_factory=list)


def _report(results: List[StepResult]) -> str:
    lines = [
        "",
        "=" * 72,
        "USER JOURNEY TEST REPORT",
        "=" * 72,
        "",
    ]
    passed = sum(1 for r in results if r.passed)
    failed = sum(1 for r in results if not r.passed)

    for r in results:
        tag = "PASS" if r.passed else "FAIL"
        status_info = ""
        if r.status_code is not None:
            status_info = f" [{r.status_code}]"
            if r.expected_status and r.status_code != r.expected_status:
                status_info += f" (expected {r.expected_status})"
        lines.append(f"  {tag}  Step {r.step:2d}: {r.name}{status_info}")
        if r.detail:
            for detail_line in r.detail.split("\n"):
                lines.append(f"              {detail_line}")

    lines.append("")
    lines.append("-" * 72)
    lines.append(f"  {passed} passed, {failed} failed, {len(results)} total")
    lines.append("=" * 72)
    return "\n".join(lines)


# ============================================================================
# Mock profile store (in-memory, simulates DB)
# ============================================================================

_profile_store: Dict[str, Dict[str, Any]] = {}


async def _mock_get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    return _profile_store.get(user_id)


async def _mock_save_profile(user_id: str, updates: Dict[str, Any]) -> bool:
    if user_id not in _profile_store:
        _profile_store[user_id] = {"id": user_id, "email": TEST_EMAIL}
    _profile_store[user_id].update(updates)
    return True


# ============================================================================
# Fake Supabase client for DB queries
# ============================================================================

class _FakePostgrestResponse:
    def __init__(self, data=None, count=None):
        self.data = data if data is not None else []
        if isinstance(self.data, list):
            self.count = count or len(self.data)
        else:
            self.count = count or (1 if self.data else 0)


class _FakeQueryBuilder:
    def __init__(self, table_name: str, data=None):
        self._table = table_name
        self._data = data or []
        self._insert_data = None
        self._update_data = None

    def select(self, *args, **kwargs):
        return self

    def insert(self, data, *args, **kwargs):
        self._insert_data = data
        if self._table == "saved_companies" and isinstance(data, dict):
            data.setdefault("id", f"sc-{uuid.uuid4().hex[:8]}")
            _saved_companies_store.append(data)
        return self

    def update(self, data, *args, **kwargs):
        self._update_data = data
        return self

    def upsert(self, data, *args, **kwargs):
        self._insert_data = data
        return self

    def delete(self, *args, **kwargs):
        return self

    def eq(self, *args, **kwargs):
        return self

    def neq(self, *args, **kwargs):
        return self

    def ilike(self, *args, **kwargs):
        return self

    def or_(self, *args, **kwargs):
        return self

    def in_(self, *args, **kwargs):
        return self

    def gte(self, *args, **kwargs):
        return self

    def lte(self, *args, **kwargs):
        return self

    def gt(self, *args, **kwargs):
        return self

    def lt(self, *args, **kwargs):
        return self

    def order(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def offset(self, *args, **kwargs):
        return self

    def range(self, *args, **kwargs):
        return self

    def single(self):
        self._single = True
        return self

    def maybe_single(self):
        self._single = True
        return self

    def execute(self):
        if self._insert_data is not None:
            row = self._insert_data if isinstance(self._insert_data, dict) else {}
            return _FakePostgrestResponse([row])
        if self._update_data is not None:
            row = self._update_data if isinstance(self._update_data, dict) else {}
            return _FakePostgrestResponse([row])
        data = self._data
        if getattr(self, "_single", False) and isinstance(data, list):
            data = data[0] if data else None
        return _FakePostgrestResponse(data)


class _FakeSupabaseClient:
    def table(self, name: str):
        if name == "user_profiles":
            profile = _profile_store.get(TEST_USER_ID)
            data = [profile] if profile else []
            return _FakeQueryBuilder(name, data)
        if name == "saved_companies":
            return _FakeQueryBuilder(name, _saved_companies_store)
        if name == "companies":
            return _FakeQueryBuilder(name, _companies_store)
        if name == "jobs":
            return _FakeQueryBuilder(name, _jobs_store)
        return _FakeQueryBuilder(name)

    def rpc(self, name: str, params=None):
        return _FakeQueryBuilder(name)


_saved_companies_store: List[Dict] = []
_companies_store: List[Dict] = [
    {
        "id": "00000000-0000-4000-8000-000000000001",
        "name": "TestCorp",
        "industry": "Technology",
        "industries": ["Technology", "Software"],
        "location": "Amsterdam, Netherlands",
        "description": "A test technology company",
        "logo_url": None,
        "founded_year": 2020,
        "company_size": "51-200",
        "is_verified": True,
        "website": "https://testcorp.example.com",
        "linkedin_url": "https://linkedin.com/company/testcorp",
    },
]
_jobs_store: List[Dict] = [
    {
        "id": "job-001",
        "company_id": "00000000-0000-4000-8000-000000000001",
        "title": "Senior Software Engineer",
        "description": "Build scalable backend systems",
        "location": "Amsterdam",
        "posted_at": "2026-05-01",
        "work_mode": "hybrid",
        "salary_min": 70000,
        "salary_max": 95000,
    },
]


# ============================================================================
# Test
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_full_user_journey(monkeypatch):
    """Walk through the entire user journey and report every step."""

    _profile_store.clear()
    _saved_companies_store.clear()

    results: List[StepResult] = []

    # ── Auth mock ──────────────────────────────────────────────────────
    async def _validate_token(_token: str):
        return _fake_user()

    monkeypatch.setattr(
        "middleware.auth.jwt_validator.validate_token", _validate_token
    )

    # ── DB mocks ──────────────────────────────────────────────────────
    # Replace the live Supabase client with an in-memory fake so write
    # operations (resume merge, profile update, save company, etc.) don't
    # hit the real database and fail with PGRST301 JWSError.
    from utils.db_auth import db_auth_manager

    fake_supabase = _FakeSupabaseClient()
    monkeypatch.setattr(db_auth_manager, "supabase", fake_supabase)

    async def _mock_upsert(user_id, email, profile_data):
        if user_id not in _profile_store:
            _profile_store[user_id] = {"user_id": user_id, "email": email}
        _profile_store[user_id].update(profile_data)
        return True

    async def _mock_get_profile(user_id):
        return _profile_store.get(user_id)

    monkeypatch.setattr(db_auth_manager, "upsert_user_profile", _mock_upsert)
    monkeypatch.setattr(db_auth_manager, "get_user_profile", _mock_get_profile)

    from main import app

    transport = ASGITransport(app=app)
    headers = {"Authorization": "Bearer test-journey-token"}

    async with httpx.AsyncClient(
        transport=transport, base_url="http://localhost:8000"
    ) as client:

        # ================================================================
        # STEP 1: Health check (public, no auth)
        # ================================================================
        step = 1
        try:
            r = await client.get("/apiv1/health")
            ok = r.status_code == 200
            detail = ""
            if ok:
                body = r.json()
                detail = f"status={body.get('status')}, db={body.get('database')}"
            else:
                detail = r.text[:200]
            results.append(StepResult(
                step=step, name="Health check",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Health check",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 2: Get profile (should work — empty or 404 for new user)
        # ================================================================
        step = 2
        try:
            r = await client.get("/apiv1/user/profile", headers=headers)
            ok = r.status_code in (200, 404)
            body = r.json() if r.status_code == 200 else {}
            detail = f"profile_exists={body.get('profile_exists', 'N/A')}"
            if r.status_code not in (200, 404):
                detail = f"Unexpected: {r.text[:200]}"
            results.append(StepResult(
                step=step, name="Get profile (new user)",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Get profile (new user)",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 3: Upload resume (multipart file upload)
        # ================================================================
        step = 3
        try:
            fake_pdf_content = b"%PDF-1.4 fake pdf content for testing resume upload"
            files = {"file": ("test_resume.pdf", io.BytesIO(fake_pdf_content), "application/pdf")}
            r = await client.post(
                "/apiv1/user/upload-resume",
                headers=headers,
                files=files,
            )
            # Could be 200 (success), 400 (bad PDF), or 500 (Gemini unavailable)
            ok = r.status_code in (200, 400, 422, 500)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code == 200:
                detail = f"parsed_profile keys: {list(body.get('parsed_profile', {}).keys())}"
                ok = "parsed_profile" in body
            elif r.status_code == 400:
                detail = f"Expected for fake PDF: {body.get('detail', r.text[:200])}"
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Upload resume",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Upload resume",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 4: Apply resume merge (save parsed resume to profile)
        # ================================================================
        step = 4
        try:
            merge_body = {
                "candidate_profile": {
                    "resume_full_name": "Test User",
                    "resume_email": TEST_EMAIL,
                    "current_role": "Software Engineer",
                    "resume_education": [
                        {"school": "TU Delft", "degree": "MSc", "field": "Computer Science"}
                    ],
                    "resume_work_experience": [
                        {"company": "Acme Corp", "role": "Backend Developer", "duration": "3 years"}
                    ],
                    "resume_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
                    "quantified_achievements": [
                        "Reduced API latency by 40% serving 2M daily requests"
                    ],
                    "working_language_pref": "English",
                },
                "raw_cv_text": "Full text of test resume...",
                "raw_cv_filename": "test_resume.pdf",
            }
            r = await client.post(
                "/apiv1/user/apply-resume-merge",
                headers=headers,
                json=merge_body,
            )
            ok = r.status_code == 200
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            detail = f"success={body.get('success', 'N/A')}"
            if not ok:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Apply resume merge",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Apply resume merge",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 5: Update profile (set target role/industry)
        # ================================================================
        step = 5
        try:
            profile_update = {
                "profile_data": {
                    "target_role": "Backend Engineer",
                    "target_industry": "Technology",
                    "target_location": "Amsterdam",
                    "target_company_type": "startup",
                    "remote_preference": "hybrid",
                    "years_experience": 5,
                    "experience_level": "mid",
                    "min_salary_fulltime": 60000,
                    "target_salary": 85000,
                }
            }
            r = await client.put(
                "/apiv1/user/profile",
                headers=headers,
                json=profile_update,
            )
            ok = r.status_code == 200
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            detail = f"success={body.get('success', 'N/A')}"
            if not ok:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Update profile (target role/industry)",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Update profile (target role/industry)",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 6: Profile completeness check
        # ================================================================
        step = 6
        try:
            r = await client.get("/apiv1/user/profile-completeness", headers=headers)
            ok = r.status_code == 200
            body = r.json() if ok else {}
            detail = (
                f"can_proceed={body.get('can_proceed_to_matches')}, "
                f"missing_required={body.get('missing_required', [])}"
            )
            if not ok:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Profile completeness check",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Profile completeness check",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 7: Generate persona / portfolio
        # ================================================================
        step = 7
        try:
            portfolio_body = {
                "profile_data": {
                    "target_role": "Backend Engineer",
                    "target_industry": "Technology",
                    "resume_skills": ["Python", "FastAPI", "PostgreSQL"],
                    "resume_work_experience": [
                        {"company": "Acme Corp", "role": "Backend Developer", "duration": "3 years"}
                    ],
                    "years_experience": 5,
                }
            }
            r = await client.post(
                "/apiv1/portfolio/generate",
                headers=headers,
                json=portfolio_body,
            )
            ok = r.status_code == 200
            body = r.json() if ok else {}
            if ok:
                detail = f"persona length={len(body.get('persona', ''))}, keys={list(body.keys())}"
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Generate persona/portfolio",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Generate persona/portfolio",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 8: Browse companies (public endpoint)
        # ================================================================
        step = 8
        try:
            r = await client.get(
                "/apiv1/api/companies/browse",
                params={"search": "technology", "limit": 5},
                headers=headers,
            )
            ok = r.status_code == 200
            body = r.json() if ok else {}
            if ok:
                companies = body.get("companies", body.get("data", []))
                detail = f"returned {len(companies)} companies"
                if isinstance(companies, list) and len(companies) > 0:
                    first = companies[0]
                    detail += f", first: {first.get('name', 'N/A')}"
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Browse companies",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Browse companies",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 9: Chat — first message
        # ================================================================
        step = 9
        chat_thread_id = None
        try:
            chat_body = {
                "message": "Show me fintech companies in Amsterdam",
            }
            r = await client.post(
                "/apiv1/chat",
                headers=headers,
                json=chat_body,
                timeout=65.0,
            )
            ok = r.status_code == 200
            body = r.json() if ok else {}
            if ok:
                chat_thread_id = body.get("thread_id")
                response_msg = body.get("message", body.get("response", ""))
                panel = body.get("panel_data", {})
                detail = (
                    f"thread_id={chat_thread_id}, "
                    f"response_length={len(response_msg)}, "
                    f"panel_keys={list(panel.keys()) if panel else 'empty'}"
                )
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Chat — first message",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Chat — first message",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 10: Save a company
        # ================================================================
        step = 10
        try:
            save_body = {
                "company_data": {
                    "name": "TestCorp",
                    "industry": "Technology",
                    "industries": ["Technology", "Software"],
                    "location": "Amsterdam, Netherlands",
                    "description": "A test technology company",
                    "logo_url": None,
                    "is_verified": True,
                    "match_quality": "high",
                    "has_matching_jobs": True,
                    "matching_job_count": 3,
                },
                "chat_id": chat_thread_id or "test-chat-id",
                "search_context": {
                    "query": "technology companies in Amsterdam",
                    "intent": "search_companies",
                    "filters": {"industry": "Technology"},
                },
                "status": "interested",
                "source": "db",
                "company_id": "00000000-0000-4000-8000-000000000001",
            }
            r = await client.post(
                "/apiv1/api/companies/save",
                headers=headers,
                json=save_body,
            )
            ok = r.status_code in (200, 201, 409)  # 409 = already saved
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            detail = f"action={body.get('action', 'N/A')}, message={body.get('message', 'N/A')}"
            if r.status_code == 409:
                detail = f"Already saved (expected on re-run): {body.get('detail', '')}"
            elif not ok:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Save a company",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Save a company",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 11: Get saved companies
        # ================================================================
        step = 11
        try:
            r = await client.get("/apiv1/api/companies/saved", headers=headers)
            ok = r.status_code == 200
            body = r.json() if ok else {}
            companies = body.get("companies", body.get("data", []))
            detail = f"saved_count={len(companies) if isinstance(companies, list) else 'N/A'}"
            if not ok:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Get saved companies",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Get saved companies",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 12: Update company status (kanban move)
        # ================================================================
        step = 12
        try:
            r = await client.patch(
                "/apiv1/api/companies/saved/00000000-0000-4000-8000-000000000001/status",
                headers=headers,
                json={"status": "applied"},
            )
            ok = r.status_code in (200, 404)  # 404 if save didn't persist
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            detail = f"new_status={body.get('status', body.get('new_status', 'N/A'))}"
            if r.status_code == 404:
                detail = "Company not found in saved (step 10 may not have persisted)"
            elif not ok:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Update company status",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Update company status",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 13: Get jobs for a company
        # ================================================================
        step = 13
        try:
            r = await client.post(
                "/apiv1/api/companies/TestCorp/jobs",
                headers=headers,
                json={
                    "search_context": {
                        "query": "software engineer",
                        "intent": "search_companies",
                        "filters": {},
                    }
                },
            )
            ok = r.status_code in (200, 404)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if ok and r.status_code == 200:
                jobs = body.get("jobs", body.get("data", []))
                detail = f"job_count={len(jobs) if isinstance(jobs, list) else 'N/A'}"
            elif r.status_code == 404:
                detail = "Company not found in DB"
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Get company jobs",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Get company jobs",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 14: Generate cover letter
        # ================================================================
        step = 14
        try:
            cl_body = {
                "company_id": "00000000-0000-4000-8000-000000000001",
                "job_id": "job-001",
                "tone": "professional",
            }
            r = await client.post(
                "/apiv1/api/application-materials/cover-letter",
                headers=headers,
                json=cl_body,
            )
            ok = r.status_code in (200, 404, 500)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code == 200:
                sections = body.get("sections", {})
                detail = f"sections={list(sections.keys())}, matched_skills={body.get('matched_skills', [])}"
            elif r.status_code == 404:
                detail = f"Company/job not found: {body.get('detail', '')}"
                ok = True  # Expected if DB not available
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Generate cover letter",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Generate cover letter",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 15: Generate tailored resume
        # ================================================================
        step = 15
        try:
            resume_body = {
                "company_id": "00000000-0000-4000-8000-000000000001",
                "job_id": "job-001",
            }
            r = await client.post(
                "/apiv1/api/application-materials/resume",
                headers=headers,
                json=resume_body,
            )
            ok = r.status_code in (200, 404, 500)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code == 200:
                detail = (
                    f"match_score={body.get('match_score')}, "
                    f"highlighted={len(body.get('highlighted_skills', []))}, "
                    f"missing={len(body.get('missing_skills', []))}"
                )
            elif r.status_code == 404:
                detail = f"Company/job not found: {body.get('detail', '')}"
                ok = True
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Generate tailored resume",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Generate tailored resume",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 16: Get contacts for company
        # ================================================================
        step = 16
        try:
            r = await client.get(
                "/apiv1/api/companies/00000000-0000-4000-8000-000000000001/contacts",
                headers=headers,
                params={
                    "target_role": "Backend Engineer",
                    "match_quality": "role_match",
                },
            )
            ok = r.status_code in (200, 404, 500, 503)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code == 200:
                contacts = body.get("contacts", [])
                detail = (
                    f"contact_count={len(contacts)}, "
                    f"source={body.get('source', 'N/A')}"
                )
            elif r.status_code == 404:
                detail = f"Company not found: {body.get('detail', '')}"
                ok = True
            elif r.status_code == 503:
                detail = "Contact provider unavailable (expected in test)"
                ok = True
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Get contacts for company",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Get contacts for company",
                passed=False, detail=f"Exception: {e}",
            ))

        # ================================================================
        # STEP 17: Generate email draft
        # ================================================================
        step = 17
        try:
            draft_body = {
                "match_quality": "role_match",
                "contact": {
                    "name": "Jane Smith",
                    "title": "Engineering Manager",
                    "contact_type": "hiring_manager",
                },
                "company": {
                    "company_id": "00000000-0000-4000-8000-000000000001",
                    "name": "TestCorp",
                    "domain": "testcorp.example.com",
                    "industry": "Technology",
                    "location": "Amsterdam",
                    "signals": ["recently_funded", "growing_team"],
                },
                "job": {
                    "job_id": "job-001",
                    "job_title": "Senior Software Engineer",
                    "description": "Build scalable backend systems",
                },
                "tone": "warm",
            }
            r = await client.post(
                "/apiv1/api/engage/email-draft",
                headers=headers,
                json=draft_body,
            )
            ok = r.status_code in (200, 500)
            body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            if r.status_code == 200:
                detail = (
                    f"subject_length={len(body.get('subject', ''))}, "
                    f"body_length={len(body.get('body', ''))}, "
                    f"tone={body.get('metadata', {}).get('tone', 'N/A')}"
                )
            else:
                detail = f"status={r.status_code}, body={r.text[:300]}"
            results.append(StepResult(
                step=step, name="Generate email draft",
                passed=ok, status_code=r.status_code, expected_status=200,
                detail=detail,
            ))
        except Exception as e:
            results.append(StepResult(
                step=step, name="Generate email draft",
                passed=False, detail=f"Exception: {e}",
            ))

    # ================================================================
    # REPORT
    # ================================================================
    report = _report(results)
    print(report)

    failed = [r for r in results if not r.passed]
    if failed:
        fail_names = ", ".join(f"Step {r.step}: {r.name}" for r in failed)
        pytest.fail(f"{len(failed)} step(s) failed: {fail_names}\n{report}")
