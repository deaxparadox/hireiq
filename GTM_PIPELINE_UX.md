# GTM Pipeline UX Design

> "Apollo for Job Seekers" - A complete GTM (Go-To-Market) pipeline for job seekers to discover companies, take action, and track progress.

---

# PART 1: QUICK REFERENCE (Simple Overview)

This section provides a simple, scannable overview of the entire flow. For detailed specifications, see Part 2 below.

---

## Current State (What We Have Now)

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│ INTERESTED  │────▶│    JOBS     │────▶│  SHORTLIST  │────▶│  CONNECT &  │
│             │     │   (Panel)   │     │   (Panel)   │     │   ENGAGE    │
├─────────────┤     ├─────────────┤     ├─────────────┤     ├─────────────┤
│ Company A   │     │ Job 1       │     │ Job 1 ✓     │     │ Contacts    │
│ Company B   │     │ Job 2       │     │ Job 3 ✓     │     │ Templates   │
│ Company C   │     │ Job 3       │     │             │     │ Tips        │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
       │                                                            │
       │                                                            │
       ▼                                                            │
  Tier B/C = DEAD END ❌                                            │
  (No jobs, can't progress)                                         │
                                                                    │
  User must go: Company → Click → See Jobs → Shortlist → THEN Connect
  4 clicks minimum, and Tier B/C users are stuck forever
```

---

## Proposed State (New 2-Panel + Pipeline)

### The Main View: MY COMPANIES + CONNECT & ENGAGE

```
┌────────────────────────────────────────────────────┐  ┌──────────────────────────────────┐
│ 📋 MY COMPANIES                                    │  │ 🤝 CONNECT & ENGAGE              │
│                                                    │  │                                  │
│ ┌────────────────────────────────────────────────┐ │  │ (Empty until user clicks         │
│ │ 🏢 Company A                            ✅ Tier A│ │  │  [Connect] on a job/company)    │
│ │    Fintech · London · 500 employees            │ │  │                                  │
│ │                                                │ │  │                                  │
│ │    📌 3 matching jobs                    [▼]   │ │  │                                  │
│ │    ┌──────────────────────────────────────┐    │ │  │                                  │
│ │    │ 🔹 Senior Frontend Engineer          │    │ │  │                                  │
│ │    │    London · £80-100k                 │    │ │  │                                  │
│ │    │    [Connect First] [Apply & Track]   │    │ │  │                                  │
│ │    ├──────────────────────────────────────┤    │ │  │                                  │
│ │    │ 🔹 React Developer                   │    │ │  │                                  │
│ │    │    Remote · £70-90k                  │    │ │  │                                  │
│ │    │    [Connect First] [Apply & Track]   │    │ │  │                                  │
│ │    └──────────────────────────────────────┘    │ │  │                                  │
│ └────────────────────────────────────────────────┘ │  │                                  │
│                                                    │  │                                  │
│ ┌────────────────────────────────────────────────┐ │  │                                  │
│ │ 🏢 Company B                            ⚠️ Tier B│ │  │                                  │
│ │    Climate Tech · Amsterdam · 200 employees    │ │  │                                  │
│ │                                                │ │  │                                  │
│ │    ⚠️ No matching jobs right now               │ │  │                                  │
│ │                                                │ │  │                                  │
│ │    [Connect Anyway]  [Save for Job Alerts]     │ │  │                                  │
│ └────────────────────────────────────────────────┘ │  │                                  │
│                                                    │  │                                  │
│ ┌────────────────────────────────────────────────┐ │  │                                  │
│ │ 🏢 Company C                            🔘 Tier C│ │  │                                  │
│ │    AI Startup · Berlin · ~50 employees         │ │  │                                  │
│ │                                                │ │  │                                  │
│ │    🔘 Unverified company                       │ │  │                                  │
│ │                                                │ │  │                                  │
│ │    [Connect Anyway]  [Save for Job Alerts]     │ │  │                                  │
│ └────────────────────────────────────────────────┘ │  │                                  │
└────────────────────────────────────────────────────┘  └──────────────────────────────────┘
```

---

## Flow 1: User clicks [Connect First] on a job

```
┌────────────────────────────────────────────────────┐  ┌──────────────────────────────────┐
│ 📋 MY COMPANIES                                    │  │ 🤝 CONNECT & ENGAGE              │
│                                                    │  │                                  │
│ ┌────────────────────────────────────────────────┐ │  │ For: Senior FE @ Company A       │
│ │ 🏢 Company A                            ✅ Tier A│ │  │ ─────────────────────────────    │
│ │    ┌──────────────────────────────────────┐    │ │  │                                  │
│ │    │ 🔹 Senior Frontend Engineer          │    │ │  │ 👤 People to reach out to:       │
│ │    │    [Connect First] ◀── CLICKED       │    │ │  │                                  │
│ │    └──────────────────────────────────────┘    │ │  │   • Alex Kim                     │
│ └────────────────────────────────────────────────┘ │  │     Engineering Manager          │
│                                                    │  │     [Copy LinkedIn Message]      │
│                                                    │  │                                  │
│                                                    │  │   • Sarah Chen                   │
│                                                    │  │     Technical Recruiter          │
│                                                    │  │     [Copy LinkedIn Message]      │
│                                                    │  │                                  │
│                                                    │  │ 📝 Message Template:             │
│                                                    │  │ ┌──────────────────────────────┐ │
│                                                    │  │ │ Hi Alex, I noticed Company A │ │
│                                                    │  │ │ is hiring for Senior FE. My  │ │
│                                                    │  │ │ background in [X] aligns...  │ │
│                                                    │  │ └──────────────────────────────┘ │
│                                                    │  │                                  │
│                                                    │  │ 💡 Tips:                         │
│                                                    │  │ • Mention their Series B funding │
│                                                    │  │ • Reference their tech blog post │
└────────────────────────────────────────────────────┘  └──────────────────────────────────┘
```

---

## Flow 2: User clicks [Apply & Track] on a job

```
STEP 1: User clicks [Apply & Track]
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│   🎯 Great choice! Before you apply, let's help you stand out. │
│                                                                 │
│   ✅ Get a warm intro to the hiring team                        │
│   ✅ Draft a tailored follow-up note (for after you apply)      │
│   ✅ Save this application to track your progress               │
│                                                                 │
│   ┌─────────────────────┐    ┌────────────────────────────┐    │
│   │  Get Intro First    │    │  Apply Directly on Site    │    │
│   │  (Recommended)      │    │  (We'll still track it)    │    │
│   └─────────────────────┘    └────────────────────────────┘    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
        │                                   │
        │                                   │
        ▼                                   ▼
   Goes to CONNECT &                   Opens external job site
   ENGAGE panel                        + logs intent
   (same as Flow 1)                    + shows toast:
                                       ┌─────────────────────────┐
                                       │ ✅ Saved! Remind you to │
                                       │ follow up in 3 days?    │
                                       │ [Yes] [No]              │
                                       └─────────────────────────┘
```

---

## Flow 3: After user applies - Visual State Change

```
┌────────────────────────────────────────────────────┐
│ 📋 MY COMPANIES                                    │
│                                                    │
│ ┌────────────────────────────────────────────────┐ │
│ │ 🏢 Company A                            ✅ Tier A│ │
│ │                                                │ │
│ │    ┌──────────────────────────────────────┐    │ │
│ │    │ 🔹 Senior Frontend Engineer          │    │ │
│ │    │    ✅ You're applying                │    │ │  ◀── State changed!
│ │    │    [Track Progress] [Follow Up Help] │    │ │  ◀── New CTAs
│ │    ├──────────────────────────────────────┤    │ │
│ │    │ 🔹 React Developer                   │    │ │
│ │    │    [Connect First] [Apply & Track]   │    │ │  ◀── Not applied yet
│ │    └──────────────────────────────────────┘    │ │
│ └────────────────────────────────────────────────┘ │
│                                                    │
└────────────────────────────────────────────────────┘
```

---

## Flow 4: User clicks [Connect Anyway] on Tier B/C company (no jobs)

```
┌────────────────────────────────────────────────────┐  ┌──────────────────────────────────┐
│ 📋 MY COMPANIES                                    │  │ 🤝 CONNECT & ENGAGE              │
│                                                    │  │                                  │
│ ┌────────────────────────────────────────────────┐ │  │ For: Company B (No open roles)   │
│ │ 🏢 Company B                            ⚠️ Tier B│ │  │ ─────────────────────────────    │
│ │    Climate Tech · Amsterdam                    │ │  │                                  │
│ │                                                │ │  │ 💬 No matching jobs, but you     │
│ │    ⚠️ No matching jobs right now               │ │  │    can still get your foot in    │
│ │                                                │ │  │    the door.                     │
│ │    [Connect Anyway] ◀── CLICKED                │ │  │                                  │
│ └────────────────────────────────────────────────┘ │  │ 👤 People in your field:         │
│                                                    │  │                                  │
│                                                    │  │   • Jan de Vries                 │
│                                                    │  │     Senior Frontend Developer    │
│                                                    │  │     [Copy LinkedIn Message]      │
│                                                    │  │                                  │
│                                                    │  │   • Maria Schmidt                │
│                                                    │  │     Head of Engineering          │
│                                                    │  │     [Copy LinkedIn Message]      │
│                                                    │  │                                  │
│                                                    │  │ 📝 Speculative Intro Template:   │
│                                                    │  │ ┌──────────────────────────────┐ │
│                                                    │  │ │ Hi Jan, I'm a FE dev         │ │
│                                                    │  │ │ interested in climate tech.  │ │
│                                                    │  │ │ Would love to learn about... │ │
│                                                    │  │ └──────────────────────────────┘ │
└────────────────────────────────────────────────────┘  └──────────────────────────────────┘
```

---

## Separate View: MY PIPELINE (accessed from sidebar)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ 📊 MY PIPELINE                                                               │
│                                                                              │
│ ┌─ Applied (3) ──────────────────────────────────────────────────────────┐   │
│ │                                                                        │   │
│ │  🔹 Senior FE @ Company A          Applied 3 days ago                  │   │
│ │     ⚠️ Time to follow up!          [Send Follow-Up] [Mark as Done]     │   │
│ │                                                                        │   │
│ │  🔹 React Dev @ Company C          Applied yesterday                   │   │
│ │     ⏳ Wait 2 more days            [View Job] [Connect to Follow Up]   │   │
│ │                                                                        │   │
│ │  🔹 PM @ Company D                 Applied 1 week ago                  │   │
│ │     📭 No response                 [Follow Up Again] [Archive]         │   │
│ │                                                                        │   │
│ └────────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│ ┌─ Networking (2) ───────────────────────────────────────────────────────┐   │
│ │                                                                        │   │
│ │  🏢 Company B                      Connected with Jan de Vries         │   │
│ │     💬 Awaiting response           [Send Follow-Up] [Mark as Done]     │   │
│ │                                                                        │   │
│ │  🏢 Company E                      Intro sent to Sarah Chen            │   │
│ │     ✅ She replied!                [View Conversation] [Next Steps]    │   │
│ │                                                                        │   │
│ └────────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│ ┌─ Saved (4) ────────────────────────────────────────────────────────────┐   │
│ │                                                                        │   │
│ │  🏢 Stripe                         🔔 Alert set for PM roles           │   │
│ │  🏢 Notion                         🔔 Alert set for FE roles           │   │
│ │  🏢 Linear                         No alert set  [Set Alert]           │   │
│ │  🏢 Vercel                         No alert set  [Set Alert]           │   │
│ │                                                                        │   │
│ └────────────────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## Summary: The Complete Picture

```
                            ┌─────────────────────┐
                            │      SIDEBAR        │
                            │                     │
                            │  • Chat             │
                            │  • Browse           │
                            │  • Saved ◀──────────┼─────┐
                            │  • Pipeline ◀───────┼──┐  │
                            └─────────────────────┘  │  │
                                                     │  │
    ┌────────────────────────────────────────────────┼──┼───────────────────┐
    │                                                │  │                   │
    │   ┌─────────────────┐    ┌─────────────────┐   │  │                   │
    │   │  MY COMPANIES   │    │ CONNECT&ENGAGE  │   │  │  ┌─────────────┐  │
    │   │  (with inline   │───▶│ (networking     │   │  └─▶│ MY PIPELINE │  │
    │   │   jobs)         │    │  guidance)      │   │     │ (tracking)  │  │
    │   └─────────────────┘    └─────────────────┘   │     └─────────────┘  │
    │          │                                     │            ▲         │
    │          │ [Apply & Track]                     │            │         │
    │          └─────────────────────────────────────┼────────────┘         │
    │                 logs intent, feeds pipeline    │                      │
    │                                                │                      │
    └────────────────────────────────────────────────┴──────────────────────┘
```

---
---

# PART 2: DETAILED SPECIFICATIONS (For Development)

The following sections provide detailed specifications for implementing the above flows.

---

## Table of Contents

1. [The Problem: Current State](#1-the-problem-current-state)
2. [The Solution: New Architecture](#2-the-solution-new-architecture)
3. [Panel 1: MY COMPANIES](#3-panel-1-my-companies)
4. [Panel 2: CONNECT & ENGAGE](#4-panel-2-connect--engage)
5. [The Apply Flow](#5-the-apply-flow)
6. [MY PIPELINE View](#6-my-pipeline-view)
7. [Complete User Journeys](#7-complete-user-journeys)
8. [State Transitions](#8-state-transitions)

---

## 1. The Problem: Current State

### Current 4-Panel Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           CURRENT KANBAN (4 PANELS)                                 │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌───────────────┐    ┌───────────────┐    ┌───────────────┐    ┌───────────────┐  │
│  │  INTERESTED   │    │     JOBS      │    │   SHORTLIST   │    │   CONNECT &   │  │
│  │               │───▶│               │───▶│               │───▶│    ENGAGE     │  │
│  │ (Companies)   │    │  (Separate    │    │ (Jobs to      │    │               │  │
│  │               │    │   panel)      │    │  pursue)      │    │ (Networking)  │  │
│  └───────────────┘    └───────────────┘    └───────────────┘    └───────────────┘  │
│         │                                                                           │
│         │                                                                           │
│         ▼                                                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  ❌ PROBLEM: Tier B/C companies are DEAD ENDS                               │   │
│  │                                                                             │   │
│  │  • Tier B (verified, no matching jobs) → Can't click "View Jobs"            │   │
│  │  • Tier C (unverified) → "No Jobs" badge, button disabled                   │   │
│  │  • These users are STUCK - no path to networking panel                      │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Problems with Current Flow

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              PROBLEMS                                               │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  1. SEQUENTIAL FLOW REQUIRED                                                        │
│     ─────────────────────────                                                       │
│     User MUST go: Company → Jobs Panel → Shortlist → Connect                        │
│     Minimum 4 clicks to reach networking guidance                                   │
│                                                                                     │
│  2. JOBS IN SEPARATE PANEL                                                          │
│     ────────────────────────                                                        │
│     • Loses context of which company you're looking at                              │
│     • Can't compare jobs across companies easily                                    │
│     • Extra cognitive load                                                          │
│                                                                                     │
│  3. NO APPLICATION TRACKING                                                         │
│     ─────────────────────────                                                       │
│     • User clicks "Apply" → goes to external site → WE LOSE THEM                    │
│     • No way to track if they actually applied                                      │
│     • No follow-up reminders                                                        │
│     • No conversion data                                                            │
│                                                                                     │
│  4. TIER B/C = DEAD END                                                             │
│     ────────────────────────                                                        │
│     • User saves company because they LIKE it                                       │
│     • But no jobs = no path forward                                                 │
│     • Can only delete or wait forever                                               │
│     • Ignores "speculative networking" strategy                                     │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Tier Classification Explained

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              TIER SYSTEM                                            │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌─────────┬──────────────────────────────────┬─────────────────────────────────┐  │
│  │  TIER   │  MEANING                         │  CURRENT UX                     │  │
│  ├─────────┼──────────────────────────────────┼─────────────────────────────────┤  │
│  │         │                                  │                                 │  │
│  │  ✅ A   │  Verified company                │  "View Jobs" enabled            │  │
│  │         │  + Has jobs matching user's      │  User can see jobs              │  │
│  │         │    profile                       │  Full flow works ✓              │  │
│  │         │                                  │                                 │  │
│  ├─────────┼──────────────────────────────────┼─────────────────────────────────┤  │
│  │         │                                  │                                 │  │
│  │  ⚠️ B   │  Verified company                │  "View Jobs" disabled           │  │
│  │         │  + Hiring, but no jobs match     │  Shows "No matching jobs"       │  │
│  │         │    user's profile                │  ❌ STUCK - can't progress      │  │
│  │         │                                  │                                 │  │
│  ├─────────┼──────────────────────────────────┼─────────────────────────────────┤  │
│  │         │                                  │                                 │  │
│  │  🔘 C   │  Unverified company              │  "No Jobs" badge shown          │  │
│  │         │  (LLM-suggested, not in DB)      │  Button completely disabled     │  │
│  │         │                                  │  ❌ STUCK - can't progress      │  │
│  │         │                                  │                                 │  │
│  └─────────┴──────────────────────────────────┴─────────────────────────────────┘  │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. The Solution: New Architecture

### Overview: 2-Panel Kanban + Pipeline View

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           NEW ARCHITECTURE                                          │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│                         ┌─────────────────────┐                                     │
│                         │      SIDEBAR        │                                     │
│                         │                     │                                     │
│                         │  • Chat             │                                     │
│                         │  • Browse           │                                     │
│                         │  • Saved ─────────────────┐                               │
│                         │  • Pipeline ────────────┐ │                               │
│                         └─────────────────────┘   │ │                               │
│                                                   │ │                               │
│  ┌────────────────────────────────────────────────┼─┼─────────────────────────────┐ │
│  │                                                │ │                             │ │
│  │  SAVED SECTION (2 Panels)                      │ │                             │ │
│  │  ════════════════════════                      ▼ │                             │ │
│  │                                      ┌───────────┴───────────┐                 │ │
│  │  ┌─────────────────┐  ┌────────────┐ │                       │                 │ │
│  │  │  MY COMPANIES   │  │ CONNECT &  │ │     MY PIPELINE       │                 │ │
│  │  │                 │─▶│  ENGAGE    │ │     (Separate View)   │                 │ │
│  │  │  (with inline   │  │            │ │                       │                 │ │
│  │  │   jobs)         │  │ (guidance) │ │  • Applied            │                 │ │
│  │  │                 │  │            │ │  • Networking         │                 │ │
│  │  └─────────────────┘  └────────────┘ │  • Saved/Watching     │                 │ │
│  │         │                            │                       │                 │ │
│  │         │ [Apply & Track]            └───────────────────────┘                 │ │
│  │         │                                      ▲                               │ │
│  │         └──────────────────────────────────────┘                               │ │
│  │               logs intent, feeds pipeline                                      │ │
│  │                                                                                │ │
│  └────────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### What Changes

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              WHAT'S DIFFERENT                                       │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌──────────────────────────────────┬───────────────────────────────────────────┐  │
│  │  REMOVED                         │  REPLACED WITH                            │  │
│  ├──────────────────────────────────┼───────────────────────────────────────────┤  │
│  │                                  │                                           │  │
│  │  JOBS panel (separate)           │  Jobs inline under each company card      │  │
│  │                                  │  (collapsible)                            │  │
│  │                                  │                                           │  │
│  │  SHORTLIST panel                 │  MY PIPELINE view (separate)              │  │
│  │                                  │  Tracks: Applied, Networking, Saved       │  │
│  │                                  │                                           │  │
│  │  "View Jobs" button              │  Jobs shown inline when card expanded     │  │
│  │                                  │                                           │  │
│  │  Single action per job           │  Dual CTAs: [Connect First] [Apply]       │  │
│  │                                  │                                           │  │
│  │  Dead-end for Tier B/C           │  [Connect Anyway] button for all tiers    │  │
│  │                                  │                                           │  │
│  │  No application tracking         │  Intent capture + Pipeline tracking       │  │
│  │                                  │                                           │  │
│  └──────────────────────────────────┴───────────────────────────────────────────┘  │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Panel 1: MY COMPANIES

### Basic Structure

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│  📋 MY COMPANIES                                                      [Filter ▼]   │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │                                                                             │   │
│  │  🏢 Company Name                                              ✅ Tier A     │   │
│  │  ───────────────────────────────────────────────────────────────────────    │   │
│  │  Industry · Location · Size                                                 │   │
│  │                                                                             │   │
│  │  💡 Why you fit:                                                            │   │
│  │  "Your React experience matches their tech stack..."                        │   │
│  │                                                                             │   │
│  │  📌 3 matching jobs                                              [▼ Expand] │   │
│  │                                                                             │   │
│  │  ┌───────────────────────────────────────────────────────────────────────┐ │   │
│  │  │                         JOBS (Expanded)                               │ │   │
│  │  │                                                                       │ │   │
│  │  │  🔹 Job Title 1                                                       │ │   │
│  │  │     Location · Salary Range                                           │ │   │
│  │  │     [Connect First → Get Intro]    [Apply → Track Application]        │ │   │
│  │  │                                                                       │ │   │
│  │  │  🔹 Job Title 2                                                       │ │   │
│  │  │     Location · Salary Range                                           │ │   │
│  │  │     [Connect First → Get Intro]    [Apply → Track Application]        │ │   │
│  │  │                                                                       │ │   │
│  │  └───────────────────────────────────────────────────────────────────────┘ │   │
│  │                                                                             │   │
│  │                                                           [🗑️ Remove]       │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Tier A Company Card (Has Matching Jobs)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│  🏢 Stripe                                                           ✅ Tier A     │
│  ───────────────────────────────────────────────────────────────────────────────    │
│  Fintech · San Francisco, CA · 8,000+ employees                                     │
│                                                                                     │
│  💡 Why you fit:                                                                    │
│  "Your payments experience and React skills align perfectly with their             │
│   frontend platform team."                                                          │
│                                                                                     │
│  🎯 How to position:                                                                │
│  • Highlight your experience with high-traffic web apps                             │
│  • Mention interest in developer tools                                              │
│                                                                                     │
│  ────────────────────────────────────────────────────────────────────────────────   │
│                                                                                     │
│  📌 2 matching jobs                                                  [▼ Expand]     │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │                                                                               │ │
│  │  🔹 Senior Frontend Engineer                                                  │ │
│  │     San Francisco · $180-220k · Posted 3 days ago                             │ │
│  │                                                                               │ │
│  │     "Build the next generation of Stripe's dashboard..."                      │ │
│  │                                                                               │ │
│  │     [Connect First → Get Intro]         [Apply → Track Application]           │ │
│  │                                                                               │ │
│  │  ─────────────────────────────────────────────────────────────────────────    │ │
│  │                                                                               │ │
│  │  🔹 Staff Software Engineer - Payments                                        │ │
│  │     Remote (US) · $200-250k · Posted 1 week ago                               │ │
│  │                                                                               │ │
│  │     "Lead technical direction for payment processing..."                      │ │
│  │                                                                               │ │
│  │     [Connect First → Get Intro]         [Apply → Track Application]           │ │
│  │                                                                               │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
│                                                               [🗑️ Remove]           │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Tier B Company Card (No Matching Jobs)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│  🏢 Notion                                                           ⚠️ Tier B     │
│  ───────────────────────────────────────────────────────────────────────────────    │
│  Productivity Software · San Francisco, CA · 500+ employees                         │
│                                                                                     │
│  💡 Why you fit:                                                                    │
│  "Your background in collaborative tools and React aligns with their               │
│   product philosophy."                                                              │
│                                                                                     │
│  ────────────────────────────────────────────────────────────────────────────────   │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │                                                                               │ │
│  │  ⚠️ No jobs matching your profile right now                                   │ │
│  │                                                                               │ │
│  │  But this is still a great target company! You can:                           │ │
│  │                                                                               │ │
│  │  • Network with people in your field to get your foot in the door             │ │
│  │  • Set an alert to be notified when matching roles open up                    │ │
│  │                                                                               │ │
│  │  ┌─────────────────────────┐    ┌─────────────────────────────────┐           │ │
│  │  │   Connect Anyway        │    │   🔔 Save for Job Alerts        │           │ │
│  │  │   (Network into company)│    │   (Notify when roles open)      │           │ │
│  │  └─────────────────────────┘    └─────────────────────────────────┘           │ │
│  │                                                                               │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
│                                                               [🗑️ Remove]           │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Tier C Company Card (Unverified)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│  🏢 AI Startup XYZ                                                   🔘 Tier C     │
│  ───────────────────────────────────────────────────────────────────────────────    │
│  Artificial Intelligence · Berlin · ~50 employees                                   │
│                                                                                     │
│  💡 Why you fit:                                                                    │
│  "Based on your interest in AI and frontend skills, this startup                   │
│   could be a good culture fit."                                                     │
│                                                                                     │
│  ────────────────────────────────────────────────────────────────────────────────   │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │                                                                               │ │
│  │  🔘 Unverified company                                                        │ │
│  │                                                                               │ │
│  │  This company was suggested based on your preferences but we don't            │ │
│  │  have verified job data. You can still:                                       │ │
│  │                                                                               │ │
│  │  • Reach out to employees directly to explore opportunities                   │ │
│  │  • Set an alert in case we verify this company later                          │ │
│  │                                                                               │ │
│  │  ┌─────────────────────────┐    ┌─────────────────────────────────┐           │ │
│  │  │   Connect Anyway        │    │   🔔 Save for Job Alerts        │           │ │
│  │  │   (Speculative outreach)│    │   (Notify if we verify)         │           │ │
│  │  └─────────────────────────┘    └─────────────────────────────────┘           │ │
│  │                                                                               │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
│                                                               [🗑️ Remove]           │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Job Card States

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              JOB CARD STATES                                        │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  STATE 1: Default (Not Applied)                                                     │
│  ──────────────────────────────                                                     │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │  🔹 Senior Frontend Engineer                                                  │ │
│  │     San Francisco · $180-220k                                                 │ │
│  │                                                                               │ │
│  │     [Connect First → Get Intro]         [Apply → Track Application]           │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
│                                                                                     │
│  STATE 2: After "Apply → Track" Clicked                                             │
│  ──────────────────────────────────────                                             │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │  🔹 Senior Frontend Engineer                                                  │ │
│  │     San Francisco · $180-220k                                                 │ │
│  │                                                                               │ │
│  │     ✅ You're applying                                                        │ │
│  │                                                                               │ │
│  │     [Track Progress]                    [Get Follow-Up Help]                  │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
│                                                                                     │
│  STATE 3: After "Connect First" Clicked                                             │
│  ──────────────────────────────────────                                             │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │  🔹 Senior Frontend Engineer                                                  │ │
│  │     San Francisco · $180-220k                                                 │ │
│  │                                                                               │ │
│  │     💬 Networking in progress                                                 │ │
│  │                                                                               │ │
│  │     [View Contacts]                     [Apply → Track Application]           │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Panel 2: CONNECT & ENGAGE

### Empty State

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│  🤝 CONNECT & ENGAGE                                                                │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│                                                                                     │
│                                                                                     │
│                           ┌─────────────────────┐                                   │
│                           │                     │                                   │
│                           │    🤝               │                                   │
│                           │                     │                                   │
│                           └─────────────────────┘                                   │
│                                                                                     │
│                    Click [Connect First] or [Connect Anyway]                        │
│                    on a job or company to get networking guidance                   │
│                                                                                     │
│                                                                                     │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Active State: For a Specific Job (Tier A)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│  🤝 CONNECT & ENGAGE                                                                │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  For: Senior Frontend Engineer @ Stripe                                             │
│  ═══════════════════════════════════════                                            │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  👤 PEOPLE TO REACH OUT TO                                                  │   │
│  │  ─────────────────────────                                                  │   │
│  │                                                                             │   │
│  │  Alex Kim                                          [Copy LinkedIn Message]  │   │
│  │  Engineering Manager, Frontend Platform                                     │   │
│  │  "Likely the hiring manager for this role"                                  │   │
│  │                                                                             │   │
│  │  ─────────────────────────────────────────────────────────────────────────  │   │
│  │                                                                             │   │
│  │  Sarah Chen                                        [Copy LinkedIn Message]  │   │
│  │  Technical Recruiter                                                        │   │
│  │  "Handles engineering hiring for this team"                                 │   │
│  │                                                                             │   │
│  │  ─────────────────────────────────────────────────────────────────────────  │   │
│  │                                                                             │   │
│  │  Marcus Johnson                                    [Copy LinkedIn Message]  │   │
│  │  Senior Frontend Engineer                                                   │   │
│  │  "Could give you insider perspective on the team"                           │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  📝 MESSAGE TEMPLATE                                                        │   │
│  │  ───────────────────                                                        │   │
│  │                                                                             │   │
│  │  ┌───────────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Hi Alex,                                                              │ │   │
│  │  │                                                                       │ │   │
│  │  │ I noticed Stripe is hiring for a Senior Frontend Engineer on the     │ │   │
│  │  │ Platform team. With my 5 years of React experience and background    │ │   │
│  │  │ building payment interfaces at [Previous Company], I'd love to       │ │   │
│  │  │ learn more about what you're looking for in this role.               │ │   │
│  │  │                                                                       │ │   │
│  │  │ Would you be open to a quick chat?                                   │ │   │
│  │  │                                                                       │ │   │
│  │  │ Best,                                                                 │ │   │
│  │  │ [Your Name]                                                           │ │   │
│  │  └───────────────────────────────────────────────────────────────────────┘ │   │
│  │                                                                             │   │
│  │  [Copy Message]                              [Customize in Editor]          │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  💡 TIPS FOR THIS COMPANY                                         [▼ Show] │   │
│  │  ────────────────────────                                                   │   │
│  │                                                                             │   │
│  │  • Stripe just announced Series I funding - mention your excitement         │   │
│  │  • Reference their recent blog post on "Scaling React at Stripe"            │   │
│  │  • They value technical depth - be ready to discuss architecture            │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  📅 UPCOMING EVENTS                                               [▼ Show] │   │
│  │  ──────────────────                                                         │   │
│  │                                                                             │   │
│  │  • Stripe Sessions 2024 - May 15th (Virtual)                                │   │
│  │  • SF React Meetup (Stripe hosting) - April 20th                            │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Active State: For Company Only (Tier B/C - No Jobs)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│  🤝 CONNECT & ENGAGE                                                                │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  For: Notion (No open roles matching your profile)                                  │
│  ═════════════════════════════════════════════════                                  │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  💬 SPECULATIVE NETWORKING                                                  │   │
│  │  ─────────────────────────                                                  │   │
│  │                                                                             │   │
│  │  No matching jobs right now, but you can still get your foot in the door:   │   │
│  │                                                                             │   │
│  │  • Build relationships before roles open up                                 │   │
│  │  • Learn about the company culture from insiders                            │   │
│  │  • Be first in line when a role opens                                       │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  👤 PEOPLE IN YOUR FIELD AT NOTION                                          │   │
│  │  ─────────────────────────────────                                          │   │
│  │                                                                             │   │
│  │  Jamie Lee                                         [Copy LinkedIn Message]  │   │
│  │  Senior Frontend Engineer                                                   │   │
│  │  "Similar background to yours - good peer connection"                       │   │
│  │                                                                             │   │
│  │  ─────────────────────────────────────────────────────────────────────────  │   │
│  │                                                                             │   │
│  │  David Park                                        [Copy LinkedIn Message]  │   │
│  │  Engineering Manager, Web Platform                                          │   │
│  │  "Could be hiring manager if a role opens"                                  │   │
│  │                                                                             │   │
│  │  ─────────────────────────────────────────────────────────────────────────  │   │
│  │                                                                             │   │
│  │  Rachel Adams                                      [Copy LinkedIn Message]  │   │
│  │  Technical Recruiter                                                        │   │
│  │  "Can notify you when relevant roles open"                                  │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │  📝 SPECULATIVE INTRO TEMPLATE                                              │   │
│  │  ─────────────────────────────                                              │   │
│  │                                                                             │   │
│  │  ┌───────────────────────────────────────────────────────────────────────┐ │   │
│  │  │ Hi Jamie,                                                             │ │   │
│  │  │                                                                       │ │   │
│  │  │ I'm a frontend engineer really interested in Notion's approach to     │ │   │
│  │  │ building collaborative tools. I've been following your team's work    │ │   │
│  │  │ on the block editor and would love to learn more about what it's      │ │   │
│  │  │ like to work there.                                                   │ │   │
│  │  │                                                                       │ │   │
│  │  │ Would you be open to a 15-minute coffee chat sometime?                │ │   │
│  │  │                                                                       │ │   │
│  │  │ Best,                                                                 │ │   │
│  │  │ [Your Name]                                                           │ │   │
│  │  └───────────────────────────────────────────────────────────────────────┘ │   │
│  │                                                                             │   │
│  │  [Copy Message]                              [Customize in Editor]          │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. The Apply Flow

### Step 1: User Clicks [Apply → Track Application]

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│                              USER CLICKS [APPLY]                                    │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │  🔹 Senior Frontend Engineer                                                  │ │
│  │     San Francisco · $180-220k                                                 │ │
│  │                                                                               │ │
│  │     [Connect First → Get Intro]         [Apply → Track Application]           │ │
│  │                                                      ▲                        │ │
│  │                                                      │                        │ │
│  │                                                   CLICK                       │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
│                                         │                                           │
│                                         ▼                                           │
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │                                                                               │ │
│  │                    INTENT CAPTURE MODAL APPEARS                               │ │
│  │                                                                               │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Step 2: Intent Capture Modal

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │                                                                     [✕]       │ │
│  │                                                                               │ │
│  │     🎯 Great choice! Before you apply, let's help you stand out.              │ │
│  │                                                                               │ │
│  │     ─────────────────────────────────────────────────────────────────────     │ │
│  │                                                                               │ │
│  │     We can help you:                                                          │ │
│  │                                                                               │ │
│  │     ✅ Get a warm intro to the hiring team                                    │ │
│  │        (Increases response rate by 40%)                                       │ │
│  │                                                                               │ │
│  │     ✅ Draft a tailored follow-up note                                        │ │
│  │        (For 3 days after you apply)                                           │ │
│  │                                                                               │ │
│  │     ✅ Track this application in your pipeline                                │ │
│  │        (Never lose track of where you applied)                                │ │
│  │                                                                               │ │
│  │     ─────────────────────────────────────────────────────────────────────     │ │
│  │                                                                               │ │
│  │     ┌─────────────────────────────┐    ┌────────────────────────────────┐    │ │
│  │     │                             │    │                                │    │ │
│  │     │   🌟 Get Intro First        │    │   Apply Directly on Site       │    │ │
│  │     │      (Recommended)          │    │   (We'll still track it)       │    │ │
│  │     │                             │    │                                │    │ │
│  │     └─────────────────────────────┘    └────────────────────────────────┘    │ │
│  │                                                                               │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Step 3a: User Clicks "Get Intro First"

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│     User clicks [Get Intro First]                                                   │
│                │                                                                    │
│                ▼                                                                    │
│     ┌──────────────────────────────────────────────────────────────────────────┐   │
│     │                                                                          │   │
│     │  1. Modal closes                                                         │   │
│     │                                                                          │   │
│     │  2. CONNECT & ENGAGE panel populates with:                               │   │
│     │     • Contacts for this job                                              │   │
│     │     • Message templates                                                  │   │
│     │     • Tips                                                               │   │
│     │                                                                          │   │
│     │  3. Job card state changes to:                                           │   │
│     │     "💬 Networking in progress"                                          │   │
│     │                                                                          │   │
│     │  4. Entry added to MY PIPELINE under "Networking"                        │   │
│     │                                                                          │   │
│     └──────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Step 3b: User Clicks "Apply Directly on Site"

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│     User clicks [Apply Directly on Site]                                            │
│                │                                                                    │
│                ▼                                                                    │
│     ┌──────────────────────────────────────────────────────────────────────────┐   │
│     │                                                                          │   │
│     │  1. Log intent to database (job_id, user_id, status="applied",           │   │
│     │     timestamp)                                                           │   │
│     │                                                                          │   │
│     │  2. Open external job posting in NEW TAB                                 │   │
│     │                                                                          │   │
│     │  3. Show toast notification:                                             │   │
│     │                                                                          │   │
│     │     ┌────────────────────────────────────────────────────────────────┐   │   │
│     │     │  ✅ Application saved!                                         │   │   │
│     │     │                                                                │   │   │
│     │     │  Want us to remind you to follow up in 3 days?                 │   │   │
│     │     │                                                                │   │   │
│     │     │  [Yes, remind me]              [No thanks]                     │   │   │
│     │     └────────────────────────────────────────────────────────────────┘   │   │
│     │                                                                          │   │
│     │  4. Job card state changes to:                                           │   │
│     │     "✅ You're applying"                                                 │   │
│     │                                                                          │   │
│     │  5. Entry added to MY PIPELINE under "Applied"                           │   │
│     │                                                                          │   │
│     └──────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Alternative: Soft Apply Tracking (Low Friction Option)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                                                                     │
│  OPTION 1: SOFT TRACKING (No modal, minimal friction)                               │
│  ════════════════════════════════════════════════════                               │
│                                                                                     │
│     User clicks [Apply → Track]                                                     │
│                │                                                                    │
│                ▼                                                                    │
│     ┌──────────────────────────────────────────────────────────────────────────┐   │
│     │                                                                          │   │
│     │  IMMEDIATELY (no modal):                                                 │   │
│     │                                                                          │   │
│     │  1. Log intent to database                                               │   │
│     │  2. Open external job in new tab                                         │   │
│     │  3. Show toast:                                                          │   │
│     │                                                                          │   │
│     │     ┌────────────────────────────────────────────────────────────────┐   │   │
│     │     │  ✅ Saved to your pipeline!                                    │   │   │
│     │     │                                                                │   │   │
│     │     │  We'll help you follow up in 3 days.        [Undo] [Settings] │   │   │
│     │     └────────────────────────────────────────────────────────────────┘   │   │
│     │                                                                          │   │
│     │  4. Update job card state                                                │   │
│     │  5. Add to MY PIPELINE                                                   │   │
│     │                                                                          │   │
│     └──────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│  PROS: Fastest UX, no friction                                                      │
│  CONS: Doesn't nudge user toward better behavior (networking first)                 │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. MY PIPELINE View

### Overview

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│  📊 MY PIPELINE                                                    [Export] [⚙️]   │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  ┌─ 📬 Applied (3) ─────────────────────────────────────────────────────────────┐  │
│  │                                                                              │  │
│  │  ┌────────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  🔹 Senior Frontend Engineer @ Stripe                                  │  │  │
│  │  │     Applied 3 days ago                                                 │  │  │
│  │  │                                                                        │  │  │
│  │  │     ⚠️ TIME TO FOLLOW UP                                               │  │  │
│  │  │                                                                        │  │  │
│  │  │     [Send Follow-Up]    [Mark as Responded]    [Archive]               │  │  │
│  │  └────────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  │  ┌────────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  🔹 React Developer @ Linear                                           │  │  │
│  │  │     Applied yesterday                                                  │  │  │
│  │  │                                                                        │  │  │
│  │  │     ⏳ Wait 2 more days before following up                            │  │  │
│  │  │                                                                        │  │  │
│  │  │     [View Job]          [Get Follow-Up Help]   [Archive]               │  │  │
│  │  └────────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  │  ┌────────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  🔹 Product Manager @ Notion                                           │  │  │
│  │  │     Applied 1 week ago                                                 │  │  │
│  │  │                                                                        │  │  │
│  │  │     📭 No response yet                                                 │  │  │
│  │  │                                                                        │  │  │
│  │  │     [Follow Up Again]   [Try Different Contact]   [Archive]            │  │  │
│  │  └────────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  └──────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │
│  ┌─ 💬 Networking (2) ──────────────────────────────────────────────────────────┐  │
│  │                                                                              │  │
│  │  ┌────────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  🏢 Notion                                                             │  │  │
│  │  │     Connected with Jamie Lee (Sr. Frontend Engineer)                   │  │  │
│  │  │     Sent connection request 2 days ago                                 │  │  │
│  │  │                                                                        │  │  │
│  │  │     💬 Awaiting response                                               │  │  │
│  │  │                                                                        │  │  │
│  │  │     [Send Follow-Up]    [Try Another Contact]   [Mark as Connected]    │  │  │
│  │  └────────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  │  ┌────────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  🏢 Vercel                                                             │  │  │
│  │  │     Connected with Sarah Chen (Engineering Manager)                    │  │  │
│  │  │     Started conversation 5 days ago                                    │  │  │
│  │  │                                                                        │  │  │
│  │  │     ✅ She replied! Scheduled call for next week                       │  │  │
│  │  │                                                                        │  │  │
│  │  │     [Add to Calendar]   [Prepare Questions]    [Mark as Complete]      │  │  │
│  │  └────────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  └──────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │
│  ┌─ 🔔 Watching (4) ────────────────────────────────────────────────────────────┐  │
│  │                                                                              │  │
│  │  ┌────────────────────────────────────────────────────────────────────────┐  │  │
│  │  │  🏢 Stripe              🔔 Alert: Frontend roles in San Francisco      │  │  │
│  │  │  🏢 Notion              🔔 Alert: Any engineering roles                │  │  │
│  │  │  🏢 Linear              🔔 Alert: React/Frontend roles                 │  │  │
│  │  │  🏢 AI Startup XYZ      🔔 Alert: Notify when verified                 │  │  │
│  │  └────────────────────────────────────────────────────────────────────────┘  │  │
│  │                                                                              │  │
│  │  [Manage Alerts]                                                             │  │
│  │                                                                              │  │
│  └──────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Pipeline Entry States

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           PIPELINE ENTRY STATES                                     │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  APPLIED SECTION:                                                                   │
│  ─────────────────                                                                  │
│                                                                                     │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐               │
│  │  Just Applied   │ ──▶ │  Time to        │ ──▶ │  No Response    │               │
│  │  (< 3 days)     │     │  Follow Up      │     │  (> 1 week)     │               │
│  │                 │     │  (3-7 days)     │     │                 │               │
│  │  ⏳ Wait        │     │  ⚠️ Action      │     │  📭 Consider    │               │
│  │                 │     │    needed       │     │    moving on    │               │
│  └─────────────────┘     └─────────────────┘     └─────────────────┘               │
│           │                      │                       │                          │
│           │                      │                       │                          │
│           ▼                      ▼                       ▼                          │
│  ┌───────────────────────────────────────────────────────────────────────────────┐ │
│  │                           USER ACTIONS                                        │ │
│  │                                                                               │ │
│  │  [Send Follow-Up] → Opens CONNECT & ENGAGE with follow-up template            │ │
│  │  [Mark as Responded] → Moves to "In Conversation" state                       │ │
│  │  [Archive] → Removes from active pipeline, keeps in history                   │ │
│  │                                                                               │ │
│  └───────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                     │
│                                                                                     │
│  NETWORKING SECTION:                                                                │
│  ───────────────────                                                                │
│                                                                                     │
│  ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐               │
│  │  Connection     │ ──▶ │  In             │ ──▶ │  Meeting        │               │
│  │  Requested      │     │  Conversation   │     │  Scheduled      │               │
│  │                 │     │                 │     │                 │               │
│  │  💬 Waiting     │     │  ✅ Replied!    │     │  📅 Upcoming    │               │
│  │                 │     │                 │     │                 │               │
│  └─────────────────┘     └─────────────────┘     └─────────────────┘               │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Complete User Journeys

### Journey A: Tier A Company - Full Flow

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                    JOURNEY A: TIER A COMPANY (HAS MATCHING JOBS)                    │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  STEP 1: User saves company from Chat or Browse                                     │
│  ───────────────────────────────────────────                                        │
│                                                                                     │
│          Chat/Browse                                                                │
│               │                                                                     │
│               │  [Save Company]                                                     │
│               ▼                                                                     │
│          Company appears in MY COMPANIES panel                                      │
│                                                                                     │
│                                                                                     │
│  STEP 2: User expands to see jobs                                                   │
│  ────────────────────────────────                                                   │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────┐                        │
│  │  🏢 Stripe                                   ✅ Tier A  │                        │
│  │     📌 2 matching jobs                       [▼ Expand] │  ◀── Click             │
│  └─────────────────────────────────────────────────────────┘                        │
│                          │                                                          │
│                          ▼                                                          │
│  ┌─────────────────────────────────────────────────────────┐                        │
│  │  🏢 Stripe                                   ✅ Tier A  │                        │
│  │                                                         │                        │
│  │  ┌───────────────────────────────────────────────────┐  │                        │
│  │  │  🔹 Senior Frontend Engineer                      │  │                        │
│  │  │     [Connect First]     [Apply & Track]           │  │                        │
│  │  ├───────────────────────────────────────────────────┤  │                        │
│  │  │  🔹 Staff Engineer                                │  │                        │
│  │  │     [Connect First]     [Apply & Track]           │  │                        │
│  │  └───────────────────────────────────────────────────┘  │                        │
│  └─────────────────────────────────────────────────────────┘                        │
│                                                                                     │
│                                                                                     │
│  STEP 3: User clicks [Connect First]                                                │
│  ───────────────────────────────────                                                │
│                                                                                     │
│          [Connect First] clicked                                                    │
│               │                                                                     │
│               ▼                                                                     │
│          CONNECT & ENGAGE panel shows:                                              │
│          • Contacts for this specific job                                           │
│          • Personalized message template                                            │
│          • Tips for Stripe                                                          │
│               │                                                                     │
│               ▼                                                                     │
│          Job card updates to: "💬 Networking in progress"                           │
│               │                                                                     │
│               ▼                                                                     │
│          Entry added to MY PIPELINE → Networking section                            │
│                                                                                     │
│                                                                                     │
│  STEP 4: User reaches out on LinkedIn                                               │
│  ────────────────────────────────────                                               │
│                                                                                     │
│          User copies message template                                               │
│               │                                                                     │
│               ▼                                                                     │
│          Sends connection request to Alex Kim (Eng Manager)                         │
│               │                                                                     │
│               ▼                                                                     │
│          Pipeline entry shows: "💬 Awaiting response"                               │
│                                                                                     │
│                                                                                     │
│  STEP 5: User also applies directly                                                 │
│  ──────────────────────────────────                                                 │
│                                                                                     │
│          User clicks [Apply & Track]                                                │
│               │                                                                     │
│               ▼                                                                     │
│          Intent capture modal → [Apply Directly]                                    │
│               │                                                                     │
│               ▼                                                                     │
│          External job site opens                                                    │
│          Toast: "Saved! Remind you to follow up in 3 days?"                         │
│               │                                                                     │
│               ▼                                                                     │
│          Entry added to MY PIPELINE → Applied section                               │
│                                                                                     │
│                                                                                     │
│  STEP 6: 3 days later - Follow-up reminder                                          │
│  ─────────────────────────────────────────                                          │
│                                                                                     │
│          MY PIPELINE shows: "⚠️ Time to follow up on Stripe application"            │
│               │                                                                     │
│               ▼                                                                     │
│          User clicks [Send Follow-Up]                                               │
│               │                                                                     │
│               ▼                                                                     │
│          CONNECT & ENGAGE shows follow-up message template                          │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Journey B: Tier B/C Company - Speculative Networking

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│               JOURNEY B: TIER B/C COMPANY (NO MATCHING JOBS)                        │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  STEP 1: User saves company they're interested in                                   │
│  ────────────────────────────────────────────────                                   │
│                                                                                     │
│          User finds Notion interesting in Chat/Browse                               │
│               │                                                                     │
│               │  [Save Company]                                                     │
│               ▼                                                                     │
│          Company appears in MY COMPANIES (Tier B - no matching jobs)                │
│                                                                                     │
│                                                                                     │
│  STEP 2: User sees "no matching jobs" but has options                               │
│  ─────────────────────────────────────────────────────                              │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────┐                        │
│  │  🏢 Notion                                   ⚠️ Tier B  │                        │
│  │                                                         │                        │
│  │  ⚠️ No jobs matching your profile right now             │                        │
│  │                                                         │                        │
│  │  [Connect Anyway]        [🔔 Save for Job Alerts]       │                        │
│  └─────────────────────────────────────────────────────────┘                        │
│                                                                                     │
│          NOT a dead end anymore! User has two paths forward.                        │
│                                                                                     │
│                                                                                     │
│  STEP 3a: User clicks [Connect Anyway]                                              │
│  ─────────────────────────────────────                                              │
│                                                                                     │
│          [Connect Anyway] clicked                                                   │
│               │                                                                     │
│               ▼                                                                     │
│          CONNECT & ENGAGE panel shows:                                              │
│          • "Speculative Networking" header                                          │
│          • People in user's field at Notion                                         │
│          • Speculative intro template (not job-specific)                            │
│               │                                                                     │
│               ▼                                                                     │
│          Entry added to MY PIPELINE → Networking section                            │
│          (Marked as "Company networking" not "Job networking")                      │
│                                                                                     │
│                                                                                     │
│  STEP 3b: User clicks [Save for Job Alerts]                                         │
│  ──────────────────────────────────────────                                         │
│                                                                                     │
│          [Save for Job Alerts] clicked                                              │
│               │                                                                     │
│               ▼                                                                     │
│          Alert configuration modal:                                                 │
│          "Notify me when Notion posts roles matching:"                              │
│          [x] Frontend Engineering                                                   │
│          [x] Product Management                                                     │
│          [ ] Any role                                                               │
│               │                                                                     │
│               ▼                                                                     │
│          Entry added to MY PIPELINE → Watching section                              │
│          "🔔 Alert set for Frontend roles at Notion"                                │
│                                                                                     │
│                                                                                     │
│  STEP 4: Later - Alert triggers when job opens                                      │
│  ─────────────────────────────────────────────                                      │
│                                                                                     │
│          New Frontend role posted at Notion                                         │
│               │                                                                     │
│               ▼                                                                     │
│          User receives notification:                                                │
│          "🔔 Notion just posted: Senior Frontend Engineer"                          │
│               │                                                                     │
│               ▼                                                                     │
│          Company card in MY COMPANIES updates:                                      │
│          Tier B → Tier A (now has matching job)                                     │
│          Job appears inline under company                                           │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. State Transitions

### Company Card States

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           COMPANY CARD STATE MACHINE                                │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│                              ┌─────────────────┐                                    │
│                              │     SAVED       │                                    │
│                              │   (Initial)     │                                    │
│                              └────────┬────────┘                                    │
│                                       │                                             │
│                    ┌──────────────────┼──────────────────┐                          │
│                    │                  │                  │                          │
│                    ▼                  ▼                  ▼                          │
│           ┌───────────────┐  ┌───────────────┐  ┌───────────────┐                   │
│           │   TIER A      │  │   TIER B      │  │   TIER C      │                   │
│           │ Has jobs      │  │ No match jobs │  │ Unverified    │                   │
│           └───────┬───────┘  └───────┬───────┘  └───────┬───────┘                   │
│                   │                  │                  │                           │
│          ┌────────┴────────┐         │                  │                           │
│          ▼                 ▼         ▼                  ▼                           │
│   ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────────┐                 │
│   │ NETWORKING  │  │  APPLYING   │  │     CONNECT ANYWAY or       │                 │
│   │ (job)       │  │  (job)      │  │     WATCHING (alert set)    │                 │
│   └─────────────┘  └─────────────┘  └─────────────────────────────┘                 │
│          │                 │                  │                                     │
│          └────────┬────────┘                  │                                     │
│                   ▼                           ▼                                     │
│           ┌───────────────┐           ┌───────────────┐                             │
│           │   PIPELINE    │           │   PIPELINE    │                             │
│           │  (tracking)   │           │  (watching)   │                             │
│           └───────────────┘           └───────────────┘                             │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Job Card States

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                             JOB CARD STATE MACHINE                                  │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│                              ┌─────────────────┐                                    │
│                              │    DEFAULT      │                                    │
│                              │  [Connect First]│                                    │
│                              │  [Apply & Track]│                                    │
│                              └────────┬────────┘                                    │
│                                       │                                             │
│                    ┌──────────────────┴──────────────────┐                          │
│                    │                                     │                          │
│                    ▼                                     ▼                          │
│           ┌───────────────────┐               ┌───────────────────┐                 │
│           │    NETWORKING     │               │     APPLYING      │                 │
│           │                   │               │                   │                 │
│           │ 💬 Networking     │               │ ✅ You're applying│                 │
│           │    in progress    │               │                   │                 │
│           │                   │               │ [Track Progress]  │                 │
│           │ [View Contacts]   │               │ [Follow Up Help]  │                 │
│           │ [Apply & Track]   │               │                   │                 │
│           └─────────┬─────────┘               └─────────┬─────────┘                 │
│                     │                                   │                           │
│                     │    User can do both!              │                           │
│                     └──────────────┬────────────────────┘                           │
│                                    │                                                │
│                                    ▼                                                │
│                          ┌───────────────────┐                                      │
│                          │ NETWORKING +      │                                      │
│                          │ APPLYING          │                                      │
│                          │                   │                                      │
│                          │ 💬✅ Both active  │                                      │
│                          │                   │                                      │
│                          │ [View Contacts]   │                                      │
│                          │ [Track Progress]  │                                      │
│                          └───────────────────┘                                      │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

### Pipeline Entry Lifecycle

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                         PIPELINE ENTRY LIFECYCLE                                    │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  APPLIED ENTRIES:                                                                   │
│  ─────────────────                                                                  │
│                                                                                     │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐      │
│  │ Applied  │───▶│ Waiting  │───▶│ Follow   │───▶│ Response │───▶│ Complete │      │
│  │          │    │ (1-3 d)  │    │ Up Due   │    │ Received │    │          │      │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘    └──────────┘      │
│       │                               │               │               │             │
│       │                               │               │               │             │
│       ▼                               ▼               ▼               ▼             │
│  Timestamps               ⚠️ Reminder        Track outcome      Archive or         │
│  logged                   shown in UI        (interview,        celebrate!         │
│                                              rejection)                            │
│                                                                                     │
│                                                                                     │
│  NETWORKING ENTRIES:                                                                │
│  ───────────────────                                                                │
│                                                                                     │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐      │
│  │ Outreach │───▶│ Awaiting │───▶│ In Conv- │───▶│ Meeting  │───▶│ Complete │      │
│  │ Sent     │    │ Response │    │ ersation │    │ Scheduled│    │          │      │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘    └──────────┘      │
│       │                               │               │               │             │
│       │                               │               │               │             │
│       ▼                               ▼               ▼               ▼             │
│  Log contact            Manual update        Add calendar        Mark success      │
│  reached out to         when they reply      event               or continue       │
│                                                                                     │
│                                                                                     │
│  WATCHING ENTRIES:                                                                  │
│  ─────────────────                                                                  │
│                                                                                     │
│  ┌──────────┐                   ┌──────────┐                                        │
│  │ Alert    │──── Job Opens ───▶│ Job      │───▶ (Becomes Applied/Networking)      │
│  │ Active   │                   │ Notified │                                        │
│  └──────────┘                   └──────────┘                                        │
│       │                                                                             │
│       │                                                                             │
│       ▼                                                                             │
│  Passive - just waiting                                                             │
│  for matching job                                                                   │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## Summary

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              ARCHITECTURE SUMMARY                                   │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  BEFORE (4 Panels):                                                                 │
│  ──────────────────                                                                 │
│  INTERESTED → JOBS → SHORTLIST → CONNECT & ENGAGE                                   │
│  • Sequential, forced flow                                                          │
│  • Tier B/C = dead end                                                              │
│  • No application tracking                                                          │
│                                                                                     │
│                                                                                     │
│  AFTER (2 Panels + Pipeline):                                                       │
│  ────────────────────────────                                                       │
│                                                                                     │
│  ┌─────────────────────────────────────────────────────────────────────────────┐   │
│  │                                                                             │   │
│  │  MY COMPANIES              CONNECT & ENGAGE           MY PIPELINE           │   │
│  │  (with inline jobs)        (networking guidance)      (separate view)       │   │
│  │                                                                             │   │
│  │  • All tiers have path     • Job-specific guidance    • Applied             │   │
│  │  • Jobs inline             • Company-specific         • Networking          │   │
│  │  • Dual CTAs               • Message templates        • Watching            │   │
│  │  • Connect + Apply         • Tips & events            • Follow-up reminders │   │
│  │                                                                             │   │
│  └─────────────────────────────────────────────────────────────────────────────┘   │
│                                                                                     │
│                                                                                     │
│  KEY IMPROVEMENTS:                                                                  │
│  ─────────────────                                                                  │
│  ✅ Tier B/C companies have path forward (Connect Anyway)                           │
│  ✅ Jobs inline = better context                                                    │
│  ✅ Dual CTAs = user chooses their strategy                                         │
│  ✅ Intent capture = track external applications                                    │
│  ✅ Pipeline view = never lose track                                                │
│  ✅ Follow-up reminders = higher success rate                                       │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

*Document created: January 2025*
*Version: 1.0*
