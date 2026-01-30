# Application Tracking Feature Plan

> **Last Updated:** 2026-01-29
> **Current Phase:** Phase 1 + 2A + 2B + 2B.2 Complete, Ready for Phase 3
> **Reviewed by:** GPT5.2 (architecture validation)

---

## Critical Design Decisions (from GPT5.2 Review)

These corrections prevent subtle bugs:

1. **`sent_emails.status` is DELIVERY-ONLY**
   - Values: `sent | delivered | bounced | failed`
   - ❌ NOT `opened` or `clicked` (those are derived from counters)
   - Why: An email can be delivered AND opened many times. "opened" is not terminal.

2. **Auto-update company status is SAFE**
   - Only auto-update to 'contacted' if NO prior email_sent activity exists
   - Why: Prevents status flip-flopping on second email

3. **Use `datetime.utcnow().isoformat()`**
   - ❌ NOT `'now()'` string (Supabase may not interpret correctly)

4. **UI shows derived engagement state**
   - Badge shows "Opened" when `open_count > 0`, not from status field
   - Enables rules like "delivered but not opened after X days"

---

## Executive Summary

Build a lightweight job search CRM with email outreach capabilities. Unlike Teal/Huntr (templates + mailto:), InterestInk will **send emails from the platform** with full tracking.

**Key Differentiator:** You send it = you track it. Zero guessing.

**Architecture Principles (from GPT5.2 review):**
- `activities` = facts (first-class entities)
- `sent_emails` = transport layer
- `email_events` = signals
- **Deterministic core, probabilistic edges** (LLM only for drafting, never state)

---

## Phase Overview

| Phase | Status | Timeline | Description |
|-------|--------|----------|-------------|
| **Phase 1** | ✅ COMPLETE | 1 week | Enhanced Manual Tracking |
| **Phase 2A** | ✅ COMPLETE | 1-1.5 weeks | Minimal Email Send (Resend) |
| **Phase 2B** | ✅ COMPLETE | 1 week | Webhook Tracking (opens/clicks/bounces) |
| **Phase 3** | 🔲 DEFERRED | 1-2 weeks | Reply Detection + Auto Follow-ups |
| **Phase 4** | 🔲 DEFERRED | TBD | Chrome Extension |

---

## Phase 1: Enhanced Manual Tracking ✅ COMPLETE

**Status:** SHIPPED (2026-01-27)
**Commits:**
- `feat(tracking): add Phase 1 application tracking infrastructure`
- `feat(tracking): complete Phase 1 - status dropdown and applied badge`
- `feat(tracking): add 'contacted' status for networking-first job search`

**Goal:** Foundation for everything else. Industry standard baseline.

### 1.1 Completed Items

| Item | Status | Migration/File |
|------|--------|----------------|
| Activities table (event log) | ✅ | `005_create_tracking_tables.sql` |
| Reminders table | ✅ | `005_create_tracking_tables.sql` |
| Enhanced saved_companies columns | ✅ | `006_enhance_saved_companies.sql` |
| 'contacted' status added | ✅ | `007_add_contacted_status.sql` |
| Status state machine | ✅ | Backend routes updated |
| Quick status dropdown (card header) | ✅ | `OpportunityCardHeader.tsx` |
| Status color coding | ✅ | `StatusDropdown.tsx` |
| Applied/Contacted date badges | ✅ | `OpportunityCard.tsx` |
| ActivityTimeline component | ✅ | `frontend/components/tracking/` |
| ReminderWidget component | ✅ | `frontend/components/tracking/` |
| Backend tracking routes | ✅ | `backend/routes/tracking_routes.py` |

### 1.2 Status State Machine (Final)

```
┌───────────┐
│ interested│
└─────┬─────┘
      │
      ▼
┌───────────┐
│ contacted │  ← "Reached out, waiting for reply"
└─────┬─────┘
      │
      ▼
┌───────────┐     ┌─────────────┐
│  applied  │────▶│ interviewing│
└─────┬─────┘     └──────┬──────┘
      │                  │
      │    ┌─────────────┼─────────────┐
      │    ▼             ▼             ▼
      │ ┌───────┐  ┌──────────┐  ┌───────────┐
      │ │ offer │  │ rejected │  │ withdrawn │
      │ └───┬───┘  └──────────┘  └───────────┘
      │     │
      │     ▼
      │ ┌──────────┐
      └▶│ accepted │
        └──────────┘

Notes:
- contacted: Auto-sets contacted_at timestamp
- applied: Auto-sets applied_at timestamp
- rejected/withdrawn: Can happen at any stage
- All transitions logged to activities table
```

### 1.3 Verification Checklist (Before Moving to Phase 2)

- [ ] Timeline renders per company (not globally)
- [ ] Reminders fire from real activity data
- [ ] Status dropdown works in Kanban view
- [ ] Date badges display correctly

---

## Phase 2A: Minimal Email Send ✅ COMPLETE

**Status:** SHIPPED (2026-01-29)
**Commits:**
- `feat(email): implement Phase 2A - email sending via Resend`

**Goal:** "If an email is sent from InterestInk, it becomes a tracked, first-class activity."

**Timeline:** 1-1.5 weeks

**What we DO:**
- Send emails via Resend API
- Store sent emails in database
- Auto-update company status to "contacted"
- Log activity on send

**What we DON'T do yet:**
- Reply detection
- Gmail OAuth
- Smart follow-ups
- AI insights

### 2A.0 Pre-Flight Checklist

**Before writing code, confirm:**

- [ ] Domain `mail.interestink.com` fully verified (SPF, DKIM, DMARC)
- [ ] Resend webhook secret stored securely
- [ ] Activities table can handle high write volume
- [ ] RLS policies tested on sent_emails
- [ ] UI clearly shows sent ≠ replied

**Deliverability Note:**
Using `from_email = "{user_name} <noreply@{domain}>"` with `reply_to = user_email` is fine for Phase 2A, but some providers may treat this as spoofing-lite. Expect some bounces early on. Phase 2B metrics will expose this. Later: optional verified sender aliases.

### 2A.1 Database Schema

```sql
-- Migration: 008_create_sent_emails.sql

-- Sent emails (minimal, privacy-conscious)
-- NOTE: status is DELIVERY-ONLY (sent/delivered/bounced/failed)
-- Engagement (opened/clicked) is derived from counters, not stored as status
CREATE TABLE sent_emails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id),
    contact_id UUID REFERENCES company_contacts(id),
    company_id UUID REFERENCES saved_companies(id),

    -- Email metadata (not full body for privacy)
    to_email VARCHAR(255) NOT NULL,
    subject TEXT NOT NULL,
    body_hash VARCHAR(64),  -- SHA-256 of body, not full content

    -- Resend tracking
    external_id VARCHAR(255),  -- Resend message ID

    -- IMPORTANT: status is DELIVERY state only, not engagement
    -- "opened" is derived from open_count > 0, not stored here
    status VARCHAR(20) DEFAULT 'sent' CHECK (status IN ('sent', 'failed', 'delivered', 'bounced')),

    -- Timestamps
    -- NOTE: sent_at = domain fact (when email was sent)
    --       created_at = DB bookkeeping (when record was created)
    -- Currently both default to NOW(), but if we ever enqueue emails
    -- asynchronously, sent_at would be set when actually sent.
    sent_at TIMESTAMPTZ DEFAULT NOW(),

    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_sent_emails_user ON sent_emails(user_id, sent_at DESC);
CREATE INDEX idx_sent_emails_contact ON sent_emails(contact_id);
CREATE INDEX idx_sent_emails_company ON sent_emails(company_id);

-- RLS
ALTER TABLE sent_emails ENABLE ROW LEVEL SECURITY;
CREATE POLICY sent_emails_user_policy ON sent_emails
    FOR ALL USING (auth.uid() = user_id);
```

### 2A.2 Backend Implementation

**Files to create:**

| File | Purpose |
|------|---------|
| `backend/services/email/__init__.py` | Module init |
| `backend/services/email/email_service.py` | Send via Resend |
| `backend/routes/email_routes.py` | POST /api/emails/send |

**EmailService (minimal):**

```python
# backend/services/email/email_service.py

import resend
import hashlib
from dataclasses import dataclass
from typing import Optional
import logging

logger = logging.getLogger(__name__)

@dataclass
class EmailResult:
    success: bool
    email_id: Optional[str] = None
    external_id: Optional[str] = None
    error: Optional[str] = None

class EmailService:
    """Minimal email service - send only, no tracking yet."""

    def __init__(self):
        self.api_key = os.getenv("RESEND_API_KEY")
        self.from_domain = os.getenv("EMAIL_FROM_DOMAIN", "mail.interestink.com")
        if self.api_key:
            resend.api_key = self.api_key

    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def send_email(
        self,
        user_id: str,
        user_name: str,
        user_email: str,  # For reply-to
        to_email: str,
        subject: str,
        body_html: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
    ) -> EmailResult:
        """Send email via Resend and store in database."""

        if not self.is_configured():
            return EmailResult(success=False, error="Email service not configured")

        # Generate email ID first
        import uuid
        email_id = str(uuid.uuid4())

        # From address (platform sends on behalf of user)
        from_email = f"{user_name} <noreply@{self.from_domain}>"

        try:
            # Send via Resend
            response = resend.Emails.send({
                "from": from_email,
                "to": to_email,
                "subject": subject,
                "html": body_html,
                "reply_to": user_email,  # Replies go to user's real email
                "headers": {
                    "X-InterestInk-ID": email_id,
                }
            })

            external_id = response.get("id")

            # Store in database (minimal data)
            await self._store_sent_email(
                email_id=email_id,
                user_id=user_id,
                contact_id=contact_id,
                company_id=company_id,
                to_email=to_email,
                subject=subject,
                body_hash=hashlib.sha256(body_html.encode()).hexdigest(),
                external_id=external_id,
                status="sent",
            )

            # Log activity
            await self._log_email_activity(
                user_id=user_id,
                contact_id=contact_id,
                company_id=company_id,
                subject=subject,
                to_email=to_email,
            )

            # Auto-update company status to 'contacted' if not already beyond
            if company_id:
                await self._auto_update_company_status(user_id, company_id)

            logger.info(f"EMAIL_SENT: {email_id} to {to_email}")
            return EmailResult(success=True, email_id=email_id, external_id=external_id)

        except Exception as e:
            logger.error(f"EMAIL_SEND_ERROR: {e}")
            return EmailResult(success=False, error=str(e))

    async def _store_sent_email(self, **kwargs):
        """Store sent email record in database."""
        from utils.db_auth import db_auth_manager

        db_auth_manager.supabase.table('sent_emails').insert({
            'id': kwargs['email_id'],
            'user_id': kwargs['user_id'],
            'contact_id': kwargs.get('contact_id'),
            'company_id': kwargs.get('company_id'),
            'to_email': kwargs['to_email'],
            'subject': kwargs['subject'],
            'body_hash': kwargs.get('body_hash'),
            'external_id': kwargs.get('external_id'),
            'status': kwargs.get('status', 'sent'),
        }).execute()

    async def _log_email_activity(self, user_id, contact_id, company_id, subject, to_email):
        """Log email_sent activity."""
        from utils.db_auth import db_auth_manager

        db_auth_manager.supabase.table('activities').insert({
            'user_id': user_id,
            'contact_id': contact_id,
            'company_id': company_id,
            'activity_type': 'email_sent',
            'metadata': {
                'subject': subject,
                'to_email': to_email,
            }
        }).execute()

    async def _auto_update_company_status(self, user_id: str, company_id: str):
        """
        Auto-update company status to 'contacted' - but only if safe.

        SAFE RULE (from GPT5.2 review):
        - Only auto-update if NO prior email_sent activity exists for this company
        - Otherwise: User sends second email → status flips again → confusing
        """
        from utils.db_auth import db_auth_manager

        # Check if any prior email_sent activity exists for this company
        prior_emails = db_auth_manager.supabase.table('activities')\
            .select('id')\
            .eq('user_id', user_id)\
            .eq('company_id', company_id)\
            .eq('activity_type', 'email_sent')\
            .limit(1)\
            .execute()

        # If we already sent an email to this company, don't auto-update
        # (The current email will be logged as another email_sent activity)
        if prior_emails.data and len(prior_emails.data) > 0:
            logger.info(f"SKIP_AUTO_UPDATE: {company_id} - prior email exists")
            return

        # Check current status - only update if 'interested'
        result = db_auth_manager.supabase.table('saved_companies')\
            .select('status')\
            .eq('id', company_id)\
            .eq('user_id', user_id)\
            .execute()

        if result.data and result.data[0].get('status') == 'interested':
            db_auth_manager.supabase.table('saved_companies')\
                .update({'status': 'contacted'})\
                .eq('id', company_id)\
                .eq('user_id', user_id)\
                .execute()

            logger.info(f"AUTO_STATUS_UPDATE: {company_id} → contacted")
```

### 2A.3 API Endpoint

```python
# backend/routes/email_routes.py

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, EmailStr
from typing import Optional
from services.email.email_service import EmailService
from middleware.auth import get_current_user

router = APIRouter(prefix="/api/emails", tags=["emails"])
email_service = EmailService()

class SendEmailRequest(BaseModel):
    to_email: EmailStr
    subject: str
    body_html: str
    contact_id: Optional[str] = None
    company_id: Optional[str] = None

@router.post("/send")
async def send_email(request: SendEmailRequest, current_user = Depends(get_current_user)):
    """Send an email via the platform."""

    if not email_service.is_configured():
        raise HTTPException(status_code=503, detail="Email service not configured")

    result = await email_service.send_email(
        user_id=str(current_user.id),
        user_name=current_user.full_name or current_user.email.split('@')[0],
        user_email=current_user.email,
        to_email=request.to_email,
        subject=request.subject,
        body_html=request.body_html,
        contact_id=request.contact_id,
        company_id=request.company_id,
    )

    if not result.success:
        raise HTTPException(status_code=500, detail=result.error)

    return {
        "success": True,
        "email_id": result.email_id,
        "message": "Email sent successfully"
    }

@router.get("/sent")
async def get_sent_emails(
    company_id: Optional[str] = None,
    contact_id: Optional[str] = None,
    limit: int = 50,
    current_user = Depends(get_current_user)
):
    """Get user's sent emails, optionally filtered."""

    from utils.db_auth import db_auth_manager

    query = db_auth_manager.supabase.table('sent_emails')\
        .select('*')\
        .eq('user_id', str(current_user.id))\
        .order('sent_at', desc=True)\
        .limit(limit)

    if company_id:
        query = query.eq('company_id', company_id)
    if contact_id:
        query = query.eq('contact_id', contact_id)

    result = query.execute()
    return {"emails": result.data}
```

### 2A.4 Frontend: Send Button in EmailDraftPanel

**Modify:** `frontend/components/engage/EmailDraftPanel.tsx`

Add a "Send" button next to the existing "Copy" button:

```tsx
// Add to EmailDraftPanel.tsx

const [sending, setSending] = useState(false);
const [sendError, setSendError] = useState<string | null>(null);
const [sendSuccess, setSendSuccess] = useState(false);

const handleSend = async () => {
  if (!contact?.email || !emailDraft) return;

  setSending(true);
  setSendError(null);

  try {
    const response = await fetch('/api/emails/send', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        to_email: contact.email,
        subject: emailDraft.subject,
        body_html: emailDraft.body.replace(/\n/g, '<br>'),
        contact_id: contact.id,
        company_id: companyId,
      }),
    });

    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.detail || 'Failed to send email');
    }

    setSendSuccess(true);
    // Refresh activities/status
    onEmailSent?.();

  } catch (err) {
    setSendError(err instanceof Error ? err.message : 'Failed to send');
  } finally {
    setSending(false);
  }
};

// In render:
<div className="flex gap-2">
  <button onClick={handleCopy} className="...">
    Copy to Clipboard
  </button>
  <button
    onClick={handleSend}
    disabled={sending || !contact?.email}
    className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:opacity-50"
  >
    {sending ? 'Sending...' : 'Send Email'}
  </button>
</div>

{sendSuccess && (
  <div className="text-green-600 text-sm mt-2">
    ✓ Email sent successfully
  </div>
)}

{sendError && (
  <div className="text-red-600 text-sm mt-2">
    ✗ {sendError}
  </div>
)}
```

### 2A.5 Environment Variables

```env
# Add to .env
RESEND_API_KEY=re_xxxxxxxxxxxx
EMAIL_FROM_DOMAIN=mail.interestink.com
```

### 2A.6 Checklist

- [x] Create migration `008_create_sent_emails.sql`
- [x] Run migration in Supabase
- [x] Create `backend/services/email/email_service.py`
- [x] Create `backend/routes/email_routes.py`
- [x] Register routes in `main.py`
- [x] Add "Send" button to EmailDraftPanel
- [x] Test: Send email → Check sent_emails table → Check activities table
- [x] Test: Auto-status update (interested → contacted)
- [x] Verify: Resend dashboard shows sent emails

**Additional deliverables:**
- [x] CODING_STANDARDS compliance (enums, Pydantic models, domain exceptions)
- [x] Unit tests (16 tests passing)
- [x] Acceptance tests (`test_phase2a_acceptance.py`)
- [x] Safety checklist (`test_phase2a_safety.py`)

**STOP after 2A. Ship. Observe. Get feedback before proceeding.**

---

## Phase 2B: Webhook Tracking ✅ COMPLETE

**Status:** CODE COMPLETE (2026-01-29)
**Commits:**
- `feat(email): implement Phase 2B - webhook tracking for opens/clicks/bounces`

**Goal:** Track opens, clicks, bounces via Resend webhooks.

**Timeline:** 1 week

**Prerequisites:** Phase 2A complete and working

### 2B.0 Implementation Summary

**Files Created/Modified:**

| File | Purpose |
|------|---------|
| `database/009_create_email_events.sql` | Migration for email_events table + engagement columns |
| `backend/services/email/constants.py` | Added `WebhookEventType` enum |
| `backend/services/email/models.py` | Added `EmailEventRecord`, `ResendWebhookPayload`, `WebhookProcessResult`, `EmailEngagementUpdate` |
| `backend/services/email/exceptions.py` | Added `WebhookError`, `WebhookSignatureError`, etc. |
| `backend/services/email/webhook_service.py` | Webhook processing service |
| `backend/routes/email_webhooks.py` | `POST /webhooks/resend` endpoint |
| `frontend/components/email/EmailStatusBadge.tsx` | Derives display state from status + counters |
| `backend/tests/unit/services/email_service/test_webhook_service.py` | 26 unit tests |

**Test Results:** 42 tests passing (16 Phase 2A + 26 Phase 2B)

### 2B.0.1 Remaining Manual Steps

#### Step 1: Run Migration in Supabase
Execute `database/009_create_email_events.sql` in Supabase SQL Editor.

#### Steps 2 & 3: Webhook Configuration (REQUIRES DOMAIN)

**Without a domain, skip steps 2 and 3.** Resend cannot reach localhost.

**When you have a domain:**

1. Go to Resend Dashboard → Webhooks → Add Webhook
2. Set endpoint URL: `https://your-domain.com/webhooks/resend`
3. Subscribe to events: `email.delivered`, `email.opened`, `email.clicked`, `email.bounced`, `email.complained`
4. Copy the Signing Secret (starts with `whsec_`)
5. Add to `backend/.env`:
   ```
   RESEND_WEBHOOK_SECRET=whsec_xxxxxxxxxxxxxxxxxxxxxxxx
   ```

### 2B.0.2 Local Testing Without Domain

You can test the webhook code locally using curl to simulate Resend webhooks:

```bash
# 1. Start backend
cd backend && source venv/bin/activate && python main.py

# 2. Send an email via the app to create a sent_emails record

# 3. Get the external_id from Supabase:
#    Table Editor → sent_emails → copy external_id from most recent row

# 4. Simulate webhook events:

# Delivered event
curl -X POST http://localhost:8000/webhooks/resend \
  -H "Content-Type: application/json" \
  -d '{"type": "email.delivered", "data": {"email_id": "PASTE_EXTERNAL_ID_HERE"}}'

# Opened event
curl -X POST http://localhost:8000/webhooks/resend \
  -H "Content-Type: application/json" \
  -d '{"type": "email.opened", "data": {"email_id": "PASTE_EXTERNAL_ID_HERE"}}'

# Clicked event
curl -X POST http://localhost:8000/webhooks/resend \
  -H "Content-Type: application/json" \
  -d '{"type": "email.clicked", "data": {"email_id": "PASTE_EXTERNAL_ID_HERE"}}'

# Bounced event
curl -X POST http://localhost:8000/webhooks/resend \
  -H "Content-Type: application/json" \
  -d '{"type": "email.bounced", "data": {"email_id": "PASTE_EXTERNAL_ID_HERE"}}'
```

**Verify in database:**
- `sent_emails` table: Check `status`, `open_count`, `click_count`, `delivered_at`, etc.
- `email_events` table: Raw webhook events logged
- `activities` table: `email_opened`, `email_bounced` activities logged

### 2B.1 Database Schema Addition

```sql
-- Migration: 009_create_email_events.sql

-- Email tracking events (raw event log)
-- HARDENING (Phase 2B+): Add idempotency protection for webhook retries
-- Option A: UNIQUE(email_id, event_type, occurred_at)
-- Option B: Store resend_event_id and dedupe on insert
-- For now: Accept possible duplicates, fix in hardening phase
CREATE TABLE email_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email_id UUID NOT NULL REFERENCES sent_emails(id) ON DELETE CASCADE,
    event_type VARCHAR(50) NOT NULL CHECK (
        event_type IN ('delivered', 'opened', 'clicked', 'bounced', 'complained')
    ),
    metadata JSONB DEFAULT '{}',  -- Can store resend_event_id here for later deduping
    occurred_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_email_events_email ON email_events(email_id);
CREATE INDEX idx_email_events_type ON email_events(event_type);

-- Add ENGAGEMENT tracking columns to sent_emails (counters + timestamps)
-- NOTE: These are for engagement tracking, NOT status
-- "opened" is derived from open_count > 0
ALTER TABLE sent_emails ADD COLUMN IF NOT EXISTS delivered_at TIMESTAMPTZ;
ALTER TABLE sent_emails ADD COLUMN IF NOT EXISTS first_opened_at TIMESTAMPTZ;
ALTER TABLE sent_emails ADD COLUMN IF NOT EXISTS open_count INT DEFAULT 0;
ALTER TABLE sent_emails ADD COLUMN IF NOT EXISTS first_clicked_at TIMESTAMPTZ;
ALTER TABLE sent_emails ADD COLUMN IF NOT EXISTS click_count INT DEFAULT 0;
ALTER TABLE sent_emails ADD COLUMN IF NOT EXISTS bounced_at TIMESTAMPTZ;

-- IMPORTANT: Status remains DELIVERY-ONLY (no 'opened' or 'clicked')
-- Engagement is derived from counters, not stored as status
-- This allows rules like "delivered but not opened after X days"
-- Status constraint already correct from 008: sent | failed | delivered | bounced
```

### 2B.2 Webhook Handler

```python
# backend/routes/email_webhooks.py

from fastapi import APIRouter, Request, HTTPException
from datetime import datetime
import hmac
import hashlib
import logging
import os

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhooks", tags=["webhooks"])

RESEND_WEBHOOK_SECRET = os.getenv("RESEND_WEBHOOK_SECRET", "")

def verify_webhook_signature(payload: bytes, signature: str) -> bool:
    """Verify Resend webhook signature."""
    if not RESEND_WEBHOOK_SECRET:
        logger.warning("RESEND_WEBHOOK_SECRET not configured")
        return True  # Allow in dev

    expected = hmac.new(
        RESEND_WEBHOOK_SECRET.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, signature)

@router.post("/resend")
async def resend_webhook(request: Request):
    """
    Handle Resend webhook events.

    IMPORTANT (from GPT5.2 review):
    - status is DELIVERY-ONLY: sent | delivered | bounced | failed
    - opened/clicked are tracked via counters, NOT status
    - Use datetime.utcnow().isoformat(), NOT 'now()' strings
    """

    body = await request.body()
    signature = request.headers.get("svix-signature", "")

    if not verify_webhook_signature(body, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    event_type = payload.get("type", "")
    data = payload.get("data", {})
    external_id = data.get("email_id")

    if not external_id:
        return {"status": "ignored", "reason": "no email_id"}

    logger.info(f"WEBHOOK: {event_type} for {external_id}")

    from utils.db_auth import db_auth_manager

    # Find our email by external_id
    result = db_auth_manager.supabase.table('sent_emails')\
        .select('id, user_id, contact_id, company_id, open_count, click_count')\
        .eq('external_id', external_id)\
        .execute()

    if not result.data:
        return {"status": "ignored", "reason": "email not found"}

    email = result.data[0]
    email_id = email['id']
    now = datetime.utcnow().isoformat()

    # Store event (always)
    db_auth_manager.supabase.table('email_events').insert({
        'email_id': email_id,
        'event_type': event_type.replace('email.', ''),
        'metadata': data,
    }).execute()

    # Update sent_emails based on event
    update_data = {}

    if event_type == "email.delivered":
        # DELIVERY status change
        update_data = {'status': 'delivered', 'delivered_at': now}

    elif event_type == "email.opened":
        # ENGAGEMENT tracking only - no status change
        new_count = (email.get('open_count') or 0) + 1
        update_data = {'open_count': new_count}
        if new_count == 1:
            update_data['first_opened_at'] = now

        # Log activity
        db_auth_manager.supabase.table('activities').insert({
            'user_id': email['user_id'],
            'contact_id': email.get('contact_id'),
            'company_id': email.get('company_id'),
            'activity_type': 'email_opened',
            'metadata': {'open_count': new_count}
        }).execute()

    elif event_type == "email.clicked":
        # ENGAGEMENT tracking only - no status change
        new_count = (email.get('click_count') or 0) + 1
        update_data = {'click_count': new_count}
        if new_count == 1:
            update_data['first_clicked_at'] = now

    elif event_type == "email.bounced":
        # DELIVERY status change
        update_data = {'status': 'bounced', 'bounced_at': now}

        # Log activity
        db_auth_manager.supabase.table('activities').insert({
            'user_id': email['user_id'],
            'contact_id': email.get('contact_id'),
            'company_id': email.get('company_id'),
            'activity_type': 'email_bounced',
            'metadata': data
        }).execute()

    if update_data:
        db_auth_manager.supabase.table('sent_emails')\
            .update(update_data)\
            .eq('id', email_id)\
            .execute()

    return {"status": "ok"}
```

### 2B.3 Frontend: Email Status Badge

```tsx
// frontend/components/email/EmailStatusBadge.tsx
//
// IMPORTANT: Display state is DERIVED from status + counters
// - status is delivery-only: sent | delivered | bounced | failed
// - "Opened" display is derived from openCount > 0

interface EmailStatusBadgeProps {
  // Delivery status from DB
  status: 'sent' | 'delivered' | 'bounced' | 'failed';
  // Engagement counters (for deriving display)
  openCount?: number;
  clickCount?: number;
}

const STATUS_CONFIG = {
  sent: { label: 'Sent', color: 'bg-gray-100 text-gray-700', priority: 1 },
  delivered: { label: 'Delivered', color: 'bg-blue-100 text-blue-700', priority: 2 },
  opened: { label: 'Opened', color: 'bg-green-100 text-green-700', priority: 3 },
  clicked: { label: 'Clicked', color: 'bg-emerald-100 text-emerald-700', priority: 4 },
  bounced: { label: 'Bounced', color: 'bg-red-100 text-red-700', priority: 0 },
  failed: { label: 'Failed', color: 'bg-red-100 text-red-700', priority: 0 },
};

export default function EmailStatusBadge({ status, openCount, clickCount }: EmailStatusBadgeProps) {
  // Derive display state from status + counters
  // Priority: clicked > opened > delivered > sent > bounced/failed
  let displayState: keyof typeof STATUS_CONFIG = status;

  if (status === 'delivered') {
    if (clickCount && clickCount > 0) {
      displayState = 'clicked';
    } else if (openCount && openCount > 0) {
      displayState = 'opened';
    }
  }

  const config = STATUS_CONFIG[displayState];

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${config.color}`}>
      {config.label}
      {displayState === 'opened' && openCount && openCount > 1 && (
        <span className="ml-1">({openCount}x)</span>
      )}
    </span>
  );
}
```

### 2B.4 Checklist

- [x] Create migration `009_create_email_events.sql`
- [x] Run migration in Supabase
- [x] Create `backend/services/email/webhook_service.py`
- [x] Create `backend/routes/email_webhooks.py`
- [x] Register webhook routes in `main.py`
- [x] Create EmailStatusBadge component
- [x] Unit tests (26 tests passing)
- [ ] Configure webhook in Resend dashboard (requires domain)
- [ ] Update SentEmailsList to show status badges
- [ ] Test: Send email → Wait for open → Verify webhook received (requires domain)
- [ ] Verify: Activities show email_opened events

**Additional deliverables:**
- [x] CODING_STANDARDS compliance (enums, Pydantic models, domain exceptions)
- [x] Structured logging throughout
- [x] Dependency injection for testability
- [x] Local testing guide with curl commands

**Note:** Real webhook integration requires a public domain. See section 2B.0.2 for local testing instructions.

**STOP after 2B. Ship. Observe. Get real usage data before Phase 3.**

### 2B.2 Webhook Hardening (Trust Layer) ✅ COMPLETE

**Status:** SHIPPED (2026-01-29)
**Goal:** "Ensure every signal is processed exactly once, safely, and explainably."

**Files Created/Modified:**

| File | Purpose |
|------|---------|
| `backend/migrations/010_webhook_hardening.sql` | Idempotency + bounce tracking columns |
| `backend/services/email/constants.py` | Added `WebhookDecision` enum, `VALID_STATUS_TRANSITIONS` |
| `backend/services/email/models.py` | Added `decision`, `resend_event_id` to `WebhookProcessResult` |
| `backend/services/email/webhook_service.py` | Idempotency, invariant checks, bounce handling |
| `backend/services/email/email_service.py` | Bounce prevention (blocks sending to invalid emails) |
| `backend/tests/unit/services/email_service/test_webhook_hardening.py` | Unit tests for all guarantees |

**Guarantees Implemented:**

| Guarantee | Implementation |
|-----------|----------------|
| **Idempotency** | Dedupe via `resend_event_id` unique index in email_events |
| **No Status Regression** | `VALID_STATUS_TRANSITIONS` enforcement (bounced is terminal) |
| **Counters Only Increment** | Invariant check in `_compute_engagement_update()` |
| **Bounce Marks Invalid** | `_mark_contact_email_invalid()` sets `email_status='invalid'` |
| **Bounce Prevents Send** | `_is_contact_email_valid()` check before sending |
| **Operational Visibility** | `WebhookDecision` enum in every result for tracing |

**Checklist:**

- [x] Create migration `010_webhook_hardening.sql`
- [x] Add `WebhookDecision` enum to constants.py
- [x] Add `VALID_STATUS_TRANSITIONS` to constants.py
- [x] Update `WebhookProcessResult` model with `decision`, `resend_event_id`
- [x] Update `EmailEventRecord` model with `resend_event_id`
- [x] Implement `_is_duplicate_event()` in webhook_service
- [x] Implement `_is_valid_status_transition()` in webhook_service
- [x] Update `_compute_engagement_update()` with invariant checks
- [x] Implement `_mark_contact_email_invalid()` in webhook_service
- [x] Update `process_webhook()` flow with idempotency and decision tracking
- [x] Update `_store_event()` to include resend_event_id
- [x] Implement `_is_contact_email_valid()` in email_service
- [x] Update `send_email()` with bounce prevention
- [x] Create `test_webhook_hardening.py` with comprehensive tests
- [ ] Run migration in Supabase

### 2B.3 Future Hardening (Deferred)

These refinements can be added later if needed:

1. **Rate Limiting**
   - Resend has limits (free tier: 100/day, 3000/month)
   - Add client-side throttling if needed
   - Show remaining quota in UI

---

## Phase 3: Reply Detection + Auto Follow-ups 🔲 DEFERRED

**Goal:** Intelligent reminders based on email activity.

**Prerequisites:**
- Phase 2A and 2B complete
- Real user data to validate rules
- Decision: Gmail OAuth vs Manual Forward

**What this phase includes:**
- Gmail OAuth integration (read-only)
- Reply detection service
- Auto-generated follow-up reminders
- Rules engine (no reply after 5 days, opened but no reply, etc.)

**Why deferred:**
- Adds complexity (OAuth flow, privacy concerns)
- Needs real usage data to tune rules
- Phase 2A/2B already provide significant value

**Detailed spec preserved below for when ready.**

### 3.1 Reply Detection Options

**Option A: Manual Forward (Simple)**
```
User receives reply → Forwards to replies@interestink.com → We parse and link
```

**Option B: Gmail OAuth (Recommended when ready)**
```
User connects Gmail (read-only) → We scan for replies to our sent emails → Auto-link
```

### 3.2 Follow-up Rules Engine

```python
FOLLOWUP_RULES = [
    {
        "name": "no_reply_5_days",
        "condition": {
            "email_status": "delivered",
            "days_since_sent": 5,
            "no_reply": True,
        },
        "action": {
            "create_reminder": True,
            "reminder_type": "follow_up",
            "title": "Follow up with {{contact_name}}",
        }
    },
    {
        "name": "opened_no_reply_3_days",
        "condition": {
            "email_status": "opened",
            "days_since_opened": 3,
            "no_reply": True,
        },
        "action": {
            "create_reminder": True,
            "priority": "high",
            "title": "{{contact_name}} opened but didn't reply",
        }
    },
]
```

---

## Phase 4: Chrome Extension 🔲 DEFERRED INDEFINITELY

**Only pursue if:**
- Phases 1-3 are stable and adopted
- You want LinkedIn contact capture
- You have dedicated frontend engineer

**Recommendation:** Defer indefinitely. Phases 1-3 already surpass Teal/Huntr.

---

## Technical Requirements

### Environment Variables (Full List)

```env
# Required for Phase 2A
RESEND_API_KEY=re_xxxxxxxxxxxx
EMAIL_FROM_DOMAIN=mail.interestink.com

# Required for Phase 2B
RESEND_WEBHOOK_SECRET=whsec_xxxxx

# Required for Phase 3 (when implemented)
GOOGLE_CLIENT_ID=xxxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=xxxxx
GOOGLE_REDIRECT_URI=https://interestink.com/auth/google/callback
```

### Domain Setup (for Email Sending)

1. Add DNS records for `mail.interestink.com`:
   - SPF record
   - DKIM record
   - DMARC record
2. Verify domain in Resend dashboard
3. Set up webhook endpoint (Phase 2B)

---

## Testing Checklist

### Phase 1 Tests (should all pass)
- [ ] Creating activity on status change
- [ ] Status transitions reject invalid jumps
- [ ] Timeline renders from activities
- [ ] Status badge reflects backend state

### Phase 2A Tests
- [ ] Email sends via Resend
- [ ] sent_emails record created with status='sent'
- [ ] Activity logged (activity_type='email_sent')
- [ ] Company auto-updated to 'contacted' (first email only)
- [ ] Second email to same company does NOT change status

### Phase 2B Tests
- [ ] Webhook updates delivery status (sent → delivered)
- [ ] Webhook updates open_count (not status)
- [ ] Webhook updates click_count (not status)
- [ ] email_events table populated for all events
- [ ] Activity logged on open (activity_type='email_opened')
- [ ] UI badge shows "Opened" when open_count > 0 (derived, not stored)
- [ ] Status badge shows correct state

---

## Success Metrics

| Metric | Target | When to Measure |
|--------|--------|-----------------|
| Email send adoption | 30%+ of contacts get emailed | After Phase 2A |
| Open rate | 40%+ | After Phase 2B |
| Status tracking usage | 80%+ companies have status beyond 'interested' | Phase 1 |

---

## Key Design Principles

1. **You send it = you track it** - No guessing, complete audit trail
2. **Manual is the fallback** - Everything works without email sending
3. **User trust > automation** - Never auto-send, always user-initiated
4. **Privacy first** - Store minimal data (body_hash, not full body)
5. **Deterministic core** - LLM only for drafting, never state changes
6. **Ship early, iterate** - Phase 2A alone is valuable, don't overbuild

---

## Competitive Positioning (After Phase 2B)

| Feature | Teal | Huntr | InterestInk |
|---------|------|-------|-------------|
| Job tracking | ✅ | ✅ | ✅ |
| Contact CRM | ✅ | ✅ | ✅ |
| Email templates | ✅ (copy/paste) | ❌ | ✅ |
| **Email sending** | ❌ (mailto:) | ❌ | ✅ **Platform sends** |
| **Open tracking** | ❌ | ❌ | ✅ |
| Reply detection | ❌ | ⚠️ | 🔲 Phase 3 |
| Activity timeline | ✅ | ✅ | ✅ |

**InterestInk = Job Tracker + Sales Engagement Platform**

---

*Plan updated: 2026-01-29*
*Status: Phase 1 + 2A + 2B + 2B.2 Complete (code), Ready for Phase 3*
*Note: Phase 2B webhook integration requires domain for real Resend webhooks*
*Note: Run migration 010_webhook_hardening.sql in Supabase to enable idempotency*
