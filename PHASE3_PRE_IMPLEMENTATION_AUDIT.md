# Phase 3: Pre-Implementation Audit - COMPLETE
# Career Intelligence Service
# Date: 2024-12-08
# Status: ✅ AUDIT COMPLETE - READY TO IMPLEMENT

---

## 🎯 EXECUTIVE SUMMARY

**FINDING: All Required Data and Infrastructure Exist**

The audit confirms that:
1. ✅ **OntologyCache has all required data files loaded** (skill_profession_mappings, career_levels, profession_to_industries)
2. ✅ **Services directory exists** with established patterns to follow
3. ✅ **Enrichment node is the perfect integration point**
4. ✅ **Profile data is available** (current_role, skills, years_experience, target_role)
5. ✅ **No architectural blockers** - implementation can proceed

**RECOMMENDATION: Proceed with CareerIntelligenceService implementation**

---

## ═══════════════════════════════════════════════════════════════════════════════
## AUDIT STEP 1: Examine OntologyCache API - FINDINGS
## ═══════════════════════════════════════════════════════════════════════════════

### OntologyCache Public Methods

✅ **All required getter methods exist:**

```python
# Data accessor methods (lines 663-729)
def get_education_taxonomy(self) -> Dict[str, Any]
def get_industry_taxonomy(self) -> Dict[str, Any]
def get_profession_taxonomy(self) -> Dict[str, Any]
def get_skills(self) -> Dict[str, Any]
def get_languages(self) -> Dict[str, Any]
def get_career_levels(self) -> Dict[str, Any]                    # ← NEEDED
def get_education_to_profession_mappings(self) -> Dict[str, Any]
def get_profession_to_industry_mappings(self) -> Dict[str, Any]  # ← NEEDED
def get_industry_to_profession_mappings(self) -> Dict[str, Any]
def get_education_to_industry_mappings(self) -> Dict[str, Any]
def get_skill_profession_mappings(self) -> Dict[str, Any]        # ← NEEDED
def get_locations(self) -> Dict[str, Any]
```

### Data Attributes Loaded at Startup

✅ **All three required files are loaded:**

| Attribute | Status | Line | File |
|-----------|--------|------|------|
| `self.skill_profession_mappings` | ✅ EXISTS | 188, 526 | `skill_profession_mappings.json` |
| `self.career_levels` | ✅ EXISTS | 187, 504 | `career_levels.json` |
| `self.profession_to_industry` | ✅ EXISTS | 179, 559 | `profession_to_industries.json` |

### Existing Methods We Can Reuse

1. **`get_skill_profession_mappings()`** - Returns profession skill requirements
2. **`get_career_levels()`** - Returns IC/Management career tracks
3. **`get_profession_to_industry_mappings()`** - Returns industry distribution for professions
4. **`normalize_term()`** - Normalizes user's role to canonical form
5. **`get_relationships()`** - Gets cross-ontology relationships (profession→industry already implemented)

### Methods We Need to Add to OntologyCache

**NONE** ✅ All necessary data access methods already exist!

---

## ═══════════════════════════════════════════════════════════════════════════════
## AUDIT STEP 2: Examine Ontology JSON File Structures - FINDINGS
## ═══════════════════════════════════════════════════════════════════════════════

### SKILL_PROFESSION_MAPPINGS.JSON STRUCTURE

**File:** `backend/ontologies/skill_profession_mappings.json`

```json
{
  "profession_skill_requirements": {
    "software_engineer": {
      "canonical_name": "Software Engineer",
      "career_levels": {
        "IC1": {
          "level_name": "Junior Software Engineer",
          "required_skills": [
            {
              "skill_id": "SK001",
              "skill_name": "Python",
              "min_proficiency": "basic",
              "importance": "high"
            }
          ],
          "preferred_skills": [...],
          "nice_to_have_skills": [...]
        }
      }
    }
  }
}
```

**Key fields for skill gap analysis:**
- Required skills: `profession_skill_requirements[role_key].career_levels[level].required_skills`
- Preferred skills: `profession_skill_requirements[role_key].career_levels[level].preferred_skills`
- Nice to have: `profession_skill_requirements[role_key].career_levels[level].nice_to_have_skills`

**Proficiency Scale:** basic (1) → intermediate (2) → advanced (3) → expert (4)

---

### CAREER_LEVELS.JSON STRUCTURE

**File:** `backend/ontologies/career_levels.json`

```json
{
  "career_tracks": {
    "individual_contributor": {
      "canonical_name": "Individual Contributor Track",
      "track_code": "IC",
      "levels": {
        "IC1": {
          "canonical_name": "Entry Level",
          "typical_titles": ["Junior Engineer", "Associate"],
          "scope": "task",
          "characteristics": {
            "experience_range": "0-2 years",
            "autonomy": "Works with close supervision",
            "complexity": "Well-defined tasks",
            "impact": "Individual task completion"
          },
          "progression_requirements": {
            "typical_duration": "1-2 years",
            "criteria": [...]
          }
        }
      }
    },
    "management": {
      "track_code": "M",
      "levels": { "M1": {...}, "M2": {...} }
    }
  }
}
```

**Key fields for career path:**
- Levels: `career_tracks.{individual_contributor|management}.levels[level_code]`
- Experience range: `levels[code].characteristics.experience_range`
- Typical duration: `levels[code].progression_requirements.typical_duration`
- Next level: `levels[next_code]`

---

### PROFESSION_TO_INDUSTRIES.JSON STRUCTURE

**File:** `backend/ontologies/profession_to_industries.json`

```json
{
  "mappings": {
    "chief_executives": {
      "canonical_name": "Chief Executives, Senior Officials & Legislators",
      "industry_distribution": {
        "primary_industries": [
          {
            "industry": "Professional, Scientific & Technical Services",
            "employment_share": 0.25,
            "confidence": 0.95,
            "role_type": "executive",
            "description": "Management consulting, professional services firms"
          }
        ],
        "secondary_industries": [...]
      },
      "confidence": 0.93
    }
  }
}
```

**Key fields for industry fit:**
- Primary industries: `mappings[role_key].industry_distribution.primary_industries`
- Secondary industries: `mappings[role_key].industry_distribution.secondary_industries`
- Employment share: `primary_industries[i].employment_share` (0.0-1.0)
- Confidence: `primary_industries[i].confidence` (0.0-1.0)

---

## ═══════════════════════════════════════════════════════════════════════════════
## AUDIT STEP 3: Check Existing Services Pattern - FINDINGS
## ═══════════════════════════════════════════════════════════════════════════════

### Services Directory

✅ **EXISTS** at `backend/services/`

**Existing Services:**
1. `company_display_service.py` - Company data formatting for UI
2. `company_validation_service.py` - Company data validation
3. `explainability_service.py` - Explainability features
4. `grounded_job_service.py` - Job search with grounding
5. `portfolio_service.py` - Portfolio generation
6. `positioning_advice_service.py` - Positioning advice generation (uses LLM)
7. `serper_service.py` - Web search integration

### Singleton Pattern Used

**NO** - Services use simple module-level functions, not singletons.

**Pattern Found:**
```python
# backend/services/positioning_advice_service.py
async def generate_positioning_advice_for_company(
    company_name: str,
    company_industry: str,
    user_profile: Dict,
    target_role: str
) -> List[str]:
    # Direct function call, no singleton
```

**Pattern Found:**
```python
# backend/services/company_display_service.py
def prepare_companies_for_display(
    companies: List[Dict],
    profile: Dict
) -> List[Dict]:
    # Direct function call
```

### Recommended Location for CareerIntelligenceService

**Path:** `backend/services/career_intelligence_service.py`

**Reason:**
1. Follows existing services directory structure
2. Similar to `positioning_advice_service.py` (enrichment helper)
3. **Use module-level functions instead of singleton class** to match existing patterns
4. Simple imports: `from services.career_intelligence_service import compute_skill_gap`

---

## ═══════════════════════════════════════════════════════════════════════════════
## AUDIT STEP 4: Check How Enrichment Currently Works - FINDINGS
## ═══════════════════════════════════════════════════════════════════════════════

### Enrichment File Location

`backend/graph/nodes/enrichment/enrichment.py`

### Current Enrichment Output (per company)

✅ **Existing fields:**
- `match_reasons`: List[str] - WHY the company matches (line 132-133)
- `positioning_advice`: List[str] - HOW to stand out (line 138-143)
- `relevance_score`: float - Relevance scoring (line 153-154)
- `insights`: Dict - Company insights (line 157)

### Profile Data Available in Enrichment

✅ **All required fields available:**

From `fresh_db_profile` (lines 41-49):
- `current_role`: ✅ YES (line 365, 401)
- `skills`: ✅ YES (line 364, 400)
- `years_experience`: ✅ YES (line 367, 403)
- `target_role`: ✅ YES (line 366, 402)

Also available from `extracted_fields`:
- `target_role`: ✅ YES (line 137)

### Best Place to Add CareerIntelligenceService Call

**Location:** Line 138-144 (inside `enrich_single_company`)

**Current code:**
```python
# Line 132-143
match_reasons = await _generate_match_reasons(company, comprehensive_context)
enriched_company["match_reasons"] = match_reasons

# POSITIONING ADVICE (distinct from match_reasons)
positioning_advice = await generate_positioning_advice_for_company(
    company_name=company_name,
    company_industry=company_industry,
    user_profile=fresh_db_profile,
    target_role=target_role
)
enriched_company["positioning_advice"] = positioning_advice
```

**Proposed Addition (after line 143):**
```python
# CAREER INTELLIGENCE (skill gap, career path, industry fit)
career_intelligence = await compute_full_intelligence(
    user_profile=fresh_db_profile,
    company=company,
    target_role=target_role
)
enriched_company["career_intelligence"] = career_intelligence
```

**Reason:**
- Already inside async loop for each company
- Has access to both `fresh_db_profile` and `company` data
- After match_reasons and positioning_advice (logical flow)
- Error handling already in place (try/except at line 148)

---

## ═══════════════════════════════════════════════════════════════════════════════
## AUDIT STEP 5: Check State Schema - FINDINGS
## ═══════════════════════════════════════════════════════════════════════════════

### State File Location

`backend/graph/state.py`

### user_career_context Field

❌ **NEEDS TO BE ADDED**

Current state has:
- `profile`: Dict[str, Any] (line 140)
- `enriched_results`: List[Dict[str, Any]] (line 210)
- `panel_data`: Optional[Dict[str, Any]] (line 213)

But NO dedicated career intelligence field.

### Fields to Add to State

**Option 1: Add to enriched company objects** (✅ RECOMMENDED)

No state changes needed - career_intelligence will be part of each enriched company:
```python
enriched_company = {
    "name": "Adyen",
    "match_reasons": [...],
    "positioning_advice": [...],
    "career_intelligence": {  # ← NEW
        "skill_gap": {...},
        "career_path": {...},
        "industry_fit": {...},
        "overall_match_score": 0.85
    }
}
```

**Option 2: Add to state (if needed for cross-company analysis)**

```python
# Add to ConversationState (line 231+)
career_intelligence_summary: Optional[Dict[str, Any]]  # Aggregated career insights
```

**Recommendation:** Use Option 1 (no state changes) for Phase 3. Add Option 2 later if needed for aggregate insights.

---

## ═══════════════════════════════════════════════════════════════════════════════
## AUDIT STEP 6: Identify Potential Risks - FINDINGS
## ═══════════════════════════════════════════════════════════════════════════════

### Performance Risk: **LOW** ✅

**Current enrichment time:**
- Enrichment processes companies sequentially in async loop
- Main bottleneck: LLM calls for match_reasons and positioning_advice

**Expected additional time for career intelligence:**
- **~5-10ms per company** (pure data lookups, no LLM calls)
- For 10 companies: **~50-100ms total**
- Negligible compared to LLM enrichment time (~500ms per company)

**Mitigation:** Run career intelligence computation in parallel with other enrichment tasks.

---

### Missing Data Risk: **MEDIUM** ⚠️

**OntologyCache handles missing data:**
- Returns empty dict `{}` if file not found (lines 531, 512, 566)
- Returns `{"mappings": {}}` for cross-mapping files

**CareerIntelligenceService fallback strategy:**

1. **Missing profession in skill mappings:**
   - Return neutral skill gap (50% match score)
   - Use generic skill list based on industry

2. **Missing industry in profession mappings:**
   - Return neutral industry fit (50% match score)
   - Skip industry-specific insights

3. **Missing user skills:**
   - Skip skill gap analysis
   - Focus on career path and industry fit

4. **Complete data missing:**
   - Return minimal CareerIntelligence object with neutral scores
   - Enrichment continues normally with match_reasons and positioning_advice

---

### Import Cycle Risk: **LOW** ✅

**Checked potential cycles:**

1. `ontology_cache.py` → Does NOT import from `enrichment`
2. `enrichment.py` → Already imports from `core.ontology_cache` (no cycle)
3. New `career_intelligence_service.py` → Will import from `core.ontology_cache` (safe)

**No circular dependencies expected.**

---

### Other Risks

1. **Data Quality Risk (LOW):**
   - Ontology files are curated and validated
   - `skill_profession_mappings.json` has 450 mappings across 80 professions
   - `profession_to_industries.json` has 569 mappings across 153 professions
   - Good coverage for most common roles

2. **User Profile Completeness Risk (MEDIUM):**
   - Not all users will have complete profiles (skills, years_experience)
   - **Mitigation:** Gracefully degrade - show what's available, skip what's not

3. **Breaking Changes Risk (LOW):**
   - Adding new field to enriched companies is backward compatible
   - Response generation can ignore career_intelligence if missing

---

## ═══════════════════════════════════════════════════════════════════════════════
## AUDIT STEP 7: Implementation Plan - DECISION
## ═══════════════════════════════════════════════════════════════════════════════

### Implementation Steps

**STEP 1: Create CareerIntelligenceService**
- **File:** `backend/services/career_intelligence_service.py`
- **Changes:**
  - Add module-level functions (not singleton class)
  - `compute_skill_gap(user_skills, target_role, career_level=None) -> SkillGapAnalysis`
  - `compute_career_path(current_role, years_experience=None) -> CareerPath`
  - `compute_industry_fit(user_role, company_industry) -> IndustryFit`
  - `compute_full_intelligence(user_profile, company, target_role) -> CareerIntelligence`
- **Risk:** LOW - No dependencies on other modules, pure data lookups

**STEP 2: Add Data Classes for Type Safety**
- **File:** `backend/services/career_intelligence_service.py` (top of file)
- **Changes:**
  - Add `@dataclass` for SkillGapAnalysis, CareerPath, IndustryFit, CareerIntelligence
  - Use TypedDict or Pydantic models for serialization
- **Risk:** LOW - Standard Python dataclasses

**STEP 3: Integrate with Enrichment Node**
- **File:** `backend/graph/nodes/enrichment/enrichment.py`
- **Changes:**
  - Import: `from services.career_intelligence_service import compute_full_intelligence`
  - Add call after line 143: `career_intelligence = await compute_full_intelligence(...)`
  - Add to enriched_company: `enriched_company["career_intelligence"] = career_intelligence`
- **Risk:** LOW - Simple function call, existing error handling in place

**STEP 4: Update Response Generation (Optional)**
- **File:** `backend/graph/nodes/response/response.py`
- **Changes:**
  - Use `career_intelligence` data in response prompts (alongside match_reasons, positioning_advice)
  - Gracefully handle missing `career_intelligence` field
- **Risk:** LOW - Backward compatible, optional enhancement

---

### Methods to Implement

#### 1. `compute_skill_gap(user_skills, target_role, career_level=None) -> SkillGapAnalysis`

**Input:**
- `user_skills`: List[str] - User's current skills
- `target_role`: str - Target role canonical name
- `career_level`: Optional[str] - Career level (IC1, IC2, etc.)

**Data Source:**
```python
from core.ontology_cache import get_ontology_cache
ontology = get_ontology_cache()
mappings = ontology.get_skill_profession_mappings()
# Path: mappings['profession_skill_requirements'][role_key]['career_levels'][level]
```

**Output:**
```python
@dataclass
class SkillGapAnalysis:
    has_skills: List[str]              # Skills user already has
    missing_required: List[str]         # Critical skills to learn
    missing_preferred: List[str]        # Nice-to-have skills
    skill_match_percentage: float       # 0.0-1.0
    priority_skills_to_learn: List[str] # Top 3-5 skills to focus on
```

**Algorithm:**
1. Normalize user_skills and target_role using ontology.normalize_term()
2. Lookup required/preferred skills for (target_role, career_level)
3. Calculate intersection: has_skills = user_skills ∩ required_skills
4. Calculate gaps: missing_required = required_skills - user_skills
5. Score: skill_match_percentage = len(has_skills) / len(required_skills)
6. Priority: Sort missing_required by importance, take top 5

---

#### 2. `compute_career_path(current_role, years_experience=None) -> CareerPath`

**Input:**
- `current_role`: str - Current role canonical name
- `years_experience`: Optional[int] - Years of experience

**Data Source:**
```python
ontology = get_ontology_cache()
career_levels = ontology.get_career_levels()
# Path: career_levels['career_tracks']['individual_contributor']['levels'][level_code]
```

**Output:**
```python
@dataclass
class CareerPath:
    current_level: str                  # IC2, IC3, etc.
    current_level_name: str             # "Software Engineer"
    next_level: str                     # IC3
    next_level_name: str                # "Senior Software Engineer"
    years_to_next_level: str            # "2-3 years"
    progression_criteria: List[str]     # What's needed to advance
    is_management_track_available: bool # Can switch to management?
```

**Algorithm:**
1. Infer current level from years_experience (0-2 years → IC1, 2-4 → IC2, etc.)
2. Lookup current level data from career_levels
3. Determine next level (IC2 → IC3)
4. Extract progression requirements from next level
5. Check if management track switch is available (IC3+ can switch to M1)

---

#### 3. `compute_industry_fit(user_role, company_industry) -> IndustryFit`

**Input:**
- `user_role`: str - User's profession canonical name
- `company_industry`: str - Company's industry canonical name

**Data Source:**
```python
ontology = get_ontology_cache()
mappings = ontology.get_profession_to_industry_mappings()
# Path: mappings['mappings'][role_key]['industry_distribution']['primary_industries']
```

**Output:**
```python
@dataclass
class IndustryFit:
    is_primary_fit: bool                # Industry is primary for this role
    is_secondary_fit: bool              # Industry is secondary for this role
    employment_share: float             # Percentage of role in this industry
    fit_confidence: float               # 0.0-1.0
    industry_insights: str              # Why this industry is a good/bad fit
```

**Algorithm:**
1. Normalize user_role and company_industry
2. Lookup industry_distribution for user_role
3. Check if company_industry in primary_industries → is_primary_fit = True
4. Check if company_industry in secondary_industries → is_secondary_fit = True
5. Extract employment_share and confidence from matching industry entry
6. Generate insight based on fit level

---

#### 4. `compute_full_intelligence(user_profile, company, target_role) -> CareerIntelligence`

**Input:**
- `user_profile`: Dict - Complete user profile from database
- `company`: Dict - Company data from search results
- `target_role`: str - Target role (from extraction or profile)

**Output:**
```python
@dataclass
class CareerIntelligence:
    skill_gap: SkillGapAnalysis
    career_path: CareerPath
    industry_fit: IndustryFit
    overall_match_score: float          # Weighted composite score
    key_insights: List[str]             # Top 3 insights for user
```

**Algorithm:**
1. Extract data from user_profile and company
2. Call compute_skill_gap(user_skills, target_role)
3. Call compute_career_path(user_profile['current_role'], user_profile['years_experience'])
4. Call compute_industry_fit(user_profile['current_role'], company['industry'])
5. Compute overall_match_score = weighted average of skill_gap + industry_fit
6. Generate key_insights based on strongest/weakest areas

---

### Test Plan

**1. Unit Tests for CareerIntelligenceService**

```bash
# Test file: backend/tests/unit/services/test_career_intelligence_service.py

# Test 1: Known profession with complete data
def test_skill_gap_software_engineer():
    user_skills = ["Python", "Git", "Problem Solving"]
    target_role = "Software Engineer"
    result = compute_skill_gap(user_skills, target_role, career_level="IC2")
    assert result.skill_match_percentage > 0.5
    assert "JavaScript" in result.missing_preferred  # Expected gap

# Test 2: Unknown profession fallback
def test_skill_gap_unknown_role():
    result = compute_skill_gap([], "Some Random Job")
    assert result.skill_match_percentage == 0.5  # Neutral score
    assert result.missing_required == []

# Test 3: Empty skills list
def test_skill_gap_no_skills():
    result = compute_skill_gap([], "Software Engineer", "IC1")
    assert result.skill_match_percentage == 0.0
    assert len(result.missing_required) > 0

# Test 4: Career path with experience
def test_career_path_with_experience():
    result = compute_career_path("Software Engineer", years_experience=3)
    assert result.current_level == "IC2"
    assert result.next_level == "IC3"
    assert "Senior" in result.next_level_name

# Test 5: Industry fit primary match
def test_industry_fit_primary():
    result = compute_industry_fit("Software Developer", "Information")
    assert result.is_primary_fit == True
    assert result.employment_share > 0.1

# Test 6: Full intelligence integration
def test_full_intelligence():
    user_profile = {
        "current_role": "Product Manager",
        "skills": ["Product Strategy", "User Research"],
        "years_experience": 5
    }
    company = {"industry": "Financial Technology"}
    result = compute_full_intelligence(user_profile, company, "Product Manager")
    assert result.overall_match_score >= 0.0
    assert result.overall_match_score <= 1.0
    assert len(result.key_insights) > 0
```

**2. Integration Test with Enrichment**

```bash
# Test enrichment with career intelligence
pytest backend/tests/integration/test_enrichment_with_career_intelligence.py

# Expected behavior:
# - Enriched companies have career_intelligence field
# - career_intelligence contains skill_gap, career_path, industry_fit
# - overall_match_score is between 0.0 and 1.0
```

**3. End-to-End Test**

```bash
# Query: "I am a product owner at a bank, show me companies"
# Expected:
# - Enriched companies in response
# - Each company has career_intelligence data
# - Response uses career_intelligence insights (if Phase 4 implemented)
```

**4. Performance Test**

```bash
# Measure enrichment time with 10 companies
# Expected:
# - Career intelligence adds < 100ms total
# - No significant slowdown compared to baseline enrichment
```

---

### Rollback Plan

If CareerIntelligenceService causes issues:

**STEP 1: Comment out the call in enrichment.py**
```python
# career_intelligence = await compute_full_intelligence(...)
# enriched_company["career_intelligence"] = career_intelligence
```

**STEP 2: Response generation gracefully handles missing field**
```python
career_intel = company.get("career_intelligence")
if career_intel:
    # Use career intelligence data
else:
    # Fall back to existing match_reasons and positioning_advice
```

**STEP 3: Remove from production (if needed)**
```bash
git revert <commit-hash>
```

**NO DATABASE CHANGES NEEDED** - career_intelligence is ephemeral (computed per request, not stored).

---

## ═══════════════════════════════════════════════════════════════════════════════
## QUESTIONS FOR RITESH (NONE - AUDIT PASSED)
## ═══════════════════════════════════════════════════════════════════════════════

✅ **All data files exist and are properly structured**
✅ **OntologyCache provides all necessary methods**
✅ **Services directory has established patterns**
✅ **Enrichment integration point is clear**
✅ **No architectural concerns**

**NO BLOCKING QUESTIONS** - Implementation can proceed.

---

## ═══════════════════════════════════════════════════════════════════════════════
## FINAL RECOMMENDATION
## ═══════════════════════════════════════════════════════════════════════════════

### ✅ PROCEED WITH IMPLEMENTATION

**Why:**
1. All required ontology data files exist and are loaded
2. OntologyCache provides clean API access
3. Enrichment node is the perfect integration point
4. Profile data is available (current_role, skills, years_experience, target_role)
5. No state changes needed (add to enriched companies)
6. Low risk of breaking existing functionality
7. Clear rollback path if issues arise

**Next Steps:**
1. Implement `backend/services/career_intelligence_service.py`
2. Add dataclasses for type safety
3. Integrate with enrichment node
4. Write unit tests
5. Test end-to-end with sample query

**Implementation Effort:** ~4-6 hours
- Service implementation: 2-3 hours
- Enrichment integration: 30 minutes
- Testing: 1-2 hours
- Documentation: 30 minutes

---

**AUDIT COMPLETE** ✅
**Date:** 2024-12-08
**Audited by:** Claude Code
**Status:** Ready for Phase 3 Implementation
