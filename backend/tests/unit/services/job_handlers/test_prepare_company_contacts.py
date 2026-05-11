"""
Unit tests for the prepare_company_contacts job handler (audit D2).

We don't call Apollo/Prospeo. The ContactService is monkey-patched with
a fake whose get_contacts_for_company returns a canned response, so we
verify:
  - the handler forwards every payload field to the service in the right
    keyword,
  - missing required fields raise ValueError (so the queue retries / marks
    failed),
  - invalid tier raises ValueError,
  - a successful call logs the summary at INFO.
"""

from __future__ import annotations

import logging
import pytest
from typing import Any, Dict, List, Optional


class _FakeContactsResponse:
    def __init__(self, contacts: Optional[List[Any]] = None, cache_status: str = "miss") -> None:
        self.contacts = contacts or []
        self.cache_status = cache_status


class _FakeContactService:
    """Records every kwarg the handler passes so the test can assert."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self._response = _FakeContactsResponse(contacts=[{"id": "c1"}, {"id": "c2"}], cache_status="miss")

    async def get_contacts_for_company(self, **kwargs: Any) -> _FakeContactsResponse:
        self.calls.append(kwargs)
        return self._response


@pytest.fixture
def fake_service(monkeypatch):
    svc = _FakeContactService()
    # Patch BOTH the canonical path AND the inside-function import path the
    # handler uses (`from services.contacts.contact_service import get_contact_service`).
    monkeypatch.setattr(
        "services.contacts.contact_service.get_contact_service",
        lambda: svc,
    )
    return svc


@pytest.mark.asyncio
async def test_handler_forwards_payload_fields(fake_service):
    from services.job_handlers.prepare_company_contacts import handle_prepare_company_contacts

    payload = {
        "company_name": "Acme",
        "tier": "A",
        "company_id": "co-1",
        "company_domain": "acme.com",
        "company_data": {"is_startup": True},
        "target_role": "ML Engineer",
        "industry": "Information",
    }
    await handle_prepare_company_contacts(payload, user_id="user-42")

    assert len(fake_service.calls) == 1
    call = fake_service.calls[0]
    assert call["company_name"] == "Acme"
    assert call["tier"] == "A"
    assert call["company_id"] == "co-1"
    assert call["company_domain"] == "acme.com"
    assert call["company_data"] == {"is_startup": True}
    assert call["target_role"] == "ML Engineer"
    assert call["industry"] == "Information"
    # Optional fields that weren't in the payload are forwarded as None.
    assert call["target_function"] is None
    assert call["user_location"] is None


@pytest.mark.asyncio
async def test_handler_logs_summary_on_success(fake_service, caplog):
    from services.job_handlers.prepare_company_contacts import handle_prepare_company_contacts

    caplog.set_level(logging.INFO, logger="services.job_handlers.prepare_company_contacts")
    await handle_prepare_company_contacts(
        {"company_name": "Acme", "tier": "B"}, user_id="user-42"
    )
    msgs = [r.getMessage() for r in caplog.records]
    summary = [m for m in msgs if "PREPARE_CONTACTS_DONE" in m]
    assert summary, f"no done-log found in {msgs}"
    line = summary[0]
    assert "company=Acme" in line
    assert "tier=B" in line
    assert "contacts=2" in line  # fake returns 2
    assert "cache=miss" in line


@pytest.mark.asyncio
async def test_handler_rejects_missing_company_name(fake_service):
    from services.job_handlers.prepare_company_contacts import handle_prepare_company_contacts
    with pytest.raises(ValueError, match="company_name"):
        await handle_prepare_company_contacts({"tier": "A"}, user_id="u")


@pytest.mark.asyncio
async def test_handler_rejects_invalid_tier(fake_service):
    from services.job_handlers.prepare_company_contacts import handle_prepare_company_contacts
    with pytest.raises(ValueError, match="invalid tier"):
        await handle_prepare_company_contacts(
            {"company_name": "Acme", "tier": "Z"}, user_id="u"
        )


@pytest.mark.asyncio
async def test_handler_registered_under_correct_job_type():
    """Sanity-check the @register_handler('prepare_company_contacts')."""
    from services import job_queue
    from services.job_handlers import prepare_company_contacts  # noqa: F401
    assert "prepare_company_contacts" in job_queue.JOB_HANDLERS
