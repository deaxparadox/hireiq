from services.engage.cover_letter_service import CoverLetterService
import pytest


def test_persona_pitch_prefers_pitch_key():
    service = CoverLetterService()

    pitch = service._persona_pitch(
        {
            "persona_summary_json": {
                "persona": {
                    "pitch": "I build reliable backend systems for fast-growing teams."
                }
            }
        }
    )

    assert pitch == "I build reliable backend systems for fast-growing teams."


def test_persona_pitch_falls_back_to_elevator_pitch():
    service = CoverLetterService()

    pitch = service._persona_pitch(
        {
            "persona_summary_json": {
                "persona": {
                    "elevator_pitch": "I build reliable backend systems for fast-growing teams."
                }
            }
        }
    )

    assert pitch == "I build reliable backend systems for fast-growing teams."


def test_skills_overlap_matches_job_text_before_fallback():
    service = CoverLetterService()

    overlap = service._skills_overlap(
        {"resume_skills": ["Python", "FastAPI", "React"]},
        {
            "title": "Backend Engineer",
            "description": "Build APIs with Python and FastAPI.",
            "requirements": "Strong backend development experience",
        },
    )

    assert overlap == ["Python", "FastAPI"]


def test_skills_overlap_falls_back_to_profile_skills_when_job_has_no_match():
    service = CoverLetterService()

    overlap = service._skills_overlap(
        {"resume_skills": "Python, FastAPI, React"},
        {
            "title": "Operations Analyst",
            "description": "Coordinate reporting and business operations.",
            "requirements": "Spreadsheet fluency",
        },
    )

    assert overlap == ["Python", "FastAPI", "React"]


@pytest.mark.asyncio
async def test_generate_cover_letter_reads_profile_company_and_job_from_db(monkeypatch):
    service = CoverLetterService()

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
                            "resume_skills": ["Python", "FastAPI", "SQL"],
                            "resume_work_experience": [
                                {"role": "Backend Engineer", "company": "PastCo", "achievements": ["Improved API latency by 35%"]}
                            ],
                            "raw_cv_text": "Improved API latency by 35% and supported major launches.",
                            "target_role": "Senior Backend Engineer",
                            "current_role": "Backend Engineer",
                            "availability_to_start": "2 weeks",
                            "persona_summary_json": {
                                "persona": {
                                    "pitch": "Backend engineer who ships reliable APIs."
                                }
                            },
                            "quantified_achievements": ["Improved API latency by 35%", "Supported 3 major product launches"],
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
                            "requirements": "Python, FastAPI, SQL",
                            "required_skills": ["Python", "FastAPI"],
                            "categories": ["Backend"],
                        }
                    ]
                )
            raise AssertionError(f"Unexpected table {name}")

    class FakeResponse:
        content = (
            '{"opening":"Opening.","value_proposition":"Value.","achievements":"Achievements.","closing":"Closing."}'
        )

    async def _ainvoke(_prompt: str):
        return FakeResponse()

    class FakeManager:
        supabase = FakeClient()

    monkeypatch.setattr(
        "services.engage.cover_letter_service.db_auth_manager",
        FakeManager(),
    )
    monkeypatch.setattr("services.engage.cover_letter_service.llm.ainvoke", _ainvoke)

    result = await service.generate_cover_letter(
        user_id="user-1",
        company_id="company-1",
        job_id="job-1",
        tone="professional",
    )

    assert result["company_name"] == "Acme"
    assert result["job_title"] == "Senior Backend Engineer"
    assert result["sections"]["opening"] == "Opening."
    assert result["matched_skills"] == ["Python", "FastAPI", "SQL"]
