# backend/tests/unit/services/email_service/test_webhook_service.py
"""
Unit tests for WebhookService (Phase 2B).

Following CODING_STANDARDS.md:
- Test naming: test_<what>_<scenario>_<expected>
- Use fixtures and factories
- Cover edge cases
- Test invariants
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime

from services.email.webhook_service import WebhookService
from services.email.models import (
    ResendWebhookPayload,
    SentEmailRecord,
    EmailEngagementUpdate,
)
from services.email.constants import (
    EmailStatus,
    WebhookEventType,
    ActivityType,
)


# ============================================
# Fixtures
# ============================================

@pytest.fixture
def mock_db_manager():
    """Create a mock database manager."""
    manager = Mock()
    manager.is_available.return_value = True
    manager.supabase = Mock()
    return manager


@pytest.fixture
def webhook_service(mock_db_manager):
    """Create webhook service with mocked dependencies."""
    service = WebhookService(db_manager=mock_db_manager)
    service.webhook_secret = ""  # Disable signature verification for tests
    service._get_service_client = lambda: mock_db_manager.supabase
    return service


@pytest.fixture
def sample_email_record():
    """Create a sample sent email record."""
    return SentEmailRecord(
        id="email-123",
        user_id="user-456",
        contact_id="contact-789",
        company_id="company-abc",
        to_email="recipient@example.com",
        subject="Test Subject",
        body_hash="abc123",
        external_id="resend-ext-id",
        status=EmailStatus.SENT,
        sent_at="2024-01-01T00:00:00",
        open_count=0,
        click_count=0,
    )


@pytest.fixture
def delivered_payload():
    """Create a sample delivered webhook payload."""
    return ResendWebhookPayload(
        type="email.delivered",
        created_at="2024-01-01T00:01:00.000Z",
        data={
            "email_id": "resend-ext-id",
            "from": "sender@example.com",
            "to": ["recipient@example.com"],
            "subject": "Test Subject",
        }
    )


@pytest.fixture
def opened_payload():
    """Create a sample opened webhook payload."""
    return ResendWebhookPayload(
        type="email.opened",
        created_at="2024-01-01T00:02:00.000Z",
        data={
            "email_id": "resend-ext-id",
            "from": "sender@example.com",
            "to": ["recipient@example.com"],
        }
    )


@pytest.fixture
def clicked_payload():
    """Create a sample clicked webhook payload."""
    return ResendWebhookPayload(
        type="email.clicked",
        created_at="2024-01-01T00:03:00.000Z",
        data={
            "email_id": "resend-ext-id",
            "url": "https://example.com/link",
        }
    )


@pytest.fixture
def bounced_payload():
    """Create a sample bounced webhook payload."""
    return ResendWebhookPayload(
        type="email.bounced",
        created_at="2024-01-01T00:01:00.000Z",
        data={
            "email_id": "resend-ext-id",
            "bounce_type": "hard",
            "reason": "Invalid email address",
        }
    )


# ============================================
# WebhookEventType Tests
# ============================================

class TestWebhookEventType:
    """Tests for WebhookEventType enum."""

    def test_from_resend_type_delivered_strips_prefix(self):
        """Resend type 'email.delivered' converts to DELIVERED."""
        result = WebhookEventType.from_resend_type("email.delivered")
        assert result == WebhookEventType.DELIVERED

    def test_from_resend_type_opened_strips_prefix(self):
        """Resend type 'email.opened' converts to OPENED."""
        result = WebhookEventType.from_resend_type("email.opened")
        assert result == WebhookEventType.OPENED

    def test_from_resend_type_clicked_strips_prefix(self):
        """Resend type 'email.clicked' converts to CLICKED."""
        result = WebhookEventType.from_resend_type("email.clicked")
        assert result == WebhookEventType.CLICKED

    def test_from_resend_type_bounced_strips_prefix(self):
        """Resend type 'email.bounced' converts to BOUNCED."""
        result = WebhookEventType.from_resend_type("email.bounced")
        assert result == WebhookEventType.BOUNCED

    def test_from_resend_type_unknown_raises_error(self):
        """Unknown event type raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            WebhookEventType.from_resend_type("email.unknown")
        assert "Unknown webhook event type" in str(exc_info.value)


# ============================================
# Signature Verification Tests
# ============================================

class TestSignatureVerification:
    """Tests for webhook signature verification (Svix format).

    Resend webhooks are signed using the Svix format:
      svix-id: <message_id>
      svix-timestamp: <unix_seconds>
      svix-signature: v1,<base64(HMAC-SHA256(msg_id.timestamp.body))>
    """

    def _make_svix_signed_request(self, secret: str, body: bytes, msg_id: str = "msg_test", ts: str | None = None):
        """Build the headers Resend would send for `body` signed with `secret`."""
        import base64
        import hashlib
        import hmac
        import time

        ts = ts or str(int(time.time()))
        # Strip the whsec_ prefix and base64-decode to get the raw signing key
        raw_key = base64.b64decode(secret.removeprefix("whsec_"))
        to_sign = f"{msg_id}.{ts}.{body.decode()}".encode()
        sig_bytes = hmac.new(raw_key, to_sign, hashlib.sha256).digest()
        sig_b64 = base64.b64encode(sig_bytes).decode()
        return {
            "svix-id": msg_id,
            "svix-timestamp": ts,
            "svix-signature": f"v1,{sig_b64}",
        }

    def test_verify_signature_no_secret_returns_false(self, webhook_service):
        """SEC-2: missing secret rejects everything (fail-safe). Was previously
        documented as 'fail-open in dev mode' but the impl was hardened to
        fail-closed; this test now reflects reality."""
        result = webhook_service.verify_signature(b"payload", {"svix-signature": "anything"})
        assert result is False

    def test_verify_signature_with_secret_validates(self):
        """With a Svix-format secret, a properly-signed payload verifies."""
        import base64

        service = WebhookService()
        # whsec_ + base64(>=32 raw bytes) is the Resend/Svix secret format.
        raw_key = b"test-secret-bytes-aaaaaaaaaaaaaaa"
        service.webhook_secret = f"whsec_{base64.b64encode(raw_key).decode()}"

        payload = b'{"test": "data"}'
        good_headers = self._make_svix_signed_request(service.webhook_secret, payload)

        # Valid signature
        assert service.verify_signature(payload, good_headers) is True

        # Tampered body — signature was over the original
        assert service.verify_signature(b'{"test": "tampered"}', good_headers) is False

        # Wrong signature value
        bad_headers = {**good_headers, "svix-signature": "v1,AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="}
        assert service.verify_signature(payload, bad_headers) is False

        # Missing headers entirely
        assert service.verify_signature(payload, {}) is False

    def test_verify_signature_rejects_old_timestamp(self):
        """Svix has built-in replay protection (~5min window)."""
        import base64

        service = WebhookService()
        raw_key = b"test-secret-bytes-aaaaaaaaaaaaaaa"
        service.webhook_secret = f"whsec_{base64.b64encode(raw_key).decode()}"

        payload = b'{"test": "data"}'
        # 1 hour ago — well past Svix's tolerance
        old_ts = str(int(__import__("time").time()) - 3600)
        old_headers = self._make_svix_signed_request(service.webhook_secret, payload, ts=old_ts)
        assert service.verify_signature(payload, old_headers) is False


# ============================================
# Engagement Update Computation Tests (Pure Functions)
# ============================================

class TestComputeEngagementUpdate:
    """Tests for _compute_engagement_update (pure function)."""

    def test_delivered_event_updates_status(self, webhook_service, sample_email_record):
        """Delivered event updates status to DELIVERED."""
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.DELIVERED,
            email=sample_email_record,
            timestamp="2024-01-01T00:01:00",
        )

        assert update is not None
        assert update.status == EmailStatus.DELIVERED
        assert update.delivered_at == "2024-01-01T00:01:00"

    def test_opened_event_increments_counter(self, webhook_service, sample_email_record):
        """Opened event increments open_count."""
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.OPENED,
            email=sample_email_record,
            timestamp="2024-01-01T00:02:00",
        )

        assert update is not None
        assert update.open_count == 1
        assert update.first_opened_at == "2024-01-01T00:02:00"
        # Status should NOT change for opened events
        assert update.status is None

    def test_opened_event_second_open_no_first_timestamp(self, webhook_service, sample_email_record):
        """Second open doesn't update first_opened_at."""
        sample_email_record.open_count = 1
        sample_email_record.first_opened_at = "2024-01-01T00:02:00"

        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.OPENED,
            email=sample_email_record,
            timestamp="2024-01-01T00:03:00",
        )

        assert update is not None
        assert update.open_count == 2
        assert update.first_opened_at is None  # Not updated on subsequent opens

    def test_clicked_event_increments_counter(self, webhook_service, sample_email_record):
        """Clicked event increments click_count."""
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.CLICKED,
            email=sample_email_record,
            timestamp="2024-01-01T00:03:00",
        )

        assert update is not None
        assert update.click_count == 1
        assert update.first_clicked_at == "2024-01-01T00:03:00"
        # Status should NOT change for clicked events
        assert update.status is None

    def test_bounced_event_updates_status(self, webhook_service, sample_email_record):
        """Bounced event updates status to BOUNCED."""
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.BOUNCED,
            email=sample_email_record,
            timestamp="2024-01-01T00:01:00",
        )

        assert update is not None
        assert update.status == EmailStatus.BOUNCED
        assert update.bounced_at == "2024-01-01T00:01:00"

    def test_complained_event_returns_none(self, webhook_service, sample_email_record):
        """Complained event doesn't update engagement (just logged)."""
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.COMPLAINED,
            email=sample_email_record,
            timestamp="2024-01-01T00:01:00",
        )

        assert update is None


# ============================================
# Webhook Processing Integration Tests
# ============================================

class TestProcessWebhook:
    """Tests for process_webhook method."""

    @pytest.mark.asyncio
    async def test_process_delivered_webhook_success(
        self,
        webhook_service,
        mock_db_manager,
        delivered_payload,
        sample_email_record,
    ):
        """Successfully process delivered webhook."""
        # Setup mock to return email record
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.execute.return_value.data = [
                sample_email_record.model_dump()
            ]

        # Mock insert and update
        mock_db_manager.supabase.table.return_value.insert.return_value\
            .execute.return_value = Mock()
        mock_db_manager.supabase.table.return_value.update.return_value\
            .eq.return_value.execute.return_value = Mock()

        result = await webhook_service.process_webhook(delivered_payload)

        assert result.success is True
        assert result.event_type == "delivered"
        assert result.ignored is False

    @pytest.mark.asyncio
    async def test_process_webhook_unknown_event_ignored(
        self,
        webhook_service,
    ):
        """Unknown event types are ignored gracefully."""
        payload = ResendWebhookPayload(
            type="email.unknown_event",
            data={"email_id": "test-id"}
        )

        result = await webhook_service.process_webhook(payload)

        assert result.success is True
        assert result.ignored is True
        assert "Unknown event type" in result.message

    @pytest.mark.asyncio
    async def test_process_webhook_missing_email_id_ignored(
        self,
        webhook_service,
    ):
        """Webhook without email_id is ignored."""
        payload = ResendWebhookPayload(
            type="email.delivered",
            data={}  # No email_id
        )

        result = await webhook_service.process_webhook(payload)

        assert result.success is True
        assert result.ignored is True
        assert "No email_id" in result.message

    @pytest.mark.asyncio
    async def test_process_webhook_email_not_found_ignored(
        self,
        webhook_service,
        mock_db_manager,
        delivered_payload,
    ):
        """Webhook for unknown email is ignored."""
        # Setup mock to return no results
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.execute.return_value.data = []

        result = await webhook_service.process_webhook(delivered_payload)

        assert result.success is True
        assert result.ignored is True
        assert "Email not found" in result.message


# ============================================
# EmailEngagementUpdate Tests
# ============================================

class TestEmailEngagementUpdate:
    """Tests for EmailEngagementUpdate model."""

    def test_to_update_dict_excludes_none(self):
        """to_update_dict excludes None values."""
        update = EmailEngagementUpdate(
            status=EmailStatus.DELIVERED,
            delivered_at="2024-01-01T00:00:00",
            first_opened_at=None,  # Should be excluded
        )

        result = update.to_update_dict()

        assert "status" in result
        assert "delivered_at" in result
        assert "first_opened_at" not in result

    def test_to_update_dict_converts_enum(self):
        """to_update_dict converts enum to string."""
        update = EmailEngagementUpdate(status=EmailStatus.DELIVERED)

        result = update.to_update_dict()

        assert result["status"] == "delivered"

    def test_to_update_dict_empty_when_all_none(self):
        """to_update_dict returns empty dict when all fields are None."""
        update = EmailEngagementUpdate()

        result = update.to_update_dict()

        assert result == {}


# ============================================
# Invariant Tests
# ============================================

class TestWebhookInvariants:
    """Invariant tests for webhook processing."""

    def test_status_is_delivery_only_never_opened(self, webhook_service, sample_email_record):
        """
        INVARIANT: status is DELIVERY-ONLY, never 'opened'.

        From GPT5.2 review: status should only be sent/delivered/bounced/failed.
        'opened' is derived from open_count > 0, not stored as status.
        """
        # Process an opened event
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.OPENED,
            email=sample_email_record,
            timestamp="2024-01-01T00:00:00",
        )

        # Status should NOT be set to 'opened'
        assert update.status is None
        # Instead, open_count should be incremented
        assert update.open_count == 1

    def test_status_is_delivery_only_never_clicked(self, webhook_service, sample_email_record):
        """
        INVARIANT: status is DELIVERY-ONLY, never 'clicked'.

        Similar to opened, clicked is derived from click_count > 0.
        """
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.CLICKED,
            email=sample_email_record,
            timestamp="2024-01-01T00:00:00",
        )

        assert update.status is None
        assert update.click_count == 1

    def test_valid_status_values_only(self, webhook_service, sample_email_record):
        """
        INVARIANT: Only valid EmailStatus values can be set.

        Valid values: sent, delivered, bounced, failed
        """
        valid_statuses = {EmailStatus.SENT, EmailStatus.DELIVERED, EmailStatus.BOUNCED, EmailStatus.FAILED}

        for event_type in WebhookEventType:
            update = webhook_service._compute_engagement_update(
                event_type=event_type,
                email=sample_email_record,
                timestamp="2024-01-01T00:00:00",
            )

            if update and update.status:
                assert update.status in valid_statuses, \
                    f"Invalid status {update.status} for event {event_type}"


# ============================================
# ResendWebhookPayload Tests
# ============================================

class TestResendWebhookPayload:
    """Tests for ResendWebhookPayload model."""

    def test_get_external_id_extracts_email_id(self):
        """get_external_id extracts email_id from data."""
        payload = ResendWebhookPayload(
            type="email.delivered",
            data={"email_id": "test-123"}
        )

        assert payload.get_external_id() == "test-123"

    def test_get_external_id_returns_none_when_missing(self):
        """get_external_id returns None when email_id is missing."""
        payload = ResendWebhookPayload(
            type="email.delivered",
            data={}
        )

        assert payload.get_external_id() is None

    def test_get_event_type_converts_correctly(self):
        """get_event_type converts Resend type to our enum."""
        payload = ResendWebhookPayload(
            type="email.opened",
            data={}
        )

        assert payload.get_event_type() == WebhookEventType.OPENED
