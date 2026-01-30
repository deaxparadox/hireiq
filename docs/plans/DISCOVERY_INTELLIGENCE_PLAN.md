# Discovery Intelligence Implementation Plan (GPT 5.2 Model)

**Date:** 2026-01-16
**Status:** Ready for Implementation
**Based On:** GPT 5.2 mental model - Facts vs Classification vs Context vs Preferences

---

## The Core Problem

**If we just match role + skills, we ARE LinkedIn/Indeed.**

Our differentiator is **DISCOVERY** - telling users paths they didn't know existed.

---

## The Mental Model (GPT 5.2)

Discovery operates on top of the four-category model. Understanding each category is critical.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  1️⃣ FACTS (cannot lie)                                                      │
│  ─────────────────────                                                      │
│  Things that make a job IMPOSSIBLE.                                         │
│                                                                             │
│  • Language (can't work if you don't speak the language)                    │
│  • Seniority (Junior can't do VP job, VP won't take Junior job)            │
│  • Location (onsite job in wrong country = impossible)                      │
│                                                                             │
│  These are HARD STOPS. Always filter. No conditions.                        │
│  DISCOVERY operates AFTER these are removed.                                │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  2️⃣ WHAT THE JOB IS (classification)                                        │
│  ────────────────────────────────────                                       │
│  • Is it the role you want? → ROLE                                          │
│  • Or a different role using your skills? → SKILLS                          │
│  • Or not relevant? → NONE                                                  │
│                                                                             │
│  This is CLASSIFICATION, not scoring. No points. No "kind of".              │
│  DISCOVERY suggests NEW roles/industries beyond what user searched.         │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  3️⃣ WHAT THE COMPANY OFFERS (context)                                       │
│  ─────────────────────────────────────                                      │
│  • Does it have jobs now?                                                   │
│  • Is it in an industry that makes sense?                                   │
│  • Is it growing / interesting?                                             │
│                                                                             │
│  This is about CONTEXT, not fit.                                            │
│  DISCOVERY suggests CONTEXT the user hasn't explored.                       │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│  4️⃣ WHAT THE USER CARES ABOUT (preferences)                                 │
│  ───────────────────────────────────────────                                │
│  • Work-life balance                                                        │
│  • Salary                                                                   │
│  • Culture                                                                  │
│  • Personality fit                                                          │
│  • Growth opportunities                                                     │
│                                                                             │
│  These are PREFERENCES, not rules.                                          │
│  They EXPLAIN and RANK, never FILTER.                                       │
│  DISCOVERY doesn't use preferences to suggest paths.                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Where Discovery Fits in the Flow

Discovery is **STEP 7** in the pipeline - it happens AFTER classification and tiering.

```
STEP 1 — Read the profile
STEP 2 — Find companies (broad)
STEP 3 — Get all jobs from those companies
STEP 4 — REMOVE IMPOSSIBLE JOBS (facts: language, level, location)
STEP 5 — Classify each remaining job (ROLE | SKILLS | NONE)
STEP 6 — Tier companies (A | B | C)
─────────────────────────────────────────────────────────────────────
STEP 7 — DISCOVERY (THIS PLAN)
         "What else should you explore that you didn't search for?"
─────────────────────────────────────────────────────────────────────
STEP 8 — Add explanations and guidance (preferences)
```

**Discovery is NOT part of filtering or classification.** It's a separate intelligence layer that suggests paths the user didn't know existed.

---

## Tier C vs Discovery Banner (CRITICAL DISTINCTION)

| Tier C (Current) | Discovery Banner (NEW) |
|------------------|------------------------|
| **REACTIVE** | **PROACTIVE** |
| Explains companies already in results | Suggests industries NOT in results |
| "This defense company is adjacent to Aerospace" | "Also explore: Robotics, Wind Energy" |
| Uses `is_industry_adjacent()` on returned companies | Uses ontology to find ALL transferable paths |
| Only works if company happened to appear | Works even if zero companies from that industry appeared |

**Example:**
```
User searches: "Aerospace companies in London"

TIER C (current):
├── Labels the 2 Defense companies that appeared: "Adjacent to Aerospace"
└── Can't suggest Robotics because no Robotics companies in results

DISCOVERY BANNER (new):
└── "Your profile is also valued in: Robotics, Wind Energy, Oil & Gas"
     ↑ These industries didn't appear in search but ontology says skills transfer
```

**Tier C is NOT Discovery Banner. You need both.**

---

## The Core Question Discovery Answers

**Not:** "Where can you work?"
**But:** "Where are you UNDERVALUED?"

This is our differentiator. Discovery tells users:
- Industries where their skills are rare
- Roles that need their background but don't advertise for it
- Hidden paths from one field to another

---

## How Discovery Works on /browse and /chat

### FLOW A — /browse (user clicks "Matches")

```
User does NOT type anything.
They just want: "Show me companies that make sense for me."

STEPS 1-6 — (See HARD_CONSTRAINT_FILTERING_PLAN.md)
──────────────────────────────────────────────────────
After fact filtering, classification, and tiering...

STEP 7 — DISCOVERY
─────────────────────
Compute discovery paths using:
  • User's role → career_transition_paths → alternative roles
  • User's skills → related_skills → industries that value them
  • User's education → education_to_professions → hidden career paths

Output:
  "Based on your Aerospace Engineering background, also explore:"
  [Robotics] [Wind Energy] [Autonomous Vehicles] [Oil & Gas]

  Why these?
  • Robotics: Your control systems background transfers (70% overlap)
  • Wind Energy: Your CFD skills are rare there (undervalued)
  • Autonomous Vehicles: Flight control → vehicle autonomy
  • Oil & Gas: Fluid dynamics expertise is in high demand

These are clickable chips that trigger new searches.
```

**UI:**
```
┌─────────────────────────────────────────────────────────────────────────────┐
│  /browse - Company Discovery Page                                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Your Matches (12 companies)                                                │
│                                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                        │
│  │ Company A   │  │ Company B   │  │ Company C   │                        │
│  │ Tier A      │  │ Tier A      │  │ Tier B      │                        │
│  │ 3 QA jobs   │  │ 1 QA job    │  │ Skills match│                        │
│  └─────────────┘  └─────────────┘  └─────────────┘                        │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  💡 DISCOVERY: Your background is also valued in:                   │   │
│  │                                                                      │   │
│  │  [Robotics] [Wind Energy] [Autonomous Vehicles] [Oil & Gas]        │   │
│  │                                                                      │   │
│  │  These industries rarely get applicants with your skills.           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

### FLOW B — /chat (user types something)

```
User says: "Show me aerospace companies in London"

STEPS 1-6 — (See HARD_CONSTRAINT_FILTERING_PLAN.md)
──────────────────────────────────────────────────────
Query extracts: Industry = AI, Location = London
Fact filtering removes impossible jobs
Classification assigns ROLE | SKILLS | NONE
Tiering assigns A | B | C

STEP 7 — DISCOVERY (exploration tone)
─────────────────────────────────────
After showing results, add:

"I found 5 aerospace companies in London.

💡 Discovery insight: Your aerospace background also transfers well to:
• Robotics (70% skill overlap - control systems)
• Wind Energy (your CFD skills are rare there)
• Autonomous Vehicles (flight control → vehicle autonomy)

Would you like me to search for companies in any of these industries?"

IMPORTANT:
  - Discovery uses profile for suggestions (not query)
  - If user says "Don't use my profile", skip discovery
```

---

## What Discovery Uses (and Doesn't)

### Discovery USES:
```python
# From user profile
user_role = profile.get("target_role")       # → career_transition_paths
user_skills = profile.get("skills", [])       # → related_skills, industry mapping
user_education = profile.get("education")     # → education_to_professions

# From ontology
career_transition_paths  # Which roles can pivot to which
profession_to_industries # Which industries hire which roles
related_skills           # Skill adjacency for transferability
```

### Discovery DOES NOT USE:
```python
# Preferences (these explain, never guide discovery)
salary_expectations      # ❌ Never filter discovery
work_life_balance        # ❌ Never filter discovery
culture_preferences      # ❌ Never filter discovery

# Facts (already filtered before discovery runs)
language                 # ❌ Already handled in Step 4
seniority               # ❌ Already handled in Step 4
location                # ❌ Already handled in Step 4
```

---

## The Ontology Assets for Discovery

| File | Size | Discovery Use |
|------|------|---------------|
| `skill_profession_mappings.json` | 1.7MB | **career_transition_paths** - which roles can pivot to which |
| `profession_to_industries.json` | 684KB | Which industries hire which roles |
| `education_to_professions.json` | 83KB | What degrees lead to which careers |
| `skills.json` | 527KB | **related_skills** - skill adjacency for transferability |

### Example: What's IN the Ontology

```json
// skill_profession_mappings.json
{
  "career_transition_paths": [
    {
      "from_profession": "aerospace_engineer",
      "to_profession": "mechanical_engineer",
      "skill_overlap_percentage": 70,
      "skills_to_acquire": ["manufacturing_processes"],
      "difficulty": "easy"
    },
    {
      "from_profession": "aerospace_engineer",
      "to_profession": "robotics_engineer",
      "skill_overlap_percentage": 55,
      "skills_to_acquire": ["embedded_systems", "ROS"],
      "difficulty": "moderate"
    }
  ]
}
```

**We have this data. We're not using it for proactive discovery.**

---

## Implementation

### Phase 1: Discovery Service

Create a new service that computes discovery paths from user profile.

```
backend/services/intelligence/discovery_service.py (NEW)
```

**Core function:**
```python
def compute_discovery_paths(user_profile: dict) -> DiscoveryResult:
    """
    Given user's role, skills, education - find hidden career paths.

    This runs AFTER fact filtering and classification (Steps 4-6).
    It does NOT filter - it suggests new directions.

    Uses:
    - career_transition_paths from skill_profession_mappings.json
    - profession_to_industries.json for industry expansion
    - skills.json for skill transferability

    Returns paths the user DIDN'T search for but SHOULD explore.
    """
    user_role = user_profile.get("target_role", "")
    user_skills = user_profile.get("skills", [])
    user_education = user_profile.get("education", "")

    paths = []

    # 1. Find career transitions from role
    if user_role:
        transitions = get_career_transitions(user_role)
        for t in transitions:
            paths.append(DiscoveryPath(
                suggested_industry=get_industries_for_role(t["to_profession"]),
                reason=f"{t['skill_overlap_percentage']}% skill overlap",
                transferable_skills=get_overlapping_skills(user_role, t["to_profession"]),
                skill_gap=t["skills_to_acquire"],
                opportunity_signal=compute_opportunity_signal(t["to_profession"])
            ))

    # 2. Find industries where user skills are rare
    for skill in user_skills:
        undervalued_industries = find_undervalued_industries(skill)
        for ind in undervalued_industries:
            paths.append(DiscoveryPath(
                suggested_industry=ind,
                reason=f"Your {skill} skill is rare in {ind}",
                transferable_skills=[skill],
                skill_gap=[],
                opportunity_signal="High demand, low applicant density"
            ))

    # 3. Deduplicate and rank
    paths = deduplicate_and_rank(paths, max_paths=5)

    return DiscoveryResult(
        paths=paths,
        user_didnt_search=extract_industries(paths),
        hidden_strength=compute_hidden_strength(user_profile)
    )
```

**Output structure:**
```python
@dataclass
class DiscoveryPath:
    suggested_industry: str       # "Robotics"
    reason: str                   # "Your control systems background transfers directly"
    transferable_skills: List[str]  # ["MATLAB", "Control Theory", "Systems Design"]
    skill_gap: List[str]          # ["ROS", "Embedded C"]
    opportunity_signal: str       # "High demand, low applicant density"

@dataclass
class DiscoveryResult:
    paths: List[DiscoveryPath]    # Max 5 high-quality suggestions
    user_didnt_search: List[str]  # Industries they should explore
    hidden_strength: str          # "Your fluid dynamics is rare in Wind Energy"
```

### Phase 2: Integration with /browse

**File:** `backend/services/user/browse_service.py`

```python
async def get_browse_companies(...):
    # Steps 1-6: Search, filter impossible, classify, tier
    companies = await search_and_tier_companies(...)

    # Step 7: Discovery
    discovery = compute_discovery_paths(user_profile)

    return {
        "companies": companies,
        "discovery_suggestions": discovery.paths,  # NEW
        "discovery_message": discovery.hidden_strength  # NEW
    }
```

**File:** `frontend/components/discovery/DiscoveryBanner.tsx` (NEW)

```tsx
interface DiscoveryBannerProps {
    suggestions: DiscoveryPath[];
    message: string;
    onSuggestionClick: (industry: string) => void;
}

export function DiscoveryBanner({ suggestions, message, onSuggestionClick }: DiscoveryBannerProps) {
    if (!suggestions?.length) return null;

    return (
        <div className="discovery-banner">
            <h3>💡 Your background is also valued in:</h3>
            <div className="industry-chips">
                {suggestions.map(s => (
                    <button
                        key={s.suggested_industry}
                        onClick={() => onSuggestionClick(s.suggested_industry)}
                        title={s.reason}
                    >
                        {s.suggested_industry}
                    </button>
                ))}
            </div>
            <p className="discovery-message">{message}</p>
        </div>
    );
}
```

### Phase 3: Integration with /chat

**File:** `backend/graph/workflow/nodes/generate_response.py`

```python
async def generate_response(state: GraphState) -> GraphState:
    # Generate response text for search results
    response_text = await generate_chat_response(...)

    # Step 7: Add discovery if search was performed
    if state.get("search_results") and state.get("user_profile"):
        discovery = compute_discovery_paths(state["user_profile"])

        if discovery.paths:
            response_text += f"\n\n💡 **Discovery insight:** {discovery.hidden_strength}\n"
            for path in discovery.paths[:3]:
                response_text += f"• {path.suggested_industry} ({path.reason})\n"
            response_text += "\nWould you like me to search for companies in any of these industries?"

    return {
        **state,
        "response": response_text,
        "discovery_paths": discovery.paths if discovery else []
    }
```

---

## When Discovery Banner Appears

| Scenario | /browse | /chat |
|----------|---------|-------|
| First search with profile | ✅ Show banner | ✅ Include in response |
| Narrow search (few results) | ✅ Show banner prominently | ✅ Suggest alternatives |
| Broad search (many results) | ⚠️ Show banner subtly | ⚠️ Optional mention |
| User clicks discovery suggestion | Trigger new search | Trigger new search |
| User says "Don't use my profile" | N/A | Skip discovery |

---

## The Journey We're Building

```
FRUSTRATED JOB SEEKER
"I can't find the right job on LinkedIn"
        │
        ▼
┌─────────────────────────────────────────────────────────────────────┐
│  0. IMPOSSIBLE JOBS REMOVED (GPT 5.2 Step 4)                        │
│     Language, level, location filters applied                       │
│     Every remaining job is at least POSSIBLE                        │
└─────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────┐
│  1. CLASSIFICATION (GPT 5.2 Steps 5-6)                              │
│     Jobs classified: ROLE | SKILLS | NONE                           │
│     Companies tiered: A | B | C                                     │
└─────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────┐
│  2. DISCOVERY (OUR DIFFERENTIATOR) ← THIS PLAN                      │
│     "You should look at Robotics, not just Aerospace"               │
│     "Your fluid dynamics → Oil & Gas is a hidden path"              │
│     "Wind Energy companies struggle to hire your profile"           │
│                                                                     │
│     USER DIDN'T KNOW THIS. WE TELL THEM.                            │
└─────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────┐
│  3. FIT                                                             │
│     "Why you'd fit at this company"                                 │
│     (Already exists in company cards)                               │
└─────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────┐
│  4. POSITIONING                                                     │
│     "How to position yourself"                                      │
│     (Already exists in company cards)                               │
└─────────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────┐
│  5. GTM (Future - separate plan)                                    │
│     Sales funnel, outreach strategy                                 │
└─────────────────────────────────────────────────────────────────────┘
```

---

## What We Have vs What We Need

### Already Built ✅
- Fact filtering (language, level, location) - Step 4
- Role matching (Tier A) - Step 5-6
- Skills matching (Tier B) - Step 5-6
- Industry adjacency labeling (Tier C) - Step 5-6
- "Why you'd fit" (company cards) - Step 8
- "How to position" (company cards) - Step 8
- Ontology files with rich mappings

### Missing ❌ (THIS PLAN)
- **Discovery Service**: Proactively compute industries/roles user should explore
- **Discovery Banner (/browse)**: UI component showing suggestions after search
- **Discovery Response (/chat)**: Include suggestions in chat responses

---

## Files to Create/Modify

| File | Action | Purpose |
|------|--------|---------|
| `backend/services/intelligence/discovery_service.py` | CREATE | Core discovery logic |
| `backend/services/user/browse_service.py` | MODIFY | Add discovery to browse response |
| `backend/graph/workflow/nodes/generate_response.py` | MODIFY | Add discovery to chat response |
| `frontend/components/discovery/DiscoveryBanner.tsx` | CREATE | UI for discovery suggestions |

---

## The Key Difference from Job Boards

| LinkedIn/Indeed | Us |
|-----------------|-----|
| "Here are Aerospace jobs" | "Here are Aerospace jobs, AND you should explore Robotics, Wind Energy" |
| Shows what you searched | **Tells you what to search** |
| Reactive | **Proactive** |
| Match engine | **Discovery engine** |
| "Where can you work?" | **"Where are you UNDERVALUED?"** |

---

## Verification

Test with Aerospace Engineer profile:

1. **Setup:** User profile has role="Aerospace Engineer", skills=["MATLAB", "CFD", "Control Systems"]

2. **Test /browse:**
   - User clicks "Matches"
   - Step 4: Impossible jobs removed (Dutch jobs, wrong level, etc.)
   - Steps 5-6: Companies tiered A/B/C
   - Step 7: Discovery Banner shows: "Also explore: Robotics, Wind Energy, Autonomous Vehicles"
   - User clicks "Robotics" → new search triggered

3. **Test /chat:**
   - User says "Show me aerospace companies in London"
   - Step 4-6: Filter, classify, tier
   - Step 7: Response includes discovery insight
   - "💡 Your aerospace background also transfers to: Robotics, Wind Energy..."
   - User says "Show me robotics" → new search triggered

4. **Verify discovery accuracy:**
   - Robotics suggestion based on `career_transition_paths` (70% overlap)
   - Wind Energy based on skill transferability (CFD is rare there)
   - Each suggestion has explainable reason from ontology

5. **Verify GPT 5.2 compliance:**
   - Discovery runs AFTER fact filtering (Step 4)
   - Discovery does NOT use preferences to filter
   - Discovery suggests based on role, skills, education - not salary/culture

---

## Next Steps

1. [ ] Read ontology files to understand exact structure of career_transition_paths
2. [ ] Create DiscoveryService with compute_discovery_paths()
3. [ ] Integrate with browse_service.py (add discovery to response)
4. [ ] Integrate with generate_response.py (add discovery to chat)
5. [ ] Build DiscoveryBanner.tsx component
6. [ ] Test with Aerospace Engineer example
7. [ ] Expand to other profiles (Sales Ops → RevOps, Marketing → Growth, etc.)

---

## Related Plans

- **HARD_CONSTRAINT_FILTERING_PLAN.md**: Defines Steps 1-4 (fact filtering)
- **CAREER_INTELLIGENCE_DIFF.md**: Documents the classification system (Steps 5-6)
