import pytest
import httpx

from services.outreach.outreach_limiter import OutreachLimiterService


@pytest.mark.asyncio
async def test_can_send_outreach_blocks_when_database_unavailable():
    service = OutreachLimiterService()
    service._db.is_available = lambda: False

    allowed, reason = await service.can_send_outreach(
        user_id="user-1",
        company_id="company-1",
        contact_id="contact-1",
    )

    assert allowed is False
    assert reason == "Outreach safety checks unavailable"


@pytest.mark.asyncio
async def test_can_send_outreach_blocks_when_checks_error():
    service = OutreachLimiterService()
    service._db.is_available = lambda: True

    class _BrokenTable:
        def select(self, *_args, **_kwargs):
            raise httpx.HTTPError("db down")

    service._db.supabase.table = lambda _name: _BrokenTable()

    allowed, reason = await service.can_send_outreach(
        user_id="user-1",
        company_id="company-1",
        contact_id="contact-1",
    )

    assert allowed is False
    assert reason == "Outreach safety checks unavailable"
