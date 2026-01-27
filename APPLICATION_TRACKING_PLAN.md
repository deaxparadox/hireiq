# Application Tracking Feature Plan

## Context

The user requested verification that `APPLICATION_TRACKING_PLAN.md` aligns with the existing `USER_FLOW.md` (v5.1) and `ARCHITECTURE.md` (v6.7).

**Task:** Confirm the application tracking feature integrates cleanly with the current 9-stage user flow:
1. Onboard → 2. Profile → 3. Persona → 4. Matches → 5. Explore → 6. Save Companies → 7. View Jobs → 8. Shortlist
→ 9. Connect & Engage

**Finding:** The APPLICATION_TRACKING_PLAN extends stages 6 and 9 without modifying stages 1-5, 7, or 8. It is purely additive.

### How Each Phase Maps to Existing Stages

| Phase | Extends Stage | What It Adds |
|-------|---------------|--------------|
| **Phase 1: Enhanced Manual Tracking** | Stage 6 (Save Companies) | Activities table for event logging, reminders table for follow-ups, granular status tracking (saved → applied → interviewing → offer/rejected/withdrawn → accepted), applied_at timestamps |
| **Phase 2: Email Sending from Platform** | Stage 9 (Connect & Engage) | Transforms existing "Email Draft" into full send capability via Resend API, adds open/click/reply tracking, sent_emails and email_events tables |
| **Phase 3: Automatic Follow-up System** | Stage 9 (Connect & Engage) | Rules engine for intelligent reminders based on email activity (no reply after 5 days, opened but no reply, etc.) |

### What Stays the Same

- **Stages 1-5** (Onboard, Profile, Persona, Matches, Explore): No changes
- **Stage 7** (View Jobs): No changes - tier system and job matching untouched
- **Stage 8** (Shortlist Jobs): No changes
- **UI Structure**: All new features nest within existing Saved sidebar section
- **Existing APIs**: No modifications to current routes

---

## Executive Summary

Build a complete job search CRM with email outreach capabilities. Unlike Teal/Huntr (templates + mailto:), InterestInk will **send emails from the platform** with full tracking—more like sales engagement tools (Salesloft, Apollo) than traditional job trackers.

**Key Differentiator:** You send it = you track it. Zero guessing.

---

## Industry Analysis

### What Competitors Actually Do

| Platform | Email Approach | Limitation |
|----------|----------------|------------|
| **Teal** | Templates + mailto: links | User sends externally, can't confirm delivery |
| **Huntr** | Gmail integration (reads incoming) | Only detects confirmations, not outreach |
| **Streak** | Lives in Gmail, tracks opens | User must use Gmail, not standalone |
| **Mailtrack** | Gmail plugin for read receipts | Plugin-dependent, no CRM |
| **Folk CRM** | Contact-centric, interaction timeline | No job seeker focus |

**Gap in Market:** No job tracker sends emails from the platform with full tracking.

### InterestInk Advantage

```
┌─────────────────────────────────────────────────────────────────┐
│                    InterestInk Platform                          │
│                                                                  │
│  User Actions (all tracked automatically):                       │
│  ├── Save company ────────────────► tracked                      │
│  ├── Save contact ────────────────► tracked                      │
│  ├── Draft email to contact ──────► tracked                      │
│  ├── Send email FROM platform ────► tracked (opens, clicks)      │
│  ├── Receive reply ───────────────► tracked + notified           │
│  ├── Mark as "Applied" ───────────► tracked                      │
│  ├── Set follow-up reminder ──────► tracked + auto-remind        │
│  └── Log interview scheduled ─────► tracked                      │
│                                                                  │
│  Result: Complete audit trail, zero guessing                     │
└─────────────────────────────────────────────────────────────────┘
```

---

## Phased Implementation Strategy

### Phase 1: Enhanced Manual Tracking
**Difficulty:** LOW | **Timeline:** 1 week | **Priority:** HIGH

Foundation for everything else. Industry standard baseline.

#### 1.1 Data Model Changes

```sql
-- Enhance saved_companies table
ALTER TABLE saved_companies ADD COLUMN applied_at TIMESTAMP;
ALTER TABLE saved_companies ADD COLUMN application_source VARCHAR(50); -- 'linkedin', 'company_site', 'referral', 'indeed', 'email'
ALTER TABLE saved_companies ADD COLUMN external_job_url TEXT;
ALTER TABLE saved_companies ADD COLUMN application_notes TEXT;
ALTER TABLE saved_companies ADD COLUMN follow_up_date DATE;
ALTER TABLE saved_companies ADD COLUMN last_activity_at TIMESTAMP;

-- New: Activities table (event log for everything)
CREATE TABLE activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id),
    company_id UUID REFERENCES saved_companies(id),
    contact_id UUID REFERENCES contacts(id),
    job_id UUID,
    activity_type VARCHAR(50) NOT NULL,
    -- Types: 'company_saved', 'contact_added', 'email_drafted', 'email_sent',
    --        'email_opened', 'email_clicked', 'email_replied', 'status_changed',
    --        'applied', 'interview_scheduled', 'offer_received', 'rejected', 'reminder_set'
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT NOW()
);

-- New: Reminders table
CREATE TABLE reminders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id),
    company_id UUID REFERENCES saved_companies(id),
    contact_id UUID REFERENCES contacts(id),
    reminder_type VARCHAR(50) NOT NULL, -- 'follow_up', 'interview', 'application_deadline', 'custom'
    title TEXT NOT NULL,
    note TEXT,
    due_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    snoozed_until TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_reminders_user_due ON reminders(user_id, due_at) WHERE completed_at IS NULL;
```

#### 1.2 Status State Machine

```
┌─────────┐
│  saved  │
└────┬────┘
     │
     ▼
┌──────────┐     ┌───────────┐
│ applied  │────▶│interviewing│
└────┬─────┘     └─────┬─────┘
     │                 │
     │    ┌────────────┼────────────┐
     │    ▼            ▼            ▼
     │ ┌───────┐  ┌────────┐  ┌──────────┐
     │ │ offer │  │rejected│  │withdrawn │
     │ └───┬───┘  └────────┘  └──────────┘
     │     │
     │     ▼
     │ ┌──────────┐
     └▶│ accepted │
       └──────────┘

Notes:
- rejected: Can happen at any stage
- withdrawn: User chose to withdraw
- All transitions logged to activities table
```

#### 1.3 UI Components

| Component | Description |
|-----------|-------------|
| **Quick Status Dropdown** | One-click status change in Kanban card header |
| **Applied Date Badge** | Shows "Applied Jan 22" on card |
| **Activity Timeline** | Chronological list of all interactions |
| **Reminder Widget** | Upcoming reminders in sidebar or card |
| **Status Color Coding** | Gray→Blue→Yellow→Green/Red |

#### 1.4 Files to Modify

| File | Changes |
|------|---------|
| `backend/routes/companies_routes.py` | Add PATCH /saved/{id}/status endpoint |
| `backend/routes/activities_routes.py` | New: GET /activities, POST /activities |
| `backend/routes/reminders_routes.py` | New: CRUD for reminders |
| `frontend/components/dashboard/SavedCompaniesKanban.tsx` | Quick status dropdown |
| `frontend/components/opportunities/OpportunityCard.tsx` | Applied date badge, activity count |
| `frontend/components/activities/ActivityTimeline.tsx` | New: Timeline component |
| `frontend/components/reminders/ReminderWidget.tsx` | New: Reminder list/create |

---

### Phase 2: Email Sending from Platform
**Difficulty:** MEDIUM-HIGH | **Timeline:** 2-3 weeks | **Priority:** HIGH

**This is the differentiator.** Send emails through InterestInk, track everything.

#### 2.1 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              Frontend                                    │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐               │
│  │ EmailComposer │  │ EmailTemplates│  │  SentEmails   │               │
│  │    Panel      │  │    Library    │  │    List       │               │
│  └───────┬───────┘  └───────┬───────┘  └───────┬───────┘               │
└──────────┼──────────────────┼──────────────────┼────────────────────────┘
           │                  │                  │
           ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                              Backend                                     │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐               │
│  │ EmailService  │  │ TemplateService│ │ TrackingService│              │
│  │ (send via     │  │ (CRUD +       │  │ (opens, clicks,│              │
│  │  Resend API)  │  │  personalize) │  │  replies)      │              │
│  └───────┬───────┘  └───────────────┘  └───────┬───────┘               │
└──────────┼─────────────────────────────────────┼────────────────────────┘
           │                                     │
           ▼                                     ▼
┌─────────────────┐                    ┌─────────────────┐
│  Resend API     │                    │  Webhook        │
│  (email send)   │                    │  (tracking)     │
└─────────────────┘                    └─────────────────┘
```

#### 2.2 Data Model for Emails

```sql
-- Email templates (system + user-created)
CREATE TABLE email_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users(id), -- NULL = system template
    name VARCHAR(100) NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    category VARCHAR(50), -- 'initial_outreach', 'follow_up', 'thank_you', 'networking', 'referral'
    variables JSONB DEFAULT '[]', -- ['contact_name', 'company_name', 'job_title']
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Sent emails (full audit trail)
CREATE TABLE sent_emails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES auth.users(id),
    contact_id UUID REFERENCES contacts(id),
    company_id UUID REFERENCES saved_companies(id),
    job_id UUID,

    -- Email content
    from_email VARCHAR(255) NOT NULL,
    to_email VARCHAR(255) NOT NULL,
    subject TEXT NOT NULL,
    body_html TEXT NOT NULL,
    body_text TEXT,

    -- Template reference
    template_id UUID REFERENCES email_templates(id),

    -- Tracking
    external_id VARCHAR(255), -- Resend message ID
    status VARCHAR(20) DEFAULT 'queued',
    -- Status: 'queued', 'sent', 'delivered', 'opened', 'clicked', 'replied', 'bounced', 'failed'

    -- Timestamps
    sent_at TIMESTAMP,
    delivered_at TIMESTAMP,
    first_opened_at TIMESTAMP,
    last_opened_at TIMESTAMP,
    open_count INT DEFAULT 0,
    first_clicked_at TIMESTAMP,
    click_count INT DEFAULT 0,
    replied_at TIMESTAMP,
    bounced_at TIMESTAMP,

    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_sent_emails_user ON sent_emails(user_id, created_at DESC);
CREATE INDEX idx_sent_emails_contact ON sent_emails(contact_id);
CREATE INDEX idx_sent_emails_status ON sent_emails(status);

-- Email tracking events (detailed log)
CREATE TABLE email_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email_id UUID NOT NULL REFERENCES sent_emails(id),
    event_type VARCHAR(50) NOT NULL, -- 'sent', 'delivered', 'opened', 'clicked', 'bounced', 'complained'
    metadata JSONB DEFAULT '{}', -- link clicked, IP, user agent, etc.
    occurred_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_email_events_email ON email_events(email_id);
```

#### 2.3 Email Service Integration (Resend)

**Why Resend:**
- Modern API, excellent DX
- Free tier: 3,000 emails/month
- Built-in tracking webhooks
- Great deliverability
- Easy domain verification

```python
# backend/services/email/email_service.py

import resend
from typing import Optional
from dataclasses import dataclass

@dataclass
class EmailResult:
    success: bool
    external_id: Optional[str]
    error: Optional[str]

class EmailService:
    def __init__(self):
        resend.api_key = os.getenv("RESEND_API_KEY")
        self.from_domain = os.getenv("EMAIL_FROM_DOMAIN", "mail.interestink.com")

    async def send_email(
        self,
        user_id: str,
        to_email: str,
        subject: str,
        body_html: str,
        contact_id: Optional[str] = None,
        company_id: Optional[str] = None,
        job_id: Optional[str] = None,
        template_id: Optional[str] = None,
    ) -> EmailResult:
        """Send email via Resend and store in database."""

        # Get user's display name for From
        user = await get_user(user_id)
        from_email = f"{user.full_name} <{user_id}@{self.from_domain}>"

        # Add tracking pixel
        tracking_pixel = f'<img src="{TRACKING_URL}/open/{email_id}" width="1" height="1" />'
        body_with_tracking = body_html + tracking_pixel

        # Wrap links for click tracking
        body_with_tracking = self._wrap_links(body_with_tracking, email_id)

        try:
            # Send via Resend
            response = resend.Emails.send({
                "from": from_email,
                "to": to_email,
                "subject": subject,
                "html": body_with_tracking,
                "headers": {
                    "X-Entity-Ref-ID": email_id,  # For webhook correlation
                }
            })

            # Store in database
            await self._store_sent_email(
                email_id=email_id,
                user_id=user_id,
                contact_id=contact_id,
                company_id=company_id,
                job_id=job_id,
                from_email=from_email,
                to_email=to_email,
                subject=subject,
                body_html=body_html,
                template_id=template_id,
                external_id=response["id"],
                status="sent",
            )

            # Log activity
            await log_activity(
                user_id=user_id,
                activity_type="email_sent",
                contact_id=contact_id,
                company_id=company_id,
                metadata={"subject": subject, "to": to_email}
            )

            return EmailResult(success=True, external_id=response["id"], error=None)

        except Exception as e:
            logger.error(f"EMAIL_SEND_ERROR: {e}")
            return EmailResult(success=False, external_id=None, error=str(e))
```

#### 2.4 Tracking Webhooks

```python
# backend/routes/email_webhooks.py

from fastapi import APIRouter, Request, HTTPException
import hmac
import hashlib

router = APIRouter(prefix="/webhooks/email", tags=["webhooks"])

@router.post("/resend")
async def resend_webhook(request: Request):
    """Handle Resend webhook events for email tracking."""

    # Verify webhook signature
    signature = request.headers.get("svix-signature")
    if not verify_resend_signature(await request.body(), signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    event_type = payload.get("type")
    data = payload.get("data", {})
    email_id = data.get("email_id")

    if event_type == "email.delivered":
        await update_email_status(email_id, "delivered", delivered_at=now())

    elif event_type == "email.opened":
        await db.execute("""
            UPDATE sent_emails
            SET status = 'opened',
                first_opened_at = COALESCE(first_opened_at, NOW()),
                last_opened_at = NOW(),
                open_count = open_count + 1
            WHERE external_id = :email_id
        """, {"email_id": email_id})

        # Log activity
        email = await get_email_by_external_id(email_id)
        await log_activity(
            user_id=email.user_id,
            activity_type="email_opened",
            contact_id=email.contact_id,
            company_id=email.company_id,
            metadata={"open_count": email.open_count + 1}
        )

    elif event_type == "email.clicked":
        link = data.get("link")
        await db.execute("""
            UPDATE sent_emails
            SET first_clicked_at = COALESCE(first_clicked_at, NOW()),
                click_count = click_count + 1
            WHERE external_id = :email_id
        """, {"email_id": email_id})

    elif event_type == "email.bounced":
        await update_email_status(email_id, "bounced", bounced_at=now())
        # TODO: Mark contact email as invalid

    # Store detailed event
    await store_email_event(email_id, event_type, data)

    return {"status": "ok"}
```

#### 2.5 Reply Detection

**Option A: Manual Forward (Simple)**
```
User receives reply in their inbox → Forwards to replies@interestink.com → We parse and link
```

**Option B: Gmail OAuth Read (Hybrid - Recommended)**
```
User connects Gmail (read-only) → We scan for replies to our sent emails → Auto-link
```

```python
# backend/services/email/reply_detector.py

class ReplyDetector:
    """Detect replies to emails we sent by scanning user's Gmail."""

    async def scan_for_replies(self, user_id: str) -> List[DetectedReply]:
        """Scan Gmail for replies to emails we sent."""

        # Get emails we sent to this user's contacts
        sent_emails = await get_user_sent_emails(user_id, status="delivered")

        # For each, check if there's a reply in Gmail
        gmail = await get_gmail_client(user_id)
        replies = []

        for email in sent_emails:
            # Search for emails FROM the contact TO the user
            query = f"from:{email.to_email} subject:Re: {email.subject}"
            messages = gmail.users().messages().list(userId='me', q=query).execute()

            for msg in messages.get('messages', []):
                msg_data = gmail.users().messages().get(userId='me', id=msg['id']).execute()
                received_at = parse_email_date(msg_data)

                if received_at > email.sent_at:
                    replies.append(DetectedReply(
                        sent_email_id=email.id,
                        contact_id=email.contact_id,
                        received_at=received_at,
                        snippet=msg_data.get('snippet', '')[:200]
                    ))

                    # Update email status
                    await update_email_status(email.id, "replied", replied_at=received_at)

                    # Log activity
                    await log_activity(
                        user_id=user_id,
                        activity_type="email_replied",
                        contact_id=email.contact_id,
                        company_id=email.company_id,
                        metadata={"snippet": msg_data.get('snippet', '')[:100]}
                    )

        return replies
```

#### 2.6 Email Templates Library

**System Templates (Pre-built):**

| Category | Template Name | Use Case |
|----------|---------------|----------|
| Initial Outreach | Cold Intro to Hiring Manager | First contact with HM |
| Initial Outreach | Referral Request | Ask connection for referral |
| Initial Outreach | Networking Coffee Chat | Request informational interview |
| Follow-up | Application Follow-up (1 week) | After applying, no response |
| Follow-up | Post-Interview Thank You | Within 24h of interview |
| Follow-up | Gentle Nudge (2 weeks) | Second follow-up |
| Networking | Reconnect with Old Contact | Re-engage dormant connection |
| Negotiation | Counter Offer | Respond to offer |

```python
# System templates seeded on deploy
SYSTEM_TEMPLATES = [
    {
        "name": "Cold Intro to Hiring Manager",
        "category": "initial_outreach",
        "subject": "Quick question about {{job_title}} at {{company_name}}",
        "body": """Hi {{contact_first_name}},

I came across the {{job_title}} role at {{company_name}} and wanted to reach out directly.

I'm currently a {{user_current_role}} with experience in {{user_skills}}. The role caught my attention because {{personalized_reason}}.

Would you have 15 minutes for a quick chat? I'd love to learn more about the team and share how I might contribute.

Best,
{{user_name}}""",
        "variables": ["contact_first_name", "job_title", "company_name", "user_current_role", "user_skills", "personalized_reason", "user_name"]
    },
    # ... more templates
]
```

#### 2.7 Frontend Components

| Component | Purpose |
|-----------|---------|
| `EmailComposer.tsx` | Rich text editor with template selection |
| `EmailTemplateLibrary.tsx` | Browse/search templates, preview |
| `SentEmailsList.tsx` | List of sent emails with status badges |
| `EmailDetailModal.tsx` | Full email view with tracking timeline |
| `EmailStatusBadge.tsx` | Visual: Sent → Delivered → Opened → Replied |

#### 2.8 Files to Create

| File | Purpose |
|------|---------|
| `backend/services/email/__init__.py` | Module init |
| `backend/services/email/email_service.py` | Send via Resend |
| `backend/services/email/template_service.py` | Template CRUD + personalization |
| `backend/services/email/tracking_service.py` | Open/click/reply tracking |
| `backend/services/email/reply_detector.py` | Gmail scanning for replies |
| `backend/routes/email_routes.py` | POST /emails/send, GET /emails, etc. |
| `backend/routes/email_webhooks.py` | Resend webhook handlers |
| `backend/routes/templates_routes.py` | Template CRUD |
| `frontend/components/email/EmailComposer.tsx` | Compose UI |
| `frontend/components/email/EmailTemplateLibrary.tsx` | Template browser |
| `frontend/components/email/SentEmailsList.tsx` | Sent emails list |
| `frontend/components/email/EmailStatusBadge.tsx` | Status indicator |

---

### Phase 3: Automatic Follow-up System
**Difficulty:** MEDIUM | **Timeline:** 1 week | **Priority:** MEDIUM

Intelligent reminders based on email activity.

#### 3.1 Follow-up Rules Engine

```python
# backend/services/followup/rules_engine.py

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
            "note": "No reply to your email about {{job_title}}. Consider sending a gentle follow-up.",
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
            "reminder_type": "follow_up",
            "title": "{{contact_name}} opened but didn't reply",
            "note": "They've seen your email {{open_count}} times. Good time to follow up.",
            "priority": "high",
        }
    },
    {
        "name": "interview_thank_you",
        "condition": {
            "company_status": "interviewing",
            "has_recent_interview": True,
            "no_thank_you_sent": True,
        },
        "action": {
            "create_reminder": True,
            "reminder_type": "thank_you",
            "title": "Send thank you to {{contact_name}}",
            "note": "Send within 24 hours of interview",
            "due_in_hours": 24,
        }
    },
]
```

#### 3.2 Background Job

```python
# backend/jobs/followup_checker.py

async def check_followup_rules():
    """Run periodically (every hour) to create automatic reminders."""

    # Get all users with sent emails
    users = await get_users_with_recent_activity()

    for user in users:
        for rule in FOLLOWUP_RULES:
            matches = await evaluate_rule(user.id, rule)

            for match in matches:
                # Check if reminder already exists
                existing = await get_existing_reminder(
                    user_id=user.id,
                    contact_id=match.contact_id,
                    reminder_type=rule["action"]["reminder_type"]
                )

                if not existing:
                    await create_reminder(
                        user_id=user.id,
                        contact_id=match.contact_id,
                        company_id=match.company_id,
                        **rule["action"]
                    )

                    # Notify user
                    await send_notification(user.id, f"Reminder: {rule['action']['title']}")
```

---

### Phase 4: Chrome Extension (Deferred)
**Difficulty:** HIGH | **Timeline:** 3-6 weeks | **Priority:** LOW

**Only pursue if:**
- Phase 1-3 are stable and adopted
- You want LinkedIn contact capture
- You have dedicated frontend engineer

**Recommendation:** Defer indefinitely. Phases 1-3 already surpass Teal/Huntr.

---

## Implementation Timeline

```
Week 1:     Phase 1 - Manual Tracking
            ├── Database schema (activities, reminders)
            ├── Status state machine
            ├── Quick status dropdown UI
            ├── Activity timeline component
            └── Reminder widget

Week 2-3:   Phase 2 - Email Sending
            ├── Resend integration
            ├── Email composer UI
            ├── Template library
            ├── Tracking webhooks
            └── Sent emails list

Week 4:     Phase 2 continued + Phase 3
            ├── Reply detection (Gmail OAuth)
            ├── Email status badges
            ├── Follow-up rules engine
            └── Automatic reminders

Week 5+:    Polish & Iterate
            ├── User feedback
            ├── Template improvements
            └── Edge cases
```

---

## Technical Requirements

### Environment Variables

```env
# Email (Resend)
RESEND_API_KEY=re_xxxxxxxxxxxx
EMAIL_FROM_DOMAIN=mail.interestink.com
TRACKING_BASE_URL=https://api.interestink.com/track

# Gmail OAuth (for reply detection)
GOOGLE_CLIENT_ID=xxxxx.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=xxxxx
GOOGLE_REDIRECT_URI=https://interestink.com/auth/google/callback

# Webhooks
RESEND_WEBHOOK_SECRET=whsec_xxxxx
```

### Domain Setup (for Email Sending)

1. Add DNS records for `mail.interestink.com`:
   - SPF record
   - DKIM record
   - DMARC record
2. Verify domain in Resend dashboard
3. Set up webhook endpoint

---

## Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Email send rate | 50%+ of saved contacts get emailed | emails_sent / contacts_saved |
| Open rate | 40%+ | opened / delivered |
| Reply rate | 15%+ | replied / delivered |
| Reminder completion | 70%+ | completed / created |
| Time to follow-up | < 3 days avg | avg(follow_up_date - last_activity) |

---

## Key Design Principles

1. **You send it = you track it** - No guessing, complete audit trail
2. **Manual is the fallback** - Everything works without email sending
3. **User trust > automation** - Never auto-send, always user-initiated
4. **Privacy first** - Store minimal data, clear on disconnect
5. **Graceful degradation** - Works without Gmail OAuth for replies

---

## Competitive Positioning

| Feature | Teal | Huntr | InterestInk |
|---------|------|-------|-------------|
| Job tracking | ✅ | ✅ | ✅ |
| Contact CRM | ✅ | ✅ | ✅ |
| Email templates | ✅ (copy/paste) | ❌ | ✅ (send from app) |
| Email sending | ❌ (mailto:) | ❌ | ✅ **Platform sends** |
| Open tracking | ❌ | ❌ | ✅ |
| Reply detection | ❌ | ⚠️ (Gmail read) | ✅ |
| Auto follow-up reminders | ⚠️ (manual) | ⚠️ (manual) | ✅ **Automatic** |
| Activity timeline | ✅ | ✅ | ✅ |

**InterestInk = Job Tracker + Sales Engagement Platform**

---

## References

- [Teal Job Tracker](https://www.tealhq.com/tools/job-tracker) - Templates, no sending
- [Huntr Contact Tracker](https://huntr.co/product/contact-tracker) - Gmail integration
- [Resend API Docs](https://resend.com/docs) - Email sending service
- [Streak CRM](https://www.streak.com/) - Gmail-based CRM with tracking
- [Folk CRM](https://www.folk.app/) - Contact-centric relationship management

---

*Plan updated: 2026-01-27*
*Status: Ready for Phase 1 implementation*
