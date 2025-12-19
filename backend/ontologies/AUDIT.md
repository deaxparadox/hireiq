# Ontology File Audit

**Generated:** 2025-12-19
**Purpose:** Classify files and identify standardization needs

---

## File Classification

### Taxonomy Files (Nodes)

| File | Root Key | Has Keys | Has Names | Has Synonyms | Status |
|------|----------|----------|-----------|--------------|--------|
| `professions.json` | `professions` | snake_case | canonical_name | synonyms[] | OK |
| `industries.json` | `industries` | snake_case | canonical_name | synonyms[] | OK |
| `skills.json` | `categories` | id (SKxxx) | name | synonyms[] | OK |
| `education.json` | `fields` | snake_case | canonical_name | synonyms[] | OK |
| `locations.json` | `regions` | snake_case | name | - | OK |
| `languages.json` | `languages` | code | name | - | OK |
| `career_levels.json` | `levels` | code | title | - | OK |

**Verdict:** Taxonomy files are clean. No changes needed.

---

### Mapping Files (Edges)

**Status: NORMALIZED (2025-12-19)**

All mapping files now use unified `to_key`/`to_name` edge format:

| File | Root Key | Has to_key | Has to_name | Status |
|------|----------|------------|-------------|--------|
| `profession_to_industries.json` | `mappings` | to_key | to_name | OK (1709 edges) |
| `industry_to_professions.json` | `mappings` | to_key | to_name | OK (316 edges) |
| `skill_profession_mappings.json` | `mappings` | to_key | to_name | OK (2960 edges) |
| `education_to_professions.json` | `mappings` | to_key | to_name | OK (143 edges) |
| `education_to_industries.json` | `mappings` | to_key | to_name | OK (107 edges) |

**CI Validation:** `python scripts/validate_ontology_edges.py`

---

## Issues by File (RESOLVED)

### 1. `profession_to_industries.json` - FIXED

**Current Structure (After Normalization):**
```json
{
  "mappings": {
    "software_engineer": {
      "industry_distribution": {
        "primary_industries": [
          {
            "industry": "Information Technology",
            "to_key": "information",    // Stable key for traversal
            "to_name": "Information Technology",
            "employment_share": 0.25
          }
        ]
      }
    }
  }
}
```

**Status:** RESOLVED - All 1709 edges have `to_key`

---

### 2. `industry_to_professions.json` - FIXED

**Status:** RESOLVED - All 316 edges converted from `profession_key` to `to_key`

---

### 3. `skill_profession_mappings.json` - FIXED

**Changes:**
1. Root key renamed: `profession_skill_requirements` → `mappings`
2. Edge fields renamed: `skill_id` → `to_key`, `skill_name` → `to_name`

**Status:** RESOLVED - All 2960 edges have `to_key`

---

### 4. `education_to_professions.json` - FIXED

**Status:** RESOLVED - All 143 edges have `to_key` (109 resolved by name lookup)

---

### 5. `education_to_industries.json` - FIXED

**Status:** RESOLVED - All 107 edges have `to_key` (104 resolved by name lookup)

---

## Migration Status: COMPLETE

All mapping files have been normalized to use unified `to_key`/`to_name` edge format.

| File | Edges | Status |
|------|-------|--------|
| `profession_to_industries.json` | 1709 | DONE |
| `industry_to_professions.json` | 316 | DONE |
| `skill_profession_mappings.json` | 2960 | DONE |
| `education_to_professions.json` | 143 | DONE |
| `education_to_industries.json` | 107 | DONE |

**Total:** 5,235 edges normalized

---

## CI Validation

Run before every commit:
```bash
python scripts/validate_ontology_edges.py
```

**Rule:** Every mapping edge must have `to_key`

This prevents future regressions where edges are added without stable keys.
