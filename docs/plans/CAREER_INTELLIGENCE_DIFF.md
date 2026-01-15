# Career Intelligence Matching System - Implementation Diff

**Document Date:** 2026-01-15
**Before Commit:** 77257aa (chore(tiering): complete 5-step dual-path consolidation)
**After Commit:** Current HEAD (Career Intelligence Matching System)

---

## Executive Summary

This document details the architectural transformation from a **point-based scoring system** to a **categorical eligibility class system** for company tiering. The change prevents semantic inflation where skills-only matches could falsely appear as role matches.

---

## 1. BEFORE: Point-Based Scoring System (Commit 77257aa)

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    OLD TIERING FLOW (77257aa)                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  User Profile                                                   │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────┐                    │
│  │         POINT-BASED SCORING             │                    │
│  │  ───────────────────────────────────    │                    │
│  │  role_match    = +1 point               │                    │
│  │  skills_match  = +1 point               │                    │
│  │  level_match   = +1 point               │                    │
│  │  location_match = +1 point              │                    │
│  │  visa_match    = +1 point               │                    │
│  └─────────────────────────────────────────┘                    │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────┐                    │
│  │         THRESHOLD CHECK                 │                    │
│  │  ───────────────────────────────────    │                    │
│  │  IF score >= 2:                         │                    │
│  │      job = "matching"                   │ ← SEMANTIC LIE!    │
│  │      company.tier = "A"                 │                    │
│  │  ELSE:                                  │                    │
│  │      company.tier = "B" or "C"          │                    │
│  └─────────────────────────────────────────┘                    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Tier Definitions (Old)

```python
# From commit 77257aa: backend/services/tiering/company_tiering_service.py

"""
Tier Definitions:
- Tier A: Verified company with >=1 matching job (score >= 2)
- Tier B: Verified company with jobs, but none match intent (score < 2)
- Tier C: Unverified prospect OR verified company with 0 jobs

Scoring: Point-based job matching (role +1, skills +1, level +1, location +1)
Threshold: Score >= 2 required for "matching" job
"""
```

### The Problem: Semantic Inflation

With the old point system, a job could reach the "matching" threshold WITHOUT matching the user's role:

```
EXAMPLE: User is a "Quality Engineer" with skills ["Python", "Selenium"]

Job: "Python Developer" (NOT a QA role)
  - role_match: 0 points (different role)
  - skills_match: +1 point (Python matches)
  - level_match: +1 point (same seniority)
  - location: +1 point (same city)

  TOTAL: 3 points >= 2 threshold

  RESULT: Job marked as "matching" → Company gets Tier A
  DISPLAY: "3 matching jobs" ← USER SEES THIS AS QA JOBS!
```

### Code Flow (Old)

```python
# Old scoring logic (commit 77257aa)

def _score_job_for_user(job, user_profile, search_context):
    """Score a single job based on point system."""
    score = 0

    # Role matching (+1)
    if _match_role_with_ontology(user_role, job_title):
        score += 1

    # Skills matching (+1) - PROBLEM: counted same as role!
    if _has_skill_overlap(job, user_skills, min_overlap=2):
        score += 1

    # Level matching (+1)
    if _is_level_compatible(user_level, job_level):
        score += 1

    # Location matching (+1)
    if job_location == user_location:
        score += 1

    return score  # Threshold: score >= 2 = "matching"
```

### UI Labels (Old)

```typescript
// Old TierBadge.tsx (before changes)

// Tier A - Vague label
label: `${count} matching jobs`  // ← Doesn't specify WHAT matches

// Tier B
label: 'Hiring, different roles'

// Tier C
label: 'Unverified'
```

---

## 2. AFTER: Eligibility Class System (Current)

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    NEW TIERING FLOW (Current)                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  User Profile                                                   │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────┐                    │
│  │      CATEGORICAL CLASSIFICATION          │                    │
│  │  ─────────────────────────────────────   │                    │
│  │                                          │                    │
│  │  Is job title = target_role?             │                    │
│  │      YES → MatchClass.ROLE               │ → Tier A           │
│  │      NO  ↓                               │                    │
│  │                                          │                    │
│  │  Does job need 2+ user skills?           │                    │
│  │      YES → MatchClass.SKILLS             │ → Tier B           │
│  │      NO  → MatchClass.NONE               │                    │
│  │                                          │                    │
│  └─────────────────────────────────────────┘                    │
│      │                                                          │
│      ▼                                                          │
│  ┌─────────────────────────────────────────┐                    │
│  │      COMPANY TIER ASSIGNMENT             │                    │
│  │  ─────────────────────────────────────   │                    │
│  │                                          │                    │
│  │  Has ROLE match jobs?                    │                    │
│  │      YES → Tier A "Jobs For You"         │                    │
│  │      NO  ↓                               │                    │
│  │                                          │                    │
│  │  Has SKILLS match jobs?                  │                    │
│  │      YES → Tier B "Jobs Using Skills"    │                    │
│  │      NO  ↓                               │                    │
│  │                                          │                    │
│  │  Industry adjacent?                      │                    │
│  │      YES → Tier C "Companies to Explore" │                    │
│  │      NO  → Not shown                     │                    │
│  │                                          │                    │
│  └─────────────────────────────────────────┘                    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Key Code Changes

#### MatchClass Enum (NEW)

```python
# backend/services/tiering/company_tiering_service.py (Current)

class MatchClass(Enum):
    """
    Categorical JOB-LEVEL match classification.

    GPT 5.2 INVARIANT: job.match_class is categorical truth: ROLE | SKILLS | NONE
    Industry relevance is COMPANY-LEVEL, not job-level.

    INVARIANT: A job is ONE class. Period. Never multiple.
    """
    ROLE = "role"           # Job title matches user's target_role via ontology
    SKILLS = "skills"       # Job requires 2+ of user's skills, different role
    NONE = "none"           # No match - job doesn't contribute to tier
```

#### Classification Functions (NEW)

```python
def is_role_match(job_title: str, target_role: str, thread_id: str = "unknown") -> bool:
    """
    Determine if job title matches user's target role via ontology.

    This is the CATEGORICAL gate for Tier A. A job either IS or ISN'T a role match.
    No partial matches, no "close enough" - binary truth.
    """
    if not job_title or not target_role:
        return False
    return _match_role_with_ontology(target_role, job_title, thread_id)


def is_skills_match(job: Dict, user_skills: List[str], min_overlap: int = 2) -> bool:
    """
    Determine if job requires user's skills (but isn't a role match).

    IMPORTANT: Only called for jobs that FAILED is_role_match().
    Skills-only matches are explicitly Tier B, never Tier A.
    """
    # ... implementation


def classify_job(job, target_role, user_skills, thread_id) -> Tuple[MatchClass, str]:
    """
    Classify a single job into exactly ONE eligibility class.

    INVARIANT: Returns ONE class. The order of checks enforces priority:
    1. Role match → CLASS A (Tier A)
    2. Skills match → CLASS B (Tier B)
    3. Otherwise → CLASS NONE (not shown)
    """
    job_title = job.get("title", "")

    # PRIORITY 1: Role match (Tier A)
    if target_role and is_role_match(job_title, target_role, thread_id):
        return MatchClass.ROLE, f"Matches your target role: {target_role}"

    # PRIORITY 2: Skills match (Tier B) - only if NOT role match
    if is_skills_match(job, user_skills):
        matched_skills = _get_matched_skills(job, user_skills)
        return MatchClass.SKILLS, f"Uses your skills: {', '.join(matched_skills[:3])}"

    # No match
    return MatchClass.NONE, "No match"
```

#### New Response Fields

```python
# Company response now includes:
{
    "tier": "A",
    "tier_reason": "2 jobs for Quality Engineers",  # Honest label
    "role_match_job_count": 2,                      # Explicit counts
    "skills_match_job_count": 5,
    "jobs_by_class": {
        "A": [{"title": "QA Engineer"}, ...],       # Role matches
        "B": [{"title": "Python Dev"}, ...]         # Skills matches
    }
}
```

### UI Labels (New)

```typescript
// TierBadge.tsx (Current)

// Tier A - Honest label mentioning ROLE
label: tier_reason || `${count} role match${count !== 1 ? 'es' : ''}`
// Example: "2 jobs for Quality Engineers"

// Tier B - Honest label mentioning SKILLS
label: tier_reason || `${skillsCount} using your skills`
// Example: "5 jobs using Python, Selenium"

// Tier C - Career intelligence
label: tier_reason || 'Company to explore'
// Example: "Adjacent to EV Charging"
```

---

## 3. Comparison: Why This Is Better

### The Semantic Lie Problem - SOLVED

```
BEFORE (Point Scoring):
─────────────────────────────────────────────────────
User: Quality Engineer with Python, Selenium skills

Company X jobs:
  - Python Developer (score: 3) → "matching" ← LIE!
  - Backend Engineer (score: 2) → "matching" ← LIE!

Company tier: A
Label: "2 matching jobs"
User thinks: "2 QA jobs!"
Reality: ZERO QA jobs


AFTER (Eligibility Classes):
─────────────────────────────────────────────────────
User: Quality Engineer with Python, Selenium skills

Company X jobs:
  - Python Developer → MatchClass.SKILLS (not role match)
  - Backend Engineer → MatchClass.SKILLS (not role match)

Company tier: B (no ROLE matches, only SKILLS matches)
Label: "2 jobs using Python, Selenium"
User thinks: "Python jobs, not QA roles - got it"
Reality: Exactly what the label says
```

### Architectural Comparison

| Aspect | Before (77257aa) | After (Current) |
|--------|-----------------|-----------------|
| **Scoring** | Additive points (role + skills + level...) | Categorical classes (ROLE \| SKILLS \| NONE) |
| **Threshold** | score >= 2 = "matching" | No threshold - class determines tier directly |
| **Inflation Risk** | HIGH - skills alone could reach Tier A | NONE - skills-only = Tier B always |
| **Labels** | Vague ("3 matching jobs") | Honest ("3 jobs for QA Engineers") |
| **Industry** | Not considered | Company-level Tier C via ontology |
| **Transparency** | None | Profile fallback tracked and surfaced |

### Data Flow Comparison

```
BEFORE:
User Query → Extract → Score Jobs (points) → Threshold → Tier A/B/C → Vague Label

AFTER:
User Query → Extract → Classify Jobs (categorical) → Tier from Class → Honest Label
                            │
                            ▼
                     ┌──────────────┐
                     │ is_role_match? │
                     │   YES → ROLE   │ → Tier A "Jobs for [role]"
                     │   NO  ↓        │
                     │ is_skills_match?│
                     │   YES → SKILLS │ → Tier B "Jobs using [skills]"
                     │   NO  → NONE   │
                     └──────────────┘
```

---

## 4. Industry Reality Check

Our new system aligns with **internal talent intelligence platforms** (Eightfold, Gloat), not public job boards (LinkedIn, Indeed).

### What Public Job Boards Do (LinkedIn, Indeed)

| Platform | Approach | Limitation |
|----------|----------|------------|
| **LinkedIn** | [Keyword + skill matching with weighted relevance scoring](https://engineering.linkedin.com/blog/2022/improving-job-matching-with-machine-learned-activity-features-). Skills are "probably the most heavily weighted factor." | Role and skills conflated. "A candidate with less experience but the right phrasing might be ranked higher." |
| **Indeed** | [AI-driven recommendation engine analyzing profile, preferences, and search history](https://www.mokahr.io/myblog/job-matching-algorithms/). Uses keyword and semantic matching. | Career advice bolted on later. "73 matching jobs" without specifying match type. |
| **General** | Boolean filters + weak relevance scoring. Score >= threshold = "match". | No distinction between "fits your role" vs "uses your skills" |

**Source**: [LinkedIn's AI Matching Algorithms](https://www.sifars.com/en/blog/linkedin-ai-matching-algorithm/), [AI-Powered Resume Screening](https://tiffanyperkinsmunn.com/job-matching/)

### What Internal Talent Intelligence Tools Do (Eightfold, Gloat)

| Platform | Approach | Our Alignment |
|----------|----------|---------------|
| **Eightfold AI** | [Skills-based architecture with 38,000+ skill ontology](https://eightfold.ai/engineering-blog/ai-powered-talent-matching-the-tech-behind-smarter-and-fairer-hiring/). Maps skills not just job titles. Explicit separation of fit vs potential. | ✅ We use ontology for role matching |
| **Gloat** | [AI-powered Workforce Graph with person-centric approach](https://gloat.com/blog/ai-enabled-skills-management/). Focus on individual skills and aspirations. Career pathing based on skills adjacency. | ✅ We separate role fit (Tier A) from skills potential (Tier B) |
| **Both** | Role taxonomy + skill adjacency graphs. Opportunity classification. Career intelligence native to the platform. | ✅ Our Tier C = career intelligence |

**Source**: [Eightfold Talent Intelligence Platform](https://eightfold.ai/products/), [Gloat Talent Marketplace](https://gloat.com/platform/the-talent-marketplace/), [The Rise of Talent Intelligence Platforms](https://eightfold.ai/learn/joshbersin-the-rise-of-the-talent-intelligence-platform/)

### Key Differentiators

```
┌─────────────────────────────────────────────────────────────────┐
│                    INDUSTRY POSITIONING                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  PUBLIC JOB BOARDS          INTERNAL TALENT INTELLIGENCE        │
│  (LinkedIn, Indeed)         (Eightfold, Gloat, OUR SYSTEM)      │
│  ─────────────────          ──────────────────────────────      │
│                                                                 │
│  Boolean filters            Role taxonomy                       │
│  + weak relevance           + skill adjacency graphs            │
│                                                                 │
│  Role & skills              Hard semantic boundaries            │
│  conflated                  (role ≠ skills)                     │
│                                                                 │
│  Career advice              Career intelligence                 │
│  bolted on later            native to Tier C                    │
│                                                                 │
│  "73 matching jobs"         "2 QA roles, 5 Python jobs"         │
│  (noise)                    (truth)                             │
│                                                                 │
│  Question answered:         Question answered:                  │
│  "Can this person apply?"   "Where is this person advantaged?"  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Research Validation

According to [Gloat's research](https://gloat.com/blog/career-path-visibility/):
> "Skills-based organizations are 45% more likely to improve employee retention. The reason is simple: employees can see career paths they never knew existed."

This validates our Tier B and Tier C approach - showing users where their skills transfer (Tier B) and what companies are worth exploring (Tier C) even without direct role matches.

---

## 5. Files Changed

| File | Change Type | Description |
|------|-------------|-------------|
| `backend/services/tiering/company_tiering_service.py` | **MAJOR** | Added MatchClass enum, is_role_match(), is_skills_match(), classify_job(). Removed point scoring. |
| `backend/services/intelligence/career_intelligence_service.py` | **NEW** | Industry adjacency via ontology for Tier C |
| `backend/services/search/core_search_service.py` | **MODIFIED** | Added profile_fallback_used, profile_fallback_fields |
| `backend/graph/workflow/nodes/execute_search.py` | **MODIFIED** | Propagates profile fallback metadata |
| `backend/graph/workflow/nodes/generate_response.py` | **MODIFIED** | Includes profile fallback in response_metadata |
| `backend/services/user/browse_service.py` | **MODIFIED** | Added role_match_job_count, skills_match_job_count, jobs_by_class |
| `frontend/components/opportunities/TierBadge.tsx` | **MODIFIED** | Honest labels, Tier C blue styling |
| `backend/tests/validation/test_career_intelligence_invariants.py` | **NEW** | 18 invariant tests |

---

## 6. Invariant Tests

18 tests guard against regression:

```
TestMatchClassInvariants
├── test_match_class_is_categorical         # ROLE | SKILLS | NONE only
├── test_classify_job_returns_exactly_one_class
├── test_classify_job_role_match_priority   # Role > Skills
└── test_classify_job_skills_only_never_role # CRITICAL

TestTierAInvariants
├── test_tier_a_requires_role_match
└── test_tier_a_with_role_matches

TestTierBInvariants
├── test_tier_b_has_zero_role_matches
└── test_tier_b_has_skills_matches

TestTierCInvariants
└── test_tier_c_has_zero_role_and_skills_matches

TestTierLabelInvariants
├── test_tier_a_label_mentions_role
└── test_tier_b_label_mentions_skills

TestSemanticLiesPrevention
├── test_no_score_can_make_skills_tier_a    # CRITICAL
└── test_matching_job_count_reflects_reality

TestRoleMatchingSemantics
├── test_role_match_uses_ontology
└── test_role_match_false_for_different_roles

TestSkillsMatchingSemantics
├── test_skills_match_requires_minimum_overlap
├── test_skills_match_fails_with_insufficient_overlap
└── test_skills_match_case_insensitive
```

---

## 7. Summary

| Metric | Before | After |
|--------|--------|-------|
| **Semantic Accuracy** | Low (skills could inflate to Tier A) | High (categorical classes) |
| **User Trust** | Low (vague labels) | High (honest labels) |
| **Industry Alignment** | Job boards (quantity over quality) | Talent intelligence (fit vs potential) |
| **Maintainability** | Hard (threshold tuning) | Easy (categorical logic) |
| **Test Coverage** | Basic | 18 invariant tests |

---

## Sources

- [Eightfold AI Talent Intelligence Platform](https://eightfold.ai/products/)
- [Eightfold AI-Powered Talent Matching](https://eightfold.ai/engineering-blog/ai-powered-talent-matching-the-tech-behind-smarter-and-fairer-hiring/)
- [Gloat Talent Marketplace](https://gloat.com/platform/the-talent-marketplace/)
- [Gloat AI-Enabled Skills Management](https://gloat.com/blog/ai-enabled-skills-management/)
- [LinkedIn AI Matching Algorithms](https://www.sifars.com/en/blog/linkedin-ai-matching-algorithm/)
- [LinkedIn Job Matching Engineering Blog](https://engineering.linkedin.com/blog/2022/improving-job-matching-with-machine-learned-activity-features-)
- [Job Matching Algorithms: How AI Is Transforming Talent Acquisition](https://www.mokahr.io/myblog/job-matching-algorithms/)
- [AI-Powered Resume Screening & Job Matching](https://tiffanyperkinsmunn.com/job-matching/)
- [Top Talent Intelligence Platforms 2026](https://www.metaview.ai/resources/blog/talent-intelligence-platforms)
