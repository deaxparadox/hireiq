# GTM Pipeline Implementation Plan

> Implementation status for the "Apollo for Job Seekers" GTM Pipeline redesign.

---

## Overview

**Goal:** Transform the 4-panel Kanban into a 2-panel layout with inline jobs, solving the Tier B/C dead-end problem.

**Design Doc:** See `GTM_PIPELINE_UX.md` for detailed UX specifications and ASCII diagrams.

---

## Implementation Phases

### Phase 1: 2-Panel Layout + Inline Jobs ✅ COMPLETE

**What it does:**
- Converts 4-panel Kanban to 2-panel (MY COMPANIES + CONNECT & ENGAGE)
- Shows jobs inline under each company (collapsible)
- Adds [Connect First] and [Apply & Track] buttons on each job
- Adds [Connect Anyway] + [Save for Job Alerts] for Tier B/C companies

**Files Changed:**

| File | Change |
|------|--------|
| `frontend/components/dashboard/InlineJobCard.tsx` | NEW - Job card with dual CTAs |
| `frontend/components/dashboard/KanbanCompanyList.tsx` | REFACTORED - Inline jobs, tier-aware UI |
| `frontend/components/dashboard/KanbanNetworkingPanel.tsx` | UPDATED - Context prop, LinkedIn copy |
| `frontend/components/dashboard/SavedCompaniesKanban.tsx` | REFACTORED - 2-panel layout |
| `backend/routes/jobs_routes.py` | ADDED - `/api/jobs/track-intent` endpoint |

**Files No Longer Used:**
- `frontend/components/dashboard/KanbanJobsPanel.tsx` - Can be deleted
- `frontend/components/dashboard/KanbanShortlistPanel.tsx` - Can be deleted

**Current Flow:**
```
MY COMPANIES                              CONNECT & ENGAGE
┌─────────────────────────────────────┐   ┌────────────────────────────┐
│ Company A (Tier A)         ✅       │   │                            │
│   📌 3 matching jobs          [▼]   │   │ (Empty until user clicks   │
│   ┌─────────────────────────────┐   │   │  [Connect First])          │
│   │ Senior FE Engineer         │   │   │                            │
│   │ [Connect First] [Apply]    │───┼──▶│ Shows:                     │
│   └─────────────────────────────┘   │   │ • People to reach out to   │
│                                     │   │ • LinkedIn message template│
│ Company B (Tier B/C)       ⚠️       │   │ • Tips & strategies        │
│   No matching jobs                  │   │                            │
│   [Connect Anyway] [Alert Me]  ─────┼──▶│ (Same guidance, speculative│
│                                     │   │  networking mode)          │
└─────────────────────────────────────┘   └────────────────────────────┘
```

---

### Phase 2: Intent Capture Modal ⏳ NOT STARTED

**What it does:**
- Shows modal when user clicks [Apply & Track]
- Offers "Get Intro First" vs "Apply Directly" choice
- Captures intent before opening external job site

**Files to Create/Change:**

| File | Change |
|------|--------|
| `frontend/components/dashboard/ApplyIntentModal.tsx` | NEW - Intent capture modal |
| `frontend/components/dashboard/SavedCompaniesKanban.tsx` | ADD - Modal state and trigger |

**Flow:**
```
User clicks [Apply & Track]
         │
         ▼
┌─────────────────────────────────────────────────┐
│  Before you apply, let's help you stand out.   │
│                                                 │
│  ✅ Get a warm intro to the hiring team        │
│  ✅ Draft a tailored follow-up note            │
│  ✅ Save this application to track progress    │
│                                                 │
│  [Get Intro First]     [Apply Directly]        │
└─────────────────────────────────────────────────┘
         │                       │
         ▼                       ▼
   CONNECT & ENGAGE        Opens external site
   panel populates         + logs intent
                           + shows toast
```

---

### Phase 3: MY PIPELINE View ⏳ NOT STARTED

**What it does:**
- Separate view (accessed from sidebar) showing all tracked activity
- Three sections: Applied, Networking, Saved/Watching
- Follow-up reminders based on timestamps

**Files to Create/Change:**

| File | Change |
|------|--------|
| `frontend/components/dashboard/MyPipelineView.tsx` | NEW - Pipeline tracking view |
| `frontend/components/sidebar/Sidebar.tsx` | ADD - "Pipeline" nav item |
| `backend/routes/jobs_routes.py` | ADD - `GET /api/user/pipeline` endpoint |

**UI:**
```
┌──────────────────────────────────────────────────────────────────┐
│ 📊 MY PIPELINE                                                   │
│                                                                  │
│ ┌─ Applied (3) ──────────────────────────────────────────────┐   │
│ │ Senior FE @ Company A     Applied 3 days ago               │   │
│ │   ⚠️ Time to follow up!   [Send Follow-Up] [Mark Done]     │   │
│ │                                                            │   │
│ │ React Dev @ Company C     Applied yesterday                │   │
│ │   ⏳ Wait 2 more days     [View Job] [Connect]             │   │
│ └────────────────────────────────────────────────────────────┘   │
│                                                                  │
│ ┌─ Networking (2) ───────────────────────────────────────────┐   │
│ │ Company B                 Connected with Jan de Vries      │   │
│ │   💬 Awaiting response    [Send Follow-Up] [Mark Done]     │   │
│ └────────────────────────────────────────────────────────────┘   │
│                                                                  │
│ ┌─ Watching (4) ─────────────────────────────────────────────┐   │
│ │ Stripe                    🔔 Alert set for PM roles        │   │
│ │ Notion                    🔔 Alert set for FE roles        │   │
│ └────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘
```

**Database:**
```sql
-- New table for pipeline tracking
CREATE TABLE job_pipeline (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES auth.users(id),
  job_id TEXT NOT NULL,
  job_title TEXT NOT NULL,
  company_name TEXT NOT NULL,
  company_id UUID,
  intent_type TEXT NOT NULL, -- 'apply', 'connect', 'save_alert'
  status TEXT DEFAULT 'active',
  job_url TEXT,
  created_at TIMESTAMP DEFAULT NOW(),
  follow_up_date TIMESTAMP,
  notes TEXT
);
```

---

### Phase 4: Polish ⏳ NOT STARTED

**What it does:**
- Job alerts for Tier B/C companies (notify when new jobs appear)
- Follow-up reminder notifications
- End-to-end testing
- Performance optimization

**Tasks:**
- [ ] Implement job alert subscription system
- [ ] Add email/push notifications for follow-ups
- [ ] Add toast notifications for key actions
- [ ] Test complete user journeys
- [ ] Delete unused panel files

---

## Quick Reference

| Phase | Status | Key Deliverable |
|-------|--------|-----------------|
| 1 | ✅ Done | 2-panel layout, inline jobs, Tier B/C path |
| 2 | ⏳ Pending | Intent capture modal before apply |
| 3 | ⏳ Pending | MY PIPELINE tracking view |
| 4 | ⏳ Pending | Alerts, reminders, polish |

---

## How to Test Phase 1

1. Start the backend: `cd backend && source venv/bin/activate && python main.py`
2. Start the frontend: `cd frontend && npm run dev`
3. Login and save some companies from chat
4. Open "Saved Companies" from sidebar
5. Test:
   - Expand jobs for a Tier A company
   - Click [Connect First] → should populate CONNECT & ENGAGE panel
   - Click [Apply & Track] → should open external job URL
   - For Tier B/C companies → should see [Connect Anyway] and [Alert Me]

---

*Last updated: January 2025*
