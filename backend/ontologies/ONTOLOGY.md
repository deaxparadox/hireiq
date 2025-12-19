# Ontology System Overview

**Version:** 1.0.0
**Last Updated:** 2025-12-19
**Audience:** Junior engineers, new team members

---

## Core Concepts

| Concept | Definition | Example |
|---------|------------|---------|
| **Taxonomy** | Nouns - things that exist | "Software Engineer", "Finance Industry", "Python" |
| **Mapping** | Edges - connections between things | "Software Engineer → Information Industry" |
| **Key** | Stable identifier for traversal | `software_engineer`, `information`, `SK001` |
| **Name** | Human-readable label for UI | "Software Engineer", "Information Technology" |

---

## The Golden Rules

### 1. Keys Drive Traversal, Names Drive UI

```
Graph code uses: profession_key, industry_key, skill_id
UI displays: canonical_name, skill_name
```

**Why?** Names can change. Keys are stable. Multi-hop traversal needs stability.

### 2. Taxonomy = Nodes, Mappings = Edges

| File Type | Contains | Does NOT Contain |
|-----------|----------|------------------|
| **Taxonomy files** | key, canonical_name, description, synonyms | Weights, relationships, traversal logic |
| **Mapping files** | from_key → to_key, weight, confidence | Descriptions, canonical_names (use keys to look these up) |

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

Run edge validation before committing:
```bash
python scripts/validate_ontology_edges.py
```

This ensures every edge has `to_key`.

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
