# Field Coverage System Deep Audit

## 1. What It Does and Why It's Important

The Field Coverage System is a **data-aware filtering layer** that dynamically decides whether a field should be used as a hard filter (strict DB query) or a soft boost (scoring multiplier).

### Core Problem It Solves

| Scenario | Without field_coverage | With field_coverage |
|----------|------------------------|---------------------|
| User asks for "remote jobs" | Hard filter → 0 results (field 10% populated) | Soft boost → Shows all jobs, prioritizes remote |
| DB gets enriched to 60% | Still 0 results (code unchanged) | Auto-promotes to hard filter |

### Why It's Critical

1. **Prevents empty results** - Sparse fields don't exclude relevant companies
2. **Self-healing** - Automatically adapts as data gets enriched
3. **User intent preserved** - Explicit mentions get higher boost weights
4. **No code changes needed** - Coverage-based promotion is automatic

### Architecture Position

```
Extraction → Normalization → field_coverage.py → Search (hard/soft decision)
                                      ↓
                                 Scoring (boost weights)
```

---

## 2. Key Functions

### 2.1 `refresh_coverage_cache()` (lines 74-121)

**Purpose:** Query DB for field coverage percentages

```python
async def refresh_coverage_cache(client) -> Dict[str, float]:
    """
    Query DB for field coverage percentages.
    Call on app startup + hourly (or on first search if cache stale).
    """
    global _coverage_cache, _cache_timestamp

    # Get total company count
    total_result = client.table("companies").select("id", count="exact").execute()
    total_count = total_result.count if total_result.count else 1

    coverage = {}
    for field in DYNAMIC_FIELDS:
        # Count non-null values for this field
        populated_result = client.table("companies").select(
            "id", count="exact"
        ).not_.is_(field, "null").execute()

        populated_count = populated_result.count if populated_result.count else 0
        coverage[field] = (populated_count / total_count) * 100

    _coverage_cache = coverage
    _cache_timestamp = time.time()
    return coverage
```

**Key Behaviors:**
- Makes N+1 queries (1 total + N per dynamic field)
- Sets field to 0% on individual query failure (safe default)
- Preserves existing cache on total failure (doesn't clear)

### 2.2 `can_hard_filter()` (lines 138-169)

**Purpose:** Determine if field can be used as hard DB filter

```python
def can_hard_filter(field: str) -> bool:
    """
    Check if field can be used as hard filter.
    Returns True if field is safe to use as hard filter (eq/contains in query)
    """
    # Always-safe fields (high coverage, tested)
    if field in ALWAYS_HARD_FIELDS:
        return True

    # Dynamic fields require coverage check
    if field not in DYNAMIC_FIELDS:
        return False  # Unknown fields → never hard filter

    # If cache failed/empty, default to soft boost (safe)
    if not _coverage_cache:
        return False

    coverage = _coverage_cache.get(field, 0)
    return coverage >= COVERAGE_THRESHOLD  # 50%
```

**Decision Tree:**
```
field in ALWAYS_HARD_FIELDS? → True (location_key, company_type, etc.)
field not in DYNAMIC_FIELDS? → False (unknown = soft)
cache empty? → False (safe default)
coverage >= 50%? → True, else False
```

### 2.3 `get_boost_weight()` (lines 172-195)

**Purpose:** Get scoring boost weight based on coverage and explicitness

```python
def get_boost_weight(field: str, is_explicit: bool = False) -> float:
    """
    Get scoring boost weight for field based on coverage.
    Higher boost for explicitly mentioned but unfilterable fields.
    """
    coverage = _coverage_cache.get(field, 0)

    if coverage < 20:
        # Very sparse - strong boost to acknowledge user intent
        return SPARSE_EXPLICIT_BOOST if is_explicit else SPARSE_IMPLICIT_BOOST  # 0.25 / 0.15
    elif coverage < COVERAGE_THRESHOLD:
        # Medium coverage - moderate boost
        return MEDIUM_COVERAGE_BOOST  # 0.15
    else:
        # Filterable field - still give match bonus
        return FILTERABLE_BOOST  # 0.10
```

**Weight Matrix:**

| Coverage | Explicit | Implicit |
|----------|----------|----------|
| < 20% | 0.25 | 0.15 |
| 20-50% | 0.15 | 0.15 |
| >= 50% | 0.10 | 0.10 |

### 2.4 `ensure_cache_fresh()` (lines 124-135)

**Purpose:** Lazy refresh on stale cache

```python
async def ensure_cache_fresh(client) -> None:
    """
    Ensure coverage cache is fresh, refresh if stale.
    Call before search operations.
    """
    if time.time() - _cache_timestamp > CACHE_TTL:  # 1 hour
        try:
            await refresh_coverage_cache(client)
        except Exception as e:
            logger.warning(f"Cache refresh failed: {e}")
            # Fallback: treat all dynamic fields as soft boost (never crash)
```

---

## 3. Initialization and Cache Behavior

### Startup Sequence (`main.py:197-217`)

```python
# On app startup
print(f"🚀 Initializing field coverage cache...")
from core.field_coverage import refresh_coverage_cache, get_coverage_stats
from graph.nodes.search.utils import get_supabase_client

supabase_client, error = get_supabase_client()
if supabase_client:
    await refresh_coverage_cache(supabase_client)  # ← ASYNC CALL
    stats = get_coverage_stats()
    print(f"✅ Field coverage cache initialized")
else:
    print(f"⚠️ Supabase unavailable, field coverage cache not initialized")
    print(f"   Will use safe defaults (all dynamic fields → soft boost)")
```

### Cache State

```python
# Module-level globals
_coverage_cache: Dict[str, float] = {}  # {field: coverage%}
_cache_timestamp: float = 0              # Unix timestamp
CACHE_TTL = 3600                         # 1 hour
```

### Cache Lifecycle

```
┌─────────────┐    ┌──────────────┐    ┌─────────────────┐
│ App Startup │───►│ refresh_     │───►│ _coverage_cache │
│             │    │ coverage_    │    │ populated       │
│             │    │ cache()      │    │                 │
└─────────────┘    └──────────────┘    └─────────────────┘
                          ▲                     │
                          │                     │
                   ┌──────┴────────┐            │
                   │ If stale      │            │
                   │ (age > 1hr)   │            ▼
                   └───────────────┘    ┌─────────────────┐
                          ▲             │ Search calls    │
                          │             │ can_hard_filter │
                   ┌──────┴────────┐    │ get_boost_weight│
                   │ ensure_cache_ │◄───┤                 │
                   │ fresh()       │    └─────────────────┘
                   └───────────────┘
```

---

## 4. Inputs/Outputs and Integration Points

### Inputs

| Input | Source | Description |
|-------|--------|-------------|
| `client` | Supabase | DB client for coverage queries |
| `field` | Search/Scoring | Field name to check |
| `is_explicit` | extraction_metadata | From `explicit_fields` dict |

### Outputs

| Output | Consumer | Description |
|--------|----------|-------------|
| `can_hard_filter()` | `legacy.py:717-724, 979-992` | Hard filter decision |
| `get_boost_weight()` | `scoring.py` (not directly used currently) | Boost multiplier |
| `get_coverage_stats()` | `main.py` startup, debug endpoints | Debugging info |

### Integration Points

**1. Search - Key-Based Retrieval (`legacy.py:716-724`):**
```python
work_env_type = filters.get("work_env_type")
if work_env_type and can_hard_filter("work_env_type"):
    key_query = key_query.eq("work_env_type", work_env_type)  # HARD
```

**2. Search - Text Search (`legacy.py:977-992`):**
```python
if work_env_type:
    if can_hard_filter("work_env_type"):
        query = query.eq("work_env_type", work_env_type)  # HARD
    else:
        logger.info(f"work_env_type={work_env_type} → soft boost (sparse)")  # SOFT
```

**3. NOT INTEGRATED - Scoring:**
```python
# scoring.py does NOT currently call get_boost_weight()
# It uses hardcoded values instead of coverage-aware weights
# This is a gap in the integration
```

---

## 5. Vulnerabilities

### Critical

**V1: No Async Lock on Cache Refresh**
```python
async def refresh_coverage_cache(client) -> Dict[str, float]:
    global _coverage_cache, _cache_timestamp
    # ... queries ...
    _coverage_cache = coverage  # ← Not atomic
    _cache_timestamp = time.time()
```
**Risk:** Two concurrent requests both see stale cache → both refresh → race condition on `_coverage_cache` write. One may partially overwrite the other.

**V2: `get_boost_weight()` Not Actually Used in Scoring**
```python
# scoring.py:307-318 uses HARDCODED boosts:
bonuses["industry_key_bonus"] = 0.20  # Base
if is_explicit("target_industry"):
    bonuses["industry_explicit_boost"] = 0.10  # +50% for explicit

# But get_boost_weight() returns different values based on coverage!
```
**Risk:** The coverage-aware boost system is defined but not integrated. Sparse fields don't get higher boosts as designed.

**V3: Division by Zero Possible**
```python
# line 91
total_count = total_result.count if total_result.count else 1
```
**Mitigation exists** (fallback to 1), but if `total_result.count` is `0` (empty DB), all fields get `0/1 * 100 = 0%` coverage, which is correct but may be confusing.

### Medium

**V4: N+1 Query Pattern**
```python
for field in DYNAMIC_FIELDS:  # Currently 3 fields
    populated_result = client.table("companies").select(
        "id", count="exact"
    ).not_.is_(field, "null").execute()
```
**Risk:** 4 queries per refresh (1 total + 3 fields). If DYNAMIC_FIELDS grows to 10+, startup latency increases. Currently acceptable but not scalable.

**V5: Cache Failure Silently Uses Empty Dict**
```python
def can_hard_filter(field: str) -> bool:
    if not _coverage_cache:
        logger.debug(f"Coverage cache empty, {field} → soft boost")
        return False  # Safe, but no alert
```
**Risk:** If DB is down at startup, cache stays empty forever (no retry). All dynamic fields become soft boosts permanently until restart.

**V6: `ensure_cache_fresh()` Not Called Anywhere**
```python
async def ensure_cache_fresh(client) -> None:
    """Call before search operations."""
    if time.time() - _cache_timestamp > CACHE_TTL:
        await refresh_coverage_cache(client)
```
**Risk:** Function exists but is never called in search flow. Cache only refreshes on app restart, not after 1 hour as designed.

### Low

**V7: DYNAMIC_FIELDS Missing Some Fields**
```python
DYNAMIC_FIELDS: Set[str] = {
    "work_env_type",
    "visa_sponsorship",
    "tech_stack",
}
# Missing: funding_stage, company_size_range, benefits, etc.
```
**Risk:** New sparse fields added to DB won't get coverage checks until manually added to DYNAMIC_FIELDS.

**V8: No Monitoring/Alerting**
```python
# No metrics emitted for:
# - Cache refresh success/failure
# - Coverage changes over time
# - Fields crossing threshold
```
**Risk:** Can't detect when enrichment completes (field crosses 50%) or when coverage drops.

**V9: Hardcoded Threshold**
```python
COVERAGE_THRESHOLD = 50  # % populated to allow hard filter
```
**Risk:** 50% may not be optimal for all fields. A field at 49.9% is soft, at 50.1% is hard — cliff effect.

---

## 6. Suggested Improvements

### High Priority

**I1: Add Async Lock for Cache Refresh**
```python
import asyncio

_cache_lock = asyncio.Lock()

async def refresh_coverage_cache(client) -> Dict[str, float]:
    global _coverage_cache, _cache_timestamp

    async with _cache_lock:
        # Check if another coroutine already refreshed
        if time.time() - _cache_timestamp < 60:  # Recently refreshed
            return _coverage_cache

        # ... existing query logic ...
        _coverage_cache = coverage
        _cache_timestamp = time.time()

    return _coverage_cache
```

**I2: Integrate `get_boost_weight()` into Scoring**
```python
# scoring.py - replace hardcoded values:
from core.field_coverage import get_boost_weight

def _calculate_key_based_bonus(...):
    # For sparse fields, use coverage-aware weights
    if work_env_type:
        is_explicit = explicit_fields.get("work_env_type", False)
        boost = get_boost_weight("work_env_type", is_explicit)
        if company.get("work_env_type") == work_env_type:
            bonuses["work_env_bonus"] = boost
```

**I3: Call `ensure_cache_fresh()` in Search Flow**
```python
# legacy.py - at start of search_companies_supabase():
from core.field_coverage import ensure_cache_fresh

async def search_companies_supabase(state: ConversationState) -> ConversationState:
    client, _ = get_supabase_client()
    if client:
        await ensure_cache_fresh(client)  # ← ADD THIS
    # ... rest of search logic ...
```

**I4: Add Fallback Defaults for Cache Failure**
```python
# Define static fallbacks based on known data quality
FALLBACK_COVERAGES: Dict[str, float] = {
    "work_env_type": 15.0,      # Known sparse
    "visa_sponsorship": 10.0,   # Known sparse
    "tech_stack": 30.0,         # Partial coverage
}

def can_hard_filter(field: str) -> bool:
    if not _coverage_cache:
        # Use fallback instead of defaulting all to 0
        fallback = FALLBACK_COVERAGES.get(field, 0)
        logger.warning(f"Using fallback coverage for {field}: {fallback}%")
        return fallback >= COVERAGE_THRESHOLD
    # ... rest unchanged ...
```

### Medium Priority

**I5: Single Query for All Fields**
```python
async def refresh_coverage_cache(client) -> Dict[str, float]:
    """Optimized: single query with conditional counts."""

    # Use raw SQL for efficiency
    field_cases = ", ".join([
        f"COUNT(CASE WHEN {f} IS NOT NULL THEN 1 END) as {f}_count"
        for f in DYNAMIC_FIELDS
    ])

    result = client.rpc(
        "get_field_coverages",
        {"fields": list(DYNAMIC_FIELDS)}
    ).execute()

    # Or use Supabase's aggregate if available
    # This reduces N+1 to 1 query
```

**I6: Add Retry Logic for Startup**
```python
async def initialize_coverage_cache_with_retry(client, max_retries=3):
    """Retry cache initialization on failure."""
    for attempt in range(max_retries):
        try:
            await refresh_coverage_cache(client)
            return True
        except Exception as e:
            logger.warning(f"Coverage cache attempt {attempt+1} failed: {e}")
            await asyncio.sleep(2 ** attempt)  # Exponential backoff

    logger.error("Coverage cache initialization failed after retries")
    return False
```

**I7: Add Background Refresh Task**
```python
async def start_coverage_refresh_task():
    """Background task to refresh cache hourly."""
    while True:
        await asyncio.sleep(CACHE_TTL)
        try:
            client, _ = get_supabase_client()
            if client:
                await refresh_coverage_cache(client)
                logger.info("Background coverage cache refresh completed")
        except Exception as e:
            logger.error(f"Background refresh failed: {e}")

# In main.py startup:
asyncio.create_task(start_coverage_refresh_task())
```

### Low Priority

**I8: Add Monitoring Metrics**
```python
from core.metrics import emit_metric

async def refresh_coverage_cache(client) -> Dict[str, float]:
    start = time.time()
    try:
        # ... existing logic ...
        emit_metric("field_coverage.refresh.success", 1)
        emit_metric("field_coverage.refresh.duration_ms", (time.time() - start) * 1000)

        # Alert on threshold crossings
        for field, coverage in coverage.items():
            emit_metric(f"field_coverage.{field}.percent", coverage)
            if coverage >= COVERAGE_THRESHOLD and _coverage_cache.get(field, 0) < COVERAGE_THRESHOLD:
                logger.info(f"🎉 Field {field} crossed threshold! Now filterable.")

    except Exception as e:
        emit_metric("field_coverage.refresh.failure", 1)
        raise
```

**I9: Configurable Threshold Per Field**
```python
FIELD_THRESHOLDS: Dict[str, int] = {
    "work_env_type": 40,       # Lower threshold - important field
    "visa_sponsorship": 50,    # Standard
    "tech_stack": 60,          # Higher threshold - needs more data
}

def can_hard_filter(field: str) -> bool:
    threshold = FIELD_THRESHOLDS.get(field, COVERAGE_THRESHOLD)
    coverage = _coverage_cache.get(field, 0)
    return coverage >= threshold
```

---

## 7. Production Readiness Assessment

| Criterion | Status | Notes |
|-----------|--------|-------|
| **Core Logic** | Ready | `can_hard_filter()` works correctly |
| **Safe Defaults** | Ready | Empty cache → soft boost |
| **Startup Init** | Ready | Runs on app start |
| **Cache Refresh** | Needs Work | `ensure_cache_fresh()` not called (V6) |
| **Async Safety** | Needs Work | No lock on cache write (V1) |
| **Scoring Integration** | Not Working | `get_boost_weight()` unused (V2) |
| **Error Handling** | Mostly Ready | Preserves cache on failure |
| **Monitoring** | Missing | No metrics/alerts (V8) |
| **Scalability** | Acceptable | N+1 queries, but only 3 fields |
| **Documentation** | Good | Clear docstrings and comments |

### Verdict: **75% Production Ready**

**Safe for current use** but has significant gaps:

1. **Scoring integration is broken** - The advertised coverage-aware boost weights aren't being used
2. **Cache never refreshes** - Stays at startup values forever
3. **Race condition possible** - Multiple requests can corrupt cache

### Priority Fixes

| Priority | Issue | Fix Effort | Impact |
|----------|-------|------------|--------|
| **P0** | V2: Scoring not using `get_boost_weight()` | 30 min | Sparse fields get proper boosts |
| **P0** | V6: `ensure_cache_fresh()` never called | 5 min | Cache actually refreshes |
| **P1** | V1: Async lock for cache | 15 min | Prevents race conditions |
| **P1** | V5: Retry on startup failure | 20 min | More resilient initialization |
| **P2** | V4: Single query optimization | 1 hour | Better for 10+ fields |

---

## Summary

The Field Coverage System is **well-designed architecturally** but has **incomplete integration**:

**Strengths:**
- Clean separation of concerns
- Safe defaults (cache empty → soft boost)
- Self-documenting configuration
- Graceful degradation on failure
- Sparse field response templates

**Critical Gaps:**
- `get_boost_weight()` is defined but **never called** from scoring
- `ensure_cache_fresh()` is defined but **never called** from search
- No async lock means **race conditions possible**
- Cache **never refreshes** after startup

**The system will work** for typical usage but won't deliver its promised benefits (coverage-aware boost weights) until the integration is completed.

---

*Audit Date: 2024-12-30*
