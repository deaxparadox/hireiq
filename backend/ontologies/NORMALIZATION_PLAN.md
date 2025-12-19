# Holistic Ontology Normalization Plan

**Status:** PLANNED
**Approach:** Additive only - no deletions, no destructive migrations
**Safety:** Backups + node/edge count verification

---

## Baseline Counts (MUST REMAIN UNCHANGED)

```
TAXONOMY NODES:
  professions.json:     20 top-level entries
  industries.json:      37 top-level entries
  skills.json:        1197 skill nodes
  career_levels.json:   12 level nodes
  TOTAL:              1266 nodes

MAPPING EDGES:
  profession_to_industries.json:  1709 edges
  industry_to_professions.json:    489 edges
  skill_profession_mappings.json: 2960 edges
  education_to_professions.json:   143 edges
  education_to_industries.json:      0 edges
  TOTAL:                          5301 edges
```

---

## Target Standards

### 1. Node Standard (Taxonomy Files)

Every taxonomy entry MUST have:
```json
{
  "key": "software_developers",      // stable ID for joins (REQUIRED)
  "name": "Software Developers",     // display name (REQUIRED)
  "synonyms": [],                    // optional
  "description": "",                 // optional
  "parent_key": null,                // optional (for hierarchy)
  "external_ids": {}                 // optional (ISCO, NAICS, etc.)
}
```

For skills (which use IDs): treat `id` as `key`.

### 2. Edge Standard (Mapping Files)

Every mapping edge MUST have:
```json
{
  "to_key": "information",           // REQUIRED - join key
  "to_name": "Information Tech",     // optional - display
  "weight": 0.35,                    // REQUIRED field (nullable if unknown)
  "confidence": "high",              // optional
  "metadata": {}                     // optional
}
```

### 3. Weight Field Rule

- `weight` field REQUIRED on every edge (can be `null`)
- If numeric: UI shows "35% of X work in Y"
- If null: UI shows "commonly linked" (no percentage)

---

## Current State Audit

### Taxonomy Files

| File | Root Key | Has key | Has name | Status |
|------|----------|---------|----------|--------|
| professions.json | professions | implicit (dict key) | canonical_name | NEEDS: explicit key field |
| industries.json | industries | implicit (dict key) | canonical_name | NEEDS: explicit key field |
| skills.json | categories.*.subcategories.*.skills | id | name | OK (id = key) |
| career_levels.json | career_tracks.*.levels | level_code | canonical_name | NEEDS: key field |

### Mapping Files

| File | Edge Location | Has to_key | Has weight | Status |
|------|--------------|------------|------------|--------|
| profession_to_industries.json | industry_distribution.*.[] | YES | employment_share | OK (rename to weight) |
| industry_to_professions.json | profession_opportunities.*.professions[] | YES | employment_share | OK (rename to weight) |
| skill_profession_mappings.json | career_levels.*.required_skills[] | to_key | importance | NEEDS: weight field |
| education_to_professions.json | pathways.*.professions[] | NO | NO | NEEDS: to_key, weight |
| education_to_industries.json | industry_pathways.*[] | NO | NO | NEEDS: to_key, weight |

---

## Implementation Phases

### Phase 1: Create Backup + Baseline Validator

**Files to create:**
- `scripts/backup_ontologies.py` - Creates timestamped backup
- `scripts/validate_ontology_invariants.py` - Holistic validator

**Validator checks:**
1. Every edge has `to_key` field
2. Every edge has `weight` field (nullable allowed)
3. Every `to_key` resolves to taxonomy OR marked `mapping_only=true`
4. Node/edge counts match baseline

**Exit on failure - no silent degradation.**

### Phase 2: Additive Normalization Scripts

One script per file, each:
1. Loads original
2. Adds missing fields (never deletes)
3. Writes to `*.normalized.json`
4. Runs validator to prove counts unchanged

**Scripts:**
- `scripts/normalize_professions.py` - Add explicit `key` field
- `scripts/normalize_industries.py` - Add explicit `key` field
- `scripts/normalize_career_levels.py` - Add `key` field to levels
- `scripts/normalize_p2i.py` - Rename `employment_share` → `weight` (keep both)
- `scripts/normalize_i2p.py` - Rename `employment_share` → `weight` (keep both)
- `scripts/normalize_spm.py` - Add `weight` from `importance`
- `scripts/normalize_e2p.py` - Add `to_key` + `weight` to profession edges
- `scripts/normalize_e2i.py` - Add `to_key` + `weight` to industry edges

### Phase 3: Adapter Layer

**File:** `core/ontology_adapter.py`

```python
class OntologyAdapter:
    """
    Provides unified access to both old and new field names.
    Allows gradual migration without breaking existing code.
    """

    def get_weight(self, edge: dict) -> Optional[float]:
        """Get weight from edge, checking both old and new field names."""
        return edge.get('weight') or edge.get('employment_share')

    def get_to_key(self, edge: dict) -> Optional[str]:
        """Get to_key from edge, with fallbacks."""
        return edge.get('to_key') or edge.get('industry_key') or edge.get('profession_key')
```

### Phase 4: Swap Files + Validate

1. Run all normalization scripts
2. Run validator on normalized files
3. Compare counts: must match baseline exactly
4. Move `*.normalized.json` → `*.json` (keep originals as `*.backup.json`)
5. Run full test suite
6. Run graph_walk_harness.py

### Phase 5: Update CI

Add to `.github/workflows/ontology-ci.yml`:
```yaml
- name: Validate Ontology Invariants
  run: python scripts/validate_ontology_invariants.py
```

---

## Safety Constraints (ENFORCED)

1. **No field deletion** - Only add fields, never remove
2. **No destructive migrations** - Always write to new files first
3. **Preserve all existing fields** - Old code keeps working
4. **Prove counts unchanged** - Validator fails if counts differ
5. **Backup before swap** - Original files preserved as *.backup.json

---

## Verification Checklist

Before marking complete:

- [ ] Backup created with timestamp
- [ ] All *.normalized.json files created
- [ ] Validator passes on normalized files
- [ ] Node count: 1266 (unchanged)
- [ ] Edge count: 5301 (unchanged)
- [ ] graph_walk_harness.py passes
- [ ] All existing tests pass
- [ ] CareerGraphService works with new files

---

## Files to Create

| File | Purpose |
|------|---------|
| scripts/backup_ontologies.py | Create timestamped backup |
| scripts/validate_ontology_invariants.py | Holistic validator |
| scripts/normalize_*.py (8 files) | Per-file normalization |
| core/ontology_adapter.py | Unified field access |

---

## Out of Scope

- Changing root structure of files
- Adding new taxonomies
- Removing any existing fields
- Changing file names
- Database migrations
