# Career Advisor Bot - User Flow

> **Last Updated:** December 25, 2024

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

**API:** `PUT /user/profile`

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

**API:** `GET /api/companies/browse`

---

## Stage 5: Explore Chat

**Location:** Main chat interface

**Capabilities:**
- Natural language: *"Show me AI startups in Amsterdam"*
- Refinement: *"Which ones offer visa sponsorship?"*
- Context-aware: *"Only remote-friendly ones"*
- Company deep-dive: *"Tell me more about Stripe"*

**Routing Options:**
- `SEARCH` → New company search
- `FILTER` → Refine current results
- `CLARIFY` → Ask for missing info
- `RESPOND` → Answer questions

**API:** `POST /chat`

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

**APIs:**
- `POST /api/companies/save`
- `GET /api/companies/saved`
- `PATCH /api/companies/saved/{id}/status`

---

## Stage 7: View Jobs (Three Tiers)

**Triggered By:** Click "View Jobs" on company card

**Tier System:**

| Tier | Description | Jobs? |
|------|-------------|-------|
| **A (Verified)** | Company in DB with `company_id`, has real jobs | Yes |
| **B (Known)** | Company in DB, jobs may exist | Maybe |
| **C (Discovered)** | LLM-found, not in DB | No |

**Job Query (Tier A/B only):**
```sql
SELECT * FROM jobs
WHERE company_id = X
  AND status = 'open'
  AND last_seen_at > now() - 60 days
```

**API:** `POST /api/companies/{name}/jobs`

---

## Stage 8: Shortlist Jobs

**Location:** Jobs panel in Kanban

**Flow:**
```
View Jobs → Add to Shortlist → Track Status → Apply
```

**APIs:**
- `POST /api/jobs/shortlist`
- `GET /api/jobs/shortlist`
- `DELETE /api/jobs/shortlist/{id}`

---

## Stage 9: Connect & Engage

**Location:** Networking panel (per company/job)

**Four Components:**

| Component | Description |
|-----------|-------------|
| **Target Connections** | Employees at the company (potential referrals) |
| **Recruiters** | External recruiters for company/industry |
| **Strategies** | Personalized outreach approaches |
| **Events** | Relevant networking events, meetups |

**API:** `POST /api/jobs/connect-engage`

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
│  6. SAVE           Add companies to Kanban board                    │
│         │          Track: Interested → Applied → Interviewing       │
│         ▼                                                           │
│  7. JOBS           View real jobs (Tier A/B companies)              │
│         │          60-day freshness window from DB                  │
│         ▼                                                           │
│  8. SHORTLIST      Add jobs to application tracker                  │
│         │                                                           │
│         ▼                                                           │
│  9. CONNECT        Find people, recruiters, events                  │
│                    Get personalized outreach strategies             │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Key Files

| Stage | Backend | Frontend |
|-------|---------|----------|
| Onboard | `main.py` (auth endpoints) | `app/auth/*` |
| Profile | `PUT /user/profile` | `ProfileModal.tsx` |
| Persona | `user_profiles.persona` | - |
| Matches | `GET /api/companies/browse` | `DiscoverModal.tsx` |
| Chat | `graph/workflow_v3.py` | `ChatInterface.tsx` |
| Save | `POST /api/companies/save` | `SavedCompaniesKanban.tsx` |
| Jobs | `POST /api/companies/{name}/jobs` | `KanbanJobsPanel.tsx` |
| Shortlist | `routes/user_interactions_routes.py` | `KanbanShortlistPanel.tsx` |
| Connect | `POST /api/jobs/connect-engage` | `KanbanNetworkingPanel.tsx` |
| Tiering | `services/company_tiering_service.py` | `TierBadge.tsx` |

---

*For technical architecture, see `ARCHITECTURE.md`*
