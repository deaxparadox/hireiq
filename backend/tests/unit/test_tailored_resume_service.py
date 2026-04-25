import pytest

from services.engage.tailored_resume_service import TailoredResumeService, _resume_cache


def test_skill_overlap_identifies_highlighted_and_missing_skills():
    service = TailoredResumeService()

    highlighted, missing = service._skill_overlap(
        {"resume_skills": ["Python", "FastAPI", "SQL"]},
        {
            "title": "Backend Engineer",
            "requirements": "Python, FastAPI, Kubernetes",
            "tags": ["Python", "Kubernetes"],
        },
    )

    assert highlighted == ["Python", "FastAPI"]
    assert "Kubernetes" in missing


@pytest.mark.asyncio
async def test_generate_tailored_resume_uses_cache_for_same_cv(monkeypatch):
    _resume_cache.clear()
    service = TailoredResumeService()

    class FakeQuery:
        def __init__(self, rows):
            self._rows = rows

        def select(self, _fields):
            return self

        def eq(self, _field, _value):
            return self

        def limit(self, _count):
            return self

        def execute(self):
            return type("Result", (), {"data": self._rows})()

    class FakeClient:
        def table(self, name):
            if name == "user_profiles":
                return FakeQuery(
                    [
                        {
                            "resume_full_name": "Jane Doe",
                            "current_role": "Backend Engineer",
                            "target_role": "Senior Backend Engineer",
                            "working_language_pref": "English",
                            "resume_education": [
                                {"school": "State University", "degree": "BSc", "major": "Computer Science", "startYear": "2016", "endYear": "2020"}
                            ],
                            "resume_work_experience": [
                                {
                                    "company": "PastCo",
                                    "role": "Backend Engineer",
                                    "startYear": "2021",
                                    "endYear": "Present",
                                    "description": "Built Python APIs and improved reliability.",
                                },
                                {
                                    "company": "EarlierCo",
                                    "role": "Software Engineer",
                                    "startYear": "2020",
                                    "endYear": "2021",
                                    "description": "Worked across frontend and backend systems.",
                                },
                            ],
                            "resume_skills": ["Python", "FastAPI", "SQL"],
                            "quantified_achievements": ["Improved API latency by 35%"],
                            "raw_cv_text": "Python FastAPI SQL Improved API latency by 35%",
                            "persona_summary_json": {
                                "persona": {
                                    "elevator_pitch": "Backend engineer who ships reliable APIs."
                                }
                            },
                        }
                    ]
                )
            if name == "companies":
                return FakeQuery(
                    [
                        {
                            "id": "company-1",
                            "name": "Acme",
                            "industry": "Software",
                            "description": "Developer platform company",
                        }
                    ]
                )
            if name == "jobs":
                return FakeQuery(
                    [
                        {
                            "id": "job-1",
                            "company_id": "company-1",
                            "title": "Senior Backend Engineer",
                            "description": "Build APIs with Python and FastAPI.",
                            "requirements": "Python, FastAPI, Kubernetes",
                            "tags": ["Python", "Kubernetes"],
                        }
                    ]
                )
            raise AssertionError(f"Unexpected table {name}")

    call_count = {"llm": 0}

    class FakeResponse:
        content = "Tailored backend engineer summary."

    async def _ainvoke(_prompt: str):
        call_count["llm"] += 1
        return FakeResponse()

    class FakeManager:
        supabase = FakeClient()

    monkeypatch.setattr(
        "services.engage.tailored_resume_service.db_auth_manager",
        FakeManager(),
    )
    monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _ainvoke)

    first = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )
    second = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )

    assert first["from_cache"] is False
    assert second["from_cache"] is True
    assert second["match_score"] >= 28
    assert "Tailored backend engineer summary." in second["rendered_html"]
    assert call_count["llm"] == 1


@pytest.mark.asyncio
async def test_generate_tailored_resume_invalidates_cache_when_cv_changes(monkeypatch):
    _resume_cache.clear()
    service = TailoredResumeService()

    state = {"raw_cv_text": "Version one CV", "summary": "Summary one."}

    class FakeQuery:
        def __init__(self, rows_fn):
            self._rows_fn = rows_fn

        def select(self, _fields):
            return self

        def eq(self, _field, _value):
            return self

        def limit(self, _count):
            return self

        def execute(self):
            return type("Result", (), {"data": self._rows_fn()})()

    class FakeClient:
        def table(self, name):
            if name == "user_profiles":
                return FakeQuery(
                    lambda: [
                        {
                            "resume_full_name": "Jane Doe",
                            "current_role": "Backend Engineer",
                            "target_role": "Senior Backend Engineer",
                            "working_language_pref": "English",
                            "resume_education": [],
                            "resume_work_experience": [
                                {
                                    "company": "PastCo",
                                    "role": "Backend Engineer",
                                    "startYear": "2021",
                                    "endYear": "Present",
                                    "description": "Built Python APIs and improved reliability.",
                                }
                            ],
                            "resume_skills": ["Python", "FastAPI", "SQL"],
                            "quantified_achievements": ["Improved API latency by 35%"],
                            "raw_cv_text": state["raw_cv_text"],
                            "persona_summary_json": {"persona": {"elevator_pitch": "Backend engineer."}},
                        }
                    ]
                )
            if name == "companies":
                return FakeQuery(
                    lambda: [
                        {
                            "id": "company-1",
                            "name": "Acme",
                            "industry": "Software",
                            "description": "Developer platform company",
                        }
                    ]
                )
            if name == "jobs":
                return FakeQuery(
                    lambda: [
                        {
                            "id": "job-1",
                            "company_id": "company-1",
                            "title": "Senior Backend Engineer",
                            "description": "Build APIs with Python and FastAPI.",
                            "requirements": "Python, FastAPI",
                            "tags": ["Python"],
                        }
                    ]
                )
            raise AssertionError(f"Unexpected table {name}")

    async def _ainvoke(_prompt: str):
        return type("FakeResponse", (), {"content": state["summary"]})()

    class FakeManager:
        supabase = FakeClient()

    monkeypatch.setattr(
        "services.engage.tailored_resume_service.db_auth_manager",
        FakeManager(),
    )
    monkeypatch.setattr("services.engage.tailored_resume_service.llm.ainvoke", _ainvoke)

    first = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )

    state["raw_cv_text"] = "Version two CV with new content"
    state["summary"] = "Summary two."

    second = await service.generate_tailored_resume(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
    )

    assert first["from_cache"] is False
    assert second["from_cache"] is False
    assert "Summary one." in first["rendered_html"]
    assert "Summary two." in second["rendered_html"]
