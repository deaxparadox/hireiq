# Data Breach Notification Procedure

> **Audit B3.** GDPR Article 33 requires data controllers to notify the
> supervisory authority of a personal-data breach **within 72 hours** of
> becoming aware of it. Article 34 separately requires notifying affected
> data subjects "without undue delay" when the breach is "likely to
> result in a high risk" to their rights and freedoms. This document is
> the operational playbook for that timeline.

**Audience:** anyone on engineering or ops who is on-call when a
suspected breach surfaces. Print or bookmark — when the clock starts
ticking you don't want to be hunting for this.

---

## What counts as a personal-data breach?

A breach is **any** event where personal data is exposed, altered, or
made unavailable **in a way that the user did not authorise**. The GDPR
definition is broad on purpose. Examples:

| Severity | Example |
|---|---|
| **High** | Production database dump posted publicly. JWT signing key leaked. Service-role Supabase key in a public repo or chat log. |
| **High** | Unauthorised access to `user_profiles` / `voice_session_transcripts` / `sent_emails` by anyone other than the owner. |
| **Medium** | An RLS policy bug that exposes one user's data to another (even briefly). |
| **Medium** | A misconfigured backup or log pipeline that retains data past the documented retention window. |
| **Low** | One user accidentally sees another's notification preview but no actual content. |
| **Not a breach** | A user's account is compromised because they reused a weak password elsewhere (but DO treat as a security incident — see step 6). |

When in doubt, treat the event as a breach and start the clock. It is
better to over-notify than to miss the 72-hour window.

---

## The 72-hour clock

The clock starts when **a member of staff becomes aware** that personal
data was probably compromised — not when the breach happened, not when
it's confirmed. Suspicion is enough.

```
  T+0h   Incident detected
   │
   ├─ Step 1: page the incident commander
   ├─ Step 2: contain
   ├─ Step 3: investigate + scope
   │
  T+24h  Should know scope + affected user count by here
   │
   ├─ Step 4: prepare regulator notification draft
   ├─ Step 5: prepare user notification draft if Art 34 applies
   │
  T+72h  REGULATOR NOTIFICATION DEADLINE (Art 33)
   │
   ├─ Step 6: send Art 33 notification
   ├─ Step 7: send Art 34 notification (if high risk)
   └─ Step 8: post-mortem + audit log entry
```

---

## Step-by-step

### 1. Page the incident commander

Within **15 minutes** of detection. The IC owns the timeline and is the
single point of contact for regulators + users + leadership.

- Open `#security-incidents` Slack channel and start a thread.
- Page on-call via PagerDuty / phone — whatever the team uses.
- Note the **detection timestamp** in the thread. This is T+0h.

### 2. Contain the leak (do NOT investigate first)

Stop the bleeding before you understand it. Common containment moves:

- **Compromised credential** (PAT, service-role key, OAuth token):
  rotate immediately in the issuer's dashboard. Re-deploy any service
  that consumed the credential.
- **Public exposure** (S3 bucket / repo / paste): take the resource
  private. Request cache deletion from Google / Bing if indexed.
- **Application bug** (RLS policy hole, IDOR): roll back to the last
  known-good deploy, or hotfix and deploy. Disable the affected
  endpoint behind a flag if neither is fast.

Containment can degrade the service — that is preferable to ongoing
exposure.

### 3. Investigate + scope

Goal: be able to answer the regulator's questions at T+72h. Capture in
the Slack thread:

- **What** data was exposed? (Specific columns / tables.)
- **How many** data subjects? (Distinct user_id count.)
- **What did the attacker do?** (Read-only? Modified? Deleted?)
- **What's the worst-case impact?** (E.g. resume content + email
  address = doxxable. Hashed password = low impact.)
- **Root cause** in 1–2 sentences.

Useful queries:

```sql
-- Number of distinct users in the affected table during the window
SELECT COUNT(DISTINCT user_id) FROM <table>
 WHERE <column> >= '<incident start>'::timestamptz
   AND <column> <  '<incident end>'::timestamptz;

-- Audit logs around the incident
SELECT action, actor_id, actor_email, ip_address, details, created_at
FROM audit_logs
WHERE created_at BETWEEN '<start>' AND '<end>'
ORDER BY created_at DESC;
```

### 4. Draft the regulator notification (Art 33)

We file with the **Dutch Data Protection Authority** (Autoriteit
Persoonsgegevens / AP) since Trajectry is established in the
Netherlands. Filing URL:
<https://autoriteitpersoonsgegevens.nl/en/themes/dutch-dpa-and-data-protection-authorities/notification-of-a-data-breach>

The form needs:

1. **Nature** of the breach (read / alter / destroy / make unavailable).
2. **Categories** of data subjects + approximate numbers.
3. **Categories** of personal data + approximate numbers of records.
4. **Likely consequences** for the data subjects.
5. **Measures taken** to address the breach.
6. **Contact point** for follow-up (use `privacy@<our-domain>`).

Draft this offline in the Slack thread first. Have the DPO / legal
counsel review before submission if at all possible — but DO NOT miss
the 72-hour window waiting for review. A "we are still investigating"
filing is acceptable; you can update later.

### 5. Draft the user notification (Art 34)

Required when the breach is "**likely to result in a high risk**" to
data subjects. Examples that trigger Art 34:

- Email addresses + names exposed publicly.
- CV content / resume_work_experience exposed to anyone not the owner.
- voice_session_transcripts exposed to anyone not the owner.

Examples that do NOT typically trigger Art 34 (still notify regulator
under Art 33):

- Hashed passwords exposed (low risk — bcrypt is one-way).
- Internal analytics IDs exposed without joinable PII.

The user notification must be in **plain language** (not legalese) and
must include:

- A description of what happened.
- The name + contact of the DPO / privacy contact.
- Likely consequences for them specifically.
- Measures the user can take (rotate passwords, monitor accounts, etc.).
- Measures we have taken.

Template `docs/templates/breach-user-email.md` (TODO — write before
first incident; for now we'll compose ad-hoc).

### 6. Send notifications

- **Regulator:** submit the AP form. Save the confirmation number.
- **Affected users:** send via Resend, BCC `privacy@<our-domain>`
  for audit. Subject line should NOT mention "breach" in case it
  ends up in spam — use "Important update about your Trajectry
  account" or similar.

### 7. Account compromise vs breach

If individual user accounts are compromised (e.g. credential-stuffing
from a third-party leak) **and OUR systems are not the source**, this
is NOT a notifiable breach under GDPR. Still:

- Force-rotate sessions for affected user_ids.
- Send a security advisory email to the affected users.
- Log the incident in audit_logs but skip the AP filing.

### 8. Post-mortem

Within **5 business days** of containment:

- Write a blameless post-mortem in `docs/incidents/YYYY-MM-DD-<slug>.md`.
- Include: timeline, root cause, contributing factors, fixes, action
  items with owners + deadlines.
- Insert an `audit_logs` row with `action="DATA_BREACH"` referencing the
  post-mortem path so it's discoverable from the audit trail.

---

## Standing preparations

These reduce response time when an incident hits. Review **quarterly**:

| | |
|---|---|
| **DPO contact** | `privacy@<our-domain>` — alias, points at the on-call rotation. |
| **AP filing URL** | Bookmarked in `#security-incidents` channel topic. |
| **Audit log retention** | 12 months (see `docs/MIGRATION_CONSOLIDATION_PLAN.md`). |
| **Backup integrity** | Supabase point-in-time recovery enabled. Tested quarterly. |
| **Service-role key** | Stored in Railway env only. Never in repo. Rotate on PAT leak (see incident `2026-05-11`). |

---

## Why these specific numbers?

- **72 hours** — hard requirement from GDPR Art 33(1). Member states
  cannot extend it.
- **16+ age threshold** — GDPR Art 8 default; some EU countries allow
  13–16, but using the strictest threshold (16) keeps us compliant
  everywhere in the EEA.
- **12 months log retention** — what the privacy policy currently
  promises. Cron `retention-cron.yml` enforces it weekly.

---

*Last reviewed: 2026-05-11. Owner: engineering on-call rotation.*
*Test the procedure with a tabletop exercise at least once a year.*
