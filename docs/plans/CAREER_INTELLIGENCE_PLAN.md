# Career Intelligence Matching System - Implementation Plan

## Philosophical Shift

**Old question:** "Can this person apply to this job?"
**New question:** "Where is this person advantaged?"

This is not a job search system.
This is a **career decision support system**.

---

## Architectural Shift (GPT 5.2 Validated)

**Old thinking:** Weights and thresholds determine "match strength"
**New thinking:** Eligibility classes determine "opportunity type"

Key principles:
1. **Role, skills, industry = eligibility classes**, not weighted scores
2. **Tiers = opportunity types**, not match strength
3. **Skills-only matches ≠ role matches** - never pretend they're the same
4. **Career intelligence feeds Tier C** (exploration), not Tier A (direct fit)
5. **/browse = career-truth mode**, /chat = exploration mode with transparency

### Critical Invariant (GPT 5.2 Recommendation)

```
match_class = job-level TRUTH (ROLE | SKILLS | INDUSTRY)
tier        = company-level SUMMARY (highest present class)

company.tier = highest_present_class(company.jobs[].match_class)
```

This separation prevents:
- Inflation
- Confusion
- Semantic lies like "kind of a role match"

---

## New Tier Definitions

### Tier A: "Jobs For You" (Role Match)
```
Definition: Company has jobs matching your TARGET ROLE

Criteria:
  - Job title matches user's target_role via ontology
  - "Quality Engineer" matches "QA Engineer", "Test Engineer", "SDET"

Display: "3 jobs for Quality Engineers"

What it means: Direct-fit opportunities. Apply now.
```

### Tier B: "Jobs Using Your Skills" (Skills Match)
```
Definition: Company has jobs that use your skills, but different role

Criteria:
  - Job requires skills user has (2+ overlap)
  - Job title does NOT match user's target_role

Display: "5 jobs using Python, Selenium"

What it means: Skills-transferable opportunities. Consider pivoting.
```

### Tier C: "Companies to Explore" (Career Intelligence)
```
Definition: Company is relevant via industry/adjacency, no direct job match

Criteria:
  - Company in user's target industry OR adjacent industry
  - No Tier A or Tier B jobs currently
  - Career intelligence suggests relevance

Display: "Interesting company in EV Charging"
         "Your sales ops skills transfer to their rev ops team"

What it means: Worth watching. Career intelligence opportunity.
```

---

## Eligibility Classes (Not Weights)

```
┌─────────────────────────────────────────────────────────────────┐
│                      JOB CLASSIFICATION                         │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Does job title match user's target_role (via ontology)?        │
│                                                                 │
│     YES ──────────────────────► CLASS A: ROLE MATCH             │
│      │                          → Tier A job                    │
│      │                          → "Job for you"                 │
│      │                                                          │
│     NO                                                          │
│      │                                                          │
│      ▼                                                          │
│  Does job require 2+ of user's skills?                          │
│                                                                 │
│     YES ──────────────────────► CLASS B: SKILLS MATCH           │
│      │                          → Tier B job                    │
│      │                          → "Job using your skills"       │
│      │                                                          │
│     NO                                                          │
│      │                                                          │
│      ▼                                                          │
│  Is company in target/adjacent industry?                        │
│                                                                 │
│     YES ──────────────────────► CLASS C: INDUSTRY MATCH         │
│      │                          → Tier C company                │
│      │                          → "Company to explore"          │
│      │                                                          │
│     NO ──────────────────────► NOT SHOWN                        │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Critical:** A job is EITHER Class A OR Class B OR Class C. Never multiple.
Skills-only matches (Class B) never pretend to be role matches (Class A).

---

## Company Tier Assignment

```python
def assign_company_tier(company, user_profile):
    jobs = company.jobs

    # Count by eligibility class
    role_match_jobs = [j for j in jobs if is_role_match(j, user_profile.target_role)]
    skills_match_jobs = [j for j in jobs if is_skills_match(j, user_profile.skills)
                                           and j not in role_match_jobs]

    if len(role_match_jobs) > 0:
        return Tier.A, {
            "label": f"{len(role_match_jobs)} jobs for {user_profile.target_role}",
            "jobs": role_match_jobs
        }

    if len(skills_match_jobs) > 0:
        return Tier.B, {
            "label": f"{len(skills_match_jobs)} jobs using your skills",
            "jobs": skills_match_jobs
        }

    if is_relevant_industry(company, user_profile):
        return Tier.C, {
            "label": get_career_intelligence_reason(company, user_profile),
            "jobs": []
        }

    return None  # Don't show this company
```

---

## Career Intelligence in Tier C (Not Tier A)

**Old (wrong):** "Your skills transfer to rev ops" → inflate Tier A count
**New (correct):** "Your skills transfer to rev ops" → explain Tier C relevance

```python
def get_career_intelligence_reason(company, user_profile):
    reasons = []

    # Adjacent industry
    if is_adjacent_industry(company.industry, user_profile.target_industry):
        reasons.append(f"Adjacent to {user_profile.target_industry}")

    # Transferable roles
    transferable = get_transferable_roles(user_profile.target_role)
    company_roles = get_company_open_roles(company)
    overlap = set(transferable) & set(company_roles)
    if overlap:
        reasons.append(f"Has {list(overlap)[0]} roles (related to {user_profile.target_role})")

    # Growth signal
    if company.is_growing:
        reasons.append("Fast-growing, may open relevant roles soon")

    return " · ".join(reasons) if reasons else "Interesting company in your space"
```

---

## /browse vs /chat Modes

### /browse: Career-Truth Mode

```
Purpose: Show the HONEST picture of profile vs market

Behavior:
  - Tier A: Only actual role matches (no inflation)
  - Tier B: Only actual skills matches (clearly labeled differently)
  - Tier C: Career intelligence (why this company matters)

Display:
  "Based on your profile (Quality Engineer, Python, London):"

  TIER A - Jobs for you (3 companies)
  ├── Company X: 2 QA Engineer roles
  └── Company Y: 1 Test Engineer role

  TIER B - Jobs using your skills (5 companies)
  ├── Company Z: 3 Python Developer roles
  └── Company W: 2 Automation Engineer roles

  TIER C - Companies to explore (10 companies)
  ├── Company V: Adjacent industry (Battery Tech)
  └── Company U: Has Rev Ops (related to your ops background)

No pretending. No inflation. Career truth.
```

### /chat: Exploration Mode with Transparency

```
User: "Show me AI companies in London"

Response:
  "Showing AI companies in London."
  "Note: Filtering by your profile (Quality Engineer) for job relevance."

  TIER A - With QA jobs (2 companies)
  ├── OpenAI London: 1 QA role
  └── DeepMind: 2 Test Engineer roles

  TIER B - With jobs using your skills (8 companies)
  ├── Anthropic: 3 Python roles
  └── Cohere: 2 Automation roles

  TIER C - Other AI companies (15 companies)
  ├── Stability AI: No matching jobs currently
  └── Mistral: Interesting for future

User: "Show all jobs, don't filter by my profile"

Response:
  "Showing ALL jobs at AI companies in London (no profile filter)."

  All companies show total job count, not role-filtered count.
  No Tier A/B/C distinction - just companies ranked by job count.
```

---

## Data Model Changes

### Job Response
```python
{
    "id": "job-123",
    "title": "QA Engineer",
    "company_id": "company-456",
    "match_class": "A",  # A=role, B=skills, C=industry (NEW)
    "match_reason": "Matches your target role: Quality Engineer"  # (NEW)
}
```

### Company Response
```python
{
    "id": "company-456",
    "name": "TechCorp",
    "tier": "A",
    "tier_reason": "2 jobs for Quality Engineers",  # Human-readable (NEW)
    "jobs_by_class": {  # (NEW)
        "A": [{"id": "job-1", "title": "QA Engineer"}, ...],
        "B": [{"id": "job-2", "title": "Python Developer"}, ...],
        "C": []
    },
    "career_intelligence": {  # Only for Tier C (NEW)
        "relevance_reason": "Adjacent industry to your target",
        "transferable_roles": ["Rev Ops", "Business Ops"],
        "growth_signal": "Raised Series B, likely hiring soon"
    }
}
```

---

## Files to Modify

| File | Changes |
|------|---------|
| `backend/services/tiering/company_tiering_service.py` | Replace scoring with eligibility class logic |
| `backend/services/user/browse_service.py` | Update tier assignment, add career intelligence for Tier C |
| `backend/services/intelligence/career_intelligence_service.py` | NEW - feeds Tier C, not Tier A |
| `backend/graph/workflow/nodes/generate_response.py` | Add exploration mode transparency |
| `frontend/components/opportunities/TierBadge.tsx` | Update labels per new tier meanings |

---

## Implementation Order

1. **Define eligibility class logic** - `is_role_match()`, `is_skills_match()`
2. **Replace scoring with class assignment** - Remove point system
3. **Update tier assignment** - Class A → Tier A, Class B → Tier B
4. **Add career intelligence for Tier C** - Why is this company relevant?
5. **Update /browse response** - Clear tier labels, no inflation
6. **Update /chat transparency** - "Filtering by your profile..."
7. **Update frontend** - New tier badge labels

---

## Verification

### Test 1: Role match → Tier A only
```
Profile: target_role="Quality Engineer"
Company has: QA Engineer (1), Python Dev (5), Sales (3)

Expected:
  Tier: A
  Tier reason: "1 job for Quality Engineers"
  jobs_by_class.A: [QA Engineer]
  jobs_by_class.B: [Python Dev x5] (if skills match)
```

### Test 2: Skills match ≠ Role match
```
Profile: target_role="Quality Engineer", skills=["Python"]
Company has: Python Dev (5), no QA roles

Expected:
  Tier: B (NOT A!)
  Tier reason: "5 jobs using Python"
  jobs_by_class.A: [] (empty!)
  jobs_by_class.B: [Python Dev x5]
```

### Test 3: Career intelligence in Tier C
```
Profile: target_industry="EV Charging"
Company: Battery Tech company, no matching jobs

Expected:
  Tier: C
  Tier reason: "Adjacent industry to EV Charging"
  career_intelligence.relevance_reason: "Battery Tech is related to EV Charging"
```

---

## Code Guardrails (Prevent Future Drift)

### Invariant 1: Match Class is Categorical
```python
class MatchClass(Enum):
    ROLE = "role"       # Job title matches target_role
    SKILLS = "skills"   # Job requires user's skills, different role
    INDUSTRY = "industry"  # Company relevant, no job match

# NEVER allow: "partial role match", "strong skills match"
# A job is ONE class. Period.
```

### Invariant 2: Tier = Highest Class Present
```python
def compute_company_tier(jobs_with_class: List[Job]) -> Tier:
    classes = {j.match_class for j in jobs_with_class}

    if MatchClass.ROLE in classes:
        return Tier.A
    if MatchClass.SKILLS in classes:
        return Tier.B
    return Tier.C

# NEVER allow: scoring to override class
# NEVER allow: Tier A from skills-only
```

### Invariant 3: No Score Can Fix a Semantic Lie
```python
# WRONG (old system):
score = role_points + skill_points + visa_points
if score >= threshold:
    tier = "A"  # Skills alone could reach "A"

# RIGHT (new system):
if is_role_match(job, user.target_role):
    job.match_class = MatchClass.ROLE
elif is_skills_match(job, user.skills):
    job.match_class = MatchClass.SKILLS
# No scores. No thresholds. Just truth.
```

### Invariant 4: Tier Labels Are Honest
```python
# Tier A label MUST mention role
tier_a_label = f"{count} jobs for {user.target_role}"  # ✓
tier_a_label = f"{count} matching jobs"               # ✗ (vague)

# Tier B label MUST mention skills
tier_b_label = f"{count} jobs using {skills}"  # ✓
tier_b_label = f"{count} related jobs"         # ✗ (misleading)
```

---

## Why This Matters (GPT 5.2 Insight)

Most job boards answer: **"Can this person apply?"**
This system answers: **"Where is this person advantaged?"**

That distinction is everything.

When Tier A is empty, that's **valuable information**.
It tells the user: "The market doesn't have roles for you right now."

This honesty builds trust.
This honesty helps users make real career decisions.

---

## Industry Alignment

| What LinkedIn/Indeed Do | What This System Does |
|------------------------|----------------------|
| Boolean filters + weak relevance | Categorical eligibility classes |
| Role and skills conflated | Hard semantic boundaries |
| Career advice bolted on later | Career intelligence native to Tier C |
| "73 matching jobs" (noise) | "2 QA roles, 5 Python jobs" (truth) |

This matches how elite internal talent intelligence tools work (Eightfold, Gloat), not public job boards.

---

## Summary

| Old System | New System |
|------------|------------|
| Points: role=2, skills=2, visa=1... | Classes: A=role, B=skills, C=industry |
| Threshold >= 2 = "matching" | Class determines tier directly |
| Skills match inflates Tier A | Skills match = Tier B (separate) |
| Career intelligence boosts score | Career intelligence explains Tier C |
| /browse and /chat same logic | /browse=truth, /chat=exploration |
