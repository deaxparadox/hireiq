# Pending Ontology Features

Status tracking for ontology-powered frontend features.

## Status Summary

| Week | Feature | Backend | Frontend |
|------|---------|---------|----------|
| 1 | P→I Graph Ranking | Done | Done |
| 2 | Industry Hierarchy Expansion | Done | **NOT WIRED** |
| 2 | S→P Reverse Index | Done | **NOT WIRED** |
| 3 | E→P/E→I Education Mappings | Done | **NOT WIRED** |
| 3 | "Why this works" Graph Explanation | Done | **NOT WIRED** |

---

## Week 2: Industry Hierarchy Expansion

**Status:** Backend complete, NOT wired to frontend

**What it does:** "Healthcare" search → also shows Biotech, Medical Devices, Pharma companies

**Backend location:**
- `backend/core/ontology_cache.py` - `get_db_label_terms()` handles parent/child expansion
- `backend/services/search/industry_expansion.py` - expansion service

**What's missing:**
- Not wired into the search pipeline
- `core_search_service.py` doesn't call `expand_industries_for_search()`

---

## Week 2: S→P Reverse Index (Skill → Profession Suggestions)

**Status:** Backend complete, NOT wired to frontend

**What it does:** "I know Python" → suggests Data Engineer, Backend Dev roles

**Backend location:**
- `backend/core/ontology_cache.py` - `_skill_to_profession_index`, `get_professions_for_skills()`
- `backend/services/intelligence/profession_suggestions.py`

**What's missing:**
- Not integrated into enrichment or UI
- No frontend component to display profession suggestions

---

## Week 3: "Why this works" Graph Explanation

**Status:** Backend complete, NOT wired to browse endpoint

**What it does:** Shows education-based explanation like "Your Computer Science degree aligns with Information Technology (95% relevance)"

**Backend location:**
- `backend/services/intelligence/career_graph_service.py` - `build_why_this_works_for_company()` (lines 553-628)
- `backend/graph/components/enrichment/enrichment.py` - Works for CHAT endpoint (lines 352-359)

**What's missing:**
- `services/enrichment/company_enrichment_service.py` does NOT call `build_why_this_works_for_company()`
- Browse endpoint returns companies WITHOUT `why_this_works` field
- Frontend already has UI for it (commit `c6da64b`) but gets no data

**Fix required:**
1. Add `why_this_works` generation to `_enrich_single_company()` in `company_enrichment_service.py`
2. Extract `education_key` from `user_profile.resume_education[0].major`
3. Resolve to E→I indexed key via `parent_field` lookup (e.g., `computer_science` → `information_technology`)
4. Call `build_why_this_works_for_company()` and add to `enrichment_data`

**Key insight:**
- Chat workflow uses `graph/components/enrichment/enrichment.py` (WORKS)
- Browse endpoint uses `services/enrichment/company_enrichment_service.py` (MISSING)
- These are different code paths - Week 3 was only added to chat path

---

## Frontend Components (Already Ready)

Week 3 frontend changes exist but receive no data:
- `frontend/components/opportunities/types.ts` - `why_this_works?: string` in Company interface
- `frontend/components/opportunities/mappers.ts` - Maps `why_this_works` from API
- `frontend/components/opportunities/OpportunityCard.tsx` - Extracts `whyThisWorks`
- `frontend/components/opportunities/OpportunityValueSection.tsx` - Renders with GraduationCap icon

---

## Cache Note

Browse endpoint has 24h enrichment cache. After fixing backend, either:
- Clear cache on server restart
- Wait 24h for cache expiry
- Add manual cache invalidation endpoint
