# backend/graph/state.py
from typing import TypedDict, List, Dict, Any, Optional, Annotated
from langgraph.graph import add_messages
from langchain_core.messages import BaseMessage
from datetime import datetime
from enum import Enum
# P1-2 REFACTOR: Removed 'from collections import deque' - CircularBuffer was removed

class ConversationPhase(Enum):
    """Conversation phases for better context understanding"""
    GREETING = "greeting"
    GATHERING_INFO = "gathering_info" 
    SEARCHING = "searching"
    REFINING_RESULTS = "refining_results"
    EXPLORING_DETAILS = "exploring_details"
    FOLLOW_UP = "follow_up"

class ActionType(Enum):
    """Types of actions inferred from user behavior and context"""
    SEARCH = "search"
    FILTER = "filter"
    REFINE = "refine"
    CONTINUE = "continue"
    REFERENCE = "reference"
    CLARIFY = "clarify"
    EXPLORE = "explore"
    NEW_SEARCH = "new_search"

# P1-2 REFACTOR: Removed CircularBuffer class (2024-11-29)
# CircularBuffer used Python's deque which is NOT JSON-serializable.
# LangGraph checkpointing requires all state to be JSON-serializable.
# Use BoundedList instead - it's a JSON-safe bounded list implementation.

class BoundedList:
    """
    JSON-serializable bounded list for history tracking.

    Unlike CircularBuffer (which uses deque), this class:
    - Stores data as a plain list (JSON-serializable)
    - Enforces maxsize by slicing on append
    - Can be directly serialized/deserialized for checkpointing

    Added as part of architecture audit (2024-11-29)
    """

    def __init__(self, maxsize: int = 10, initial_data: List[Any] = None):
        self.maxsize = maxsize
        self._data = list(initial_data) if initial_data else []
        # Ensure initial data respects maxsize
        if len(self._data) > maxsize:
            self._data = self._data[-maxsize:]

    def append(self, item: Any):
        """Add item, maintaining maxsize"""
        self._data.append(item)
        if len(self._data) > self.maxsize:
            self._data = self._data[-self.maxsize:]

    def extend(self, items: List[Any]):
        """Add multiple items, maintaining maxsize"""
        self._data.extend(items)
        if len(self._data) > self.maxsize:
            self._data = self._data[-self.maxsize:]

    def get_recent(self, n: int = None) -> List[Any]:
        """Get recent n items (or all if n is None)"""
        if n is None:
            return self._data.copy()
        return self._data[-n:] if n <= len(self._data) else self._data.copy()

    def to_list(self) -> List[Any]:
        """Get data as plain list for serialization"""
        return self._data.copy()

    @classmethod
    def from_list(cls, data: List[Any], maxsize: int = 10) -> "BoundedList":
        """Create from serialized list"""
        return cls(maxsize=maxsize, initial_data=data)

    def clear(self):
        """Clear all items"""
        self._data = []

    def __len__(self):
        return len(self._data)

    def __bool__(self):
        return bool(self._data)

    def __iter__(self):
        return iter(self._data)

    def __getitem__(self, index):
        return self._data[index]

class ActiveTask(TypedDict, total=False):
    """
    Explicit task object for multi-turn task tracking

    This enables ChatGPT-style continuation where a task spans multiple turns:
    - User: "show me music tech companies" → creates task
    - User: "show me more" → continues same task
    - User: "only remote ones" → refines same task
    - User: "I meant streaming platforms" → updates task params

    Reference: IMPLEMENTATION_PLAN.md Target 2
    """
    task_type: str  # "search", "portfolio", "clarification"
    params: Dict[str, Any]  # Task-specific parameters
    status: str  # "in_progress", "completed"
    created_turn: int  # Turn when task was created
    last_updated: int  # Turn when task was last modified

class PendingClarification(TypedDict, total=False):
    """
    Persistent clarification tracking for multi-turn slot filling

    Enables ChatGPT-style clarification loops:
    - Bot: "What industry?" → creates pending clarification
    - User: "healthcare" → marks as answered, extracts value
    - User ignores for 3 turns → auto-abandons

    Reference: IMPLEMENTATION_PLAN.md Target 3
    """
    question_id: str  # Unique ID for this question
    asked_field: str  # Field being asked about: "target_industry", "location", etc.
    question_text: str  # The actual question text shown to user
    asked_at_turn: int  # Turn when question was asked
    status: str  # "open", "answered", "abandoned"

class ConversationState(TypedDict):
    """Enhanced state for comprehensive discovery conversations"""
    # Schema version for state migrations (Phase 5 of SearchContext migration)
    # Version history:
    # - 1.0.0: Legacy state with scattered context (current_search, sticky_context)
    # - 2.0.0: Canonical search_context with SearchContext dataclass
    _schema_version: Optional[str]

    # Conversation memory
    messages: Annotated[List[BaseMessage], add_messages]
    
    # Current turn information
    current_message: str
    
    # User profile
    profile: Dict[str, Any]
    profile_completion: Dict[str, int]
    

    # NEW: Pending clarifications for multi-turn slot filling
    pending_clarifications: List[Dict[str, Any]]

    # ============================================
    # EXTRACTION & NORMALIZATION FIELDS
    # Architecture (2024-11-29): Clean separation of concerns
    # - Extraction outputs RAW terms (raw_extractions)
    # - Normalization converts to canonical forms (normalized_fields)
    #
    # FIELD OWNERSHIP (which node WRITES each field):
    # ┌─────────────────────────┬─────────────────────────────────────────┐
    # │ Field                   │ Written By                              │
    # ├─────────────────────────┼─────────────────────────────────────────┤
    # │ raw_extractions         │ extraction node (raw terms only)        │
    # │ extracted_fields        │ extraction node (LEGACY - do not use)   │
    # │ extraction_metadata     │ extraction node (intent, confidence)    │
    # │ normalized_fields       │ normalization node (canonical forms)    │
    # │ normalization_metadata  │ normalization node (synonyms, codes)    │
    # └─────────────────────────┴─────────────────────────────────────────┘
    # ============================================

    # --- EXTRACTION NODE WRITES THESE ---
    # Raw extractions: exact terms as user wrote them (NOT canonical)
    # Contains: List of {term, type_hint, field_hint, position, detection_method, confidence}
    raw_extractions: List[Dict[str, Any]]

    # LEGACY (for backwards compatibility during migration)
    # Will be deprecated once all code uses raw_extractions + normalized_fields
    extracted_fields: Dict[str, Any]  # Includes: company, target_industry, etc.

    # Metadata for extraction process (intent, confidence, etc.)
    extraction_metadata: Dict[str, Any]  # Includes: intent, confidence, dimensions, etc.

    # --- NORMALIZATION NODE WRITES THESE ---
    # Canonical forms produced by normalization (e.g., "fintech" → "Financial Technology")
    normalized_fields: Dict[str, Any]  # Includes: normalized versions of extracted fields

    # Canonical keys for guaranteed graph joins (e.g., "finance_insurance")
    # Keys come directly from ontology node keys, NOT computed from names
    # Can be None for fields that failed to map to ontology
    normalized_keys: Optional[Dict[str, Optional[str]]]

    # Normalization metadata with knowledge graph readiness data
    # Includes: raw_input, canonical, match_method, confidence, synonyms_for_search,
    #           standard_codes (NAICS, NACE, ISCO), relationships, provenance
    normalization_metadata: Dict[str, Any]  # Includes: field_results with synonyms for query expansion

    # NEW: Dimension mapping results (persistent across turns)
    dimensions: Dict[str, Any]
    dimension_history: List[Dict[str, Any]]  # Optional: for reasoning/traceability

    # ============================================
    # PROFILE-BASED SEARCH FIELDS (2024-12-04)
    # Used for profile fallback when user doesn't mention preferences
    # ============================================

    # Extracted preference fields from user query (visa, salary, language)
    # Example: {"visa_sponsorship": "yes", "min_salary": 100000, "working_language": "English"}
    extracted_preferences: Optional[Dict[str, Any]]

    # Context tracking
    conversation_context: Dict[str, Any]
    conversation_phase: ConversationPhase
    
    # Search results
    query_results: Dict[str, Any]
    enriched_results: List[Dict[str, Any]]

    # Enrichment metadata - contains enrichment quality metrics and processing info
    # Written by: generate_response node (via ResponseService.enrich_results)
    enrichment_metadata: Optional[Dict[str, Any]]

    # NEW: Panel data for UI display
    panel_data: Optional[Dict[str, Any]]

    # ============================================
    # SEARCH NODE WRITES THESE (2024-12-01 FIX)
    # shown_companies was being written to state root level
    # but not declared, causing StateValidationError in debug mode
    # ============================================
    shown_companies: Optional[List[Dict[str, Any]]]  # Quick access list of {name, id} for reference resolution

    # NOTE: job_verification_applied field removed (2024-12-24)
    # Web-based job verification (Serper/Gemini) has been deprecated.
    # Jobs are now sourced from the database 'jobs' table.

    # ============================================
    # RESPONSE NODE WRITES THESE (2024-12-01 FIX)
    # response_metadata was being written to state root level
    # but not declared, causing StateValidationError in debug mode
    # ============================================
    response_metadata: Optional[Dict[str, Any]]  # Response quality metrics, timing, etc.

    # Response generation
    response: str
    response_type: str
    clarification_needed: Optional[str]
    
    # User management
    is_returning_user: bool
    user_greeting: Optional[str]
    
    # Conversation metadata
    thread_id: str
    turn_count: int
    last_interaction: Optional[datetime]
    
    # Routing decisions
    next_action: str
    routing_confidence: float
    
    # Feedback and learning
    interaction_feedback: Dict[str, Any]
    extraction_success: bool
    
    # NEW: Enhanced Contextual Routing Fields
    
    # Semantic analysis results
    semantic_analysis: Optional[Dict[str, Any]]
    
    # Trajectory tracking (hierarchical state organization)
    trajectory: Optional[Dict[str, Any]]
    
    # Active context (current working memory)
    active_context: Optional[Dict[str, Any]]

    # Active task tracking (multi-turn task representation)
    active_task: Optional[Dict[str, Any]]

    # Routing decision metadata
    routing_decision: Optional[Dict[str, Any]]

    # Memory metadata for performance monitoring
    memory_metadata: Optional[Dict[str, Any]]

    # Authentication context
    user_id: Optional[str]
    authenticated: bool

    # Cross-session memory (LangGraph store; Story 14)
    user_fact_sheet: Optional[Dict[str, Any]]
    previous_sessions: Optional[List[Dict[str, Any]]]

    # ============================================
    # WORKFLOW LIFECYCLE FIELDS
    # These fields were previously used but not declared,
    # causing silent data loss during LangGraph checkpointing.
    # Added as part of architecture audit (2024-11-29)
    # ============================================

    # Search context - canonical search parameters (SearchContext dataclass serialized)
    # Written by: context_memory node, read by: search, routing, response nodes
    search_context: Optional[Dict[str, Any]]
    query_rewrite_metadata: Optional[Dict[str, Any]]

    # Workflow step tracking - used by search, enrichment, post_search_context nodes
    workflow_step: Optional[str]

    # Search completion flag - used by search node and routing decisions
    search_completed: bool

    # Post-search context completion - used by post_search_context and enrichment nodes
    post_search_context_completed: bool

    # Enrichment completion flag - used by enrichment and feedback nodes
    enrichment_completed: bool

    # Action inference results - used by action_inference node and routing
    action_inference_result: Optional[Dict[str, Any]]

    # ============================================
    # WORKFLOW V3 NODE REDUCTION FIELDS (2024-12-14)
    # Added as part of node reduction refactor (15 → 7 nodes)
    # ============================================

    # Routing skip flag - used by ingest_and_prepare to skip to response (e.g., for greetings)
    _skip_to_response: Optional[bool]

    # Action inference results - used by decide_route composite node
    action_inference: Optional[Dict[str, Any]]

    # Reference resolution results - used by reference_resolver, read by response
    # Contains resolved_companies when user says "tell me about the first one"
    reference_resolution: Optional[Dict[str, Any]]

    # ============================================
    # ADDITIONAL NODE FIELDS (2024-12-15)
    # Fields found by test_state_schema_contract.py expansion
    # ============================================

    # Hybrid routing node - enrichment type for response generation
    enrichment_type: Optional[str]

    # Context filter node - error handling and fallback state
    context_filter_fallback: Optional[bool]
    context_filter_error: Optional[str]

    # Clarification node - metadata about clarification questions
    clarification_metadata: Optional[Dict[str, Any]]

    # ============================================
    # ANCHOR-CHANGE GATING FIELDS (2024-12-28)
    # Used when industry anchor is protected and rejected tokens
    # are stored for scoring bonus instead of overwriting industry
    # ============================================
    refinement_keywords: Optional[List[str]]

    # ============================================
    # CONVERSATION INTELLIGENCE FIELDS (M0b Sprint - CI-2)
    # User preferences extracted from conversations for personalization
    # ============================================
    user_preferences: Optional[List[Dict[str, Any]]]  # Active user preferences from user_preferences table

    # ============================================
    # LAYER 1 NORMALIZED CONTEXT (search pipeline restructure)
    # Produced by services/search/normalizer.py, consumed by future L2/L3.
    # Re-computed each request; not checkpointed.
    # ============================================
    normalized_context: Optional[Any]


# Helper functions for working with enhanced state structure

def initialize_trajectory(maxsize: int = 10) -> Dict[str, Any]:
    """Initialize trajectory tracking structure"""
    return {
        "actions": [],  # Bounded list, maxsize enforced in update_trajectory()
        "intents": [],  # Bounded list, maxsize enforced in update_trajectory()
        "entities": [],  # Bounded list, maxsize enforced in update_trajectory()
        "confidence_scores": [],  # Bounded list, maxsize enforced in update_trajectory()
        "timestamps": [],  # Bounded list, maxsize enforced in update_trajectory()
        "maxsize": maxsize,
        "initialized_at": datetime.now().isoformat()
    }

def initialize_active_context() -> Dict[str, Any]:
    """Initialize active context (current working memory)"""
    # NOTE: shown_companies removed - canonical location is conversation_context["shown_companies"]
    return {
        "active_filters": {},
        "pending_action": None,
        "search_params": {},
        "reference_context": {},
        "filter_stack": [],
        "sticky_context": {  # NEW: Conversational context that persists across searches
            "location": None,
            "industry": None,
            "last_updated_turn": None
        },
        "last_update": datetime.now().isoformat()
    }

def update_trajectory(trajectory: Dict[str, Any], action: str, intent: str, 
                     entities: Dict[str, Any], confidence: float) -> Dict[str, Any]:
    """Update trajectory with new interaction data"""
    
    if not trajectory:
        trajectory = initialize_trajectory()
    
    maxsize = trajectory.get("maxsize", 10)
    
    # Handle legacy data formats (trajectory data is always stored as lists)
    if not isinstance(trajectory.get("actions"), list):
        # Non-list type detected - convert to list (shouldn't happen normally)
        trajectory["actions"].append(action)
        trajectory["intents"].append(intent)
        trajectory["entities"].append(entities)
        trajectory["confidence_scores"].append(confidence)
        trajectory["timestamps"].append(datetime.now().isoformat())
    else:
        # Working with serialized list format, maintain maxsize manually
        trajectory["actions"] = (trajectory["actions"] + [action])[-maxsize:]
        trajectory["intents"] = (trajectory["intents"] + [intent])[-maxsize:]
        trajectory["entities"] = (trajectory["entities"] + [entities])[-maxsize:]
        trajectory["confidence_scores"] = (trajectory["confidence_scores"] + [confidence])[-maxsize:]
        trajectory["timestamps"] = (trajectory["timestamps"] + [datetime.now().isoformat()])[-maxsize:]
    
    return trajectory

def get_recent_trajectory(trajectory: Dict[str, Any], n: int = 5) -> Dict[str, List[Any]]:
    """Get recent n items from trajectory"""
    
    if not trajectory:
        return {"actions": [], "intents": [], "entities": [], "confidence_scores": [], "timestamps": []}
    
    return {
        "actions": trajectory.get("actions", [])[-n:],
        "intents": trajectory.get("intents", [])[-n:],
        "entities": trajectory.get("entities", [])[-n:],
        "confidence_scores": trajectory.get("confidence_scores", [])[-n:],
        "timestamps": trajectory.get("timestamps", [])[-n:]
    }

def update_active_context(active_context: Dict[str, Any], **updates) -> Dict[str, Any]:
    """Update active context with new data"""
    
    if not active_context:
        active_context = initialize_active_context()
    
    # Update with provided values
    for key, value in updates.items():
        if key in active_context:
            active_context[key] = value
    
    active_context["last_update"] = datetime.now().isoformat()
    
    return active_context

def add_filter_to_stack(active_context: Dict[str, Any], filter_name: str, 
                       filter_value: Any, applied_at: str = None) -> Dict[str, Any]:
    """Add a filter to the filter stack"""
    
    if not active_context:
        active_context = initialize_active_context()
    
    filter_entry = {
        "name": filter_name,
        "value": filter_value,
        "applied_at": applied_at or datetime.now().isoformat()
    }
    
    active_context["filter_stack"].append(filter_entry)
    active_context["active_filters"][filter_name] = filter_value
    active_context["last_update"] = datetime.now().isoformat()
    
    return active_context

def clear_active_context(active_context: Dict[str, Any], preserve_profile: bool = True) -> Dict[str, Any]:
    """Clear active context while optionally preserving profile-related data"""
    
    new_context = initialize_active_context()
    
    if preserve_profile and active_context:
        # Preserve any profile-related context that should persist
        if "user_preferences" in active_context:
            new_context["user_preferences"] = active_context["user_preferences"]
    
    return new_context

def get_context_summary(state: "ConversationState") -> Dict[str, Any]:
    """Get a summary of the current contextual state for debugging/logging"""

    trajectory = state.get("trajectory", {})
    active_context = state.get("active_context", {})
    conversation_context = state.get("conversation_context", {})  # Canonical source for shown_companies
    semantic_analysis = state.get("semantic_analysis", {})

    return {
        "trajectory_length": len(trajectory.get("actions", [])),
        "recent_actions": trajectory.get("actions", [])[-3:],
        # FIX: Read from conversation_context (canonical), not active_context (removed)
        "shown_companies_count": len(conversation_context.get("shown_companies", [])),
        "active_filters_count": len(active_context.get("active_filters", {})),
        "semantic_confidence": semantic_analysis.get("confidence_factors", {}).get("overall_confidence", 0.0),
        "last_trajectory_update": trajectory.get("timestamps", [None])[-1],
        "last_context_update": active_context.get("last_update")
    }


# =============================================================================
# STATE SCHEMA MIGRATIONS (Phase 5 of SearchContext migration)
# =============================================================================

CURRENT_SCHEMA_VERSION = "2.0.0"


def get_schema_version(state: Dict[str, Any]) -> str:
    """Get the schema version of a state dict, defaulting to 1.0.0 for legacy states."""
    return state.get("_schema_version", "1.0.0")


def migrate_state_schema(state: Dict[str, Any], target_version: str = None) -> Dict[str, Any]:
    """
    Migrate state between schema versions.

    This function handles schema evolution for conversation state. It's called
    when loading checkpointed state to ensure compatibility with current code.

    Args:
        state: The state dict to migrate
        target_version: Target version (defaults to CURRENT_SCHEMA_VERSION)

    Returns:
        Migrated state dict with updated _schema_version

    Version History:
        1.0.0 → 2.0.0: Migrate scattered context to canonical search_context
            - current_search → search_context
            - sticky_context → retained for anchor persistence (separate concern)
    """
    if target_version is None:
        target_version = CURRENT_SCHEMA_VERSION

    current_version = get_schema_version(state)

    # Already at target version
    if current_version == target_version:
        return state

    # Migration: 1.0.0 → 2.0.0
    if current_version == "1.0.0" and target_version == "2.0.0":
        # Import SearchContext here to avoid circular imports
        from core.search_context import SearchContext

        # Migrate current_search → search_context (if not already present)
        if "search_context" not in state or state["search_context"] is None:
            old_search = state.get("conversation_context", {}).get("current_search", {})
            if old_search:
                # Create SearchContext from legacy data
                search_ctx = SearchContext(
                    industry=old_search.get("industry"),
                    location=old_search.get("location"),
                    role=old_search.get("role"),
                    company_type=old_search.get("company_type"),
                    company_name=old_search.get("company_name"),
                    remote_friendly=old_search.get("remote_friendly"),
                    skills=old_search.get("skills", []),
                    turn_number=state.get("turn_count", 1),
                    source="migrated_from_1.0.0"
                )
                state["search_context"] = search_ctx.to_json_safe_dict()

        # Update version
        state["_schema_version"] = "2.0.0"
        return state

    # Unknown migration path
    raise ValueError(f"No migration path from {current_version} to {target_version}")


def ensure_current_schema(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ensure state is at current schema version, migrating if necessary.

    This is the main entry point for schema migration. Call this when
    loading state from checkpoints or external sources.
    """
    current = get_schema_version(state)
    if current != CURRENT_SCHEMA_VERSION:
        return migrate_state_schema(state, CURRENT_SCHEMA_VERSION)
    return state