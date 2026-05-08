# Incident Response — Personal Data Breach

GDPR Art 33 requires notification to the supervisory authority within
**72 hours** of becoming aware of a personal data breach (unless the
breach is unlikely to risk individuals' rights and freedoms). Art 34
requires direct notification to affected data subjects when the
breach is likely to result in a high risk.

This runbook is the playbook for hitting both deadlines.

## What counts as a personal data breach

Per GDPR Art 4(12), a breach of security leading to **accidental or
unlawful destruction, loss, alteration, unauthorised disclosure of, or
access to** personal data we control. Concretely for Trajectry:

- Anyone exfiltrates rows from Supabase tables containing user data
  (resume content, chat history, contact info, saved companies, email
  addresses, etc.)
- An attacker forges a session JWT and accesses another user's data
  (the `auth.uid()` RLS policies are the gate; if those policies are
  disabled or bypassed, that's a breach)
- The Resend webhook endpoint is hit with crafted payloads that
  exfiltrate email-tracking metadata
- The frontend's `NEXT_PUBLIC_SUPABASE_ANON_KEY` is used to dump
  anon-readable tables we hadn't gated with RLS (see
  016/025/026 migrations — historical examples of exactly this)
- A backup, log, or analytics export ends up in a public location
  (CloudWatch logs that contain user emails, an S3 bucket misconfig,
  an accidentally public Sentry project, etc.)

If unsure: assume yes and follow the runbook. Better to over-report
than miss the 72-hour window.

## The 72-hour clock

Starts when a member of the team **becomes aware** that a breach has
occurred. Aware means: confirmed, not "suspected." A bug report saying
"I saw another user's data" starts the clock at suspicion-confirmed
moment, not bug-fix moment.

## Steps in order — first hour

### 1. Stop the bleeding

Whichever of these applies:

- Disable the affected endpoint via the platform's secret store: set a
  feature flag, deploy a hotfix that returns 503, or scale to zero.
- Rotate the leaked credential. If `SUPABASE_ANON_KEY` leaked: rotate
  in Supabase Dashboard → Settings → API → "Generate new anon key",
  then redeploy frontend with new key. If `SUPABASE_SERVICE_ROLE_KEY`
  leaked: same place, then redeploy backend.
- If RLS was off on a table: enable it immediately. SQL Editor
  one-liner:
  ```sql
  ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;
  ```
  Verify with: `curl -s "$URL/rest/v1/<table>?select=count" -H "apikey: $ANON_KEY"` — must return `[{"count":0}]`.
- If a webhook signature was wrong: revert the deploy or set the
  endpoint to 503 until fixed.

### 2. Preserve evidence

Before doing more remediation, capture:

- Supabase logs for the affected period:
  Dashboard → Logs → Postgres logs / API logs → filter by table or
  endpoint, **export to CSV**.
- Sentry events for the affected window: Sentry → Issues → filter by
  date range → Export.
- Application logs from the platform (Railway / Render / Vercel / etc.)
  for the same window.
- Any alerting that fired (Slack, PagerDuty, email).

Do this **before** the 72-hour clock pressures you to skip steps. Logs
roll off fast on free / low-tier platforms.

### 3. Identify scope

Answer these — write them down, you'll need them for the report:

| Question | Where to look |
|---|---|
| When did the breach start? | First Supabase / app log line showing the unusual access |
| When did it stop? | Last suspicious log line, or "still ongoing" |
| How many users affected? | `SELECT COUNT(DISTINCT user_id) FROM <affected_table> WHERE <condition>` |
| What categories of data? | Schema of affected table — email addresses, free-form chat, resume text, etc. |
| What was the attack vector? | Forged JWT? Missing RLS? Compromised credential? |
| Is the vulnerability fixed? | "Yes — see commit X" or "No — mitigation in place but root fix pending" |

### 4. Loop in the right people

- **Founder / accountable person** — owns the legal notification
- **Engineer who wrote the affected code** — knows the system fastest
- **Legal / DPO** if applicable — drafts the regulator notification

For Trajectry today, that's likely just one or two people. Use a
dedicated Slack thread or document — keep everything in one place
for later review.

## 24-hour mark — internal report

Write up:

- Timeline of detection → containment → fix
- Scope: which users, which tables, which columns, which time window
- Mitigation steps taken so far
- Open risks: is the same vulnerability present elsewhere? (e.g.
  if RLS was off on one table, audit ALL tables — see the 016/025/026
  migration history for the pattern this codebase has had)

## 72-hour mark — regulator notification

For Trajectry (operating in the Netherlands) the supervisory authority
is the **Autoriteit Persoonsgegevens (AP)**. Notification form:

  https://www.autoriteitpersoonsgegevens.nl/melden-van-een-datalek

The form requires:

- Organisation name and contact
- Description of the breach (what happened, when)
- Categories of data subjects affected (e.g. "users of the Trajectry
  platform")
- Approximate number of affected data subjects
- Categories of personal data affected
- Likely consequences for affected individuals
- Measures taken to address the breach and mitigate possible adverse
  effects

If you don't have all the information within 72 hours, **submit
anyway** with what you know. AP allows follow-up amendments.

## When to notify users directly (GDPR Art 34)

Required when the breach is "likely to result in a high risk" to
rights and freedoms. Examples:

- Email addresses + plaintext content of chat messages (high risk —
  enables targeted phishing)
- Resume content (high risk — sensitive personal data)
- Authentication tokens or password material (always notify)

Not required when:

- The data was encrypted with strong, current keys and the keys are
  not also compromised
- We have already taken measures that ensure the high risk is no
  longer likely (e.g. rotated all session JWTs so leaked tokens are
  invalidated)

Direct notification format: a clear, plain-language email to affected
users including:

- What happened
- What data was affected (specific fields, not "personal data")
- What we're doing about it
- What they should do (rotate password? watch for phishing?)
- Contact for questions

Send via Resend or whichever transactional provider is wired up. Track
delivery in `sent_emails` with `email_type='breach_notification'` so
audit can verify reach later.

## After the dust settles

Within 7 days of resolution:

- Post-mortem document: timeline, root cause, what we changed to
  prevent recurrence
- Open follow-up tickets for systemic issues (e.g. "audit all tables
  for RLS coverage", "add CI check for missing RLS on new tables")
- Update this runbook if any step was unclear or missing during the
  incident — keep the next response faster

## Quick-reference numbers

| Item | Value |
|---|---|
| Supervisory authority (NL) | Autoriteit Persoonsgegevens (AP) |
| Notification deadline | 72 hours from awareness |
| User notification deadline | "Without undue delay" if high risk |
| Records retention for breach reports | At least 3 years |

## Related docs

- `BACKUP_AND_RECOVERY.md` — restoration runbook (often touches breach
  scope when a breach involves data corruption)
- `016_rls_enforcement.sql` / `025_drop_orphaned_tables.sql` /
  `026_rls_unprotected_tables.sql` — RLS hardening history

## Owner

Update on first incident or when team structure changes:

- **Incident commander** (decides escalation, signs the report): _______
- **Technical lead** (drives containment / fix): _______
- **Comms** (drafts user-facing email if Art 34 applies): _______
