# Voice Bot Hidden Assessment - Database Design

**Purpose:** Guidance for freelancer on implementing hidden capability/credibility assessment during voice onboarding.

---

## Industry Research: How Others Do It

### What Mercor Actually Does

Based on [user experiences](https://medium.com/@antilogatharv/my-experience-with-the-mercor-ai-interview-for-a-software-engineering-role-a992823f01ff) and [reviews](https://www.eesel.ai/blog/mercor-ai-review):

- **Not truly "hidden"** - Users report it feels like an interview, not casual conversation
- Scans resume first, then asks follow-up questions about specific projects/skills
- Questions go deep: "Why did you choose that tech stack?", "What tradeoffs did you consider?"
- Two-stage process: General interview → Technical deep-dive
- AI asks **adaptive follow-up questions** based on answers
- Scoring methodology is a **black box** - not publicly documented

**Key insight:** Mercor's "hidden" assessment isn't really hidden. Scoring happens in the background rather than being shown to the user.

### How HireVue Stores Assessment Data

From [HireVue's documentation](https://www.hirevue.com/blog/hiring/train-validate-re-train-how-we-build-hirevue-assessments-models):

| What They Store | How |
|-----------------|-----|
| Video/audio recordings | Raw files |
| Transcripts | Speech-to-text (Rev.ai) |
| Multiple competency scores | 20+ dimensions (adaptability, teamwork, etc.) |
| Facial/voice analysis | Body language, tone, pace |
| Stack-ranked comparison | Candidates scored against each other |

**Their scoring approach:**
- Fine-tuned RoBERTa NLP model on interview data
- Scores match trained human evaluators on standardized rubrics
- Results shown in "Insights Report" with 1-3 sections

### Open Source Reference: Voice-Back Project

From [GitHub](https://github.com/PasinduS96/voice-back):

> "Smart Interviewing System automates traditional interviewing using NLP and deep learning. **MongoDB Atlas** is used because there are many **unstructured data** to be saved."

This validates our JSONB approach - unstructured data (transcripts, evidence) stored alongside structured scores.

### Industry Best Practices

From [Looppanel](https://www.looppanel.com/blog/ai-interview-analysis) and [Carv](https://www.carv.com/blog/ai-for-candidate-interviewing-a-guide-for-recruiters):

1. **Store full transcripts** - needed for audit trail and model improvement
2. **Store both question AND answer** - context matters for scoring
3. **Store scoring rationale** - "why" not just "what"
4. **Separate raw data from computed scores** - allows re-scoring later
5. **Tag evidence to dimensions** - link specific quotes to specific scores

### How Our Design Compares

| Our Design | Industry Practice | Status |
|------------|-------------------|--------|
| 8 dimension scores | HireVue uses 20+, but 8 is reasonable for MVP | ✅ Good |
| JSONB for evidence | MongoDB/unstructured common for this | ✅ Aligned |
| Store Q+A pairs | Best practice, needed for audit | ✅ Aligned |
| LLM-based scoring | Standard (HireVue uses fine-tuned RoBERTa) | ✅ Good |
| Separate assessment table | Keeps profile clean | ✅ Correct |

### Research Sources

- [Mercor AI Interview Experience (Medium)](https://medium.com/@antilogatharv/my-experience-with-the-mercor-ai-interview-for-a-software-engineering-role-a992823f01ff)
- [Mercor AI Review (eesel.ai)](https://www.eesel.ai/blog/mercor-ai-review)
- [HireVue: How We Build Assessment Models](https://www.hirevue.com/blog/hiring/train-validate-re-train-how-we-build-hirevue-assessments-models)
- [Voice-Back GitHub (Open Source)](https://github.com/PasinduS96/voice-back)
- [AI Interview Analysis Guide (Looppanel)](https://www.looppanel.com/blog/ai-interview-analysis)
- [Tech Interview Handbook - Rubrics](https://www.techinterviewhandbook.org/coding-interview-rubrics/)
- [Retell vs Vapi Comparison](https://www.retellai.com/blog/retell-vs-vapi)

---

## What "Hidden Assessment" Means

Mercor-style assessment doesn't ask "Rate your skills 1-10". Instead:

1. **Ask a normal question**: "Tell me about a project you worked on"
2. **User answers naturally**: "I built a recommendation system using collaborative filtering..."
3. **Secretly score the answer**: "This person knows specific algorithms → technical_depth = 0.8"

No quiz. Just conversation + secret scoring.

---

## Database Schema

### Table: `user_assessments`

```sql
CREATE TABLE user_assessments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES auth.users(id) NOT NULL,
  session_id UUID,

  -- Final scores (0.00 to 1.00)
  communication_clarity NUMERIC(3,2),
  technical_depth NUMERIC(3,2),
  domain_expertise NUMERIC(3,2),
  problem_solving_rigor NUMERIC(3,2),
  ownership_accountability NUMERIC(3,2),
  experience_consistency NUMERIC(3,2),
  impact_evidence NUMERIC(3,2),
  overall_credibility NUMERIC(3,2),

  -- What domain was detected (engineer, marketer, etc)
  assessed_domain VARCHAR(100),

  -- The conversation evidence (JSONB)
  assessment_evidence JSONB,

  -- Versioning & Audit (recommended by industry research)
  scoring_model_version VARCHAR(20) DEFAULT 'v1.0',  -- track LLM/prompt version
  human_review_status VARCHAR(20) DEFAULT 'pending', -- 'pending', 'reviewed', 'disputed'
  human_reviewer_notes TEXT,                         -- if someone reviews the AI scores

  -- Status tracking
  status VARCHAR(20) DEFAULT 'in_progress',          -- 'in_progress', 'completed', 'abandoned'
  completed_at TIMESTAMPTZ,                          -- when assessment finished

  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_user_assessments_user_id ON user_assessments(user_id);
CREATE INDEX idx_user_assessments_created ON user_assessments(created_at DESC);
CREATE INDEX idx_user_assessments_status ON user_assessments(status);

-- Row Level Security
ALTER TABLE user_assessments ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users can view own assessments" ON user_assessments
  FOR SELECT USING (auth.uid() = user_id);
```

**Why the extra columns?** (Based on HireVue's approach)
- `scoring_model_version`: Re-score old assessments when you improve prompts
- `human_review_status`: Flag edge cases for human review
- `human_reviewer_notes`: Handle disputes ("The AI scored me unfairly!")
- `status` + `completed_at`: Track abandoned vs completed assessments

---

## Column Definitions

### Score Columns (8 dimensions)

| Column | Type | Description |
|--------|------|-------------|
| `communication_clarity` | NUMERIC(3,2) | How clearly they express ideas (0.00-1.00) |
| `technical_depth` | NUMERIC(3,2) | Depth of knowledge in their craft |
| `domain_expertise` | NUMERIC(3,2) | Understanding of their field |
| `problem_solving_rigor` | NUMERIC(3,2) | Structured thinking, tradeoffs |
| `ownership_accountability` | NUMERIC(3,2) | Did THEY do it, or "the team"? |
| `experience_consistency` | NUMERIC(3,2) | Are timeline/roles consistent across answers? |
| `impact_evidence` | NUMERIC(3,2) | Concrete metrics, outcomes, examples |
| `overall_credibility` | NUMERIC(3,2) | Aggregated believability score |

### Metadata Columns

| Column | Type | Description |
|--------|------|-------------|
| `assessed_domain` | VARCHAR(100) | Detected domain: "software_engineering", "marketing", "sales", "consulting", etc. |
| `assessment_evidence` | JSONB | Full record of questions, answers, and scoring (see below) |
| `scoring_model_version` | VARCHAR(20) | Which LLM/prompt version scored this (for re-scoring later) |
| `human_review_status` | VARCHAR(20) | 'pending', 'reviewed', 'disputed' |
| `human_reviewer_notes` | TEXT | Notes if human reviews the AI scores |
| `status` | VARCHAR(20) | 'in_progress', 'completed', 'abandoned' |
| `completed_at` | TIMESTAMPTZ | When the assessment was completed |

---

## Assessment Evidence Structure

The `assessment_evidence` JSONB column stores both questions AND answers:

```json
{
  "evidence": [
    {
      "question": "Tell me about a challenging project",
      "answer": "I built a recommendation system at my startup using collaborative filtering...",
      "dimensions_scored": ["technical_depth", "ownership_accountability"],
      "signals_detected": ["specific technology mentioned", "said 'I built' not 'we built'"],
      "scores": {
        "technical_depth": 0.75,
        "ownership_accountability": 0.85
      },
      "timestamp": "2026-01-28T10:15:32Z"
    },
    {
      "question": "What approach did you use?",
      "answer": "Collaborative filtering with matrix factorization because our data was sparse",
      "dimensions_scored": ["technical_depth"],
      "signals_detected": ["knows algorithm names", "explained reasoning"],
      "scores": {
        "technical_depth": 0.85
      },
      "timestamp": "2026-01-28T10:16:45Z"
    },
    {
      "question": "What was YOUR specific role?",
      "answer": "I owned the ML model selection and data pipeline. My teammate handled the frontend.",
      "dimensions_scored": ["ownership_accountability"],
      "signals_detected": ["clear 'I owned'", "distinguished own work from teammate"],
      "scores": {
        "ownership_accountability": 0.90
      },
      "timestamp": "2026-01-28T10:17:30Z"
    }
  ]
}
```

**Why save both question AND answer?**
- Audit trail (why did this person get 0.7?)
- Improve scoring later (retrain/adjust algorithms)
- Dispute resolution (user says "I answered well!")

---

## Scoring Logic (Freelancer Implements)

Use LLM (Gemini) to score each answer. No pre-written templates needed for MVP.

```python
async def score_answer(question: str, answer: str, user_domain: str) -> dict:
    prompt = f"""
    You are assessing a job candidate in a conversational interview.

    Their domain: {user_domain}
    Question asked: {question}
    Their answer: {answer}

    Score ONLY the dimensions that are relevant to this answer (0.0 to 1.0):

    - technical_depth: Do they show deep knowledge of their craft? (specific tools, methods, tradeoffs)
    - domain_expertise: Do they understand their field? (industry knowledge, best practices)
    - problem_solving_rigor: Is their thinking structured? (approach, alternatives considered)
    - ownership_accountability: Did THEY do it, or "the team"? (look for "I" vs "we")
    - impact_evidence: Do they mention concrete results? (metrics, outcomes, numbers)

    Return JSON:
    {{
      "dimensions_scored": ["technical_depth", "ownership_accountability"],
      "signals_detected": ["specific technology X mentioned", "clear individual ownership"],
      "scores": {{
        "technical_depth": 0.75,
        "ownership_accountability": 0.85
      }},
      "reasoning": "Brief explanation"
    }}

    Only score dimensions that are actually assessable from this answer.
    """

    response = await llm.generate(prompt)
    return json.loads(response)
```

---

## Domain Detection

Detect domain from user's stated role early in conversation:

| User Says | Detected Domain |
|-----------|-----------------|
| "software engineer", "developer", "programmer" | `software_engineering` |
| "data scientist", "ML engineer" | `data_science` |
| "product manager", "PM" | `product_management` |
| "marketing manager", "growth" | `marketing` |
| "sales", "account executive", "BDR" | `sales` |
| "designer", "UX", "UI" | `design` |
| "consultant", "strategy" | `consulting` |
| "operations", "ops manager" | `operations` |
| (other/unclear) | `general` |

The domain affects what follow-up questions to ask, but scoring dimensions remain the same.

---

## Final Score Calculation

After conversation ends, aggregate scores:

```python
def calculate_final_scores(assessment_evidence: list) -> dict:
    """Average all scores per dimension across the conversation."""
    dimension_scores = defaultdict(list)

    for exchange in assessment_evidence:
        for dimension, score in exchange["scores"].items():
            dimension_scores[dimension].append(score)

    final_scores = {}
    for dimension, scores in dimension_scores.items():
        final_scores[dimension] = round(sum(scores) / len(scores), 2)

    # Calculate overall_credibility as weighted average
    weights = {
        "experience_consistency": 0.25,
        "impact_evidence": 0.25,
        "ownership_accountability": 0.20,
        "technical_depth": 0.15,
        "domain_expertise": 0.15
    }

    credibility_sum = sum(
        final_scores.get(dim, 0.5) * weight
        for dim, weight in weights.items()
    )
    final_scores["overall_credibility"] = round(credibility_sum, 2)

    return final_scores
```

---

## API Integration

When saving to `user_profiles`, include assessment scores:

```json
PUT /api/user/profile
{
  "current_role": "Software Engineer",
  "target_role": "Senior Engineer",
  "target_industry": "Fintech",
  "min_salary_fulltime": 85000,

  "assessment_scores": {
    "communication_clarity": 0.80,
    "technical_depth": 0.75,
    "domain_expertise": 0.72,
    "problem_solving_rigor": 0.78,
    "ownership_accountability": 0.85,
    "experience_consistency": 0.90,
    "impact_evidence": 0.70,
    "overall_credibility": 0.79
  }
}
```

Also save full assessment to `user_assessments` table for audit trail.

---

## Conversation Flow Example

```
BOT: "What do you currently do?"
USER: "I'm a software engineer at a fintech startup"
      [DETECT: domain = "software_engineering"]
      [SAVE: current_role]

BOT: "Nice! Tell me about something interesting you've built there."
      [HIDDEN: probing technical_depth, ownership, impact]

USER: "I built our fraud detection system. It processes 50k transactions
       per day and reduced chargebacks by 40%."
      [SCORE: technical_depth=0.7, ownership=0.9, impact_evidence=0.85]
      [SIGNALS: "I built", specific metrics, real business impact]

BOT: "40% reduction is significant. What approach did you use?"
      [HIDDEN: probing deeper on technical_depth]

USER: "Rule-based initially, then we added an ML model using XGBoost
       for anomaly detection. The hybrid approach worked best."
      [SCORE: technical_depth=0.85]
      [SIGNALS: knows ML algorithms, explained evolution, tradeoff reasoning]

BOT: "Makes sense. How did you handle the transition to ML - any pushback?"
      [HIDDEN: probing problem_solving, ownership]

USER: "Yeah, the team was skeptical. I ran a 2-week A/B test to prove
       the ML model caught more fraud with fewer false positives."
      [SCORE: problem_solving=0.8, ownership=0.85]
      [SIGNALS: data-driven approach, took initiative despite skepticism]
```

---

## Detailed Conversation Examples

### Example 1: Graduate - Strategic Management

```
BOT: "Hi! I'm here to help find your next opportunity. What's your name?"

USER: "I'm Priya"
      [SAVE: resume_full_name = "Priya"]

BOT: "Nice to meet you, Priya! What do you currently do?"

USER: "I just finished my masters in strategic management from Rotterdam School of Management"
      [SAVE: current_role = "Student - Strategic Management"]
      [DETECT: assessed_domain = "strategy_consulting"]
      [DETECT: career_level = "entry_level"]

BOT: "Congratulations! What kind of role are you looking for?"

USER: "I want to get into management consulting or corporate strategy at a tech company"
      [SAVE: target_role = "Management Consultant / Corporate Strategy"]
      [SAVE: target_industry = "Consulting, Technology"]

BOT: "Great choices. Did you work on any interesting projects during your masters?"
      [HIDDEN: probing domain_expertise, problem_solving_rigor]

USER: "Yeah, I did a consulting project with Philips Healthcare. We helped them
      figure out their market entry strategy for a new medical device in Southeast Asia."
      [SIGNALS: real company, specific context]
      [SCORE: domain_expertise = 0.70]

BOT: "Philips Healthcare - solid client. What was YOUR specific role in that project?"
      [HIDDEN: probing ownership_accountability]
      [TRIGGER: user said "we helped" - need to clarify individual contribution]

USER: "I led the competitive analysis workstream. I mapped out 15 competitors across
      Thailand, Vietnam and Indonesia, built a scoring framework, and presented
      findings to their VP of Strategy."
      [SIGNALS: "I led", specific deliverables, senior stakeholder]
      [SCORE: ownership_accountability = 0.85, domain_expertise = 0.78]

BOT: "Building a scoring framework from scratch is tricky. How did you decide
      what criteria to include?"
      [HIDDEN: probing problem_solving_rigor, technical_depth]

USER: "I started by looking at factors that matter for medical device adoption -
      regulatory pathway, reimbursement landscape, distributor networks. Then I
      validated with the client which ones they prioritized and weighted accordingly."
      [SIGNALS: structured approach, stakeholder validation, domain knowledge]
      [SCORE: problem_solving_rigor = 0.80, technical_depth = 0.72]

BOT: "Smart to validate with the client. Did Philips end up using your recommendations?"
      [HIDDEN: probing impact_evidence]

USER: "They decided to enter Thailand first based on our analysis. Last I heard
      they launched there 6 months ago."
      [SIGNALS: recommendation implemented, tangible outcome]
      [SCORE: impact_evidence = 0.78]

BOT: "That's real impact. Where are you hoping to work location-wise?"

USER: "Netherlands or London, maybe Berlin."
      [SAVE: target_location = "Netherlands, London, Berlin"]

BOT: "And when could you start?"

USER: "Immediately - I finished my thesis last month."
      [SAVE: availability_to_start = "immediately"]

BOT: "Do you need visa sponsorship?"

USER: "No, I have EU citizenship."
      [SAVE: visa_sponsorship_required = "no"]
```

**Final Assessment Scores (Priya):**
```json
{
  "communication_clarity": 0.82,
  "technical_depth": 0.72,
  "domain_expertise": 0.78,
  "problem_solving_rigor": 0.80,
  "ownership_accountability": 0.85,
  "experience_consistency": 0.90,
  "impact_evidence": 0.78,
  "overall_credibility": 0.81
}
```

---

### Example 2: Mid-Career - Laid Off Director of Sales Operations

```
BOT: "Hi! I'm here to help find your next opportunity. What's your name?"

USER: "I'm Marcus"
      [SAVE: resume_full_name = "Marcus"]

BOT: "Nice to meet you, Marcus! What do you currently do?"

USER: "I was Director of Sales Operations at ChargePoint - an EV charging company.
      Got laid off last month when they cut 15% of staff."
      [SAVE: current_role = "Director of Sales Operations (recently laid off)"]
      [DETECT: assessed_domain = "sales_operations"]
      [DETECT: career_level = "director"]

BOT: "Sorry to hear about the layoff - it's been a tough time in the EV space.
      What kind of role are you targeting next?"

USER: "Same level - Director or VP of Sales Ops, RevOps, or GTM Operations.
      Open to other cleantech or back to SaaS."
      [SAVE: target_role = "Director/VP Sales Operations, RevOps"]
      [SAVE: target_industry = "Cleantech, SaaS"]

BOT: "Makes sense. Tell me about one of the most difficult problems you solved
      at ChargePoint."
      [HIDDEN: probing problem_solving_rigor, ownership_accountability, impact_evidence]

USER: "When I joined, the sales team had no visibility into pipeline health.
      Forecasts were off by 40% every quarter. I rebuilt the entire forecasting
      model from scratch."
      [SIGNALS: identified problem, took ownership, specific metric]
      [SCORE: ownership_accountability = 0.85, problem_solving_rigor = 0.75]

BOT: "40% variance is painful. How did you approach rebuilding it?"
      [HIDDEN: probing deeper on problem_solving_rigor, technical_depth]

USER: "First I audited 6 months of closed-lost deals to understand where
      forecasts broke down. Found three patterns: reps were over-weighting verbal
      commits, not accounting for procurement cycles in enterprise deals, and
      ignoring seasonal budget timing. Built a weighted scoring model that factored
      in deal stage, days in stage, buyer signals, and historical conversion by segment."
      [SIGNALS: data-driven, root cause analysis, structured methodology]
      [SCORE: problem_solving_rigor = 0.88, technical_depth = 0.82]

BOT: "That's thorough. What was the result?"
      [HIDDEN: probing impact_evidence]

USER: "Got forecast accuracy to within 8% by Q3. CFO said it was the first time
      in company history they could actually trust the sales number for board planning."
      [SIGNALS: specific metric, executive validation, business impact]
      [SCORE: impact_evidence = 0.90]

BOT: "8% accuracy is excellent. How big was the team you were managing?"

USER: "I had 4 direct reports - 2 sales ops analysts, 1 Salesforce admin,
      and 1 enablement manager. Dotted line to 3 regional ops leads."
      [SAVE: resume_work_experience context]

BOT: "Got it. What's your target compensation?"

USER: "Base of at least $180K. I was at $195K at ChargePoint."
      [SAVE: min_salary_fulltime = 180000]

BOT: "And location preferences - are you open to relocation?"

USER: "I'm in Austin. Open to remote, or would relocate to Bay Area or Denver for the right role."
      [SAVE: target_location = "Austin, Remote, Bay Area, Denver"]

BOT: "Timeline - when could you start?"

USER: "2 weeks notice isn't an issue since I'm between roles. Could start immediately
      but would like a week to wrap up some consulting I'm doing."
      [SAVE: availability_to_start = "2_weeks"]

BOT: "In your time at ChargePoint, did you ever have to manage through
      conflicting priorities from sales leadership vs finance?"
      [HIDDEN: probing experience_consistency, ownership_accountability]
      [TRIGGER: cross-check - director level should have exec conflict stories]

USER: "All the time. Biggest one was when CRO wanted to expand headcount by 20%
      but CFO was pushing for 15% cut. I built a capacity model showing we could
      hit targets with 5% growth if we improved rep productivity. Presented to both,
      got them aligned on a hiring pause plus investing in enablement instead."
      [SIGNALS: navigated exec conflict, data-driven influence, strategic thinking]
      [SCORE: ownership_accountability = 0.88, problem_solving_rigor = 0.85, experience_consistency = 0.90]
```

**Final Assessment Scores (Marcus):**
```json
{
  "communication_clarity": 0.85,
  "technical_depth": 0.82,
  "domain_expertise": 0.84,
  "problem_solving_rigor": 0.86,
  "ownership_accountability": 0.87,
  "experience_consistency": 0.90,
  "impact_evidence": 0.90,
  "overall_credibility": 0.88
}
```

---

### Key Differences by Persona

| Aspect | Graduate (Priya) | Director (Marcus) |
|--------|------------------|-------------------|
| Domain | strategy_consulting | sales_operations |
| Probes | Project work, frameworks | Business problems, team leadership |
| Depth expected | Academic rigor, potential | Proven results, executive influence |
| Impact evidence | Recommendations used | Metrics improved, exec validation |
| Ownership bar | "I led workstream" | "I rebuilt entire system" |

---

## Summary

| Question | Answer |
|----------|--------|
| Separate table for assessments? | Yes, `user_assessments` |
| Save questions? | Yes, in `assessment_evidence` JSONB |
| Save answers? | Yes, in `assessment_evidence` JSONB |
| How many score columns? | 8 dimensions (NUMERIC 0.00-1.00) |
| Who writes scoring logic? | Freelancer, using LLM |
| Need pre-written question templates? | No, LLM generates follow-ups dynamically |
| Industry-aligned? | Yes, matches HireVue/Mercor patterns |

---

## What We Didn't Find (Transparency)

1. **No public schema** from Mercor, HireVue, or others - all proprietary
2. **No open-source voice bot** with hidden assessment specifically
3. **No documentation** on exactly how "hidden" questions are selected dynamically

The industry doesn't have a published "standard" for this - everyone's doing it slightly differently. Our approach is reasonable and matches the patterns found in production systems.

---

## Ready-to-Send Freelancer Message

Copy and send this to the freelancer:

---

**Subject: Hidden Assessment - Database Schema & Requirements**

Hi Deepanshu,

Here's the spec for the hidden assessment feature.

**What I'll Handle:**
- I will create the `user_assessments` table in Supabase with correct RLS policies
- You just need to integrate with it (insert/update records)

**What You Handle:**
- Voice bot implementation
- Conversation flow logic
- Scoring logic (using LLM)
- Database integration (writing to the table)

---

**1. Table Schema (I will create this)**

```sql
CREATE TABLE user_assessments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES auth.users(id) NOT NULL,
  session_id UUID,

  -- Final scores (0.00 to 1.00)
  communication_clarity NUMERIC(3,2),
  technical_depth NUMERIC(3,2),
  domain_expertise NUMERIC(3,2),
  problem_solving_rigor NUMERIC(3,2),
  ownership_accountability NUMERIC(3,2),
  experience_consistency NUMERIC(3,2),
  impact_evidence NUMERIC(3,2),
  overall_credibility NUMERIC(3,2),

  -- Metadata
  assessed_domain VARCHAR(100),
  assessment_evidence JSONB,

  -- Versioning & Audit
  scoring_model_version VARCHAR(20) DEFAULT 'v1.0',
  human_review_status VARCHAR(20) DEFAULT 'pending',
  human_reviewer_notes TEXT,

  -- Status tracking
  status VARCHAR(20) DEFAULT 'in_progress',
  completed_at TIMESTAMPTZ,

  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

**2. assessment_evidence JSONB Structure**

Save both question AND answer for each exchange:

```json
{
  "evidence": [
    {
      "question": "Tell me about a challenging project",
      "answer": "I built a recommendation system at my startup...",
      "dimensions_scored": ["technical_depth", "ownership_accountability"],
      "signals_detected": ["specific technology mentioned", "said 'I built' not 'we built'"],
      "scores": {
        "technical_depth": 0.75,
        "ownership_accountability": 0.85
      }
    }
  ]
}
```

---

**3. Scoring Approach**

- Use LLM (Gemini) to score each answer against the 8 dimensions
- Final column scores = average of all exchange scores for that dimension
- Save both question AND answer for audit trail

---

**4. Key Assessment Probe (Required)**

Include this question in every assessment:

> "Tell me about one of the most difficult problems you've solved and how you solved it."

This probe targets:
- `problem_solving_rigor` - structured thinking
- `ownership_accountability` - what THEY did vs team
- `technical_depth` - specific details only the solver would know
- `impact_evidence` - concrete outcomes

---

**5. Integration**

After assessment completes:
1. Save full record to `user_assessments` table
2. Also update `user_profiles.assessment_scores` with final scores (JSONB)

Let me know if you have questions.

---

*Last updated: January 28, 2026 (added detailed conversation examples for graduate + director personas)*
