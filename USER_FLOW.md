# Career Advisor Bot - User Flow

> **Version:** 8.2 | **Last Updated:** April 9, 2026
>
> **v8.2 exhaustive truth audit (second pass):** sidebar dropdown routes corrected
> (routes to `/app/settings?tab=*`, not separate pages; `/app/tasks` removed — doesn't
> exist; admin at `/admin` not `/app/admin`); company jobs endpoint uses `{company_name}`
> not `{company_id}`; profile-completeness + upload-resume prefixed with `/user`;
> POST /chat returns JSON (SSE is separate GET `/chat/progress/{session_id}`);
> field count corrected 27→20; Goal tab fields corrected to actual 10 fields;
> Preferences tab corrected (3-option segmented, no 1-5 weighting); "6-factor"
> leftover removed from Feature Nesting table; brittle line-number references
> replaced with stable symbol references.
>
> **v8.1 fixes:** contact waterfall corrected (Apollo primary, not Prospeo);
> Journey A gate behavior corrected (still checks gate via `getPostVoiceRoute`);
> profile tabs corrected to Goal/Preferences/Resume/Your Persona/Private notes;
> endpoint paths updated with `/apiv1` global prefix; `user_profiles.persona` →
> `persona_summary_json`; `tracking_activities` → `activities`; post-voice redirect
> points to `/app/matches` or `/app/profile?incomplete=true` (not `/app/chat`);
> 6-factor scoring table replaced with real 8-component apply-now weights;
> `/app/onboarding` documented as Journey A landing spot after email confirm.

---

## The Three Journeys to Matches

> Every user reaches the Matches page through exactly one of these three journeys.
> Any bug in onboarding maps back to one of them breaking.

```
┌──────────────────────────────────────────────────────────────────────────┐
│                                                                          │
│  JOURNEY A — NEW USER                                                    │
│  (Personalize → Signup → CV → Voicebot → Matches)                        │
│                                                                          │
│  Landing                                                                 │
│     │  click [Personalize]                                               │
│     ▼                                                                    │
│  Sign up modal                                                           │
│     │  email + password                                                  │
│     ▼                                                                    │
│  Confirm email (Supabase verification link)                              │
│     │                                                                    │
│     ▼                                                                    │
│  CV UPLOAD  ◄── MANDATORY, no skip button                                │
│     │                                                                    │
│     │  PDF/DOCX → Gemini parse → user_profiles                           │
│     │    ├── resume_skills                                               │
│     │    ├── resume_work_experience                                      │
│     │    ├── resume_education                                            │
│     │    └── raw_cv_text                                                 │
│     ▼                                                                    │
│  VOICEBOT (Akira, CV_PREFILL mode / Path B)                              │
│     │                                                                    │
│     │  Fewer questions — CV already has skills + experience:             │
│     │    ├── target_role                                                 │
│     │    ├── salary                                                      │
│     │    └── other preferences                                           │
│     ▼                                                                    │
│  /app/matches   ◄── GO STRAIGHT TO MATCHES                               │
│                     Do NOT show profile form after CV + voicebot.        │
│                     All data already collected.                          │
│                                                                          │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  JOURNEY B — RETURNING COMPLETE USER                                     │
│  (Login → Matches)                                                       │
│                                                                          │
│  Landing                                                                 │
│     │  click [Personalize]                                               │
│     ▼                                                                    │
│  Login modal                                                             │
│     │  email + password                                                  │
│     ▼                                                                    │
│  Gate check:                                                             │
│     target_role  (Goal tab)  present?                                    │
│     resume_skills (Resume tab) present?                                  │
│     │                                                                    │
│     │  YES to BOTH                                                       │
│     ▼                                                                    │
│  /app/matches   ◄── No profile screen, no voicebot                       │
│                                                                          │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  JOURNEY C — RETURNING INCOMPLETE USER                                   │
│  (Login → Profile with red fields → Matches)                             │
│                                                                          │
│  Landing                                                                 │
│     │  click [Personalize]                                               │
│     ▼                                                                    │
│  Login modal                                                             │
│     │  email + password                                                  │
│     ▼                                                                    │
│  Gate check:                                                             │
│     target_role  present?                                                │
│     resume_skills present?                                                │
│     │                                                                    │
│     │  NO — one or both missing                                          │
│     ▼                                                                    │
│  /app/profile?incomplete=true                                            │
│     │                                                                    │
│     │  Show profile form.                                                │
│     │  Highlight missing fields in RED:                                  │
│     │    ├── target_role (Goal tab) — if missing                         │
│     │    └── resume_skills (Resume tab) — if missing                     │
│     │  Do NOT launch voicebot.                                           │
│     │                                                                    │
│     ▼                                                                    │
│  User fills the red fields and saves                                     │
│     │                                                                    │
│     ▼                                                                    │
│  /app/matches                                                            │
│                                                                          │
│  NOTE: This user already uploaded CV + spoke to Akira previously.        │
│  The data was lost because Akira didn't capture correctly, CV parsing    │
│  missed skills, or the user manually deleted the fields.                 │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

### Journey Matrix

| Journey | Entry | Auth Action | Required Before Matches | Voicebot Mode | Profile Screen |
|---------|-------|-------------|-------------------------|---------------|----------------|
| **A** | [Personalize] (new) | Sign up + email confirm | CV upload (mandatory) + voicebot | CV_PREFILL (Path B) | None — skip straight to matches |
| **B** | [Personalize] (returning) | Log in | `target_role` + `resume_skills` already set | None | None |
| **C** | [Personalize] (returning) | Log in | `target_role` or `resume_skills` missing | None | Profile with RED fields |

### The Gate

```
┌──────────────────────────────────────────────┐
│  MATCHES GATE — profile completeness check   │
│                                              │
│  IF target_role  EXISTS  AND                 │
│     resume_skills EXISTS       → /app/matches │
│  ELSE                          → /app/profile?incomplete=true │
│                                              │
│  All three journeys run this gate. Journey A │
│  checks it after voicebot finishes via       │
│  `getPostVoiceRoute(profile)` in             │
│  `frontend/lib/profileJourney.ts::getPostVoiceRoute`. │
│  If CV + voicebot populated both fields →    │
│  matches. If either is still empty (e.g. CV  │
│  parse missed skills or voicebot didn't       │
│  capture target_role) → profile with RED     │
│  fields.                                     │
└──────────────────────────────────────────────┘
```

---

## UI Organization (App Shell + Sidebar)

```
┌──────────────────────────────────────────────────────────────────────────┐
│  SIDEBAR (80px, icons)              MAIN CONTENT AREA (/app/* routes)    │
│  ──────────────────                 ─────────────────────────────        │
│                                                                          │
│  ┌──────────┐                                                            │
│  │ 🧭 Matches│ ──→ /app/matches   Browse best-fit companies             │
│  └──────────┘     └─ DiscoverModal (embedInPage=true)                    │
│                                                                          │
│  ┌──────────┐                                                            │
│  │ ➕ Explore│ ──→ /app/chat      Chat interface (multi-turn search)     │
│  └──────────┘     └─ ChatInterface.tsx                                   │
│                                                                          │
│  ┌──────────┐                                                            │
│  │ 🏢 Shortlist─→ /app/pipeline   3-col: Prospects · Connect · Engage   │
│  └──────────┘     └─ SavedCompaniesKanban (embedInPage=true)             │
│                                                                          │
│  ┌──────────┐                                                            │
│  │ ☑ Tracking──→ /app/tracking    3-tab: Overview, Activities, Reminders │
│  └──────────┘     └─ TrackingModal (embedInPage=true)                    │
│                                                                          │
│  ┌──────────┐                                                            │
│  │ 👤 Profile──→ /app/profile     Profile editor (20 fields)             │
│  └──────────┘     └─ ProfileModal (embedInPage=true)                     │
│                      + completion % badge                                │
│                                                                          │
│  ─────────────                                                           │
│  User Avatar ──→ Account dropdown                                        │
│                  ├── /app/settings             — Settings page            │
│                  ├── /app/settings?tab=language — Language picker         │
│                  ├── /app/settings?tab=help    — Help / support           │
│                  ├── /admin                    — Admin (if admin role)    │
│                  ├── Upgrade plan (Stripe)                                │
│                  └── Logout / Delete Data (GDPR)                         │
│                                                                          │
│  MOBILE (< 768px):  Sidebar = overlay with toggle in top header          │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

**Feature Nesting:**

| Sidebar Section | Route | Contains |
|-----------------|-------|----------|
| **Matches** | `/app/matches` | Browse companies, 8-component scoring, save to Shortlist |
| **Explore** | `/app/chat` | Chat search, multi-turn refinement, company results |
| **Shortlist** | `/app/pipeline` | Prospects · Connect · Engage (3-column kanban) |
| **Tracking** | `/app/tracking` | Overview dashboard, activity timeline, reminder management |
| **Profile** | `/app/profile` | 20-field profile, persona, portfolio, voice onboarding (Akira) |

---

## Flow Overview

```
┌───────────────────────────────────────────────────────────────────────┐
│                                                                       │
│  LANDING PAGE (/)                                                     │
│  ├── "Never apply to a random job again"                              │
│  ├── [Explore] → /app/chat   (works for anonymous, limited features)  │
│  └── [Personalize] ─────────┐                                         │
│                             ▼                                         │
│                    Is user authenticated?                             │
│                       │                 │                             │
│                   NO  │                 │  YES                        │
│                       ▼                 ▼                             │
│                SignupModal         Gate check:                        │
│                       │            target_role + resume_skills?       │
│                       │                  │          │                 │
│                       ▼                  │ YES      │ NO              │
│              Email confirm               ▼          ▼                 │
│                       │             /app/matches   /app/profile?      │
│                       ▼               (B)           incomplete=true   │
│              /app/onboarding                        (C, RED fields)   │
│                       │                                               │
│                       ▼                                               │
│              CV upload (MANDATORY, no skip)                           │
│              Gemini parse → user_profiles                             │
│                       │                                               │
│                       ▼                                               │
│              Voicebot (Akira) Path B (CV_PREFILL)                     │
│              Collects target_role, salary, preferences                │
│                       │                                               │
│                       ▼                                               │
│              /app/matches    (A — straight to matches,                │
│                               NO profile form shown)                  │
│                       │                                               │
│       ┌───────────────┴───────────────┐                               │
│       ▼                               ▼                               │
│  MATCHES (/app/matches) ◄────────► EXPLORE CHAT (/app/chat)           │
│       │                              │                                │
│       └──────────┬───────────────────┘                                │
│                  ▼                                                    │
│  SAVE COMPANIES → moves to Shortlist                                  │
│                  │                                                    │
│                  ▼                                                    │
│  SHORTLIST (/app/pipeline) — 3-column kanban                          │
│  ├── PROSPECTS (col 1)                                                │
│  │   └── Inline jobs + status tracking                                │
│  │        [Connect First] ──────────┐                                 │
│  │        [Apply & Track]           │                                 │
│  │                                  ▼                                 │
│  ├── CONNECT (col 2)                                                  │
│  │   └── Suggested contacts (Apollo → Prospeo → LinkedIn fallback)    │
│  │                                  │                                 │
│  │                                  ▼                                 │
│  └── ENGAGE (col 3)                                                   │
│       └── [Email] → AI-generated draft via Gemini                     │
│                  │                                                    │
│                  ▼                                                    │
│  TRACKING (/app/tracking)                                             │
│  ├── Overview (summary stats)                                         │
│  ├── Activities (timeline)                                            │
│  └── Reminders (snooze / complete / delete)                           │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘
```

**Three-journey mapping**: the top half of this diagram is the fork described
above in "The Three Journeys to Matches" — A, B, C. The bottom half
(Matches → Shortlist → Tracking) is the same for all three journeys.

---

## Stage 1: Onboard

**Entry Points:**
- Landing page CTA → `/?auth=signup` (SignupModal overlaid on landing page)
- Returning user → `/?auth=login` (LoginModal overlaid on landing page)
- Direct link → `/auth/login` or `/auth/signup` (legacy standalone pages)
- SignupNudgeModal (triggered when anonymous user tries to save)

**Journey A landing after email confirm:** `/app/onboarding`
(`frontend/app/app/onboarding/page.tsx`). This page wraps the mandatory
CV upload + voicebot sequence and calls `getPostVoiceRoute(profile)` at the end
to decide between `/app/matches` and `/app/profile?incomplete=true`.

**What Happens:**
- Landing page shows auth modals as overlays (not separate page navigation)
- Supabase authentication (email/password)
- Session created, JWT issued
- Post-auth redirect to `/app` (or returnUrl if specified)
- `/app` entry uses `getAppEntryRoute(profile)` in `frontend/lib/profileJourney.ts::getAppEntryRoute`:
  - No profile data at all → `/app/onboarding` (Journey A start)
  - Profile has data AND gate fields present → `/app/matches` (Journey B)
  - Profile has data AND gate fields missing → `/app/profile?incomplete=true` (Journey C)
- If anonymous user signs up mid-session → session migrated to authenticated

---

## Stage 2: Profile

**Location:** `/app/profile` (ProfileModal, embedInPage=true)

**Tabs (verified in `frontend/components/profile/ProfileModal.tsx::TABS`):**
1. **Goal** — target role, target industry, target company type, target location, min salary, target salary, availability, remote preference, visa, working language (10 data fields)
2. **Preferences** — career priority (growth/stability/balanced segmented control), deal breakers (tags), professional summary
3. **Resume** — CV upload + parsed fields (name, email, education, work experience, skills, quantified achievements)
4. **Your Persona** — AI-generated persona summary (`persona_summary_json`)
5. **Private notes** — personal context, constraints never shared with employers

**Voicebot (Akira) entry points:**
- **Journey A — mandatory**: triggered from `/app/onboarding` after CV upload; collects `target_role` + preferences to fill in anything CV parse missed. User cannot skip.
- **Returning users — optional**: the "Talk to Akira" launch point inside ProfileModal is an opt-in way to re-run voice extraction.

**20 Fields (verified in `ProfileModal.tsx::ALL_PROFILE_FIELDS`):**

| Category | Fields |
|----------|--------|
| Goal | current_role, target_role, target_industry, target_company_type, target_location, min_salary_fulltime, target_salary, availability_to_start, remote_preference, visa_sponsorship_required, working_language_pref |
| Preferences | career_priority (growth/stability/balanced), deal_breakers (tags), professional_summary |
| Resume | resume_full_name, resume_email, resume_education, resume_work_experience, resume_skills, quantified_achievements |
| Your Persona | AI summary stored in `persona_summary_json` (one-click regenerate) |
| Private notes | Personal context for job change, constraints — never shared with employers |

---

## Stage 3: Persona

**What Happens:**
- System analyzes profile inputs
- AI generates user persona for personalized recommendations
- Stored in `user_profiles.persona_summary_json` (JSONB, verified live 2026-04-01)

**Used For:**
- Match scoring
- Response personalization
- Career intelligence insights

---

## Stage 4: Matches

**Location:** `/app/matches` (DiscoverModal, embedInPage=true)

**How It Works:**
```
Profile criteria → DB query → 8-component composite score → Top 8-10 matches
```

**Screen:**
```
┌──────────────────────────────────────────────────────────┐
│  YOUR TOP MATCHES                                         │
│                                                           │
│  ┌─────────────────┐  ┌─────────────────┐                │
│  │  OpportunityCard │  │  OpportunityCard │               │
│  │  Company Name    │  │  Company Name    │               │
│  │  [Tier A Badge]  │  │  [Tier B Badge]  │               │
│  │  "Why you match" │  │  "Why you match" │               │
│  │  Industry, Loc   │  │  Industry, Loc   │               │
│  │  [Save] [Jobs▼]  │  │  [Save] [Jobs▼]  │               │
│  └─────────────────┘  └─────────────────┘                │
│                                                           │
│  Shows top 8 companies from /api/companies/browse         │
│  Requires authentication + profile data                   │
│  Anonymous users see empty state + signup CTA              │
└──────────────────────────────────────────────────────────┘
```

**Apply-Now Composite Score (8 components, 0-100):**

Source: `backend/services/tiering/apply_now_composite_scoring.py:27-34`.
NULL inputs default to 0.5 (neutral). If 3+ components have no usable signal, score is forced to 0.

| Component | Weight | What it measures |
|-----------|--------|------------------|
| Role match | 25% | Target role ↔ job title overlap via ontology |
| Market fit | 20% | Opportunity label (sweet_spot / high_leverage / competitive / …) |
| Location match | 10% | Target location ↔ job location |
| Freshness | 10% | Job posting recency |
| Company fit | 10% | Company size/stage ↔ user preference |
| Logistics | 10% | Visa sponsorship, remote, work auth compatibility |
| Industry depth | 10% | Target industry depth match |
| Category | 5% | PL category ↔ user's profession mapping |

---

## Stage 5: Explore Chat

**Location:** Main chat interface

**Capabilities:**
- Natural language: *"Show me AI startups in Amsterdam"*
- Refinement: *"Which ones offer visa sponsorship?"*
- Context-aware: *"Only remote-friendly ones"*
- Company deep-dive: *"Tell me more about Stripe"*

**Routing Options (v3 Workflow):**
- `SEARCH` → New company search (execute_search node)
- `FILTER` → Refine current results (filter_context node)
- `CLARIFY` → Ask for missing info (clarify_user node)
- `RESPOND` → Answer questions directly (generate_response node)

**Multi-Factor Routing (decide_route):**
- Semantic analysis of query intent
- Action inference from conversation trajectory
- Reference resolution ("the first one", "that company")
- Confidence-based decision thresholds

---

## Stage 6: Save Companies

**Location:** Shortlist (`/app/pipeline`, accessible from sidebar)

**How to Save:**
- Click bookmark icon on company card in Matches or Chat
- Companies saved with search context and tier classification
- Anonymous users get SignupNudgeModal → auto-save after auth

---

## Stage 7: Shortlist (3-Column Layout)

**Location:** `/app/pipeline` (SavedCompaniesKanban, embedInPage=true)

```
┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐
│ ♡ Prospects         [7] │  │ 🤝 Connect              │  │ ✉ Engage             ✕ │
├─────────────────────────┤  ├─────────────────────────┤  ├─────────────────────────┤
│                         │  │                         │  │                         │
│ ┌─────────────────────┐ │  │ For Role:               │  │ To: Liam Ellis at Cleo  │
│ │ C  Cleo    [Accepted]│ │  │ ML Eng Manager @ Cleo   │  │                         │
│ │    Financial Services│ │  │                         │  │ Subject:                │
│ │    London, England   │ │  │ ─────────────────────── │  │ Inquiry: ML Eng Mgr...  │
│ │    • 1 role match    │ │  │                         │  │                         │
│ │                      │ │  │ 👥 Suggested Contacts   │  │ Message:                │
│ │ Description          │ │  │    (fresh) [↻]          │  │ ┌─────────────────────┐ │
│ │ Cleo is an AI-driven │ │  │                         │  │ │ Hi Liam,            │ │
│ │ platform designed... │ │  │ ┌─────────────────────┐ │  │ │                     │ │
│ │                      │ │  │ │ LE  Liam Ellis      │ │  │ │ I saw Cleo's ML     │ │
│ │ • Contacted 1/27     │ │  │ │     Director        │ │  │ │ Eng Manager opening.│ │
│ │ • Saved 1/22         │ │  │ │     Data Strategy   │ │  │ │ My experience is... │ │
│ │                      │ │  │ │     [Hiring Manager]│ │  │ │                     │ │
│ │ 🏢 1 matching job  ▼ │ │  │ │                     │ │  │ └─────────────────────┘ │
│ │ ┌─────────────────┐  │ │  │ │ "Likely hiring for  │ │  │                         │
│ │ │ ML Eng Manager  │  │ │  │ │  ML Eng Mgr role"   │ │  │ Why this works:         │
│ │ │ London, UK      │  │ │  │ │                     │ │  │ • Role match: ML Eng    │
│ │ │ Posted 80d ago  │  │ │  │ │  [📧] [🔗] [📋]     │ │  │ • Hiring manager        │
│ │ │                 │  │ │  │ └─────────────────────┘ │  │ • Strong match w/ Cleo  │
│ │ │ [Connect First] │  │ │  │                         │  │                         │
│ │ │ [Apply & Track] │  │ │  │                         │  │ [More direct][More warm]│
│ │ └─────────────────┘  │ │  │                         │  │ [↻ Regenerate]          │
│ └─────────────────────┘ │  │                         │  │                         │
│                         │  │                         │  │ [Copy]    [Open LinkedIn]│
└─────────────────────────┘  └─────────────────────────┘  └─────────────────────────┘
```

### Column 1: Prospects

**Company Card Contents:**
- Company name + logo initial
- Status dropdown (Interested → Contacted → Applied → Interviewing → Offer → Accepted/Rejected/Withdrawn)
- Industry, location
- Tier badge (role match / skills match / no match)
- Description (expandable)
- Timestamps: Contacted date, Saved date
- Website link
- Matching jobs (inline, expandable)

**Inline Job Card (for Tier A/B):**
- Job title
- Location
- Posted date
- [Connect First] button → Opens Column 2
- [Apply & Track] button → Opens external job URL + logs intent

**Tier B/C (No matching jobs):**
- Shows: [Connect Anyway] [Save for Job Alerts]

### Column 2: Connect

**Triggered By:** Click [Connect First] or [Connect Anyway]

**Contents:**
- Header: "For Role: {Job Title} @ {Company}"
- Suggested Contacts section (with refresh)
- Contact cards showing:
  - Avatar (initials)
  - Name, Title, Department
  - Contact type badge (Hiring Manager, Internal Recruiter, Peer, etc.)
  - Relevance reason ("Likely hiring for X role")
  - Action buttons: [📧 Email] [🔗 LinkedIn] [📋 Copy]

### Column 3: Email Draft

**Triggered By:** Click [📧] on a contact card

**Contents:**
- Header: "Email Draft" with close button
- To: {Contact Name} at {Company}
- Subject field (with character count)
- Message body (AI-generated, with word count)
- "Why this works:" section with match reasoning tags
- Tone adjustment: [More direct] [More warm] [Regenerate]
- Actions: [Copy] [Open LinkedIn]

---

## Company Tiering System

**Tier Classification (company_tiering_service.py):**

| Tier | Badge | Description | Jobs Shown | Contact Strategy |
|------|-------|-------------|------------|------------------|
| **A** | "X role match" | Company in DB, has jobs matching user's target role | Yes (matching jobs) | 2x Recruiter + 1x Hiring Manager |
| **B** | "skills match" | Company in DB, jobs match skills but not role | Yes (related jobs) | 1x Recruiter + 1x Peer |
| **C** | "no match" | LLM-suggested or no matching jobs | No | Founder/Dept Head + External Recruiter |

**Tier A/B Actions:**
```
[View Jobs] → Expand inline job cards
  └─ Per job: [Connect First] [Apply & Track]
```

**Tier C Actions:**
```
[Connect Anyway] → Open Connect & Engage for speculative networking
[Save for Job Alerts] → Subscribe to alerts (placeholder)
```

---

## Status Tracking

**Status Dropdown (per company):**

```
┌───────────┐   ┌───────────┐   ┌───────────┐   ┌──────────────┐   ┌───────────┐
│ Interested│──▶│ Contacted │──▶│  Applied  │──▶│ Interviewing │──▶│   Offer   │
│  (gray)   │   │ (violet)  │   │  (blue)   │   │   (amber)    │   │  (green)  │
└───────────┘   └───────────┘   └───────────┘   └──────────────┘   └─────┬─────┘
                                                                         │
                                                        ┌────────────────┼────────┐
                                                        ▼                ▼        ▼
                                                  ┌──────────┐   ┌──────────┐ ┌──────────┐
                                                  │ Rejected │   │ Accepted │ │Withdrawn │
                                                  │  (red)   │   │ (emerald)│ │  (gray)  │
                                                  └──────────┘   └──────────┘ └──────────┘
```

**Each status change:**
- Updates `status_updated_at` timestamp
- Logs activity to `activities` table (verified live — there is no `tracking_activities` table)
- Persists to database via PATCH `/apiv1/api/companies/saved/{id}/status`

---

## Contact Discovery Flow

**Triggered By:** User clicks [Connect First] or [Connect Anyway]

```
Company domain → Cache lookup → Contact Discovery → Enrich → Display
                      │                │
                 HIT  │                │ MISS
                      ▼                │
                 Return cached         ▼
                                 ┌─────┴──────────┐
                                 ▼                ▼
                            Apollo API       Prospeo API
                            (primary)         (fallback)
                                 │                │
                                 └────────┬───────┘
                                          ▼
                                   LinkedIn fallback
                                   (if both empty)
```

Cache-first: `company_contacts` table is checked before any external API call.
Provider waterfall lives in `backend/services/contacts/contact_service.py`.

**Contact Inference by Tier:**

| Tier | Company Stage | Contacts Fetched |
|------|--------------|------------------|
| A | Any | 2x Internal Recruiter + 1x Hiring Manager |
| B | Any | 1x Internal Recruiter + 1x Peer |
| C | Startup (<200 emp) | 1x Founder/C-Suite + 1x External Recruiter |
| C | Established (200+) | 1x Dept Head + 1x External Recruiter |

**Contact Card Output:**

| Field | Example |
|-------|---------|
| Name | Liam Ellis |
| Title | Director |
| Department | Data Strategy / AI/ML |
| Type Badge | Hiring Manager |
| Relevance | "Likely hiring for ML Eng Manager role" |
| Actions | [📧 Email] [🔗 LinkedIn] [📋 Copy] |

---

## Email Draft Generation

**Triggered By:** Click [📧] on a contact card

**AI Generation Uses:**
- User profile (skills, experience, goals)
- Company context (industry, description)
- Job context (title, requirements)
- Contact context (role, department)

**Email Draft Contains:**
- Personalized subject line
- Tailored message body
- "Why this works" reasoning tags
- Tone adjustment options

---

## Complete User Journey

```
┌─────────────────────────────────────────────────────────────────────┐
│  1. ONBOARD        Sign up / Login                                  │
│         │                                                           │
│         ▼                                                           │
│  2. PROFILE        Fill 20-field profile                            │
│         │                                                           │
│         ▼                                                           │
│  3. PERSONA        AI generates user persona                        │
│         │                                                           │
│         ▼                                                           │
│  4. MATCHES        Browse 8-10 best-fit companies                   │
│         │                                                           │
│         ▼                                                           │
│  5. EXPLORE        Chat for more ideas, refine by context           │
│         │          "Show me fintech in Berlin with visa support"    │
│         ▼                                                           │
│  6. SAVE           Bookmark companies to Saved                      │
│         │                                                           │
│         ▼                                                           │
│  7. SAVED COMPANIES (3-Column Layout)                               │
│         │                                                           │
│         ├─────────────────┬─────────────────┬───────────────────────│
│         ▼                 ▼                 ▼                       │
│      TIER A            TIER B            TIER C                     │
│      Role-match        Skills-match      No match / LLM             │
│         │                 │                 │                       │
│         ▼                 ▼                 ▼                       │
│   [Connect First]   [Connect First]   [Connect Anyway]              │
│   [Apply & Track]   [Apply & Track]   [Save for Alerts]             │
│         │                 │                 │                       │
│         └─────────────────┴─────────────────┘                       │
│                           │                                         │
│                           ▼                                         │
│  8. CONNECT & ENGAGE  (Column 2)                                    │
│         │             Suggested contacts by tier                    │
│         │             [📧] [🔗] [📋] per contact                    │
│         ▼                                                           │
│  9. EMAIL DRAFT       (Column 3)                                    │
│                       AI-generated personalized email               │
│                       [Copy] [Open LinkedIn]                        │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Tracking View (3 Tabs)

**Location:** `/app/tracking` (TrackingModal, embedInPage=true)

```
┌─────────────────────────────────────────────────────────────────────┐
│  [Overview]    [Activities]    [Reminders]                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  OVERVIEW TAB                                                       │
│  ├── Total saved companies                                          │
│  ├── Companies by status breakdown                                  │
│  ├── Activities this week                                           │
│  ├── Emails sent, applications submitted                            │
│  └── Pending and overdue reminders                                  │
│                                                                     │
│  ACTIVITIES TAB                                                     │
│  └── ActivityTimeline                                               │
│       ├── Recent interactions: saves, contacts, applications        │
│       ├── Filterable by type                                        │
│       └── Company/contact context per activity                      │
│                                                                     │
│  REMINDERS TAB                                                      │
│  └── ReminderWidget                                                 │
│       ├── Upcoming reminders with due dates                         │
│       ├── Overdue reminders highlighted                             │
│       └── Actions: [Complete] [Snooze] [Delete]                     │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Voice Onboarding (Akira)

**Location:**
- **Journey A (mandatory)**: launched automatically from `/app/onboarding` after CV upload
- **Returning users (optional)**: "Talk to Akira" button inside ProfileModal

```
User clicks "Talk to Akira"  (or lands from /app/onboarding)
     │
     ▼
POST /apiv1/livekit/token  →  LiveKit room created (unique per session)
     │
     ▼
Voice conversation (AkiraOnboarding + AudioVisualizer)
     │
     ├── Akira asks about career goals, skills, preferences
     ├── User responds via microphone
     └── Voice agent extracts profile fields
          │
          ▼
Profile fields saved to Supabase (user_profiles)
     │
     ▼
getPostVoiceRoute(profile):
     ├── target_role + resume_skills present → /app/matches
     └── either missing                       → /app/profile?incomplete=true
```

**Requirements:** LiveKit + OpenAI credentials configured

---

## Component Architecture

```
AppLayout (/app/layout.tsx)
├── AppShellContext.Provider        # Shared state: sessionId, profile
├── Sidebar.tsx                     # Fixed 80px icon sidebar (5 nav + avatar)
│   └── Account dropdown           # Settings, Admin, Logout, GDPR
├── Mobile Header (< 768px)        # Menu toggle + sidebar overlay
│
└── Route-Based Pages:
    ├── ChatInterface.tsx           # /app/chat
    ├── DiscoverModal.tsx           # /app/matches (embedInPage)
    ├── SavedCompaniesKanban.tsx    # /app/pipeline (embedInPage)
    │   ├── KanbanCompanyList.tsx   #   Left panel - My Companies
    │   │   └── OpportunityCard.tsx #     Company card
    │   │       ├── TierBadge.tsx   #       A/B/C tier indicator
    │   │       ├── StatusDropdown  #       Status tracking dropdown
    │   │       └── InlineJobCard   #       Jobs within company card
    │   └── KanbanNetworkingPanel   #   Right panel - Connect & Engage
    │       ├── SuggestedContacts   #     Contact list
    │       │   └── ContactCard     #       Individual contact
    │       └── EmailDraftPanel     #     AI email draft
    ├── TrackingModal.tsx           # /app/tracking (embedInPage, 3 tabs)
    └── ProfileModal.tsx            # /app/profile (embedInPage)
        └── AkiraOnboarding.tsx     #   Voice onboarding (optional)

Landing Page:
├── LandingLayout.tsx               # Header + footer + auth modal logic
│   ├── LoginModal.tsx              # Overlay on ?auth=login
│   └── SignupModal.tsx             # Overlay on ?auth=signup
└── LandingPage.tsx                 # Hero + CTA
```

---

## Backend Endpoints

> **Global prefix:** every route below except `/health` is mounted under `/apiv1`
> via `api_v1_router = APIRouter(prefix="/apiv1")` in `backend/main.py:227`.
> Full paths therefore start with `/apiv1/...`. `/health` is the one exception
> and lives at the root for Kubernetes liveness probes.

| Endpoint (after `/apiv1`) | Method | Purpose |
|---------------------------|--------|---------|
| `/api/companies/saved` | GET | Fetch all saved companies |
| `/api/companies/saved/remove` | DELETE | Remove company from saved |
| `/api/companies/saved/{id}/status` | PATCH | Update company status |
| `/api/companies/browse` | GET | Profile-driven company matches |
| `/api/companies/{company_name}/jobs` | POST | Fetch jobs for company (name string, resolved to ID internally) |
| `/api/companies/{company_id}/contacts` | GET | Fetch contacts (UUID, with tier) |
| `/api/companies/by-name/{company_name}/contacts` | GET | Fallback for LLM-suggested (non-DB) companies |
| `/api/jobs/track-intent` | POST | Log apply/connect intent |
| `/api/jobs/connect-engage` | POST | Get networking guidance |
| `/api/engage/email-draft` | POST | Generate AI email draft |
| `/api/tracking/activities` | GET/POST | Activity timeline |
| `/api/tracking/reminders` | GET/POST | Reminder management |
| `/api/tracking/summary` | GET | Tracking dashboard summary |
| `/livekit/token` | POST | LiveKit voice room token |
| `/user/profile-completeness` | GET | Gate-field + completion % check |
| `/user/upload-resume` | POST | CV upload + Gemini parse → user_profiles |
| `/chat` | POST | LangGraph workflow v3 (returns JSON; SSE via GET `/chat/progress/{session_id}`) |
| `/ready` | GET | Readiness probe |
| `/health` (root, NOT under `/apiv1`) | GET | Liveness probe |

---

## Key Routing Rules

| Scenario | Destination | Journey |
|----------|-------------|---------|
| Click "Explore" on landing | `/app/chat` — Chat active | — |
| Click "Personalize" (not authed) | `?auth=signup` modal on landing | — |
| Sign up → email confirmed | `/app/onboarding` → CV (mandatory) → Voicebot (Path B) → `/app/matches` | **A** |
| Log in, `target_role` + `resume_skills` present | `/app/matches` directly | **B** |
| Log in, `target_role` or `resume_skills` missing | `/app/profile?incomplete=true` with RED fields → matches after fix | **C** |
| User with complete profile hits `/app` root | `/app/matches` (via `getAppEntryRoute` gate check) | — |
| User with no profile data hits `/app` root | `/app/onboarding` → CV + voice | **A** |
| Anonymous user tries to save company | `SignupNudgeModal` → signup → auto-save | — |
| Authenticated user hits `/app/matches` with missing gate fields | Redirect to `/app/profile?incomplete=true` | C fallback |

### Gate Fields — `target_role` + `resume_skills`

These two fields are the hard gate for Matches. Anything else missing is soft — Matches still renders, the user is simply nudged to add it via ProfileModal.

| Field | Tab | Source | Populated By |
|-------|-----|--------|--------------|
| `target_role` | Goal | Voicebot, ProfileModal manual entry | Voicebot Path B, Form |
| `resume_skills` | Resume | CV parse, ProfileModal skill picker | Gemini resume parser |

If either is empty after onboarding, Journey C kicks in on the next login.

---

## Data Flow

```
┌───────────────────────────────────────────────────────────────────┐
│                     DATA FLOW OVERVIEW                             │
│                                                                    │
│  NEW USER SIGNUP (Journey A)                                       │
│  ════════════════════════════                                      │
│                                                                    │
│  Landing → Personalize → Signup → Email confirm                    │
│       │                                                            │
│       ▼                                                            │
│  CV Upload (mandatory)                                             │
│       │  Gemini parse → user_profiles                              │
│       │    ├── resume_skills                                       │
│       │    ├── resume_work_experience                              │
│       │    ├── resume_education                                    │
│       │    └── raw_cv_text                                         │
│       ▼                                                            │
│  Voicebot Akira Path B (CV_PREFILL)                                │
│       │                                                            │
│       ├── user_profiles (Supabase) updates:                        │
│       │     target_role, salary, availability, visa,               │
│       │     target_location, preferences                           │
│       │                                                            │
│       └── user_assessments (Supabase)                              │
│             8 capability scores (background_assessment agent)      │
│       │                                                            │
│       ▼                                                            │
│  /app/matches   (no profile screen — data already collected)       │
│       │                                                            │
│       ├── Reads user_profiles                                      │
│       ├── Reads user_assessments                                   │
│       └── Queries companies + jobs via /api/companies/browse       │
│           (ranked by fit via CoreSearchService tiering)            │
│                                                                    │
│  CHAT SEARCH FLOW                                                  │
│  ════════════════                                                  │
│                                                                    │
│  User Message → POST /apiv1/chat                                   │
│       │                                                            │
│       ▼                                                            │
│  LangGraph Workflow                                                │
│       │                                                            │
│       ├── Extract intent + entities (Gemini)                      │
│       ├── Normalize via ontology (9,200+ lookups)                 │
│       ├── Route: search / filter / clarify / respond              │
│       ├── Search companies + jobs (Supabase)                      │
│       ├── Tier results (A/B/C)                                    │
│       ├── Enrich with match reasons + positioning advice          │
│       └── Generate response + panel_data                          │
│                   │                                                │
│                   ▼                                                │
│              SSE Stream → Frontend                                 │
│              (progress + final response)                           │
│                                                                    │
│  CRM PIPELINE FLOW                                                 │
│  ═════════════════                                                 │
│                                                                    │
│  Save Company → saved_companies table                             │
│       │                                                            │
│       ├── Update status (interested → applied → ...)              │
│       ├── Find contacts (Apollo/Prospeo)                          │
│       ├── Draft outreach email (AI-generated)                     │
│       ├── Send email (Resend)                                     │
│       └── Track activities + set reminders                        │
│                                                                    │
└───────────────────────────────────────────────────────────────────┘
```

---

## Session & State Persistence

| Data | Storage | Persistence |
|------|---------|-------------|
| Auth session | Supabase Auth (JWT) | Across sessions |
| Chat messages | sessionStorage | Current browser tab |
| Session ID | localStorage | Across tabs |
| Profile | Supabase DB | Permanent |
| Saved companies | Supabase DB | Permanent |
| User settings | localStorage | Per browser |
| Conversation state | LangGraph checkpoint (Postgres/SQLite/Memory) | Backend-managed |

---

## Error States & Edge Cases

| Scenario | Behavior |
|----------|----------|
| No profile data + /app/matches | Empty state with "Complete your profile" CTA |
| Anonymous user + save company | SignupNudgeModal with company context |
| Chat SSE disconnects | Retry with timeout, show error toast |
| Voice call fails to connect | Error toast, 15s timeout, manual retry |
| Backend unreachable | Error boundary page with retry action |
| 404 route | Custom not-found page |
| JS error | Sentry capture + error boundary fallback UI |

---

*For technical implementation details, see `ARCHITECTURE.md`*
*For project overview, see `README.md`*
