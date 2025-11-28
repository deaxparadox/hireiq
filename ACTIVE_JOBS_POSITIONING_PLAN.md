# Active Jobs Filtering + Positioning Advice Implementation Plan

**Status**: Ready for Implementation
**Created**: 2025-01-26
**Purpose**: Show only companies with verified active job openings + provide contextual positioning advice

---

## Overview

Implement two key features:
1. **Active Jobs Filtering**: Use Google Grounded Search to verify real job postings exist before showing companies
2. **Positioning Advice**: Generate contextual, actionable advice on company cards based on company signals

### Current Flow
```
Query → Intent Detection → Company Search → Match Reasoning → Response
```

### Target Flow
```
Query → Intent Detection → Company Search → Job Verification (Grounded Search) → Filtered Results → Match Reasoning + Positioning Advice → Response
```

---

## Feature 1: Active Jobs Filtering with Real Verification

### Problem
- Currently showing companies that MAY hire for target role based on industry/profile
- User wants VERIFIED job openings, not "likely" roles
- If user asks for "Quality Engineer" jobs, cannot fall back to "Project Manager" from profile

### Solution Architecture

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│  Company Search │ ──► │  Job Verification    │ ──► │ Filtered Results│
│  (existing)     │     │  (Grounded Search)   │     │ + Expand Logic  │
└─────────────────┘     └──────────────────────┘     └─────────────────┘
                                 │
                                 ▼
                        Google Grounded Search
                        - Verify job postings
                        - Extract job titles
                        - Get posting dates
```

### Implementation Details

#### 1. Create Job Verification Service
**File**: `backend/services/job_verification_service.py`

```python
class JobVerificationService:
    """Verify real job openings using Google Grounded Search"""

    async def verify_jobs_for_companies(
        self,
        companies: List[CompanyInfo],
        target_role: str,
        target_skills: List[str] = None
    ) -> List[VerifiedCompany]:
        """
        For each company, verify if they have active jobs matching target role.
        Uses grounded search to find real job postings.
        """

    async def _verify_single_company(
        self,
        company: CompanyInfo,
        target_role: str
    ) -> JobVerificationResult:
        """
        Query: "{company_name} {target_role} jobs hiring now 2025"
        Parse grounding_chunks for job evidence
        Return: has_jobs, job_titles, posting_urls, confidence
        """

    async def expand_search_criteria(
        self,
        original_role: str,
        original_location: str
    ) -> ExpandedCriteria:
        """
        When no exact matches found:
        1. Related roles (QA Engineer → Test Engineer, SDET)
        2. Nearby locations (San Francisco → Bay Area, Remote)
        3. Industry alternatives (Fintech → Finance, Tech)
        """
```

#### 2. Integrate into Search Node
**File**: `backend/graph/nodes/search.py`

Modify `search_companies_supabase()` to:
1. After getting candidate companies, call job verification
2. Filter to only companies with verified openings
3. If results < threshold, trigger expand search
4. Track "companies without openings" for optional mention in response

```python
# After existing search logic
verified_companies = await job_verification_service.verify_jobs_for_companies(
    companies=candidate_companies,
    target_role=state.search_params.get("target_role") or extracted.profession,
    target_skills=extracted.skills
)

# Filter to only verified
companies_with_jobs = [c for c in verified_companies if c.has_verified_jobs]

# If too few, expand search
if len(companies_with_jobs) < MIN_RESULTS:
    expanded = await job_verification_service.expand_search_criteria(...)
    # Re-search with expanded criteria
```

#### 3. Response Message Enhancement
**File**: `backend/graph/nodes/response.py`

When companies without jobs exist:
```
"Found 5 companies actively hiring for Data Scientist roles.
 Note: 3 additional companies in our database aren't currently posting for this role."
```

### Key Design Decisions

1. **Query-First, Not Profile-Fallback**
   - If user asks for "Quality Engineer", search for Quality Engineer jobs
   - NEVER substitute with profile role if query is specific
   - Only use profile when query is vague ("find me jobs")

2. **Expand, Don't Replace**
   - No matches? Expand to related roles (same domain)
   - Still respect user intent - QA Engineer → SDET, Test Engineer (NOT Project Manager)

3. **Transparency**
   - Tell user when expanding: "No exact matches for QA Engineer. Showing related roles..."
   - Mention companies without current openings as future opportunities

---

## Feature 2: Contextual Positioning Advice

### Problem
- Current `match_reasons` explain WHY a company matches user
- Missing: HOW to position yourself for THIS specific company
- Need actionable, specific advice based on company signals

### Solution Architecture

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│  Company Data   │ ──► │  Advice Generator    │ ──► │ Company Card    │
│  (40+ fields)   │     │  (LLM + Signals)     │     │ + Positioning   │
└─────────────────┘     └──────────────────────┘     └─────────────────┘
        │
        ▼
   Signal Categories:
   - Tech Stack → Skill emphasis
   - Funding Stage → Growth mindset
   - Hiring Urgency → Application timing
   - Culture Indicators → Communication style
   - Recent News → Topical hooks
```

### Implementation Details

#### 1. Create Positioning Advice Service
**File**: `backend/services/positioning_advice_service.py`

```python
class PositioningAdviceService:
    """Generate contextual positioning advice based on company signals"""

    async def generate_positioning_advice(
        self,
        company: CompanyInfo,
        user_profile: Dict,
        target_role: str
    ) -> PositioningAdvice:
        """
        Generate 2-3 specific, actionable positioning tips
        """

    def _extract_signals(self, company: CompanyInfo) -> CompanySignals:
        """
        Extract relevant signals:
        - tech_stack → emphasize matching skills
        - funding_status → growth narrative
        - hiring_urgency_indicators → speed/timing advice
        - headcount_growth_rate → scaling experience
        - glassdoor_culture_keywords → tone/values alignment
        """

    async def _generate_advice_from_signals(
        self,
        signals: CompanySignals,
        user_skills: List[str],
        target_role: str
    ) -> List[str]:
        """
        LLM prompt to generate specific advice:

        Company signals: {signals}
        User skills: {user_skills}
        Target role: {target_role}

        Generate 2-3 specific positioning tips. Examples:
        - "Emphasize your Python + ML skills — they're hiring for computer vision"
        - "They value async communication — mention remote work experience"
        - "Recent Series B — mention growth mindset in cover letter"

        Do NOT generate generic advice. Be specific to this company.
        """
```

#### 2. Integrate into Enrichment Pipeline
**File**: `backend/graph/nodes/enrichment.py`

Add positioning advice generation alongside match_reasons:

```python
async def _enrich_single_company(company: CompanyInfo, user_profile: Dict, target_role: str):
    # Existing match reasons
    match_reasons = await _generate_match_reasons(company, user_profile)

    # NEW: Positioning advice
    positioning_advice = await positioning_service.generate_positioning_advice(
        company=company,
        user_profile=user_profile,
        target_role=target_role
    )

    return EnrichedCompany(
        **company.dict(),
        match_reasons=match_reasons,
        positioning_advice=positioning_advice  # NEW FIELD
    )
```

#### 3. Update Frontend Panel Data
**File**: `backend/services/company_display_service.py`

Add positioning_advice to panel data structure:

```python
{
    "name": "TechCorp",
    "match_reasons": ["Strong Python team", "Your ML experience fits"],
    "positioning_advice": [  # NEW
        "Emphasize your PyTorch experience — they use it for production ML",
        "Mention remote collaboration tools — 60% of team is distributed"
    ]
}
```

### Advice Categories & Signal Mapping

| Signal | Advice Type | Example |
|--------|-------------|---------|
| `tech_stack` contains user skill | Skill emphasis | "Highlight your Kubernetes experience — core to their platform" |
| `funding_status` = "Series B/C" | Growth narrative | "Mention experience scaling systems — they're in hypergrowth" |
| `hiring_urgency_indicators` high | Timing/speed | "They're hiring urgently — emphasize immediate availability" |
| `glassdoor_culture_keywords` | Culture fit | "They value 'ownership' — share examples of end-to-end project ownership" |
| `headcount_growth_rate` > 50% | Scaling experience | "Growing 2x YoY — highlight team scaling or high-growth experience" |
| `remote_work_policy` = "remote" | Work style | "Fully remote — emphasize async communication skills" |

---

## Files to Create

| File | Purpose |
|------|---------|
| `backend/services/job_verification_service.py` | Verify real jobs via grounded search |
| `backend/services/positioning_advice_service.py` | Generate contextual positioning tips |

## Files to Modify

| File | Change |
|------|--------|
| `backend/graph/nodes/search.py` | Integrate job verification after search |
| `backend/graph/nodes/enrichment.py` | Add positioning advice generation |
| `backend/graph/state.py` | Add `verified_jobs`, `positioning_advice` fields |
| `backend/services/company_display_service.py` | Include positioning_advice in panel data |
| `backend/graph/nodes/response.py` | Mention companies without openings |

---

## Implementation Phases

### Phase 1: Job Verification Service
1. Create `job_verification_service.py` with grounded search integration
2. Add single-company verification method
3. Add batch verification with parallel execution
4. Test with sample companies and roles

### Phase 2: Search Integration
1. Integrate verification into search node
2. Implement expand search logic for no-match scenarios
3. Track companies without openings
4. Update response to mention filtered companies

### Phase 3: Positioning Advice Service
1. Create `positioning_advice_service.py`
2. Implement signal extraction from company data
3. Create LLM prompt for specific advice generation
4. Test with sample companies and profiles

### Phase 4: Enrichment Integration
1. Add positioning advice to enrichment pipeline
2. Update panel data structure
3. Test end-to-end flow
4. Frontend updates (if needed) for displaying advice

---

## Success Criteria

1. **Job Verification**
   - Only companies with verified active jobs shown
   - Grounded search provides evidence (URLs, posting dates)
   - Expand search triggers when < 3 matches
   - Response mentions filtered companies appropriately

2. **Positioning Advice**
   - 2-3 specific tips per company card
   - Advice based on company signals, not generic
   - Actionable and immediately usable by user
   - Distinct from match_reasons (WHY vs HOW)

---

## Technical Notes

### Existing Infrastructure to Leverage

1. **Grounded Search** (`core/llm.py`)
   - Already configured with `GoogleSearch` tool
   - Returns `grounding_chunks`, `web_search_queries`
   - Used in `_llm_generate_companies()` for verification

2. **LiveJobChecker** (`services/live_job_checker.py`)
   - Scrapes career pages directly
   - Could complement grounded search for verification
   - Already has `filter_companies_with_jobs()` method

3. **Company Data** (40+ fields in `CompanyInfo`)
   - `tech_stack`, `required_skills` → skill emphasis
   - `funding_status`, `funding_amount` → growth narrative
   - `hiring_urgency_indicators` → timing advice
   - `glassdoor_culture_keywords` → culture fit

4. **Enrichment Pipeline** (`enrichment.py`)
   - Already generates `match_reasons` via LLM
   - Perfect integration point for positioning advice
   - Runs after search, before response

### Rate Limiting Considerations

- Grounded search has API limits
- Batch companies (5-10 per request) where possible
- Cache verification results (24hr TTL)
- Prioritize top-ranked companies for verification
