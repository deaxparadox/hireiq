# Architecture Refactor Plan: Clean Separation & Knowledge Graph Readiness

**Date:** 2024-11-29
**Goal:** Make the architecture so tight that it never needs fundamental changes

---

## 1. CURRENT ARCHITECTURE PROBLEMS

### Problem 1: Extraction Node Does Normalization
```
CURRENT (WRONG):
User: "show me fintech companies"
  ↓
extraction.py: detect_known_acronyms()
  → Returns: {"target_industry": "Financial Technology"}  # CANONICAL FORM!
  ↓
LLM prompt gets hint: "Detected 'Financial Technology'"
  ↓
normalization.py receives already-normalized data
  → Does nothing meaningful
```

**Why This Is Wrong:**
- Extraction should output: `{"raw_term": "fintech", "field_hint": "industry"}`
- Normalization should convert: `"fintech" → "Financial Technology"`
- Currently, extraction bypasses normalization by returning canonical forms

### Problem 2: No Clear Data Contract Between Nodes
- `extracted_fields` contains mixed raw/canonical values
- No schema enforcement between extraction → normalization
- Normalization doesn't know what's already normalized

### Problem 3: Not Knowledge Graph Ready
- No explicit relationship tracking
- No provenance (where did this mapping come from?)
- No confidence scores per mapping
- Can't export to Neo4j/RDF without major restructuring

---

## 2. TARGET ARCHITECTURE

### Node Responsibilities (Single Responsibility Principle)

```
┌─────────────────────────────────────────────────────────────────────┐
│ EXTRACTION NODE                                                      │
│ Purpose: Detect WHAT the user mentioned (raw terms)                 │
│ Input: User message                                                  │
│ Output: {                                                            │
│   "raw_extractions": [                                               │
│     {                                                                │
│       "term": "fintech",           # Exactly as user wrote it        │
│       "type_hint": "industry",     # What type we think it is        │
│       "field_hint": "target",      # current vs target context       │
│       "position": [8, 15],         # Where in message                │
│       "confidence": 0.95           # How sure we are it's a term     │
│     }                                                                │
│   ],                                                                 │
│   "intent": "search_companies",                                      │
│   "raw_entities": {...}            # LLM-extracted raw values        │
│ }                                                                    │
│ FORBIDDEN: Any canonical/normalized values                          │
└─────────────────────────────────────────────────────────────────────┘
                                    ↓
┌─────────────────────────────────────────────────────────────────────┐
│ NORMALIZATION NODE                                                   │
│ Purpose: Convert raw terms to canonical ontology terms               │
│ Input: raw_extractions from extraction node                          │
│ Output: {                                                            │
│   "normalized_fields": {                                             │
│     "target_industry": "Financial Technology"                        │
│   },                                                                 │
│   "normalization_metadata": {                                        │
│     "target_industry": {                                             │
│       "raw_input": "fintech",                                        │
│       "canonical": "Financial Technology",                           │
│       "ontology_key": "financial_technology",                        │
│       "match_method": "synonym",                                     │
│       "confidence": 0.95,                                            │
│       "synonyms_for_search": ["fintech", "fin-tech", "finance tech"],│
│       "standard_codes": {                                            │
│         "NAICS": "5239",                                             │
│         "NACE": "64.19"                                              │
│       }                                                              │
│     }                                                                │
│   }                                                                  │
│ }                                                                    │
│ FORBIDDEN: Intent detection, context inference                      │
└─────────────────────────────────────────────────────────────────────┘
```

### Data Flow Contract

```python
# State fields with clear ownership

class ConversationState(TypedDict):
    # --- EXTRACTION NODE WRITES THESE ---
    raw_extractions: List[RawExtraction]      # Raw terms found
    extraction_metadata: Dict[str, Any]       # Intent, confidence, etc.

    # --- NORMALIZATION NODE WRITES THESE ---
    normalized_fields: Dict[str, str]         # Canonical values
    normalization_metadata: Dict[str, Any]    # Mapping provenance

    # --- NEVER MIXED ---
    # extracted_fields is DEPRECATED - use raw_extractions + normalized_fields
```

---

## 3. IMPLEMENTATION PLAN

### Phase A: Clean Extraction (extraction.py)

**Step A1: Create `detect_raw_terms()` function**
```python
@dataclass
class RawExtraction:
    """Raw term detected from user input - NOT normalized"""
    term: str                    # Exactly as user wrote it
    type_hint: str               # "industry", "profession", "education", "location"
    field_hint: str              # "current", "target", "general"
    position: Tuple[int, int]    # Start/end in original message
    detection_method: str        # "ontology_match", "llm_extraction", "pattern"
    confidence: float            # How confident we are this is a valid term

def detect_raw_terms(message: str) -> List[RawExtraction]:
    """
    Detect raw terms WITHOUT normalizing them.

    Returns the exact terms the user mentioned, with hints about what they might be.
    DOES NOT convert to canonical forms - that's normalization's job.
    """
    # Use ontology to DETECT (not normalize) - just check if term exists
    # Return raw term with type hint
```

**Step A2: Update `extract_with_gemini()` to return raw values**
```python
async def extract_with_gemini(state: ConversationState) -> ConversationState:
    """
    Extract raw values from user message.
    DOES NOT normalize - just identifies what the user mentioned.
    """
    message = state["current_message"]

    # Step 1: Detect known terms (raw, not canonical)
    raw_terms = detect_raw_terms(message)

    # Step 2: LLM extraction for everything else (raw values)
    llm_extracted = await _llm_extract_raw(message)

    # Step 3: Merge and return RAW extractions
    return {
        **state,
        "raw_extractions": raw_terms + llm_extracted,
        "extraction_metadata": {
            "intent": llm_extracted["intent"],
            "confidence": llm_extracted["confidence"],
            "timestamp": datetime.now().isoformat()
        }
    }
```

### Phase B: Clean Normalization (normalization.py)

**Step B1: Add `normalize_raw_extractions()` function**
```python
async def normalize_raw_extractions(
    raw_extractions: List[RawExtraction],
    context: Dict[str, Any]
) -> Tuple[Dict[str, str], Dict[str, Any]]:
    """
    Normalize raw extractions to canonical ontology terms.

    This is the ONLY place where raw terms become canonical.

    Returns:
        normalized_fields: {"target_industry": "Financial Technology"}
        normalization_metadata: Full provenance for each field
    """
    normalized = {}
    metadata = {}

    for extraction in raw_extractions:
        # Get the canonical form from OntologyService
        canonical, norm_meta = ontology.normalize_term(
            extraction.term,
            extraction.type_hint
        )

        # Determine state field based on field_hint
        field_name = _determine_field_name(extraction.type_hint, extraction.field_hint)

        normalized[field_name] = canonical
        metadata[field_name] = {
            "raw_input": extraction.term,
            "canonical": canonical,
            "match_method": norm_meta["method"],
            "confidence": norm_meta["confidence"],
            "synonyms_for_search": norm_meta.get("synonyms", []),
            "ontology_key": norm_meta.get("key"),
            "standard_codes": _get_standard_codes(norm_meta.get("key"))
        }

    return normalized, metadata
```

### Phase C: State Schema Update (state.py)

**Step C1: Add new state fields**
```python
class ConversationState(TypedDict):
    # ... existing fields ...

    # NEW: Raw extractions from extraction node
    raw_extractions: List[Dict[str, Any]]

    # EXISTING but with clearer purpose:
    normalized_fields: Dict[str, Any]      # Canonical values only
    normalization_metadata: Dict[str, Any]  # Full provenance

    # DEPRECATED (keep for backwards compat, but don't use):
    extracted_fields: Dict[str, Any]  # Old mixed raw/canonical
```

### Phase D: Knowledge Graph Preparation

**Step D1: Add relationship tracking to normalization_metadata**
```python
normalization_metadata = {
    "target_industry": {
        "raw_input": "fintech",
        "canonical": "Financial Technology",

        # NEW: Relationship data for knowledge graph
        "relationships": [
            {
                "type": "REQUIRES_SKILL",
                "target": "Python",
                "weight": 0.85,
                "source": "profession_to_industry.json"
            },
            {
                "type": "COMMON_ROLE",
                "target": "Software Engineer",
                "weight": 0.90,
                "source": "industry_to_profession.json"
            }
        ],

        # NEW: Standard codes for interoperability
        "standard_codes": {
            "NAICS": "5239",
            "NACE": "64.19",
            "ISIC": "6419"
        },

        # NEW: Provenance for auditing
        "provenance": {
            "ontology_version": "4.0.0",
            "mapping_source": "industries.json",
            "last_validated": "2024-11-29"
        }
    }
}
```

---

## 4. FILES TO MODIFY

### extraction.py Changes:
1. Create `RawExtraction` dataclass
2. Create `detect_raw_terms()` - detection only, no normalization
3. Update `detect_known_acronyms()` → rename to `detect_raw_ontology_terms()`
4. Remove all canonical form returns from extraction
5. Update `extract_with_gemini()` to use raw extractions

### normalization.py Changes:
1. Create `normalize_raw_extractions()` function
2. Add relationship tracking during normalization
3. Add standard code lookup (NAICS, NACE, ISCO)
4. Add full provenance metadata

### ontology_cache.py Changes:
1. Add `detect_term()` method - returns bool + type hint (no canonical)
2. Add `get_standard_codes()` method for interoperability
3. Add relationship lookup methods for knowledge graph

### state.py Changes:
1. Add `raw_extractions` field
2. Deprecate `extracted_fields` (keep for compat)
3. Document field ownership (which node writes which fields)

---

## 5. TESTING CHECKLIST

### Separation of Concerns Tests:
```python
def test_extraction_returns_only_raw_terms():
    result = await extract_with_gemini(state)
    # Should contain raw "fintech", NOT "Financial Technology"
    assert result["raw_extractions"][0]["term"] == "fintech"
    assert "Financial Technology" not in str(result["raw_extractions"])

def test_normalization_converts_to_canonical():
    raw = [RawExtraction(term="fintech", type_hint="industry", ...)]
    normalized, meta = await normalize_raw_extractions(raw, {})
    assert normalized["target_industry"] == "Financial Technology"
    assert meta["target_industry"]["raw_input"] == "fintech"

def test_extraction_node_never_calls_normalize():
    # Ensure extraction.py doesn't import normalize functions
    import extraction
    assert not hasattr(extraction, 'normalize_term')
```

### Knowledge Graph Readiness Tests:
```python
def test_normalization_includes_relationships():
    result = await normalize_fields(state)
    meta = result["normalization_metadata"]["target_industry"]
    assert "relationships" in meta
    assert len(meta["relationships"]) > 0

def test_normalization_includes_standard_codes():
    result = await normalize_fields(state)
    meta = result["normalization_metadata"]["target_industry"]
    assert "NAICS" in meta["standard_codes"]
```

---

## 6. MIGRATION STRATEGY

### Phase 1: Add New (Non-Breaking)
1. Add `raw_extractions` field to state
2. Add `detect_raw_terms()` alongside existing `detect_known_acronyms()`
3. Add relationship tracking to normalization (additive)

### Phase 2: Dual-Write
1. Extraction writes to BOTH `extracted_fields` (legacy) and `raw_extractions` (new)
2. Normalization reads from BOTH, preferring `raw_extractions`
3. Log warnings when using legacy path

### Phase 3: Deprecate Old
1. Stop writing to `extracted_fields` in extraction
2. Normalization only reads from `raw_extractions`
3. Keep `extracted_fields` for backwards compat (read-only)

### Phase 4: Remove Legacy
1. Remove `extracted_fields` from state
2. Remove `detect_known_acronyms()` (replaced by `detect_raw_terms()`)
3. Clean up all legacy code paths

---

## 7. KNOWLEDGE GRAPH EXPORT FORMAT

When ready to export to Neo4j:

```cypher
// Node: Industry
CREATE (i:Industry {
  canonical_name: "Financial Technology",
  key: "financial_technology",
  naics_code: "5239",
  nace_code: "64.19",
  synonyms: ["fintech", "fin-tech", "finance tech"]
})

// Relationship: Industry requires skill
CREATE (i)-[:REQUIRES_SKILL {weight: 0.85, source: "profession_to_industry.json"}]->(s:Skill {name: "Python"})

// Relationship: Industry has common role
CREATE (i)-[:COMMON_ROLE {weight: 0.90}]->(r:Profession {name: "Software Engineer"})
```

---

## 8. SUCCESS CRITERIA

This refactor is complete when:

1. **Extraction node outputs ONLY raw terms** - no canonical forms
2. **Normalization node is the ONLY place** canonical forms are created
3. **State has clear field ownership** - documented which node writes which fields
4. **Relationships are tracked** during normalization
5. **Standard codes (NAICS, NACE)** are included in metadata
6. **Tests pass** for separation of concerns
7. **Knowledge graph export** is possible from normalization_metadata

---

## 9. ESTIMATED EFFORT

| Task | Hours | Risk |
|------|-------|------|
| Phase A: Clean Extraction | 4h | Medium |
| Phase B: Clean Normalization | 4h | Medium |
| Phase C: State Schema Update | 2h | Low |
| Phase D: Knowledge Graph Prep | 3h | Low |
| Testing | 3h | Low |
| Migration (Dual-Write) | 2h | Medium |
| **Total** | **18h** | - |

---

## 10. NOTES

- Keep KNOWN_PHRASES/KNOWN_ACRONYMS as fallback during migration
- OntologyService already has most capabilities needed
- Main work is restructuring data flow, not new functionality
- This is a refactor, not a rewrite - preserve existing behavior
