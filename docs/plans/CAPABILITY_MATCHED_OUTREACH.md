# Capability-Matched Outreach Vision

**Status:** Roadmap
**Created:** January 29, 2026

## The Big Picture

We're not building a job board. We're building a **job-hunting CRM with intelligence** - a full sales funnel for job seekers.

## Our GTM Funnel

```
┌─────────────────────────────────────────────────────────────────┐
│                        TOP OF FUNNEL                            │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  MATCHES + EXPLORE                                      │    │
│  │  "Here are companies that might be a fit"               │    │
│  │  • Profile-based matching (6-factor scoring)            │    │
│  │  • Conversational discovery                             │    │
│  └─────────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────────┤
│                       MIDDLE OF FUNNEL                          │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  SAVED (Kanban)                                         │    │
│  │  "Companies you're interested in"                       │    │
│  │  • Interested → Applied → Interviewing → Offer          │    │
│  │  • Tier A/B/C job matching                              │    │
│  │  • Job shortlisting                                     │    │
│  └─────────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────────┤
│                       BOTTOM OF FUNNEL                          │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  CONNECT & ENGAGE                                       │    │
│  │  "Actually land the job"                                │    │
│  │  • Contact discovery (Prospeo/Apollo)                   │    │
│  │  • Capability-matched email drafts                      │    │
│  │  • Industry intelligence in outreach                    │    │
│  └─────────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────────┤
│                     OUR DIFFERENTIATOR                          │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  CAPABILITY ASSESSMENT (Hidden)                         │    │
│  │  "Verified signal for employers"                        │    │
│  │  • Voice bot onboarding                                 │    │
│  │  • 8-dimension scoring                                  │    │
│  │  • Shareable capability graph                           │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

## Competitive Differentiation

| Platform | What They Do | Where They Stop |
|----------|--------------|-----------------|
| JackandJill | Match jobs to preferences | "Here's a job, good luck" |
| LinkedIn | Show job listings | "Apply via portal" |
| Mercor | Assess candidates | Employers see scores |
| **Us** | Full funnel + capability | Discovery → Research → **Intelligent Outreach** → Land the job |

---

## The End State: Capability-Matched Outreach

### Step 1: Candidate Has Capability Graph

After voice bot assessment, candidate sees their verified scores:

```
┌───────────────────────────────────────────────────────────┐
│  YOUR CAPABILITY PROFILE                                  │
│                                                           │
│    Problem Solving    ████████████░░  0.86               │
│    Ownership          █████████████░  0.90               │
│    Technical Depth    ████████░░░░░░  0.72               │
│    Domain Expertise   █████████░░░░░  0.78               │
│    Impact Evidence    ██████████████  0.92               │
│    Communication      ████████████░░  0.85               │
│    Consistency        █████████████░  0.88               │
│    Credibility        ████████████░░  0.84               │
│                                                           │
└───────────────────────────────────────────────────────────┘
```

### Step 2: Candidate Selects Contact to Email

```
Contact: Sarah Chen
Title: VP Supply Chain
Company: ChargePoint
Department: Supply Chain
```

### Step 3: System Pulls Industry Intelligence (Cached)

```
┌─────────────────────────────────────────────────────────────────┐
│  📊 INDUSTRY: EV Charging                                       │
│  ─────────────────────────────────────────────────────────────  │
│  Challenges:                                                    │
│  • Battery supply chain disruptions (severity: high)            │
│  • Global logistics for charging hardware                       │
│  • Vendor quality consistency at scale                          │
│  • Raw material price volatility (lithium, cobalt)              │
│                                                                 │
│  Trends:                                                        │
│  • Vertical integration (Tesla model)                           │
│  • Regional manufacturing to reduce logistics                   │
│  • Software-defined supply chain visibility                     │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  🏢 COMPANY: ChargePoint                                        │
│  ─────────────────────────────────────────────────────────────  │
│  Context:                                                       │
│  • Series C, scaling rapidly                                    │
│  • Expanding into Europe (new challenge)                        │
│  • Recent 15% layoffs = lean team, need high performers         │
│  • Competing with Tesla Supercharger network                    │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  👤 DEPARTMENT: Supply Chain                                    │
│  ─────────────────────────────────────────────────────────────  │
│  Typical Needs:                                                 │
│  • Vendor management & negotiation                              │
│  • Global logistics optimization                                │
│  • Cost reduction without quality loss                          │
│  • Forecasting accuracy                                         │
│                                                                 │
│  Common Pain Points:                                            │
│  • Visibility across suppliers                                  │
│  • Demand forecasting in volatile market                        │
│  • Supplier reliability at scale                                │
└─────────────────────────────────────────────────────────────────┘
```

### Step 4: System Matches Candidate Capabilities to Department Needs

```
┌─────────────────────────────────────────────────────────────────┐
│  CAPABILITY ↔ DEPARTMENT MATCH                                  │
│  ─────────────────────────────────────────────────────────────  │
│                                                                 │
│  Department Need          Your Capability      Match Score      │
│  ─────────────────────────────────────────────────────────────  │
│  Forecasting accuracy  →  Problem Solving 0.86    ████████ 92%  │
│  Vendor management     →  Ownership 0.90          ████████ 88%  │
│  Cost optimization     →  Impact Evidence 0.92   █████████ 95%  │
│  Global logistics      →  Domain Expertise 0.78  ██████░░ 78%  │
│                                                                 │
│  OVERALL FIT: 88% (Strong Match)                                │
└─────────────────────────────────────────────────────────────────┘
```

### Step 5: Generated Email

```
┌─────────────────────────────────────────────────────────────────┐
│  GENERATED EMAIL                                                │
│  ─────────────────────────────────────────────────────────────  │
│                                                                 │
│  Subject: Supply Chain Optimization for EU Expansion            │
│                                                                 │
│  Hi Sarah,                                                      │
│                                                                 │
│  I noticed ChargePoint is expanding into Europe - exciting      │
│  times, but I imagine the supply chain complexity is real,      │
│  especially with battery sourcing and hardware logistics        │
│  across new regions.                                            │
│                                                                 │
│  I've spent 5 years solving exactly these problems:             │
│                                                                 │
│  • Built forecasting models that improved accuracy from 60%     │
│    to 92% at my previous company (EV charging space)            │
│  • Managed 15+ global vendors across 3 continents               │
│  • Led supply chain ops through 2 company scale-ups,            │
│    reducing costs by 23% while maintaining quality              │
│                                                                 │
│  My verified capability assessment shows strong alignment       │
│  with supply chain leadership needs:                            │
│  • Problem Solving: 0.86                                        │
│  • Impact Delivery: 0.92                                        │
│  • Ownership: 0.90                                              │
│                                                                 │
│  [View My Full Capability Profile]                              │
│                                                                 │
│  Would 15 mins to discuss EU expansion challenges make sense?   │
│                                                                 │
│  Best,                                                          │
│  [Name]                                                         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## The Email Formula

```
PERSONALIZED EMAIL =
    Industry Challenges (cached)
  + Company Context (enriched/scraped)
  + Department Needs (cached by function)
  + Candidate Capability Match (from assessment)
  + Specific Evidence (from voice bot conversation)
  + Call to Action
```

---

## Data Architecture Required

### New Table: `industry_intelligence`

```sql
CREATE TABLE industry_intelligence (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  industry_key VARCHAR(100) NOT NULL,  -- from ontology

  -- Industry-level data
  challenges JSONB,      -- [{challenge, severity, keywords, description}]
  trends JSONB,          -- [{trend, impact, timeframe}]
  key_players JSONB,     -- [{company, market_share, notes}]

  -- Department-specific needs by function
  department_needs JSONB,  -- {supply_chain: [...], sales: [...], engineering: [...]}

  -- Metadata
  source VARCHAR(50),    -- 'llm_generated', 'manual', 'scraped'
  confidence NUMERIC(3,2),
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  expires_at TIMESTAMPTZ  -- cache TTL
);
```

**Example `department_needs` structure:**
```json
{
  "supply_chain": {
    "typical_needs": ["vendor management", "logistics optimization", "forecasting"],
    "pain_points": ["visibility", "supplier reliability", "cost pressure"],
    "valued_skills": ["negotiation", "analytics", "process improvement"]
  },
  "sales": {
    "typical_needs": ["pipeline management", "forecasting", "team scaling"],
    "pain_points": ["quota attainment", "rep productivity", "deal velocity"],
    "valued_skills": ["coaching", "analytics", "cross-functional influence"]
  }
}
```

### New Table: `capability_department_mapping`

```sql
CREATE TABLE capability_department_mapping (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  department VARCHAR(100) NOT NULL,  -- 'supply_chain', 'sales', 'engineering'

  -- Which capabilities matter most for this department
  capability_weights JSONB,  -- {problem_solving: 0.9, technical_depth: 0.7, ...}

  -- How to describe the match in emails
  match_phrases JSONB,  -- {high: "strong fit for...", medium: "relevant experience in..."}

  created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## Implementation Phases

### Phase 1: Capability Graph Display (After Voice Bot)
- Show visual graph of 8 dimensions
- Allow sharing via link
- Store in `user_assessments`

### Phase 2: Industry Intelligence Cache
- Create `industry_intelligence` table
- Seed with top 20 industries from ontology
- LLM-generate challenges + department needs
- Manual curation for accuracy

### Phase 3: Capability-Department Matching
- Create `capability_department_mapping` table
- Define weights per department
- Build matching algorithm

### Phase 4: Enhanced Email Generation
- Update email draft service
- Pull industry intelligence
- Match capabilities to department needs
- Generate contextual, capability-backed emails

---

## Why This Wins

| Generic Cold Email | Capability-Matched Email |
|--------------------|--------------------------|
| "I'm interested in supply chain roles" | "I see you're scaling EU logistics - I've done this twice" |
| "I have 5 years experience" | "My problem-solving score is 0.86, verified via assessment" |
| "I'm a quick learner" | "My assessment shows 0.88 consistency across experience claims" |
| "Please see my resume" | "Here's my capability graph + specific evidence from my projects" |
| 2% response rate | Significantly higher (trust + relevance + proof) |

---

## Current Status

| Component | Status |
|-----------|--------|
| Matches (6-factor scoring) | ✅ Built |
| Explore (chat discovery) | ✅ Built |
| Saved (Kanban tracking) | ✅ Built |
| Tier A/B/C job matching | ✅ Built |
| Contact discovery (Prospeo/Apollo) | ✅ Built |
| Basic email drafts | ✅ Built |
| Voice bot onboarding | 🔄 Freelancer building |
| Hidden assessment (8 dimensions) | 🔄 Freelancer building |
| Capability graph display | 📋 Planned |
| Industry intelligence cache | 📋 Planned |
| Capability-matched emails | 📋 Planned |

---

*This is our moat. Not just matching - but helping candidates actually land the job with verified, intelligent outreach.*
