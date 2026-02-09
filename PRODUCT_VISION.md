# InterestInk - Product Vision

> **Version:** 1.0 | **Date:** February 7, 2026

---

## Core Concept

**Your personal sales agent for landing jobs.**

InterestInk is not a job board or a sequencer with LLM-generated copy. It's an **AI-powered GTM control system** for job seekers — treating your job search like a sales pipeline with intelligent lead discovery, personalized outreach, and feedback-driven optimization.

---

## User Journey

### Entry Points (Home Page)

| CTA | Destination | User State | Purpose |
|-----|-------------|------------|---------|
| **Explore** | `/chat` | Anonymous | Free-form lead discovery via chatbot |
| **Personalize** | Voice onboarding | Creates account | Guided setup → curated recommendations |

---

### The Two Paths

**Path A: Explore First (Anonymous)**
```
Home → Explore (Chat) → [tries to save] → Signup prompt → Onboarding → Full access
```
- Anonymous browsing allowed
- Saving triggers authentication gate
- Must complete onboarding before accessing Matches/Connect/Engage

**Path B: Personalize First (Guided)**
```
Home → Voice Bot Onboarding (creates account) → Matches → Save → Connect → Engage → Track
```
- Signs up during voice onboarding
- Persona built immediately
- Lands on curated Matches (personalized recommendations)

---

### Access by Auth State

| Section | Anonymous | Logged In (not onboarded) | Onboarded |
|---------|-----------|---------------------------|-----------|
| **Explore** | ✅ | ✅ | ✅ |
| **Matches** | ❌ | ❌ | ✅ |
| **Saved** | ❌ | ❌ | ✅ |
| **Connect** | ❌ | ❌ | ✅ |
| **Engage** | ❌ | ❌ | ✅ |
| **Track** | ❌ | ❌ | ✅ |

---

## Core Sections

### 1. Explore (Chat)
Free-form lead discovery via natural language chatbot.
- "Show me fintech companies in Amsterdam hiring product managers"
- "Find Series B startups in healthcare with engineering roles"
- No login required to explore

### 2. Matches (Recommendations)
Curated leads based on user persona.
- Personalized scoring based on profile + capabilities
- Refreshes based on activity and feedback
- "Why you match" explanations prominent

### 3. Saved (Pipeline)
Companies the user is actively pursuing.
- Kanban-style pipeline management
- Status tracking: Interested → Contacted → Applied → Interviewing → Offer

### 4. Connect
Find the right people at saved companies.
- Tier-based contact suggestions (hiring managers, recruiters, team leads)
- LinkedIn profiles and connection strategies
- "Who to reach out to" intelligence

### 5. Engage
Draft and send personalized outreach.
- Base message from user
- **Auto-tweaked persona snippet** customized for:
  - Target company's industry
  - Target contact's department/function
- Multi-channel: Email, LinkedIn, warm intros

### 6. Track
Monitor outreach status and responses.
- Sent, Opened, Replied, Meeting Booked
- Response rate analytics
- Follow-up reminders

---

## Voice Bot Onboarding (The "Personalize" Flow)

### What Happens

1. **Voice bot greets user** and asks questions conversationally
2. **Captures two types of data:**
   - `user_profile` - Background, experience, preferences
   - `capabilities` - Skills, achievements, value propositions
3. **Generates behind the scenes:**
   - **Persona Marketing Document** - A "sell sheet" for the user
4. **After completion:** Routes to **Matches**

### Data Captured

```
user_profile
├── name, location, experience_years
├── current_role, target_roles[]
├── target_industries[], target_locations[]
├── visa_requirements, salary_expectations
└── preferences (remote, company_size, culture)

capabilities
├── skills[] (technical, soft, domain)
├── achievements[] (quantified results)
├── value_propositions[] (what makes you unique)
├── proof_points[] (evidence, testimonials)
└── career_narrative (the story)
```

### Persona Marketing Document (Generated)

```
persona_document
├── headline (one-liner positioning)
├── summary (2-3 sentence pitch)
├── key_differentiators[] (3-5 unique selling points)
├── proof_points[] (evidence backing claims)
├── industry_variants{} (tweaked versions per industry)
└── department_variants{} (tweaked versions per function)
```

**Example Industry Variant:**
- Base: "Product leader with 8 years scaling B2B SaaS"
- Fintech variant: "Product leader with 8 years scaling B2B SaaS, including payment infrastructure at [Company]"
- Healthcare variant: "Product leader with 8 years scaling B2B SaaS, with HIPAA-compliant product experience"

---

## The Email Magic (Engage)

When user sends an email:

1. **User's base message** (their words, their tone)
2. **+ Auto-tweaked persona snippet** customized for:
   - Target company's **industry**
   - Target contact's **department/function**
3. **Result:** Highly relevant, personalized outreach at scale

### Example

**Base message:**
> "Hi [Name], I saw [Company] is hiring for [Role]. I'd love to chat about how I might contribute."

**+ Persona snippet (for fintech company, engineering dept):**
> "I've spent the last 5 years building payment infrastructure at scale — most recently leading the team that processed $2B+ annually at [Previous Company]. I'm particularly drawn to [Company]'s approach to [specific thing]."

**Final email:** Natural, personalized, backed by proof.

---

## Intelligence Layer (What Makes This "Real AI")

### 1. Feedback-Driven Recommendation Model

Not just static matching — the system **learns from your activity**.

**Inputs:**
- Companies saved vs. skipped
- Outreach sent vs. ignored
- Response rates by company type
- Interview conversion rates
- Time spent on company profiles

**Outputs:**
- Improved match scoring over time
- "Users like you also saved..." suggestions
- Deprioritize company types with low response rates
- Surface patterns: "You get 3x more responses from Series B companies"

**Model Evolution:**
```
Initial: Profile-based matching (static)
     ↓
Week 2: Behavioral signals incorporated
     ↓
Month 1: Personal response rate patterns
     ↓
Ongoing: Continuous refinement based on outcomes
```

### 2. Outreach Policy Engine

Smart allocation of outreach actions across **channels** and **days** under constraints.

**Constraints:**
- Max emails per day (avoid spam flags)
- Max LinkedIn connections per week
- Optimal send times by industry
- Cool-down periods between follow-ups
- Channel preferences by contact seniority

**Policy Engine Logic:**
```python
# Example constraints
max_emails_per_day = 20
max_linkedin_per_week = 100
min_days_between_followups = 3
optimal_send_window = "9am-11am recipient timezone"

# Allocation strategy
for each saved_company in pipeline:
    contact = select_best_contact(company)
    channel = select_channel(contact.seniority, user.quota)
    send_time = optimize_send_time(contact.timezone, channel)

    if within_constraints():
        schedule_outreach(contact, channel, send_time)
    else:
        queue_for_later()
```

**Smart Behaviors:**
- Spread outreach across days (not all at once)
- Prioritize warm channels when available
- Escalate channel if no response (email → LinkedIn → mutual connection)
- Pause outreach to company if negative signal received

---

## Competitive Positioning

### What We're NOT
- ❌ CSV upload + email sequencer + LLM copy generator
- ❌ Job board with AI-written cover letters
- ❌ LinkedIn automation tool with templates

### What We ARE
- ✅ AI-powered GTM control system for job seekers
- ✅ Persona-driven outreach with industry/function customization
- ✅ Feedback-driven recommendations that improve over time
- ✅ Policy engine for smart outreach allocation
- ✅ Full pipeline from discovery → outreach → tracking

### The Moat
1. **Voice onboarding** creates richer profiles than form-filling
2. **Persona marketing document** is unique, defensible asset
3. **Feedback loop** compounds value over time
4. **Policy engine** prevents user from burning bridges (spam, over-contact)

---

## Technical Architecture (High-Level)

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND                                 │
│  Landing → Chat/Explore → Matches → Saved → Connect → Engage    │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      BACKEND SERVICES                            │
├─────────────────┬─────────────────┬─────────────────────────────┤
│ Voice Onboarding│ Persona Engine  │ Recommendation Engine       │
│ (Speech-to-text │ (Profile →      │ (Matching + Feedback        │
│  + LLM parsing) │  Marketing Doc) │  Learning)                  │
├─────────────────┼─────────────────┼─────────────────────────────┤
│ Contact Finder  │ Email Generator │ Policy Engine               │
│ (Company →      │ (Persona +      │ (Constraints + Scheduling)  │
│  Right People)  │  Context → Msg) │                             │
└─────────────────┴─────────────────┴─────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                         DATA LAYER                               │
├─────────────────┬─────────────────┬─────────────────────────────┤
│ user_profiles   │ capabilities    │ persona_documents           │
├─────────────────┼─────────────────┼─────────────────────────────┤
│ companies       │ contacts        │ outreach_history            │
├─────────────────┼─────────────────┼─────────────────────────────┤
│ activity_logs   │ feedback_events │ recommendation_scores       │
└─────────────────┴─────────────────┴─────────────────────────────┘
```

---

## Roadmap Phases

### Phase 1: Foundation (Current)
- [x] Explore (Chat) - lead discovery
- [x] Matches - basic recommendations
- [x] Saved - pipeline management
- [x] Connect - contact suggestions
- [x] Engage - email drafting
- [ ] Track - outreach tracking

### Phase 2: Personalization
- [ ] Voice bot onboarding
- [ ] Capabilities table
- [ ] Persona marketing document generation
- [ ] Industry/department variants

### Phase 3: Intelligence
- [ ] Feedback-driven recommendation model
- [ ] Activity tracking and learning
- [ ] Response rate optimization

### Phase 4: Automation
- [ ] Policy engine for outreach allocation
- [ ] Multi-channel scheduling
- [ ] Smart follow-up sequences
- [ ] Constraint management

---

## Success Metrics

| Metric | Target | Why It Matters |
|--------|--------|----------------|
| Profile completion rate | >80% | Rich profiles = better matching |
| Save rate (Matches) | >30% | Relevance of recommendations |
| Outreach response rate | >15% | Quality of persona + targeting |
| Interview conversion | >10% of outreach | End-to-end effectiveness |
| DAU/MAU | >40% | Stickiness / habit formation |

---

## Untapped Ontology Capabilities

We have a rich ontology system (9,200+ entries) with cross-mappings that's not being fully leveraged:

| Capability | Current State | Potential |
|------------|---------------|-----------|
| **Skill-Profession Mappings** | Not used | Match user skills → relevant professions → better job targeting |
| **Education-Career Pathways** | Partial | Suggest career paths based on degree (e.g., "CS degree → 15 career paths") |
| **Related Skills Graph** | Not used | `skills.json` has `related_skills` — expand skill matching, suggest upskilling |
| **Industry Events** | Not used | Ontology has industry events — surface networking opportunities |
| **Demand Trends** | Not used | Skills have `demand_trend` — prioritize high-demand skills in positioning |
| **Cross-Industry Hopping** | Limited | Profession → Industry inference exists, but not used for proactive suggestions |

### What "Hopping" Really Means

The ontology has **cross-mapping files** that let us traverse relationships:

```
User: "I'm a data scientist"
         ↓
    [profession_to_industries.json]
         ↓
    Returns: Technology (85%), Finance (72%), Healthcare (68%)
         ↓
    We can now:
    1. Suggest industries the user might not have considered
    2. Show why they'd fit ("Data Scientists are in high demand in Healthcare")
    3. Customize persona for each industry
```

**Current:** We use this to fill missing fields (e.g., infer industry from profession)
**Untapped:** Proactive suggestions, career path visualization, skill gap analysis

---

## What "Feedback-Driven Model" Really Means

> *"Turn your activity/status history into a feedback‑driven model that changes who it suggests over time."*

### Current State: Static Matching
```
User Profile → Match Score → Same recommendations every time
```

### Target State: Learning System
```
User Profile + Activity History + Outcomes → Evolving Match Score → Improving recommendations
```

### Concrete Implementation

**Signals to Capture:**
| Signal | Weight | Meaning |
|--------|--------|---------|
| Saved company | +1.0 | Explicit interest |
| Skipped/dismissed company | -0.5 | Not interested |
| Time spent on company card | +0.3 | Implicit interest |
| Outreach sent | +1.5 | Strong intent |
| Response received | +2.0 | Validated fit |
| Interview scheduled | +3.0 | Strong signal |
| No response after outreach | -0.3 | Weak fit or bad timing |

**What Changes Over Time:**
1. **Company type preferences**: "User saves Series B companies 3x more than Series A"
2. **Industry affinity**: "User engages more with fintech than general tech"
3. **Company size preferences**: "User skips enterprises, saves startups"
4. **Response patterns**: "User gets 2x responses from companies with <100 employees"

**Output:**
- Recommendations re-rank based on learned preferences
- "Users like you" collaborative filtering
- Personalized "Why this company" explanations

---

## What "Policy Engine" Really Means

> *"Add a simple policy engine that allocates outreach actions across channels and days under constraints."*

### The Problem Without a Policy Engine
```
User: "Send outreach to all 50 saved companies"
Result: 50 emails sent in 5 minutes → Spam flags, burned reputation
```

### What a Policy Engine Does

**Constraints it respects:**
| Constraint | Limit | Why |
|------------|-------|-----|
| Emails per day | 20 | Avoid spam filters |
| LinkedIn connections per week | 100 | LinkedIn rate limits |
| Same company contacts | 2/week | Don't harass |
| Follow-up minimum gap | 3 days | Professional cadence |
| Outreach hours | 9am-6pm recipient TZ | Higher open rates |

**Smart Allocation Logic:**
```python
# Simplified policy engine pseudocode
for company in saved_companies:
    contact = select_best_contact(company)
    channel = pick_channel(contact, user_quota_remaining)
    send_time = optimal_time(contact.timezone, channel)

    if within_daily_limits(channel):
        if not recently_contacted(company):
            schedule(contact, channel, send_time)
        else:
            queue_for_later(contact, next_available_slot)
    else:
        queue_for_tomorrow(contact)
```

**What It Enables:**
1. **Set-and-forget outreach**: User saves companies, system handles pacing
2. **Multi-channel orchestration**: Email first, LinkedIn if no response, warm intro if available
3. **Automatic follow-ups**: "No response in 5 days → send follow-up"
4. **Constraint respect**: Never burns bridges by over-contacting

### The Difference This Makes

| Without Policy Engine | With Policy Engine |
|-----------------------|-------------------|
| User manually tracks who to email when | System handles scheduling |
| Risk of spam flags | Paced delivery |
| Inconsistent follow-up | Automatic cadence |
| Single channel | Multi-channel escalation |
| Burns out user | Sustainable automation |

---

## The Vision

**Stop applying. Start closing.**

InterestInk transforms job searching from a spray-and-pray application grind into a strategic, personalized sales process — where you're the product, companies are leads, and AI handles the GTM.

---

*Last updated: February 7, 2026*
