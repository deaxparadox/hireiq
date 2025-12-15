# Static Analysis & Complexity Report

**Generated**: 2025-12-15
**Scope**: `backend/graph/` and `backend/services/`

---

## 1. Top 10 Most Complex Functions

| Rank | Function | File | Complexity | Rating |
|------|----------|------|------------|--------|
| 1 | `_build_search_parameters` | `graph/nodes/search/legacy.py:1880` | 101 | F (Very High) |
| 2 | `_gather_search_context` | `graph/nodes/search/legacy.py:1595` | 97 | F (Very High) |
| 3 | `normalize_fields` | `graph/nodes/normalization/normalization.py:99` | 44 | F (Very High) |
| 4 | `classify_turn_structural` | `graph/nodes/turn_utils/turn_utils.py:750` | 44 | F (Very High) |
| 5 | `compute_search_field_diff` | `graph/nodes/turn_utils/turn_utils.py:364` | 33 | E (High) |
| 6 | `_build_company_exploration_prompt` | `graph/nodes/response/response.py:1055` | 27 | D (Moderate-High) |
| 7 | `detect_reference_patterns` | `graph/nodes/turn_utils/turn_utils.py:551` | 27 | D (Moderate-High) |
| 8 | `_check_and_add_panel_data` | `graph/nodes/response/response.py:251` | 25 | D (Moderate-High) |
| 9 | `_determine_response_strategy` | `graph/nodes/response/response.py:580` | 22 | D (Moderate-High) |
| 10 | `_analyze_context_fit` | `graph/nodes/action_inference/action_inference.py:354` | 22 | D (Moderate-High) |

### Complexity Legend
- **A** (1-5): Simple, easy to test
- **B** (6-10): Low complexity
- **C** (11-20): Moderate complexity
- **D** (21-30): High complexity - consider decomposition
- **E** (31-40): Very high complexity - needs decomposition
- **F** (41+): Unmaintainable - must decompose

---

## 2. "God Files" (>800 lines)

| File | Lines | Status | Recommendation |
|------|-------|--------|----------------|
| `graph/nodes/search/legacy.py` | 3154 | **CRITICAL** | (b) Needs decomposition - contains monster functions |
| `graph/nodes/turn_utils/turn_utils.py` | 1637 | **HIGH** | (a) Well-documented, but could split pattern detection |
| `graph/nodes/response/response.py` | 1432 | **HIGH** | (b) Prompt builders could be separate module |
| `graph/nodes/context_memory/context_memory.py` | 1376 | **MEDIUM** | (a) Needs better section documentation |
| `graph/nodes/extraction/extraction.py` | 1336 | **MEDIUM** | (a) Well-structured, acceptable size |
| `services/explainability_service.py` | 1110 | **MEDIUM** | (a) Single responsibility, acceptable |
| `graph/nodes/hybrid_routing/hybrid_routing.py` | 1079 | **MEDIUM** | (a) Acceptable with good documentation |

---

## 3. Dead Code Detection (High Confidence)

### Unused Imports (123 instances)
Most common:
- `typing.List`, `typing.Tuple`, `typing.Optional` - unused in multiple files
- `os` in `graph/memory.py`
- Various datetime imports not used

### Potentially Unused Functions
- `graph/nodes/search/legacy.py` - entire file may be deprecated by `search/__init__.py`
- `graph/nodes/extraction/extraction_predetect.py` - referenced but may have dead paths

### Recommendation
Run `ruff check --fix --select=F401` to auto-remove unused imports (safe operation).

---

## 4. Decomposition Recommendations

### CRITICAL: `legacy.py` Functions

**`_build_search_parameters` (complexity: 101)**
- **Problem**: 100+ cyclomatic paths, handles all search strategy building
- **Recommendation**: (b) Decompose into:
  - `_build_database_params()`
  - `_build_grounded_params()`
  - `_build_fuzzy_params()`
  - `_apply_location_expansion()`

**`_gather_search_context` (complexity: 97)**
- **Problem**: Massive function building context from 15+ sources
- **Recommendation**: (b) Decompose into:
  - `_gather_user_context()`
  - `_gather_search_history()`
  - `_gather_filter_context()`
  - `_merge_contexts()`

### HIGH: `turn_utils.py` Functions

**`classify_turn_structural` (complexity: 44)**
- **Problem**: Many conditional branches for turn type detection
- **Recommendation**: (a) Well-documented already, but could benefit from:
  - Extract `_classify_by_reference_patterns()`
  - Extract `_classify_by_search_signals()`

**`compute_search_field_diff` (complexity: 33)**
- **Problem**: Complex field comparison logic
- **Recommendation**: (a) Add more inline comments, acceptable complexity for its purpose

### MEDIUM: `response.py` Functions

**`_build_company_exploration_prompt` (complexity: 27)**
- **Recommendation**: (b) Extract `_build_professional_context()` and `_build_company_context()`

**`_check_and_add_panel_data` (complexity: 25)**
- **Recommendation**: (a) Better comments, logic is domain-specific

---

## 5. Summary

| Category | Count | Action |
|----------|-------|--------|
| Functions with complexity > 15 | 14 | Review for decomposition |
| Functions with complexity > 30 | 4 | Must decompose |
| God files (>800 lines) | 7 | Add documentation or split |
| Unused imports | 123 | Auto-fix with ruff |
| Style issues | ~42,000 | Low priority, auto-fixable |

### Priority Actions
1. **Do NOT refactor `legacy.py` yet** - it's functional but should be gradually replaced
2. **Add docstrings** to `turn_utils.py` complex functions
3. **Run `ruff check --fix --select=F401`** to clean unused imports
4. **Consider splitting** `response.py` prompt builders into `prompts/` module later

---

*Note: This analysis recommends small, local improvements. No large structural refactors proposed.*
