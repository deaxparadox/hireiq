# Tiering Consolidation Plan

## Problem Statement

Two separate code paths exist for job matching/tiering:

| Path | Location | Used By |
|------|----------|---------|
| **Path A** | `job_matching_service.py` → `compute_tier_with_job_matching()` → `_score_jobs_by_context()` | core_search_service, search_engine, browse_service (line 656) |
| **Path B** | `company_tiering_service.py` → `CompanyTieringService.compute_company_tiers()` → `_get_matching_jobs()` | browse_service (line 920), companies_routes (saved companies) |

**Critical Issue:** `browse_service.py` uses BOTH paths, causing inconsistent behavior.

---

## Key Differences

| Aspect | Path A | Path B |
|--------|--------|--------|
| Matching Logic | Point-based scoring (≥2 pts = Tier A) | Relevance-reason based |
| Explicit Fields | ✅ Full support (hard MUST constraints) | ❌ No support |
| Output | Simple `List[Dict]` | Rich `TieredCompany` TypedDict |
| Contract Validation | Basic | Comprehensive (`_assert_tier_contract`) |
| Test Coverage | Some | 80+ test cases |

---

## Consolidation Approach

**Principle:** Do NOT rush to pick a canonical path. First achieve behavioral parity, test exhaustively, then migrate safely.

---

## Step 1: Remove Dual Tiering in browse_service

**Goal:** Make `/browse` use exactly ONE tiering path (same as core_search).

**Files to modify:**
- `backend/services/user/browse_service.py`

**Changes:**
- Line 656: Uses `compute_tier_with_job_matching()` (Path A) in `_apply_tiering_to_search_results()`
- Line 920: Uses `compute_company_tiers()` (Path B) in `_apply_tiering_to_matches()`
- **Action:** Consolidate both to use Path A for now (since it has explicit_fields support)

**Success criteria:**
- `/browse` endpoint uses single tiering path
- All existing tests pass
- No behavioral regression

**Completion Note (2026-01-14):**
- **Finding:** The main `browse_companies()` flow ALREADY used single tiering path (Path A via `execute_core_search()`)
- **Dead code removed:** 519 lines of unused methods including:
  - `_apply_unified_tiering()` - never called from main flow
  - `_apply_tiering()` - only called as fallback from dead `_apply_unified_tiering()`
  - `_normalize_search_term()`, `_retrieve_companies()`, `_matches_label()`, `_apply_match_scoring()`, `_calculate_match_score()`, `_transform_companies_from_core()` - all unused
  - `SCORE_WEIGHTS`, `MIN_SCORE_THRESHOLD`, `IDEAL_SCORE_THRESHOLD` - unused constants
- **Result:** browse_service.py reduced from 925 lines to 406 lines
- **Status:** ✅ COMPLETE - `/browse` now only uses `execute_core_search()` → Path A

---

## Step 2: Implement Parity in CompanyTieringService

**Goal:** Add Path A's features to Path B so they have identical semantics.

**Files to modify:**
- `backend/services/tiering/company_tiering_service.py`

**Features to add:**

### 2.1 Explicit Fields Support
```python
async def compute_company_tiers(
    self,
    companies: List[Dict[str, Any]],
    matching_context: MatchingContext,
    explicit_fields: Optional[Set[str]] = None,  # NEW
    max_companies: int = 10
) -> List[TieredCompany]:
```

### 2.2 Hard MUST Filtering
Add to `_get_matching_jobs()`:
```python
# HARD FILTER STAGE (before relevance scoring)
if explicit_fields:
    for job in jobs:
        # Location: MUST if explicit
        if "location" in explicit_fields and user_location:
            if not location_matches(job, user_location):
                exclude job

        # Visa: MUST if explicit
        if "visa_sponsorship" in explicit_fields and visa_required:
            if not job.get("visa_sponsorship"):
                exclude job

        # Career level: MUST if explicit
        if "career_level" in explicit_fields and career_level:
            if not level_compatible(job, career_level):
                exclude job

        # ... other MUST constraints
```

### 2.3 Point-Based Scoring
Add scoring to rank within Tier A:
- Role match: 2 points
- Career level: 1 point
- Skills overlap: 1-2 points
- Language match: 1-2 points
- Visa match: 1-2 points
- Work arrangement: 2 points

### 2.4 Industry-Focused Special Case
```python
# If industry-focused (no role criteria), all jobs at company are relevant
if target_industry and not has_role_criteria:
    for job in jobs:
        job["_match_score"] = 2
        job["_match_reasons"] = [f"role at {target_industry} company"]
    return jobs
```

**Success criteria:**
- Path B supports all Path A features
- `explicit_fields` parameter works identically
- MUST constraints are enforced

**Completion Note (2026-01-14):**
- **Added `explicit_fields` parameter** to `compute_company_tiers()` and `_get_matching_jobs()`
- **Implemented two-stage process** (same as Path A):
  1. HARD FILTER: Explicit fields treated as MUST constraints (location, visa, career_level, work_env, target_role)
  2. POINT SCORING: Score >= 2 threshold for matching (role=2pts, level=1pt, skills=1-2pts, etc.)
- **Added `_is_level_compatible()` function** for career level matching
- **Added industry-focused special case**: When target_industry set without role criteria, all jobs are relevant
- **Status:** ✅ COMPLETE - Path B now has full parity with Path A

---

## Step 3: Invariant Tests

**Goal:** Prove both engines produce identical results on same inputs.

**Files to create:**
- `backend/tests/invariants/test_tiering_parity.py`

**Test fixtures:**
```python
PARITY_TEST_FIXTURES = [
    {
        "name": "london_fintech_explicit_location",
        "companies": [...],  # Mix of Tier A/B/C companies
        "matching_context": {
            "origin": "chat",
            "query": "fintech companies in London",
            "location": "London",
            "target_industry": "fintech",
        },
        "explicit_fields": {"location", "target_industry"},
        "expected_tiers": {"company_a": "A", "company_b": "B", ...}
    },
    # More fixtures covering edge cases
]
```

**Test assertions:**
```python
async def test_tiering_parity(fixture):
    # Run Path A
    result_a = await compute_tier_with_job_matching(
        companies=fixture["companies"],
        query_context=build_query_context(fixture),
        client=supabase_client,
    )

    # Run Path B
    result_b = await compute_company_tiers(
        companies=fixture["companies"],
        matching_context=fixture["matching_context"],
        explicit_fields=fixture["explicit_fields"],
    )

    # Assert parity
    for company in fixture["companies"]:
        tier_a = get_tier(result_a, company["id"])
        tier_b = get_tier(result_b, company["id"])
        assert tier_a == tier_b, f"Tier mismatch for {company['name']}"

        # Assert matching jobs are same
        jobs_a = get_matching_jobs(result_a, company["id"])
        jobs_b = get_matching_jobs(result_b, company["id"])
        assert set(j["id"] for j in jobs_a) == set(j["id"] for j in jobs_b)
```

**Critical invariants to test:**
1. Same company → same tier
2. Same jobs included/excluded
3. explicit=MUST contract preserved (explicit location → only location-matching jobs)
4. Industry-focused queries handled identically
5. Tier ordering identical (A > B > C)

**Success criteria:**
- All parity tests pass
- 100% coverage of explicit_fields combinations
- Edge cases documented and tested

**Completion Note (2026-01-14):**
- Created `backend/tests/invariants/test_tiering_parity.py` with **32 tests**
- **Test coverage**:
  - Path A individual tests (7 fixtures)
  - Path B individual tests (7 fixtures)
  - Parity tests (7 fixtures + 4 specific invariant tests)
  - Scoring parity tests (2 tests)
  - Edge case tests (3 tests)
- **Critical invariants tested**:
  1. Hard filter parity (location, visa, career_level, work_env, target_role)
  2. explicit=MUST contract preserved
  3. Industry-focused queries handled identically
  4. Level compatibility logic identical (±1 level tolerance)
  5. Point-based scoring produces same results
- **Status:** ✅ COMPLETE - All 32 tests pass

---

## Step 4: Feature Flag Migration

**Goal:** Safely migrate callers with ability to rollback.

**Files to modify:**
- `backend/config/settings.py` - Add feature flag
- All callers of Path A

**Implementation:**
```python
# settings.py
class Settings:
    use_unified_tiering: bool = False  # Feature flag

# core_search_service.py
async def execute_core_search(...):
    if settings.use_unified_tiering:
        # Use Path B (CompanyTieringService)
        tiered = await compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            explicit_fields=explicit_fields,
        )
    else:
        # Use Path A (existing)
        tiered = await compute_tier_with_job_matching(...)
```

**Diff logging in staging:**
```python
# When flag is enabled, also run old path and log differences
if settings.use_unified_tiering and settings.tiering_diff_logging:
    old_result = await compute_tier_with_job_matching(...)
    new_result = await compute_company_tiers(...)

    diffs = compare_tiering_results(old_result, new_result)
    if diffs:
        logger.warning(f"Tiering diff detected: {diffs}")
```

**Success criteria:**
- Feature flag works in staging
- Diff logging captures any discrepancies
- No discrepancies found after 1 week of staging traffic

**Completion Note (2026-01-14) - GUARDRAIL-COMPLIANT IMPLEMENTATION:**

**Guardrails Enforced:**
- **G1: Single Authority** - Path A ALWAYS produces user-visible results, Path B only observes
- **G2: Flag Scope** - Flag checked only in `core_search_service.py`, NOT in workflow nodes
- **G3: Deterministic Comparison** - Compare `company_id`, `tier`, `matching_job_ids` (ignore ordering)
- **G4: Zero Mutation** - Shadow receives `copy.deepcopy()` of inputs
- **G5: Fail-Closed** - Shadow errors are telemetry only, never affect Path A

**Implementation:**
- **`settings.py`**: Single flag `enable_tiering_shadow: bool = False`
  - When True, run Path B as shadow alongside Path A
  - Path A results ALWAYS returned to users
- **`core_search_service.py`**:
  - Path A runs first (authoritative)
  - If `enable_tiering_shadow=True`, Path B runs on deep-copied inputs
  - `_compare_tiering_results()` logs material differences only
  - Try/catch around shadow (fail-closed)
- **`search_engine.py`**: No flag branching (G2 compliance)
  - Uses Path A directly, shadow mode only at service boundary

**Status:** ✅ CODE COMPLETE - Guardrail-compliant shadow mode implemented
**Next Step:** Deploy to staging with `ENABLE_TIERING_SHADOW=True` to verify parity

---

## Step 5: Canonicalize

**Goal:** Make CompanyTieringService the single canonical path.

**Only proceed when:**
- [x] Step 1 complete (no dual tiering in browse_service) ✅ 2026-01-14
- [x] Step 2 complete (Path B has parity with Path A) ✅ 2026-01-14
- [x] Step 3 complete (invariant tests all pass) ✅ 2026-01-14
- [x] Step 4 code complete (guardrail-compliant shadow mode) ✅ 2026-01-14
- [ ] Step 4 staging validation (≥1-2 days real traffic, zero diffs)

**Required Metrics Before Step 5:**
- Shadow enabled in staging
- ≥ 1-2 days of real traffic
- Zero diffs OR fully explained diffs
- No performance regression
- No increase in error rate

**Migration:**
1. Flip authority to Path B (remove shadow flag, make Path B authoritative)
2. Keep Path A behind a kill switch
3. Monitor for 1 week
3. If stable, remove feature flag and old code

**Files to deprecate/remove:**
- `job_matching_service.py`:
  - `compute_tier_with_job_matching()` - deprecate then remove
  - `_score_jobs_by_context()` - remove
  - Keep `compute_job_relevance_reason()` as utility
- `services/search/__init__.py` - remove deprecated exports

**Success criteria:**
- Single tiering path used everywhere
- Old code removed
- All tests pass
- No production incidents

---

## Timeline

| Step | Description | Estimated Effort |
|------|-------------|------------------|
| 1 | Remove dual tiering in browse_service | Small |
| 2 | Implement parity in CompanyTieringService | Medium |
| 3 | Invariant tests | Medium |
| 4 | Feature flag migration | Small |
| 5 | Canonicalize | Small |

---

## Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| Behavioral regression | Invariant tests (Step 3) |
| Production incidents | Feature flag (Step 4) |
| explicit=MUST contract broken | Specific invariant tests for explicit fields |
| Performance regression | Benchmark both paths before/after |

---

## Files Reference

**Path A (to be deprecated):**
- `backend/services/search/job_matching_service.py`
  - `compute_tier_with_job_matching()` (line 471)
  - `_score_jobs_by_context()` (line 706)

**Path B (to be canonical):**
- `backend/services/tiering/company_tiering_service.py`
  - `CompanyTieringService.compute_company_tiers()` (line 333)
  - `_get_matching_jobs()` (line 541)

**Shadow Mode Location (G2 Compliance):**
- `backend/services/search/core_search_service.py:318` ✅ Shadow mode implemented (Step 4)
  - Path A authoritative, Path B shadow only
  - Single location for flag check (service boundary)

**Other Callers (no flag - uses Path A directly):**
- ~~`backend/services/user/browse_service.py:656`~~ (REMOVED - Step 1 complete)
- `backend/graph/components/search/search_engine.py:1380` - Uses Path A directly (G2: no flag in workflow nodes)

---

## Created

- Date: 2026-01-14
- Context: Location filtering bug revealed dual tiering paths
- Decision: Methodical consolidation with invariant testing
