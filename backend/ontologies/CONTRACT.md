# Ontology Production Checklist

> **This is the one-page, no-BS checklist your team should follow every single time they add or change ontology data.**
> This is the thing that keeps it production-safe.

## Schema Status: FROZEN (2025-12-19)

The schema is architecturally complete. **Data enrichment only** from this point:
- ✅ Add professions, industries, edges, weights
- ❌ No new fields, no structural changes, no contract changes

---

## 1. Decide What You Are Adding

Ask one question first:

| Question | Answer | File Type |
|----------|--------|-----------|
| Is this a **thing**? | → Taxonomy (node) | `professions.json`, `industries.json`, etc. |
| Is this a **relationship**? | → Mapping (edge) | `profession_to_industries.json`, etc. |

**If you can't answer this clearly, stop.**

---

## 2. Adding a New Taxonomy Entry (Node)

Applies to any taxonomy file.

**Required:**

```json
{
  "key": "data_engineers",
  "name": "Data Engineers"
}
```

**Optional (add only if you know it):**

```json
{
  "synonyms": ["etl engineer"],
  "description": "...",
  "parent_key": "software_developers",
  "external_ids": { "isco": "2521" }
}
```

**Rules:**
- ❌ Never rename or delete keys
- ✅ Display names may change
- ✅ Missing metadata is fine
- ❌ No relationships here

---

## 3. Adding a New Mapping (Edge)

Applies to all mapping files.

**Minimum valid edge:**

```json
{
  "to_key": "information_technology",
  "weight": null
}
```

**If you know the strength:**

```json
{
  "to_key": "information_technology",
  "to_name": "Information Technology",
  "weight": 0.35
}
```

**Rules:**
- `to_key` is mandatory
- `weight` is mandatory (nullable allowed)
- ❌ Never invent new fields
- ❌ Never use names without keys

---

## 4. Weight Rules

This prevents UI + logic bugs.

| Weight Value | Meaning | UI Behavior |
|--------------|---------|-------------|
| `0.35` | Quantitative | "35% of X work in Y" |
| `null` | Qualitative | "Commonly associated with" |

**Never show % when weight is null.**

---

## 5. Career Levels (No Special Treatment)

Career levels are just nodes.

Valid mappings:
- Profession → CareerLevel
- CareerLevel → Skill
- CareerLevel → CareerLevel (progression)

Same schema. Same rules. No exceptions.

---

## 6. Before Committing (Non-Negotiable)

Run all three:

```bash
python scripts/validate_ontology_edges.py
python scripts/validate_ontology_invariants.py
python scripts/graph_walk_harness.py
```

**If any fail → do not commit.**

CI will block you anyway.

---

## 7. Golden Rule

> **If a relationship can't be expressed as `to_key` + `weight`, it doesn't belong in the ontology.**

---

## Quick Reference Card

```
┌─────────────────────────────────────────────────────────┐
│  TAXONOMY (Node)          │  MAPPING (Edge)             │
├─────────────────────────────────────────────────────────┤
│  key: required            │  to_key: required           │
│  name: required           │  weight: required (nullable)│
│  synonyms: optional       │  to_name: optional          │
│  description: optional    │  confidence: optional       │
│  external_ids: optional   │  metadata: optional         │
├─────────────────────────────────────────────────────────┤
│  ❌ No relationships      │  ❌ No descriptions         │
│  ❌ No weights            │  ❌ No new field names      │
└─────────────────────────────────────────────────────────┘
```

---

*Pin this in Slack. Print it out. Tattoo it on your arm.*
