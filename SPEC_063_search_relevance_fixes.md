# SPEC-063: Search Pipeline Relevance Fixes

## Root Cause

When a user searches with `target_industry="EV"`, `target_role="manager"`, `location="Netherlands"`, irrelevant companies from Chemical Manufacturing, Telecom, Aerospace, and Defense appear in Matches.

**Why it happens (5 compounding issues):**

1. **KG adjacency weights are broken** (`knowledge_graph.py:1094-1141`). Phase B TF-IDF Jaccard similarity produces weight=1.0 for EV-Chemical Manufacturing because both share a small set of generic professions (plant_operators, mechanical_engineer, industrial_engineer). Small shared-profession sets cause Jaccard to approach 1.0.

2. **No channel provenance tracking** (`retriever.py:819`). After `merged = channels[0] + channels[1] + channels[2]`, all companies lose their source channel. The ranker and match_reasons have no way to know a company came from Channel C (exploratory KG-adjacent).

3. **No industry relevance gate in tier assignment** (`ranker.py:735-773`). A Chemical Manufacturing company with a "Manager" job gets Tier A purely from role match, even though it's in a completely unrelated industry.

4. **Match reasons are not channel-aware** (`match_reasons.py:28-31`). Says "Hiring for Manager -- matches your target role" for Channel C companies without mentioning they're outside the target industry.

5. **Frontend shows all tiers equally** (`DiscoverModal.tsx:754-787`). No visual separation between direct matches and exploratory/Channel C results.

## Fix Plan

### 1. Channel C source tracking (retriever.py)

Tag each company with `_source_channel` before merge:
- Channel A companies: `_source_channel = "A"`
- Channel B companies: `_source_channel = "B"`
- Channel C companies: `_source_channel = "C"`

Preserve through dedup (first occurrence wins, so A > B > C priority is maintained).

### 2. KG Phase B adjacency fix (knowledge_graph.py)

In `_create_industry_adjacent_edges()` Phase B:
- Define a `GENERIC_PROFESSIONS` frozenset of professions that appear in 30%+ of industries (managers, general_management, plant_operators, mechanical_engineer, etc.)
- Exclude them from TF-IDF Jaccard numerator (intersection) but keep in denominator (union) so they dilute rather than inflate
- Cap Phase B/C semantic weights at 0.6 (below structural Phase A parent-child 0.5 is wrong -- cap at 0.45 so semantic never exceeds structural)
- Raise minimum shared professions from 2 to 3

### 3. Industry relevance gate in ranker (ranker.py)

After tier assignment (line 735-773), add a gate:
- If `ctx.industry.source == EXPLICIT` and company `_source_channel == "C"`:
  - Cap tier to "C" regardless of role/skills match
  - Set `tier_c_fallback = True`
  - Adjust tier_reason to indicate exploratory

### 4. Channel-aware match reasons (match_reasons.py)

- If `_source_channel == "C"`, prefix/adjust reasons:
  - Role match reason: "Hiring for {role} -- related industry, not your target"
  - Skip "matches your target role" language for Channel C
- Add new reason template for Channel C: "Exploratory match via {adjacent_industry}"

### 5. Frontend separation (DiscoverModal.tsx, types.ts)

- Add `_source_channel?: 'A' | 'B' | 'C'` to Company type
- Split `filteredCompanies` into direct (A/B) and exploratory (C)
- Show direct matches first in the grid
- Show Channel C behind a "Show exploratory matches" divider/toggle

## Files Table

| File | Change | Bug/IMP | Committed Y/N |
|------|--------|---------|---------------|
| backend/services/search/retriever.py | Tag `_source_channel` on each channel's output, preserve through dedup | BUG | N |
| backend/core/knowledge_graph.py | Exclude generic professions from Phase B Jaccard, cap semantic weights at 0.45, raise min shared to 3 | BUG | N |
| backend/services/search/ranker.py | Gate Channel C companies: cap tier to C when industry is EXPLICIT | BUG | N |
| backend/services/search/match_reasons.py | Channel-aware reason templates | IMP | N |
| frontend/components/opportunities/types.ts | Add `_source_channel` field | IMP | N |
| frontend/components/settings/DiscoverModal.tsx | Split direct vs exploratory display | IMP | N |
| backend/tests/unit/test_retriever.py | Test channel tagging | IMP | N |

## Definition of Done

1. `_source_channel` field present on every company through the entire pipeline (retriever -> ranker -> API response -> frontend)
2. KG `industry:evs` no longer has weight=1.0 neighbors for chemical_manufacturing, space_aerospace, etc. (verify via runtime check)
3. With `target_industry="EV"` (EXPLICIT), Channel C companies cannot be Tier A/B -- they are always Tier C
4. Match reasons for Channel C companies never say "matches your target role" without qualification
5. Frontend shows direct matches (Channel A/B) above exploratory (Channel C) with visual separation
6. Existing tests pass, new tests cover channel tagging and industry gate

## What Was Done Out of Order

Nothing -- spec written before code.
