# Ontology Structural Contract (Authoritative)

## Canonical Ontology Contract

All ontology and mapping files MUST comply with the rules defined in:

**[`ontologies/CONTRACT.md`](./CONTRACT.md)**

This contract is enforced by CI and validators.
If a file violates the contract, the build will fail.

---

> **This ontology is graph-ready by design.**
> All taxonomy and mapping files MUST follow the rules below.
> These rules are enforced in CI. Violations are bugs, not design discussions.

---

## Universal Node Rule (All Taxonomy Files)

Every taxonomy entry (profession, industry, skill, education, location, language, career level, future types):

**MUST expose:**
- `key` → stable join identifier (never renamed, never deleted)
- `name` → display only (legacy files may use `canonical_name`)

**Optional:**
- `synonyms`, `description`, `parent_key`, `external_ids`

No taxonomy is special. Career levels are nodes like everything else.

---

## Universal Edge Rule (All Mapping Files)

Every mapping edge (any A → B):

**MUST expose:**
- `to_key` → required join key
- `weight` → required field (nullable allowed)

**Optional:**
- `to_name`, `confidence`, `evidence`, `metadata`

No mapping file defines its own schema.

---

## Weight Semantics (UI + Reasoning Rule)

| Weight | Meaning | UI Display |
|--------|---------|------------|
| `weight != null` | Quantitative (share / prevalence / relevance) | "35% of X work in Y" |
| `weight == null` | Qualitative only | "commonly associated" |

**UI must never show percentages when weight is null.**

---

## Why This Contract Exists

- Prevent schema drift
- Enable multi-hop traversal
- Avoid late-stage surprises
- Keep the system production-safe

---
---

# Ontology System Overview

**Version:** 2.1.0
**Last Updated:** 2025-12-19
**Audience:** Junior engineers, new team members

---

## Core Concepts

| Concept | Definition | Example |
|---------|------------|---------|
| **Taxonomy** | Nouns - things that exist | "Software Engineer", "Finance Industry", "Python" |
| **Mapping** | Edges - connections between things | "Software Engineer → Information Industry" |
| **Key** | Stable identifier for traversal | `software_developer`, `information`, `python` |
| **Name** | Human-readable label for UI | "Software Developers", "Information Technology" |

---

## The Two Invariants (Holistic Standard)

### Invariant 1: Node Standard (Taxonomy Files)

Every taxonomy entry follows this structure:

```json
{
  "key": "software_developers",      // stable ID for joins (implicit as dict key)
  "name": "Software Developers",     // display name (legacy: canonical_name)
  "synonyms": [],                    // optional
  "description": "",                 // optional
  "external_ids": {}                 // optional (ISCO, NAICS, etc.)
}
```

### Invariant 2: Edge Standard (Mapping Files)

Every mapping edge MUST have:

```json
{
  "to_key": "information",           // REQUIRED - join key
  "to_name": "Information Tech",     // optional - display
  "weight": 0.35,                    // REQUIRED field (nullable if unknown)
}
```

**Weight Rule:**
- `weight` field is REQUIRED on every edge (can be `null`)
- If numeric → UI shows "35% of X work in Y"
- If null → UI shows "commonly linked" (no percentage)

---

## The Golden Rules

### 1. Keys Drive Traversal, Names Drive UI

```
Graph code uses: to_key, profession_key, industry_key, skill_id
UI displays: to_name, name (legacy: canonical_name)
```

**Why?** Names can change. Keys are stable. Multi-hop traversal needs stability.

### 2. Taxonomy = Nodes, Mappings = Edges

| File Type | Contains | Does NOT Contain |
|-----------|----------|------------------|
| **Taxonomy files** | key, name, description, synonyms | Weights, relationships, traversal logic |
| **Mapping files** | to_key, to_name, weight, confidence | Descriptions (use keys to look these up) |

### 3. Missing Taxonomy ≠ Broken System

A key in a mapping file without a taxonomy entry is still **TRAVERSABLE** (graph can use it).
It's just not **EXPLAINABLE** (UI can't show rich metadata).

This is acceptable. Don't panic. Backfill taxonomy when needed.

---

## File Classification

### Taxonomy Files (Nodes)

| File | Defines |
|------|---------|
| `professions.json` | Profession nodes with ISCO codes |
| `industries.json` | Industry nodes with NAICS/NACE codes |
| `skills.json` | Skill nodes with IDs and categories |
| `education.json` | Education field nodes with ISCED-F codes |
| `locations.json` | Geographic nodes |
| `languages.json` | Language nodes |
| `career_levels.json` | Career level nodes (IC1-IC6, M1-M6) |

### Mapping Files (Edges)

| File | Edge Type | Direction |
|------|-----------|-----------|
| `profession_to_industries.json` | Employment | Profession → Industry |
| `industry_to_professions.json` | Opportunity | Industry → Profession |
| `skill_profession_mappings.json` | Requirement | Profession → Skill |
| `education_to_professions.json` | Pathway | Education → Profession |
| `education_to_industries.json` | Employment | Education → Industry |

---

## Multi-Hop Traversal

Multi-hop queries chain multiple edges:

```
Person → Profession → Industry → Company
        ↓
      Skills → Target Role → Jobs
```

**For this to work:**
1. Every edge must have a `to_key` (not just a name)
2. Keys must be consistent across files
3. Taxonomy lookup is optional (for UI enrichment only)

---

## Quick Reference

### Adding a New Profession

1. Add to `professions.json` (taxonomy - optional for v1)
2. Add edges in `profession_to_industries.json` (required)
3. Add skill requirements in `skill_profession_mappings.json` (required)

### Adding a New Mapping Edge

All edges use unified `to_key`/`to_name` format:

```json
{
  "to_key": "information",
  "to_name": "Information Technology",
  "weight": 0.25
}
```

**Required:** `to_key` (stable key for traversal)
**Recommended:** `to_name` (human label for UI)
**Optional:** `weight`, `confidence`, other metadata

### CI Validation

Run validation before committing:

```bash
# Edge-level validation (to_key exists)
python scripts/validate_ontology_edges.py

# Holistic invariant validation (to_key + weight on all edges)
python scripts/validate_ontology_invariants.py

# Graph walk correctness
python scripts/graph_walk_harness.py
```

**CI Pipeline:** All three run on every PR touching `ontologies/`.

### CareerGraphService

The `CareerGraphService` (`services/career_graph_service.py`) provides graph-walk features:

```python
from services.career_graph_service import CareerGraphService

service = CareerGraphService()

# P→I: Which industries hire this profession?
industries = service.get_industries("software_developers", limit=5)

# P→I→Company: Rank companies by industry fit
companies = service.rank_companies("software_developers", company_list)

# P→I→P: What adjacent roles exist?
adjacent = service.get_adjacent_roles("software_developers", limit=5)

# Full response (all three)
response = service.get_career_graph("software_developers", companies)
```

**Response contract:** `models/career_graph_response.py`

### Finding a Key

- Professions: Look in `professions.json` under `professions.<category>.subcategories.<key>`
- Industries: Look in `industries.json` under `industries.<key>`
- Skills: Look in `skills.json` under `categories.<cat>.subcategories.<sub>.skills[].id`

---

## What NOT to Do

- **Don't** add descriptions to mapping files (that's taxonomy)
- **Don't** use names alone for edges (always include a key)
- **Don't** require taxonomy for traversal (keys are enough)
- **Don't** force perfect taxonomy ↔ mapping symmetry
- **Don't** add abstraction layers to "solve" inconsistencies

---

## See Also

- `DESIGN.md` - Authoritative design contract (TRAVERSABLE vs EXPLAINABLE)
- `coverage_report.json` - Current coverage metrics
- `scripts/graph_walk_coverage.py` - Coverage validator

---

*This document follows [Enterprise Knowledge](https://enterprise-knowledge.com/whats-the-difference-between-an-ontology-and-a-knowledge-graph/) and [graph.build](https://graph.build/resources/ontology) best practices for knowledge graph ontology design.*
