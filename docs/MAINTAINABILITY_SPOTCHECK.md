# Maintainability Spot-Check Report

**Generated:** 2025-12-15 13:16
**Backend Root:** `/Users/amritabhui/Desktop/career-advisor-bot/backend`

## Target Paths Analyzed

- `graph/nodes_v3` ✅
- `domains/conversation` ✅
- `domains/response` ✅
- `graph/nodes/search` ✅
- `services` ✅

## Tool Availability

- radon: ✅ installed
- ruff: ✅ installed

---

## 1. Top 10 Functions by Cyclomatic Complexity

| Rank | Module | Function | Complexity | Line |
|------|--------|----------|------------|------|
| 1 | `graph/nodes/search/legacy.py` | `_build_search_parameters` | 101 (🔴 Very High) | 1866 |
| 2 | `graph/nodes/search/legacy.py` | `_gather_search_context` | 97 (🔴 Very High) | 1581 |
| 3 | `domains/response/enrichment.py` | `_generate_llm_match_reasons` | 71 (🔴 Very High) | 305 |
| 4 | `services/explainability_service.py` | `_select_template_key` | 66 (🔴 Very High) | 147 |
| 5 | `domains/conversation/context_memory.py` | `_manage_search_context` | 61 (🔴 Very High) | 429 |
| 6 | `services/company_display_service.py` | `format_company_details` | 50 (🔴 Very High) | 304 |
| 7 | `graph/nodes/search/legacy.py` | `_llm_generate_companies` | 49 (🔴 Very High) | 882 |
| 8 | `graph/nodes/search/legacy.py` | `_execute_multi_strategy_search_simplified` | 48 (🔴 Very High) | 2249 |
| 9 | `services/portfolio_service.py` | `_create_profile_summary` | 48 (🔴 Very High) | 769 |
| 10 | `domains/conversation/context_memory.py` | `_merge_search_criteria_with_preservation` | 47 (🔴 Very High) | 745 |

**Summary:** 479 functions analyzed, 113 with complexity >= 10

---

## 2. Module Size Analysis

### Modules Over 800 Lines (Monster Files)

| Module | Lines | Recommendation |
|--------|-------|----------------|
| `graph/nodes/search/legacy.py` | 3141 | LEGACY MONSTER: No decomposition planned. Add high-level docstring at top explaining what it does. Leave as-is. |
| `domains/conversation/turn_classification.py` | 1729 | DECOMPOSITION CANDIDATE: Break into smaller domain concepts when you next touch it. For now, add high-level docstring and section comments. |
| `domains/response/response.py` | 1433 | DECOMPOSITION CANDIDATE: Break into smaller domain concepts when you next touch it. For now, add high-level docstring and section comments. |
| `domains/conversation/context_memory.py` | 1380 | DECOMPOSITION CANDIDATE: Break into smaller domain concepts when you next touch it. For now, add high-level docstring and section comments. |
| `services/explainability_service.py` | 1109 | LARGE MODULE: Consider adding section comments and improving documentation. |
| `domains/conversation/routing.py` | 1093 | DECOMPOSITION CANDIDATE: Break into smaller domain concepts when you next touch it. For now, add high-level docstring and section comments. |
| `domains/conversation/semantic_analysis.py` | 959 | LARGE MODULE: Consider adding section comments and improving documentation. |
| `services/portfolio_service.py` | 957 | LARGE MODULE: Consider adding section comments and improving documentation. |
| `services/career_intelligence_service.py` | 849 | LARGE MODULE: Consider adding section comments and improving documentation. |
| `services/grounded_job_service.py` | 811 | LARGE MODULE: Consider adding section comments and improving documentation. |

### Modules 500-800 Lines (Large)

| Module | Lines | Recommendation |
|--------|-------|----------------|
| `services/serper_service.py` | 789 | DOCSTRING CANDIDATE: Add high-level module docstring explaining purpose and key functions. |
| `domains/response/enrichment.py` | 785 | DOCSTRING CANDIDATE: Add high-level module docstring explaining purpose and key functions. |
| `domains/conversation/action_inference.py` | 673 | DOCSTRING CANDIDATE: Add high-level module docstring explaining purpose and key functions. |
| `services/company_display_service.py` | 540 | DOCSTRING CANDIDATE: Add high-level module docstring explaining purpose and key functions. |
| `domains/conversation/reference_resolution.py` | 528 | DOCSTRING CANDIDATE: Add high-level module docstring explaining purpose and key functions. |

### Modules 300-500 Lines (Medium)

| Module | Lines |
|--------|-------|
| `services/live_job_checker.py` | 493 |
| `services/positioning_advice_service.py` | 453 |
| `graph/nodes/search/strategies/llm_fallback.py` | 366 |
| `services/job_extraction/ats_extractors.py` | 361 |
| `graph/nodes/search/scoring.py` | 354 |
| `graph/nodes/search/processing/intent_filter.py` | 351 |
| `domains/response/feedback.py` | 344 |
| `domains/conversation/context_filter.py` | 334 |
| `domains/response/clarification.py` | 330 |
| `graph/nodes/search/utils.py` | 316 |

### Size Summary

- Monster files (>800 lines): 10
- Large files (500-800 lines): 5
- Medium files (300-500 lines): 10
- Small files (<300 lines): 24

---

## 3. Linting Summary (ruff)

**Total Issues:** 118 (Errors: 31, Warnings: 87)

### Issues by Rule

| Rule | Count |
|------|-------|
| F541 | 55 |
| F841 | 14 |
| E701 | 12 |
| E402 | 10 |
| E722 | 9 |
| F401 | 8 |
| F821 | 8 |
| F811 | 2 |


---

## 4. Decomposition Candidates

These files are flagged for potential decomposition when next touched:

- `domains/conversation/turn_classification.py` (1729 lines) ✅ exists
- `domains/conversation/context_memory.py` (1380 lines) ✅ exists
- `domains/conversation/routing.py` (1093 lines) ✅ exists
- `domains/response/response.py` (1433 lines) ✅ exists
- `graph/nodes/search/legacy.py` (3141 lines) ✅ exists

**Action:** When touching these files, consider breaking into smaller domain concepts. For now, ensure high-level docstring and section comments exist.

---

## 5. Legacy Files (Document Only)

These files are legacy and should NOT be decomposed, only documented:

- `graph/nodes/search/legacy.py` (3141 lines)

**Action:** Add high-level docstring at top explaining purpose. Do not refactor.

---

## 6. Recommended Actions

### Immediate (Before Next Feature)

1. Add high-level docstrings to all monster files (>800 lines)
2. Add section comments (`# === SECTION NAME ===`) to complex functions
3. Run `ruff check --fix` to auto-fix simple linting issues

### When Touching Files

1. If touching a decomposition candidate: consider splitting if change is significant
2. If touching a legacy file: document only, do not restructure
3. If adding new functions: keep complexity < 10 (aim for < 5)

### Periodic

1. Re-run this script monthly to track trends
2. Update `DECOMPOSITION_CANDIDATES` list as architecture evolves
3. Review and address top complexity functions
