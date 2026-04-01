# Conversational Profiling Plan

**Date:** 2026-01-16
**Status:** Future Phase (after Hard Constraint Filtering + Discovery Intelligence)
**Inspired By:** Akira & Arika, MeetDex (Dex), Eightfold AI

---

## The Problem

**Our profiles are shallow. Static forms capture WHAT, not WHY.**

```
Current profile collection:
┌─────────────────────────────────────────────────────────────────┐
│  Target Role: [_______________]                                 │
│  Skills: [_______________]                                      │
│  Location: [_______________]                                    │
│  Level: [Dropdown ▼]                                            │
│                                                                 │
│  [Save Profile]                                                 │
└─────────────────────────────────────────────────────────────────┘

What we get:
  • Role: "Software Engineer"
  • Skills: "Python, React, AWS"
  • Location: "Amsterdam"
  • Level: "Mid"

What we're missing:
  • Why are they looking?
  • What environment do they thrive in?
  • What made them leave their last role?
  • What are they optimizing for? (growth? stability? money? mission?)
  • What's their working style? (autonomous? collaborative?)
```

---

## Why This Matters

**46% of new hires fail or quit within 18 months.**

The root cause: Poor alignment on culture, behaviors, and expectations.

Skills matching gets you hired. Motivation matching keeps you there.

```
LinkedIn/Indeed:
  "You have Python" + "Job needs Python" = Match ✅

  Result: Hired, but quits in 8 months because:
    - Culture was wrong
    - Manager style didn't fit
    - Growth path didn't exist
    - Work-life balance was lie

Our opportunity:
  Match on alignment, not just capability.
```

---

## What Conversational Profiling Is

Instead of forms, we have a conversation that builds a rich profile.

```
┌─────────────────────────────────────────────────────────────────┐
│  CONVERSATIONAL PROFILING (15-20 minutes)                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  🤖 "Tell me about your current role. What do you actually     │
│      do day-to-day?"                                            │
│                                                                 │
│  👤 "I'm a backend engineer at a fintech startup. I mostly     │
│      work on payment processing systems, some DevOps..."        │
│                                                                 │
│  🤖 "What parts of that work energize you? And what parts      │
│      feel like a slog?"                                         │
│                                                                 │
│  👤 "I love solving complex distributed systems problems.       │
│      But I'm tired of the constant firefighting and lack of    │
│      planning..."                                               │
│                                                                 │
│  🤖 "So you'd thrive in a more structured environment with     │
│      room for deep technical work. Is that right?"              │
│                                                                 │
│  👤 "Exactly."                                                  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

Profile extracted:
  • Skills: distributed systems, payment processing, DevOps (INFERRED)
  • Motivation: technical depth, complex problems
  • Anti-pattern: firefighting, chaos, no planning
  • Environment fit: structured, engineering-led
  • Energy source: solving hard problems
```

---

## The Three Layers of Profile

### Layer 1: WHAT (Current - Forms)
```
• Role
• Skills
• Location
• Level
• Language
```

### Layer 2: WHY (NEW - Conversational)
```
• Why are you looking?
• What are you optimizing for?
• What made you leave your last role?
• What does success look like in 2 years?
```

### Layer 3: HOW (NEW - Conversational)
```
• What environment do you thrive in?
• How do you like to work? (autonomous vs collaborative)
• What management style works for you?
• What's your relationship with risk/stability?
```

---

## Key Questions to Ask

### Motivation Questions
| Question | What It Reveals |
|----------|-----------------|
| "Why are you looking for a new role?" | Push factors (what they're running from) |
| "What would make you excited to go to work?" | Pull factors (what they're running toward) |
| "What does success look like in 2 years?" | Career trajectory / ambition level |
| "What's the one thing your next role MUST have?" | Non-negotiables |

### Environment Questions
| Question | What It Reveals |
|----------|-----------------|
| "Describe your ideal workday" | Work style preferences |
| "Do you prefer deep focus or high collaboration?" | Introvert/extrovert fit |
| "How do you feel about ambiguity vs structure?" | Startup vs enterprise fit |
| "What management style brings out your best?" | Leadership compatibility |

### Anti-Pattern Questions
| Question | What It Reveals |
|----------|-----------------|
| "What frustrated you most about your last role?" | Deal-breakers |
| "What kind of company would you never work for?" | Values / red flags |
| "When have you felt most drained at work?" | Energy drains to avoid |

### Skills Inference Questions
| Question | What It Reveals |
|----------|-----------------|
| "Walk me through a project you're proud of" | Actual skills used (not just listed) |
| "What do colleagues come to you for help with?" | Hidden strengths |
| "What tools do you use daily?" | Technical environment |

---

## How It Integrates with Current System

```
┌─────────────────────────────────────────────────────────────────┐
│  CURRENT FLOW                                                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  User fills form → Profile saved → Matching → Results          │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  NEW FLOW (with Conversational Profiling)                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ONBOARDING                                                     │
│  ───────────                                                    │
│  User signs up                                                  │
│       │                                                         │
│       ▼                                                         │
│  "Want to do a quick 15-min profile interview?"                │
│       │                                                         │
│       ├─── Yes ──→ Conversational Profiling ──→ Rich Profile   │
│       │                                                         │
│       └─── No ───→ Basic Form ──→ Shallow Profile              │
│                                                                 │
│                                                                 │
│  MATCHING (enhanced)                                            │
│  ────────────────────                                           │
│  Rich Profile includes:                                         │
│    • WHAT: role, skills, location (same as before)             │
│    • WHY: motivations, goals, non-negotiables (NEW)            │
│    • HOW: environment fit, work style (NEW)                    │
│                                                                 │
│                                                                 │
│  COMPANY CARDS (enhanced)                                       │
│  ─────────────────────────                                      │
│  "Why you'd fit" now includes:                                 │
│    • Skills match (same as before)                             │
│    • Motivation alignment (NEW)                                │
│    • Environment fit (NEW)                                     │
│                                                                 │
│  Example:                                                       │
│    "Good technical fit. Their engineering-led culture          │
│     matches your preference for structured, deep work.         │
│     Growth path exists for Staff Engineer in 2 years."         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Profile Data Model (Extended)

```python
class EnrichedProfile:
    # Layer 1: WHAT (existing)
    target_role: str
    skills: List[str]
    location: str
    level: str
    language: str

    # Layer 2: WHY (new - conversational)
    motivation: Motivation
    career_goals: CareerGoals
    non_negotiables: List[str]

    # Layer 3: HOW (new - conversational)
    environment_fit: EnvironmentFit
    work_style: WorkStyle
    anti_patterns: List[str]


@dataclass
class Motivation:
    push_factors: List[str]      # "Tired of firefighting"
    pull_factors: List[str]      # "Want technical depth"
    optimizing_for: str          # "growth" | "stability" | "money" | "mission"


@dataclass
class CareerGoals:
    two_year_goal: str           # "Staff Engineer"
    success_definition: str      # "Leading a platform team"
    must_have: str               # "Remote work"


@dataclass
class EnvironmentFit:
    structure_preference: str    # "structured" | "ambiguous" | "flexible"
    collaboration_level: str     # "high" | "moderate" | "autonomous"
    company_stage: str           # "startup" | "scaleup" | "enterprise"
    management_style: str        # "hands-off" | "coaching" | "directive"


@dataclass
class WorkStyle:
    energy_sources: List[str]    # ["solving hard problems", "mentoring"]
    energy_drains: List[str]     # ["meetings", "context switching"]
    communication_pref: str      # "async" | "sync" | "mixed"
```

---

## How Matching Changes

### Current Matching
```python
def match_company(user, company):
    score = 0
    score += role_match(user.role, company.jobs)
    score += skills_match(user.skills, company.jobs)
    score += location_match(user.location, company.location)
    return score
```

### Enhanced Matching (with Conversational Profile)
```python
def match_company(user, company):
    # Layer 1: WHAT (same as before)
    capability_score = (
        role_match(user.role, company.jobs) +
        skills_match(user.skills, company.jobs) +
        location_match(user.location, company.location)
    )

    # Layer 2: WHY (new)
    motivation_score = (
        goal_alignment(user.career_goals, company.growth_paths) +
        value_alignment(user.non_negotiables, company.culture)
    )

    # Layer 3: HOW (new)
    fit_score = (
        environment_match(user.environment_fit, company.culture) +
        anti_pattern_check(user.anti_patterns, company.signals)
    )

    return {
        "capability": capability_score,  # Can they do it?
        "motivation": motivation_score,  # Will they want it?
        "fit": fit_score                 # Will they thrive?
    }
```

---

## Company Card Enhancement

### Current
```
┌─────────────────────────────────────────────────────────────────┐
│  Acme Corp                                             Tier A   │
├─────────────────────────────────────────────────────────────────┤
│  3 QA Engineer jobs                                             │
│                                                                 │
│  Why you'd fit:                                                 │
│  Your testing automation skills match their needs.              │
│                                                                 │
│  How to position:                                               │
│  Emphasize your CI/CD experience.                               │
└─────────────────────────────────────────────────────────────────┘
```

### Enhanced (with Conversational Profile)
```
┌─────────────────────────────────────────────────────────────────┐
│  Acme Corp                                             Tier A   │
├─────────────────────────────────────────────────────────────────┤
│  3 QA Engineer jobs                                             │
│                                                                 │
│  Why you'd fit:                                                 │
│  ✅ Skills: Testing automation, CI/CD match their stack        │
│  ✅ Motivation: They have a clear Staff Engineer path (your    │
│     2-year goal)                                                │
│  ✅ Environment: Engineering-led, structured planning cycles   │
│     (matches your preference for deep work over firefighting)  │
│                                                                 │
│  ⚠️ Watch out:                                                  │
│  They're in hypergrowth mode — some chaos is inevitable.       │
│  Not ideal for your "no firefighting" preference.              │
│                                                                 │
│  How to position:                                               │
│  Lead with your systems thinking. Mention your interest in     │
│  the Staff track in the first conversation.                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Implementation Approach

### Phase 1: Conversational Engine
```
backend/services/profiling/conversation_engine.py (NEW)
```

- LLM-driven conversation flow
- Structured extraction from responses
- Profile enrichment from conversation

### Phase 2: Profile Extension
```
backend/models/enriched_profile.py (NEW)
```

- Extended profile schema (WHY + HOW layers)
- Migration for existing profiles
- Backward compatibility

### Phase 3: Matching Enhancement
```
backend/services/matching/motivation_matcher.py (NEW)
```

- Motivation alignment scoring
- Environment fit scoring
- Anti-pattern detection

### Phase 4: UI Integration
```
frontend/components/profiling/ConversationalOnboarding.tsx (NEW)
```

- Chat interface for profile interview
- Optional (user can skip to forms)
- Progress indicator

---

## What We're NOT Doing

| Approach | Why Not |
|----------|---------|
| Voice-only (like Dex) | Adds complexity, chat is sufficient for MVP |
| Mandatory conversation | Some users prefer forms, don't force |
| Real-time job matching during conversation | Scope creep, do after profile is built |
| Personality tests | Too formal, conversation is more natural |
| Behavioral scoring | Too black-box, stick to explainable signals |

---

## Success Metrics

| Metric | Current | Target |
|--------|---------|--------|
| Profile completion rate | ~40% | 70%+ |
| Fields filled per profile | 5-6 | 15+ |
| "Why you'd fit" usefulness rating | Unknown | 4+/5 |
| Time to first meaningful match | Unknown | < 20 min |

---

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Users won't do 15-min interview | Make it optional, show value upfront |
| LLM extracts wrong information | Show extracted profile, let user edit |
| Conversation feels robotic | Use natural language, not survey style |
| Privacy concerns about motivations | Clear data usage policy, user controls |

---

## Timeline Position

```
PHASE 1 (NOW)
├── Hard Constraint Filtering
└── Discovery Intelligence

PHASE 2 (NEXT) ← THIS PLAN
└── Conversational Profiling

PHASE 3 (LATER)
├── Skills Inference from Work History
└── Active Coaching / Interview Prep
```

---

## Related Plans

- **HARD_CONSTRAINT_FILTERING_PLAN.md** - Fact-based filtering (prerequisite)
- **DISCOVERY_INTELLIGENCE_PLAN.md** - Industry/role suggestions (prerequisite)
- **Future: SKILLS_INFERENCE_PLAN.md** - Auto-extract skills from experience

---

## Open Questions

1. **Voice vs Chat:** Start with chat only, or offer both?
2. **Conversation Length:** 15 min optimal? Or shorter with follow-ups?
3. **Company Data:** Do we have enough culture signals to match against?
4. **Progressive Enrichment:** Can conversation happen over multiple sessions?

---

## Summary

> **Conversational profiling transforms shallow form data into rich understanding of WHO the user is, not just WHAT they can do.**

Current: "You have Python skills, here are Python jobs"

Enhanced: "You want technical depth without chaos, here's an engineering-led company with a Staff Engineer path that matches your 2-year goal"

This is how we solve the "46% fail within 18 months" problem.
