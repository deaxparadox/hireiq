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
