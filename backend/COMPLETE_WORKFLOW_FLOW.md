# Complete Workflow Flow: End-to-End Journey

**Version**: 2.9
**Date**: 2024-12-05
**Purpose**: Comprehensive documentation of data flow from user input to final response

---

## Quick Navigation

1. [Overview](#overview)
2. [Node-by-Node Flow](#node-by-node-flow)
3. [Parameter Usage Map](#parameter-usage-map)
4. [Context Accumulation System](#context-accumulation-system)
5. [Memory Architecture](#memory-architecture)
6. [Job Verification vs Company Discovery](#job-verification-vs-company-discovery)

---

## Overview

### Complete Node Execution Path

```
User Input
    ↓
[1] check_user → Identify returning vs new users
    ↓
[2] extraction → Extract intent + entities with Gemini LLM
    ↓
[3] normalization → Normalize fields using ontology cache
    ↓
[4] context_memory → Accumulate context across turns
    ↓
[5] semantic_parser → Analyze semantic context
    ↓
[6] action_inference → Infer action from trajectory
    ↓
[7] reference_resolver → Resolve company references
    ↓
[8] hybrid_routing → Multi-factor routing decision
    ↓
[9] search → Multi-strategy company search
    ↓
[10] post_search_context → Update context after search
    ↓
[11] enrichment → Enrich results with match reasons
    ↓
[12] response → Generate natural language response + panel_data
    ↓
[13] feedback → Process interaction feedback
    ↓
API Response (ChatResponse with panel_data)
```

---

## Node-by-Node Flow

### [1] check_user Node

**File**: `backend/graph/nodes/user_check.py`

**Input State**:
```python
{
    "thread_id": "abc-123",
    "current_message": "Show me fintech companies in Amsterdam",
    "messages": [],
    "profile": {},
    "conversation_context": {},
    "is_returning_user": False  # Set by /chat/initialize
}
```

**Processing**:
1. Check if `is_returning_user` flag is set
2. If returning: Generate personalized greeting
3. If new: Set up fresh conversation state

**Output State** (additions):
```python
{
    # Existing fields preserved...
    "user_greeting": "Welcome back! Ready to continue?" if returning else None,
    "response_type": "greeting" if returning else None
}
```

**Routing**:
- If returning + greeting → Skip to response
- Else → Continue to extraction

---

### [2] extraction Node

**File**: `backend/graph/nodes/extraction.py`

**Input State**:
```python
{
    "thread_id": "abc-123",
    "current_message": "Show me fintech companies in Amsterdam",
    "messages": [],
    "profile": {
        "skills": ["Python", "Machine Learning"],
        "target_role": "Software Engineer",
        "current_role": "Data Analyst",
        "years_experience": 3
    },
    "conversation_context": {
        "current_search": {
            # Previous search if multi-turn
            "industry": "Financial Technology"
        }
    }
}
```

**Processing**:
1. **LLM Extraction** (Gemini 2.5 Flash):
   - Extract intent from message
   - Extract entities: industry, location, role, skills, company_type, etc.
   - Detect turn type: new_search, refine_search, continuation

2. **Turn Classification**:
   ```python
   turn_classification = {
       "turn_type": "new_search",  # or "refine_search", "continuation"
       "preserve_context": False,   # True for refinements
       "is_refinement": False,
       "is_continuation": False,
       "confidence": 0.95
   }
   ```

3. **Acronym Detection**:
   - "ai" → "Artificial Intelligence"
   - "ml" → "Machine Learning"
   - "fintech" → "Financial Technology"

**Output State** (additions):
```python
{
    # Existing fields...
    "raw_extractions": {
        # Raw terms from user input (BEFORE normalization)
        "target_industry": "fintech",
        "location": "Amsterdam"
    },
    "extracted_fields": {
        # After acronym expansion (still raw)
        "target_industry": "Financial Technology",
        "location": "Amsterdam"
    },
    "extraction_metadata": {
        "intent": "search_companies",
        "confidence": 0.95,
        "success": True,
        "reasoning": "User wants to search for companies",
        "turn_classification": {
            "turn_type": "new_search",
            "preserve_context": False,
            "is_refinement": False,
            "signals": {
                "semantic_similarity": 0.2,
                "constraint_overlap": 0.0,
                "has_additive_words": False,
                "has_new_search_words": True
            }
        }
    }
}
```

**Key Insight**:
- ⚠️ **NOT USED YET**: `profile.skills`, `profile.target_role` are read but NOT used in extraction
- ✅ **USED**: `conversation_context.current_search` for turn classification

---

### [3] normalization Node

**File**: `backend/graph/nodes/normalization.py`

**Input State**:
```python
{
    "extracted_fields": {
        "target_industry": "Financial Technology",
        "location": "Amsterdam"
    },
    "raw_extractions": {
        "target_industry": "fintech",
        "location": "Amsterdam"
    }
}
```

**Processing**:
1. **Ontology Lookup** (using ontology cache):
   - Industry: "fintech" → "Financial Technology" (canonical)
   - Location: "Amsterdam" → "Amsterdam, Netherlands" (expanded with alternatives)
   - Profession: "software engineer" → "Software Developers" (ISCO-08 code)

2. **Synonym Generation**:
   ```python
   "Financial Technology": ["fintech", "fin-tech", "digital banking", "neobank"]
   ```

3. **Standard Code Lookup**:
   ```python
   {
       "NAICS": "5239",  # Financial Transaction Processing
       "NACE": "64.19",  # Other monetary intermediation
       "ISCO": "2512"    # Software Developers
   }
   ```

**Output State** (additions):
```python
{
    # Existing fields...
    "normalized_fields": {
        # Canonical forms for search
        "target_industry": "Financial Technology",
        "location": ["Amsterdam, Netherlands", "Haarlem, Netherlands", "Almere, Netherlands"]
    },
    "normalization_metadata": {
        "target_industry": {
            "raw_input": "fintech",
            "canonical": "Financial Technology",
            "match_method": "synonym",
            "confidence": 0.95,
            "synonyms_for_search": ["fintech", "fin-tech", "digital banking"],
            "standard_codes": {
                "NAICS": "5239",
                "NACE": "64.19"
            },
            "relationships": {
                "related_professions": ["software_developers", "data_scientists"],
                "related_industries": ["Information", "Banking"]
            },
            "provenance": {
                "source": "ontology_cache",
                "timestamp": "2024-12-05T22:00:00Z"
            }
        },
        "location": {
            "raw_input": "Amsterdam",
            "canonical": "Amsterdam, Netherlands",
            "expanded_locations": ["Amsterdam, Netherlands", "Haarlem, Netherlands", "Almere, Netherlands"],
            "match_method": "exact",
            "confidence": 1.0
        }
    }
}
```

**Key Insight**:
- ⚠️ **NOT USED YET**: `profile.skills`, `profile.target_role` still not referenced
- ✅ **CREATES**: Rich metadata for downstream nodes

---

### [4] context_memory Node

**File**: `backend/graph/nodes/context_memory.py`

**Input State**:
```python
{
    "normalized_fields": {
        "target_industry": "Financial Technology",
        "location": ["Amsterdam, Netherlands", ...]
    },
    "extraction_metadata": {
        "turn_classification": {
            "turn_type": "refine_search",  # If multi-turn
            "preserve_context": True
        }
    },
    "conversation_context": {
        "current_search": {
            # Previous search from Turn 1
            "industry": "Financial Technology",
            "location": None
        }
    },
    "profile": {
        "skills": ["Python", "Machine Learning"],
        "target_role": "Software Engineer",
        "target_industry": "AI/ML",  # User's profile preference
        "location": "Berlin"  # User's profile preference
    }
}
```

**Processing**:

#### Step 1: Context Merge Decision
```python
# Check turn classification
turn_type = extraction_metadata["turn_classification"]["turn_type"]
preserve_context = extraction_metadata["turn_classification"]["preserve_context"]

if preserve_context:
    # MERGE: Accumulate constraints
    merge_mode = "accumulate"
else:
    # REPLACE: New search
    merge_mode = "replace"
```

#### Step 2: Profile Fallback (CRITICAL!)
```python
# If extracted fields are missing, fallback to profile
current_search = {}

# Industry
if normalized_fields.get("target_industry"):
    current_search["industry"] = normalized_fields["target_industry"]
elif profile.get("target_industry"):
    current_search["industry"] = profile["target_industry"]  # ✅ PROFILE FALLBACK
else:
    current_search["industry"] = None

# Location
if normalized_fields.get("location"):
    current_search["location"] = normalized_fields["location"]
elif profile.get("location"):
    current_search["location"] = [profile["location"]]  # ✅ PROFILE FALLBACK
else:
    current_search["location"] = None

# Role (for job verification later)
if normalized_fields.get("target_role"):
    current_search["role"] = normalized_fields["target_role"]
elif profile.get("target_role"):
    current_search["role"] = profile["target_role"]  # ✅ PROFILE FALLBACK
else:
    current_search["role"] = None

# Skills (for job verification later)
if normalized_fields.get("skills"):
    current_search["skills"] = normalized_fields["skills"]
elif profile.get("skills"):
    current_search["skills"] = profile["skills"]  # ✅ PROFILE FALLBACK
else:
    current_search["skills"] = []
```

#### Step 3: Context Accumulation (Multi-turn)
```python
if merge_mode == "accumulate":
    # TURN 1: User said "Show me fintech companies"
    previous_search = {
        "industry": "Financial Technology",
        "location": None,
        "role": None
    }

    # TURN 2: User said "In Amsterdam"
    new_extractions = {
        "location": ["Amsterdam, Netherlands", ...],
        "target_industry": "Financial Technology"  # LLM preserved context!
    }

    # MERGE with sticky context
    merged_search = {
        "industry": "Financial Technology",  # Preserved from turn 1
        "location": ["Amsterdam, Netherlands", ...],  # Added in turn 2
        "role": None  # Still from profile fallback
    }

    conversation_context["current_search"] = merged_search
```

**Output State** (updates):
```python
{
    "conversation_context": {
        "turn_count": 2,
        "conversation_phase": "ACTIVE_SEARCH",
        "current_search": {
            # 🔥 ACCUMULATED CONTEXT - used for company discovery
            "industry": "Financial Technology",  # Turn 1
            "location": ["Amsterdam, Netherlands", ...],  # Turn 2
            "role": None,  # From profile or None
            "company_type": None,
            "company_name": None,
            "remote_friendly": None,
            "skills": []  # From profile or []
        },
        "search_history": [
            {
                "turn": 1,
                "search": {"industry": "Financial Technology"},
                "timestamp": "2024-12-05T22:00:00Z"
            }
        ],
        "shown_companies": [
            {"name": "Adyen", "industry": "Financial Technology"}
        ],
        "persistent_dimensions": {
            # Sticky context that persists across searches
            "industry": "Financial Technology"
        }
    }
}
```

**Key Insights**:
- 🔥 **PROFILE FALLBACK**: If user doesn't specify, use profile values
- 🔥 **CONTEXT ACCUMULATION**: Turn 1 + Turn 2 = merged constraints
- ⚠️ **SKILLS NOT USED YET**: Stored in context but not for company discovery
- ⚠️ **ROLE NOT USED YET**: Stored in context but not for company discovery

---

### [5] semantic_parser Node

**File**: `backend/graph/nodes/semantic_parser.py`

**Input State**:
```python
{
    "current_message": "In Amsterdam",
    "conversation_context": {
        "current_search": {
            "industry": "Financial Technology",
            "location": ["Amsterdam, Netherlands", ...]
        }
    }
}
```

**Processing**:
1. Embedding-based semantic analysis
2. Pattern matching for references
3. Query type classification

**Output State** (additions):
```python
{
    "semantic_analysis": {
        "query_type": "refinement",
        "has_reference": False,
        "semantic_context": "location_filter"
    }
}
```

---

### [6] action_inference Node

**File**: `backend/graph/nodes/action_inference.py`

**Input State**:
```python
{
    "conversation_context": {
        "intent_sequence": ["search_companies", "refine_search"],
        "routing_decisions": [...]
    }
}
```

**Processing**:
1. Analyze conversation trajectory
2. Infer user's intended action

**Output State** (additions):
```python
{
    "trajectory": {
        "action_sequence": ["search", "refine"],
        "predicted_next": "search"
    }
}
```

---

### [7] reference_resolver Node

**File**: `backend/graph/nodes/reference_resolver.py`

**Input State**:
```python
{
    "current_message": "Show me more from these companies",
    "conversation_context": {
        "shown_companies": [
            {"name": "Adyen", "id": "comp-123"},
            {"name": "Mollie", "id": "comp-456"}
        ]
    }
}
```

**Processing**:
1. Detect references: "these", "those", "them"
2. Resolve to actual company names

**Output State** (additions):
```python
{
    "active_context": {
        "referenced_companies": ["Adyen", "Mollie"]
    }
}
```

---

### [8] hybrid_routing Node

**File**: `backend/graph/nodes/hybrid_routing.py`

**Input State**:
```python
{
    "extraction_metadata": {
        "intent": "search_companies",
        "confidence": 0.95
    },
    "semantic_analysis": {...},
    "trajectory": {...}
}
```

**Processing**:
1. Combine intent + semantics + trajectory
2. Decide routing: search / clarification / response

**Output State** (additions):
```python
{
    "routing_decision": {
        "action": "search",
        "confidence": 0.98,
        "reason": "Clear search intent with complete criteria"
    }
}
```

**Routing**:
- If action == "search" → Go to search node
- If action == "clarification" → Go to clarification node
- Else → Go to response node

---

### [9] search Node 🔥 COMPANY DISCOVERY

**File**: `backend/graph/nodes/search/companies.py`

**Input State**:
```python
{
    "conversation_context": {
        "current_search": {
            "industry": "Financial Technology",
            "location": ["Amsterdam, Netherlands", "Haarlem, Netherlands"],
            "role": "Software Engineer",  # From profile (NOT USED for discovery)
            "skills": ["Python", "ML"],  # From profile (NOT USED for discovery)
            "company_type": None,
            "company_name": None
        }
    },
    "profile": {
        "skills": ["Python", "Machine Learning"],
        "target_role": "Software Engineer",
        "years_experience": 3
    }
}
```

**Processing**:

#### Step 1: Company Discovery (Supabase Search)
```sql
-- SQL Query for company discovery
SELECT * FROM companies
WHERE
    -- ✅ USES: Industry (from context)
    industry = 'Financial Technology' OR
    industry_tags @> ARRAY['fintech', 'digital banking']

    -- ✅ USES: Location (from context)
    AND (
        location_city IN ('Amsterdam', 'Haarlem', 'Almere') OR
        has_offices @> ARRAY['Amsterdam, Netherlands']
    )

    -- ✅ USES: Company type (if specified)
    AND (company_type = 'startup' OR company_type IS NULL)

    -- ❌ NOT USED: role, skills, years_experience
    -- These are for JOB VERIFICATION later!

ORDER BY
    relevance_score DESC,
    headcount_growth_rate DESC
LIMIT 20;
```

#### Step 2: Initial Results
```python
companies_found = [
    {
        "id": "comp-123",
        "name": "Adyen",
        "industry": "Financial Technology",
        "location": "Amsterdam, Netherlands",
        "company_type": "public",
        "size": "1001-5000",
        "description": "Payment processing platform",
        "website": "https://adyen.com",
        "careers_page": "https://adyen.com/careers",
        "active_job_count": 47,  # Total jobs posted
        "headcount_growth_rate": "15%"
    },
    {
        "id": "comp-456",
        "name": "Mollie",
        "industry": "Financial Technology",
        "location": "Amsterdam, Netherlands",
        "company_type": "private",
        "size": "201-500",
        "active_job_count": 12
    },
    # ... up to 20 companies
]
```

#### Step 3: Job Verification 🔥 USES ROLE + SKILLS

**File**: `backend/services/grounded_job_service.py`

```python
# NOW we use profile.target_role and profile.skills!
verification_criteria = {
    "target_role": profile.get("target_role", "Software Engineer"),  # ✅ USED HERE
    "skills": profile.get("skills", ["Python", "ML"]),  # ✅ USED HERE
    "years_experience": profile.get("years_experience", 0)  # ✅ USED HERE
}

for company in companies_found:
    # Step 3a: Get jobs from careers page
    jobs = scrape_jobs_from_careers_page(company.careers_page)

    # Step 3b: Match jobs against profile
    matching_jobs = []
    for job in jobs:
        match_score = calculate_match_score(
            job_title=job.title,
            job_skills=job.required_skills,
            job_experience=job.years_required,
            target_role=verification_criteria["target_role"],  # ✅ USED
            user_skills=verification_criteria["skills"],  # ✅ USED
            user_experience=verification_criteria["years_experience"]  # ✅ USED
        )

        if match_score > 0.7:
            matching_jobs.append({
                "title": job.title,
                "url": job.url,
                "match_score": match_score,
                "matching_skills": ["Python", "Machine Learning"],
                "experience_match": True
            })

    # Step 3c: Update company with job verification results
    company["verified_jobs"] = matching_jobs
    company["active_job_count"] = len(matching_jobs)  # Update with VERIFIED count
    company["featured_job"] = matching_jobs[0] if matching_jobs else None
```

#### Step 4: Filter by Job Verification Threshold
```python
# CRITICAL FILTERING STEP
verified_companies = []
for company in companies_found:
    if len(company["verified_jobs"]) >= 1:  # At least 1 matching job
        verified_companies.append(company)

# If too few verified, relax threshold
if len(verified_companies) < 3:
    logger.warning(f"Only {len(verified_companies)}/20 have matching jobs. Showing all.")
    verified_companies = companies_found  # Show all if too strict
```

**Output State** (additions):
```python
{
    "query_results": {
        "companies": [
            {
                "id": "comp-123",
                "name": "Adyen",
                "industry": "Financial Technology",
                "location": "Amsterdam, Netherlands",
                "active_job_count": 3,  # VERIFIED jobs matching profile
                "featured_job": {
                    "title": "Senior Software Engineer - Python",
                    "url": "https://adyen.com/careers/job123",
                    "match_score": 0.95,
                    "matching_skills": ["Python", "Machine Learning"],
                    "experience_match": True
                },
                "verified_jobs": [...],  # All matching jobs
                "careers_page": "https://adyen.com/careers"
            }
            # Only companies with verified matching jobs
        ],
        "total_count": 5,
        "search_params": {
            "industry": "Financial Technology",
            "location": ["Amsterdam, Netherlands", ...],
            "role": "Software Engineer",  # Used for verification
            "skills": ["Python", "ML"]  # Used for verification
        },
        "source": "supabase",
        "success": True,
        "performance_metrics": {
            "search_time_ms": 150,
            "job_verification_time_ms": 4500,
            "companies_checked": 20,
            "companies_validated": 5,
            "job_verification_performed": True
        },
        "processing_info": {
            "verification_stats": {
                "companies_checked": 20,
                "companies_validated": 5,
                "job_verification_performed": True,
                "threshold": 1
            }
        },
        "recruiters": [
            {
                "name": "TechRecruit Amsterdam",
                "focus_industries": ["Financial Technology"],
                "location": "Amsterdam"
            }
        ]
    }
}
```

**Key Insights**:
- 🔥 **TWO-STAGE PROCESS**:
  1. **Company Discovery**: Uses industry + location only
  2. **Job Verification**: Uses role + skills + experience
- 🔥 **PROFILE CRITICAL**: Without profile.target_role + skills, no job matching!
- 🔥 **FILTERING**: Companies without matching jobs may be filtered out

---

### [10] post_search_context Node

**File**: `backend/graph/nodes/search/post_context.py`

**Input State**:
```python
{
    "query_results": {
        "companies": [...],  # From search
        "total_count": 5
    },
    "conversation_context": {
        "shown_companies": []  # Previous
    }
}
```

**Processing**:
1. Add new companies to shown_companies list
2. Update search_history
3. Set force_fresh_search flag

**Output State** (updates):
```python
{
    "conversation_context": {
        "shown_companies": [
            {"name": "Adyen", "id": "comp-123"},
            {"name": "Mollie", "id": "comp-456"},
            # ... accumulated across turns
        ],
        "shown_company_names": ["Adyen", "Mollie", ...],
        "search_history": [
            {
                "turn": 2,
                "search": {
                    "industry": "Financial Technology",
                    "location": ["Amsterdam, Netherlands", ...]
                },
                "results_count": 5
            }
        ],
        "force_fresh_search": True  # Signal to use fresh results
    }
}
```

---

### [11] enrichment Node

**File**: `backend/graph/nodes/enrichment.py`

**Input State**:
```python
{
    "query_results": {
        "companies": [...],  # From search
    },
    "profile": {
        "skills": ["Python", "Machine Learning"],
        "target_role": "Software Engineer",
        "target_industry": "AI/ML",
        "years_experience": 3,
        "current_role": "Data Analyst"
    },
    "conversation_context": {
        "current_search": {
            "industry": "Financial Technology",
            "location": ["Amsterdam, Netherlands", ...]
        }
    }
}
```

**Processing**:

#### Step 1: Extract Profile Context
```python
# Get profile with tier-based fallback
profile_skills = (
    profile.get("skills") or  # Tier 1: Direct profile
    conversation_context.get("current_search", {}).get("skills") or  # Tier 2: Search context
    []  # Tier 3: Default
)

profile_role = (
    profile.get("target_role") or
    profile.get("current_role") or
    "professional"
)

profile_industry = (
    profile.get("target_industry") or
    conversation_context.get("current_search", {}).get("industry") or
    None
)
```

#### Step 2: Generate Match Reasons (LLM)
```python
for company in companies:
    match_reasons = []

    # Industry match
    if company.industry == profile_industry:
        match_reasons.append(f"Matches your interest in {profile_industry}")

    # Role match (from job verification)
    if company.featured_job:
        match_reasons.append(f"Has {company.active_job_count} roles matching {profile_role}")

    # Skill match (from job verification)
    if company.featured_job:
        matching_skills = company.featured_job["matching_skills"]
        match_reasons.append(f"Looking for {', '.join(matching_skills)} skills you have")

    # Location match
    if company.location in conversation_context["current_search"]["location"]:
        match_reasons.append(f"Located in {company.location}")

    # Growth signals
    if float(company.headcount_growth_rate.replace("%", "")) > 20:
        match_reasons.append(f"Rapidly growing ({company.headcount_growth_rate} growth)")

    company["match_reasons"] = match_reasons
```

#### Step 3: Generate Positioning Advice (LLM)
```python
positioning_prompt = f"""
Company: {company.name} ({company.industry})
User Profile:
- Current Role: {profile.current_role}
- Target Role: {profile.target_role}
- Skills: {', '.join(profile.skills)}
- Experience: {profile.years_experience} years

Generate 3 positioning tips for applying to this company.
"""

company["positioning_advice"] = [
    "Highlight your Python and ML experience in payment processing projects",
    "Emphasize experience with high-scale distributed systems",
    "Mention interest in fintech innovation and financial inclusion"
]
```

**Output State** (additions):
```python
{
    "enriched_results": [
        {
            "id": "comp-123",
            "name": "Adyen",
            "industry": "Financial Technology",
            "location": "Amsterdam, Netherlands",
            "active_job_count": 3,
            "featured_job": {...},
            # ✅ NEW: Match reasons
            "match_reasons": [
                "Matches your interest in Financial Technology",
                "Has 3 roles matching Software Engineer",
                "Looking for Python, Machine Learning skills you have",
                "Located in Amsterdam, Netherlands",
                "Rapidly growing (15% growth)"
            ],
            # ✅ NEW: Positioning advice
            "positioning_advice": [
                "Highlight your Python and ML experience in payment processing projects",
                "Emphasize experience with high-scale distributed systems",
                "Mention interest in fintech innovation"
            ]
        }
    ]
}
```

---

### [12] response Node 🔥 CREATES PANEL_DATA

**File**: `backend/graph/nodes/response/response.py`

**Input State**:
```python
{
    "enriched_results": [...],  # From enrichment
    "query_results": {
        "companies": [...],
        "recruiters": [...]
    },
    "conversation_context": {
        "current_search": {...},
        "shown_companies": [...]
    },
    "extraction_metadata": {
        "intent": "search_companies"
    },
    "profile": {...}
}
```

**Processing**:

#### Step 1: Determine Response Strategy
```python
has_companies = bool(enriched_results)
intent = extraction_metadata["intent"]

if has_companies and intent == "search_companies":
    strategy = "companies_found"
elif not has_companies:
    strategy = "no_results"
else:
    strategy = "general_helpful"
```

#### Step 2: Generate Natural Language Response (LLM)
```python
companies = enriched_results
inline_count = 2  # Show 2 companies inline in text

prompt = f"""
User asked: "Show me fintech companies in Amsterdam"

You found {len(companies)} companies:
- {companies[0].name} (actively hiring {companies[0].active_job_count} roles)
- {companies[1].name} (actively hiring {companies[1].active_job_count} roles)

Generate a natural, conversational response (2-3 sentences) that:
1. Mentions you found {inline_count} companies
2. Highlights hiring signals
3. Keeps it brief and helpful
"""

response_text = "Found 2 Adyen and Mollie. Adyen is actively hiring for 3 roles matching your Python and ML background. Want to see more or refine the search?"
```

#### Step 3: Create panel_data 🔥 CRITICAL
```python
# This is what gets returned to frontend!
panel_data = {
    "action": "show_companies",
    "companies": enriched_results[:10],  # Up to 10 companies with match_reasons
    "inline_display_count": 2,  # How many mentioned in response text
    "isNewSearch": True,
    "totalShown": len(conversation_context["shown_companies"]),
    "previouslyShown": [],
    "searchContext": {
        "intent": "search_companies",
        "continuation": False,
        "total_available": len(enriched_results)
    },
    "recruiters": query_results.get("recruiters", [])
}

state["panel_data"] = panel_data  # ✅ SET IN STATE
state["response"] = response_text
state["response_type"] = "companies_found"
```

**Output State** (additions):
```python
{
    "response": "Found 2 Adyen and Mollie. Adyen is actively hiring...",
    "response_type": "companies_found",
    "response_metadata": {
        "strategy_used": "companies_found",
        "generation_method": "llm",
        "quality_score": 0.9,
        "word_count": 25
    },
    # 🔥 CRITICAL: panel_data in state
    "panel_data": {
        "action": "show_companies",
        "companies": [
            {
                "name": "Adyen",
                "industry": "Financial Technology",
                "location": "Amsterdam, Netherlands",
                "active_job_count": 3,
                "featured_job": {...},
                "match_reasons": [...],  # From enrichment
                "positioning_advice": [...]  # From enrichment
            }
        ],
        "inline_display_count": 2,
        "recruiters": [...]
    }
}
```

---

### [13] feedback Node

**File**: `backend/graph/nodes/feedback.py`

**Input State**:
```python
{
    "response": "...",
    "enriched_results": [...],
    "extraction_metadata": {...}
}
```

**Processing**:
1. Calculate interaction metrics
2. Store feedback for learning

**Output State** (additions):
```python
{
    "interaction_feedback": {
        "quality_score": 0.95,
        "completeness": 1.0,
        "performance_ms": 2500
    }
}
```

---

### API Response (main.py)

**File**: `backend/main.py`

**Processing**:
```python
# Line 717: Get result from workflow
result = await workflow.ainvoke(input_state, config)

# Line 765: 🔥 GET PANEL_DATA (FIXED!)
panel_data = result.get('panel_data')  # ✅ CORRECT

# Line 895: Create ChatResponse
response = ChatResponse(
    message=result.get("response"),
    extracted_fields=result.get("normalized_fields", {}),
    session_id=thread_id,
    panel_data=panel_data,  # ✅ INCLUDED
    companies=panel_data.get('companies') if panel_data else None
)

return response
```

**Final API Response**:
```json
{
    "message": "Found 2 Adyen and Mollie. Adyen is actively hiring for 3 roles...",
    "extracted_fields": {
        "target_industry": "Financial Technology",
        "location": ["Amsterdam, Netherlands", ...]
    },
    "session_id": "abc-123",
    "panel_data": {
        "action": "show_companies",
        "companies": [
            {
                "name": "Adyen",
                "industry": "Financial Technology",
                "location": "Amsterdam, Netherlands",
                "active_job_count": 3,
                "featured_job": {
                    "title": "Senior Software Engineer - Python",
                    "url": "https://adyen.com/careers/job123",
                    "match_score": 0.95
                },
                "match_reasons": [
                    "Matches your interest in Financial Technology",
                    "Has 3 roles matching Software Engineer",
                    "Looking for Python, Machine Learning skills you have"
                ],
                "positioning_advice": [
                    "Highlight your Python and ML experience..."
                ]
            }
        ],
        "inline_display_count": 2,
        "recruiters": [...]
    },
    "companies": [...]  // Backward compatibility
}
```

---

## Parameter Usage Map

### Parameters by Stage

| Parameter | Extraction | Normalization | Context Memory | Company Discovery | Job Verification | Enrichment | Response |
|-----------|-----------|---------------|----------------|------------------|------------------|------------|----------|
| **industry** | ✅ Extract | ✅ Normalize | ✅ Store | ✅ **USED** | ❌ | ✅ Match reason | ✅ Display |
| **location** | ✅ Extract | ✅ Expand | ✅ Store | ✅ **USED** | ❌ | ✅ Match reason | ✅ Display |
| **company_type** | ✅ Extract | ✅ Normalize | ✅ Store | ✅ **USED** | ❌ | ❌ | ✅ Display |
| **company_name** | ✅ Extract | ❌ | ✅ Store | ✅ **USED** | ❌ | ❌ | ✅ Display |
| **target_role** | ✅ Extract | ✅ Normalize | ✅ Store | ❌ | ✅ **USED** | ✅ Match reason | ✅ Display |
| **skills** | ✅ Extract | ✅ Normalize | ✅ Store | ❌ | ✅ **USED** | ✅ Match reason | ✅ Display |
| **years_experience** | ✅ Extract | ❌ | ✅ Store | ❌ | ✅ **USED** | ✅ Positioning | ❌ |
| **current_role** | ✅ Extract | ✅ Normalize | ✅ Store | ❌ | ❌ | ✅ Positioning | ❌ |
| **education** | ✅ Extract | ✅ Normalize | ✅ Store | ❌ | ❌ | ✅ Positioning | ❌ |

### Key Distinction: Company Discovery vs Job Verification

#### Company Discovery (Broad Search)
**Purpose**: Find relevant companies based on INDUSTRY + LOCATION
**Parameters Used**:
- ✅ industry
- ✅ location
- ✅ company_type (optional)
- ✅ company_name (if specific company search)

**NOT Used**:
- ❌ target_role
- ❌ skills
- ❌ years_experience

**Why**: Cast a wide net to find all companies in the target industry/location

#### Job Verification (Narrow Filtering)
**Purpose**: Verify companies have MATCHING JOBS for user's profile
**Parameters Used**:
- ✅ target_role (match job titles)
- ✅ skills (match job requirements)
- ✅ years_experience (match seniority)

**NOT Used**:
- ❌ industry (already filtered)
- ❌ location (already filtered)

**Why**: Ensure user can actually apply (has matching skills/experience)

---

## Context Accumulation System

### Multi-Turn Context Flow

#### Turn 1: "Show me fintech companies"
```python
# Extraction
extracted = {"target_industry": "fintech"}

# Normalization
normalized = {"target_industry": "Financial Technology"}

# Context Memory
conversation_context.current_search = {
    "industry": "Financial Technology",
    "location": None,  # From profile if available
    "role": "Software Engineer",  # From profile
    "skills": ["Python", "ML"]  # From profile
}

# Search uses: industry (✅) + location (from profile)
# Job verification uses: role (✅) + skills (✅)
```

#### Turn 2: "In Amsterdam"
```python
# Extraction (LLM PRESERVES CONTEXT!)
extracted = {
    "location": "Amsterdam",
    "target_industry": "Financial Technology"  # ✅ LLM remembered!
}

# Normalization
normalized = {
    "location": ["Amsterdam, Netherlands", ...],
    "target_industry": "Financial Technology"
}

# Context Memory (MERGE MODE)
turn_classification = {
    "turn_type": "refine_search",
    "preserve_context": True  # ✅ ACCUMULATE
}

# MERGE previous + new
previous = {
    "industry": "Financial Technology",
    "location": None
}

new = {
    "industry": "Financial Technology",  # Preserved
    "location": ["Amsterdam, Netherlands", ...]  # Added
}

# Result: ACCUMULATED context
conversation_context.current_search = {
    "industry": "Financial Technology",  # Turn 1
    "location": ["Amsterdam, Netherlands", ...],  # Turn 2
    "role": "Software Engineer",  # From profile
    "skills": ["Python", "ML"]  # From profile
}
```

#### Turn 3: "With visa sponsorship"
```python
# Extraction
extracted = {
    "visa_sponsorship": True,
    "target_industry": "Financial Technology",  # Preserved
    "location": "Amsterdam"  # Preserved
}

# Context Memory (ACCUMULATE)
conversation_context.current_search = {
    "industry": "Financial Technology",  # Turn 1
    "location": ["Amsterdam, Netherlands", ...],  # Turn 2
    "visa_sponsorship": True,  # Turn 3
    "role": "Software Engineer",
    "skills": ["Python", "ML"]
}
```

### Context Merge Algorithm

```python
def merge_context(previous_search, new_extractions, preserve_context, profile):
    """
    Merge previous search with new extractions

    Logic:
    1. If preserve_context: MERGE (accumulate)
    2. Else: REPLACE (new search)
    3. Always fallback to profile if missing
    """

    if preserve_context:
        # ACCUMULATE MODE
        merged = previous_search.copy()

        # Add/update with new extractions
        for key, value in new_extractions.items():
            if value is not None:
                merged[key] = value

        # Profile fallback for missing fields
        for key in ["industry", "location", "role", "skills"]:
            if merged.get(key) is None and profile.get(key):
                merged[key] = profile[key]

        return merged
    else:
        # REPLACE MODE
        new_search = {}

        # Use new extractions
        for key, value in new_extractions.items():
            new_search[key] = value

        # Profile fallback
        for key in ["industry", "location", "role", "skills"]:
            if new_search.get(key) is None and profile.get(key):
                new_search[key] = profile[key]

        return new_search
```

---

## Memory Architecture

### Three Types of Memory

#### 1. Short-Term Memory (State)
**Scope**: Current workflow execution
**Lifetime**: Single turn
**Storage**: In-memory dict

```python
state = {
    "current_message": "Show me fintech companies",
    "extracted_fields": {...},
    "query_results": {...},
    # Cleared each turn
}
```

#### 2. Context Memory (Conversation Context)
**Scope**: Conversation session
**Lifetime**: Until user leaves
**Storage**: SQLite checkpointer

```python
conversation_context = {
    "turn_count": 5,
    "current_search": {
        "industry": "Financial Technology",
        "location": ["Amsterdam, Netherlands"]
    },
    "shown_companies": [...],  # Accumulated
    "search_history": [...],  # Accumulated
    "persistent_dimensions": {...}  # Sticky context
}
```

**Persisted in**: SQLite `career_advisor.db`

#### 3. Long-Term Memory (Profile + Database)
**Scope**: User account
**Lifetime**: Permanent
**Storage**: Supabase PostgreSQL

```python
# Supabase: user_profiles table
profile = {
    "user_id": "user-123",
    "skills": ["Python", "Machine Learning"],
    "target_role": "Software Engineer",
    "target_industry": "AI/ML",
    "location": "Berlin",
    "years_experience": 3,
    "education": "Computer Science",
    "preferences": {...}
}

# Supabase: conversation_sessions table
session = {
    "thread_id": "abc-123",
    "user_id": "user-123",
    "conversation_context": {...},  # From context memory
    "total_turns": 5,
    "companies_explored": 15
}

# Supabase: interaction_logs table
interactions = [
    {
        "turn_number": 1,
        "user_message": "Show me fintech companies",
        "bot_response": "Found 5 companies...",
        "intent": "search_companies",
        "companies_returned": 5
    }
]
```

### Memory Flow

```
USER INPUT
    ↓
[Short-Term] State (current turn)
    ↓
[Context] conversation_context (session)
    ↓
[Long-Term] Supabase profile + logs (permanent)

RETRIEVAL:
[Long-Term] profile → [Context] conversation_context → [Short-Term] state
```

### Profile Fallback Hierarchy

```python
# Tier 1: Extracted from current message
value = extracted_fields.get("target_role")

# Tier 2: From conversation context (previous turns)
if not value:
    value = conversation_context.get("current_search", {}).get("role")

# Tier 3: From long-term profile
if not value:
    value = profile.get("target_role")

# Tier 4: Default
if not value:
    value = "professional"
```

---

## Summary: Critical Data Flows

### 1. Parameter Split: Discovery vs Verification
```
COMPANY DISCOVERY (Broad)
- industry ✅
- location ✅
- company_type ✅
↓
20 companies found

JOB VERIFICATION (Narrow)
- target_role ✅
- skills ✅
- years_experience ✅
↓
5 companies with matching jobs
```

### 2. Profile Integration
```
User says: "Show me companies"
    ↓
Extract: {} (nothing extracted)
    ↓
Profile fallback:
    industry = profile.target_industry
    location = profile.location
    role = profile.target_role
    skills = profile.skills
    ↓
Search with profile values
```

### 3. Context Accumulation
```
Turn 1: industry
    ↓ (preserve)
Turn 2: industry + location
    ↓ (preserve)
Turn 3: industry + location + visa
    ↓
Accumulated constraints
```

### 4. Memory Persistence
```
State (turn) → Context (session) → Database (permanent)
```

---

**End of Complete Workflow Flow Documentation**
