import json
import sys
import types
from pathlib import Path

import pytest

_backend = Path(__file__).resolve().parent.parent.parent
if str(_backend) not in sys.path:
    sys.path.insert(0, str(_backend))

from agents.background_assessment import run_background_assessment


class _FakeUpsertQuery:
    def __init__(self, sink):
        self._sink = sink

    def execute(self):
        self._sink["executed"] = True
        return types.SimpleNamespace(data=[{"ok": True}])


class _FakeTable:
    def __init__(self, sink):
        self._sink = sink

    def upsert(self, payload, on_conflict):
        self._sink["payload"] = payload
        self._sink["on_conflict"] = on_conflict
        return _FakeUpsertQuery(self._sink)


class _FakeSupabaseClient:
    def __init__(self, sink):
        self._sink = sink

    def table(self, name):
        self._sink["table"] = name
        return _FakeTable(self._sink)


@pytest.mark.asyncio
async def test_background_assessment_omits_nonexistent_assessment_summary_column(monkeypatch):
    """Assessment persistence should match the live table schema."""
    sink = {}

    fake_response = types.SimpleNamespace(
        choices=[
            types.SimpleNamespace(
                message=types.SimpleNamespace(
                    content=json.dumps(
                        {
                            "scores": {
                                "communication_clarity": 0.7,
                                "technical_depth": 0.6,
                                "domain_expertise": 0.5,
                                "problem_solving_rigor": 0.8,
                                "ownership_accountability": 0.9,
                                "experience_consistency": 0.6,
                                "impact_evidence": 0.4,
                                "overall_credibility": 0.75,
                            },
                            "evidence": {"communication_clarity": "Clear answer"},
                            "confidence": "high",
                            "assessment_summary": "Strong candidate overall.",
                        }
                    )
                )
            )
        ]
    )

    class _FakeAsyncOpenAI:
        def __init__(self):
            self.chat = types.SimpleNamespace(
                completions=types.SimpleNamespace(create=self._create)
            )

        async def _create(self, **kwargs):
            return fake_response

    monkeypatch.setitem(sys.modules, "openai", types.SimpleNamespace(AsyncOpenAI=_FakeAsyncOpenAI))
    monkeypatch.setitem(
        sys.modules,
        "agents.database",
        types.SimpleNamespace(supabase_client=_FakeSupabaseClient(sink)),
    )

    transcript = "User: " + ("I led a team and shipped features. " * 20)
    await run_background_assessment("user-123", transcript, resume_email="person@company.com")

    assert sink["table"] == "user_assessments"
    assert sink["on_conflict"] == "user_id"
    assert sink["executed"] is True
    assert sink["payload"]["resume_email"] == "person@company.com"
    assert "assessment_summary" not in sink["payload"]
