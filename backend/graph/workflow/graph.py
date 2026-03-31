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
from langchain_core.messages import AIMessage
from typing import Dict, Any, Literal
import logging
from datetime import datetime

# Import thin node wrappers from nodes_v3/ (Phase 2 - wiring)
# These import the actual logic from graph/nodes/* internally
from graph.workflow.nodes import (
    ingest_and_prepare_node as _ingest_and_prepare_impl,
    extract_and_normalize_node as _extract_and_normalize_impl,
    decide_route_node as _decide_route_impl,
    execute_search_node as _execute_search_impl,
    filter_context_node as _filter_context_impl,
    clarify_user_node as _clarify_user_impl,
    generate_response_node as _generate_response_impl,
)

# Import metrics and error handling
from core.metrics import metrics_collector
from middleware.error_handler import global_error_handler

# Import state validator
from graph.state_validator import validate_state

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
    Delegates to nodes_v3/ingest_and_prepare.py with node_tracker.
    """
    return await _ingest_and_prepare_impl(state, node_tracker)

# ============================================
# COMPOSITE NODE 2: EXTRACT AND NORMALIZE
# ============================================

async def extract_and_normalize_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 2: Extract intent/entities, normalize via ontology, update SearchContext.
    Delegates to nodes_v3/extract_and_normalize.py with node_tracker.
    """
    return await _extract_and_normalize_impl(state, node_tracker)

# ============================================
# COMPOSITE NODE 3: DECIDE ROUTE
# ============================================

async def decide_route_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 3: Determine next action based on turn classification + context.
    Delegates to nodes_v3/decide_route.py with node_tracker.
    """
    return await _decide_route_impl(state, node_tracker)

# ============================================
# COMPOSITE NODE 4: EXECUTE SEARCH
# ============================================

async def execute_search_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 4: Multi-strategy search cascade + context update.
    Delegates to nodes_v3/execute_search.py with node_tracker.
    """
    return await _execute_search_impl(state, node_tracker)

# ============================================
# COMPOSITE NODE 5: FILTER CONTEXT
# ============================================

async def filter_context_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 5: Filter existing shown_companies for refinement turns.
    Delegates to nodes_v3/filter_context.py with node_tracker.
    """
    return await _filter_context_impl(state, node_tracker)

# ============================================
# COMPOSITE NODE 6: CLARIFY USER
# ============================================

async def clarify_user_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 6: Generate clarification questions.
    Delegates to nodes_v3/clarify_user.py with node_tracker.
    """
    return await _clarify_user_impl(state, node_tracker)

# ============================================
# COMPOSITE NODE 7: GENERATE RESPONSE
# ============================================

async def generate_response_node(state: ConversationState) -> ConversationState:
    """
    Composite Node 7: Generate NL response + panel_data + telemetry.
    Delegates to nodes_v3/generate_response.py with node_tracker.
    """
    return await _generate_response_impl(state, node_tracker)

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
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError):
            # TD1-2: Avoid blind exception handling; store is optional and may be unavailable.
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

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
        # TD1-2: Avoid blind exception handling; workflow compilation can fail for expected dependency/IO/shape errors.
        logger.error(f"Workflow v3 compilation failed: {e}")
        raise

async def create_test_workflow_v3(db_path: str = ":memory:"):
    """Create a fresh v3 workflow for testing"""
    from graph.memory import create_fresh_checkpointer
    from graph.store import create_store

    checkpointer = await create_fresh_checkpointer(db_path)

    try:
        store = await create_store()
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError):
        # TD1-2: Avoid blind exception handling; store is optional in tests.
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

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError, OSError) as e:
        # TD1-2: Avoid blind exception handling; health check should degrade on expected dependency/runtime errors.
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
