import sys
from pathlib import Path

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from agents.post_voice_tasks import can_generate_persona, run_post_voice_tasks


def test_can_generate_persona_requires_target_role_and_skills():
    assert can_generate_persona({"target_role": "Engineer", "resume_skills": ["Python"]}) is True
    assert can_generate_persona({"target_role": "Engineer", "resume_skills": "Python"}) is True
    assert can_generate_persona({"target_role": "Engineer", "resume_skills": []}) is False
    assert can_generate_persona({"resume_skills": ["Python"]}) is False


@pytest.mark.asyncio
async def test_run_post_voice_tasks_generates_persona_and_lmr(monkeypatch):
    calls = {"persona": [], "persist": [], "lmr": []}

    async def fake_load_profile(user_id: str):
        return {
            "target_role": "Engineer",
            "resume_skills": ["Python", "SQL"],
            "target_industry": "FinTech",
        }

    async def fake_generate_persona(profile_data, user_id: str):
        calls["persona"].append((profile_data, user_id))

        class _FakePersona:
            def dict(self):
                return {"persona": {"headline": "Engineer"}, "metadata": {"llm_calls": 1}}

        return _FakePersona()

    async def fake_persist_persona(user_id: str, persona_payload, profile_hash=None):
        calls["persist"].append((user_id, persona_payload))

    async def fake_generate_lmr(user_id: str, profile):
        calls["lmr"].append((user_id, profile))

    monkeypatch.setattr("agents.post_voice_tasks._load_latest_profile", fake_load_profile)
    monkeypatch.setattr("agents.post_voice_tasks._generate_persona_summary", fake_generate_persona)
    monkeypatch.setattr("agents.post_voice_tasks._persist_persona_summary", fake_persist_persona)
    monkeypatch.setattr("agents.post_voice_tasks._generate_lmr", fake_generate_lmr)

    await run_post_voice_tasks("user-123")

    assert len(calls["persona"]) == 1
    assert calls["persona"][0][1] == "user-123"
    assert len(calls["persist"]) == 1
    assert calls["persist"][0][0] == "user-123"
    assert len(calls["lmr"]) == 1
    assert calls["lmr"][0][0] == "user-123"


@pytest.mark.asyncio
async def test_run_post_voice_tasks_skips_when_minimum_profile_missing(monkeypatch):
    calls = {"persona": 0, "persist": 0, "lmr": 0}

    async def fake_load_profile(user_id: str):
        return {"current_role": "Engineer", "resume_skills": []}

    async def fake_generate_persona(profile_data, user_id: str):
        calls["persona"] += 1
        return None

    async def fake_persist_persona(user_id: str, persona_payload):
        calls["persist"] += 1

    async def fake_generate_lmr(user_id: str, profile):
        calls["lmr"] += 1

    monkeypatch.setattr("agents.post_voice_tasks._load_latest_profile", fake_load_profile)
    monkeypatch.setattr("agents.post_voice_tasks._generate_persona_summary", fake_generate_persona)
    monkeypatch.setattr("agents.post_voice_tasks._persist_persona_summary", fake_persist_persona)
    monkeypatch.setattr("agents.post_voice_tasks._generate_lmr", fake_generate_lmr)

    await run_post_voice_tasks("user-123")

    assert calls == {"persona": 0, "persist": 0, "lmr": 0}
