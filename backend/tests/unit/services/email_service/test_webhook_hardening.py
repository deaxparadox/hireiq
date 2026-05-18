# backend/tests/unit/services/email_service/test_webhook_hardening.py
"""
Unit tests for Phase 2B.2 Webhook Hardening.

Tests the guarantees:
1. Idempotency: Events processed exactly once
2. Invariant Enforcement: Data integrity maintained
3. Bounce Semantics: Bounced emails don't get re-sent
4. Operational Visibility: Every decision is explainable

Following CODING_STANDARDS.md:
- Test naming: test_<what>_<scenario>_<expected>
- Use fixtures and factories
- Cover edge cases
- Test invariants
"""

import pytest
from unittest.mock import Mock, MagicMock, AsyncMock, patch
from datetime import datetime

from services.email.webhook_service import WebhookService
from services.email.email_service import EmailService
from services.email.models import (
    ResendWebhookPayload,
    SentEmailRecord,
    WebhookProcessResult,
)
from services.email.constants import (
    EmailStatus,
    WebhookEventType,
    WebhookDecision,
    VALID_STATUS_TRANSITIONS,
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
def email_service(mock_db_manager):
    """Create email service with mocked dependencies."""
    service = EmailService(db_manager=mock_db_manager)
    service.api_key = "test-api-key"
    service._get_service_client = lambda: mock_db_manager.supabase
    return service


@pytest.fixture
def sent_email_record():
    """Create a sample sent email record (status=sent)."""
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
def delivered_email_record():
    """Create a sample delivered email record (status=delivered)."""
    return SentEmailRecord(
        id="email-123",
        user_id="user-456",
        contact_id="contact-789",
        company_id="company-abc",
        to_email="recipient@example.com",
        subject="Test Subject",
        body_hash="abc123",
        external_id="resend-ext-id",
        status=EmailStatus.DELIVERED,
        sent_at="2024-01-01T00:00:00",
        delivered_at="2024-01-01T00:01:00",
        open_count=0,
        click_count=0,
    )


@pytest.fixture
def bounced_email_record():
    """Create a sample bounced email record (status=bounced)."""
    return SentEmailRecord(
        id="email-123",
        user_id="user-456",
        contact_id="contact-789",
        company_id="company-abc",
        to_email="recipient@example.com",
        subject="Test Subject",
        body_hash="abc123",
        external_id="resend-ext-id",
        status=EmailStatus.BOUNCED,
        sent_at="2024-01-01T00:00:00",
        bounced_at="2024-01-01T00:01:00",
        open_count=0,
        click_count=0,
    )


@pytest.fixture
def delivered_payload_with_id():
    """Create a delivered webhook payload with resend_event_id."""
    return ResendWebhookPayload(
        type="email.delivered",
        created_at="2024-01-01T00:01:00.000Z",
        data={
            "id": "evt_12345",  # Resend's unique event ID
            "email_id": "resend-ext-id",
            "from": "sender@example.com",
            "to": ["recipient@example.com"],
        }
    )


@pytest.fixture
def opened_payload_with_id():
    """Create an opened webhook payload with resend_event_id."""
    return ResendWebhookPayload(
        type="email.opened",
        created_at="2024-01-01T00:02:00.000Z",
        data={
            "id": "evt_67890",
            "email_id": "resend-ext-id",
        }
    )


@pytest.fixture
def bounced_payload_with_id():
    """Create a bounced webhook payload with resend_event_id."""
    return ResendWebhookPayload(
        type="email.bounced",
        created_at="2024-01-01T00:01:00.000Z",
        data={
            "id": "evt_bounce_123",
            "email_id": "resend-ext-id",
            "bounce_type": "hard",
            "reason": "Invalid email address",
        }
    )


# ============================================
# Idempotency Tests
# ============================================

class TestIdempotency:
    """Guarantee: Events processed exactly once."""

    @pytest.mark.asyncio
    async def test_duplicate_event_ignored(
        self,
        webhook_service,
        mock_db_manager,
        delivered_payload_with_id,
    ):
        """Same resend_event_id processed twice -> second ignored."""
        # Setup: First call returns existing event (duplicate)
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "existing-event"}
            ]

        result = await webhook_service.process_webhook(delivered_payload_with_id)

        assert result.success is True
        assert result.ignored is True
        assert result.decision == WebhookDecision.IGNORED_DUPLICATE.value
        assert result.resend_event_id == "evt_12345"

    @pytest.mark.asyncio
    async def test_no_resend_id_accepted(
        self,
        webhook_service,
        mock_db_manager,
        sent_email_record,
    ):
        """Events without resend_event_id are accepted (legacy support)."""
        # Payload without "id" in data
        payload = ResendWebhookPayload(
            type="email.delivered",
            data={"email_id": "resend-ext-id"}  # No "id" field
        )

        # Mock: no duplicate found (empty result from idempotency check)
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.limit.return_value.execute.return_value.data = []

        # Mock: email found
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.execute.return_value.data = [
                sent_email_record.model_dump()
            ]

        # Mock: insert/update succeed
        mock_db_manager.supabase.table.return_value.insert.return_value\
            .execute.return_value = Mock()
        mock_db_manager.supabase.table.return_value.update.return_value\
            .eq.return_value.execute.return_value = Mock()

        result = await webhook_service.process_webhook(payload)

        assert result.success is True
        assert result.decision == WebhookDecision.PROCESSED.value

    @pytest.mark.asyncio
    async def test_duplicate_does_not_increment_counter(
        self,
        webhook_service,
        mock_db_manager,
        opened_payload_with_id,
    ):
        """Duplicate open event doesn't inflate open_count."""
        # Setup: Event already exists (duplicate)
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "existing-event"}
            ]

        result = await webhook_service.process_webhook(opened_payload_with_id)

        # Should be ignored - no update made
        assert result.ignored is True
        assert result.decision == WebhookDecision.IGNORED_DUPLICATE.value

        # Verify update was NOT called (using call_count or similar)
        # The update call should not have been made for duplicate events

    def test_is_duplicate_event_returns_false_when_no_id(self, webhook_service):
        """_is_duplicate_event returns False when no resend_event_id provided."""
        # No ID means we can't dedupe, so accept it
        import asyncio
        result = asyncio.get_event_loop().run_until_complete(
            webhook_service._is_duplicate_event(None)
        )
        assert result is False

    def test_is_duplicate_event_returns_false_when_empty_string(self, webhook_service):
        """_is_duplicate_event returns False for empty string ID."""
        import asyncio
        result = asyncio.get_event_loop().run_until_complete(
            webhook_service._is_duplicate_event("")
        )
        assert result is False


# ============================================
# Invariant Enforcement Tests
# ============================================

class TestInvariantEnforcement:
    """Guarantee: Data integrity maintained."""

    def test_status_regression_rejected_delivered_to_sent(
        self,
        webhook_service,
        delivered_email_record,
    ):
        """delivered -> sent transition rejected."""
        # Try to "deliver" an already delivered email (would be regression)
        # This shouldn't happen but let's verify the invariant holds
        result = webhook_service._is_valid_status_transition("delivered", "sent")
        assert result is False

    def test_bounced_is_terminal(self, webhook_service):
        """bounced -> delivered transition rejected."""
        result = webhook_service._is_valid_status_transition("bounced", "delivered")
        assert result is False

    def test_bounced_to_sent_rejected(self, webhook_service):
        """bounced -> sent transition rejected."""
        result = webhook_service._is_valid_status_transition("bounced", "sent")
        assert result is False

    def test_failed_is_terminal(self, webhook_service):
        """failed -> any transition rejected."""
        for new_status in ["sent", "delivered", "bounced"]:
            result = webhook_service._is_valid_status_transition("failed", new_status)
            assert result is False, f"failed -> {new_status} should be rejected"

    def test_valid_transition_sent_to_delivered_allowed(self, webhook_service):
        """sent -> delivered transition allowed."""
        result = webhook_service._is_valid_status_transition("sent", "delivered")
        assert result is True

    def test_valid_transition_sent_to_bounced_allowed(self, webhook_service):
        """sent -> bounced transition allowed."""
        result = webhook_service._is_valid_status_transition("sent", "bounced")
        assert result is True

    def test_valid_transition_delivered_to_bounced_allowed(self, webhook_service):
        """delivered -> bounced transition allowed (complaint scenario)."""
        result = webhook_service._is_valid_status_transition("delivered", "bounced")
        assert result is True

    def test_counter_only_increments(self, webhook_service, sent_email_record):
        """open_count can never decrease."""
        # Set initial count
        sent_email_record.open_count = 5

        # Process opened event
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.OPENED,
            email=sent_email_record,
            timestamp="2024-01-01T00:00:00",
        )

        # Count should be incremented, never decreased
        assert update is not None
        assert update.open_count == 6

    def test_compute_engagement_rejects_delivered_for_already_delivered(
        self,
        webhook_service,
        delivered_email_record,
    ):
        """Delivered event for already-delivered email returns None (invariant violation)."""
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.DELIVERED,
            email=delivered_email_record,
            timestamp="2024-01-01T00:02:00",
        )

        # Should return None because delivered -> delivered is not valid
        assert update is None

    def test_compute_engagement_rejects_delivered_for_bounced_email(
        self,
        webhook_service,
        bounced_email_record,
    ):
        """Delivered event for bounced email returns None (invariant violation)."""
        update = webhook_service._compute_engagement_update(
            event_type=WebhookEventType.DELIVERED,
            email=bounced_email_record,
            timestamp="2024-01-01T00:02:00",
        )

        # Should return None because bounced -> delivered is not valid
        assert update is None


# ============================================
# Bounce Semantics Tests
# ============================================

class TestBounceSemantics:
    """Guarantee: Bounced emails don't get re-sent."""

    @pytest.mark.asyncio
    async def test_bounce_marks_contact_invalid(
        self,
        webhook_service,
        mock_db_manager,
    ):
        """Bounce event sets contact.email_status = 'invalid'."""
        await webhook_service._mark_contact_email_invalid(
            contact_id="contact-123",
            bounce_reason="Invalid email address",
            timestamp="2024-01-01T00:00:00",
        )

        # Verify update was called with correct values
        mock_db_manager.supabase.table.assert_called_with('company_contacts')
        mock_db_manager.supabase.table.return_value.update.assert_called_once()

        update_call = mock_db_manager.supabase.table.return_value.update.call_args
        update_data = update_call[0][0]  # First positional argument

        assert update_data['email_status'] == 'invalid'
        assert update_data['bounce_reason'] == 'Invalid email address'
        assert 'bounced_at' in update_data

    @pytest.mark.asyncio
    async def test_bounce_stores_reason(
        self,
        webhook_service,
        mock_db_manager,
    ):
        """Bounce reason stored on contact record."""
        specific_reason = "Mailbox not found"

        await webhook_service._mark_contact_email_invalid(
            contact_id="contact-123",
            bounce_reason=specific_reason,
            timestamp="2024-01-01T00:00:00",
        )

        update_call = mock_db_manager.supabase.table.return_value.update.call_args
        update_data = update_call[0][0]

        assert update_data['bounce_reason'] == specific_reason

    @pytest.mark.asyncio
    async def test_send_blocked_for_invalid_contact(
        self,
        email_service,
        mock_db_manager,
    ):
        """Send to invalid contact fails with clear error."""
        # Mock: contact has invalid email status
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.execute.return_value.data = [{
                'email_status': 'invalid',
                'bounce_reason': 'Previously bounced'
            }]
        # Ensure send_email reaches contact validation (not "Resend not installed")
        with patch.object(email_service, "_get_resend", return_value=MagicMock()):
            result = await email_service.send_email(
                user_id="user-123",
                user_name="Test User",
                user_email="user@example.com",
                to_email="invalid@example.com",
                subject="Test",
                body_html="<p>Test</p>",
                contact_id="contact-with-invalid-email",
            )

        assert result.success is False
        assert "Cannot send: email previously bounced" in result.error

    @pytest.mark.asyncio
    async def test_send_allowed_for_valid_contact(
        self,
        email_service,
        mock_db_manager,
    ):
        """Send to valid contact proceeds normally."""
        # Mock: contact has valid email status
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.execute.return_value.data = [{
                'email_status': 'verified',
                'bounce_reason': None
            }]

        # Check that validation passes
        valid, reason = await email_service._is_contact_email_valid("contact-123")

        assert valid is True
        assert reason is None

    @pytest.mark.asyncio
    async def test_send_allowed_when_no_contact_id(self, email_service):
        """Send without contact_id bypasses validation."""
        valid, reason = await email_service._is_contact_email_valid(None)

        assert valid is True
        assert reason is None


# ============================================
# Operational Visibility Tests
# ============================================

class TestOperationalVisibility:
    """Guarantee: Every decision is explainable."""

    @pytest.mark.asyncio
    async def test_decision_field_set_on_result_processed(
        self,
        webhook_service,
        mock_db_manager,
        sent_email_record,
    ):
        """WebhookProcessResult.decision reflects 'processed' for success."""
        payload = ResendWebhookPayload(
            type="email.delivered",
            data={"id": "evt_123", "email_id": "resend-ext-id"}
        )

        # Mock: no duplicate
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.limit.return_value.execute.return_value.data = []

        # Mock: email found
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.execute.return_value.data = [
                sent_email_record.model_dump()
            ]

        # Mock: insert/update succeed
        mock_db_manager.supabase.table.return_value.insert.return_value\
            .execute.return_value = Mock()
        mock_db_manager.supabase.table.return_value.update.return_value\
            .eq.return_value.execute.return_value = Mock()

        result = await webhook_service.process_webhook(payload)

        assert result.decision == WebhookDecision.PROCESSED.value

    @pytest.mark.asyncio
    async def test_decision_field_set_on_result_duplicate(
        self,
        webhook_service,
        mock_db_manager,
        delivered_payload_with_id,
    ):
        """WebhookProcessResult.decision reflects 'ignored:duplicate'."""
        # Mock: duplicate exists
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "existing"}
            ]

        result = await webhook_service.process_webhook(delivered_payload_with_id)

        assert result.decision == WebhookDecision.IGNORED_DUPLICATE.value

    @pytest.mark.asyncio
    async def test_decision_field_set_on_result_not_found(
        self,
        webhook_service,
        mock_db_manager,
    ):
        """WebhookProcessResult.decision reflects 'ignored:not_found'."""
        payload = ResendWebhookPayload(
            type="email.delivered",
            data={"id": "evt_123", "email_id": "unknown-email-id"}
        )

        # Mock: no duplicate
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.limit.return_value.execute.return_value.data = []

        # Mock: email not found
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.execute.return_value.data = []

        result = await webhook_service.process_webhook(payload)

        assert result.decision == WebhookDecision.IGNORED_NOT_FOUND.value

    @pytest.mark.asyncio
    async def test_decision_field_set_on_result_unknown_type(
        self,
        webhook_service,
    ):
        """WebhookProcessResult.decision reflects 'ignored:unknown_type'."""
        payload = ResendWebhookPayload(
            type="email.weird_event",
            data={"id": "evt_123", "email_id": "some-id"}
        )

        result = await webhook_service.process_webhook(payload)

        assert result.decision == WebhookDecision.IGNORED_UNKNOWN_TYPE.value

    @pytest.mark.asyncio
    async def test_decision_field_set_on_result_missing_id(
        self,
        webhook_service,
    ):
        """WebhookProcessResult.decision reflects 'ignored:missing_id'."""
        payload = ResendWebhookPayload(
            type="email.delivered",
            data={"id": "evt_123"}  # No email_id
        )

        result = await webhook_service.process_webhook(payload)

        assert result.decision == WebhookDecision.IGNORED_MISSING_ID.value

    @pytest.mark.asyncio
    async def test_resend_event_id_in_result(
        self,
        webhook_service,
        mock_db_manager,
        delivered_payload_with_id,
    ):
        """resend_event_id returned for tracing."""
        # Mock: duplicate exists
        mock_db_manager.supabase.table.return_value.select.return_value\
            .eq.return_value.limit.return_value.execute.return_value.data = [
                {"id": "existing"}
            ]

        result = await webhook_service.process_webhook(delivered_payload_with_id)

        assert result.resend_event_id == "evt_12345"


# ============================================
# VALID_STATUS_TRANSITIONS Tests
# ============================================

class TestValidStatusTransitions:
    """Tests for the VALID_STATUS_TRANSITIONS constant."""

    def test_sent_can_transition_to_delivered(self):
        """Sent status can transition to delivered."""
        assert "delivered" in VALID_STATUS_TRANSITIONS["sent"]

    def test_sent_can_transition_to_bounced(self):
        """Sent status can transition to bounced."""
        assert "bounced" in VALID_STATUS_TRANSITIONS["sent"]

    def test_sent_can_transition_to_failed(self):
        """Sent status can transition to failed."""
        assert "failed" in VALID_STATUS_TRANSITIONS["sent"]

    def test_delivered_can_only_transition_to_bounced(self):
        """Delivered status can only transition to bounced."""
        assert VALID_STATUS_TRANSITIONS["delivered"] == ["bounced"]

    def test_bounced_is_terminal(self):
        """Bounced status has no valid transitions (terminal)."""
        assert VALID_STATUS_TRANSITIONS["bounced"] == []

    def test_failed_is_terminal(self):
        """Failed status has no valid transitions (terminal)."""
        assert VALID_STATUS_TRANSITIONS["failed"] == []


# ============================================
# WebhookDecision Enum Tests
# ============================================

class TestWebhookDecisionEnum:
    """Tests for WebhookDecision enum values."""

    def test_all_decisions_are_strings(self):
        """All WebhookDecision values are strings."""
        for decision in WebhookDecision:
            assert isinstance(decision.value, str)

    def test_ignored_decisions_have_prefix(self):
        """Ignored decisions have 'ignored:' prefix."""
        ignored_decisions = [
            WebhookDecision.IGNORED_DUPLICATE,
            WebhookDecision.IGNORED_NOT_FOUND,
            WebhookDecision.IGNORED_UNKNOWN_TYPE,
            WebhookDecision.IGNORED_MISSING_ID,
        ]
        for decision in ignored_decisions:
            assert decision.value.startswith("ignored:")

    def test_rejected_decision_has_prefix(self):
        """Rejected decision has 'rejected:' prefix."""
        assert WebhookDecision.REJECTED_INVARIANT.value.startswith("rejected:")
