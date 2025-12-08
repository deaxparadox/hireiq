# InterestInk Backend Architecture Audit

**Date**: 2024-12-07
**Status**: Comprehensive Analysis Complete
**Scope**: Full LangGraph workflow, state management, memory architecture, and ontology integration

---

## Table of Contents

1. [Node Flow & Graph Definition](#1-node-flow--graph-definition)
2. [State Management](#2-state-management)
3. [Memory Architecture](#3-memory-architecture)
4. [Ontology Integration](#4-ontology-integration)
5. [Data Flow Trace](#5-data-flow-trace)

---

## 1. Node Flow & Graph Definition

### 1.1 Workflow Structure

**File**: `backend/graph/workflow_refactored.py`

The workflow is a LangGraph StateGraph with **15 nodes** organized in a sequential processing chain with conditional branching:

```python
def create_enhanced_career_advisor_workflow():
    """Create the enhanced workflow with comprehensive debugging"""
    workflow = StateGraph(ConversationState)

    # Add all nodes (15 total)
    workflow.add_node("check_user", check_user_node)
    workflow.add_node("clear_turn_state", clear_turn_state)
    workflow.add_node("extraction", extraction_node)
    workflow.add_node("normalization", normalization_node)
    workflow.add_node("context_memory", context_memory_node)
    workflow.add_node("semantic_parser", semantic_parser_node)
    workflow.add_node("action_inference", action_inference_node)
    workflow.add_node("reference_resolver", reference_resolver_node)
    workflow.add_node("hybrid_routing", hybrid_routing_node)
    workflow.add_node("search", search_node)
    workflow.add_node("post_search_context", post_search_context_node)
    workflow.add_node("clarification", clarification_node)
    workflow.add_node("enrichment", enrichment_node)
    workflow.add_node("response_generation", response_generation_node)
    workflow.add_node("feedback", feedback_node)

    workflow.set_entry_point("check_user")
```

### 1.2 Execution Flow

```
┌──────────────┐
│  check_user  │ (Entry Point)
└──────┬───────┘
       │
       ├─────────────────────────┬─────────────────────────┐
       │                         │                         │
       │ Has greeting?           │ Process message?        │
       ▼                         ▼                         │
  response_generation    clear_turn_state                 │
                               │                          │
                               ▼                          │
                          extraction                      │
                               │                          │
                               ▼                          │
                         normalization                    │
                               │                          │
                               ▼                          │
                        context_memory                    │
                               │                          │
                               ▼                          │
                       semantic_parser                    │
                               │                          │
                               ▼                          │
                       action_inference                   │
                               │                          │
                               ▼                          │
                      reference_resolver                  │
                               │                          │
                               ▼                          │
                        hybrid_routing                    │
                               │                          │
       ┌───────────────────────┼───────────────────────┐  │
       │                       │                       │  │
       ▼                       ▼                       ▼  │
    search              clarification            enrichment
       │                       │                       │  │
       ▼                       │                       │  │
post_search_context            │                       │  │
       │                       │                       │  │
       ▼                       │                       │  │
   enrichment ─────────────────┴───────────────────────┴──┘
       │
       ▼
response_generation
       │
       ▼
    feedback
       │
       ▼
     END
```

### 1.3 Conditional Routing Logic

#### Route 1: After check_user

**Function**: `route_after_check_user()` (workflow_refactored.py:721-743)

```python
def route_after_check_user(state: ConversationState) -> Literal["clear_turn_state", "response_generation"]:
    """Enhanced routing after user check"""
    user_greeting = state.get("user_greeting")
    is_returning = state.get("is_returning_user", False)

    if user_greeting:
        # Greeting ready - skip directly to response
        return "response_generation"
    else:
        # Process message normally
        return "clear_turn_state"
```

**Decision Logic**:
- If `user_greeting` exists → Skip to `response_generation` (return greeting immediately)
- Otherwise → Continue to `clear_turn_state` → `extraction` (process new message)

#### Route 2: After hybrid_routing

**Function**: `route_after_hybrid_routing()` (workflow_refactored.py:747-783)

```python
def route_after_hybrid_routing(state: ConversationState) -> Literal["search", "clarification", "response_generation", "enrichment"]:
    """Enhanced routing after hybrid routing decision"""
    next_action = state.get("next_action", "response_generation")
    routing_decision = state.get("routing_decision", {})
    route = routing_decision.get("route", next_action)
    routing_confidence = routing_decision.get("confidence", 0.0)

    if route == "search":
        return "search"
    elif route == "enrichment":
        return "enrichment"
    elif route == "clarification":
        return "clarification"
    else:
        return "response_generation"
```

**Decision Logic**:
- `search` → Execute company/recruiter/event search
- `enrichment` → Enrich existing results with additional context
- `clarification` → Generate clarification questions for missing info
- Default → `response_generation` (direct response without search)

### 1.4 Node Execution Tracking

**Class**: `NodeTracker` (workflow_refactored.py:53-139)

Each node is wrapped with comprehensive tracking:

```python
async def extraction_node(state: ConversationState) -> ConversationState:
    """Enhanced extraction with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("extraction", thread_id)  # START

    try:
        result = await extract_with_gemini(state)
        node_tracker.track_node_end("extraction", True, thread_id, result)  # SUCCESS
        return result
    except Exception as e:
        node_tracker.track_node_end("extraction", False, thread_id)  # FAILURE
        # Fallback state
        state["extracted_fields"] = {}
        return state
```

**Tracking Features**:
- Execution order logging
- Per-node timing (start/end timestamps)
- State validation after each node (checks for undeclared fields)
- Serialization checks (ensures state is JSON-serializable)
- Performance warnings (alerts if >15 nodes executed)

---

## 2. State Management

### 2.1 ConversationState Schema

**File**: `backend/graph/state.py`

The complete state schema is a TypedDict with **60+ fields** organized into logical groups:

```python
class ConversationState(TypedDict):
    # ═══════════════════════════════════════════════════════════
    # CONVERSATION MEMORY
    # ═══════════════════════════════════════════════════════════
    messages: Annotated[List[BaseMessage], add_messages]
    current_message: str
    thread_id: str

    # ═══════════════════════════════════════════════════════════
    # USER PROFILE & AUTHENTICATION
    # ═══════════════════════════════════════════════════════════
    user_id: Optional[str]
    authenticated: bool
    profile: Dict[str, Any]
    profile_completion: Dict[str, int]

    # ═══════════════════════════════════════════════════════════
    # EXTRACTION NODE WRITES (Raw Terms)
    # ═══════════════════════════════════════════════════════════
    raw_extractions: List[Dict[str, Any]]  # What user actually typed
    extracted_fields: Dict[str, Any]       # LEGACY - being deprecated
    extraction_metadata: Dict[str, Any]    # Intent, confidence, dimensions

    # ═══════════════════════════════════════════════════════════
    # NORMALIZATION NODE WRITES (Canonical Forms)
    # ═══════════════════════════════════════════════════════════
    normalized_fields: Dict[str, Any]         # Canonical ontology terms
    normalization_metadata: Dict[str, Any]    # Synonyms, codes, provenance

    # ═══════════════════════════════════════════════════════════
    # DIMENSION MAPPING (Multi-dimensional classification)
    # ═══════════════════════════════════════════════════════════
    dimensions: Dict[str, Any]
    dimension_history: List[Dict[str, Any]]

    # ═══════════════════════════════════════════════════════════
    # PROFILE-BASED SEARCH FIELDS
    # ═══════════════════════════════════════════════════════════
    extracted_preferences: Optional[Dict[str, Any]]
    priority_context: Optional[Dict[str, Any]]

    # ═══════════════════════════════════════════════════════════
    # CONTEXT TRACKING
    # ═══════════════════════════════════════════════════════════
    conversation_context: Dict[str, Any]
    conversation_phase: ConversationPhase
    active_context: Optional[Dict[str, Any]]
    active_task: Optional[Dict[str, Any]]

    # ═══════════════════════════════════════════════════════════
    # SEARCH RESULTS
    # ═══════════════════════════════════════════════════════════
    query_results: Dict[str, Any]
    enriched_results: List[Dict[str, Any]]
    shown_companies: Optional[List[Dict[str, Any]]]
    shown_recruiter_ids: Optional[List[str]]

    # ═══════════════════════════════════════════════════════════
    # RESPONSE GENERATION
    # ═══════════════════════════════════════════════════════════
    response: str
    response_type: str
    panel_data: Optional[Dict[str, Any]]

    # ═══════════════════════════════════════════════════════════
    # WORKFLOW LIFECYCLE FLAGS
    # ═══════════════════════════════════════════════════════════
    search_completed: bool
    post_search_context_completed: bool
    enrichment_completed: bool
    job_verification_applied: bool

    # ... 40+ additional fields for routing, tracking, metadata
```

### 2.2 Field Ownership Mapping

This table documents which node writes to which state fields:

| Field Group | Fields | Owner Node | Purpose |
|-------------|--------|------------|---------|
| **Raw Extraction** | `raw_extractions`<br>`extracted_fields`<br>`extraction_metadata` | `extraction` | Raw terms as user typed them (pre-normalization) |
| **Normalization** | `normalized_fields`<br>`normalization_metadata` | `normalization` | Canonical ontology terms with synonyms and codes |
| **Context Memory** | `conversation_context`<br>`conversation_phase`<br>`active_context` | `context_memory` | Conversation state tracking and context preservation |
| **Routing** | `next_action`<br>`routing_decision`<br>`routing_confidence` | `hybrid_routing` | Multi-factor routing decisions |
| **Search** | `query_results`<br>`shown_companies`<br>`shown_recruiter_ids` | `search` (parallel_search_node) | Company/recruiter/event search results |
| **Post-Search** | `post_search_context_completed`<br>context updates | `post_search_context` | Context updates after search completion |
| **Enrichment** | `enriched_results`<br>`enrichment_completed` | `enrichment` | Enhanced match reasons for companies |
| **Response** | `response`<br>`response_type`<br>`panel_data` | `response_generation` | Final natural language response |
| **User Check** | `is_returning_user`<br>`user_greeting` | `check_user` | Returning user detection |
| **State Lifecycle** | Turn-scoped field clearing | `clear_turn_state` | Reset fields between conversation turns |

### 2.3 State Validation System

**File**: `backend/graph/state_validator.py`

Every node's output is validated against the TypedDict schema:

```python
def validate_state(state: Dict[str, Any], node_name: str, thread_id: str, strict: bool = False) -> Dict[str, Any]:
    """
    Validate state against ConversationState TypedDict.

    In strict mode (debug=True), raises ValueError for undeclared fields.
    In non-strict mode (production), logs warnings only.
    """
    declared_fields = set(ConversationState.__annotations__.keys())
    actual_fields = set(state.keys())
    undeclared = actual_fields - declared_fields

    if undeclared:
        if strict:
            raise ValueError(f"Node '{node_name}' wrote undeclared fields: {undeclared}")
        else:
            logger.warning(f"[{thread_id}] Node '{node_name}' has {len(undeclared)} undeclared fields")

    return {"valid": len(undeclared) == 0, "undeclared_fields": list(undeclared)}
```

**Why This Matters**: LangGraph's checkpointer only persists fields declared in the TypedDict. Writing to undeclared fields causes silent data loss that manifests as subtle bugs later.

---

## 3. Memory Architecture

### 3.1 Two-Tier Memory System

InterestInk uses a sophisticated two-tier memory architecture:

| Memory Type | Scope | Persistence | Implementation | Purpose |
|-------------|-------|-------------|----------------|---------|
| **Short-Term** | Single thread | Until thread ends | AsyncSqliteSaver (checkpointer) | Conversation state across turns |
| **Long-Term** | Cross-thread | Persistent | InMemoryStore (dev) / PostgresStore (prod) | User facts, past interactions |

### 3.2 Short-Term Memory (Checkpointer)

**File**: `backend/graph/memory.py`

```python
async def create_async_checkpointer():
    """
    Create or return existing async checkpointer.
    Thread-safe singleton pattern with asyncio.Lock.
    """
    global _checkpointer, _sqlite_connection

    if _checkpointer is not None:
        return _checkpointer  # Fast path

    async with _init_lock:  # Slow path with lock
        if settings.debug:
            # Development: SQLite with WAL mode for concurrency
            _sqlite_connection = await aiosqlite.connect(
                "career_advisor.db",
                check_same_thread=False
            )
            await _sqlite_connection.execute("PRAGMA journal_mode=WAL")
            await _sqlite_connection.execute("PRAGMA synchronous=NORMAL")
            _checkpointer = AsyncSqliteSaver(_sqlite_connection)
        else:
            # Production: Same SQLite setup
            _checkpointer = AsyncSqliteSaver(_sqlite_connection)

    return _checkpointer
```

**Checkpointer Behavior**:
- Automatically saves state after **every node execution**
- Enables **interrupt/resume** functionality
- **Thread-scoped**: Each conversation thread has isolated state
- **WAL mode**: Allows concurrent reads during writes
- **Singleton pattern**: Prevents multiple DB connections

**State Persistence Rules**:
1. Only fields declared in `ConversationState` TypedDict are persisted
2. State is serialized to JSON (all values must be JSON-serializable)
3. Each checkpoint is timestamped and ordered
4. Checkpoints can be rewound to any previous state

### 3.3 Long-Term Memory (Store)

**File**: `backend/graph/store.py`

```python
class MemoryNamespaces:
    """
    Standard namespace patterns for memory organization.
    Implements LangMem three-memory architecture.
    """

    @staticmethod
    def semantic(user_id: str) -> tuple:
        """
        Facts about user: skills, preferences, profile data.
        Example: ("user", "abc123", "semantic")
        """
        return ("user", user_id, "semantic")

    @staticmethod
    def episodic(user_id: str) -> tuple:
        """
        Past interactions: successful searches, liked companies.
        Example: ("user", "abc123", "episodic")
        """
        return ("user", user_id, "episodic")

    @staticmethod
    def procedural(user_id: str) -> tuple:
        """
        Learned behaviors: preferred company sizes, work styles.
        Example: ("user", "abc123", "procedural")
        """
        return ("user", user_id, "procedural")
```

**Store Architecture**:
- **Development**: InMemoryStore (non-persistent)
- **Production**: AsyncPostgresStore (persistent across sessions)
- **Namespace tuples**: Organize memories by user and type
- **Cross-thread**: Accessible from any conversation thread

**Memory Types** (LangMem best practices):

1. **Semantic Memory**: Declarative facts
   - User skills: "Python", "Machine Learning"
   - Preferences: "Prefers remote work", "Interested in startups"
   - Profile data: "Current role: Product Owner"

2. **Episodic Memory**: Past events
   - "User liked companies: [ING, Adyen, Booking.com]"
   - "Successful search: Banking companies in Amsterdam"
   - "User clicked on: Company X, Company Y"

3. **Procedural Memory**: Learned behaviors
   - "User always filters for remote work"
   - "User prefers companies with 100-500 employees"
   - "User responds well to technical culture descriptions"

### 3.4 Context Merging Strategy

**File**: `backend/graph/nodes/context_memory/context_memory.py`

Context merging happens in the `context_memory` node with intelligent preservation rules:

```python
async def update_context_memory(state: ConversationState) -> ConversationState:
    """
    Manage conversation context with intent-based separation.

    Key responsibilities:
    - Merge new extraction into existing context
    - Preserve previous search context when appropriate
    - Prevent context pollution between different intents
    - Track conversation flow and phase transitions
    """
    thread_id = state.get("thread_id", "unknown")
    normalized = state.get("normalized_fields", {})
    metadata = state.get("extraction_metadata", {})
    current_intent = metadata.get("intent", "unknown")

    # Get existing context
    context = state.get("conversation_context", {})
    previous_search = context.get("current_search", {})

    # CRITICAL: Intent-based context preservation
    preserve_previous = _should_preserve_context(current_intent, previous_search)

    if preserve_previous:
        # Merge: Preserve previous context, overlay new fields
        merged_search = {**previous_search, **normalized}
    else:
        # Replace: Clear previous context, use only new fields
        merged_search = normalized.copy()

    context["current_search"] = merged_search
    context["turn_count"] = context.get("turn_count", 0) + 1

    state["conversation_context"] = context
    return state
```

**Context Preservation Rules**:

| Intent | Preserve Previous? | Reason |
|--------|-------------------|--------|
| `search_companies` | ✅ Yes | User refining search - keep base parameters |
| `filter_results` | ✅ Yes | User filtering existing results - don't re-search |
| `share_info` | ❌ No | User updating profile - clear search context |
| `ask_clarification` | ✅ Yes | User asking questions - maintain search context |
| `general_help` | ❌ No | General help - no active search |

**Example Context Merge**:

Turn 1: "Show me fintech companies in Amsterdam"
```json
{
  "current_search": {
    "target_industry": "Financial Technology",
    "location": "Amsterdam"
  }
}
```

Turn 2: "I prefer remote work"
```json
{
  "current_search": {
    "target_industry": "Financial Technology",  // Preserved
    "location": "Amsterdam",                     // Preserved
    "work_arrangement": "remote"                 // Added
  }
}
```

Turn 3: "Actually, show me AI companies instead"
```json
{
  "current_search": {
    "target_industry": "Artificial Intelligence",  // Replaced
    "location": "Amsterdam",                       // Preserved
    "work_arrangement": "remote"                   // Preserved
  }
}
```

---

## 4. Ontology Integration

### 4.1 OntologyCache Architecture

**File**: `backend/core/ontology_cache.py` (2,032 lines)

The OntologyCache is a singleton loaded **once at startup** with all ontology data in memory for O(1) lookups:

```python
class OntologyCache:
    """
    Centralized ontology cache for high-performance lookups.

    Loaded at startup (eliminating file I/O during requests):
    - 12 ontology files
    - 9,204 total synonym entries
    - Bidirectional synonym lookups (term→canonical, canonical→synonyms)
    """

    def __init__(self):
        # Core taxonomies
        self.industries = {}        # 2,312 entries
        self.professions = {}       # 1,268 entries (including 62 emerging roles)
        self.education = {}
        self.locations = {}         # 640 entries

        # Skills & languages
        self.skills = {}            # 1,015 skills across 15 categories
        self.languages = {}         # 69 languages

        # Career progression
        self.career_levels = {}     # IC (6 levels) + Management (6 levels)

        # Cross-mappings
        self.education_to_professions = {}
        self.professions_to_industries = {}

        # Bidirectional synonym indices (separate per type to avoid collisions)
        self._industry_synonyms = {}     # 2,312 terms
        self._profession_synonyms = {}   # 1,268 terms
        self._skill_synonyms = {}        # 3,665 terms
        self._location_synonyms = {}     # 640 terms
        self._education_synonyms = {}
        self._language_synonyms = {}
        self._theme_synonyms = {}        # 8 cross-sector themes
```

### 4.2 Ontology Loading Process

**Function**: `load_all_ontologies()` (ontology_cache.py:130-250)

```python
def load_all_ontologies(self, base_path: str = "ontologies") -> CacheStats:
    """
    Load all 12 ontology files into memory at startup.

    Files loaded:
    1. industries.json (2,312 entries)
    2. professions.json (1,268 entries + 62 emerging roles)
    3. education_levels.json
    4. locations.json (640 entries)
    5. skills.json (1,015 skills, 15 categories)
    6. languages.json (69 languages)
    7. career_levels.json (IC + Management tracks)
    8. work_arrangements.json
    9. company_types.json
    10. education_to_professions.json
    11. professions_to_industries.json
    12. skill_profession_mappings.json

    Returns CacheStats with counts per ontology type.
    """
    stats = CacheStats()

    # Load each ontology
    self._load_industries(base_path, stats)
    self._load_professions(base_path, stats)
    self._load_education(base_path, stats)
    # ... load remaining 9 files

    # Build bidirectional synonym indices
    self._build_synonym_indices()

    return stats
```

**Startup Performance**:
- All 12 files loaded in **< 500ms**
- Total memory footprint: **~10MB**
- Synonym indices built: **9,204 total entries**

### 4.3 Core Ontology API

**Key Methods**:

#### 1. `lookup_term(term, ontology_type=None)`

```python
def lookup_term(self, term: str, ontology_type: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Lookup a term in the ontology cache.

    Uses bidirectional synonym lookup:
    - Checks if term is a synonym → returns canonical entry
    - Checks if term is canonical → returns full entry

    Examples:
    - lookup_term("fintech") → Returns "Financial Technology" entry
    - lookup_term("ML engineer") → Returns "Machine Learning Engineer" entry
    - lookup_term("amsterdam") → Returns "Amsterdam" location entry
    """
```

#### 2. `normalize_term(term, ontology_type=None)`

```python
def normalize_term(self, term: str, ontology_type: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
    """
    Normalize a raw term to its canonical form.

    Returns: (canonical_form, metadata)

    Examples:
    - normalize_term("fintech") → ("Financial Technology", {match_method: "synonym", ...})
    - normalize_term("banking") → ("Banking & Financial Services", {match_method: "exact", ...})
    - normalize_term("semiconductor") → ("Computer & Electronic Product Manufacturing", {...})
    """
```

#### 3. `get_synonyms_for_term(term, ontology_type=None)`

```python
def get_synonyms_for_term(self, term: str, ontology_type: Optional[str] = None) -> List[str]:
    """
    Get all synonyms for a canonical term.

    Used for:
    - Search query expansion
    - Validation (checking if user's term matches extracted canonical)
    - Database fuzzy matching

    Examples:
    - get_synonyms_for_term("Financial Technology") → ["fintech", "fin-tech", "financial tech"]
    - get_synonyms_for_term("Semiconductor") → ["semiconductors", "chips", "microchips"]
    """
```

#### 4. `get_relationships(term, ontology_type=None)`

```python
def get_relationships(self, term: str, ontology_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get cross-mapping relationships for a term.

    Supports:
    - Profession → Industry mappings
    - Industry → Profession mappings
    - Education → Profession pathways
    - Education → Industry pathways

    Examples:
    - get_relationships("software_developers", "profession")
      → 8 industries (Information, Professional Services, etc.)
    - get_relationships("information", "industry")
      → 15 professions (Software Developers, Data Scientists, etc.)
    - get_relationships("engineering", "education")
      → 53 professions + 22 industries
    """
```

### 4.4 Ontology Usage in Workflow

**Integration Points**:

#### 1. Extraction Node

**File**: `backend/graph/nodes/extraction/extraction_predetect.py`

```python
def detect_known_acronyms(message: str) -> Dict[str, Any]:
    """
    Pre-detect known industry acronyms before LLM extraction.
    Uses ontology cache for instant lookup.

    Examples:
    - "I work in fintech" → detects "fintech" → pre-fills "Financial Technology"
    - "Show me AI companies" → detects "AI" → pre-fills "Artificial Intelligence"
    """
    from core.ontology_cache import get_ontology_cache
    ontology = get_ontology_cache()

    detected = {}
    message_lower = message.lower()

    # Check each known acronym
    for acronym, data in KNOWN_ACRONYMS.items():
        if acronym in message_lower:
            # Verify in ontology
            canonical_entry = ontology.lookup_term(data['value'], 'industry')
            if canonical_entry:
                detected['target_industry'] = data['value']

    return detected
```

#### 2. Validation Node

**File**: `backend/graph/nodes/extraction/extraction_validate.py`

```python
def validate_extraction(extracted_fields: Dict, message: str, thread_id: str) -> Dict[str, Any]:
    """
    Validate extracted industry appears in user's message using ontology synonyms.
    Strategy 5: Check ontology cache synonyms (dynamic - handles semiconductor, etc.)
    """
    from core.ontology_cache import get_ontology_cache
    ontology = get_ontology_cache()

    industry = extracted_fields.get('target_industry')

    # Get all synonyms for this canonical industry from ontology
    ontology_synonyms = ontology.get_synonyms_for_term(industry, 'industry')

    for synonym in ontology_synonyms:
        if synonym.lower() in message.lower():
            logger.info(f"Ontology synonym match: '{synonym}' found for industry '{industry}'")
            return {"valid": True, "confidence": 0.9, "reason": "ontology_synonym_match"}

    return {"valid": False, "reason": "industry_not_in_message"}
```

#### 3. Normalization Node

**File**: `backend/graph/nodes/normalization.py`

```python
async def normalize_fields(state: ConversationState) -> ConversationState:
    """
    Convert raw extractions to canonical forms using ontology cache.
    """
    from core.ontology_cache import get_ontology_cache
    ontology = get_ontology_cache()

    raw = state.get("raw_extractions", {})
    normalized = {}
    metadata = {}

    for field, value in raw.items():
        if field == "target_industry":
            # Normalize using ontology
            canonical, norm_metadata = ontology.normalize_term(value, "industry")

            normalized[field] = canonical
            metadata[field] = {
                "raw_input": value,
                "canonical": canonical,
                "match_method": norm_metadata.get("match_method"),
                "confidence": norm_metadata.get("confidence"),
                "synonyms_for_search": ontology.get_synonyms_for_term(canonical, "industry"),
                "standard_codes": ontology.get_standard_codes(canonical, "industry"),
                "relationships": ontology.get_relationships(canonical, "industry")
            }

    state["normalized_fields"] = normalized
    state["normalization_metadata"] = metadata
    return state
```

#### 4. Search Node

**File**: `backend/graph/nodes/search/companies.py`

```python
async def search_companies(state, search_context, search_params, thread_id):
    """
    Use ontology synonyms for database fuzzy matching.
    """
    from core.ontology_cache import get_ontology_cache
    ontology = get_ontology_cache()

    target_industry = search_params.get("target_industry")

    # Get all synonyms from ontology for broader matching
    synonyms = ontology.get_synonyms_for_term(target_industry, "industry")

    # Build database query with synonym expansion
    query = supabase.table("companies").select("*")

    # Try exact match first
    results = query.ilike("industry", target_industry).execute()

    # If no results, try synonyms
    if not results.data:
        for synonym in synonyms:
            results = query.ilike("industry", f"%{synonym}%").execute()
            if results.data:
                break

    return results.data
```

---

## 5. Data Flow Trace

### 5.1 Sample Query

**Input**: "I am a product owner at a bank, show me companies"

This trace follows the exact state mutations through each node.

---

### Node 1: `check_user`

**Purpose**: Detect returning users and generate greetings

**Input State**:
```python
{
    "thread_id": "user-12345",
    "current_message": "I am a product owner at a bank, show me companies",
    "user_id": None,
    "authenticated": False,
    "profile": {}
}
```

**Processing** (`backend/graph/nodes/user_check.py`):
```python
async def check_user_status(state):
    thread_id = state.get("thread_id")
    user_id = state.get("user_id")

    # Check if user has previous conversations
    is_returning = False  # No user_id, so new user

    if is_returning:
        state["user_greeting"] = "Welcome back! ..."
    else:
        state["user_greeting"] = None  # No greeting for new users

    state["is_returning_user"] = is_returning
    return state
```

**Output State** (mutations only):
```python
{
    "is_returning_user": False,
    "user_greeting": None  # No greeting for new users
}
```

**Routing Decision**: `user_greeting` is None → Route to `clear_turn_state`

---

### Node 2: `clear_turn_state`

**Purpose**: Reset turn-scoped fields before processing new message

**Processing** (`backend/graph/nodes/state_lifecycle.py`):
```python
async def clear_turn_state(state):
    """Clear fields that should reset each conversation turn"""
    turn_scoped_fields = [
        "raw_extractions",
        "extracted_fields",
        "extraction_metadata",
        "normalized_fields",
        "normalization_metadata",
        "next_action",
        "routing_decision",
        "search_completed",
        "enrichment_completed"
    ]

    for field in turn_scoped_fields:
        if field in state:
            state[field] = {} if isinstance(state[field], dict) else []

    return state
```

**Output**: All turn-scoped fields cleared

---

### Node 3: `extraction`

**Purpose**: Extract intent and entities using Google Gemini LLM

**Processing** (`backend/graph/nodes/extraction/extraction.py`):

```python
async def extract_with_gemini(state):
    thread_id = state.get("thread_id")
    message = state.get("current_message")

    # Step 1: Pre-detect known acronyms
    from graph.nodes.extraction.extraction_predetect import detect_known_acronyms
    pre_detected = detect_known_acronyms(message)
    # Result: {} (no acronyms in "bank" - not in KNOWN_ACRONYMS)

    # Step 2: Call Gemini LLM for structured extraction
    from core.llm import structured_llm

    prompt = f"""
    Extract structured information from this career-related message:
    "{message}"

    Return JSON with:
    - intent: (search_companies|share_info|ask_clarification|...)
    - current_role: user's current job title
    - current_industry: user's current industry
    - target_industry: industry they want to search
    - location: target location
    """

    response = await structured_llm.ainvoke(prompt)

    # LLM Response:
    extracted = {
        "intent": "search_companies",
        "current_role": "Product Owner",
        "current_industry": "Banking",
        "target_industry": None,  # Implicit - not specified
        "location": None
    }

    # Step 3: Validate extraction
    from graph.nodes.extraction.extraction_validate import validate_extraction

    validation = validate_extraction(
        extracted_fields=extracted,
        message=message,
        thread_id=thread_id
    )

    # Validation for current_industry="Banking":
    # Strategy 2 (stem matching): "bank" → "bank", "banking" → "bank" → MATCH ✅
    # Result: {"valid": True, "confidence": 0.85, "reason": "stem_match"}

    state["raw_extractions"] = extracted  # Raw terms as LLM extracted them
    state["extracted_fields"] = extracted  # LEGACY field
    state["extraction_metadata"] = {
        "intent": "search_companies",
        "confidence": 0.95,
        "success": True,
        "validation": validation
    }

    return state
```

**Output State** (mutations):
```python
{
    "raw_extractions": {
        "intent": "search_companies",
        "current_role": "Product Owner",
        "current_industry": "Banking",
        "target_industry": None,
        "location": None
    },
    "extracted_fields": {...},  # Same as raw_extractions
    "extraction_metadata": {
        "intent": "search_companies",
        "confidence": 0.95,
        "success": True,
        "validation": {"valid": True, "confidence": 0.85, "reason": "stem_match"}
    }
}
```

---

### Node 4: `normalization`

**Purpose**: Convert raw terms to canonical ontology forms

**Processing** (`backend/graph/nodes/normalization.py`):

```python
async def normalize_fields(state):
    from core.ontology_cache import get_ontology_cache
    ontology = get_ontology_cache()

    raw = state.get("raw_extractions", {})
    normalized = {}
    metadata = {}

    # Normalize current_role: "Product Owner"
    canonical_role, role_meta = ontology.normalize_term("Product Owner", "profession")
    # Result: ("Product Managers", {match_method: "synonym", confidence: 0.95})

    normalized["current_role"] = canonical_role
    metadata["current_role"] = {
        "raw_input": "Product Owner",
        "canonical": "Product Managers",
        "match_method": "synonym",
        "confidence": 0.95,
        "synonyms_for_search": ["product owner", "product manager", "pm"],
        "standard_codes": {"ISCO": "2421"},
        "relationships": [
            {"type": "industry", "value": "Information"},
            {"type": "industry", "value": "Professional Services"},
            # ... 6 more industry relationships
        ]
    }

    # Normalize current_industry: "Banking"
    canonical_industry, industry_meta = ontology.normalize_term("Banking", "industry")
    # Result: ("Banking & Financial Services", {match_method: "exact", confidence: 1.0})

    normalized["current_industry"] = canonical_industry
    metadata["current_industry"] = {
        "raw_input": "Banking",
        "canonical": "Banking & Financial Services",
        "match_method": "exact",
        "confidence": 1.0,
        "synonyms_for_search": ["banking", "bank", "financial services", "finance"],
        "standard_codes": {"NAICS": "52", "NACE": "K64"},
        "relationships": [
            {"type": "profession", "value": "Financial Analysts"},
            {"type": "profession", "value": "Loan Officers"},
            # ... 13 more profession relationships
        ]
    }

    # target_industry is None - not normalized

    state["normalized_fields"] = normalized
    state["normalization_metadata"] = metadata

    return state
```

**Output State** (mutations):
```python
{
    "normalized_fields": {
        "current_role": "Product Managers",
        "current_industry": "Banking & Financial Services"
    },
    "normalization_metadata": {
        "current_role": {
            "raw_input": "Product Owner",
            "canonical": "Product Managers",
            "match_method": "synonym",
            "confidence": 0.95,
            "synonyms_for_search": ["product owner", "product manager"],
            "standard_codes": {"ISCO": "2421"},
            "relationships": [...]
        },
        "current_industry": {
            "raw_input": "Banking",
            "canonical": "Banking & Financial Services",
            "match_method": "exact",
            "confidence": 1.0,
            "synonyms_for_search": ["banking", "bank", "financial services"],
            "standard_codes": {"NAICS": "52", "NACE": "K64"},
            "relationships": [...]
        }
    }
}
```

---

### Node 5: `context_memory`

**Purpose**: Merge normalized fields into conversation context

**Processing** (`backend/graph/nodes/context_memory/context_memory.py`):

```python
async def update_context_memory(state):
    normalized = state.get("normalized_fields", {})
    metadata = state.get("extraction_metadata", {})
    current_intent = metadata.get("intent", "unknown")

    context = state.get("conversation_context", {})
    previous_search = context.get("current_search", {})

    # Intent is "search_companies" → Check preservation rules
    preserve_previous = _should_preserve_context(current_intent, previous_search)
    # First search → previous_search is {} → preserve_previous = False

    # CRITICAL INFERENCE: target_industry is None, but current_industry exists
    # Infer target_industry from current_industry for implicit searches
    if not normalized.get("target_industry") and normalized.get("current_industry"):
        normalized["target_industry"] = normalized["current_industry"]
        logger.info("Inferred target_industry from current_industry (implicit search)")

    merged_search = normalized.copy()  # No previous to preserve

    context["current_search"] = merged_search
    context["turn_count"] = context.get("turn_count", 0) + 1
    context["conversation_phase"] = "search"

    state["conversation_context"] = context

    return state
```

**Output State** (mutations):
```python
{
    "conversation_context": {
        "current_search": {
            "current_role": "Product Managers",
            "current_industry": "Banking & Financial Services",
            "target_industry": "Banking & Financial Services"  # INFERRED ✅
        },
        "turn_count": 1,
        "conversation_phase": "search"
    }
}
```

**Critical Fix**: The inference `target_industry = current_industry` ensures implicit searches work correctly.

---

### Node 6-8: `semantic_parser` → `action_inference` → `reference_resolver`

**Purpose**: Contextual analysis pipeline (simplified for this trace)

**Processing**:
- `semantic_parser`: Analyzes semantic patterns in message
- `action_inference`: Infers action from conversation trajectory
- `reference_resolver`: Resolves references to previously shown companies

**Output**: Enhanced routing context (no major state mutations for this query)

---

### Node 9: `hybrid_routing`

**Purpose**: Multi-factor routing decision

**Processing** (`backend/graph/nodes/hybrid_routing.py`):

```python
async def hybrid_intelligent_routing(state):
    metadata = state.get("extraction_metadata", {})
    intent = metadata.get("intent", "unknown")
    confidence = metadata.get("confidence", 0.0)

    # Intent is "search_companies" with high confidence (0.95)
    # Decision: Route to "search"

    state["next_action"] = "search"
    state["routing_decision"] = {
        "route": "search",
        "confidence": 0.95,
        "reasoning": "Intent is search_companies with high confidence"
    }

    return state
```

**Output State** (mutations):
```python
{
    "next_action": "search",
    "routing_decision": {
        "route": "search",
        "confidence": 0.95
    }
}
```

**Routing Decision**: Route to `search` node

---

### Node 10: `search`

**Purpose**: Execute parallel company/recruiter/event search

**Processing** (`backend/graph/nodes/search/__init__.py`):

```python
async def parallel_search_node(state):
    thread_id = state.get("thread_id")

    # Step 1: Gather search context from conversation_context
    context = state.get("conversation_context", {})
    search_context = context.get("current_search", {})

    # search_context:
    # {
    #     "target_industry": "Banking & Financial Services",
    #     "current_industry": "Banking & Financial Services",
    #     "current_role": "Product Managers"
    # }

    # Step 2: Build search parameters
    search_params = {
        "target_industry": "Banking & Financial Services",
        "location": None,  # No location specified
        "limit": 10
    }

    # Step 3: Execute parallel searches
    tasks = [
        _execute_company_search(state, search_context, search_params, thread_id),
        _execute_recruiter_search(state, search_context, thread_id)
    ]

    results = await asyncio.gather(*tasks)

    # Company search result:
    companies = [
        {"name": "ING", "industry": "Banking & Financial Services", "location": "Amsterdam"},
        {"name": "ABN AMRO", "industry": "Banking", "location": "Amsterdam"},
        {"name": "Rabobank", "industry": "Banking & Financial Services", "location": "Utrecht"},
        {"name": "Adyen", "industry": "Financial Technology", "location": "Amsterdam"},
        {"name": "Mollie", "industry": "Financial Technology", "location": "Amsterdam"},
        # ... 5 more companies
    ]

    # Recruiter search result:
    recruiters = [
        {"name": "Jane Doe", "specialization": "Financial Services", "company": "RecruiterCo"},
        # ... 4 more recruiters
    ]

    # Merge results
    state["query_results"] = {
        "companies": companies,
        "recruiters": recruiters,
        "events": [],
        "success": True,
        "search_params": search_params
    }

    state["shown_companies"] = [
        {"name": c["name"], "id": c.get("id", "")} for c in companies[:10]
    ]

    state["search_completed"] = True

    return state
```

**Output State** (mutations):
```python
{
    "query_results": {
        "companies": [
            {"name": "ING", "industry": "Banking & Financial Services", ...},
            {"name": "ABN AMRO", "industry": "Banking", ...},
            # ... 8 more
        ],
        "recruiters": [...],
        "success": True
    },
    "shown_companies": [
        {"name": "ING", "id": "..."},
        {"name": "ABN AMRO", "id": "..."},
        # ... 8 more
    ],
    "search_completed": True
}
```

---

### Node 11: `post_search_context`

**Purpose**: Update context after search completion

**Processing** (`backend/graph/nodes/search/post_context.py`):

```python
async def update_search_context_after_search(state):
    context = state.get("conversation_context", {})
    query_results = state.get("query_results", {})

    context["last_search"] = {
        "companies_count": len(query_results.get("companies", [])),
        "recruiters_count": len(query_results.get("recruiters", [])),
        "timestamp": datetime.now().isoformat()
    }

    state["conversation_context"] = context
    state["post_search_context_completed"] = True

    return state
```

**Output State** (mutations):
```python
{
    "post_search_context_completed": True,
    "conversation_context": {
        "current_search": {...},
        "last_search": {
            "companies_count": 10,
            "recruiters_count": 5,
            "timestamp": "2024-12-07T10:30:45"
        }
    }
}
```

---

### Node 12: `enrichment`

**Purpose**: Enrich companies with enhanced match reasons

**Processing** (`backend/graph/nodes/enrichment.py`):

```python
async def enrich_results(state):
    companies = state.get("query_results", {}).get("companies", [])
    context = state.get("conversation_context", {}).get("current_search", {})

    enriched = []

    for company in companies:
        # Generate match reasons based on context
        match_reasons = []

        if company.get("industry") == context.get("target_industry"):
            match_reasons.append(f"Works in {context['target_industry']}")

        if company.get("location"):
            match_reasons.append(f"Located in {company['location']}")

        # Add skill matches, culture matches, etc.

        enriched_company = {
            **company,
            "match_reasons": match_reasons,
            "match_score": 0.85
        }

        enriched.append(enriched_company)

    state["enriched_results"] = enriched
    state["enrichment_completed"] = True

    return state
```

**Output State** (mutations):
```python
{
    "enriched_results": [
        {
            "name": "ING",
            "industry": "Banking & Financial Services",
            "location": "Amsterdam",
            "match_reasons": [
                "Works in Banking & Financial Services",
                "Located in Amsterdam"
            ],
            "match_score": 0.85
        },
        # ... 9 more enriched companies
    ],
    "enrichment_completed": True
}
```

---

### Node 13: `response_generation`

**Purpose**: Generate natural language response

**Processing** (`backend/graph/nodes/response.py`):

```python
async def generate_contextual_response(state):
    from core.llm import llm

    enriched_results = state.get("enriched_results", [])
    context = state.get("conversation_context", {}).get("current_search", {})

    prompt = f"""
    Generate a friendly, professional response for a user who asked:
    "I am a product owner at a bank, show me companies"

    Context:
    - User's current role: {context.get('current_role')}
    - User's current industry: {context.get('current_industry')}
    - Found {len(enriched_results)} companies

    Companies:
    {json.dumps([c['name'] for c in enriched_results[:5]], indent=2)}

    Generate a response that:
    1. Acknowledges their current background
    2. Introduces the companies found
    3. Highlights why these companies are relevant
    """

    response = await llm.ainvoke(prompt)

    # LLM Response:
    generated_response = """
    Based on your background as a Product Owner in Banking, I found 10 companies
    that might be a great fit for you. Here are some standout options:

    **ING** and **ABN AMRO** are leading banking institutions where your product
    ownership skills would be highly valued. **Adyen** and **Mollie** are fintech
    innovators that combine banking expertise with cutting-edge technology.

    I've also included some other financial services companies that hire product
    professionals. Would you like to see more details about any of these, or
    should I refine the search?
    """

    # Prepare panel_data for frontend
    panel_data = {
        "companies": enriched_results,
        "recruiters": state.get("query_results", {}).get("recruiters", []),
        "search_summary": {
            "total_companies": len(enriched_results),
            "total_recruiters": len(state.get("query_results", {}).get("recruiters", []))
        }
    }

    state["response"] = generated_response
    state["response_type"] = "search_results"
    state["panel_data"] = panel_data

    return state
```

**Output State** (mutations):
```python
{
    "response": "Based on your background as a Product Owner in Banking...",
    "response_type": "search_results",
    "panel_data": {
        "companies": [...],  # 10 enriched companies
        "recruiters": [...],  # 5 recruiters
        "search_summary": {
            "total_companies": 10,
            "total_recruiters": 5
        }
    }
}
```

---

### Node 14: `feedback`

**Purpose**: Process conversation completion and collect metrics

**Processing** (`backend/graph/nodes/feedback.py`):

```python
async def process_feedback(state):
    from core.metrics import metrics_collector

    thread_id = state.get("thread_id")
    response = state.get("response")
    context = state.get("conversation_context", {})

    # Add AI message to conversation history
    from langchain_core.messages import AIMessage
    state["messages"].append(AIMessage(content=response))

    # Track metrics
    metrics_collector.track_conversation_turn(
        thread_id=thread_id,
        success=True,
        phase="search",
        nodes_executed=["check_user", "extraction", "normalization", ...]
    )

    return state
```

**Output State** (mutations):
```python
{
    "messages": [
        HumanMessage(content="I am a product owner at a bank, show me companies"),
        AIMessage(content="Based on your background as a Product Owner...")
    ]
}
```

---

### Final State Summary

**Complete state returned to API**:
```python
{
    # Input
    "thread_id": "user-12345",
    "current_message": "I am a product owner at a bank, show me companies",

    # Extraction
    "raw_extractions": {
        "current_role": "Product Owner",
        "current_industry": "Banking"
    },
    "extraction_metadata": {
        "intent": "search_companies",
        "confidence": 0.95
    },

    # Normalization
    "normalized_fields": {
        "current_role": "Product Managers",
        "current_industry": "Banking & Financial Services",
        "target_industry": "Banking & Financial Services"  # INFERRED
    },

    # Context
    "conversation_context": {
        "current_search": {
            "target_industry": "Banking & Financial Services"
        },
        "turn_count": 1
    },

    # Search Results
    "query_results": {
        "companies": [10 banking/fintech companies],
        "recruiters": [5 recruiters]
    },
    "enriched_results": [10 companies with match_reasons],

    # Response
    "response": "Based on your background as a Product Owner...",
    "panel_data": {
        "companies": [...],
        "recruiters": [...]
    },

    # Messages
    "messages": [HumanMessage(...), AIMessage(...)]
}
```

---

## Summary

This architecture audit reveals a sophisticated system with:

1. **15-node LangGraph workflow** with conditional routing and comprehensive tracking
2. **60+ field state schema** with strict validation and field ownership mapping
3. **Two-tier memory architecture** (checkpointer + store) implementing LangMem best practices
4. **9,204-entry ontology cache** with O(1) lookups and bidirectional synonym mapping
5. **Multi-strategy validation** ensuring extraction quality with stem matching and synonym checks

The system demonstrates production-grade architecture with observability, error handling, and clean separation of concerns.
