# PRD: Career Intelligence Dashboard

**Product:** Interestink Career Advisor
**Author:** Amritabh Bhui
**Date:** 2026-02-12
**Status:** Draft
**Version:** 1.0

---

## 1. Problem Statement

After completing their profile (target role, skills, education, career level), users land on an empty screen with no actionable intelligence. The platform has rich ontology data (1,181 skills, 377 industries, 177 professions, graph relationships) but none of it is surfaced to users in a meaningful way.

**User pain point:** "I filled out my profile. Now what?"

---

## 2. Objective

Build a **Career Intelligence Dashboard** that immediately answers three questions after profile completion:

1. **"What are my capabilities?"** — Full skills map including inferred skills
2. **"Where is the opportunity?"** — Industries with high demand and low competition
3. **"Which companies should I target?"** — Companies ranked by interview probability

---

## 3. Target Users

- Job seekers who have completed their Interestink profile
- Career switchers evaluating which industries to target
- Professionals assessing their skill gaps against market demand

---

## 4. User Flow

```
Landing Page → Click "Personalize" → Fill Profile Modal (5 tabs, 27 fields)
→ Profile Complete → Career Intelligence Dashboard loads automatically
```

The dashboard replaces the current empty post-profile state.

---

## 5. Feature Requirements

### 5.1 Skills Capability Map

**What it shows:** A visual heatmap of all the user's skills — both explicit (from profile) and inferred (from role, education, related skills).

**Data sources:**
- `resume_skills` — explicit skills the user entered (confidence: 1.0)
- `skill_profession_mappings.json` — skills implied by target role + career level (confidence: 0.8)
- Education → Profession → Skills chain — skills implied by education (confidence: 0.6)
- `related_skills` field in `skills.json` — adjacent skills, 1 hop (confidence: 0.4)

**Skill categories:**
| Category | Definition | Visual Treatment |
|----------|-----------|-----------------|
| Core | Required for target role at user's career level | Primary color, largest |
| Secondary | Preferred/nice-to-have for target role | Secondary color, medium |
| Complementary | Related skills from graph expansion | Tertiary color, smaller |
| Gap | Required but user doesn't have | Red outline, call-to-action |

**Each skill shows:**
- Skill name
- Confidence score (how certain we are the user has it)
- Demand trend (high_growth / stable / declining) from `skills.json`
- Category (core / secondary / complementary / gap)

**Visualization:** Treemap or grid heatmap, colored by confidence level, sized by demand trend.

---

### 5.2 Market Opportunity Analysis

**What it shows:** Industries ranked by opportunity score — where demand is high but competition is low for the user's target role.

**Opportunity Score Formula:**
```
opportunity_score = (
    employment_share   * 0.4 +    // from P→I graph walk (demand proxy)
    job_count_norm     * 0.4 +    // active jobs per industry in Supabase
    inverse_saturation * 0.2      // fewer companies = less competition
)
```

**Each industry shows:**
- Industry name
- Employment share (% of role employed in this industry)
- Active job count
- Company count (competition indicator)
- Opportunity score (0.0 - 1.0)
- Trend indicator (growing / stable / shrinking)

**Visualization:** Horizontal bar chart, sorted by opportunity score. Bars show demand (employment share) vs supply (company count) as dual indicators.

---

### 5.3 Company Targeting with Interview Probability

**What it shows:** Companies ranked by estimated interview probability (0-100%).

**Interview Probability Formula:**
```
interview_probability = (
    tier_weight      * 0.30 +     // Tier A=1.0, B=0.6, C=0.3
    skill_match      * 0.25 +     // from skill gap analysis (0.0-1.0)
    active_jobs      * 0.20 +     // matching role jobs? 1.0/0.5/0.0
    company_signals  * 0.15 +     // funding, size, growth indicators
    location_match   * 0.10       // location compatibility
) * 100
```

**Company signals scoring:**
| Signal | Score | Rationale |
|--------|-------|-----------|
| Recent funding (Series A-C) | +0.8 | High hiring likelihood |
| Startup/Scaleup size | +0.6 | More accessible to applicants |
| Active job count > 0 | +1.0 | Verified hiring activity |
| Tech stack overlap with user skills | +0.5 | Skills alignment |
| No recent funding / Enterprise | +0.2 | Lower hiring urgency |

**Tier definitions (existing system):**
- **Tier A** — "Jobs For You": Company has jobs matching user's target role
- **Tier B** — "Jobs Using Your Skills": Company has jobs using user's skills but different role
- **Tier C** — "Companies to Explore": No matching jobs but industry/profile alignment

**Each company card shows:**
- Company name and logo
- Tier badge (A/B/C)
- Interview probability percentage (prominent)
- Top matching skills
- Active job count
- "Why this works" explanation (from graph walk)

**Visualization:** Sorted card list, grouped by tier, with interview probability as the primary ranking within each tier.

---

## 6. API Contract

### Endpoint: `GET /api/career-intelligence`

**Authentication:** Required (JWT)

**Query Parameters:**
| Param | Type | Required | Description |
|-------|------|----------|-------------|
| target_role | string | No | Override profile's target role |
| career_level | string | No | Override profile's career level |

Falls back to authenticated user's profile data if not provided.

**Response:**
```json
{
  "skills": {
    "core": [
      {
        "name": "Python",
        "skill_key": "SK001",
        "confidence": 1.0,
        "source": "explicit",
        "demand_trend": "high_growth",
        "category": "technical"
      }
    ],
    "secondary": [...],
    "complementary": [...],
    "gaps": [
      {
        "name": "Kubernetes",
        "skill_key": "SK045",
        "importance": "required",
        "demand_trend": "high_growth"
      }
    ],
    "summary": {
      "total_skills": 24,
      "explicit_count": 8,
      "inferred_count": 12,
      "gap_count": 4,
      "skill_match_percentage": 0.72
    }
  },
  "market": {
    "top_industries": [
      {
        "industry_key": "information_technology",
        "industry_name": "Information Technology",
        "employment_share": 0.32,
        "job_count": 145,
        "company_count": 38,
        "opportunity_score": 0.85,
        "trend": "growing"
      }
    ]
  },
  "companies": [
    {
      "company_id": "uuid",
      "name": "Stripe",
      "tier": "A",
      "interview_probability": 85,
      "skill_match": 0.88,
      "matching_skills": ["Python", "API Design", "Distributed Systems"],
      "active_job_count": 3,
      "why": "Direct role match in your target industry with 88% skill overlap"
    }
  ],
  "profile_used": {
    "target_role": "ML Engineer",
    "career_level": "IC3",
    "skills_count": 8,
    "education": "Computer Science"
  }
}
```

**Error responses:**
- `401` — Not authenticated
- `400` — No target_role in profile or query params
- `200` with empty arrays — Valid but no data (e.g., no companies in DB for matched industries)

**Performance target:** < 500ms (no LLM calls; pure ontology lookups + DB queries)

---

## 7. Existing Building Blocks (Reuse)

| Component | Location | What It Provides |
|-----------|----------|-----------------|
| Ontology Cache | `core/ontology_cache.py` | P→S, S→P, E→P, E→I graph indexes |
| Skills Data | `ontologies/skills.json` | 1,181 skills with demand_trend, related_skills |
| Skill-Profession Maps | `ontologies/skill_profession_mappings.json` | Required/preferred/nice-to-have skills per role per level |
| Skill Gap Analysis | `career_intelligence_service.py` | `compute_skill_gap()` → has/missing/percentage |
| P→I Graph Walk | `career_graph_service.py` | `get_industries()` → industries by employment_share |
| Company Tiering | `company_tiering_service.py` | Tier A/B/C assignment |
| Match Scoring | `scoring.py` | Multi-dimensional 0.0-1.0 scoring |
| Graph Ranking | `graph_ranking.py` | P→I→Company ranking |

**No new ontology data needed.** All data exists; we're building the intelligence layer on top.

---

## 8. New Backend Services

| Service | File | Input | Output |
|---------|------|-------|--------|
| Skill Expansion | `services/intelligence/skill_expansion_service.py` | User profile | Full capability map with confidence scores |
| Market Demand | `services/intelligence/market_demand_service.py` | profession_key | Industries ranked by opportunity score |
| Interview Probability | `services/intelligence/interview_probability_service.py` | user_profile + companies | Companies with 0-100% probability |
| API Route | `routes/career_intelligence_routes.py` | HTTP request | Unified JSON response |

---

## 9. Frontend Requirements

### 9.1 New Dependency
- **recharts** — React charting library for heatmap and bar charts

### 9.2 Components Needed
| Component | Type | Purpose |
|-----------|------|---------|
| SkillsHeatmap | Treemap/Grid | Visual capability map with confidence coloring |
| MarketOpportunityChart | Horizontal Bar Chart | Industries by opportunity score |
| CompanyCard (enhanced) | Card | Existing OpportunityCard + interview probability badge |
| DashboardView | Page/Tab | Container orchestrating all three sections |

### 9.3 Where It Lives
The dashboard appears as a new view accessible after profile completion — either:
- A new tab in ProfileModal ("Career Intelligence"), or
- A dedicated route (`/app?view=intelligence`)

### 9.4 Design Tokens
Use existing design system: accent `#6C5CE7`, CSS variables from `tokens.css`, Tailwind utilities.

---

## 10. Edge Cases

| Scenario | Behavior |
|----------|----------|
| No target_role in profile | Show prompt: "Add your target role to unlock Career Intelligence" |
| No skills in profile | Infer all skills from target role + education only |
| No companies in DB for matched industries | Show ontology data (industries, skills) without company cards |
| No active jobs for any company | Show companies with interview probability based on other signals (tier, skill match, funding) |
| User has no education field | Skip education-implied skills; rely on role + explicit skills only |

---

## 11. Success Metrics

| Metric | Target | How to Measure |
|--------|--------|----------------|
| Dashboard load time | < 500ms | API response time |
| Profile completion → Dashboard view | > 80% of users who complete profile | Analytics event |
| Skills expanded vs explicit | 2-3x expansion | `total_skills / explicit_count` |
| Interview probability distribution | Bell curve 30-80% | Score distribution analysis |
| User engagement | Users view dashboard 2+ times/week | Session tracking |

---

## 12. Out of Scope (v1)

- Real-time job alerts or notifications
- Skill learning path recommendations with course links
- Company application tracking from dashboard
- Salary estimation per company/industry
- Network/connection strength scoring
- Resume optimization suggestions

---

## 13. Implementation Priority

| Phase | Deliverable | Dependencies |
|-------|------------|--------------|
| 1 | Skill Expansion Service | Ontology cache (exists) |
| 2 | Market Demand Service | Career graph service (exists) |
| 3 | Interview Probability Service | Tiering service (exists) |
| 4 | Unified API endpoint | Phases 1-3 |
| 5 | Frontend dashboard | Phase 4 + recharts |
| 6 | Integration testing | All phases |

---

## 14. Open Questions

1. Should the dashboard auto-refresh when profile is updated, or require manual refresh?
2. Should we cache the intelligence results per user (Supabase) or compute on every load?
3. Do we want to show a "Share Intelligence Report" feature for networking/mentors?
