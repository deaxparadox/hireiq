# Semantic Graph Implementation Plan

**Document Date:** 2026-01-15
**Status:** Implementation Blueprint
**Implements:** Phase 4a of Career Intelligence Roadmap
**Prerequisite:** Phase 1 complete (commit 1b21df2)

---

## Executive Summary

We have a rich semantic graph in our ontology files that is **largely unused**. This plan details how to traverse it intelligently for career decision support.

**Current state:** Only skill adjacency (Python → Django) is implemented
**Target state:** Question-driven graph traversal that answers "Where are you undervalued?"

---

## 0. The Core Insight (GPT 5.2)

### 0.1 What We Are NOT Building

```
❌ "Show everywhere you could work"     → Generic, noisy, useless
❌ "Semantic expansion by default"      → Inflates results, loses trust
❌ Adjacency = Recommendation           → Wrong equation
❌ Traversal = Advantage                → Wrong equation
```

### 0.2 What We ARE Building

```
✅ "Where are you UNDERVALUED relative to competition?"
✅ Constrained, question-driven graph walks
✅ CareerOpportunity objects that power ONLY Tier C
✅ Small, specific, explainable, strategic recommendations
```

### 0.3 The Three-Layer Model (Non-Negotiable)

```
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 3: CAREER INTELLIGENCE (THIS PLAN)                       │
│  ─────────────────────────────────────────                      │
│  Question: "Where do you have LEVERAGE?"                        │
│                                                                 │
│  Requires:                                                      │
│    • Ontology paths (Layer 1)                                   │
│    • User profile (role, seniority, visa)                       │
│    • Market signals (job volume vs applicants)                  │
│    • Distance penalties (role transition cost)                  │
│                                                                 │
│  Output: CareerOpportunity objects for Tier C ONLY              │
├─────────────────────────────────────────────────────────────────┤
│  LAYER 2: ELIGIBILITY & FIT (DONE)                              │
│  ─────────────────────────────────                              │
│  • MatchClass (ROLE | SKILLS | NONE)                            │
│  • Tier truth (A = role, B = skills, C = explore)               │
│  • Honest labels                                                │
│  • FROZEN - this plan cannot change Layer 2                     │
├─────────────────────────────────────────────────────────────────┤
│  LAYER 1: ONTOLOGY (DONE)                                       │
│  ─────────────────────────                                      │
│  • skills.json, professions.json, industries.json               │
│  • Cross-mappings (profession→industry, etc.)                   │
│  • career_transition_paths                                      │
│  • Raw data, no intelligence                                    │
└─────────────────────────────────────────────────────────────────┘
```

### 0.4 The Key Equation

```
Adjacency ≠ Recommendation
Traversal ≠ Advantage
Inference ≠ Truth

You only earn the right to do Layer 3 after Layer 2 invariants exist.
We did that. Now we can proceed.
```

---

## 1. The Semantic Graph We Have

### 1.1 Entity Files (Nodes)

| File | Size | Entities | Key Fields |
|------|------|----------|------------|
| `skills.json` | 527KB | 1,015 skills | `related_skills`, `synonyms`, `category` |
| `professions.json` | 267KB | 550 professions | `synonyms`, `isco_code`, `subcategories` |
| `industries.json` | 195KB | 377 industries | `synonyms`, `naics_codes`, `keywords` |
| `education.json` | 131KB | 130 fields | `isced_code`, `synonyms` |
| `locations.json` | 128KB | 74 regions | `database_locations`, `synonyms` |
| `career_levels.json` | 29KB | 12 levels | IC1-IC6, M1-M6 |

### 1.2 Mapping Files (Edges)

| File | Size | Mappings | Edge Type |
|------|------|----------|-----------|
| `skill_profession_mappings.json` | 1.7MB | 450 | Profession → Skills (with proficiency levels) |
| `profession_to_industries.json` | 684KB | 569 | Profession → Industries (with employment_share) |
| `industry_to_professions.json` | 612KB | 234 | Industry → Professions (reverse lookup) |
| `education_to_professions.json` | 83KB | 930 | Education → Professions (with confidence) |
| `education_to_industries.json` | 73KB | — | Education → Industries |

### 1.3 Special Structures in skill_profession_mappings.json

```json
{
  "career_transition_paths": [
    {
      "from_profession": "software_engineer",
      "to_profession": "machine_learning_engineer",
      "skill_overlap_percentage": 60,
      "skills_to_acquire": ["SK111", "SK116", "SK119"],
      "difficulty": "moderate"
    }
  ],
  "skill_clusters": {
    "python_data_stack": {
      "skills": ["SK001", "SK113", "SK114", "SK115"],
      "common_professions": ["data_scientist", "ml_engineer"]
    }
  }
}
```

---

## 2. Graph Traversal Patterns

### 2.1 Single-Hop Queries (Currently Possible)

```
Skill → Related Skills          (skill adjacency - IMPLEMENTED)
Profession → Synonyms           (role matching - IMPLEMENTED)
Industry → Synonyms             (industry matching - IMPLEMENTED)
```

### 2.2 Multi-Hop Queries (NOT YET IMPLEMENTED)

```
Profession → Skills             (What skills does this role need?)
Profession → Industries         (Where does this role work?)
Education → Professions         (What roles can this degree do?)
Education → Industries          (What industries value this degree?)
Profession → Adjacent Roles     (What roles can they transition to?)
```

### 2.3 Complex Graph Walks (THE OPPORTUNITY)

```
User Profile
    │
    ├─► target_role: "Aerospace Engineer"
    │       │
    │       ├─► [profession_to_industries] → Aerospace, Automotive, Space Tech...
    │       │
    │       ├─► [skill_profession_mappings] → Physics, MATLAB, CAD, Systems...
    │       │
    │       └─► [career_transition_paths] → Mechanical Engineer (70% overlap)
    │                   │
    │                   └─► [profession_to_industries] → Manufacturing, Robotics...
    │
    └─► education: "Aerospace Engineering"
            │
            └─► [education_to_professions] → Aerospace Engineer, Mechanical Engineer...
```

---

## 3. Implementation Architecture

### 3.1 New Service: SemanticGraphService

```python
# backend/services/intelligence/semantic_graph_service.py

class SemanticGraphService:
    """
    Traverses the ontology graph to compute semantic adjacencies.

    This service is READ-ONLY. It computes adjacencies but NEVER
    changes MatchClass or Tier (per Phase 1 invariants).
    """

    def __init__(self):
        self._load_ontology_files()
        self._build_indices()

    # === SINGLE-HOP QUERIES ===

    def get_profession_skills(self, profession: str) -> List[SkillRequirement]:
        """What skills does this profession need?"""
        pass

    def get_profession_industries(self, profession: str) -> List[IndustryMatch]:
        """What industries hire this profession?"""
        pass

    def get_education_professions(self, education: str) -> List[ProfessionPath]:
        """What professions can this education lead to?"""
        pass

    def get_adjacent_professions(self, profession: str) -> List[CareerTransition]:
        """What professions can this role transition to?"""
        pass

    # === MULTI-HOP QUERIES ===

    def get_expanded_industries(self, profession: str) -> List[IndustryMatch]:
        """
        Industries where this profession works + industries where
        adjacent professions work.

        Example: Aerospace Engineer → [Aerospace, Automotive, Space Tech]
                 + Mechanical Engineer (adjacent) → [Manufacturing, Robotics]
        """
        pass

    def get_inferred_skills(self, profession: str, education: str) -> List[str]:
        """
        Skills inferred from profession + education.

        Example: Aerospace Engineer + Aerospace Engineering degree
                 → [Physics, MATLAB, CAD, Systems Engineering, Fluid Dynamics]
        """
        pass

    def get_career_expansion_map(self, user_profile: UserProfile) -> CareerExpansionResult:
        """
        Full career expansion analysis:
        - Current role → skills, industries
        - Adjacent roles → expanded industries
        - Education → additional role paths
        - Skill gaps for transitions
        """
        pass
```

### 3.2 Data Structures

```python
# backend/models/semantic_graph.py

from dataclasses import dataclass
from typing import List, Optional
from enum import Enum

class EdgeType(Enum):
    PROFESSION_TO_SKILL = "profession_to_skill"
    PROFESSION_TO_INDUSTRY = "profession_to_industry"
    EDUCATION_TO_PROFESSION = "education_to_profession"
    CAREER_TRANSITION = "career_transition"
    SKILL_ADJACENCY = "skill_adjacency"

@dataclass
class SkillRequirement:
    skill_id: str
    skill_name: str
    proficiency_level: str  # basic, intermediate, advanced, expert
    requirement_type: str   # required, preferred, nice_to_have
    source_profession: str

@dataclass
class IndustryMatch:
    industry_key: str
    industry_name: str
    employment_share: float  # 0.0 - 1.0
    confidence: float
    via_profession: str      # Which profession led to this industry
    hop_distance: int        # 1 = direct, 2 = via adjacent profession

@dataclass
class ProfessionPath:
    profession_key: str
    profession_name: str
    confidence: float
    pathway_type: str        # direct, specialized, transitional
    entry_level: str         # bachelor, master, etc.
    experience_required: str

@dataclass
class CareerTransition:
    from_profession: str
    to_profession: str
    skill_overlap_percentage: float
    skills_to_acquire: List[str]
    difficulty: str          # easy, moderate, hard
    transition_cost: float   # 0.0-1.0, higher = harder to transition

class CompetitionLevel(Enum):
    """Market competition for a role/industry combination."""
    VERY_LOW = "very_low"    # < 50 applicants/job
    LOW = "low"              # 50-100 applicants/job
    MEDIUM = "medium"        # 100-300 applicants/job
    HIGH = "high"            # 300-500 applicants/job
    VERY_HIGH = "very_high"  # > 500 applicants/job
    UNKNOWN = "unknown"      # No market data available

@dataclass
class CareerOpportunity:
    """
    THE KEY DATA STRUCTURE (GPT 5.2)

    This is NOT "where can you work?"
    This IS "where are you UNDERVALUED?"

    Powers Tier C explanations ONLY. Never changes tiers.
    """
    target_role: str              # The role being recommended
    source_role: str              # User's current role
    target_industry: str          # Industry where opportunity exists
    transferability_score: float  # 0.0-1.0, skill overlap
    skill_gap: List[str]          # Skills user needs to acquire
    transition_cost: float        # 0.0-1.0, effort to transition
    competition_level: CompetitionLevel  # Market signal
    job_volume: int               # Number of open jobs
    reason: str                   # Human-readable explanation

    # Example:
    # CareerOpportunity(
    #     target_role="Systems Engineer",
    #     source_role="Aerospace Engineer",
    #     target_industry="Robotics",
    #     transferability_score=0.72,
    #     skill_gap=["Embedded C"],
    #     transition_cost=0.28,
    #     competition_level=CompetitionLevel.LOW,
    #     job_volume=45,
    #     reason="High skill overlap + low applicant density"
    # )

@dataclass
class CareerIntelligenceResult:
    """
    Strategic career opportunities - NOT a generic list.

    This is constrained, question-driven, explainable.
    Small number of high-quality recommendations.
    """

    # The core question this answers
    question: str  # "Where are you undervalued relative to competition?"

    # Top opportunities (max 5, ranked by leverage)
    opportunities: List[CareerOpportunity]

    # Why these were selected
    selection_criteria: str

    # What was filtered OUT (transparency)
    filtered_out_count: int
    filter_reason: str  # "Excluded 23 paths due to high competition"

    # Inferred context (for explanation)
    inferred_skills: List[str]
    primary_industries: List[str]

@dataclass
class CareerExpansionResult:
    """
    DEPRECATED: Use CareerIntelligenceResult instead.

    This was the "show everything" approach - now replaced
    with constrained, strategic recommendations.
    """

    # Direct matches
    primary_industries: List[IndustryMatch]
    inferred_skills: List[SkillRequirement]

    # Via adjacent professions
    adjacent_professions: List[CareerTransition]
    expanded_industries: List[IndustryMatch]

    # Via education
    alternative_professions: List[ProfessionPath]

    # Skill gaps
    skill_gaps_for_adjacent: Dict[str, List[str]]  # profession → skills needed
```

### 3.3 Integration Points

```python
# Integration with existing services

class CompanyTieringService:
    """Existing service - enhanced with semantic graph."""

    def __init__(self):
        self.semantic_graph = SemanticGraphService()

    def classify_job(self, job: dict, target_role: str, user_skills: List[str]) -> Tuple[MatchClass, str]:
        """
        UNCHANGED - classification logic stays the same.
        Semantic graph does NOT affect classification.
        """
        # ... existing code ...

    def get_tier_c_explanation(self, company: dict, user_profile: dict) -> str:
        """
        NEW - uses semantic graph for rich Tier C explanations.

        Example output:
        "You're an Aerospace Engineer. This automotive company hires:
         - Mechanical Engineers (70% skill overlap with your role)
         - Systems Engineers (your MATLAB/CAD skills transfer)

         Industry context: Automotive is adjacent to Aerospace
         (both need propulsion, materials science, systems integration)"
        """
        expansion = self.semantic_graph.get_career_expansion_map(user_profile)
        # ... generate explanation ...
```

---

## 4. The Aerospace Engineer Example

### 4.1 User Profile

```python
user_profile = {
    "target_role": "Aerospace Engineer",
    "education": "Aerospace Engineering",
    "skills": ["MATLAB", "CAD", "Python"],  # Explicit skills
    "years_experience": 5
}
```

### 4.2 WRONG Approach (Generic Expansion)

```python
# ❌ WRONG: "Show everywhere you could work"
expansion = semantic_graph.get_career_expansion_map(user_profile)

# This returns 30+ industries, 50+ possible roles
# Generic, noisy, no strategic value
# "You can work anywhere!" = useless advice
```

### 4.3 RIGHT Approach (Strategic Intelligence)

```python
# ✅ RIGHT: "Where are you undervalued?"
result = career_intelligence.get_strategic_opportunities(user_profile)

# This returns 3-5 HIGH-LEVERAGE opportunities
# Constrained, specific, actionable

CareerIntelligenceResult(
    question="Where are you undervalued relative to competition?",

    opportunities=[
        CareerOpportunity(
            target_role="Systems Engineer",
            source_role="Aerospace Engineer",
            target_industry="Robotics",
            transferability_score=0.72,
            skill_gap=["Embedded C"],
            transition_cost=0.28,
            competition_level=CompetitionLevel.LOW,  # KEY SIGNAL
            job_volume=45,
            reason="High skill overlap + low applicant density in robotics"
        ),
        CareerOpportunity(
            target_role="Propulsion Engineer",
            source_role="Aerospace Engineer",
            target_industry="Clean Energy",
            transferability_score=0.75,
            skill_gap=[],  # No gap!
            transition_cost=0.15,
            competition_level=CompetitionLevel.VERY_LOW,
            job_volume=23,
            reason="Wind turbine companies struggle to hire - your aero skills are rare"
        ),
        CareerOpportunity(
            target_role="Controls Engineer",
            source_role="Aerospace Engineer",
            target_industry="Autonomous Vehicles",
            transferability_score=0.68,
            skill_gap=["ROS", "Computer Vision"],
            transition_cost=0.35,
            competition_level=CompetitionLevel.MEDIUM,
            job_volume=120,
            reason="Your flight control background transfers to vehicle autonomy"
        ),
    ],

    selection_criteria="Ranked by: (transferability × (1/competition)) - transition_cost",

    filtered_out_count=27,
    filter_reason="Excluded 27 paths: 15 high competition, 8 low job volume, 4 high transition cost",

    inferred_skills=["Physics", "Systems Engineering", "Fluid Dynamics", "MATLAB", "CAD"],
    primary_industries=["Aerospace & Defense", "Space Technology", "Automotive"]
)
```

### 4.4 User-Facing Output (Strategic, Not Generic)

```
CAREER INTELLIGENCE FOR: Aerospace Engineer

Question: Where do you have LEVERAGE?

TOP 3 OPPORTUNITIES (ranked by strategic advantage):

1. SYSTEMS ENGINEER → ROBOTICS
   Transferability: 72%  |  Competition: LOW  |  Jobs: 45
   Skill gap: Embedded C (1 skill)
   Why: "Robotics companies need systems thinking -
         aerospace engineers are rare applicants here"

2. PROPULSION ENGINEER → CLEAN ENERGY
   Transferability: 75%  |  Competition: VERY LOW  |  Jobs: 23
   Skill gap: None
   Why: "Wind turbine aerodynamics is your exact skillset -
         this industry struggles to hire"

3. CONTROLS ENGINEER → AUTONOMOUS VEHICLES
   Transferability: 68%  |  Competition: MEDIUM  |  Jobs: 120
   Skill gap: ROS, Computer Vision (2 skills)
   Why: "Flight control ↔ vehicle control -
         your background is directly applicable"

────────────────────────────────────────────────
FILTERED OUT: 27 paths (high competition, low volume, or high transition cost)
────────────────────────────────────────────────

This is not "where can you apply?"
This is "where do you have an UNFAIR ADVANTAGE?"
```

### 4.5 The Key Difference

| Generic Expansion | Strategic Intelligence |
|-------------------|----------------------|
| "You could work in 30 industries" | "You have leverage in 3 specific places" |
| Shows all possible paths | Filters to high-value opportunities |
| No market signals | Uses competition level to rank |
| No transition cost | Penalizes hard transitions |
| Encourages but doesn't guide | Specific, actionable recommendations |
| "You can work anywhere!" | "Here's where you're UNDERVALUED" |

---

## 5. Implementation Plan

### 5.1 Phase 1: Core Graph Service (This Sprint)

```
Files to create:
├── backend/services/intelligence/
│   ├── __init__.py
│   ├── semantic_graph_service.py      # Core graph traversal
│   └── graph_models.py                # Data structures

Tests to create:
├── backend/tests/unit/
│   └── test_semantic_graph_service.py
        ├── test_profession_to_skills()
        ├── test_profession_to_industries()
        ├── test_career_transitions()
        ├── test_multi_hop_expansion()
        └── test_aerospace_engineer_example()
```

### 5.2 Phase 2: Integration with Tiering

```
Files to modify:
├── backend/services/tiering/
│   └── company_tiering_service.py
        └── Add get_tier_c_explanation() using semantic graph

Tests to add:
├── backend/tests/validation/
│   └── test_career_intelligence_invariants.py
        └── test_semantic_graph_never_changes_tier()
```

### 5.3 Phase 3: API Exposure

```
Files to modify:
├── backend/main.py or backend/routes/
│   └── Add endpoint: GET /api/career-intelligence/{user_id}
        └── Returns CareerIntelligenceResult for user

Response example:
{
    "question": "Where are you undervalued relative to competition?",
    "opportunities": [
        {
            "target_role": "Systems Engineer",
            "target_industry": "Robotics",
            "transferability_score": 0.72,
            "skill_gap": ["Embedded C"],
            "competition_level": "low",
            "job_volume": 45,
            "reason": "High skill overlap + low applicant density"
        }
    ],
    "filtered_out_count": 27,
    "filter_reason": "Excluded due to high competition or transition cost"
}
```

---

## 6. Invariant Preservation

### 6.1 What Career Intelligence DOES (GPT 5.2)

- Answers "Where are you UNDERVALUED?" (not "where can you work?")
- Computes strategic opportunities with competition signals
- Filters to small, high-leverage recommendations (max 5)
- Generates Tier C explanations with REASONS
- Uses transition cost to penalize hard pivots
- Shows what was filtered out (transparency)

### 6.2 What Semantic Graph NEVER DOES

```python
# PROHIBITED - semantic graph cannot change classification

def classify_job(...):
    # This logic is FROZEN from Phase 1
    if is_role_match(job_title, target_role):
        return MatchClass.ROLE
    elif is_skills_match(job, user_skills):
        return MatchClass.SKILLS
    else:
        return MatchClass.NONE

    # NEVER:
    # if semantic_graph.is_adjacent_profession(job_title, target_role):
    #     return MatchClass.ROLE  # PROHIBITED
```

### 6.3 Test to Enforce

```python
def test_semantic_graph_never_changes_classification():
    """CRITICAL: Graph queries cannot affect MatchClass or Tier."""

    user = {"target_role": "Aerospace Engineer", "skills": ["MATLAB"]}
    job = {"title": "Mechanical Engineer", "skills": ["MATLAB", "CAD"]}

    # Mechanical Engineer is ADJACENT to Aerospace Engineer (70% overlap)
    # But it's still NOT a role match

    match_class, _ = classify_job(job, user["target_role"], user["skills"])

    # Must be SKILLS, not ROLE
    assert match_class == MatchClass.SKILLS, \
        "Adjacent professions must NOT upgrade to ROLE match"
```

---

## 7. Files Changed Summary

| Action | File | Purpose |
|--------|------|---------|
| CREATE | `backend/services/intelligence/__init__.py` | Package init |
| CREATE | `backend/services/intelligence/semantic_graph_service.py` | Core graph traversal |
| CREATE | `backend/services/intelligence/graph_models.py` | Data structures |
| CREATE | `backend/tests/unit/test_semantic_graph_service.py` | Unit tests |
| MODIFY | `backend/services/tiering/company_tiering_service.py` | Add Tier C explanation |
| MODIFY | `backend/tests/validation/test_career_intelligence_invariants.py` | Add invariant test |
| MODIFY | `backend/main.py` | Add API endpoint (optional) |

---

## 8. Verification

### 8.1 Aerospace Engineer Test Case

```python
def test_aerospace_engineer_full_expansion():
    """The example from the plan must work."""

    service = SemanticGraphService()

    result = service.get_career_expansion_map({
        "target_role": "Aerospace Engineer",
        "education": "Aerospace Engineering",
        "skills": ["MATLAB", "CAD", "Python"]
    })

    # Primary industries
    assert any(i.industry_name == "Aerospace & Defense" for i in result.primary_industries)

    # Inferred skills
    skill_names = [s.skill_name.lower() for s in result.inferred_skills]
    assert "physics" in skill_names or "systems engineering" in skill_names

    # Adjacent professions
    adjacent_names = [a.to_profession.lower() for a in result.adjacent_professions]
    assert "mechanical engineer" in adjacent_names or "systems engineer" in adjacent_names

    # Expanded industries (via adjacent)
    assert len(result.expanded_industries) > len(result.primary_industries)
```

### 8.2 Invariant Test

```python
def test_classification_unchanged_by_graph():
    """Graph expansion must not affect MatchClass."""

    # Before: classify_job result
    match_class_before, _ = classify_job(
        {"title": "Mechanical Engineer", "skills": ["MATLAB"]},
        "Aerospace Engineer",
        ["MATLAB"]
    )

    # After: same call with semantic graph loaded
    service = SemanticGraphService()
    _ = service.get_career_expansion_map({"target_role": "Aerospace Engineer"})

    match_class_after, _ = classify_job(
        {"title": "Mechanical Engineer", "skills": ["MATLAB"]},
        "Aerospace Engineer",
        ["MATLAB"]
    )

    assert match_class_before == match_class_after == MatchClass.SKILLS
```

---

## 9. Difference from Phase 2-4 Roadmap

| Document | Purpose |
|----------|---------|
| `CAREER_INTELLIGENCE_PHASE_2_4_ROADMAP.md` | **WHAT** to build (architectural contract) |
| `SEMANTIC_GRAPH_IMPLEMENTATION.md` (this) | **HOW** to build career intelligence (implementation blueprint) |

The Roadmap says:
> "Phase 4a: Use ontology for transferability, adjacent roles"

This document specifies:
- **The core insight** (Section 0): GPT 5.2 guidance on constrained, strategic intelligence
- **Three-layer model**: L1 Ontology → L2 Eligibility → L3 Intelligence
- **Key data structures**: `CareerOpportunity` with competition_level, `CareerIntelligenceResult`
- **The right question**: "Where are you undervalued?" not "Where can you work?"
- **Filtering logic**: Show max 5 opportunities, explain what was filtered out
- **Aerospace example**: WRONG vs RIGHT approach comparison
- **Integration points**: How this powers Tier C explanations
- **Invariant tests**: Ensure classification is never affected

---

## 10. Next Steps

1. [ ] Review and approve this plan
2. [ ] Create `CareerIntelligenceService` with strategic opportunity computation
3. [ ] Implement competition signal (start with job_volume as proxy)
4. [ ] Add transition cost calculation from ontology
5. [ ] Build filtering + ranking logic: `(transferability × (1/competition)) - transition_cost`
6. [ ] Write tests for Aerospace Engineer example
7. [ ] Integrate with Tier C explanation generation
8. [ ] Add invariant test to prevent classification changes
9. [ ] (Phase 4b) Add real market data APIs for competition signals

---

## 11. Data Availability for Competition Signals

### 11.1 Available Now (Phase 4a)

| Signal | Source | Status |
|--------|--------|--------|
| Job volume per company | `jobs` table | ✅ Available |
| Job volume per role/industry | Aggregation | ✅ Can compute |
| Skill overlap | Ontology | ✅ Available |
| Transition paths | `career_transition_paths` | ✅ Available |
| Industry employment share | `profession_to_industries.json` | ✅ Available |

### 11.2 Requires External Data (Phase 4b)

| Signal | Source | Status |
|--------|--------|--------|
| Applicant count per job | LinkedIn/Indeed API | ❌ Not available |
| Industry growth rate | BLS/Economic data | ❌ Not available |
| Salary by role/industry | Compensation APIs | ❌ Not available |

### 11.3 Proxy Strategy for Phase 4a

```
competition_level = f(job_volume, industry_size, role_rarity)

Where:
  - High job volume + rare role = LOW competition (good for user)
  - Low job volume + common role = HIGH competition (bad for user)
  - Use employment_share as industry_size proxy
  - Use ontology profession count as role_rarity proxy
```

---

## Document Control

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-01-15 | Claude + Human | Initial implementation plan |
| 1.1 | 2026-01-15 | Claude + Human | Added GPT 5.2 insights: constrained intelligence, CareerOpportunity with competition_level, right vs wrong approach comparison |
