# Career Advisor Bot - User Flow

> **Version:** 5.1 | **Last Updated:** January 24, 2026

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
│  │  SAVED   │ ──→ Kanban board + Jobs + Networking                  │
│  └──────────┘     ├─ SavedCompaniesKanban.tsx (company tracking)     │
│                   ├─ KanbanJobsPanel.tsx (view jobs, shortlist)      │
│                   └─ KanbanNetworkingPanel.tsx (connect & engage)    │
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
| **Matches** | Browse companies, 6-factor scoring, save to Kanban |
| **Explore** | Chat search, multi-turn refinement, company results panel |
| **Saved** | Kanban board → View Jobs → Shortlist → Connect & Engage |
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
                                    VIEW JOBS (3 Tiers)
                                              │
                                              ▼
                                      SHORTLIST JOBS
                                              │
                                              ▼
                                     CONNECT & ENGAGE
                              (People, Recruiters, Events)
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

**Location:** Kanban board (Saved Companies view)

**Status Flow:**
```
Interested → Applied → Interviewing → Offer
                                    → Rejected
```

**Features:**
- Drag-and-drop status
- Notes per company
- Application tracking

---

## Stage 7: View Jobs (Three Tiers)

**Triggered By:** Click "View Jobs" on company card

**Tier System (company_tiering_service.py):**

| Tier | Description | Jobs? | Source |
|------|-------------|-------|--------|
| **A (Verified)** | Company in DB with `company_id`, active jobs in `jobs` table | Yes | Database |
| **B (Known)** | Company in DB, no active jobs but profile exists | Maybe | Database |
| **C (Discovered)** | LLM-found company, not in database | No | Gemini Search |

**Job Matching (job_matching_service.py):**
- Tier A companies: Full job matching with constraint-based filtering
- 60-day freshness window for job postings
- Profile-based scoring (skills, experience, location preferences)
- Data-aware filtering respects user constraints (visa, remote, salary)

---

## Stage 8: Shortlist Jobs

**Location:** Jobs panel in Kanban

**Flow:**
```
View Jobs → Add to Shortlist → Track Status → Apply
```

---

## Stage 9: Connect & Engage

**Location:** Networking panel (per company/job)

**Triggered By:** Move company to "Connect & Engage" column

**Flow:**
```
Company website → Extract domain → Contact Discovery → Enrich → Email Draft
                                         │
                    ┌────────────────────┼────────────────────┐
                    ▼                    ▼                    ▼
               Prospeo API         Apollo API           (empty)
               (primary)           (fallback)
```

**Contact Discovery (Waterfall):**

| Step | What Happens |
|------|--------------|
| 1. Domain extraction | `stripe.com/careers` → `stripe.com` |
| 2. Prospeo lookup | Search by domain, return contacts |
| 3. Apollo fallback | If Prospeo empty, try Apollo |
| 4. Job signal extraction | Scan job descriptions for targeting |
| 5. Contact enrichment | Add email, LinkedIn, title, seniority |
| 6. Email draft | LLM generates personalized outreach |

**Output Per Contact:**

| Field | Example |
|-------|---------|
| Name | Jane Smith |
| Title | Engineering Manager |
| Email | jane@stripe.com |
| LinkedIn | linkedin.com/in/janesmith |
| Relevance | High (hiring for user's target role) |
| Draft email | Personalized based on user profile + job signals |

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
│  6. SAVE           Add companies to Kanban (Interested column)      │
│         │                                                           │
│         ├─────────────────┬─────────────────┬───────────────────────│
│         ▼                 ▼                 ▼                       │
│      TIER A            TIER B            TIER C                     │
│      Role-match        Skills-match      No match / LLM             │
│         │                 │                 │                       │
│         ▼                 ▼                 │                       │
│  7. VIEW JOBS        VIEW JOBS             │ (no jobs to view)     │
│      Matching jobs    Related jobs         │                       │
│         │                 │                 │                       │
│         ▼                 ▼                 │                       │
│  8. SHORTLIST        SHORTLIST             │                       │
│         │                 │                 │                       │
│         └─────────────────┴─────────────────┘                       │
│                           │                                         │
│                           ▼                                         │
│  9. CONNECT          Discover contacts (Prospeo → Apollo)           │
│                      Generate personalized email drafts             │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

*For technical implementation details, see `ARCHITECTURE.md`*
*For directory structure, see `Directory_structure.md`*
*For project overview, see `README.md`*
