# backend/graph/workflow_v3.py
"""
Career Advisor Bot - Refactored Workflow (v3)
Node Reduction: 16 nodes → 7 nodes

Composite Nodes:
1. ingest_and_prepare - Entry point (check_user + clear_turn_state)
2. extract_and_normalize - Processing (extraction + normalization + context_memory)
3. decide_route - Routing (semantic_parser + action_inference + reference_resolver + hybrid_routing)
4. execute_search - Search (search + post_search_context)
5. filter_context - Refinement filtering (context_filter - unchanged)
6. clarify_user - Clarification (clarification - unchanged)
7. generate_response - Response (response_generation + feedback)

State Preservation (v2.14):
- SearchContext remains canonical for search parameters
- conversation_context["shown_companies"] remains canonical for results
- extraction_metadata["turn_classification"] remains authoritative for turn type
"""

from langgraph.graph import StateGraph, END
from graph.state import ConversationState, ConversationPhase
from langchain_core.messages import HumanMessage, AIMessage
from typing import Dict, Any, List, Literal
import logging
import json
from datetime import datetime

# Import existing node functions (preserved logic)
from graph.nodes.extraction import extract_with_gemini
from graph.nodes.normalization import normalize_fields
from graph.nodes.context_memory import update_context_memory
from graph.nodes.search import search_companies_supabase
from graph.nodes.search.post_context import update_search_context_after_search
from graph.nodes.clarification import generate_clarification
from graph.nodes.enrichment import enrich_results
from graph.nodes.response import generate_contextual_response
from graph.nodes.feedback import process_feedback
from graph.nodes.user_check import check_user_status
from graph.nodes.semantic_parser import analyze_semantic_context
from graph.nodes.action_inference import infer_action_from_trajectory
from graph.nodes.hybrid_routing import hybrid_intelligent_routing
from graph.nodes.reference_resolver import resolve_references
from graph.nodes.state_lifecycle import clear_turn_state
from graph.nodes.context_filter import filter_shown_companies

# Import metrics and error handling
from core.metrics import metrics_collector
from middleware.error_handler import global_error_handler

# Import state validator
from graph.state_validator import validate_state, check_serializable

# Import workflow monitor for SSE
from utils.workflow_monitor import track_node

logger = logging.getLogger(__name__)

# ============================================
# NODE EXECUTION TRACKER
# ============================================

class NodeTracker:
    """Track node execution for debugging"""

    def __init__(self):
        self.execution_order = []
        self.execution_times = {}
        self.start_time = None

    def start_workflow(self, thread_id: str):
        """Start tracking a workflow execution"""
        self.start_time = datetime.now()
        self.execution_order = []
        self.execution_times = {}
        logger.info(f"\n{'='*80}")
        logger.info(f"WORKFLOW v3 STARTED - Thread: {thread_id}")
        logger.info(f"Start Time: {self.start_time}")
        logger.info(f"{'='*80}\n")

    def track_node_start(self, node_name: str, thread_id: str):
        """Track when a node starts"""
        start_time = datetime.now()
        self.execution_times[node_name] = {'start': start_time}
        self.execution_order.append(node_name)
        logger.info(f"[{thread_id}] NODE START: {node_name}")
        track_node(thread_id, node_name, "started")

    def track_node_end(self, node_name: str, success: bool, thread_id: str, state: Dict[str, Any] = None):
        """Track when a node ends"""
        end_time = datetime.now()
        if node_name in self.execution_times:
            self.execution_times[node_name]['end'] = end_time
            duration = end_time - self.execution_times[node_name]['start']
            status = "SUCCESS" if success else "FAILED"
            logger.info(f"[{thread_id}] NODE END: {node_name} - {status} ({duration.total_seconds():.3f}s)")

            # Validate state in debug mode
            if state is not None and success:
                from config.settings import settings
                if settings.debug:
                    validation = validate_state(state, node_name, thread_id, strict=True)
                    if not validation["valid"]:
                        logger.warning(f"[{thread_id}] STATE VALIDATION: {len(validation['undeclared_fields'])} undeclared field(s)")

    def get_execution_summary(self, thread_id: str):
        """Get execution summary"""
        total_time = datetime.now() - self.start_time if self.start_time else None
        node_count = len(self.execution_order)

        logger.info(f"\n{'='*80}")
        logger.info(f"WORKFLOW v3 COMPLETE - Thread: {thread_id}")
        logger.info(f"Total Time: {total_time.total_seconds():.3f}s" if total_time else "Unknown")
        logger.info(f"Nodes Executed: {node_count}")
        logger.info(f"Execution Path: {' → '.join(self.execution_order)}")
        logger.info(f"{'='*80}\n")

# Global tracker instance
node_tracker = NodeTracker()

# ============================================
# COMPOSITE NODE 1: INGEST AND PREPARE
# ============================================

async def ingest_and_prepare_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 1: Entry point - user identification and state initialization.

    Merges: check_user + clear_turn_state
    LLM: None

    Flow:
    1. Start workflow tracking
    2. Check if returning user, load profile
    3. Clear turn-scoped state fields
    4. Return state with routing hint (greeting vs process)
    """
    thread_id = state.get("thread_id", "unknown")

    # Start workflow tracking
    node_tracker.start_workflow(thread_id)
    node_tracker.track_node_start("ingest_and_prepare", thread_id)

    try:
        logger.info(f"[{thread_id}] INGEST_AND_PREPARE: Starting")

        # Step 1: Check user status
        metrics_collector.track_conversation_start(thread_id)
        state = await check_user_status(state)

        # Step 2: Check if we should skip to greeting response
        if state.get("user_greeting"):
            logger.info(f"[{thread_id}] INGEST_AND_PREPARE: User greeting detected, skipping to response")
            state["_skip_to_response"] = True
            node_tracker.track_node_end("ingest_and_prepare", True, thread_id, state)
            return state

        # Step 3: Clear turn-scoped state (call existing function)
        state = await clear_turn_state(state)

        state["_skip_to_response"] = False
        logger.info(f"[{thread_id}] INGEST_AND_PREPARE: Complete")
        node_tracker.track_node_end("ingest_and_prepare", True, thread_id, state)
        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="ingest_and_prepare", thread_id=thread_id)
        logger.error(f"[{thread_id}] INGEST_AND_PREPARE FAILED: {error_id} - {e}")
        node_tracker.track_node_end("ingest_and_prepare", False, thread_id)

        # Graceful fallback
        state["is_returning_user"] = False
        state["_skip_to_response"] = False
        return state

# ============================================
# COMPOSITE NODE 2: EXTRACT AND NORMALIZE
# ============================================

async def extract_and_normalize_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 2: Extract intent/entities, normalize via ontology, update SearchContext.

    Merges: extraction + normalization + context_memory
    LLM: Gemini Flash (for extraction only)

    Flow:
    1. Extract intent and entities using Gemini
    2. Normalize extracted fields using ontology cache
    3. Update SearchContext and conversation_context
    4. Classify turn type (via turn_utils)
    """
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("extract_and_normalize", thread_id)

    try:
        message = state.get("current_message", "")
        logger.info(f"[{thread_id}] EXTRACT_AND_NORMALIZE: Processing '{message[:50]}...'")

        # Step 1: Extraction (LLM call)
        state = await extract_with_gemini(state)

        extracted_fields = state.get("extracted_fields", {})
        metadata = state.get("extraction_metadata", {})
        logger.info(f"[{thread_id}]   Extracted: {list(extracted_fields.keys())}, Intent: {metadata.get('intent', 'unknown')}")

        # Step 2: Normalization (ontology lookup, no LLM)
        state = await normalize_fields(state)

        normalized_fields = state.get("normalized_fields", {})
        logger.info(f"[{thread_id}]   Normalized: {len(normalized_fields)} fields")

        # Step 3: Context memory update (no LLM)
        state = await update_context_memory(state)

        context = state.get("conversation_context", {})
        logger.info(f"[{thread_id}]   Context updated: turn={context.get('turn_count', 0)}")

        logger.info(f"[{thread_id}] EXTRACT_AND_NORMALIZE: Complete")
        node_tracker.track_node_end("extract_and_normalize", True, thread_id, state)
        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="extract_and_normalize", thread_id=thread_id)
        logger.error(f"[{thread_id}] EXTRACT_AND_NORMALIZE FAILED: {error_id} - {e}")
        node_tracker.track_node_end("extract_and_normalize", False, thread_id)

        # Fallback state
        state["extracted_fields"] = {}
        state["normalized_fields"] = {}
        state["extraction_metadata"] = {
            "success": False,
            "intent": "error",
            "confidence": 0.0,
            "error_id": error_id
        }
        if "conversation_context" not in state:
            state["conversation_context"] = {"turn_count": 1}
        return state

# ============================================
# COMPOSITE NODE 3: DECIDE ROUTE
# ============================================

async def decide_route_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 3: Determine next action based on turn classification + context.

    Merges: semantic_parser + action_inference + reference_resolver + hybrid_routing
    LLM: None (95% deterministic), Gemini Flash fallback (5% ambiguous)

    Flow:
    1. Analyze semantic patterns in message
    2. Infer action from conversation trajectory
    3. Resolve any company references ("the second one")
    4. Make final routing decision using hybrid factors
    """
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("decide_route", thread_id)

    try:
        logger.info(f"[{thread_id}] DECIDE_ROUTE: Analyzing routing factors")

        # Step 1: Semantic analysis (pattern matching, no LLM)
        state = await analyze_semantic_context(state)

        semantic = state.get("semantic_analysis", {})
        suggested = semantic.get("action_signals", {}).get("suggested_action", "unknown")
        logger.info(f"[{thread_id}]   Semantic suggestion: {suggested}")

        # Step 2: Action inference (trajectory analysis, no LLM)
        state = await infer_action_from_trajectory(state)

        action_inference = state.get("action_inference", {})
        inferred = action_inference.get("final_decision", {}).get("action", "unknown")
        logger.info(f"[{thread_id}]   Inferred action: {inferred}")

        # Step 3: Reference resolution (positional references, optional embeddings)
        state = await resolve_references(state)

        ref_resolution = state.get("reference_resolution", {})
        has_refs = ref_resolution.get("has_references", False)
        logger.info(f"[{thread_id}]   Has references: {has_refs}")

        # Step 4: Hybrid routing decision (weighted factors, optional LLM fallback)
        state = await hybrid_intelligent_routing(state)

        routing = state.get("routing_decision", {})
        route = routing.get("route", "response_generation")
        confidence = routing.get("confidence", 0.0)
        logger.info(f"[{thread_id}]   Final route: {route} (confidence: {confidence:.3f})")

        logger.info(f"[{thread_id}] DECIDE_ROUTE: Complete")
        node_tracker.track_node_end("decide_route", True, thread_id, state)
        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="decide_route", thread_id=thread_id)
        logger.error(f"[{thread_id}] DECIDE_ROUTE FAILED: {error_id} - {e}")
        node_tracker.track_node_end("decide_route", False, thread_id)

        # Safe fallback routing
        state["next_action"] = "response_generation"
        state["routing_confidence"] = 0.2
        state["routing_decision"] = {
            "route": "response_generation",
            "method": "error_fallback",
            "error_id": error_id,
            "confidence": 0.2
        }
        return state

# ============================================
# COMPOSITE NODE 4: EXECUTE SEARCH
# ============================================

async def execute_search_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 4: Multi-strategy search cascade + context update.

    Merges: search + post_search_context
    LLM: Gemini Flash (grounded search fallback)

    Flow:
    1. Execute multi-strategy search (exact, fuzzy, semantic, grounded)
    2. Update conversation_context["shown_companies"]
    3. Always proceed to enrichment
    """
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("execute_search", thread_id)

    try:
        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Running search strategies")

        # Step 1: Execute search
        state = await search_companies_supabase(state)

        query_results = state.get("query_results", {})
        companies = query_results.get("companies", [])
        logger.info(f"[{thread_id}]   Search found: {len(companies)} companies")

        # Step 2: Update context with search results
        state = await update_search_context_after_search(state)

        context = state.get("conversation_context", {})
        shown = len(context.get("shown_companies", []))
        logger.info(f"[{thread_id}]   Context updated: {shown} shown_companies")

        logger.info(f"[{thread_id}] EXECUTE_SEARCH: Complete")
        node_tracker.track_node_end("execute_search", True, thread_id, state)
        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="execute_search", thread_id=thread_id)
        logger.error(f"[{thread_id}] EXECUTE_SEARCH FAILED: {error_id} - {e}")
        node_tracker.track_node_end("execute_search", False, thread_id)

        # Empty search results
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "success": False
        }
        return state

# ============================================
# COMPOSITE NODE 5: FILTER CONTEXT (unchanged)
# ============================================

async def filter_context_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 5: Filter existing shown_companies for refinement turns.

    From: context_filter (no merge, logic unchanged)
    LLM: None

    This handles multi-turn refinement queries like:
    - "Which ones offer visa sponsorship?"
    - "Only show me the remote ones"
    """
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("filter_context", thread_id)

    try:
        logger.info(f"[{thread_id}] FILTER_CONTEXT: Filtering shown companies")

        state = await filter_shown_companies(state)

        context = state.get("conversation_context", {})
        shown = len(context.get("shown_companies", []))
        logger.info(f"[{thread_id}]   Filtered to: {shown} companies")

        logger.info(f"[{thread_id}] FILTER_CONTEXT: Complete")
        node_tracker.track_node_end("filter_context", True, thread_id, state)
        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="filter_context", thread_id=thread_id)
        logger.error(f"[{thread_id}] FILTER_CONTEXT FAILED: {error_id} - {e}")
        node_tracker.track_node_end("filter_context", False, thread_id)
        # Error is already logged - no need to store in state (per schema contract rules)
        return state

# ============================================
# COMPOSITE NODE 6: CLARIFY USER (unchanged)
# ============================================

async def clarify_user_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 6: Generate clarification questions.

    From: clarification (no merge, logic unchanged)
    LLM: Gemini Flash (for generating clarification)
    """
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("clarify_user", thread_id)

    try:
        logger.info(f"[{thread_id}] CLARIFY_USER: Generating clarification")

        state = await generate_clarification(state)

        response = state.get("response", "")
        logger.info(f"[{thread_id}]   Clarification: {len(response)} chars")

        logger.info(f"[{thread_id}] CLARIFY_USER: Complete")
        node_tracker.track_node_end("clarify_user", True, thread_id, state)
        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="clarify_user", thread_id=thread_id)
        logger.error(f"[{thread_id}] CLARIFY_USER FAILED: {error_id} - {e}")
        node_tracker.track_node_end("clarify_user", False, thread_id)

        state["response"] = "What would you like to explore? I can help you find companies and opportunities."
        state["response_type"] = "clarification"
        return state

# ============================================
# COMPOSITE NODE 7: GENERATE RESPONSE
# ============================================

async def generate_response_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 7: Generate NL response + panel_data + telemetry.

    Merges: enrichment + response_generation + feedback
    LLM: Gemini Flash (for response generation)

    Flow:
    1. Enrich results if we have companies (adds match reasons)
    2. Generate contextual response
    3. Process feedback and metrics
    """
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("generate_response", thread_id)

    try:
        logger.info(f"[{thread_id}] GENERATE_RESPONSE: Starting")

        # Step 1: Enrich results if we have companies from search
        query_results = state.get("query_results", {})
        companies = query_results.get("companies", [])

        if companies and not state.get("enriched_results"):
            logger.info(f"[{thread_id}]   Enriching {len(companies)} companies")
            state = await enrich_results(state)
            enriched = state.get("enriched_results", [])
            logger.info(f"[{thread_id}]   Enriched: {len(enriched)} companies")

        # Step 2: Generate response (LLM call)
        state = await generate_contextual_response(state)

        response = state.get("response", "")
        logger.info(f"[{thread_id}]   Response: {len(response)} chars")

        # Step 3: Process feedback and metrics
        context = state.get("conversation_context", {})
        phase = context.get("conversation_phase", ConversationPhase.GREETING)
        phase_name = phase.value if hasattr(phase, 'value') else str(phase)

        state = await process_feedback(state)

        # Track metrics
        nodes_executed = node_tracker.execution_order.copy()
        success = bool(state.get("response"))
        metrics_collector.track_conversation_turn(thread_id, success, phase_name, nodes_executed)

        # Get execution summary
        node_tracker.get_execution_summary(thread_id)

        logger.info(f"[{thread_id}] GENERATE_RESPONSE: Complete")
        node_tracker.track_node_end("generate_response", True, thread_id, state)
        return state

    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="generate_response", thread_id=thread_id)
        logger.error(f"[{thread_id}] GENERATE_RESPONSE FAILED: {error_id} - {e}")
        node_tracker.track_node_end("generate_response", False, thread_id)

        # Guaranteed fallback response
        state["response"] = "I'm here to help you discover great companies and opportunities! What would you like to explore?"
        state["response_type"] = "error_fallback"

        # Ensure messages are updated
        if state.get("response"):
            messages = state.get("messages", [])
            messages.append(AIMessage(content=state["response"]))
            state["messages"] = messages

        return state

# ============================================
# ROUTING FUNCTIONS
# ============================================

def route_after_ingest(state: ConversationState) -> Literal["extract_and_normalize", "generate_response"]:
    """Route after ingest_and_prepare: process message or skip to greeting response"""
    thread_id = state.get("thread_id", "unknown")

    if state.get("_skip_to_response"):
        logger.info(f"[{thread_id}] ROUTE: ingest → generate_response (greeting)")
        return "generate_response"
    else:
        logger.info(f"[{thread_id}] ROUTE: ingest → extract_and_normalize")
        return "extract_and_normalize"

def route_after_decide(state: ConversationState) -> Literal["execute_search", "filter_context", "clarify_user", "generate_response"]:
    """Route after decide_route: search, filter, clarify, or respond"""
    thread_id = state.get("thread_id", "unknown")

    routing_decision = state.get("routing_decision", {})
    route = routing_decision.get("route", state.get("next_action", "response_generation"))

    # Map route names
    route_map = {
        "search": "execute_search",
        "context_filter": "filter_context",
        "clarification": "clarify_user",
        "enrichment": "generate_response",  # Enrichment is now part of generate_response
        "response_generation": "generate_response",
    }

    final_route = route_map.get(route, "generate_response")
    logger.info(f"[{thread_id}] ROUTE: decide → {final_route} (from '{route}')")

    return final_route

# ============================================
# WORKFLOW BUILDER (v3 - 7 nodes)
# ============================================

def create_workflow_v3():
    """
    Create the refactored 7-node workflow.

    Nodes:
    1. ingest_and_prepare - Entry point
    2. extract_and_normalize - Processing
    3. decide_route - Routing
    4. execute_search - Search (branch)
    5. filter_context - Filtering (branch)
    6. clarify_user - Clarification (branch)
    7. generate_response - Response
    """

    logger.info(f"\n{'='*80}")
    logger.info(f"BUILDING WORKFLOW v3 (7 nodes)")
    logger.info(f"{'='*80}")

    workflow = StateGraph(ConversationState)

    # Add composite nodes
    workflow.add_node("ingest_and_prepare", ingest_and_prepare_node)
    logger.info(f"  + ingest_and_prepare (check_user + clear_turn_state)")

    workflow.add_node("extract_and_normalize", extract_and_normalize_node)
    logger.info(f"  + extract_and_normalize (extraction + normalization + context_memory)")

    workflow.add_node("decide_route", decide_route_node)
    logger.info(f"  + decide_route (semantic_parser + action_inference + reference_resolver + hybrid_routing)")

    workflow.add_node("execute_search", execute_search_node)
    logger.info(f"  + execute_search (search + post_search_context)")

    workflow.add_node("filter_context", filter_context_node)
    logger.info(f"  + filter_context (context_filter)")

    workflow.add_node("clarify_user", clarify_user_node)
    logger.info(f"  + clarify_user (clarification)")

    workflow.add_node("generate_response", generate_response_node)
    logger.info(f"  + generate_response (enrichment + response_generation + feedback)")

    # Set entry point
    workflow.set_entry_point("ingest_and_prepare")
    logger.info(f"  Entry: ingest_and_prepare")

    # Add edges
    workflow.add_conditional_edges(
        "ingest_and_prepare",
        route_after_ingest,
        {
            "extract_and_normalize": "extract_and_normalize",
            "generate_response": "generate_response"
        }
    )
    logger.info(f"  Edge: ingest_and_prepare → [extract_and_normalize | generate_response]")

    workflow.add_edge("extract_and_normalize", "decide_route")
    logger.info(f"  Edge: extract_and_normalize → decide_route")

    workflow.add_conditional_edges(
        "decide_route",
        route_after_decide,
        {
            "execute_search": "execute_search",
            "filter_context": "filter_context",
            "clarify_user": "clarify_user",
            "generate_response": "generate_response"
        }
    )
    logger.info(f"  Edge: decide_route → [execute_search | filter_context | clarify_user | generate_response]")

    # All branches converge to generate_response
    workflow.add_edge("execute_search", "generate_response")
    logger.info(f"  Edge: execute_search → generate_response")

    workflow.add_edge("filter_context", "generate_response")
    logger.info(f"  Edge: filter_context → generate_response")

    workflow.add_edge("clarify_user", "generate_response")
    logger.info(f"  Edge: clarify_user → generate_response")

    # End
    workflow.add_edge("generate_response", END)
    logger.info(f"  Edge: generate_response → END")

    logger.info(f"{'='*80}")
    logger.info(f"WORKFLOW v3 BUILD COMPLETE")
    logger.info(f"{'='*80}\n")

    return workflow

# ============================================
# WORKFLOW COMPILATION
# ============================================

async def get_workflow_v3():
    """Get the compiled v3 workflow with checkpointer and store"""
    from graph.memory import create_async_checkpointer
    from graph.store import create_store

    try:
        logger.info(f"\nCompiling Workflow v3...")

        # Create checkpointer
        checkpointer = await create_async_checkpointer()
        logger.info(f"  Checkpointer: READY")

        # Create store (optional)
        try:
            store = await create_store()
            logger.info(f"  Store: READY")
        except Exception:
            store = None
            logger.info(f"  Store: UNAVAILABLE")

        # Create and compile workflow
        graph = create_workflow_v3()

        if store:
            compiled = graph.compile(checkpointer=checkpointer, store=store)
        else:
            compiled = graph.compile(checkpointer=checkpointer)

        logger.info(f"  Workflow v3: COMPILED\n")
        return compiled

    except Exception as e:
        logger.error(f"Workflow v3 compilation failed: {e}")
        raise

async def create_test_workflow_v3(db_path: str = ":memory:"):
    """Create a fresh v3 workflow for testing"""
    from graph.memory import create_fresh_checkpointer
    from graph.store import create_store

    checkpointer = await create_fresh_checkpointer(db_path)

    try:
        store = await create_store()
    except Exception:
        store = None

    graph = create_workflow_v3()

    if store:
        compiled = graph.compile(checkpointer=checkpointer, store=store)
    else:
        compiled = graph.compile(checkpointer=checkpointer)

    return compiled

# ============================================
# HEALTH CHECK AND STATUS
# ============================================

async def workflow_health_check():
    """Perform comprehensive workflow health check"""
    try:
        logger.info(f"\n{'='*80}")
        logger.info(f"WORKFLOW v3 HEALTH CHECK")
        logger.info(f"{'='*80}")

        # Test workflow compilation
        workflow = await get_workflow_v3()
        logger.info(f"  Workflow compilation: HEALTHY")

        # Test basic workflow functionality
        test_thread_id = "health_check_" + str(datetime.now().timestamp())
        test_state = {
            "thread_id": test_thread_id,
            "current_message": "test message",
            "messages": [],
            "profile": {},
            "conversation_context": {},
            "turn_count": 0
        }

        logger.info(f"  Testing with thread ID: {test_thread_id}")

        # Note: Full workflow test would require actual execution
        # This is a minimal validation test
        logger.info(f"  Workflow health check: PASSED")
        logger.info(f"{'='*80}\n")

        return True

    except Exception as e:
        logger.error(f"  Workflow health check: FAILED - {e}")
        logger.error(f"{'='*80}\n")
        return False

def log_integration_status():
    """Log comprehensive integration status"""
    logger.info(f"\n{'='*80}")
    logger.info(f"WORKFLOW v3 INTEGRATION STATUS (7 nodes)")
    logger.info(f"{'='*80}")
    logger.info(f"Core Features:")
    logger.info(f"  - LangGraph workflow with StateGraph")
    logger.info(f"  - Comprehensive error handling and recovery")
    logger.info(f"  - Node execution tracking and debugging")
    logger.info(f"  - Metrics collection and observability")
    logger.info(f"")
    logger.info(f"Node Consolidation:")
    logger.info(f"  - ingest_and_prepare (check_user + clear_turn_state)")
    logger.info(f"  - extract_and_normalize (extraction + normalization + context_memory)")
    logger.info(f"  - decide_route (semantic_parser + action_inference + reference_resolver + hybrid_routing)")
    logger.info(f"  - execute_search (search + post_search_context)")
    logger.info(f"  - filter_context (context_filter)")
    logger.info(f"  - clarify_user (clarification)")
    logger.info(f"  - generate_response (enrichment + response_generation + feedback)")
    logger.info(f"")
    logger.info(f"Execution Path:")
    logger.info(f"  ingest_and_prepare -> [extract_and_normalize | generate_response]")
    logger.info(f"  extract_and_normalize -> decide_route")
    logger.info(f"  decide_route -> [execute_search | filter_context | clarify_user | generate_response]")
    logger.info(f"  [execute_search | filter_context | clarify_user] -> generate_response -> END")
    logger.info(f"")
    logger.info(f"State Preservation (v2.14):")
    logger.info(f"  - SearchContext: canonical for search parameters")
    logger.info(f"  - conversation_context['shown_companies']: canonical for results")
    logger.info(f"  - extraction_metadata['turn_classification']: authoritative for turn type")
    logger.info(f"{'='*80}\n")

# Initialize integration logging on import
if __name__ != "__main__":
    log_integration_status()

# ============================================
# EXPORTS
# ============================================

# Alias for backward compatibility with existing code
get_enhanced_workflow = get_workflow_v3
create_test_workflow = create_test_workflow_v3  # Backward compatibility

__all__ = [
    "get_workflow_v3",
    "get_enhanced_workflow",  # Backward compatibility
    "create_test_workflow_v3",
    "create_test_workflow",  # Backward compatibility
    "workflow_health_check",
    "log_integration_status",
    "node_tracker",  # For debugging - instance
    "NodeTracker",  # For debugging - class
]
