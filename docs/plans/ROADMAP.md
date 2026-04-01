# Career Intelligence Roadmap

**Date:** 2026-01-16
**Status:** Active

---

## Vision

Build a **career intelligence system** that:
1. Shows only what's possible (no lies)
2. Suggests paths users didn't know existed (discovery)
3. Matches on alignment, not just capability (motivation fit)

**Differentiator:** We're not a job board. We're a career advisor.

---

## Phase Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 1: TRUTH (Current)                                                   │
│  ─────────────────────────                                                  │
│  "Don't show impossible things, don't hide uncertain things"                │
│                                                                             │
│  ├── Hard Constraint Filtering                         [IN PROGRESS]        │
│  │   • Remove impossible jobs (language, level, location)                  │
│  │   • Flag uncertainty (don't hide)                                       │
│  │                                                                          │
│  └── Career Intelligence Matching                      [COMPLETE]           │
│      • Categorical classification (ROLE | SKILLS | NONE)                   │
│      • Honest tiering (A | B | C)                                          │
│      • No semantic lies                                                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 2: DISCOVERY (Next)                                                  │
│  ─────────────────────────                                                  │
│  "Tell users what to search, not just show what they searched"              │
│                                                                             │
│  └── Discovery Intelligence                            [PLANNED]            │
│      • Proactive industry/role suggestions                                 │
│      • "Where are you undervalued?"                                        │
│      • Hidden career paths from ontology                                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 3: UNDERSTANDING (Future)                                            │
│  ───────────────────────────────                                            │
│  "Match on alignment, not just capability"                                  │
│                                                                             │
│  └── Conversational Profiling                          [FUTURE]             │
│      • WHY: Motivations, goals, non-negotiables                            │
│      • HOW: Environment fit, work style                                    │
│      • Solve "46% fail within 18 months" problem                           │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  PHASE 4: INTELLIGENCE (Later)                                              │
│  ─────────────────────────────                                              │
│  "Know more about users than they know themselves"                          │
│                                                                             │
│  ├── Skills Inference                                  [FUTURE]             │
│  │   • Extract skills from work history                                    │
│  │   • "You worked at SpaceX" → infer aerospace skills                     │
│  │                                                                          │
│  └── Active Coaching                                   [FUTURE]             │
│      • Interview preparation                                               │
│      • Compensation benchmarks                                             │
│      • Application strategy                                                │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Phase 1: Truth (Current Focus)

**Goal:** Establish trust by never showing impossible things.

### Hard Constraint Filtering
**Status:** In Progress
**Plan:** [HARD_CONSTRAINT_FILTERING_PLAN.md](./HARD_CONSTRAINT_FILTERING_PLAN.md)

| Dimension | Filter? | Flag? | Explain? |
|-----------|---------|-------|----------|
| Language (explicit) | ✅ | ✅ | ✅ |
| Location (onsite) | ✅ | ✅ | ✅ |
| Level | ✅ | - | ✅ |
| Remote ambiguity | ❌ | ✅ | ✅ |
| Salary | ❌ | ⚠️ | ✅ |
| Visa | ❌ | ⚠️ | ✅ |
| Culture/Personality | ❌ | ❌ | ✅ |

**Key Principle:** Filter only what is TRULY impossible. Explain uncertainty, don't hide it.

### Career Intelligence Matching
**Status:** Complete (commit 1b21df2)
**Tests:** [test_career_intelligence_invariants.py](../../backend/tests/validation/test_career_intelligence_invariants.py)

- Categorical classification (ROLE | SKILLS | NONE)
- Honest tiering (Tier A = role match, Tier B = skills match, Tier C = industry adjacent)
- No semantic inflation (skills-only ≠ Tier A)

---

## Phase 2: Discovery (Next)

**Goal:** Differentiate from LinkedIn by suggesting paths users didn't search for.

### Discovery Intelligence
**Status:** Planned
**Plan:** [DISCOVERY_INTELLIGENCE_PLAN.md](./DISCOVERY_INTELLIGENCE_PLAN.md)

```
User searches: "Aerospace companies"

LinkedIn: Here are aerospace companies

Us: Here are aerospace companies, AND:
    💡 "Your profile is also valued in: Robotics, Wind Energy, Oil & Gas"
```

**Key Question:** Not "where can you work?" but "where are you UNDERVALUED?"

**Deliverables:**
- Discovery Service (compute_discovery_paths)
- Discovery Banner (/browse)
- Discovery Response (/chat)

---

## Phase 3: Understanding (Future)

**Goal:** Match on motivation and fit, not just capability.

### Conversational Profiling
**Status:** Future
**Plan:** [CONVERSATIONAL_PROFILING_PLAN.md](./CONVERSATIONAL_PROFILING_PLAN.md)

```
Current: Forms capture WHAT (role, skills, location)
Future: Conversation captures WHY + HOW

WHY:
  • Why are you looking?
  • What are you optimizing for?
  • What's your 2-year goal?

HOW:
  • What environment do you thrive in?
  • What management style works for you?
  • What drains your energy?
```

**Problem Solved:** 46% of new hires fail within 18 months due to poor alignment.

**Inspiration:** Akira & Arika, MeetDex (Dex), Eightfold AI

---

## Phase 4: Intelligence (Later)

**Goal:** Know more about users than they know themselves.

### Skills Inference
**Status:** Future
**Plan:** To be created

```
User says: "I worked at SpaceX for 3 years"

Current: "What skills do you have?" (user must list)

Future: Infer MATLAB, control systems, testing, aerospace, etc.
        from work history + company + role
```

### Active Coaching
**Status:** Future
**Plan:** To be created

- Interview preparation guidance
- Compensation benchmarks by role/location
- Application strategy ("apply here first, then here")
- Offer negotiation tips

---

## What We're NOT Building

| Feature | Why Not |
|---------|---------|
| Interview recording/transcription | Different product (Metaview does this) |
| Employer-side profiles | Requires employer engagement, hard to bootstrap |
| Personality tests | Too formal, conversation is more natural |
| Composite scoring algorithms | Creates black boxes, violates explainability |
| Real-time job aggregation | Different infrastructure, not core value prop |

---

## Plan Index

| Plan | Phase | Status | Purpose |
|------|-------|--------|---------|
| [HARD_CONSTRAINT_FILTERING_PLAN.md](./HARD_CONSTRAINT_FILTERING_PLAN.md) | 1 | In Progress | Remove impossible jobs, flag uncertainty |
| [DISCOVERY_INTELLIGENCE_PLAN.md](./DISCOVERY_INTELLIGENCE_PLAN.md) | 2 | Planned | Suggest paths users didn't search for |
| [CONVERSATIONAL_PROFILING_PLAN.md](./CONVERSATIONAL_PROFILING_PLAN.md) | 3 | Future | Capture motivations and fit |
| [CAREER_INTELLIGENCE_DIFF.md](./CAREER_INTELLIGENCE_DIFF.md) | 1 | Reference | Documents classification system changes |

---

## Success Metrics (North Stars)

| Metric | Current | Phase 1 | Phase 2 | Phase 3 |
|--------|---------|---------|---------|---------|
| Impossible jobs shown | Unknown | 0% | 0% | 0% |
| Users exploring new industries | Low | Low | 30%+ | 40%+ |
| Profile depth (fields filled) | 5-6 | 5-6 | 5-6 | 15+ |
| Match quality (user rating) | Unknown | 3.5/5 | 4/5 | 4.5/5 |

---

## Guiding Principles

1. **Truth over convenience** - Never show impossible things to inflate results
2. **Explain uncertainty** - Flag unknowns, don't hide them
3. **Discovery over matching** - Tell users what to search, not just show results
4. **Alignment over capability** - Motivation fit matters as much as skills
5. **Explainability over optimization** - Users should understand why they see what they see

---

## Competitive Positioning

| Competitor | Their Focus | Our Differentiator |
|------------|-------------|-------------------|
| LinkedIn | Volume, network | Discovery + truth |
| Indeed | Aggregation, search | Matching intelligence |
| Eightfold AI | Enterprise HR, internal mobility | Consumer-first, career paths |
| Akira & Arika | Conversational matching | Discovery + hard constraints |
| MeetDex | Motivation matching | Broader than just motivation |

**Our unique position:** Discovery engine with honest constraints.

Not just "here are jobs you can do" but "here's where you should look that you didn't know about."
