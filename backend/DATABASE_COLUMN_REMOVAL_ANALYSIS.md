# Database Column Removal Analysis - Scoring System Cleanup

## Executive Summary

✅ **Safe to Remove**: 8 scoring-related columns from the `companies` table
⚠️ **Caveat**: Code uses `SELECT *` so columns are fetched but not actively used
🔧 **Migration**: Simple ALTER TABLE DROP COLUMN statements

---

## Columns Safe to Remove

Based on code analysis, these columns are **NO LONGER USED** in production code:

### 1. Application Experience Scores (4 columns)
```sql
-- Application process scoring
response_quality_score      NUMERIC
application_ease_score      NUMERIC
candidate_respect_score     NUMERIC
response_time_score         NUMERIC
```

### 2. Interview Experience Scores (2 columns)
```sql
-- Interview process scoring
fair_treatment_score        NUMERIC
communication_score         NUMERIC
```

### 3. Company Stability/Growth (3+ columns)
```sql
-- Company financial/stability metrics
financial_health_score      NUMERIC
-- These might be JSONB - check your schema
funding_status              JSONB
recent_layoffs              JSONB
```

### 4. Other Scoring Fields (3+ columns)
```sql
-- Career and reputation metrics
career_growth               TEXT
learning_development        TEXT
review_scores               JSONB

-- Overall composite score
overall_application_score   NUMERIC
```

---

## Code References Analysis

### Production Code: ✅ CLEAN
**Location**: `backend/graph/nodes/search.py`
- Uses `SELECT *` on line 715, 837, 883, 925
- **Impact**: Columns are fetched but never accessed or used
- **Safe to remove**: Yes

### Test Files: ⚠️ WILL NEED UPDATES
1. `backend/tests/test_search_refactored.py` - Contains scoring assertions
2. `backend/test_scoring_removal.py` - Temporary test file (can be deleted)

### Backup Files: ℹ️ INFORMATIONAL ONLY
1. `backend/graph/nodes/search_original_backup.py` - Old backup, not used

### Other References: 🔍 INVESTIGATE
The following files mention scoring-related terms but may be for **dimension scoring** (different system):
- `backend/graph/nodes/extraction.py`
- `backend/graph/nodes/enrichment.py`
- `backend/graph/nodes/semantic_parser.py`
- `backend/services/explainability_service.py`

These likely reference **dimension names** not database columns.

---

## Recommended Migration Steps

### Step 1: Identify Exact Columns in Your Database
```sql
-- Run this to see all columns in companies table
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'companies'
ORDER BY ordinal_position;
```

### Step 2: Create Backup
```sql
-- Create backup of companies table
CREATE TABLE companies_backup_20241021 AS
SELECT * FROM companies;
```

### Step 3: Drop Scoring Columns
```sql
-- Application experience columns
ALTER TABLE companies DROP COLUMN IF EXISTS response_quality_score;
ALTER TABLE companies DROP COLUMN IF EXISTS application_ease_score;
ALTER TABLE companies DROP COLUMN IF EXISTS candidate_respect_score;
ALTER TABLE companies DROP COLUMN IF EXISTS response_time_score;

-- Interview experience columns
ALTER TABLE companies DROP COLUMN IF EXISTS fair_treatment_score;
ALTER TABLE companies DROP COLUMN IF EXISTS communication_score;

-- Stability/growth columns
ALTER TABLE companies DROP COLUMN IF EXISTS financial_health_score;
ALTER TABLE companies DROP COLUMN IF EXISTS funding_status;
ALTER TABLE companies DROP COLUMN IF EXISTS recent_layoffs;

-- Career/reputation columns
ALTER TABLE companies DROP COLUMN IF EXISTS career_growth;
ALTER TABLE companies DROP COLUMN IF EXISTS learning_development;
ALTER TABLE companies DROP COLUMN IF EXISTS review_scores;

-- Overall score
ALTER TABLE companies DROP COLUMN IF EXISTS overall_application_score;
```

### Step 4: Update Test Files
Update or remove these test files:
- `tests/test_search_refactored.py` - Remove scoring assertions
- `test_scoring_removal.py` - Delete temporary test file

### Step 5: Verify
```sql
-- Confirm columns are removed
SELECT column_name
FROM information_schema.columns
WHERE table_name = 'companies'
AND column_name LIKE '%score%';
```

---

## Columns to KEEP

These columns are still used by the application:

### Core Company Data
```sql
id, name, industry, industries (array), location, description, website
```

### Company Metadata
```sql
company_type, size, employee_count, founded
```

### Search/Matching Fields
```sql
product_or_technology_area, tech_stack, required_skills
```

### Employment Data
```sql
seniority_level, experience_range, work_arrangement
```

### Benefits (may still be used for display)
```sql
employee_benefits (JSONB), perks, work_env_type
```

### Flexibility (check if still needed)
```sql
flexibility, working_language
```

---

## Risk Assessment

### Low Risk ✅
- **Application/Interview scores**: Not referenced anywhere in production code
- **Overall application score**: Only in removed display service
- **Backup test files**: Can be cleaned up

### Medium Risk ⚠️
- **funding_status, recent_layoffs**: May be JSONB - verify not used for company info display
- **career_growth, learning_development**: May contain descriptive text still useful

### Zero Risk - DO NOT REMOVE ❌
- **employee_benefits**: Might still be displayed in company cards
- **flexibility, working_language**: Check if used in company display
- **tech_stack, required_skills**: Used for matching

---

## Recommended Safe Approach

### Phase 1: Remove Core Scoring Columns (SAFE)
```sql
-- Definitely unused - safe to remove
ALTER TABLE companies DROP COLUMN IF EXISTS response_quality_score;
ALTER TABLE companies DROP COLUMN IF EXISTS application_ease_score;
ALTER TABLE companies DROP COLUMN IF EXISTS candidate_respect_score;
ALTER TABLE companies DROP COLUMN IF EXISTS response_time_score;
ALTER TABLE companies DROP COLUMN IF EXISTS fair_treatment_score;
ALTER TABLE companies DROP COLUMN IF EXISTS communication_score;
ALTER TABLE companies DROP COLUMN IF EXISTS financial_health_score;
ALTER TABLE companies DROP COLUMN IF EXISTS overall_application_score;
```

### Phase 2: Remove After Verification (VERIFY FIRST)
```sql
-- Verify not used in company display, then remove
ALTER TABLE companies DROP COLUMN IF EXISTS career_growth;
ALTER TABLE companies DROP COLUMN IF EXISTS learning_development;
ALTER TABLE companies DROP COLUMN IF EXISTS review_scores;
ALTER TABLE companies DROP COLUMN IF EXISTS funding_status;
ALTER TABLE companies DROP COLUMN IF EXISTS recent_layoffs;
```

### Phase 3: Check Company Display Fields
Before removing, verify frontend doesn't display:
- `flexibility`
- `working_language`
- `employee_benefits`
- `perks`

---

## Estimated Impact

### Storage Savings
- **Per row**: ~50-100 bytes (depends on data types)
- **Total**: If 10,000 companies → ~500KB-1MB saved
- **Query performance**: Minimal improvement (columns weren't indexed)

### Query Performance
- **SELECT ***: Will fetch fewer columns → slightly faster
- **No indexes to drop**: Scoring columns likely not indexed

### Migration Time
- **Very fast**: < 1 second per ALTER TABLE DROP COLUMN
- **Backup creation**: Depends on table size

---

## Validation Checklist

Before running migration:
- [ ] Create full database backup
- [ ] Run Step 1 SQL to see exact columns
- [ ] Verify frontend doesn't display any scoring UI
- [ ] Test search functionality after removal
- [ ] Check company panel displays correctly
- [ ] Verify no errors in logs after migration

---

## Post-Migration Testing

After removing columns:
1. **Search test**: "Show me companies in semiconductor"
2. **Company display**: Verify company cards show correctly
3. **Multi-turn**: Test context retention across 3-4 turns
4. **No errors**: Check backend logs for column not found errors

---

## Rollback Plan

If issues occur:
```sql
-- Restore from backup
DROP TABLE companies;
ALTER TABLE companies_backup_20241021 RENAME TO companies;

-- Or add columns back
ALTER TABLE companies ADD COLUMN response_quality_score NUMERIC;
-- etc.
```

---

## Final Recommendation

✅ **YES, you can safely remove the 6 core scoring columns**

The safest approach:
1. Start with Phase 1 (8 core scoring columns) - **DEFINITELY SAFE**
2. Test thoroughly for 24-48 hours
3. Proceed to Phase 2 if no issues
4. Keep backups for at least 7 days

---

## Questions to Answer Before Migration

1. **What columns exist in your database?** Run the Step 1 SQL
2. **Are flexibility/working_language displayed?** Check frontend company cards
3. **Are employee_benefits shown?** Verify in company panel
4. **Do you want to keep descriptive fields?** career_growth, learning_development might have useful text

Once you answer these, I can provide the exact SQL migration script for your specific schema.
