"""
Unit tests for the audit-H1 shown_ids → exclude_ids wiring on the browse
endpoint. We don't drive HTTP — we call the route function directly with
fakes for get_browse_service + get_current_user + get_user_profile so we
can assert exactly what landed in the BrowseService call.

The end-to-end browsing pipeline already has full coverage elsewhere
(test_pipeline_audit_invariants); this file is specifically about the
H1 query-string contract.
"""

from __future__ import annotations

import pytest
from types import SimpleNamespace
from typing import Any, Dict, List, Optional


class _RecordingBrowseService:
    """Records every browse_companies call so the test can introspect."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []

    async def browse_companies(self, **kwargs):
        self.calls.append(dict(kwargs))
        # Return a successful empty result so the route's downstream
        # response-shaping code doesn't crash.
        return SimpleNamespace(
            success=True,
            companies=[],
            total=0,
            apply_now_distribution={"role_match": 0, "skills_match": 0},
            normalized_term=None,
            error_id=None,
            normalized_fields={},
            retrieval_metadata={},
            sort=kwargs.get("sort", "best_match"),
        )


@pytest.fixture
def fake_service(monkeypatch):
    svc = _RecordingBrowseService()
    monkeypatch.setattr(
        "services.user.browse_service.get_browse_service",
        lambda: svc,
    )
    return svc


@pytest.fixture
def anonymous_request(monkeypatch):
    """Patch auth + profile fetch to anonymous so the route runs without
    touching Supabase. shown_ids gating doesn't depend on auth state."""
    monkeypatch.setattr(
        "routes.companies_routes.get_current_user",
        lambda _request: None,
    )

    async def _no_profile(_uid):
        return None

    monkeypatch.setattr("routes.companies_routes.get_user_profile", _no_profile)


# ──────────────────────────────────────────────────────────────────────────── #


@pytest.mark.asyncio
async def test_no_shown_ids_param_forwards_none(fake_service, anonymous_request):
    from routes.companies_routes import browse_companies
    await browse_companies(request=SimpleNamespace())
    assert len(fake_service.calls) == 1
    assert fake_service.calls[0]["exclude_ids"] is None


@pytest.mark.asyncio
async def test_empty_shown_ids_param_forwards_none(fake_service, anonymous_request):
    from routes.companies_routes import browse_companies
    await browse_companies(request=SimpleNamespace(), shown_ids="")
    assert fake_service.calls[0]["exclude_ids"] is None


@pytest.mark.asyncio
async def test_csv_shown_ids_parsed_into_set(fake_service, anonymous_request):
    from routes.companies_routes import browse_companies
    await browse_companies(
        request=SimpleNamespace(),
        shown_ids="co-1,co-2,co-3",
    )
    forwarded = fake_service.calls[0]["exclude_ids"]
    assert forwarded == {"co-1", "co-2", "co-3"}


@pytest.mark.asyncio
async def test_shown_ids_trims_whitespace_and_drops_empties(
    fake_service, anonymous_request
):
    from routes.companies_routes import browse_companies
    await browse_companies(
        request=SimpleNamespace(),
        shown_ids="  co-1 , , co-2 , ",
    )
    assert fake_service.calls[0]["exclude_ids"] == {"co-1", "co-2"}


@pytest.mark.asyncio
async def test_shown_ids_capped_at_100(fake_service, anonymous_request):
    """An attacker stuffing thousands of IDs MUST NOT inflate ranker work."""
    from routes.companies_routes import browse_companies
    ids = [f"co-{i}" for i in range(500)]
    await browse_companies(
        request=SimpleNamespace(),
        shown_ids=",".join(ids),
    )
    forwarded = fake_service.calls[0]["exclude_ids"]
    assert len(forwarded) == 100


@pytest.mark.asyncio
async def test_shown_ids_dedupes_repeated_values(fake_service, anonymous_request):
    from routes.companies_routes import browse_companies
    await browse_companies(
        request=SimpleNamespace(),
        shown_ids="co-1,co-1,co-2,co-1",
    )
    assert fake_service.calls[0]["exclude_ids"] == {"co-1", "co-2"}
