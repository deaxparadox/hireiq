# Ontology System Design Contract

**Version:** 2.0.0
**Date:** 2025-12-18
**Status:** Authoritative

---

## 1. Authority Model

### Mapping Files are Authoritative

**Mapping files define system behavior.** They are the source of truth for what relationships exist.

| File | Role |
|------|------|
| `profession_to_industries.json` | **Authoritative** for profession → industry relationships |
| `industry_to_professions.json` | **Authoritative** for industry → profession relationships |
| `skill_profession_mappings.json` | **Authoritative** for profession → skill relationships |
| `education_to_professions.json` | **Authoritative** for education → profession relationships |

### Taxonomy Files are Descriptive

**Taxonomy files provide metadata for UI/explanations.** They are NOT required for graph traversal logic.

| File | Role |
|------|------|
| `professions.json` | **Descriptive** - provides canonical_name, synonyms, ISCO codes |
| `industries.json` | **Descriptive** - provides canonical_name, synonyms, NAICS/NACE codes |
| `skills.json` | **Descriptive** - provides skill definitions, proficiency levels |
| `education.json` | **Descriptive** - provides ISCED-F classifications |
| `locations.json` | **Descriptive** - provides geographic metadata |

---

## 2. Two-Tier Support Model

### TRAVERSABLE vs EXPLAINABLE

| Tier | Purpose | Requires |
|------|---------|----------|
| **TRAVERSABLE** | Graph-walk logic can use this node | Keys exist in mapping files and join cleanly |
| **EXPLAINABLE** | UI can show rich metadata for this node | TRAVERSABLE + resolves in taxonomy files |

**Critical Rule:**
```
Graph-walk code must use TRAVERSABLE only.
UI/explanations may require EXPLAINABLE.
```

### Why Separate?

Mapping-only nodes (no taxonomy entry) can still participate in graph-walks. They just get `explainability: "limited"` in results. This maximizes traversal coverage while flagging metadata gaps.

**Result Annotation Example:**
```json
{
  "profession_key": "content_creators",
  "explainability": "limited",
  "canonical_name": null,
  "industries": ["digital_media", "marketing_advertising"]
}
```

---

## 3. Per-Walk Definitions

### Walk: Profession → Industries (P→I)

```
TRAVERSABLE = profession_key exists in profession_to_industries.json
EXPLAINABLE = TRAVERSABLE AND profession_key resolves in professions.json
```

### Walk: Industry → Professions (I→P)

```
TRAVERSABLE = industry_key exists in industry_to_professions.json
              AND profession_key references exist in that entry
EXPLAINABLE = TRAVERSABLE AND industry_key resolves in industries.json
              AND profession_keys resolve in professions.json
```

### Walk: Profession → Industries → Professions (Multi-hop P→I→P)

```
TRAVERSABLE = profession_key exists in profession_to_industries.json
              AND target industry_key exists in industry_to_professions.json
              AND profession_key references exist in i2p entry
EXPLAINABLE = TRAVERSABLE AND all nodes resolve in respective taxonomy files
```

### Walk: Profession → Skills (P→S)

```
TRAVERSABLE = profession_key exists in skill_profession_mappings.json
              AND skill references resolve (ID or name fallback)
EXPLAINABLE = TRAVERSABLE AND profession_key resolves in professions.json
```

---

## 4. Canonical References

| Entity | Primary Reference | Fallback | Track Source |
|--------|-------------------|----------|--------------|
| Profession | `snake_case` key | None | N/A |
| Industry | `snake_case` key | None | N/A |
| Skill | `skill_id` when resolvable | `skill_name` normalized | `skill_key_source` |

### Hybrid Skill Resolution

```python
def resolve_skill(skill_ref: str, skills_index: dict) -> tuple[str, str]:
    """
    Returns (resolved_key, source).
    source = "id" if resolved by ID, "name_fallback" if by name
    """
    # Try ID first (e.g., "python", "machine_learning")
    if skill_ref in skills_index["by_id"]:
        return skills_index["by_id"][skill_ref], "id"

    # Fallback to normalized name
    normalized = skill_ref.lower().strip()
    if normalized in skills_index["by_name"]:
        return skills_index["by_name"][normalized], "name_fallback"

    return None, "unresolved"
```

**Rationale:** IDs are preferred for future-proofing, but names work 95%+ of the time for v1.

---

## 5. Coverage Metrics

### Per-Hop Metrics

| Hop | Description |
|-----|-------------|
| `P_to_I` | Profession → Industry join coverage |
| `I_to_P` | Industry → Profession join coverage |
| `P_to_S` | Profession → Skill join coverage |

### Per-Walk Metrics

| Walk | Hops Required |
|------|---------------|
| `profession_to_industries` | P_to_I |
| `industry_to_professions` | I_to_P |
| `multi_hop_prof_ind_prof` | P_to_I, I_to_P |
| `profession_to_skills` | P_to_S |

### Metric Types

For each hop/walk, track:
- `traversable_pct` - % of keys that can be used in graph-walk logic
- `explainable_pct` - % of keys that also have taxonomy metadata

---

## 6. Orphaned Keys Policy

### Definition

An **orphaned key** is a key in a mapping file that doesn't exist in the corresponding taxonomy file.

### Policy: Do NOT Delete Orphaned Keys

Orphaned keys in mapping files are **acceptable** for v1:
- They are TRAVERSABLE (can participate in graph-walks)
- They are NOT EXPLAINABLE (limited UI metadata)
- They should NOT be removed (mapping files are authoritative)

### Future Backfill

Orphaned keys can be added to taxonomy files later to improve explainability coverage. The coverage validator reports "top missing keys" to prioritize backfill by impact.

---

## 7. Adding New Entities

### To add a new profession (full support):

1. Add to `professions.json` under appropriate category (EXPLAINABLE)
2. Add entry to `profession_to_industries.json` (TRAVERSABLE for P→I)
3. Add entry to `skill_profession_mappings.json` (TRAVERSABLE for P→S)
4. Run `graph_walk_coverage.py` to verify

### To add a new profession (mapping-only):

1. Add entry to mapping files (TRAVERSABLE)
2. Skip taxonomy file (will have `explainability: "limited"`)
3. Run coverage validator to confirm

---

## 8. CI Integration

### Coverage Thresholds

| Metric | Floor | Target |
|--------|-------|--------|
| P_to_I traversable | 95% | 100% |
| I_to_P traversable | 95% | 100% |
| P_to_S traversable | 90% | 100% |
| P_to_I explainable | 50% | 80% |
| I_to_P explainable | 85% | 95% |

### CI Behavior

- **Warn** if any metric drops from baseline
- **Fail** only if metric drops below floor (-2% regression threshold)
- Update baseline on merge to main

---

## 9. File Architecture

```
TAXONOMY FILES (Descriptive)           MAPPING FILES (Authoritative)
├── professions.json                   ├── profession_to_industries.json
├── industries.json                    ├── industry_to_professions.json
├── skills.json                        ├── skill_profession_mappings.json
├── education.json                     └── education_to_professions.json
└── locations.json
```

---

## 10. File Ownership

| File | Owner | Change Process |
|------|-------|----------------|
| Taxonomy files | System Architect | Requires coverage validation |
| Mapping files | Domain Experts | Requires coverage validation |
| This DESIGN.md | System Architect | Requires team review |
| `graph_walk_coverage.py` | System Architect | Must align with DESIGN.md |
