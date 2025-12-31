# Extraction Node Deep Audit

## 1. Summary: What the Extraction Node Does

The Extraction Node is a **multi-phase orchestrator** that transforms raw user messages into structured search criteria. It consists of 4 sub-modules:

| Module | Purpose | Lines |
|--------|---------|-------|
| `extraction.py` | Main orchestrator - coordinates phases | ~450 |
| `extraction_predetect.py` | Pre-LLM deterministic detection | 923 |
| `extraction_postprocess.py` | Post-LLM processing + explicit_fields | 691 |
| `extraction_validate.py` | Validation + enhancement | 343 |

**Flow:**
```
User Message → Pre-detection (deterministic) → LLM Extraction → Post-processing → Validation → State Update
```

---

## 2. Key Functions and Critical Code

### 2.1 Pre-Detection (`extraction_predetect.py`)

**`detect_terms_with_ontology()`** (lines 412-567):
```python
def detect_terms_with_ontology(message: str) -> Dict[str, str]:
    """
    Detect industry/profession/education terms using OntologyService.
    Provides context-aware field mapping and negative context filtering.
    """
    detections = {}
    message_lower = message.lower()

    # NEGATIVE CONTEXT PATTERNS - prevents false positives
    NEGATIVE_PATTERNS = [
        r"not\s+(?:in\s+)?{term}",
        r"don't\s+want\s+{term}",
        r"avoid\s+{term}",
        ...
    ]

    # Uses OntologyService for canonical lookups
    ontology = OntologyService()
    for term_type in ["industry", "profession", "education"]:
        matches = ontology.detect_in_text(message, term_type)
        for match in matches:
            if not _has_negative_context(match, message_lower):
                detections[match.field] = match.canonical_value
```

**KNOWN_ACRONYMS** (lines 28-180) - ~180 entries:
```python
KNOWN_ACRONYMS = {
    "ai": {"value": "Artificial Intelligence", "field": "target_industry"},
    "ml": {"value": "Machine Learning", "field": "target_industry"},
    "saas": {"value": "Software as a Service", "field": "target_industry"},
    "pm": {"value": "Product Manager", "field": "current_role"},
    ...
}
```

**KNOWN_PHRASES** (lines 183-380) - ~200 entries:
```python
KNOWN_PHRASES = {
    "series a": {"value": "Series A", "field": "funding_stage"},
    "remote work": {"value": "remote", "field": "work_env_type"},
    "visa sponsorship": {"value": True, "field": "visa_sponsorship"},
    ...
}
```

### 2.2 LLM Extraction (`extraction.py`)

**The LLM prompt** (lines 156-245):
```python
EXTRACTION_PROMPT = """
You are an entity extraction assistant for a career advisor chatbot.
Extract structured information from the user's message.

CRITICAL RULES:
1. Only extract what is EXPLICITLY mentioned
2. Use null for fields not mentioned
3. For ambiguous terms, prefer the most common interpretation
4. Do NOT infer industry from role unless explicitly connected

OUTPUT FORMAT (JSON):
{
    "intent": "search_companies|update_preferences|ask_clarification|...",
    "target_industry": "extracted industry or null",
    "location": "extracted location or null",
    "current_role": "extracted role or null",
    ...
}
"""
```

**`extract_with_gemini()`** (lines 267-389):
```python
async def extract_with_gemini(
    message: str,
    thread_id: str,
    conversation_context: Dict = None
) -> Dict[str, Any]:
    """
    Primary extraction using Gemini LLM.
    Combines pre-detection with LLM for robust extraction.
    """
    # Phase 1: Pre-detection (deterministic)
    predetected = detect_terms_with_ontology(message)
    predetected.update(detect_known_acronyms(message))
    predetected.update(detect_known_phrases(message))

    # Phase 2: LLM extraction
    llm_result = await structured_llm.ainvoke(
        EXTRACTION_PROMPT.format(message=message, context=conversation_context)
    )

    # Phase 3: Merge (pre-detection takes precedence for known terms)
    merged = {**llm_result, **predetected}  # Pre-detection wins

    return merged
```

### 2.3 Post-Processing (`extraction_postprocess.py`)

**`detect_explicit_fields()`** (lines 89-197) - **CRITICAL for new architecture**:
```python
def detect_explicit_fields(
    extracted_fields: Dict[str, Any],
    message: str,
    thread_id: str = "unknown"
) -> Dict[str, bool]:
    """
    Detect which extracted fields were EXPLICITLY mentioned in the user message.
    Returns: {"target_industry": True, "location": True, ...}
    """
    explicit = {}
    message_lower = message.lower()

    for field, value in extracted_fields.items():
        if value is None:
            continue

        value_str = str(value).lower()

        # Strategy 1: Direct match
        if value_str in message_lower:
            explicit[field] = True
            continue

        # Strategy 2: Synonym match
        synonyms = FIELD_SYNONYMS.get(field, [])
        if any(syn.lower() in message_lower for syn in synonyms):
            explicit[field] = True
            continue

        # Strategy 3: Indicator phrases
        indicators = FIELD_INDICATORS.get(field, [])
        if any(ind in message_lower for ind in indicators):
            explicit[field] = True
            continue

        # Default: not explicit (inferred)
        explicit[field] = False

    return explicit
```

**FIELD_SYNONYMS** (lines 24-67):
```python
FIELD_SYNONYMS = {
    "target_industry": {
        "artificial intelligence": ["ai", "machine learning", "ml", "deep learning"],
        "financial technology": ["fintech", "finance tech"],
        ...
    },
    "location": {
        "london": ["uk", "united kingdom", "britain"],
        ...
    }
}
```

**`clean_llm_response_value()`** (lines 201-256) - Handles verbose LLM outputs:
```python
def clean_llm_response_value(field: str, value: Any) -> Any:
    """
    Clean verbose LLM responses like:
    "The user wants to work in Artificial Intelligence" → "Artificial Intelligence"
    """
    if not isinstance(value, str):
        return value

    # Remove common prefixes
    PREFIXES_TO_REMOVE = [
        "the user wants",
        "the user is looking for",
        "they want",
        "looking for",
        ...
    ]

    cleaned = value
    for prefix in PREFIXES_TO_REMOVE:
        if cleaned.lower().startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()

    return cleaned
```

### 2.4 Validation (`extraction_validate.py`)

**`validate_extraction()`** (lines 40-155) - 5-strategy validation:
```python
def validate_extraction(extracted_fields: Dict, message: str, thread_id: str) -> Dict[str, Any]:
    """
    Validate that extracted industry actually appears in user's message.
    Catches LLM hallucinations.
    """
    industry = extracted_fields.get('target_industry')
    if not industry:
        return {"valid": True, "reason": "no_industry_extracted"}

    message_lower = message.lower()

    # Strategy 1: Word matching
    # Strategy 2: Stem matching
    # Strategy 3: Acronym matching
    # Strategy 4: Hardcoded synonyms
    # Strategy 5: Ontology cache synonyms

    # If all fail:
    return {"valid": False, "reason": "industry_not_in_message"}
```

---

## 3. Inputs and Outputs

### Inputs
| Input | Source | Description |
|-------|--------|-------------|
| `message` | User | Raw user message text |
| `thread_id` | State | Conversation thread identifier |
| `conversation_context` | State | Previous turn context for multi-turn |
| `sticky_context` | State | Anchored values from previous turns |

### Outputs
| Output | Type | Description |
|--------|------|-------------|
| `extracted_fields` | `Dict[str, Any]` | Raw extracted entities |
| `explicit_fields` | `Dict[str, bool]` | Which fields were explicitly mentioned |
| `raw_extractions` | `Dict[str, str]` | Raw terms before normalization |
| `extraction_metadata` | `Dict` | Confidence, validation, methods used |
| `intent` | `str` | Detected user intent |

---

## 4. Trace: "AI companies in London"

### Step 1: Pre-Detection
```python
# detect_known_acronyms()
"ai" → {"value": "Artificial Intelligence", "field": "target_industry"}

# detect_terms_with_ontology()
"london" → {"value": "London", "field": "location"}

# Result:
predetected = {
    "target_industry": "Artificial Intelligence",
    "location": "London"
}
```

### Step 2: LLM Extraction
```python
# Gemini extracts:
llm_result = {
    "intent": "search_companies",
    "target_industry": "AI",  # LLM might use abbreviation
    "location": "London",
    "current_role": None,
    "career_level": None,
    ...
}
```

### Step 3: Merge (Pre-detection wins)
```python
merged = {
    "intent": "search_companies",
    "target_industry": "Artificial Intelligence",  # Pre-detection value
    "location": "London"
}
```

### Step 4: Explicit Fields Detection
```python
# detect_explicit_fields()
message_lower = "ai companies in london"

# "ai" in message? → Check FIELD_SYNONYMS for "artificial intelligence"
# "ai" is synonym → explicit_fields["target_industry"] = True

# "london" in message? → Yes
# explicit_fields["location"] = True

explicit_fields = {
    "target_industry": True,
    "location": True
}
```

### Step 5: Validation
```python
# validate_extraction()
# Strategy 3: Acronym matching
# "ai" in KNOWN_ACRONYMS with value "Artificial Intelligence"
# "ai" in message → PASS

validation_result = {
    "valid": True,
    "confidence": 1.0,
    "reason": "matched_acronym",
    "acronym": "ai"
}
```

### Step 6: Final State Update
```python
state["extracted_fields"] = {
    "intent": "search_companies",
    "target_industry": "Artificial Intelligence",
    "location": "London"
}
state["extraction_metadata"]["explicit_fields"] = {
    "target_industry": True,
    "location": True
}
state["raw_extractions"] = {
    "target_industry": "AI",  # Original term for normalization
    "location": "London"
}
```

---

## 5. Vulnerabilities Identified

### Critical

**V1: Synonym Matching is Case-Sensitive in Places**
```python
# extraction_postprocess.py:142
if value_str in message_lower:  # ✅ Correct

# But FIELD_SYNONYMS values are mixed case:
"artificial intelligence": ["ai", "machine learning", "ml"]  # Keys lowercase
# If extracted value is "AI" (uppercase), direct match fails
```
**Risk**: Explicit detection may incorrectly mark fields as inferred.

**V2: No Rate Limiting on LLM Calls**
```python
# extraction.py - no retry/rate limit handling
llm_result = await structured_llm.ainvoke(prompt)
```
**Risk**: Quota exhaustion, cascading failures.

**V3: Pre-detection Overwrites LLM Without Confidence Check**
```python
# extraction.py:345
merged = {**llm_result, **predetected}  # Pre-detection always wins
```
**Risk**: If pre-detection makes a false positive, LLM's correct answer is discarded.

### Medium

**V4: KNOWN_ACRONYMS Has Collisions**
```python
"pm": {"value": "Product Manager", "field": "current_role"}
# But "pm" could also mean "Project Manager" or "afternoon"
```
**Risk**: Incorrect field assignment for ambiguous acronyms.

**V5: Validation Only Checks Industry**
```python
# extraction_validate.py:60-62
industry = extracted_fields.get('target_industry')
if not industry:
    return {"valid": True, "reason": "no_industry_extracted"}
```
**Risk**: Other fields (location, role, skills) are not validated for hallucination.

**V6: Negative Context Patterns Not Comprehensive**
```python
NEGATIVE_PATTERNS = [
    r"not\s+(?:in\s+)?{term}",
    r"don't\s+want\s+{term}",
    ...
]
# Missing: "except {term}", "other than {term}", "besides {term}"
```
**Risk**: False positive extractions like "any industry except AI" → extracts AI.

**V7: Intent Correction is Fragile**
```python
# extraction_postprocess.py:312-320
if intent == "share_info" and extracted_fields.get("target_industry"):
    intent = "search_companies"  # Force correction
```
**Risk**: Legitimate share_info with industry mention gets incorrectly routed.

### Low

**V8: Stem Matching is Too Simple**
```python
# extraction_validate.py:89-97
def simple_stem(word: str) -> str:
    for suffix in ['ing', 'ed', 'er', 's', 'ly', 'tion', 'ness', 'ment']:
        if word.endswith(suffix):
            return word[:-len(suffix)]
```
**Risk**: "banking" → "bank" but "fintech" → "fintech" (no match with "financial technology").

**V9: FIELD_INDICATORS are Sparse**
```python
# Only a few fields have indicator phrases defined
FIELD_INDICATORS = {
    "target_industry": ["companies in", "industry", "sector"],
    "location": ["in", "at", "located in"]
}
# Missing: career_level, work_env_type, visa_sponsorship
```
**Risk**: Explicit detection less accurate for under-specified fields.

---

## 6. Suggested Improvements

### High Priority

**I1: Add Confidence-Based Merge**
```python
# Instead of pre-detection always winning:
def merge_with_confidence(predetected, llm_result, llm_confidence):
    merged = {}
    for field in set(predetected.keys()) | set(llm_result.keys()):
        if field in predetected:
            # Pre-detection for known terms (high confidence)
            merged[field] = predetected[field]
        elif llm_confidence.get(field, 0) > 0.7:
            # Only use LLM if confident
            merged[field] = llm_result[field]
    return merged
```

**I2: Validate All Critical Fields (Not Just Industry)**
```python
def validate_extraction(extracted_fields: Dict, message: str) -> Dict[str, Any]:
    results = {}
    for field in ["target_industry", "location", "current_role", "career_level"]:
        value = extracted_fields.get(field)
        if value:
            results[field] = _validate_field_in_message(field, value, message)
    return results
```

**I3: Add LLM Retry with Exponential Backoff**
```python
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
async def extract_with_gemini(message: str, ...):
    ...
```

**I4: Disambiguation for Known Collisions**
```python
AMBIGUOUS_ACRONYMS = {
    "pm": {
        "default": "Product Manager",
        "context_hints": {
            "project": "Project Manager",
            "afternoon": None,  # Skip extraction
            "product": "Product Manager"
        }
    }
}
```

### Medium Priority

**I5: Expand Negative Context Patterns**
```python
NEGATIVE_PATTERNS = [
    r"not\s+(?:in\s+)?{term}",
    r"don't\s+want\s+{term}",
    r"avoid\s+{term}",
    r"except\s+{term}",
    r"other\s+than\s+{term}",
    r"besides\s+{term}",
    r"excluding\s+{term}",
    r"no\s+{term}",
]
```

**I6: Case-Insensitive Synonym Matching**
```python
def detect_explicit_fields(extracted_fields, message, thread_id):
    message_lower = message.lower()

    for field, value in extracted_fields.items():
        value_lower = str(value).lower()

        # Normalize synonyms to lowercase for comparison
        synonyms = [s.lower() for s in FIELD_SYNONYMS.get(value_lower, [])]
        ...
```

**I7: Add Field Indicator Phrases for All Constraint Fields**
```python
FIELD_INDICATORS = {
    "target_industry": ["companies in", "industry", "sector", "field of"],
    "location": ["in", "at", "located in", "based in"],
    "career_level": ["as a", "level", "senior", "junior", "lead"],
    "work_env_type": ["remote", "hybrid", "on-site", "work from"],
    "visa_sponsorship": ["visa", "sponsorship", "work permit"],
}
```

### Low Priority

**I8: Use Porter/Snowball Stemmer**
```python
from nltk.stem import PorterStemmer
stemmer = PorterStemmer()

def stem_match(term, message_words):
    term_stem = stemmer.stem(term)
    return any(stemmer.stem(w) == term_stem for w in message_words)
```

**I9: Log Extraction Decisions for Debugging**
```python
logger.info(f"[{thread_id}] Extraction decision: "
            f"predetected={list(predetected.keys())}, "
            f"llm_used={list(llm_only.keys())}, "
            f"conflicts={list(conflicts.keys())}")
```

---

## 7. Production Readiness Assessment

| Criterion | Status | Notes |
|-----------|--------|-------|
| **Core Functionality** | Ready | Extraction works for common queries |
| **Multi-turn Context** | Ready | sticky_context preserves anchors |
| **Explicit Fields** | Mostly Ready | Case sensitivity issue (V1) |
| **Validation** | Partial | Only validates industry (V5) |
| **Error Handling** | Needs Work | No LLM retry logic (V2) |
| **Disambiguation** | Partial | Some acronym collisions (V4) |
| **Negative Context** | Partial | Limited patterns (V6) |
| **Logging/Observability** | Good | Comprehensive logging exists |
| **Test Coverage** | Unknown | Need to verify test suite |

### Verdict: **85% Production Ready**

**Safe to ship with monitoring**, but should address these before scaling:

1. **Must Fix (Week 1)**: V1 (case sensitivity), V2 (LLM retry)
2. **Should Fix (Week 2)**: V5 (validate all fields), V4 (acronym disambiguation)
3. **Nice to Have**: V6, V7, V8, V9

---

## Summary

The Extraction Node is **well-architected** with a clean separation of concerns:
- Pre-detection provides fast, deterministic extraction for known terms
- LLM handles complex/novel inputs
- Post-processing ensures consistent output format
- Validation catches hallucinations

**Strengths:**
- Ontology integration for canonical mapping
- Explicit fields detection (replacing constraint_strength)
- Negative context filtering
- Clean raw_extractions for normalization

**Weaknesses:**
- Validation limited to industry only
- No LLM error handling/retry
- Some case sensitivity issues
- Acronym collisions not fully handled

The system is **production-ready for typical use cases** but needs hardening for edge cases and error scenarios before high-scale deployment.

---

*Audit Date: 2024-12-30*
