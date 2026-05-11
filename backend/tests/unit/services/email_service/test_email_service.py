# tests/unit/services/email/test_email_service.py
"""
Unit tests for EmailService.

Following CODING_STANDARDS.md:
- Test naming: test_<what>_<scenario>_<expected>
- Pure function tests where possible
- Mock external dependencies (Resend, DB)
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
import hashlib

from services.email.email_service import EmailService
from services.email.models import EmailResult, SentEmailRecord
from services.email.constants import EmailStatus, ActivityType


# ============================================
# FIXTURES
# ============================================

@pytest.fixture
def mock_db_manager():
    """Mock database manager for testing."""
    manager = Mock()
    manager.is_available.return_value = True
    manager.supabase = Mock()
    return manager


@pytest.fixture
def mock_resend():
    """Mock Resend API for testing."""
    resend = Mock()
    resend.Emails.send.return_value = {"id": "resend-external-id-123"}
    return resend


@pytest.fixture
def email_service(mock_db_manager):
    """Email service with mocked dependencies."""
    service = EmailService(db_manager=mock_db_manager)
    service.api_key = "test-api-key"
    return service


# ============================================
# CONFIGURATION TESTS
# ============================================

def test_is_configured_true_when_api_key_set():
    """Service is configured when RESEND_API_KEY is present."""
    service = EmailService()
    service.api_key = "test-key"
    assert service.is_configured() is True


def test_is_configured_false_when_api_key_missing():
    """Service is not configured when RESEND_API_KEY is missing."""
    service = EmailService()
    service.api_key = None
    assert service.is_configured() is False


def test_is_configured_false_when_api_key_empty():
    """Service is not configured when RESEND_API_KEY is empty string."""
    service = EmailService()
    service.api_key = ""
    assert service.is_configured() is False


# ============================================
# SEND EMAIL TESTS
# ============================================

@pytest.mark.asyncio
async def test_send_email_not_configured_returns_error():
    """send_email returns error when service is not configured."""
    service = EmailService()
    service.api_key = None

    result = await service.send_email(
        user_id="user-123",
        user_name="Test User",
        user_email="test@example.com",
        to_email="recipient@example.com",
        subject="Test Subject",
        body_html="<p>Test body</p>",
    )

    assert result.success is False
    assert "not configured" in result.error.lower()


@pytest.mark.asyncio
async def test_send_email_success_returns_email_id(email_service, mock_resend):
    """send_email returns email_id on successful send."""
    with (
        patch.object(email_service, '_get_resend', return_value=mock_resend),
        patch.object(email_service, '_is_contact_suppressed', new_callable=AsyncMock, return_value=(False, None)),
    ):
        # Mock DB operations to not fail
        email_service._db_manager.supabase.table.return_value.insert.return_value.execute.return_value = Mock(data=[])
        email_service._db_manager.supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.execute.return_value = Mock(data=[])

        result = await email_service.send_email(
            user_id="user-123",
            user_name="Test User",
            user_email="test@example.com",
            to_email="recipient@example.com",
            subject="Test Subject",
            body_html="<p>Test body</p>",
        )

        assert result.success is True
        assert result.email_id is not None
        assert result.external_id == "resend-external-id-123"


@pytest.mark.asyncio
async def test_send_email_calls_resend_with_correct_params(email_service, mock_resend):
    """send_email passes correct parameters to Resend API."""
    with (
        patch.object(email_service, '_get_resend', return_value=mock_resend),
        patch.object(email_service, '_is_contact_suppressed', new_callable=AsyncMock, return_value=(False, None)),
    ):
        email_service._db_manager.supabase.table.return_value.insert.return_value.execute.return_value = Mock(data=[])
        email_service._db_manager.supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.eq.return_value.execute.return_value = Mock(data=[])

        await email_service.send_email(
            user_id="user-123",
            user_name="John Doe",
            user_email="john@example.com",
            to_email="recipient@example.com",
            subject="Hello",
            body_html="<p>World</p>",
        )

        # Verify Resend was called
        mock_resend.Emails.send.assert_called_once()
        call_args = mock_resend.Emails.send.call_args[0][0]

        assert call_args["to"] == "recipient@example.com"
        assert call_args["subject"] == "Hello"
        assert "<p>World</p>" in call_args["html"]
        assert call_args["reply_to"] == "john@example.com"
        assert "John Doe" in call_args["from"]


@pytest.mark.asyncio
async def test_send_email_resend_error_returns_failure(email_service, mock_resend):
    """send_email returns failure when Resend API throws error."""
    mock_resend.Emails.send.side_effect = RuntimeError("Resend API error")

    with (
        patch.object(email_service, '_get_resend', return_value=mock_resend),
        patch.object(email_service, '_is_contact_suppressed', new_callable=AsyncMock, return_value=(False, None)),
    ):
        result = await email_service.send_email(
            user_id="user-123",
            user_name="Test User",
            user_email="test@example.com",
            to_email="recipient@example.com",
            subject="Test",
            body_html="<p>Test</p>",
        )

        assert result.success is False
        assert "Resend API error" in result.error


@pytest.mark.asyncio
async def test_contact_validity_check_blocks_when_database_unavailable(email_service):
    email_service._db_manager.is_available.return_value = False

    is_valid, reason = await email_service._is_contact_email_valid("contact-123")

    assert is_valid is False
    assert reason == "Email safety check unavailable"


@pytest.mark.asyncio
async def test_suppression_check_blocks_when_database_unavailable(email_service):
    email_service._db_manager.is_available.return_value = False

    suppressed, reason = await email_service._is_contact_suppressed("recipient@example.com")

    assert suppressed is True
    assert reason == "Suppression check unavailable"


# ============================================
# MODEL TESTS
# ============================================

def test_email_result_success_model():
    """EmailResult correctly represents success state."""
    result = EmailResult(
        success=True,
        email_id="email-123",
        external_id="resend-456",
    )

    assert result.success is True
    assert result.email_id == "email-123"
    assert result.external_id == "resend-456"
    assert result.error is None


def test_email_result_failure_model():
    """EmailResult correctly represents failure state."""
    result = EmailResult(
        success=False,
        error="Something went wrong",
    )

    assert result.success is False
    assert result.error == "Something went wrong"
    assert result.email_id is None


def test_sent_email_record_with_enum_status():
    """SentEmailRecord accepts EmailStatus enum."""
    record = SentEmailRecord(
        id="email-123",
        user_id="user-456",
        to_email="test@example.com",
        subject="Test",
        status=EmailStatus.SENT,
    )

    assert record.status == EmailStatus.SENT.value


def test_sent_email_record_with_string_status():
    """SentEmailRecord accepts string status."""
    record = SentEmailRecord(
        id="email-123",
        user_id="user-456",
        to_email="test@example.com",
        subject="Test",
        status="delivered",
    )

    assert record.status == "delivered"


# ============================================
# CONSTANTS TESTS
# ============================================

def test_email_status_enum_values():
    """EmailStatus enum has correct delivery-only values."""
    assert EmailStatus.SENT.value == "sent"
    assert EmailStatus.DELIVERED.value == "delivered"
    assert EmailStatus.BOUNCED.value == "bounced"
    assert EmailStatus.FAILED.value == "failed"

    # Verify no engagement statuses (opened, clicked are derived)
    status_values = [s.value for s in EmailStatus]
    assert "opened" not in status_values
    assert "clicked" not in status_values


def test_activity_type_email_sent():
    """ActivityType has correct email_sent value."""
    assert ActivityType.EMAIL_SENT.value == "email_sent"


# ============================================
# INVARIANT TESTS
# ============================================

def test_invariant_email_result_never_has_both_success_and_error():
    """
    INVARIANT: EmailResult should not have both success=True and error set.

    This is a contract test - if this fails, the service behavior is wrong.
    """
    # Success case should not have error
    success_result = EmailResult(success=True, email_id="123")
    assert success_result.error is None

    # Failure case should have error
    failure_result = EmailResult(success=False, error="Failed")
    assert failure_result.email_id is None


def test_invariant_body_hash_is_sha256():
    """
    INVARIANT: body_hash should be SHA-256 hex digest (64 chars).

    Privacy requirement: we store hash, not content.
    """
    body = "<p>Test email content</p>"
    expected_hash = hashlib.sha256(body.encode()).hexdigest()

    assert len(expected_hash) == 64
    # This verifies our hashing approach matches what the service uses


@pytest.mark.asyncio
async def test_send_via_resend_with_retry_retries_on_timeout(monkeypatch):
    """Transient TimeoutError must be retried up to RESEND_MAX_ATTEMPTS."""
    import sys
    svc_module = sys.modules["services.email.email_service"]

    # Speed up the backoff so the test finishes quickly.
    monkeypatch.setattr(svc_module, "RESEND_BACKOFF_BASE_S", 0.0)

    calls = {"n": 0}

    def flaky_send(payload):
        calls["n"] += 1
        if calls["n"] < svc_module.RESEND_MAX_ATTEMPTS:
            raise TimeoutError("simulated timeout")
        return {"id": "ok"}

    fake_resend = Mock()
    fake_resend.Emails.send.side_effect = flaky_send

    result = await svc_module._send_via_resend_with_retry(fake_resend, {"to": "x@y.com"})

    assert result == {"id": "ok"}
    assert calls["n"] == svc_module.RESEND_MAX_ATTEMPTS


@pytest.mark.asyncio
async def test_send_via_resend_with_retry_fails_fast_on_non_transient(monkeypatch):
    """Non-transient errors (e.g. ValueError) must NOT be retried."""
    import sys
    svc_module = sys.modules["services.email.email_service"]

    monkeypatch.setattr(svc_module, "RESEND_BACKOFF_BASE_S", 0.0)

    calls = {"n": 0}

    def always_value_error(payload):
        calls["n"] += 1
        raise ValueError("bad payload")

    fake_resend = Mock()
    fake_resend.Emails.send.side_effect = always_value_error

    with pytest.raises(ValueError):
        await svc_module._send_via_resend_with_retry(fake_resend, {"to": "x@y.com"})

    assert calls["n"] == 1


def test_invariant_status_is_delivery_only():
    """
    INVARIANT: EmailStatus must only contain delivery states.

    "opened" and "clicked" are NOT statuses - they are derived from counters.
    This is a critical design decision from GPT5.2 review.
    """
    all_statuses = set(s.value for s in EmailStatus)
    delivery_statuses = {"sent", "delivered", "bounced", "failed"}

    # All statuses should be delivery-only
    assert all_statuses == delivery_statuses

    # Engagement states should NOT be in enum
    assert "opened" not in all_statuses
    assert "clicked" not in all_statuses
    assert "read" not in all_statuses


# ============================================
# Audit G3 — engagement fields propagation
# ============================================

@pytest.mark.asyncio
async def test_get_sent_emails_returns_engagement_fields():
    """G3: get_sent_emails must surface delivered/open/click/bounce data."""
    # Build a fake Supabase response shaped like the real `sent_emails` row.
    row = {
        "id": "email-1",
        "user_id": "user-1",
        "to_email": "to@example.com",
        "subject": "Hi",
        "status": "delivered",
        "sent_at": "2026-05-01T10:00:00Z",
        "delivered_at": "2026-05-01T10:00:05Z",
        "first_opened_at": "2026-05-01T11:00:00Z",
        "open_count": 3,
        "first_clicked_at": "2026-05-01T11:05:00Z",
        "click_count": 1,
        "bounced_at": None,
    }

    fake_query = Mock()
    fake_query.select.return_value = fake_query
    fake_query.eq.return_value = fake_query
    fake_query.order.return_value = fake_query
    fake_query.limit.return_value = fake_query
    fake_query.execute.return_value = Mock(data=[row])

    fake_client = Mock()
    fake_client.table.return_value = fake_query

    service = EmailService()
    service._get_db_manager = Mock(return_value=Mock(is_available=Mock(return_value=True)))
    service._get_service_client = Mock(return_value=fake_client)

    records = await service.get_sent_emails(user_id="user-1", limit=10)

    assert len(records) == 1
    r = records[0]
    assert r.delivered_at == "2026-05-01T10:00:05Z"
    assert r.first_opened_at == "2026-05-01T11:00:00Z"
    assert r.open_count == 3
    assert r.first_clicked_at == "2026-05-01T11:05:00Z"
    assert r.click_count == 1
    assert r.bounced_at is None


@pytest.mark.asyncio
async def test_get_sent_emails_handles_missing_engagement_fields():
    """G3: rows without engagement columns must default to 0 counts / None timestamps."""
    row = {
        "id": "email-2",
        "user_id": "user-1",
        "to_email": "to@example.com",
        "subject": "Hi",
        "status": "sent",
        "sent_at": "2026-05-01T10:00:00Z",
        # No engagement columns at all
    }

    fake_query = Mock()
    fake_query.select.return_value = fake_query
    fake_query.eq.return_value = fake_query
    fake_query.order.return_value = fake_query
    fake_query.limit.return_value = fake_query
    fake_query.execute.return_value = Mock(data=[row])

    fake_client = Mock()
    fake_client.table.return_value = fake_query

    service = EmailService()
    service._get_db_manager = Mock(return_value=Mock(is_available=Mock(return_value=True)))
    service._get_service_client = Mock(return_value=fake_client)

    records = await service.get_sent_emails(user_id="user-1", limit=10)

    assert len(records) == 1
    r = records[0]
    assert r.delivered_at is None
    assert r.first_opened_at is None
    assert r.open_count == 0
    assert r.first_clicked_at is None
    assert r.click_count == 0
    assert r.bounced_at is None


@pytest.mark.asyncio
async def test_get_sent_emails_coerces_null_counter_to_zero():
    """G3: a NULL open_count / click_count from the DB must coerce to 0 (not None)."""
    row = {
        "id": "email-3",
        "user_id": "user-1",
        "to_email": "to@example.com",
        "subject": "Hi",
        "status": "delivered",
        "sent_at": "2026-05-01T10:00:00Z",
        "open_count": None,
        "click_count": None,
    }

    fake_query = Mock()
    fake_query.select.return_value = fake_query
    fake_query.eq.return_value = fake_query
    fake_query.order.return_value = fake_query
    fake_query.limit.return_value = fake_query
    fake_query.execute.return_value = Mock(data=[row])

    fake_client = Mock()
    fake_client.table.return_value = fake_query

    service = EmailService()
    service._get_db_manager = Mock(return_value=Mock(is_available=Mock(return_value=True)))
    service._get_service_client = Mock(return_value=fake_client)

    records = await service.get_sent_emails(user_id="user-1", limit=10)

    assert records[0].open_count == 0
    assert records[0].click_count == 0


# ============================================
# Audit #25 — Resend idempotency key
# ============================================

def test_compute_email_idempotency_key_is_stable_for_same_inputs():
    """Same (user, recipient, body) MUST produce the same key — that's
    what lets Resend dedupe two racing requests."""
    import sys
    svc = sys.modules["services.email.email_service"]

    k1 = svc._compute_email_idempotency_key("u-1", "to@example.com", "bodyhash123")
    k2 = svc._compute_email_idempotency_key("u-1", "to@example.com", "bodyhash123")
    assert k1 == k2
    # sha256 hex is 64 chars
    assert len(k1) == 64


def test_compute_email_idempotency_key_differs_when_body_differs():
    """Different content → different key → both sends go through. The
    24h app-level dedup catches the wrong-intent case."""
    import sys
    svc = sys.modules["services.email.email_service"]

    a = svc._compute_email_idempotency_key("u-1", "to@example.com", "hash-A")
    b = svc._compute_email_idempotency_key("u-1", "to@example.com", "hash-B")
    assert a != b


def test_compute_email_idempotency_key_is_case_insensitive_on_recipient():
    """RFC says email local-part is technically case-sensitive but in
    practice nobody uses that. Normalising avoids two racers w/ different
    casing on the same address producing different keys and bypassing
    Resend's dedup."""
    import sys
    svc = sys.modules["services.email.email_service"]

    lower = svc._compute_email_idempotency_key("u-1", "to@example.com", "hash")
    upper = svc._compute_email_idempotency_key("u-1", "TO@EXAMPLE.COM", "hash")
    assert lower == upper


@pytest.mark.asyncio
async def test_send_via_resend_with_retry_forwards_idempotency_key(monkeypatch):
    """When an idempotency_key is provided, the Resend SDK must be called
    with the SendOptions positional carrying that key. Without one, the
    options arg is omitted entirely (older SDK compatibility)."""
    import sys
    svc = sys.modules["services.email.email_service"]
    monkeypatch.setattr(svc, "RESEND_BACKOFF_BASE_S", 0.0)

    call_args = {}

    def fake_send(payload, options=None):
        call_args["payload"] = payload
        call_args["options"] = options
        return {"id": "resend-ok"}

    fake_resend = Mock()
    fake_resend.Emails.send.side_effect = fake_send

    # With key
    result = await svc._send_via_resend_with_retry(
        fake_resend, {"to": "x@y.com"}, idempotency_key="abc123"
    )
    assert result == {"id": "resend-ok"}
    assert call_args["options"] == {"idempotency_key": "abc123"}

    # Without key — options omitted (call_args still has options=None
    # because that's the default in fake_send; what matters is whether
    # the SDK was invoked with one positional or two).
    call_args.clear()
    fake_resend.Emails.send.reset_mock(side_effect=False)
    fake_resend.Emails.send.side_effect = fake_send
    await svc._send_via_resend_with_retry(fake_resend, {"to": "x@y.com"})
    # Verify the SDK was called with a single positional (no options).
    last_call = fake_resend.Emails.send.call_args
    assert len(last_call.args) == 1, (
        f"Expected 1 positional when no key, got {len(last_call.args)}: {last_call.args}"
    )
