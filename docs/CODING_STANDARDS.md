# Coding Standards & Guardrails

**Purpose:** Ensure maintainable, reliable, scalable code with separation of concerns.

---

## Claude Contract (Paste This in Every Prompt)

```
You are implementing inside a fixed architecture.
Do not invent scoring, ranking, or inference.
Separate filtering, classification, discovery, and preferences.
Use pure functions and typed inputs.
Handle unknowns explicitly.
Never remove data unless explicitly instructed.
If uncertain, ask before implementing.
```

---

## Architectural Guardrails (Non-Negotiable)

### 1. One Responsibility per Module

**Rule:** A file does ONE thing. If you need "and", it's wrong.

```python
# ✅ ALLOWED
job_filtering.py      → removes impossible jobs
job_classification.py → ROLE | SKILLS | NONE
discovery_service.py  → discovery only

# ❌ FORBIDDEN
job_matching_service.py that:
  - filters
  - classifies
  - scores
  - explains
  - logs analytics
```

**Enforcement:**
- If a file imports more than 3 domain concepts, it's a smell
- If a function name contains "and", split it

### 2. Hard Boundary Between Concepts

Claude must NEVER mix these:

| Concept | Can modify data? | Can filter? |
|---------|------------------|-------------|
| **Facts** | YES | YES |
| **Classification** | NO | NO |
| **Discovery** | NO | NO |
| **Preferences** | NO | NO |

```python
# ❌ WRONG - Preference used to filter
if work_life_balance < 0.5:
    remove_job(job)

# ✅ RIGHT - Only facts can filter
if job.language and not is_language_compatible(job.language, user.language):
    remove_job(job)
```

**Enforcement:**
- Filtering functions only live in `filtering/`
- Discovery functions cannot return jobs, only suggestions
- Classification functions return labels, never modify input

### 3. Canonical Folder Structure (Enforced)

```
backend/
  services/
    filtering/           # ONLY fact-based filtering
      __init__.py
      fact_filter_service.py
      language_filter.py
      level_filter.py
      location_filter.py
      models.py
      constants.py
    classification/      # ONLY job classification
    discovery/           # ONLY discovery suggestions
    tiering/             # ONLY company tiering
  tests/
    unit/
    integration/
    invariants/          # Contract tests
    golden_paths/        # End-to-end examples
```

If code doesn't follow this shape → stop and restructure.

---

## Data Flow Guardrails (No Hidden State)

### 1. Pure Functions by Default

**Rule:** Business logic must be deterministic and side-effect free.

```python
# ✅ ALLOWED - Pure function
def classify_job(job: Job, profile: UserProfile) -> MatchClass:
    ...

# ❌ FORBIDDEN - Hidden state
def classify_job(job: Job) -> MatchClass:
    profile = get_current_user_profile()  # Hidden dependency!
    ...
```

**Enforcement:**
- No global state access in business logic
- No DB calls inside logic
- No environment reads inside logic

### 2. IO at the Edges Only

**Rule:** Database, APIs, logging, and config belong at the edges.

```
routes / controllers     ← IO allowed here
    ↓
application services     ← Orchestration, can do IO
    ↓
domain logic (PURE)      ← NO IO, NO DB, NO APIs
```

Claude must NEVER:
- Query DB inside filtering logic
- Call APIs inside classification
- Log inside pure functions (pass logger or return events)

---

## Naming Guardrails (Prevent Semantic Drift)

### Names Must Encode Truth Level

**Required prefixes:**

| Prefix | Meaning | Example |
|--------|---------|---------|
| `remove_*` | Destructive filtering | `remove_impossible_jobs()` |
| `classify_*` | Labeling only | `classify_job()` |
| `suggest_*` | Discovery only | `suggest_industries()` |
| `explain_*` | Human text only | `explain_tier_reason()` |
| `is_*` | Boolean check | `is_language_compatible()` |
| `compute_*` | Calculation | `compute_level_distance()` |
| `flag_*` | Add warning | `flag_uncertain_language()` |

**Forbidden names:**
- `score_*` (implies ranking)
- `rank_*` (implies ordering by preference)
- `evaluate_*` (too vague)
- `compute_fit_*` (too vague)
- `process_*` (what does it do?)
- `handle_*` (what does it do?)

**Reason:** Names control future behavior. Ambiguous names invite slop.

---

## Type & Schema Guardrails

### No Raw Dicts Past the Boundary

**Rule:** Dicts allowed only at IO boundaries. Inside domain logic, use typed objects.

```python
# ✅ ALLOWED - Typed domain objects
@dataclass(frozen=True)
class Job:
    id: str
    title: str
    language: str | None
    level: str
    location: str | None
    work_arrangement: str | None

def remove_impossible_jobs(jobs: List[Job], user: UserProfile) -> FilterResult:
    ...

# ❌ FORBIDDEN - Raw dicts in domain logic
def remove_impossible_jobs(jobs: List[Dict[str, Any]], user: dict) -> list:
    if job["language"]:  # NO!
        ...
```

**Enforcement:**
- Any function with `Dict[str, Any]` in its signature is suspect
- Convert dicts to typed objects at service boundary
- Use frozen dataclasses for immutability

---

## Guardrails Against Over-Inference (LLM Failure Mode)

### No Guessing Missing Data

**Rule:** Missing ≠ False. Missing ≠ True. Missing = Unknown.

```python
# ✅ ALLOWED - Explicit unknown handling
if job.language is None:
    job = job.with_flag(FilterFlag.LANGUAGE_UNKNOWN)
    # Keep the job, don't filter

# ❌ FORBIDDEN - Silent assumption
if not job.language:
    assume_english = True  # NO! This is a lie

# ❌ FORBIDDEN - Silent filtering
if not job.language:
    continue  # NO! Don't hide uncertainty
```

**Enforcement:**
- Every optional field must have explicit handling
- Unknown states must propagate visibly
- Flags for uncertainty, not silent defaults

---

## Core Principles

### 1. Single Responsibility
Every function, class, and module should have ONE reason to change.

```python
# ❌ BAD: Function does multiple things
def process_jobs(jobs, user):
    # Filters jobs
    # Classifies jobs
    # Tiers companies
    # Generates response
    pass

# ✅ GOOD: Each function does one thing
def filter_impossible_jobs(jobs: List[Job], user: UserProfile) -> List[Job]:
    """Remove jobs that are impossible for user. Nothing else."""
    pass

def classify_job(job: Job, user: UserProfile) -> MatchClass:
    """Classify a single job. Nothing else."""
    pass
```

### 2. Pure Functions Where Possible
Functions should be deterministic - same input = same output. No hidden state.

```python
# ❌ BAD: Hidden dependency on global state
_cache = {}
def is_language_compatible(job_lang, user_lang):
    if job_lang in _cache:  # Hidden state
        return _cache[job_lang]
    # ...

# ✅ GOOD: Pure function, all dependencies explicit
def is_language_compatible(
    job_language: str,
    user_language: str,
    language_mappings: Dict[str, List[str]]  # Explicit dependency
) -> bool:
    """Check language compatibility. Pure function."""
    pass
```

### 3. Explicit Over Implicit
No magic. No hidden behavior. Everything should be obvious from reading the code.

```python
# ❌ BAD: Magic number, unclear behavior
if score > 0.7:
    return "A"

# ✅ GOOD: Named constant, clear meaning
TIER_A_THRESHOLD = 0.7  # Minimum score for Tier A

if score > TIER_A_THRESHOLD:
    return TierLevel.A
```

### 4. Fail Fast, Fail Loud
Errors should be caught early and reported clearly. No silent failures.

```python
# ❌ BAD: Silent failure
def get_user_language(profile):
    return profile.get("language", "english")  # Silent default

# ✅ GOOD: Explicit handling
def get_user_language(profile: UserProfile) -> str:
    language = profile.language
    if not language:
        logger.warning(f"User {profile.id} has no language set, using default")
        return DEFAULT_LANGUAGE
    return language
```

---

## Code Organization

### Directory Structure
```
backend/services/
├── filtering/                    # Hard constraint filtering
│   ├── __init__.py
│   ├── fact_filter_service.py   # Main service (orchestration)
│   ├── language_filter.py       # Language-specific logic
│   ├── level_filter.py          # Level-specific logic
│   ├── location_filter.py       # Location-specific logic
│   ├── models.py                # Pydantic models for this domain
│   └── constants.py             # Configuration constants
├── tiering/                      # Classification & tiering
├── intelligence/                 # Discovery, career paths
└── ...
```

### File Size Limits
- **Max 300 lines per file** - If larger, split by responsibility
- **Max 50 lines per function** - If larger, extract helpers
- **Max 10 parameters per function** - If more, use a config object

### Naming Conventions
```python
# Files: snake_case
fact_filter_service.py

# Classes: PascalCase
class FactFilterService:

# Functions: snake_case, verb_noun
def filter_impossible_jobs():
def is_language_compatible():
def compute_level_distance():

# Constants: SCREAMING_SNAKE_CASE
MAX_LEVEL_DISTANCE = 2
DEFAULT_LANGUAGE = "english"

# Private functions: _prefix
def _normalize_language(lang: str) -> str:
```

---

## Type Safety

### Always Use Type Hints
```python
# ❌ BAD: No types
def filter_jobs(jobs, user):
    pass

# ✅ GOOD: Full type hints
def filter_jobs(
    jobs: List[Job],
    user: UserProfile,
    config: FilterConfig | None = None
) -> FilterResult:
    pass
```

### Use Pydantic Models for Data
```python
# ❌ BAD: Dict everywhere
def process(job: dict) -> dict:
    return {"status": "filtered", "reason": job.get("language")}

# ✅ GOOD: Typed models
class FilteredJob(BaseModel):
    job: Job
    status: FilterStatus
    reason: str | None = None

def process(job: Job) -> FilteredJob:
    return FilteredJob(job=job, status=FilterStatus.FILTERED, reason="Language mismatch")
```

### Use Enums for Fixed Values
```python
# ❌ BAD: Magic strings
if tier == "A":
    pass

# ✅ GOOD: Enum
class TierLevel(str, Enum):
    A = "A"
    B = "B"
    C = "C"

if tier == TierLevel.A:
    pass
```

---

## Error Handling

### Define Domain Exceptions
```python
# In services/filtering/exceptions.py
class FilteringError(Exception):
    """Base exception for filtering domain."""
    pass

class InvalidProfileError(FilteringError):
    """User profile is invalid or incomplete."""
    pass

class FilterConfigError(FilteringError):
    """Filter configuration is invalid."""
    pass
```

### Handle Errors at Boundaries
```python
# ❌ BAD: Catch-all hiding errors
try:
    result = filter_jobs(jobs, user)
except Exception:
    return []  # Silent failure

# ✅ GOOD: Specific handling, proper logging
try:
    result = filter_jobs(jobs, user)
except InvalidProfileError as e:
    logger.warning(f"Invalid profile for user {user.id}: {e}")
    return FilterResult(jobs=jobs, skipped=True, reason="Invalid profile")
except FilteringError as e:
    logger.error(f"Filtering failed: {e}")
    raise  # Let caller handle
```

### Never Swallow Exceptions Silently
```python
# ❌ BAD: Silent swallow
try:
    do_something()
except Exception:
    pass

# ✅ GOOD: At minimum, log it
try:
    do_something()
except Exception as e:
    logger.exception(f"Unexpected error in do_something: {e}")
    # Then either raise, return error result, or handle gracefully
```

---

## Testing

### Test Structure
```
backend/tests/
├── unit/
│   └── services/
│       └── filtering/
│           ├── test_language_filter.py
│           ├── test_level_filter.py
│           └── test_location_filter.py
├── integration/
│   └── test_fact_filter_service.py
└── validation/
    └── test_filtering_invariants.py  # Contract tests
```

### Test Naming
```python
# Pattern: test_<what>_<scenario>_<expected>
def test_language_filter_explicit_mismatch_removes_job():
    pass

def test_language_filter_missing_language_flags_job():
    pass

def test_level_filter_within_threshold_keeps_job():
    pass
```

### Test Coverage Requirements
- **Unit tests:** Every public function
- **Integration tests:** Service-level flows
- **Invariant tests:** Business rules that must never break

### Use Fixtures and Factories
```python
# ❌ BAD: Inline test data
def test_filter():
    job = {"title": "Engineer", "language": "Dutch", ...}  # Verbose

# ✅ GOOD: Factories
@pytest.fixture
def dutch_job():
    return JobFactory.create(language="Dutch")

@pytest.fixture
def english_user():
    return UserProfileFactory.create(language="English")

def test_filter(dutch_job, english_user):
    result = filter_job(dutch_job, english_user)
    assert result.status == FilterStatus.REMOVED
```

---

## Logging

### Use Structured Logging
```python
# ❌ BAD: String concatenation
logger.info(f"Filtered {count} jobs for user {user_id}")

# ✅ GOOD: Structured with context
logger.info(
    "Jobs filtered",
    extra={
        "user_id": user_id,
        "total_jobs": len(jobs),
        "filtered_count": count,
        "filter_type": "language"
    }
)
```

### Log Levels
```python
# DEBUG: Detailed diagnostic info (dev only)
logger.debug(f"Checking job {job.id} language: {job.language}")

# INFO: Normal operations, milestones
logger.info(f"Filtered {count}/{total} jobs for user {user_id}")

# WARNING: Something unexpected but handled
logger.warning(f"User {user_id} has no language preference, using default")

# ERROR: Something failed, needs attention
logger.error(f"Filter service failed for user {user_id}: {error}")
```

### Add Correlation IDs
```python
# For tracing requests across services
logger.info(
    "Filter started",
    extra={"correlation_id": request_id, "user_id": user_id}
)
```

---

## Configuration

### Use Constants File
```python
# services/filtering/constants.py

# Level filtering
MAX_LEVEL_DISTANCE = 2  # Allow ±2 levels
LEVEL_ORDER = ["intern", "junior", "mid", "senior", "staff", "principal", "director", "vp"]

# Language filtering
DEFAULT_LANGUAGE = "english"
LANGUAGE_ALIASES = {
    "en": "english",
    "eng": "english",
    "nl": "dutch",
    # ...
}

# Feature flags
ENABLE_SALARY_FLAGS = False  # Not yet implemented
```

### Environment-Based Config
```python
# For things that change per environment
from config.settings import settings

class FilterConfig(BaseModel):
    max_level_distance: int = settings.FILTER_MAX_LEVEL_DISTANCE
    enable_location_filter: bool = settings.FILTER_ENABLE_LOCATION
```

---

## Dependency Injection

### Inject Dependencies, Don't Import Globals
```python
# ❌ BAD: Hidden dependency
from core.ontology_cache import ontology_cache

def is_role_match(job_title, user_role):
    synonyms = ontology_cache.get_role_synonyms(user_role)  # Hidden
    return job_title in synonyms

# ✅ GOOD: Explicit dependency
def is_role_match(
    job_title: str,
    user_role: str,
    role_synonyms: Dict[str, List[str]]  # Injected
) -> bool:
    synonyms = role_synonyms.get(user_role, [])
    return job_title in synonyms
```

### Use Service Classes for Complex Dependencies
```python
class FactFilterService:
    def __init__(
        self,
        language_filter: LanguageFilter,
        level_filter: LevelFilter,
        location_filter: LocationFilter,
        config: FilterConfig,
    ):
        self._language_filter = language_filter
        self._level_filter = level_filter
        self._location_filter = location_filter
        self._config = config

    def filter_jobs(self, jobs: List[Job], user: UserProfile) -> FilterResult:
        # Use injected dependencies
        pass
```

---

## Documentation

### Docstrings for Public Functions
```python
def filter_impossible_jobs(
    jobs: List[Job],
    user: UserProfile,
    config: FilterConfig | None = None
) -> FilterResult:
    """
    Remove jobs that are impossible for the user based on hard facts.

    Hard facts are things that make a job truly impossible:
    - Language: Job requires language user doesn't speak
    - Level: Job is far above/below user's level
    - Location: Onsite job in wrong country

    Jobs with missing data are flagged, not filtered.

    Args:
        jobs: List of jobs to filter
        user: User profile with language, level, location
        config: Optional filter configuration overrides

    Returns:
        FilterResult containing:
        - possible_jobs: Jobs that passed all filters
        - removed_jobs: Jobs that were filtered out with reasons
        - flagged_jobs: Jobs kept but flagged for uncertainty

    Example:
        >>> result = filter_impossible_jobs(jobs, user)
        >>> print(f"Kept {len(result.possible_jobs)}/{len(jobs)} jobs")
    """
    pass
```

### No Comments That Explain WHAT (Code Should Be Self-Documenting)
```python
# ❌ BAD: Comment explains what code does
# Check if language matches
if job.language == user.language:
    pass

# ✅ GOOD: Code is self-documenting, comment explains WHY
# Language match is case-insensitive because job data is inconsistent
if job.language.lower() == user.language.lower():
    pass
```

---

## Code Review Checklist

Before merging any code, verify:

### Correctness
- [ ] Does it solve the stated problem?
- [ ] Are edge cases handled?
- [ ] Are errors handled appropriately?

### Maintainability
- [ ] Is each function < 50 lines?
- [ ] Is each file < 300 lines?
- [ ] Are names descriptive and consistent?
- [ ] Is there unnecessary complexity?

### Type Safety
- [ ] Are all functions typed?
- [ ] Are Pydantic models used for data?
- [ ] Are enums used for fixed values?

### Testing
- [ ] Are there unit tests for new functions?
- [ ] Do tests cover edge cases?
- [ ] Are invariants tested?

### Logging & Observability
- [ ] Are important operations logged?
- [ ] Are errors logged with context?
- [ ] Can issues be debugged from logs alone?

### Security
- [ ] Is user input validated?
- [ ] Are there SQL injection risks?
- [ ] Is sensitive data logged?

---

## Anti-Patterns to Avoid

### God Objects
```python
# ❌ BAD: One class does everything
class JobProcessor:
    def filter(self): ...
    def classify(self): ...
    def tier(self): ...
    def enrich(self): ...
    def respond(self): ...
```

### Shotgun Surgery
```python
# ❌ BAD: One change requires touching many files
# Adding a new filter type requires changes in:
# - filter_service.py
# - models.py
# - constants.py
# - tests/
# - routes/
# - etc.

# ✅ GOOD: Changes are localized
# Adding a new filter type only requires:
# - New filter file (e.g., visa_filter.py)
# - Register in factory
```

### Primitive Obsession
```python
# ❌ BAD: Passing primitives everywhere
def filter(jobs: List[dict], lang: str, level: str, loc: str) -> List[dict]:
    pass

# ✅ GOOD: Use domain objects
def filter(jobs: List[Job], user: UserProfile) -> FilterResult:
    pass
```

### Deep Nesting
```python
# ❌ BAD: Deep nesting
for job in jobs:
    if job.language:
        if user.language:
            if job.language.lower() != user.language.lower():
                if not is_bilingual(job):
                    excluded.append(job)

# ✅ GOOD: Early returns, flat structure
for job in jobs:
    if should_exclude_by_language(job, user):
        excluded.append(job)
        continue
    # ... rest of processing
```

---

## Summary

1. **Single Responsibility** - One function, one job
2. **Pure Functions** - Same input = same output
3. **Explicit Dependencies** - Inject, don't import globals
4. **Type Everything** - Pydantic models, type hints, enums
5. **Fail Fast** - No silent failures
6. **Test Thoroughly** - Unit, integration, invariants
7. **Log Structurally** - Context, levels, correlation
8. **Document WHY** - Not what (code should be self-documenting)

**When in doubt:** Can someone understand this code in 6 months without asking the author?

---

## Testing Guardrails (LLM-Safe Tests)

### 1. Invariant Tests Are Mandatory

Every major module must have at least one invariant test that verifies the contract.

```python
# tests/invariants/test_filtering_invariants.py

def test_filtering_never_removes_jobs_with_unknown_language():
    """Jobs with unknown language must be flagged, not removed."""
    job = Job(id="1", title="Engineer", language=None)
    user = UserProfile(language="english")

    result = remove_impossible_jobs([job], user)

    assert job in result.kept_jobs  # NOT filtered
    assert FilterFlag.LANGUAGE_UNKNOWN in result.flags[job.id]


def test_discovery_does_not_modify_jobs():
    """Discovery suggests paths, never modifies job data."""
    jobs_before = [Job(id="1", title="Engineer")]
    jobs_copy = jobs_before.copy()

    discovery = suggest_discovery_paths(profile)

    assert jobs_before == jobs_copy  # Jobs unchanged


def test_classification_is_categorical():
    """A job is exactly ONE of: ROLE, SKILLS, NONE."""
    job = Job(id="1", title="QA Engineer")

    result = classify_job(job, profile)

    assert result in {MatchClass.ROLE, MatchClass.SKILLS, MatchClass.NONE}
    # Never a score, never "kind of"
```

**Why:** LLMs love "helpfully" changing behavior. Invariant tests catch this.

### 2. Golden Path Tests Required

Every new service needs one realistic, end-to-end example with asserted outputs.

```python
# tests/golden_paths/test_fact_filtering_golden.py

def test_fact_filtering_golden_path():
    """
    Golden path: Real-world scenario with expected outputs.

    User: English speaker, Mid-level, in Amsterdam
    Jobs: Mix of compatible and incompatible
    """
    user = UserProfile(
        language="english",
        level="mid",
        location="amsterdam"
    )

    jobs = [
        Job(id="1", title="Engineer", language="english", level="mid"),      # KEEP
        Job(id="2", title="Engineer", language="dutch", level="mid"),        # REMOVE
        Job(id="3", title="Engineer", language=None, level="mid"),           # FLAG
        Job(id="4", title="VP Engineering", language="english", level="vp"), # REMOVE (level)
    ]

    result = remove_impossible_jobs(jobs, user)

    assert len(result.kept_jobs) == 2  # Jobs 1 and 3
    assert len(result.removed_jobs) == 2  # Jobs 2 and 4
    assert result.removed_jobs[0].reason == "language_mismatch"
    assert result.removed_jobs[1].reason == "level_mismatch"
    assert FilterFlag.LANGUAGE_UNKNOWN in result.flags["3"]
```

**Rule:** No "just unit tests" allowed. Must have at least one golden path.

---

## Logging Guardrails

### Structured, Not Narrative Logs

```python
# ✅ ALLOWED - Structured logs
logger.info(
    "FACT_FILTER_COMPLETE",
    extra={
        "user_id": user.id,
        "total_jobs": len(jobs),
        "kept": len(result.kept_jobs),
        "removed": len(result.removed_jobs),
        "flagged": len(result.flagged_jobs),
    }
)

# ❌ FORBIDDEN - Narrative logs
logger.info(f"Filtered jobs for user {user.id}. Kept {kept} out of {total} jobs because some had wrong language...")
```

**Reason:** Narrative logs become garbage at scale. Structured logs are queryable.

### Log at Service Boundary, Not Inside Pure Functions

```python
# ✅ ALLOWED - Log at service level
class FactFilterService:
    def filter(self, jobs: List[Job], user: UserProfile) -> FilterResult:
        result = remove_impossible_jobs(jobs, user)  # Pure function
        self._logger.info("FACT_FILTER_COMPLETE", extra={...})
        return result

# ❌ FORBIDDEN - Log inside pure function
def remove_impossible_jobs(jobs, user):
    for job in jobs:
        logger.debug(f"Checking job {job.id}")  # NO! Impure
```

---

## Code Review Kill Switches (Instant Reject)

Reject any PR that:

| Violation | Why It's Wrong |
|-----------|----------------|
| Introduces `score_*` or `rank_*` functions | Implies preference-based filtering |
| Mixes filtering + ranking in same function | Violates separation of concerns |
| Uses preferences to filter jobs | Only facts can filter |
| Uses "smart heuristics" without ontology backing | Hidden assumptions |
| Adds magic numbers without named constants | Unexplainable behavior |
| Has `Dict[str, Any]` in domain logic | Type safety violation |
| Missing invariant test for new behavior | Contract unprotected |
| Silently handles `None` as false/default | Over-inference |
| Function name contains "and" | Multiple responsibilities |
| File imports > 3 domain concepts | God module smell |

---

## Claude Interaction Guardrails (CRITICAL)

### 1. Claude Must Never Design Architecture Implicitly

**Rule:** Claude can IMPLEMENT within a given architecture, not invent one.

**Prompt Pattern (Required):**
```
"Implement ONLY Step 4 (fact filtering).
Do not add scoring, ranking, or discovery.
Assume classification already exists.
Follow the structure in docs/CODING_STANDARDS.md."
```

If Claude proposes:
- New abstractions → Reject
- New scoring → Reject
- New data models not in plan → Reject

### 2. One Change per Prompt

**Rule:** Each prompt must target exactly ONE responsibility.

```
# ✅ GOOD - Single responsibility
"Implement remove_impossible_jobs() in filtering/fact_filter.py"
"Add invariant test for language filtering"
"Create FilterResult model in filtering/models.py"

# ❌ BAD - Multiple responsibilities
"Improve job matching logic"
"Refactor the pipeline"
"Make filtering smarter"
```

### 3. Explicit Scope in Every Prompt

Always include:
1. Which file to modify
2. Which function to implement
3. What it should NOT do

```
"In backend/services/filtering/language_filter.py:
- Implement is_language_compatible(job_language, user_language, language_mappings)
- Return True if compatible, False if not
- Do NOT handle unknown languages (that's a separate function)
- Do NOT log anything (pure function)"
```

---

## Summary Checklist

Before any implementation:

- [ ] Is there ONE responsibility per file?
- [ ] Are all functions pure (no hidden state)?
- [ ] Is IO only at the edges?
- [ ] Do names encode truth level (remove_, classify_, suggest_)?
- [ ] Are all inputs typed (no raw dicts)?
- [ ] Is unknown data handled explicitly (not assumed)?
- [ ] Is there an invariant test?
- [ ] Is there a golden path test?
- [ ] Are logs structured (not narrative)?
- [ ] Does the PR pass all kill switch checks?

**The goal:** Code that is obviously correct, not cleverly correct.

---

## Part II: Frontend Standards (React/Next.js)

---

## Component Architecture

### Server vs Client Components

**Default to Server Components.** Only use Client Components when you need:
- Event handlers (onClick, onChange, etc.)
- useState, useEffect, useReducer
- Browser-only APIs (localStorage, window)
- Custom hooks that use state

```tsx
// ✅ GOOD - Server Component (default)
// app/companies/page.tsx
async function CompaniesPage() {
  const companies = await fetchCompanies(); // Server-side fetch
  return <CompanyList companies={companies} />;
}

// ✅ GOOD - Client Component (explicit)
// components/CompanyCard.tsx
"use client";
import { useState } from "react";

export function CompanyCard({ company }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div onClick={() => setExpanded(!expanded)}>
      {/* ... */}
    </div>
  );
}

// ❌ BAD - Client Component without need
"use client"; // Why? No hooks, no handlers
export function StaticHeader() {
  return <h1>Career Advisor</h1>;
}
```

### Component Organization

```
frontend/components/
├── ui/                    # Primitive UI components (Button, Input, Modal)
│   ├── Button.tsx
│   ├── Input.tsx
│   └── Modal.tsx
├── layout/                # Layout components
│   ├── MainLayout.tsx
│   ├── Sidebar.tsx
│   └── Header.tsx
├── chat/                  # Feature: Chat
│   ├── ChatInterface.tsx
│   ├── ChatInput.tsx
│   ├── MessageBubble.tsx
│   └── index.ts
├── companies/             # Feature: Companies
│   ├── CompanyCard.tsx
│   ├── CompanyPanel.tsx
│   └── index.ts
└── profile/               # Feature: Profile
    ├── ProfileModal.tsx
    └── index.ts
```

### Component Naming

```tsx
// Files: PascalCase matching component name
ChatInput.tsx
CompanyCard.tsx

// Components: PascalCase
export function ChatInput() { ... }
export function CompanyCard() { ... }

// Hooks: camelCase with "use" prefix
export function useChatSession() { ... }
export function useCompanySearch() { ... }

// Types: PascalCase with descriptive suffix
interface ChatInputProps { ... }
interface CompanyCardData { ... }
type MessageType = "user" | "assistant";
```

---

## TypeScript Patterns

### Props Definition

```tsx
// ✅ GOOD - Interface with explicit props
interface CompanyCardProps {
  company: Company;
  onSelect?: (company: Company) => void;
  isSelected?: boolean;
  className?: string;
}

export function CompanyCard({
  company,
  onSelect,
  isSelected = false,
  className
}: CompanyCardProps) {
  // ...
}

// ❌ BAD - Inline types, missing defaults
export function CompanyCard(props: {
  company: any;
  onSelect: Function;
}) {
  // ...
}
```

### Event Handlers

```tsx
// ✅ GOOD - Proper typing
const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
  e.preventDefault();
  onSubmit(value);
};

const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
  setValue(e.target.value);
};

// ❌ BAD - Any or missing types
const handleClick = (e: any) => { ... };
const handleChange = (e) => { ... };
```

### API Response Types

```tsx
// frontend/types/api.ts
export interface ChatResponse {
  response: string;
  companies?: Company[];
  thread_id: string;
  node_outputs?: Record<string, unknown>;
}

export interface Company {
  id: string;
  name: string;
  industry: string;
  location: string;
  website?: string;
  match_score?: number;
}

// Usage with fetch
async function sendMessage(message: string): Promise<ChatResponse> {
  const response = await fetch('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ message }),
  });

  if (!response.ok) {
    throw new ApiError(await response.json());
  }

  return response.json() as Promise<ChatResponse>;
}
```

---

## State Management

### State Hierarchy

```
┌─────────────────────────────────────────────────────────────────┐
│ App Global (React Context)                                       │
│ - Auth state, user profile                                       │
│ - Theme settings                                                 │
├─────────────────────────────────────────────────────────────────┤
│ Server State (React Query / SWR)                                 │
│ - API responses                                                  │
│ - Cached data with automatic revalidation                        │
├─────────────────────────────────────────────────────────────────┤
│ Feature State (Custom Hooks)                                     │
│ - Chat session state                                             │
│ - Company panel state                                            │
├─────────────────────────────────────────────────────────────────┤
│ Component State (useState)                                       │
│ - Form inputs                                                    │
│ - UI toggles (expanded, loading)                                 │
└─────────────────────────────────────────────────────────────────┘
```

### When to Use Each

```tsx
// ✅ Context - App-wide, rarely changes
const AuthContext = createContext<AuthState | null>(null);
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be within AuthProvider");
  return context;
}

// ✅ React Query - Server state with caching
function useCompanies(filters: CompanyFilters) {
  return useQuery({
    queryKey: ['companies', filters],
    queryFn: () => fetchCompanies(filters),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

// ✅ Local state - Ephemeral UI state
function SearchInput() {
  const [query, setQuery] = useState('');
  const [isFocused, setIsFocused] = useState(false);
  // ...
}

// ❌ BAD - Derived state stored
function CompanyList({ companies }) {
  // Don't store this - compute it!
  const [filteredCompanies, setFilteredCompanies] = useState(companies);

  // ✅ GOOD - Compute derived values
  const filteredCompanies = useMemo(
    () => companies.filter(c => c.match_score > 0.5),
    [companies]
  );
}
```

---

## Styling with Tailwind CSS

### Class Organization

```tsx
// ✅ GOOD - Logical grouping
<div className={cn(
  // Layout
  "flex flex-col gap-4",
  // Sizing
  "w-full max-w-md",
  // Spacing
  "p-4 m-2",
  // Visual
  "bg-white rounded-lg shadow-md",
  // Interactive
  "hover:shadow-lg transition-shadow",
  // Conditional
  isActive && "ring-2 ring-blue-500"
)}>

// ❌ BAD - Random order, hard to scan
<div className="hover:shadow-lg flex p-4 bg-white w-full shadow-md m-2 gap-4 flex-col rounded-lg max-w-md">
```

### Responsive Design

```tsx
// Mobile-first approach
<div className={cn(
  // Mobile (default)
  "flex flex-col p-2",
  // Tablet
  "md:flex-row md:p-4",
  // Desktop
  "lg:p-6 lg:gap-8"
)}>
```

### Component Variants

```tsx
// Use cva for variant patterns
import { cva, type VariantProps } from "class-variance-authority";

const buttonVariants = cva(
  "inline-flex items-center justify-center rounded-md font-medium transition-colors",
  {
    variants: {
      variant: {
        primary: "bg-blue-600 text-white hover:bg-blue-700",
        secondary: "bg-gray-100 text-gray-900 hover:bg-gray-200",
        ghost: "hover:bg-gray-100",
      },
      size: {
        sm: "h-8 px-3 text-sm",
        md: "h-10 px-4",
        lg: "h-12 px-6 text-lg",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  }
);

interface ButtonProps extends VariantProps<typeof buttonVariants> {
  children: React.ReactNode;
}

export function Button({ variant, size, children }: ButtonProps) {
  return <button className={buttonVariants({ variant, size })}>{children}</button>;
}
```

---

## Error Handling

### Error Boundaries

```tsx
// components/ErrorBoundary.tsx
"use client";

import { Component, ReactNode } from "react";

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error?: Error;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error("Error caught by boundary:", error, errorInfo);
    // Log to error tracking service
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback ?? <ErrorFallback error={this.state.error} />;
    }
    return this.props.children;
  }
}
```

### API Error Handling

```tsx
// hooks/useApiError.ts
export function useApiError() {
  const [error, setError] = useState<ApiError | null>(null);

  const handleError = useCallback((err: unknown) => {
    if (err instanceof ApiError) {
      setError(err);
      // Show toast for user-facing errors
      if (err.code.startsWith("VALIDATION_")) {
        toast.error(err.message);
      }
    } else {
      console.error("Unexpected error:", err);
      setError(new ApiError("INTERNAL_ERROR", "Something went wrong"));
    }
  }, []);

  const clearError = useCallback(() => setError(null), []);

  return { error, handleError, clearError };
}
```

---

## Part III: Full-Stack Patterns

---

## API Communication

### Request/Response Shapes

```typescript
// Shared types (keep in sync with backend Pydantic models)

// Request
interface ChatRequest {
  message: string;
  thread_id?: string;
  user_id?: string;
}

// Response - Success
interface ChatResponse {
  response: string;
  companies?: Company[];
  thread_id: string;
  metadata?: {
    processing_time_ms: number;
    nodes_executed: string[];
  };
}

// Response - Error (consistent across all endpoints)
interface ApiErrorResponse {
  error: true;
  code: string;
  message: string;
  details?: Record<string, unknown>;
}
```

### API Client Pattern

```typescript
// lib/api.ts
class ApiClient {
  private baseUrl: string;
  private getToken: () => Promise<string | null>;

  constructor(baseUrl: string, getToken: () => Promise<string | null>) {
    this.baseUrl = baseUrl;
    this.getToken = getToken;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const token = await this.getToken();

    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(token && { Authorization: `Bearer ${token}` }),
        ...options.headers,
      },
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new ApiError(errorData.code, errorData.message, errorData.details);
    }

    return response.json();
  }

  chat = {
    send: (message: string, threadId?: string) =>
      this.request<ChatResponse>("/chat", {
        method: "POST",
        body: JSON.stringify({ message, thread_id: threadId }),
      }),

    initialize: () =>
      this.request<InitializeResponse>("/chat/initialize", {
        method: "POST",
      }),
  };

  user = {
    getProfile: () => this.request<UserProfile>("/user/profile"),
    updateProfile: (data: Partial<UserProfile>) =>
      this.request<UserProfile>("/user/profile", {
        method: "PUT",
        body: JSON.stringify(data),
      }),
  };
}
```

---

## Type Generation & Sharing

### Backend → Frontend Type Flow

```
Backend Pydantic Model → OpenAPI Schema → TypeScript Types
```

**Option 1: Manual Sync (Current)**
- Define types in `frontend/types/api.ts`
- Keep in sync with `backend/models/*.py`
- Verify in integration tests

**Option 2: Automated Generation (Recommended for scale)**
```bash
# Generate OpenAPI schema from FastAPI
python -c "from main import app; import json; print(json.dumps(app.openapi()))" > openapi.json

# Generate TypeScript types
npx openapi-typescript openapi.json -o frontend/types/generated.ts
```

### Runtime Validation

```typescript
// Use zod for runtime validation
import { z } from "zod";

const CompanySchema = z.object({
  id: z.string(),
  name: z.string(),
  industry: z.string(),
  location: z.string(),
  website: z.string().url().optional(),
  match_score: z.number().min(0).max(1).optional(),
});

type Company = z.infer<typeof CompanySchema>;

// Validate API responses
function parseCompanies(data: unknown): Company[] {
  return z.array(CompanySchema).parse(data);
}
```

---

## Part IV: AI/LLM Standards

---

## Prompt Management

### Prompt Template Structure

```python
# backend/prompts/extraction/entity_extraction.py

ENTITY_EXTRACTION_PROMPT = """
You are an entity extraction system for a career advisor bot.

## Task
Extract structured information from the user's query about job/company searches.

## Input
User query: {user_input}

## Output Format
Return valid JSON with the following structure:
{{
  "intent": "search" | "refine" | "clarify" | "other",
  "entities": {{
    "industries": ["list of industries mentioned"],
    "locations": ["list of locations mentioned"],
    "skills": ["list of skills mentioned"],
    "company_names": ["specific company names if mentioned"]
  }},
  "confidence": 0.0 to 1.0
}}

## Rules
- Only extract explicitly mentioned entities
- Do not infer or assume entities
- If uncertain, set confidence lower
- Return empty arrays if no entities found
"""

# Version tracking
PROMPT_VERSION = "1.2.0"
PROMPT_UPDATED = "2025-01-15"
```

### Prompt Organization

```
backend/prompts/
├── __init__.py
├── base.py                    # Common prompt utilities
├── extraction/
│   ├── __init__.py
│   ├── entity_extraction.py
│   ├── intent_classification.py
│   └── reference_resolution.py
├── response/
│   ├── __init__.py
│   ├── company_response.py
│   ├── clarification.py
│   └── error_response.py
└── search/
    ├── __init__.py
    └── grounded_search.py
```

---

## LLM Call Patterns

### Standard LLM Call

```python
# ✅ GOOD - Proper LLM call pattern
from core.llm import llm, structured_llm
from prompts.extraction import ENTITY_EXTRACTION_PROMPT
from models.extraction import EntityExtractionResult

async def extract_entities(user_input: str) -> EntityExtractionResult:
    """Extract entities from user input using LLM."""

    # 1. Format prompt
    prompt = ENTITY_EXTRACTION_PROMPT.format(user_input=user_input)

    # 2. Call LLM with appropriate instance
    response = await structured_llm.ainvoke(prompt)

    # 3. Parse response
    try:
        raw_result = json.loads(response.content)
    except json.JSONDecodeError as e:
        logger.warning(f"LLM returned invalid JSON: {e}")
        return EntityExtractionResult.empty()

    # 4. Validate with Pydantic
    try:
        return EntityExtractionResult.model_validate(raw_result)
    except ValidationError as e:
        logger.warning(f"LLM response failed validation: {e}")
        return EntityExtractionResult.empty()
```

### Cost-Aware Patterns

```python
# Track token usage
from core.llm import llm

async def expensive_operation(input_text: str) -> str:
    # Check input size
    estimated_tokens = len(input_text) // 4  # Rough estimate
    if estimated_tokens > 10000:
        logger.warning(f"Large input: {estimated_tokens} estimated tokens")
        input_text = truncate_to_limit(input_text, 8000)

    response = await llm.ainvoke(input_text)

    # Log usage for monitoring
    if hasattr(response, 'usage_metadata'):
        logger.info(
            "LLM call completed",
            extra={
                "input_tokens": response.usage_metadata.input_tokens,
                "output_tokens": response.usage_metadata.output_tokens,
                "operation": "expensive_operation"
            }
        )

    return response.content
```

### Caching LLM Responses

```python
# Cache identical queries to reduce costs
from functools import lru_cache
from hashlib import sha256

# In-memory cache for development
_response_cache: Dict[str, str] = {}

async def cached_llm_call(prompt: str, cache_key: str | None = None) -> str:
    """LLM call with response caching."""

    # Generate cache key from prompt if not provided
    if cache_key is None:
        cache_key = sha256(prompt.encode()).hexdigest()[:16]

    # Check cache
    if cache_key in _response_cache:
        logger.debug(f"Cache hit for {cache_key}")
        return _response_cache[cache_key]

    # Call LLM
    response = await llm.ainvoke(prompt)

    # Cache response
    _response_cache[cache_key] = response.content

    return response.content
```

---

## Part V: Feature Development Lifecycle

---

## Pre-Implementation Phase

### 1. Context Gathering Checklist

Before writing any code:

```markdown
## Feature: [Feature Name]

### Documentation Read
- [ ] Root CLAUDE.md
- [ ] CHANGELOG.md (last 10 entries)
- [ ] Relevant module CLAUDE.md files:
  - [ ] backend/graph/CLAUDE.md (if workflow changes)
  - [ ] backend/services/CLAUDE.md (if service changes)
  - [ ] frontend/components/CLAUDE.md (if UI changes)

### Existing Code Analysis
- [ ] Similar features that already exist: [list]
- [ ] Files that will be modified: [list]
- [ ] Files that might be affected: [list]

### Dependencies
- [ ] External APIs needed: [list]
- [ ] New packages required: [list]
- [ ] Database changes needed: [yes/no]

### Acceptance Criteria
- [ ] Criterion 1: ...
- [ ] Criterion 2: ...
```

### 2. Design Questions

Answer before implementing:

1. **Scope**: What is IN scope? What is explicitly OUT of scope?
2. **Data Flow**: How does data enter, transform, and exit?
3. **Error Cases**: What can go wrong? How should each be handled?
4. **Testing**: How will this be tested? What are the key test cases?
5. **Rollback**: If this fails in production, how do we rollback?

---

## Implementation Phase

### Code Writing Checklist

```markdown
## While Implementing

### Structure
- [ ] One responsibility per function
- [ ] Function under 50 lines
- [ ] File under 300 lines
- [ ] Clear naming (verb_noun pattern)

### Quality
- [ ] Type hints on all functions
- [ ] Error handling for external calls
- [ ] Logging at decision points
- [ ] No magic numbers (use constants)

### Security
- [ ] User input validated
- [ ] No SQL injection risks
- [ ] Sensitive data not logged
- [ ] Auth checks where needed

### Performance
- [ ] No N+1 queries
- [ ] Appropriate caching
- [ ] Async where beneficial
```

---

## Post-Implementation Phase

### Testing Checklist

```markdown
## After Implementing

### Tests Written
- [ ] Unit tests for new functions
- [ ] Integration tests for new flows
- [ ] Edge case tests
- [ ] Error handling tests

### Regression Check
- [ ] Full test suite passes
- [ ] Manual smoke test
- [ ] No console errors
- [ ] No new warnings

### Documentation
- [ ] Code comments for non-obvious logic
- [ ] Updated CHANGELOG.md
- [ ] Updated relevant CLAUDE.md if patterns changed
- [ ] API docs updated if endpoints changed
```

### PR Readiness Checklist

```markdown
## PR Ready?

- [ ] Branch is up to date with main
- [ ] All tests pass
- [ ] No linting errors
- [ ] Self-reviewed the diff
- [ ] PR description explains the change
- [ ] Breaking changes documented
- [ ] Screenshots for UI changes
```

---

## Part VI: Debugging Standards

---

## Log Levels & Usage

### When to Use Each Level

| Level | When to Use | Example |
|-------|-------------|---------|
| **DEBUG** | Detailed diagnostic info, dev only | `logger.debug(f"Checking job {job.id}: {job.language}")` |
| **INFO** | Normal operations, milestones | `logger.info("Search completed", extra={"count": len(results)})` |
| **WARNING** | Unexpected but handled | `logger.warning(f"No language in profile, using default")` |
| **ERROR** | Operation failed, needs attention | `logger.error(f"Database connection failed: {e}")` |
| **CRITICAL** | System unusable | `logger.critical("LLM API key invalid, cannot start")` |

### Logging Best Practices

```python
# ✅ GOOD - Structured with context
logger.info(
    "Company search completed",
    extra={
        "user_id": user_id,
        "query_type": "industry_search",
        "results_count": len(companies),
        "duration_ms": elapsed_ms,
    }
)

# ❌ BAD - Unstructured, no context
logger.info(f"Found {len(companies)} companies")
```

---

## Debugging Decision Tree

```
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 1: REPRODUCE THE ISSUE                                          │
├─────────────────────────────────────────────────────────────────────┤
│ Can you reproduce it?                                                │
│   ├─ Locally? → Go to Step 2                                         │
│   ├─ Only in production? → Check logs, add more logging             │
│   └─ Intermittent? → Look for race conditions, timing issues        │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2: IDENTIFY THE LAYER                                           │
├─────────────────────────────────────────────────────────────────────┤
│ Where does the error manifest?                                       │
│   ├─ Frontend console → Check JS errors, component state            │
│   ├─ Network tab → Check request/response, status codes             │
│   ├─ Backend logs → Check exceptions, stack traces                  │
│   └─ Database → Check queries, constraints, data integrity          │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 3: ISOLATE THE COMPONENT                                        │
├─────────────────────────────────────────────────────────────────────┤
│ Backend Issues:                                                      │
│   ├─ Route layer → Request parsing, validation, auth                │
│   ├─ Service layer → Business logic, external calls                 │
│   ├─ LLM layer → Prompts, response parsing, validation              │
│   └─ Database layer → Queries, connections, transactions            │
│                                                                      │
│ Frontend Issues:                                                     │
│   ├─ Component → State, props, rendering                            │
│   ├─ API call → Request building, response handling                 │
│   ├─ State → Context, hooks, derived values                         │
│   └─ Styling → CSS, Tailwind classes, responsive                    │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 4: FORM AND TEST HYPOTHESIS                                     │
├─────────────────────────────────────────────────────────────────────┤
│ 1. Write down your hypothesis                                        │
│ 2. Design a minimal test to confirm/deny                            │
│ 3. Add temporary logging if needed                                  │
│ 4. Test the hypothesis                                              │
│    ├─ Confirmed? → Write regression test, then fix                  │
│    └─ Denied? → Return to Step 3 with new information              │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Common Issue Patterns

### Backend Issues

| Symptom | Likely Cause | Diagnostic |
|---------|--------------|------------|
| 500 Internal Server Error | Unhandled exception | Check backend logs for stack trace |
| 401 Unauthorized | Token expired/invalid | Check token in request headers |
| 422 Validation Error | Request body mismatch | Compare request to Pydantic model |
| Empty response body | Response not returned | Check route handler return statement |
| Slow response (>5s) | LLM or DB latency | Add timing logs, check query plans |
| Wrong search results | Context bleed | Check SearchContext state flow |

### Frontend Issues

| Symptom | Likely Cause | Diagnostic |
|---------|--------------|------------|
| Blank page | JS error during render | Check console for errors |
| Hydration mismatch | Server/client render diff | Check for browser-only code |
| Infinite re-render | useEffect deps wrong | Check dependency arrays |
| Stale data | Cache not invalidated | Check React Query invalidation |
| API error not shown | Error not caught | Check error boundary and handlers |

### LLM Issues

| Symptom | Likely Cause | Diagnostic |
|---------|--------------|------------|
| Malformed JSON response | Prompt ambiguity | Review prompt for clarity |
| Hallucinated entities | Over-confident extraction | Add validation layer |
| Inconsistent behavior | Temperature too high | Use structured_llm (lower temp) |
| Token limit exceeded | Input too large | Implement truncation |
| Context bleed | Multiple genai.configure() | Check for duplicate LLM setup |

---

## Part VII: Performance Standards

---

## Response Time Budgets

### API Endpoints

| Endpoint Type | Target P50 | Target P95 | Max Allowed |
|---------------|------------|------------|-------------|
| Health check | <10ms | <50ms | 100ms |
| Profile fetch | <100ms | <300ms | 500ms |
| Simple search | <1s | <2s | 3s |
| LLM-powered (chat) | <2s | <4s | 6s |
| Batch operations | <5s | <10s | 30s |

### Frontend

| Metric | Target | Max Allowed |
|--------|--------|-------------|
| First Contentful Paint | <1s | 2s |
| Largest Contentful Paint | <2s | 4s |
| Time to Interactive | <3s | 5s |
| Cumulative Layout Shift | <0.1 | 0.25 |

---

## Bundle Size Limits

### Frontend Bundle

| Bundle | Target | Max Allowed |
|--------|--------|-------------|
| Initial JS | <100KB | 200KB |
| Initial CSS | <20KB | 50KB |
| Total initial | <150KB | 300KB |
| Largest chunk | <50KB | 100KB |

### Optimization Techniques

```tsx
// Dynamic imports for large components
const HeavyComponent = dynamic(() => import('./HeavyComponent'), {
  loading: () => <Skeleton />,
  ssr: false, // If browser-only
});

// Tree shaking - import only what you need
import { Button, Input } from '@/components/ui'; // ✅
import * as UI from '@/components/ui'; // ❌
```

---

## Database Query Patterns

### Query Guidelines

```python
# ✅ GOOD - Specific columns, limit, index usage
SELECT id, name, industry, location
FROM companies
WHERE industry = 'Technology'
  AND location ILIKE '%Amsterdam%'
ORDER BY created_at DESC
LIMIT 20;

# ❌ BAD - Select *, no limit
SELECT * FROM companies WHERE TRUE;
```

### N+1 Query Prevention

```python
# ❌ BAD - N+1 queries
companies = db.query(Company).all()
for company in companies:
    employees = db.query(Employee).filter_by(company_id=company.id).all()

# ✅ GOOD - Eager loading
companies = db.query(Company).options(joinedload(Company.employees)).all()
```

### Query Performance Monitoring

```python
# Add timing to slow queries
import time

async def search_companies(filters: dict) -> List[Company]:
    start = time.perf_counter()

    results = await db.execute(query)

    elapsed_ms = (time.perf_counter() - start) * 1000
    if elapsed_ms > 100:  # Log slow queries
        logger.warning(
            "Slow query detected",
            extra={
                "query": "search_companies",
                "elapsed_ms": elapsed_ms,
                "filters": filters,
            }
        )

    return results
```

---

## Caching Strategies

### Cache Layers

| Layer | Tool | TTL | Use Case |
|-------|------|-----|----------|
| Browser | Cache-Control headers | 5min - 1hr | Static assets, API responses |
| CDN | Vercel/Cloudflare | 5min - 24hr | Static pages, images |
| Application | Redis/Memory | 1min - 1hr | Computed results, LLM responses |
| Database | Query cache | Automatic | Identical queries |

### Cache Key Patterns

```python
# Predictable, unique cache keys
def get_cache_key(
    operation: str,
    user_id: str | None,
    params: dict
) -> str:
    """Generate consistent cache key."""
    params_hash = hashlib.sha256(
        json.dumps(params, sort_keys=True).encode()
    ).hexdigest()[:12]

    if user_id:
        return f"{operation}:user:{user_id}:{params_hash}"
    return f"{operation}:{params_hash}"

# Usage
cache_key = get_cache_key(
    "company_search",
    user_id="user_123",
    params={"industry": "tech", "location": "amsterdam"}
)
# Result: "company_search:user:user_123:a1b2c3d4e5f6"
```

---

## Updated Summary Checklist

Before any implementation:

### Backend
- [ ] Is there ONE responsibility per file?
- [ ] Are all functions pure (no hidden state)?
- [ ] Is IO only at the edges?
- [ ] Do names encode truth level (remove_, classify_, suggest_)?
- [ ] Are all inputs typed (no raw dicts)?
- [ ] Is unknown data handled explicitly (not assumed)?

### Frontend
- [ ] Are Server/Client Components properly separated?
- [ ] Is state at the appropriate level?
- [ ] Are API types shared with backend?
- [ ] Is error handling comprehensive?
- [ ] Are components under 200 lines?

### AI/LLM
- [ ] Is LLM config from `core/llm.py` only?
- [ ] Are prompts in template files?
- [ ] Are LLM responses validated?
- [ ] Is token usage monitored?

### Testing
- [ ] Is there an invariant test?
- [ ] Is there a golden path test?
- [ ] Do tests cover error cases?
- [ ] Is the test suite passing?

### Performance
- [ ] Are response times within budget?
- [ ] Are there no N+1 queries?
- [ ] Is caching appropriate?
- [ ] Is bundle size reasonable?

### Documentation
- [ ] Is CHANGELOG.md updated?
- [ ] Are logs structured (not narrative)?
- [ ] Is non-obvious logic commented?

### Process
- [ ] Did you read relevant CLAUDE.md files?
- [ ] Does the PR pass all checks?
- [ ] Have you self-reviewed the diff?

**The goal:** Code that is obviously correct, not cleverly correct.
