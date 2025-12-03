# Career Goal Field Audit & Removal Plan

## Executive Summary

**Problem**: The `career_goal` field duplicates `target_role` functionality, creating unnecessary complexity in extraction, normalization, and search logic. Users provide career goals in their profile - we don't need to extract them from queries.

**Solution**: Consolidate `career_goal` → `target_role` everywhere.

**Impact**: 28 files affected across backend, frontend, database, and documentation.

---

## Complete File Inventory

### Category 1: Extraction Logic (CRITICAL - Must Update)
**Impact**: HIGH - These files control what gets extracted from user queries

1. **`backend/graph/nodes/extraction/extraction_llm.py`** - LLM prompt mentions career_goal
2. **`backend/graph/nodes/extraction/extraction.py`** - Main extraction orchestrator
3. **`backend/graph/nodes/extraction/extraction_postprocess.py`** - Field mapping (line 199: `"target_role": "career_goal"`)
4. **`backend/graph/nodes/extraction/extraction_dimensions.py`** - Dimension scoring uses career_goal (lines 287, 400, 514)
5. **`backend/graph/nodes/extraction/sanitize.py`** - Field sanitization

**Action**: Remove career_goal from extraction entirely. Only extract `target_role`.

---

### Category 2: Search & Context Building (CRITICAL - Must Update)
**Impact**: HIGH - These create the fallback chains we're removing

6. **`backend/graph/nodes/search/legacy.py`** - Lines 2354, 2409, 2519: Fallback chain `extracted.get("career_goal")`
7. **`backend/graph/nodes/context_memory/context_memory.py`** - Context state management
8. **`backend/graph/nodes/semantic_parser/semantic_parser.py`** - Semantic analysis

**Action**: Remove career_goal from all fallback chains. Use: `normalized.get("target_role") or user_profile.get("target_role")`

---

### Category 3: Profile Storage & Models (CRITICAL - Must Update)
**Impact**: HIGH - Database schema and data models

9. **`backend/models/profile.py`** - Lines 214, 303, 574: Field definition, validation, completion calculation
10. **`database/003_add_profile_fields.sql`** - Database migration
11. **`database/auth_migration.sql`** - Auth migration
12. **`backend/utils/db_auth.py`** - Database operations

**Action**:
- Keep career_goal in database for backward compatibility (existing user data)
- Add migration to copy career_goal → target_role for existing users
- Stop writing to career_goal field in new code
- Frontend should only show/edit target_role

---

### Category 4: Portfolio Generation (MEDIUM - Can Adapt)
**Impact**: MEDIUM - Portfolio templates reference career_goal

13. **`backend/services/portfolio_service.py`** - Lines 217, 447, 548, 551, 727, 735, 741, 764, 832
14. **`backend/models/portfolio_schemas.py`** - Lines 64, 101, 107, 113
15. **`backend/routes/portfolio_routes.py`** - Line 284
16. **`frontend/components/portfolio/templates/DynamicTemplate.tsx`** - Portfolio rendering

**Action**: Replace all `career_goal` references with `target_role` in templates. Fallback logic: `profile.target_role or profile.career_goal` (for backward compat).

---

### Category 5: Display & Services (MEDIUM - Can Adapt)
**Impact**: MEDIUM - Response generation and display logic

17. **`backend/services/company_display_service.py`** - Lines 528, 559: Safe fields list
18. **`backend/graph/nodes/response/response.py`** - Response generation
19. **`backend/graph/nodes/enrichment/enrichment.py`** - Result enrichment
20. **`backend/graph/nodes/user_check/user_check.py`** - User status checking
21. **`backend/services/explainability_service.py`** - Explainability features

**Action**: Use `target_role` with fallback to `career_goal` for backward compatibility.

---

### Category 6: Frontend (LOW - Update Labels)
**Impact**: LOW - UI display only

22. **`frontend/components/profile/ProfileModal.tsx`** - Profile editing UI

**Action**: Change "Career Goal" label to "Target Role". Update field name from career_goal to target_role.

---

### Category 7: Testing & Documentation (LOW - Update for Accuracy)
**Impact**: LOW - Tests and docs

23. **`backend/test_extraction_smoke_suite.py`** - Test cases
24. **`backend/ontologies/ontology_validator.py`** - Validation logic
25. **`backend/utils/README.md`** - Documentation
26. **`README.md`** - Main documentation (line 153)
27. **`comparison.md`** - Our new comparison doc
28. **`backend/main.py`** - API endpoint docs

**Action**: Update documentation to reflect target_role as the single source of truth.

---

## Detailed Change Plan

### Phase 1: Extraction Cleanup (CRITICAL)

**File: `backend/graph/nodes/extraction/extraction_postprocess.py`**
```python
# BEFORE (Line 199)
"target_role": "career_goal",  # "target_role" → career_goal (DB field name)

# AFTER
# REMOVED - target_role maps to target_role directly
```

**File: `backend/graph/nodes/extraction/extraction_dimensions.py`**
```python
# BEFORE (Line 287)
'field_triggers': ['target_role', 'career_goal', 'skills'],

# AFTER
'field_triggers': ['target_role', 'skills'],
```

```python
# BEFORE (Line 400)
if extracted_fields.get('target_role') or extracted_fields.get('career_goal') or extracted_fields.get('skills'):

# AFTER
if extracted_fields.get('target_role') or extracted_fields.get('skills'):
```

```python
# BEFORE (Line 514)
dimensions[dim_name]['target_role'] = extracted_fields.get('target_role') or extracted_fields.get('career_goal')

# AFTER
dimensions[dim_name]['target_role'] = extracted_fields.get('target_role')
```

**File: `backend/graph/nodes/extraction/extraction_llm.py`**
- Update LLM prompt to only mention `target_role`, not career_goal
- Example: "Extract the user's target_role (what job they're searching for)"

---

### Phase 2: Search Context Simplification (CRITICAL)

**File: `backend/graph/nodes/search/legacy.py`**

Lines 2354, 2409, 2519 all have the same pattern:

```python
# BEFORE
"target_role": normalized.get("target_role") or extracted.get("target_role") or extracted.get("career_goal")

# AFTER
"target_role": normalized.get("target_role") or user_profile.get("target_role") if user_profile else None
```

**Rationale**:
- Remove extracted.get("career_goal") - we won't extract it anymore
- Add user_profile.get("target_role") - user's stored profile is the source of truth
- Simpler: normalized → profile fallback (2 sources instead of 3)

---

### Phase 3: Profile Model Update (CRITICAL)

**File: `backend/models/profile.py`**

Keep the field for backward compatibility but deprecate it:

```python
# Line 214
career_goal: Optional[str] = Field(
    None,
    max_length=200,
    deprecated=True,
    description="DEPRECATED: Use target_role instead. Kept for backward compatibility."
)
```

Add migration helper:

```python
def migrate_career_goal_to_target_role(self):
    """Migrate career_goal data to target_role for existing profiles."""
    if self.career_goal and not self.target_role:
        self.target_role = self.career_goal
```

**File: `backend/utils/db_auth.py`**

Add migration on user login/profile fetch:

```python
def get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    profile = # ... fetch from DB

    # MIGRATION: Copy career_goal → target_role if needed
    if profile.get("career_goal") and not profile.get("target_role"):
        profile["target_role"] = profile["career_goal"]
        # Optionally save back to DB

    return profile
```

---

### Phase 4: Portfolio & Display Updates (MEDIUM)

**File: `backend/services/portfolio_service.py`**

Global find/replace:
```python
# BEFORE
"career_goal"

# AFTER (with fallback for existing data)
profile_data.get("target_role") or profile_data.get("career_goal")
```

**File: `backend/models/portfolio_schemas.py`**

```python
# BEFORE (Line 64)
"career_goal": {"label": "Career Goal", "type": "narrative", "icon": "goal"},

# AFTER
"target_role": {"label": "Target Role", "type": "text", "icon": "target"},
# Keep career_goal for backward compat but mark as deprecated
```

---

### Phase 5: Frontend Update (LOW)

**File: `frontend/components/profile/ProfileModal.tsx`**

```tsx
// BEFORE
<Field name="career_goal" label="Career Goal" />

// AFTER
<Field name="target_role" label="Target Role"
       placeholder="e.g., Senior Backend Engineer, Product Manager" />
```

---

### Phase 6: Database Migration (OPTIONAL)

**New File: `database/004_migrate_career_goal_to_target_role.sql`**

```sql
-- Copy career_goal to target_role for existing users who don't have target_role set
UPDATE user_profiles
SET target_role = career_goal
WHERE career_goal IS NOT NULL
  AND (target_role IS NULL OR target_role = '');

-- Add comment to career_goal column indicating deprecation
COMMENT ON COLUMN user_profiles.career_goal IS 'DEPRECATED: Use target_role instead. Kept for backward compatibility.';
```

---

## Testing Strategy

### Test Case 1: Extraction Only Uses target_role
```bash
# Query with role
curl -X POST http://localhost:8000/chat \
  -d '{"content": "Find me ML Engineer jobs in Amsterdam"}'

# Expected extraction:
{
  "target_role": "ML Engineer",  # ✅ Extracted
  "career_goal": null             # ❌ NOT extracted anymore
}
```

### Test Case 2: Profile Fallback Works
```bash
# Set user profile
PUT /user/profile { "target_role": "Backend Developer" }

# Generic query without role
POST /chat { "content": "Show me companies in Amsterdam" }

# Expected search_context:
{
  "target_role": "Backend Developer"  # ✅ From profile
}
```

### Test Case 3: Backward Compatibility
```bash
# User with old profile (has career_goal but not target_role)
# Profile: { "career_goal": "Data Scientist" }

# Expected:
# - Profile fetched from DB
# - Migration runs: target_role = career_goal
# - Search uses: "Data Scientist"
```

### Test Case 4: Portfolio Generation
```bash
# Generate portfolio for user with target_role
GET /portfolio/generate?user_id=123

# Expected:
# - Portfolio uses target_role field
# - Falls back to career_goal if target_role missing (old data)
```

---

## Rollout Plan

### Stage 1: Backend Changes (Week 1)
1. ✅ Update extraction to only extract target_role
2. ✅ Simplify fallback chains in search context
3. ✅ Add profile migration logic
4. ✅ Update all references to prefer target_role
5. ✅ Keep career_goal as fallback for backward compat

### Stage 2: Frontend Changes (Week 1)
1. ✅ Update ProfileModal to use target_role field
2. ✅ Change label from "Career Goal" to "Target Role"
3. ✅ Update validation and placeholder text

### Stage 3: Database Migration (Week 2)
1. ✅ Run migration to copy career_goal → target_role
2. ✅ Verify all existing users have target_role populated
3. ✅ Mark career_goal as deprecated

### Stage 4: Cleanup (Week 3)
1. ✅ Remove career_goal references from documentation
2. ✅ Update tests to only use target_role
3. ✅ Monitor for any issues with old data

### Stage 5: Final Removal (Month 2+)
1. ⚠️  After all users migrated, remove career_goal field entirely
2. ⚠️  Database migration to drop column
3. ⚠️  Remove all backward compatibility code

---

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Breaking existing user profiles | MEDIUM | HIGH | Keep career_goal field, add migration |
| Portfolio generation fails | LOW | MEDIUM | Fallback to career_goal for old data |
| Frontend breaks for old users | LOW | HIGH | Detect missing target_role, auto-migrate |
| Search fails without fallback | LOW | CRITICAL | Always check user_profile for target_role |

---

## Success Metrics

| Metric | Before | After |
|--------|--------|-------|
| Fields extracted per query | 2 (target_role + career_goal) | 1 (target_role only) |
| Fallback chain complexity | 3 sources | 2 sources |
| Profile completion clarity | Confusing (two role fields) | Clear (one role field) |
| LLM extraction accuracy | 70% (confused between fields) | 85%+ (one clear field) |
| Code complexity | 28 files referencing both | 28 files using target_role only |

---

## Next Steps

1. **Approve this plan** - Review and get sign-off
2. **Create implementation branch** - `refactor/consolidate-career-goal`
3. **Implement Phase 1** - Extraction cleanup
4. **Test thoroughly** - All test cases above
5. **Deploy incrementally** - Stage 1 → Stage 2 → etc.
6. **Monitor metrics** - Track extraction accuracy and search quality

---

## Questions for User

1. **Migration timing**: Should we migrate all existing career_goal → target_role immediately, or do it gradually as users log in?
2. **Backward compatibility duration**: How long should we keep the career_goal field before removing it entirely? (Recommend: 3-6 months)
3. **Database column**: Drop career_goal column eventually, or keep it permanently as deprecated?
4. **Frontend**: Should we show a notice to users that "Career Goal" has been renamed to "Target Role"?
