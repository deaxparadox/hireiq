"""Unit tests for the 30-min positioning-advice cache."""

import time

import pytest

from services.intelligence import positioning_advice_service as svc


@pytest.fixture(autouse=True)
def _clear_cache():
    svc._advice_cache.clear()
    svc._advice_cache_locks.clear()
    yield
    svc._advice_cache.clear()
    svc._advice_cache_locks.clear()


def test_cache_key_is_stable_for_skill_order():
    # Skill list order shouldn't bust the cache — the key normalises by
    # lowercasing + sorting before hashing.
    k1 = svc._advice_cache_key("Acme", ["Python", "Go"], "Engineer")
    k2 = svc._advice_cache_key("acme", ["go", "python"], "engineer")
    assert k1 == k2


def test_cache_key_distinct_for_different_company():
    k1 = svc._advice_cache_key("Acme", ["Python"], "Engineer")
    k2 = svc._advice_cache_key("Beta", ["Python"], "Engineer")
    assert k1 != k2


def test_cache_set_and_get_roundtrip():
    key = svc._advice_cache_key("Acme", ["Python"], "Engineer")
    svc._advice_cache_set(key, ["tip 1", "tip 2"])
    assert svc._advice_cache_get(key) == ["tip 1", "tip 2"]


def test_cache_get_returns_none_after_ttl(monkeypatch):
    # Force a tiny TTL so the test doesn't sleep for half an hour.
    monkeypatch.setattr(svc, "_ADVICE_CACHE_TTL_S", 0.01)
    key = svc._advice_cache_key("Acme", ["Python"], "Engineer")
    svc._advice_cache_set(key, ["tip 1"])
    assert svc._advice_cache_get(key) == ["tip 1"]
    time.sleep(0.02)
    assert svc._advice_cache_get(key) is None


@pytest.mark.asyncio
async def test_generate_positioning_advice_uses_cache(monkeypatch):
    """Second call with same (company, skills, role) skips the LLM."""
    service = svc.PositioningAdviceService()

    call_count = {"n": 0}

    async def fake_generate_from_signals(
        signals, user_skills, target_role, user_profile,
    ):
        call_count["n"] += 1
        return [f"tip from llm #{call_count['n']}", "second tip"]

    monkeypatch.setattr(
        service, "_generate_advice_from_signals", fake_generate_from_signals,
    )

    company = {"name": "Acme", "tech_stack": ["python"]}
    profile = {"resume_skills": ["Python", "Go"], "target_role": "Engineer"}

    first = await service.generate_positioning_advice(company, profile)
    second = await service.generate_positioning_advice(company, profile)

    assert call_count["n"] == 1, "second call should hit the cache"
    assert first == second
