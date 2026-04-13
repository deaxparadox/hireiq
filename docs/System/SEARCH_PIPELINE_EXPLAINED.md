# Search Pipeline — Complete Technical Walkthrough

Both `/browse` and `/chat` share the same core search engine but enter it differently.

---

## Full Pipeline Diagram

```
=== /browse Endpoint (Matches Section) ===       === /chat Endpoint ===

Frontend UI filters                               User message
(industry, search, sort, limit)                   ("QA Engineer in Amsterdam")
        │                                                 │
        ▼                                                 ▼
┌──────────────────────┐                    ┌──────────────────────────┐
│  1. ROUTE            │                    │  1. ROUTE                │
│  GET /api/companies/ │                    │  POST /chat              │
│       browse         │                    │                          │
│  Query params:       │                    │  Body (ChatMessage):     │
│    limit (int=10)    │                    │    content (str)         │
│    sort (str=        │                    │    session_id (str)      │
│      "best_match")   │                    │    timestamp (datetime)  │
│    industry (str?)   │                    │    message_type (str=    │
│    search (str?)     │                    │      "user")             │
│    enrich (bool=     │                    │    metadata (dict)       │
│      false)          │                    │                          │
│                      │                    │  Load user profile       │
│  Load user profile   │                    │  Load conversation       │
│                      │                    │    history (session_id)  │
└──────────┬───────────┘                    └────────────┬─────────────┘
           │                                             ▼
           ▼                                ┌──────────────────────────┐
┌──────────────────────┐                    │  2. LANGGRAPH WORKFLOW   │
│  2. BROWSE SERVICE   │                    │                          │
│                      │                    │  ingest_and_prepare      │
│  UI filters →        │                    │       ↓                  │
│    explicit_fields   │                    │  extract_and_normalize   │
│    (HARD constraints)│                    │  (LLM extracts fields    │
│                      │                    │   from natural language)  │
│  Profile fields →    │                    │       ↓                  │
│    implicit          │                    │  decide_route            │
│    (soft, scoring)   │                    │       ↓                  │
│                      │                    │  execute_search          │
│  Builds              │                    │                          │
│  CoreSearchInput     │                    │  Builds CoreSearchInput  │
└──────────┬───────────┘                    └────────────┬─────────────┘
           │                                             │
           └──────────────┬──────────────────────────────┘
                          ▼
    ┌─────────────────────────────────────────────────┐
    │                                                 │
    │         UNIFIED CORE SEARCH                     │
    │         core_search_service.py                   │
    │         execute_core_search()                    │
    │                                                 │
    │  ┌───────────────────────────────────────────┐  │
    │  │  A. NORMALIZE                             │  │
    │  │  /chat: already done → use as-is          │  │
    │  │  /browse: raw → normalize here            │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  B. PROFILE FALLBACK MERGE                │  │
    │  │  Extracted fields override profile.        │  │
    │  │  Profile fills gaps only.                  │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  C. EXPAND                                │  │
    │  │  Transferable industries (P→I graph)       │  │
    │  │  Industry hierarchy (parent→children)      │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  D. RETRIEVE                              │  │
    │  │  Multi-strategy Supabase search            │  │
    │  │  Returns: raw company rows                 │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  E. POST-PROCESS                          │  │
    │  │  Validate websites, filter bad data        │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  F. GRAPH RANKING                         │  │
    │  │  Sort by P→I employment share weights      │  │
    │  │  (ordering only, no score assigned)         │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  G. BLACKLIST                             │  │
    │  │  Remove blocked companies                  │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  H. TIERING + SCORING                     │  │
    │  │  Look at each company's JOBS:              │  │
    │  │    Tier A = role match                     │  │
    │  │    Tier B = skills match                   │  │
    │  │    Tier C = no matching job                │  │
    │  │  Then 8-component composite → 0-100 score  │  │
    │  │  (scoring runs INSIDE tiering service)     │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  I. FILTER                                │  │
    │  │  Keep Tier A + B only                      │  │
    │  │  Score >= 40 floor                         │  │
    │  │  Confidence thresholds → agent_action       │  │
    │  └─────────────────┬─────────────────────────┘  │
    │                    ▼                             │
    │  ┌───────────────────────────────────────────┐  │
    │  │  J. LIMIT + RETURN                        │  │
    │  │  Cap to N results                          │  │
    │  └───────────────────────────────────────────┘  │
    │                                                 │
    └──────────────────┬──────────────────────────────┘
                       │
           ┌───────────┴───────────┐
           ▼                       ▼
┌──────────────────────┐ ┌──────────────────────────┐
│  POST-SEARCH         │ │  POST-SEARCH             │
│  (browse)            │ │  (chat)                  │
│                      │ │                          │
│  get_basic_scores()  │ │  LLM enrichment:         │
│  (local, fast)       │ │    match_reasons         │
│                      │ │    positioning_advice     │
│  _transform_         │ │    career_intelligence    │
│    companies()       │ │                          │
│  (format for grid)   │ │  LLM response text       │
│                      │ │  panel_data for sidebar   │
└──────────────────────┘ └──────────────────────────┘
```

---

## Data Inputs Per Step

The diagram above shows control flow. The diagram below shows where each block
gets its ontology/database inputs from. Arrows on the right indicate side inputs
feeding into that block.

```
                          │
                          ▼
    ┌───────────────────────────────────────────┐  ◀── Ontology Cache
    │  A. NORMALIZE                             │      core/ontology_cache.py
    │  raw query → canonical keys                │      9,200+ synonyms from
    │  /chat: already done (LLM did it)         │      industries.json, professions.json,
    │  /browse: normalize here                  │      skills.json, locations.json
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── Supabase: user_profiles
    │  B. PROFILE FALLBACK MERGE                │      target_role, target_industry,
    │  Extracted fields override profile        │      resume_skills, target_location,
    │  Profile fills gaps only                  │      working_language_pref, etc.
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── Ontology Cache
    │  C. EXPAND                                │      profession_industry.json
    │  Transferable industries (P→I)            │      (P→I employment share graph)
    │  Industry hierarchy (parent→children)     │      industries.json
    │                                            │      (parent→child hierarchy)
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── Ontology Translator
    │  D. RETRIEVE                              │      services/search/ontology_translator.py
    │  text_search → exact_match → fuzzy_match  │      canonical → PredictLeads categories
    │  SQL against Supabase jobs + companies    │      canonical → O*NET family codes
    │                                            │  ◀── Supabase: jobs + companies
    │                                            │      (queried via search_engine.py)
    │                                            │  ◀── 5-min TTL in-memory cache
    │                                            │      (MD5-keyed on search params)
    │                                            │  ◀── LLM (Gemini)
    │                                            │      only for fuzzy_match strategy
    │                                            │      (5 industry variations)
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── URL/website validator
    │  E. POST-PROCESS                          │      (drops broken websites)
    │  Validate websites, filter bad data       │      search intent filter
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── Ontology Cache
    │  F. GRAPH RANKING                         │      P→I employment share weights
    │  Sort by P→I employment share             │      from profession_industry.json
    │  (ordering only, no score assigned)        │      (static — same data as Step C)
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── Supabase: company_blacklist
    │  G. BLACKLIST                             │      (global block list)
    │  Remove blocked companies                 │
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── Supabase: jobs (per company)
    │  H. TIERING + SCORING                     │      fetches each company's open jobs
    │                                            │
    │  Tier A = role match (title via ontology)  │  ◀── Ontology Cache
    │  Tier B = skills match (2+ user skills)    │      role synonyms, skill adjacency
    │  Tier C = no matching job                  │      (Django = 0.5 × Python, etc.)
    │                                            │
    │  8-component composite → 0-100 score:      │  ◀── Hiring Signals Service
    │    role_match     0.25                     │      services/hiring_signals_service.py
    │    market         0.20  ← market_view      │      real-time metrics from
    │    location       0.10                     │      jobs + companies tables
    │    freshness      0.10                     │      (velocity, intensity, freshness)
    │    company_fit    0.10                     │
    │    logistics      0.10                     │  ◀── Labor Market Research (LMR)
    │    industry_depth 0.10                     │      user_profiles.labor_market_research
    │    category       0.05                     │      (JSONB, saved post-voice via
    │                                            │       SC-13 labor_market_research_service)
    │  CI-2 preference penalties applied         │
    │  after composite is computed               │  ◀── Knowledge Graph market_view
    │                                            │      built by portfolio_service
    │                                            │      ._build_market_view(LMR + HS-LITE)
    │                                            │      → opportunity_label per industry
    │                                            │      (sweet_spot, hot_crowded, etc.)
    │                                            │
    │                                            │  ◀── User preferences
    │                                            │      exclusions + company reaction
    │                                            │      history (CI-2 penalties)
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── Hardcoded thresholds
    │  I. FILTER                                │      Tier A+B only (drop Tier C)
    │  Keep Tier A + B only                      │      composite score ≥ 40 floor
    │  Score >= 40 floor                         │      agent_action thresholds:
    │  Confidence thresholds → agent_action      │        ≥ 90 → auto_draft
    │                                            │        ≥ 75 → recommend
    │                                            │        ≥ 60 → watchlist
    │                                            │        < 60 → ignore (dropped)
    └─────────────────┬─────────────────────────┘
                      ▼
    ┌───────────────────────────────────────────┐  ◀── limit param (default 10)
    │  J. LIMIT + RETURN                        │      from /browse query param
    │  Cap to N results                         │      or /chat request
    │  Return CoreSearchResult                   │
    └───────────────────────────────────────────┘
```

### Quick reference: where each data source is consulted

| Data source                                  | Used in steps       |
|-----------------------------------------------|---------------------|
| Ontology Cache (industries/professions/skills)| A, C, F, H          |
| Ontology Translator (PL categories, O*NET)    | D                   |
| Supabase: user_profiles                       | B, H (LMR JSONB)    |
| Supabase: jobs                                | D, H                |
| Supabase: companies                           | D                   |
| Supabase: company_blacklist                   | G                   |
| Hiring Signals Service (live, in-memory)      | H                   |
| Knowledge Graph market_view (LMR + HS-LITE)   | H                   |
| LLM (Gemini)                                  | D (fuzzy only), pre-A (chat extraction) |
| 5-min TTL cache                               | D                   |

---

## Step-by-Step Explanation

### Entry Points

---

#### /browse — Step 1: Route (companies_routes.py:419)

```
Frontend UI filters
(industry, search, sort, limit)
        │
        ▼
┌──────────────────────┐
│  1. ROUTE            │
│  GET /api/companies/ │
│       browse         │
│                      │
│  Query params:       │
│    limit (int=10)    │
│    sort (str=        │
│      "best_match")   │
│    industry (str?)   │
│    search (str?)     │
│    enrich (bool=     │
│      false)          │
│                      │
│  Load user profile   │
└──────────┬───────────┘
```

The matches section on the frontend calls `GET /api/companies/browse` with optional
query parameters: `industry`, `search`, `sort`, `limit`, and `enrich`.

The route handler loads the authenticated user's profile from Supabase (if logged in)
and passes everything to the BrowseService.

**File**: `backend/routes/companies_routes.py:419-502`

---

#### /browse — Step 2: Browse Service (browse_service.py:148)

```
┌──────────────────────┐
│  2. BROWSE SERVICE   │
│                      │
│  UI filters →        │
│    explicit_fields   │
│    (HARD constraints)│
│                      │
│  Profile fields →    │
│    implicit          │
│    (soft, scoring)   │
│                      │
│  Builds              │
│  CoreSearchInput     │
└──────────┬───────────┘
           │
           └──→ enters UNIFIED CORE SEARCH
```

This is where UI filters get translated into search inputs. The key function is
`_build_browse_explicitness()` which separates inputs into two categories:

- **Explicit fields** (HARD constraints): Things the user actively selected in the UI.
  If they picked "Healthcare" from the industry dropdown, that becomes a hard filter —
  only healthcare companies should come back.

- **Implicit fields** (soft preferences): Things from the user's profile like
  `target_role` or `resume_skills`. These boost scoring but don't exclude companies.

The output is a `CoreSearchInput` with `raw_fields` and `explicit_fields`.

**File**: `backend/services/user/browse_service.py:148-303`

---

#### /chat — Step 1: Route (chat_routes.py:324)

```
User message
("QA Engineer in Amsterdam")
        │
        ▼
┌──────────────────────────┐
│  1. ROUTE                │
│  POST /chat              │
│                          │
│  Body (ChatMessage):     │
│    content (str)         │
│    session_id (str)      │
│    timestamp (datetime)  │
│    message_type (str=    │
│      "user")             │
│    metadata (dict)       │
│                          │
│  Load user profile       │
│  Load conversation       │
│    history (session_id)  │
└────────────┬─────────────┘
```

The chat endpoint receives a POST with the user's message and a `session_id` for
conversation continuity. It loads the user's profile fresh from the database (not
cached) and retrieves the existing conversation history.

**File**: `backend/routes/chat_routes.py:324-768`

---

#### /chat — Step 2: LangGraph Workflow (graph.py:231)

```
┌──────────────────────────┐
│  2. LANGGRAPH WORKFLOW   │
│                          │
│  ingest_and_prepare      │
│       ↓                  │
│  extract_and_normalize   │
│  (LLM extracts fields    │
│   from natural language)  │
│       ↓                  │
│  decide_route            │
│       ↓                  │
│  execute_search          │
│                          │
│  Builds CoreSearchInput  │
└────────────┬─────────────┘
             │
             └──→ enters UNIFIED CORE SEARCH
```

The chat message goes through a 7-node directed graph:

1. **ingest_and_prepare** — Setup, load conversation state
2. **extract_and_normalize** — LLM (Gemini Flash) reads the natural language message
   and extracts structured fields. "QA Engineer in Amsterdam" becomes
   `{target_role: "QA Engineer", location: "Amsterdam"}`. Also handles multi-turn
   context: if the user previously searched for "QA Engineer in Amsterdam" and now
   says "What about fintech?", the LLM rewrites it to "Show me fintech QA roles in
   Amsterdam" before extracting.
3. **decide_route** — Based on the extracted intent, routes to one of:
   `execute_search`, `filter_context`, `clarify_user`, or `generate_response`
4. **execute_search** — Builds `CoreSearchInput` with pre-normalized fields and calls
   the unified core search (same function as /browse)
5. **generate_response** — All branches converge here for the final reply

**Files**: `backend/graph/workflow/graph.py:231-321`,
`backend/graph/workflow/nodes/extract_and_normalize.py:47-220`,
`backend/graph/workflow/nodes/execute_search.py:97-251`

---

### Unified Core Search (Shared by Both Endpoints)

Everything below runs identically for `/browse` and `/chat`. The function is
`execute_core_search()` in `core_search_service.py`.

**File**: `backend/services/search/core_search_service.py:119-690`

---

#### Step A: Normalize

```
┌───────────────────────────────────────────┐
│  A. NORMALIZE                             │
│  /chat: already done → use as-is          │
│  /browse: raw → normalize here            │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Ensures both endpoints produce the same data format before searching.

- `/chat` path: Fields are already normalized by the LLM extraction step. Used as-is.
- `/browse` path: Raw fields (e.g. `industry="healthcare"`) get normalized through
  `normalization_service.normalize()` which maps them to canonical ontology terms.

Both paths produce three things:
- `normalized_fields` — Human-readable canonical names (e.g. `"Healthcare"`)
- `normalized_keys` — Machine keys for database joins (e.g. `"healthcare"`)
- `explicit_fields` — Set of field names that are HARD constraints

**Why it matters**: Without normalization, "healthcare", "Healthcare", and "Health Care"
would be three different searches. The ontology cache (9,200+ synonyms) maps them all
to one canonical term.

**File**: `backend/services/search/core_search_service.py:188-211`

---

#### Step B: Profile Fallback Merge

```
┌───────────────────────────────────────────┐
│  B. PROFILE FALLBACK MERGE                │
│  Extracted fields override profile.        │
│  Profile fills gaps only.                  │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Fills in gaps using the user's saved profile, without overriding
what was explicitly searched for.

Rules:
- Extracted/normalized fields ALWAYS win over profile fields
- Profile only fills in fields that are MISSING from the search
- Tracks which fields came from profile (for transparency/debugging)

Example:
- User searches: "healthcare" (only industry specified)
- Profile has: `target_role="QA Engineer"`, `resume_skills=["Python", "Selenium"]`
- After merge: `{target_industry: "Healthcare", target_role: "QA Engineer", skills: ["Python", "Selenium"]}`
- Transparency log: "Profile fallback used: target_role, skills"

**Why it matters**: Without this, a /browse search for just "healthcare" with no other
filters would return generic results. With profile fallback, the pipeline knows the
user is a QA Engineer with Python skills, so it can tier and score companies
specifically for them.

**File**: `backend/services/search/core_search_service.py:226-286`

---

#### Step C: Expand

```
┌───────────────────────────────────────────┐
│  C. EXPAND                                │
│  Transferable industries (P→I graph)       │
│  Industry hierarchy (parent→children)      │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Broadens the search intelligently using the ontology knowledge graph.

Two expansion mechanisms:

1. **Transferable Industries** — When the user has a `target_role` but did NOT specify
   an industry, the system uses the Profession→Industry (P→I) graph to find industries
   where that role commonly exists.

   Example: "QA Engineer" with no industry → adds Software, Finance, Healthcare
   (because the graph knows QA Engineers work in those industries)

2. **Industry Hierarchy** — When an industry IS specified, expands it to include
   subcategories.

   Example: "Healthcare" → also searches Biotechnology, Pharmaceutical, Medical Devices

**Why it matters**: Without expansion, searching "QA Engineer" with no industry would
only find companies that happen to match on other criteria. With expansion, the system
proactively searches the industries where QA Engineers actually work.

**File**: `backend/services/search/core_search_service.py:288-351`

---

#### Step D: Retrieve

```
┌───────────────────────────────────────────┐
│  D. RETRIEVE                              │
│  Multi-strategy Supabase search            │
│  Returns: raw company rows                 │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Queries the `jobs` table in Supabase using a multi-strategy SQL
cascade, then joins to `companies` via `company_id`.

Strategies (tried in order, stops when enough results found):
1. **text_search** (`strategies/text_search.py`) — Translates user's industry to
   PredictLeads categories and role to O*NET families via `ontology_translator.py`,
   then runs SQL: `jobs.categories OVERLAPS [translated] AND jobs.onet_family IN
   [translated]`. Also filters by structured `location_data` or text `location`.
   Returns company_ids from matching jobs, then fetches those companies.
2. **exact_match** (`strategies/exact_match.py`) — Same approach as text_search
   (translated categories + O*NET), slightly different query shape. Returns empty
   if no job-backed company_ids found (stricter than text_search).
3. **fuzzy_match** (`strategies/fuzzy_match.py`) — Uses LLM (Gemini) to generate
   5 industry variations (e.g. "AI" -> ["Artificial Intelligence", "Machine Learning",
   ...]), translates ALL variations to categories, then runs the same SQL job query.
   Broader recall but slower (LLM call).

**All three strategies are SQL queries against Supabase.** There is NO vector search,
NO pgvector, NO embedding-based retrieval. The codebase has `core/embeddings.py`
(sentence-transformers) but it is used only for NLP tasks (ontology fallback,
reference resolution, extraction dimensions) — NOT for company retrieval.

NOTE: The `settings.skip_semantic_search` flag was explicitly removed (see
`settings.py:235` comment: "REMOVED: skip_semantic_search -- no semantic/vector
search exists in retrieval"). There is no vector/semantic search code path.

Each strategy queries `jobs` first, then fetches matching `companies`. This means an
empty `jobs` table causes all three strategies to return zero results.

Results are cached with a 5-minute TTL keyed by MD5 hash of the search parameters.

**File**: `backend/services/search/core_search_service.py:353-388`,
`backend/graph/components/search/search_engine.py:329-444`

---

#### Step E: Post-Process

```
┌───────────────────────────────────────────┐
│  E. POST-PROCESS                          │
│  Validate websites, filter bad data        │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Cleans up the raw database results.

- Validates company websites (removes companies with broken/missing URLs)
- Filters by search intent (removes irrelevant results)
- Caps the count to prevent downstream steps from processing too many companies

No scoring or ranking happens here — purely data quality cleanup.

**File**: `backend/graph/components/search/search_engine.py:757-943`

---

#### Step F: Graph Ranking

```
┌───────────────────────────────────────────┐
│  F. GRAPH RANKING                         │
│  Sort by P→I employment share weights      │
│  (ordering only, no score assigned)         │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Reorders companies using the Profession→Industry (P→I) ontology
graph's employment share weights.

Example for "QA Engineer":
- The graph knows: 35% of QA Engineers work in Software Development, 12% in Finance,
  8% in Healthcare, 3% in Retail
- Companies in Software Development get sorted to the top
- Companies in Retail get sorted to the bottom

This is ORDERING only — no numerical score is assigned. It just rearranges the list
so that companies in the most relevant industries appear first.

Enabled by default (`GRAPH_RANKING_ENABLED=True` in settings.py:150).

**Why it matters**: Without graph ranking, a "QA Engineer" search might show a retail
company before a software company just because the retail company happened to match
on some other criterion. Graph ranking uses real employment data to put the most
likely-to-hire industries first.

**File**: `backend/services/search/core_search_service.py:396-468`

---

#### Step G: Blacklist

```
┌───────────────────────────────────────────┐
│  G. BLACKLIST                             │
│  Remove blocked companies                  │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Removes companies that are globally blocked.

Fetches the `company_blacklist` table from Supabase and excludes any companies found
in it. This happens before tiering so that blacklisted companies never get scored
or shown to any user.

**File**: `backend/services/search/core_search_service.py:470-497`

---

#### Step H: Tiering + Scoring

```
┌───────────────────────────────────────────┐
│  H. TIERING + SCORING                     │
│  Look at each company's JOBS:              │
│    Tier A = role match                     │
│    Tier B = skills match                   │
│    Tier C = no matching job                │
│  Then 8-component composite → 0-100 score  │
│  (scoring runs INSIDE tiering service)     │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Classifies each company into Tier A, B, or C by looking at its JOBS
in the `jobs` table, then scores each company with an 8-component composite score.

Both tiering and scoring happen inside a single call to
`CompanyTieringService.compute_company_tiers()`. From `core_search_service.py`'s
perspective this is one step (lines 499-549).

**Tiering** — for each company, the service fetches its open jobs and checks each one:

- **Tier A (role_match)**: A job title matches the user's target role via ontology.
  Example: User wants "QA Engineer", company has a job titled "SDET" — the ontology
  knows these are equivalent, so it's a role match.

- **Tier B (skills_match)**: A job requires 2+ of the user's skills, but the job
  title doesn't match the target role. Example: A "DevOps Engineer" role that needs
  Python and Selenium — the user has those skills even though the title doesn't match.

- **Tier C (explore)**: The company is in the right industry but has no jobs matching
  the user's role or skills.

Rules:
- Each job gets ONE classification: ROLE > SKILLS > NONE (priority order)
- A company gets the BEST tier from any of its jobs (if one job is Tier A and another
  is Tier B, the company is Tier A)
- Skill matching uses ontology adjacency: Django counts as 0.5x Python

**IMPORTANT**: If the `jobs` table is empty, ALL companies become Tier C because there
are no jobs to match against. This is a data dependency, not a bug.

**Scoring** — after tiering, an 8-component composite score (0-100) is computed for
each company (lines 932-956 inside the tiering service):

| Component      | Weight | What It Measures                              |
|----------------|--------|-----------------------------------------------|
| role_match     | 0.25   | How well the best job title matches the user's target role |
| market         | 0.20   | Industry hiring demand for this role (sweet_spot=1.0, hot_crowded=0.5) |
| location       | 0.10   | Geographic fit (user location vs job/company location) |
| freshness      | 0.10   | How recently the job was posted (newer = higher) |
| company_fit    | 0.10   | Company size/type alignment with user preferences |
| logistics      | 0.10   | Remote/visa/salary fit                        |
| industry_depth | 0.10   | Depth of match within the industry            |
| category       | 0.05   | Job category alignment                        |

Calculation: `score = sum(weight * component_score)` scaled to 0-100.

Special rules:
- If a component has no data, it defaults to 0.5 (neutral)
- If 4 or more of the 8 components have no signal at all, the score is forced to 0
  (not enough data to meaningfully score this company)
- After scoring, CI-2 preference penalties are applied (user exclusions and
  company reaction penalties reduce the score)

**Files**: `backend/services/tiering/company_tiering_service.py:560-970`,
`backend/services/tiering/apply_now_composite_scoring.py`

---

#### Step I: Filter

```
┌───────────────────────────────────────────┐
│  I. FILTER                                │
│  Keep Tier A + B only                      │
│  Score >= 40 floor                         │
│  Confidence thresholds → agent_action       │
└─────────────────┬─────────────────────────┘
                  ▼
```

**What it does**: Three filters in sequence that remove low-quality results.

**Filter 1 — Tier A + B only** (core_search_service.py:553):
```
Keep companies where tier is "A" or "B" — drop all Tier C.
```
This enforces the "Apply Now" rule: only show companies where the user can actually
apply to a matching job. Tier C companies (right industry, no matching job) are
excluded.

**NOTE**: If the jobs table is empty, ALL companies are Tier C, and this filter removes
everything. This is why an empty jobs table produces zero results even with 2000
companies.

**Filter 2 — Composite score floor** (core_search_service.py:559-562):
```
Keep companies where composite_score >= 40.
```
Companies below 40 don't have enough signal to be useful recommendations.

**Filter 3 — Confidence thresholds** (core_search_service.py:596-614):
Based on the composite score, each company gets an `agent_action`:
- Score >= 90 → `auto_draft` (agent should auto-save this)
- Score >= 75 → `recommend` (show prominently to user)
- Score >= 60 → `watchlist` (show but lower priority)
- Score < 60  → `ignore` (filtered out, not shown)

Companies with `ignore` action are removed from results.

**File**: `backend/services/search/core_search_service.py:551-614`

---

#### Step J: Limit + Return

```
┌───────────────────────────────────────────┐
│  J. LIMIT + RETURN                        │
│  Cap to N results                          │
└───────────────────────────────────────────┘
```

**What it does**: Caps results to the requested limit (default 10) and packages them
into a `CoreSearchResult`.

The result includes:
- `companies` — Final list of companies with tier, score, and agent_action
- `apply_now_distribution` — Count of role_match vs skills_match companies
- `normalized_fields` — What the search was actually for (for debugging)
- `profile_fallback_used` — Whether profile data was used to fill gaps
- `profile_fallback_fields` — Which specific fields came from profile

**File**: `backend/services/search/core_search_service.py:616-678`

---

### Post-Search (Endpoint-Specific)

---

#### /browse Post-Search (browse_service.py:251)

```
┌──────────────────────┐
│  POST-SEARCH         │
│  (browse)            │
│                      │
│  get_basic_scores()  │
│  (local, fast)       │
│                      │
│  _transform_         │
│    companies()       │
│  (format for grid)   │
└──────────────────────┘
```

After core search returns, browse does lightweight local processing:

- `get_basic_scores()` — Computes `match_percentage` and `matching_skills` using
  local skill overlap (no LLM call). Fast.
- `_transform_companies()` — Formats company data for the frontend grid layout.

No LLM calls unless `enrich=true` is explicitly passed (legacy mode).

**File**: `backend/services/user/browse_service.py:251-274`

---

#### /chat Post-Search (generate_response.py:35)

```
┌──────────────────────────┐
│  POST-SEARCH             │
│  (chat)                  │
│                          │
│  LLM enrichment:         │
│    match_reasons         │
│    positioning_advice     │
│    career_intelligence    │
│                          │
│  LLM response text       │
│  panel_data for sidebar   │
└──────────────────────────┘
```

After core search returns, chat does LLM-heavy enrichment:

- Per-company LLM enrichment: generates `match_reasons` ("Has 3 QA Engineer roles"),
  `positioning_advice` ("Highlight your Selenium experience"), and
  `career_intelligence` (industry fit analysis)
- LLM generates a conversational response: "I found 5 companies in Amsterdam with QA
  roles. Here are the top matches..."
- Builds `panel_data` for the frontend sidebar with `inline_display_count` (how many
  company cards to show inline in the chat)

**Files**: `backend/graph/workflow/nodes/generate_response.py:35-233`,
`backend/services/conversation/response_service.py:131-342` (enrich_results),
`backend/services/conversation/response_service.py:719-765` (panel data builder)

---

## Key Differences Between /browse and /chat

| Aspect              | /browse                          | /chat                              |
|---------------------|----------------------------------|-------------------------------------|
| Entry               | UI filters (dropdown, search box) | Natural language message            |
| Extraction          | Direct param mapping             | LLM extracts fields from text       |
| Normalization       | Done inside core search          | Done before core search (in graph)  |
| Multi-turn          | No — each request is standalone  | Yes — context from previous turns   |
| Core search         | IDENTICAL                        | IDENTICAL                           |
| Post-search         | Local skill matching (fast)      | LLM enrichment (slower, richer)     |
| Response format     | Company list for grid            | Conversational text + panel sidebar |

---

## Known Issue: Empty Jobs Table

If the `jobs` table has no data:

```
Step D: Retrieve      →  finds companies (works fine)
Step H: Tiering       →  no jobs to match → ALL companies become Tier C
Step I: Filter        →  keep only Tier A + B → removes everything
Result: 0 companies returned despite 2000 in database
```

The pipeline is designed to show companies where the user can apply to a job. Without
jobs data, it has nothing to match against and returns empty results.
