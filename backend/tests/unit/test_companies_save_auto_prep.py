"""
Unit tests for the auto-prep wiring on /companies/save (audit D2).

We don't exercise the FastAPI endpoint — that requires the full app
stack. Instead we directly call the gating helper
`_maybe_enqueue_contact_prep` and assert it enqueues (or doesn't)
according to the gating rules:

  - match_quality "role_match" + db source + company_id   → enqueue
  - match_quality "skills_match" + db source + company_id → enqueue
  - match_quality "explore"                                → SKIP
  - match_quality None                                     → SKIP
  - source != "db"                                         → SKIP
  - company_id missing                                     → SKIP
  - enqueue() raises                                       → SWALLOWED (save must succeed)

The enqueue() function is monkey-patched with a recording fake so we
verify exactly what payload would have been written.
"""

from __future__ import annotations

import pytest
from typing import Any, Dict, List, Optional


class _Captured:
    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self.raise_with: Optional[Exception] = None

    async def __call__(self, job_type: str, payload: Dict[str, Any], **kwargs: Any):
        self.calls.append({"job_type": job_type, "payload": payload, **kwargs})
        if self.raise_with is not None:
            raise self.raise_with
        return {"id": f"job-{len(self.calls)}"}


@pytest.fixture
def fake_enqueue(monkeypatch):
    captured = _Captured()
    # Patch the symbol at its source — inside-function imports in
    # _maybe_enqueue_contact_prep resolve through services.job_queue.
    monkeypatch.setattr("services.job_queue.enqueue", captured)
    return captured


def _make_request(
    *,
    source: str = "db",
    company_id: Optional[str] = "co-1",
    match_quality: Optional[str] = "role_match",
    company_data_extras: Optional[Dict[str, Any]] = None,
    search_filters: Optional[Dict[str, Any]] = None,
):
    """Build a SaveCompanyRequest-shaped object the gating helper accepts."""
    from routes.companies_routes import SaveCompanyRequest

    company_data: Dict[str, Any] = {
        "name": "Acme",
        "industry": "Information",
    }
    if match_quality is not None:
        company_data["match_quality"] = match_quality
    if company_data_extras:
        company_data.update(company_data_extras)

    return SaveCompanyRequest(
        company_data=company_data,
        chat_id="chat-1",
        search_context={
            "query": "ml engineer",
            "intent": "search",
            "filters": search_filters or {"target_role": "Machine Learning Engineer"},
        },
        status="interested",
        source=source,
        company_id=company_id,
    )


# ---- gating rules --------------------------------------------------------- #

@pytest.mark.asyncio
async def test_enqueues_on_role_match_db(fake_enqueue):
    from routes.companies_routes import _maybe_enqueue_contact_prep
    await _maybe_enqueue_contact_prep(
        user_id="user-42",
        request=_make_request(match_quality="role_match"),
        company_name="Acme",
        company_industry="Information",
    )
    assert len(fake_enqueue.calls) == 1
    call = fake_enqueue.calls[0]
    assert call["job_type"] == "prepare_company_contacts"
    assert call["payload"]["tier"] == "A"  # role_match → A
    assert call["payload"]["company_name"] == "Acme"
    assert call["payload"]["company_id"] == "co-1"
    assert call["payload"]["target_role"] == "Machine Learning Engineer"
    assert call["user_id"] == "user-42"
    assert call["idempotency_key"] == "contacts:user-42:co-1"


@pytest.mark.asyncio
async def test_enqueues_on_skills_match_with_tier_b(fake_enqueue):
    from routes.companies_routes import _maybe_enqueue_contact_prep
    await _maybe_enqueue_contact_prep(
        user_id="user-42",
        request=_make_request(match_quality="skills_match"),
        company_name="Acme",
        company_industry="Information",
    )
    assert len(fake_enqueue.calls) == 1
    assert fake_enqueue.calls[0]["payload"]["tier"] == "B"


@pytest.mark.asyncio
async def test_skips_on_explore_match_quality(fake_enqueue):
    from routes.companies_routes import _maybe_enqueue_contact_prep
    await _maybe_enqueue_contact_prep(
        user_id="u",
        request=_make_request(match_quality="explore"),
        company_name="Acme",
        company_industry=None,
    )
    assert fake_enqueue.calls == []


@pytest.mark.asyncio
async def test_skips_when_match_quality_missing(fake_enqueue):
    from routes.companies_routes import _maybe_enqueue_contact_prep
    await _maybe_enqueue_contact_prep(
        user_id="u",
        request=_make_request(match_quality=None),
        company_name="Acme",
        company_industry=None,
    )
    assert fake_enqueue.calls == []


@pytest.mark.asyncio
async def test_skips_when_source_is_llm(fake_enqueue):
    from routes.companies_routes import _maybe_enqueue_contact_prep
    await _maybe_enqueue_contact_prep(
        user_id="u",
        request=_make_request(source="llm", match_quality="role_match"),
        company_name="Acme",
        company_industry=None,
    )
    assert fake_enqueue.calls == []


@pytest.mark.asyncio
async def test_skips_when_company_id_missing(fake_enqueue):
    from routes.companies_routes import _maybe_enqueue_contact_prep
    await _maybe_enqueue_contact_prep(
        user_id="u",
        request=_make_request(source="db", company_id=None, match_quality="role_match"),
        company_name="Acme",
        company_industry=None,
    )
    assert fake_enqueue.calls == []


@pytest.mark.asyncio
async def test_enqueue_failure_is_swallowed(fake_enqueue):
    """If the queue raises, the save endpoint MUST still succeed.
    The gating helper logs + returns; no exception propagates."""
    from routes.companies_routes import _maybe_enqueue_contact_prep

    fake_enqueue.raise_with = RuntimeError("supabase unavailable")
    # Should NOT raise.
    await _maybe_enqueue_contact_prep(
        user_id="u",
        request=_make_request(match_quality="role_match"),
        company_name="Acme",
        company_industry=None,
    )
    # The call was attempted (which is what raised).
    assert len(fake_enqueue.calls) == 1
