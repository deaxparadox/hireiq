# Career Advisor Bot - User Flow

> **Version:** 7.0 | **Last Updated:** March 11, 2026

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
│  │ 👤 Profile──→ /app/profile     Profile editor (27 fields)             │
│  └──────────┘     └─ ProfileModal (embedInPage=true)                     │
│                      + completion % badge                                │
│                                                                          │
│  ─────────────                                                           │
│  User Avatar ──→ Account dropdown                                        │
│                  ├── Settings, Language, Tasks                            │
│                  ├── Admin (if admin role)                                │
│                  ├── Help, Upgrade plan                                   │
│                  └── Logout / Delete Data (GDPR)                         │
│                                                                          │
│  MOBILE (< 768px):  Sidebar = overlay with toggle in top header          │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

**Feature Nesting:**

| Sidebar Section | Route | Contains |
|-----------------|-------|----------|
| **Matches** | `/app/matches` | Browse companies, 6-factor scoring, save to Shortlist |
| **Explore** | `/app/chat` | Chat search, multi-turn refinement, company results |
| **Shortlist** | `/app/pipeline` | Prospects · Connect · Engage (3-column kanban) |
| **Tracking** | `/app/tracking` | Overview dashboard, activity timeline, reminder management |
| **Profile** | `/app/profile` | 27-field profile, persona, portfolio, voice onboarding (Akira) |

---

## Flow Overview

```
┌───────────────────────────────────────────────────────────────────────┐
│                                                                       │
│  LANDING PAGE (/)                                                     │
│  ├── "Never apply to a random job again"                              │
│  ├── [Explore] → /app  │  [Personalise] → /app?view=profile         │
│  └── Auth modals (overlay on landing):                               │
│       ├── ?auth=login → LoginModal                                    │
│       └── ?auth=signup → SignupModal                                  │
│                    │                                                  │
│                    ▼                                                  │
│  /app (App Shell Entry)                                               │
│  ├── Profile complete? → /app/chat                                   │
│  └── Profile incomplete? → /app/profile                              │
│                    │                                                  │
│       ┌────────────┴────────────────────────┐                        │
│       ▼                                     ▼                        │
│  PROFILE (/app/profile)              VOICE ONBOARD (optional)        │
│  ├── 27-field manual input           └── Talk to Akira (LiveKit)     │
│  ├── 5 tabs (Goal · Priorities · Resume · Power Skills · Your Persona)│
│  └── Generates persona                                               │
│       │                                                               │
│       ▼                                                               │
│  MATCHES (/app/matches) ◄──► EXPLORE CHAT (/app/chat)               │
│       │                              │                                │
│       └──────────┬───────────────────┘                                │
│                  ▼                                                    │
│  SAVE COMPANIES → moves to Shortlist                                 │
│                  │                                                    │
│                  ▼                                                    │
│  SHORTLIST (/app/pipeline)                                            │
│  ├── PROSPECTS (column 1)                                             │
│  │   └── Inline jobs + status tracking                               │
│  │        [Connect First] ──────────┐                                │
│  │        [Apply & Track]           │                                │
│  │                                  ▼                                │
│  ├── CONNECT (column 2)                                               │
│  │   └── Suggested contacts                                          │
│  │                                  │                                │
│  │                                  ▼                                │
│  └── ENGAGE (column 3)                                                │
│       └── [📧 Email] → AI-generated email draft                      │
│                  │                                                    │
│                  ▼                                                    │
│  TRACKING (/app/tracking)                                             │
│  ├── Overview (summary stats)                                         │
│  ├── Activities (timeline)                                            │
│  └── Reminders (with snooze/complete)                                │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘
```

---

## Stage 1: Onboard

**Entry Points:**
- Landing page CTA → `/?auth=signup` (SignupModal overlaid on landing page)
- Returning user → `/?auth=login` (LoginModal overlaid on landing page)
- Direct link → `/auth/login` or `/auth/signup` (legacy standalone pages)
- SignupNudgeModal (triggered when anonymous user tries to save)

**What Happens:**
- Landing page shows auth modals as overlays (not separate page navigation)
- Supabase authentication (email/password)
- Session created, JWT issued
- Post-auth redirect to `/app` (or returnUrl if specified)
- `/app` entry: checks profile completion → routes to `/app/profile` or `/app/chat`
- If anonymous user signs up mid-session → session migrated to authenticated

---

## Stage 2: Profile

**Location:** `/app/profile` (ProfileModal, embedInPage=true)

**Two Paths:**
- **Manual**: 5-tab form (Goal, Priorities, Resume, Power Skills, Your Persona) + Portfolio
- **Voice** (optional): Talk to Akira (LiveKit voice agent) for conversational profile building

**27 Fields Across Categories:**

| Category | Fields |
|----------|--------|
| Essential | Target role, industry, location, company type, salary, availability, visa, language |
| Priorities | Purpose & Culture, D&I, Career Growth, Work-Life Balance, Tech Stack, Location (1-5 scale) |
| Resume | Name, email, education, work experience, skills, certifications |
| Power Skills | Communication style, teamwork/leadership, adaptability/creativity, personality type |

---

## Stage 3: Persona

**What Happens:**
- System analyzes profile inputs
- AI generates user persona for personalized recommendations
- Stored in `user_profiles.persona`

**Used For:**
- Match scoring
- Response personalization
- Career intelligence insights

---

## Stage 4: Matches

**Location:** `/app/matches` (DiscoverModal, embedInPage=true)

**How It Works:**
```
Profile criteria → DB query → 6-factor scoring → Top 8-10 matches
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

**6-Factor Scoring:**

| Factor | Weight |
|--------|--------|
| Industry match | 25% |
| Location match | 15% |
| Tech stack overlap | 15% |
| Review scores | 10% |
| Work environment | 10% |
| Company maturity | 5% |
| Base | 20% |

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
- Logs activity to `tracking_activities` table
- Persists to database via PATCH /api/companies/saved/{id}/status

---

## Contact Discovery Flow

**Triggered By:** User clicks [Connect First] or [Connect Anyway]

```
Company domain → Contact Discovery → Enrich → Display
                        │
       ┌────────────────┼────────────────┐
       ▼                ▼                ▼
  Prospeo API      Apollo API       LinkedIn
  (primary)        (fallback)       (fallback URL)
```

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
│  2. PROFILE        Fill 27-field profile                            │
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

**Location:** Available within Profile page (optional)

```
User clicks "Talk to Akira"
     │
     ▼
LiveKit room created (unique per session)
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
User redirected to /app/chat with populated profile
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

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/companies/saved` | GET | Fetch all saved companies |
| `/api/companies/saved/remove` | DELETE | Remove company from saved |
| `/api/companies/saved/{id}/status` | PATCH | Update company status |
| `/api/companies/browse` | GET | Profile-driven company matches |
| `/api/companies/{name}/jobs` | POST | Fetch jobs for company |
| `/api/companies/{name}/contacts` | GET | Fetch contacts (with tier) |
| `/api/jobs/track-intent` | POST | Log apply/connect intent |
| `/api/jobs/connect-engage` | POST | Get networking guidance |
| `/engage/email-draft` | POST | Generate AI email draft |
| `/api/tracking/activities` | GET/POST | Activity timeline |
| `/api/tracking/reminders` | GET/POST | Reminder management |
| `/api/tracking/summary` | GET | Tracking dashboard summary |
| `/api/livekit/token` | POST | LiveKit voice room token |
| `/health` | GET | Liveness probe |
| `/ready` | GET | Readiness probe |

---

## Key Routing Rules

| Scenario | Destination |
|----------|-------------|
| Click "Explore" on landing | `/app/chat` — Chat active |
| Click "Personalize" (not logged in) | `?auth=login` modal on landing |
| Click "Personalize" (logged in) | `/app/matches` — Matches active |
| New user completes signup | Voicebot (Akira) → `/app/matches` |
| Returning user logs in | `/app/matches` |
| User with incomplete profile hits `/app` | `/app/profile` (forced completion) |
| User with complete profile hits `/app` | `/app/chat` |
| Anonymous user tries to save company | SignupNudgeModal → signup → auto-save |

---

## Data Flow

```
┌───────────────────────────────────────────────────────────────────┐
│                     DATA FLOW OVERVIEW                             │
│                                                                    │
│  NEW USER SIGNUP                                                   │
│  ═══════════════                                                   │
│                                                                    │
│  Landing → Signup Modal → Voicebot (Akira)                        │
│                               │                                    │
│                               ├── user_profiles (Supabase)        │
│                               │   (name, target_role, skills,     │
│                               │    education, preferences)         │
│                               │                                    │
│                               └── user_assessments (Supabase)     │
│                                   (8 capability scores)            │
│                               │                                    │
│                               ▼                                    │
│                          Matches View                              │
│                               │                                    │
│                               ├── Reads user_profiles              │
│                               ├── Reads user_assessments           │
│                               └── Queries companies + jobs         │
│                                   (ranked by fit via tiering)      │
│                                                                    │
│  CHAT SEARCH FLOW                                                  │
│  ════════════════                                                  │
│                                                                    │
│  User Message → POST /chat                                        │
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
| Conversation state | SQLite checkpoint | Backend-managed |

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
