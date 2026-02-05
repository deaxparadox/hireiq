# Career Advisor Bot - User Flow

> **Version:** 6.0 | **Last Updated:** February 5, 2026

---

## UI Organization (4 Sidebar Sections)

```
┌──────────────────────────────────────────────────────────────────────┐
│  SIDEBAR                           MAIN CONTENT AREA                 │
│  ────────                          ──────────────────                │
│                                                                      │
│  ┌──────────┐                                                        │
│  │ MATCHES  │ ──→ Browse best-fit companies (6-factor scoring)      │
│  └──────────┘     └─ DiscoverModal.tsx                               │
│                                                                      │
│  ┌──────────┐                                                        │
│  │ EXPLORE  │ ──→ Chat interface (multi-turn search)                │
│  └──────────┘     ├─ ChatInterface.tsx (left panel)                  │
│                   └─ CompaniesPanel.tsx (right panel - results)      │
│                                                                      │
│  ┌──────────┐                                                        │
│  │  SAVED   │ ──→ 3-column layout (My Companies + Connect + Email)  │
│  └──────────┘     ├─ KanbanCompanyList.tsx (column 1 - companies)    │
│                   ├─ KanbanNetworkingPanel.tsx (column 2 - contacts) │
│                   └─ EmailDraftPanel.tsx (column 3 - email draft)    │
│                                                                      │
│  ┌──────────┐                                                        │
│  │ PROFILE  │ ──→ Profile modal (27 fields)                         │
│  └──────────┘     └─ ProfileModal.tsx                                │
│                                                                      │
│  ─────────────                                                       │
│  User Avatar ──→ Settings, Help, Language, Logout                   │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

**Feature Nesting:**

| Sidebar Section | Contains |
|-----------------|----------|
| **Matches** | Browse companies, 6-factor scoring, save to Saved |
| **Explore** | Chat search, multi-turn refinement, company results panel |
| **Saved** | My Companies (with inline jobs) → Connect & Engage → Email Draft |
| **Profile** | 27-field profile, persona generation |

---

## Flow Overview

```
ONBOARD → PROFILE → PERSONA → MATCHES → EXPLORE CHAT
                                              │
                                              ▼
                                       SAVE COMPANIES
                                              │
                                              ▼
                                  ┌───────────────────────┐
                                  │  SAVED (3 Columns)    │
                                  ├───────────────────────┤
                                  │ 1. MY COMPANIES       │
                                  │    (inline jobs)      │
                                  │         │             │
                                  │    [Connect First]    │
                                  │         ▼             │
                                  │ 2. CONNECT & ENGAGE   │
                                  │    (contacts)         │
                                  │         │             │
                                  │    [📧 Draft Email]   │
                                  │         ▼             │
                                  │ 3. EMAIL DRAFT        │
                                  │    (AI-generated)     │
                                  └───────────────────────┘
```

---

## Stage 1: Onboard

**Entry Points:**
- New user: `/auth/signup`
- Returning user: `/auth/login`
- Anonymous session (limited features)

**What Happens:**
- Supabase authentication
- Session created
- If anonymous user signs up mid-session → session migrated to authenticated

---

## Stage 2: Profile

**Location:** Profile Modal

**27 Fields Across Categories:**

| Category | Fields |
|----------|--------|
| Identity | Name, email, current role, experience level |
| Preferences | Target industry, preferred locations, company size, work type |
| Skills | Technical skills, soft skills, languages |
| Requirements | Visa sponsorship, salary expectations, remote preference |
| Career Goals | Target role, career level, timeline |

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

**Location:** Browse/Discover panel

**How It Works:**
```
Profile criteria → DB query → 6-factor scoring → Top 8-10 matches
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

**Location:** Saved Companies (accessible from sidebar)

**How to Save:**
- Click bookmark icon on company card in Matches or Explore
- Companies saved with search context and tier classification

---

## Stage 7: Saved Companies (3-Column Layout)

**Location:** Full-screen modal when clicking "Saved" in sidebar

```
┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐
│ ♡ My Companies      [7] │  │ 🤝 Connect & Engage     │  │ ✉ Email Draft        ✕ │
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

### Column 1: My Companies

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

### Column 2: Connect & Engage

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

## Component Architecture

```
SavedCompaniesKanban.tsx (Parent Container)
├── KanbanCompanyList.tsx          # Column 1 - My Companies
│   └── OpportunityCard.tsx        # Individual company card
│       ├── TierBadge.tsx          # A/B/C tier indicator
│       ├── StatusDropdown.tsx     # Status tracking dropdown
│       └── InlineJobCard.tsx      # Jobs within company card
│
├── KanbanNetworkingPanel.tsx      # Column 2 - Connect & Engage
│   └── SuggestedContacts.tsx      # Contact list wrapper
│       └── ContactCard.tsx        # Individual contact card
│
└── EmailDraftPanel.tsx            # Column 3 - Email Draft
```

---

## Backend Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/companies/saved` | GET | Fetch all saved companies |
| `/api/companies/saved/remove` | DELETE | Remove company from saved |
| `/api/companies/saved/{id}/status` | PATCH | Update company status |
| `/api/companies/{name}/jobs` | POST | Fetch jobs for company |
| `/api/companies/{name}/contacts` | GET | Fetch contacts (with tier) |
| `/api/jobs/track-intent` | POST | Log apply/connect intent |
| `/api/jobs/connect-engage` | POST | Get networking guidance |
| `/api/engage/draft-email` | POST | Generate AI email draft |
| `/api/tracking/activities` | POST | Log status changes |

---

*For technical implementation details, see `ARCHITECTURE.md`*
*For directory structure, see `Directory_structure.md`*
*For project overview, see `README.md`*
