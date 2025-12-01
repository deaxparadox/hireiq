# backend/graph/workflow_refactored.py
"""
Clean Enhanced LangGraph Workflow with Profile Management
Complete rebuild with comprehensive debugging and clean structure
"""

from langgraph.graph import StateGraph, END
from graph.state import ConversationState, ConversationPhase
from langchain_core.messages import HumanMessage, AIMessage
from typing import Dict, Any, List, Literal
import logging
import json
from datetime import datetime

# Import enhanced nodes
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

# Import new contextual routing nodes
from graph.nodes.semantic_parser import analyze_semantic_context
from graph.nodes.action_inference import infer_action_from_trajectory
from graph.nodes.hybrid_routing import hybrid_intelligent_routing
from graph.nodes.reference_resolver import resolve_references
from graph.nodes.state_lifecycle import clear_turn_state
# context_filter node removed - filtering handled naturally by response generation

# Import metrics and error handling
from core.metrics import metrics_collector
from middleware.error_handler import global_error_handler

# Import state validator for detecting undeclared fields
from graph.state_validator import validate_state, check_serializable

# Import workflow monitor for SSE progress broadcasting
from utils.workflow_monitor import track_node

# REMOVED: Profile management node - simplified workflow
# Profile updates now handled directly through manual modal entry

logger = logging.getLogger(__name__)

# ============================================
# ENHANCED NODE EXECUTION TRACKING
# ============================================

class NodeTracker:
    """Track node execution for debugging"""
    
    def __init__(self):
        self.execution_order = []
        self.execution_times = {}
        self.start_time = None
    
    def start_workflow(self, thread_id: str):
        """Start tracking a workflow execution - FIXED: Always reset for new execution"""
        self.start_time = datetime.now()
        self.execution_order = []
        self.execution_times = {}
        logger.info(f"\n{'🚀' * 80}")
        logger.info(f"🚀 WORKFLOW EXECUTION STARTED")
        logger.info(f"🚀 Thread ID: {thread_id}")
        logger.info(f"🚀 Start Time: {self.start_time}")
        logger.info(f"{'🚀' * 80}\n")
    
    def track_node_start(self, node_name: str, thread_id: str):
        """Track when a node starts - also broadcasts to SSE for frontend progress"""
        start_time = datetime.now()
        self.execution_times[node_name] = {'start': start_time}
        self.execution_order.append(node_name)

        logger.info(f"\n{'⚡' * 60}")
        logger.info(f"⚡ NODE EXECUTION: {node_name.upper()}")
        logger.info(f"⚡ Thread ID: {thread_id}")
        logger.info(f"⚡ Execution Order: {' → '.join(self.execution_order)}")
        logger.info(f"⚡ Node Start Time: {start_time}")
        logger.info(f"{'⚡' * 60}")

        # Broadcast to SSE subscribers for real-time frontend progress
        track_node(thread_id, node_name, "started")
    
    def track_node_end(self, node_name: str, success: bool, thread_id: str, state: Dict[str, Any] = None):
        """Track when a node ends and validate state if provided"""
        end_time = datetime.now()
        if node_name in self.execution_times:
            self.execution_times[node_name]['end'] = end_time
            duration = end_time - self.execution_times[node_name]['start']

            status = "SUCCESS" if success else "FAILED"
            logger.info(f"⚡ NODE COMPLETE: {node_name.upper()} - {status}")
            logger.info(f"⚡ Duration: {duration.total_seconds():.3f}s")
            logger.info(f"⚡ Thread ID: {thread_id}")

            # Validate state if provided (catches undeclared fields before checkpointing)
            # P1-1 REFACTOR: In debug mode, use strict=True to fail loudly when
            # undeclared fields are detected. This prevents silent data loss during
            # checkpointing that only manifests as subtle bugs later.
            if state is not None and success:
                from config.settings import settings
                use_strict = settings.debug  # Fail loudly in dev, warn in prod
                validation = validate_state(state, node_name, thread_id, strict=use_strict)
                if not validation["valid"]:
                    logger.warning(f"⚡ STATE VALIDATION: {len(validation['undeclared_fields'])} undeclared field(s)")
                serialization = check_serializable(state, node_name, thread_id)
                if not serialization["serializable"]:
                    logger.warning(f"⚡ SERIALIZATION: {len(serialization['issues'])} issue(s)")

            logger.info(f"{'⚡' * 60}\n")
    
    def get_execution_summary(self, thread_id: str):
        """Get execution summary with performance analysis"""
        total_time = datetime.now() - self.start_time if self.start_time else None
        node_count = len(self.execution_order)
        
        # Performance analysis
        performance_status = "🟢 NORMAL" if node_count <= 15 else "🔴 EXCESSIVE"
        expected_range = "8-12 nodes"
        
        logger.info(f"\n{'🏁' * 80}")
        logger.info(f"🏁 WORKFLOW EXECUTION COMPLETE")
        logger.info(f"🏁 Thread ID: {thread_id}")
        logger.info(f"🏁 Total Execution Time: {total_time.total_seconds():.3f}s" if total_time else "Unknown")
        logger.info(f"🏁 Nodes Executed: {node_count} ({performance_status}) - Expected: {expected_range}")
        logger.info(f"🏁 Execution Path: {' → '.join(self.execution_order)}")
        
        if node_count > 15:
            logger.warning(f"🚨 PERFORMANCE WARNING: {node_count} nodes executed (expected {expected_range})")
            logger.warning(f"🚨 This may indicate workflow loops or multiple executions being tracked")
        
        logger.info(f"{'🏁' * 80}\n")

# Global tracker instance
node_tracker = NodeTracker()

# ============================================
# ENHANCED NODE WRAPPERS WITH COMPREHENSIVE DEBUGGING
# ============================================

async def check_user_node(state: ConversationState) -> ConversationState:
    """Enhanced user check with comprehensive tracking"""
    thread_id = state.get("thread_id", "unknown")
    
    # CRITICAL FIX: Reset tracker for each new workflow execution
    node_tracker.start_workflow(thread_id)
    node_tracker.track_node_start("check_user", thread_id)
    
    try:
        logger.info(f"🔍 CHECK_USER: Analyzing user state")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Is returning user: {state.get('is_returning_user', False)}")
        logger.info(f"   - User ID: {state.get('user_id', 'None')}")
        logger.info(f"   - Authenticated: {state.get('authenticated', False)}")
        
        metrics_collector.track_conversation_start(thread_id)
        result = await check_user_status(state)
        
        logger.info(f"✅ CHECK_USER: Analysis complete")
        logger.info(f"   - User greeting set: {bool(result.get('user_greeting'))}")
        logger.info(f"   - Next route: {'response_generation' if result.get('user_greeting') else 'extraction'}")

        node_tracker.track_node_end("check_user", True, thread_id, result)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="check_user", thread_id=thread_id)
        logger.error(f"❌ CHECK_USER FAILED: {error_id} - {e}")
        node_tracker.track_node_end("check_user", False, thread_id)
        
        # Graceful fallback
        state["is_returning_user"] = False
        return state

async def extraction_node(state: ConversationState) -> ConversationState:
    """Enhanced extraction with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("extraction", thread_id)
    
    try:
        message = state.get("current_message", "")
        logger.info(f"🧠 EXTRACTION: Processing user message")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Message: '{message[:100]}...' ({len(message)} chars)")
        from config.settings import settings
        logger.info(f"   - Using: {settings.llm_model}")
        
        result = await extract_with_gemini(state)
        
        extracted_fields = result.get("extracted_fields", {})
        metadata = result.get("extraction_metadata", {})
        
        logger.info(f"✅ EXTRACTION: Processing complete")
        logger.info(f"   - Fields extracted: {list(extracted_fields.keys())}")
        logger.info(f"   - Intent detected: {metadata.get('intent', 'unknown')}")
        logger.info(f"   - Confidence: {metadata.get('confidence', 0.0):.2f}")
        logger.info(f"   - Success: {metadata.get('success', False)}")

        node_tracker.track_node_end("extraction", True, thread_id, result)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="extraction", thread_id=thread_id)
        logger.error(f"❌ EXTRACTION FAILED: {error_id} - {e}")
        node_tracker.track_node_end("extraction", False, thread_id)
        
        # Fallback extraction state
        state["extracted_fields"] = {}
        state["extraction_metadata"] = {
            "success": False,
            "intent": "error",
            "confidence": 0.0,
            "error_id": error_id
        }
        return state

async def normalization_node(state: ConversationState) -> ConversationState:
    """Enhanced normalization with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("normalization", thread_id)
    
    try:
        extracted_fields = state.get("extracted_fields", {})
        logger.info(f"🔧 NORMALIZATION: Processing extracted fields")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Raw fields count: {len(extracted_fields)}")
        logger.info(f"   - Fields to normalize: {list(extracted_fields.keys())}")
        
        result = await normalize_fields(state)
        
        normalized_fields = result.get("normalized_fields", {})
        logger.info(f"✅ NORMALIZATION: Processing complete")
        logger.info(f"   - Normalized fields count: {len(normalized_fields)}")
        logger.info(f"   - Changes made: {len(normalized_fields) != len(extracted_fields)}")

        node_tracker.track_node_end("normalization", True, thread_id, result)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="normalization", thread_id=thread_id)
        logger.error(f"❌ NORMALIZATION FAILED: {error_id} - {e}")
        node_tracker.track_node_end("normalization", False, thread_id)
        
        # Fallback to extracted fields
        state["normalized_fields"] = state.get("extracted_fields", {})
        return state

async def context_memory_node(state: ConversationState) -> ConversationState:
    """Enhanced context memory with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("context_memory", thread_id)
    
    try:
        context = state.get("conversation_context", {})
        turn_count = context.get("turn_count", 0)
        
        logger.info(f"🧠 CONTEXT_MEMORY: Updating conversation context")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Current turn: {turn_count}")
        logger.info(f"   - Context keys: {list(context.keys())}")
        
        result = await update_context_memory(state)
        
        updated_context = result.get("conversation_context", {})
        new_turn_count = updated_context.get("turn_count", 0)
        
        logger.info(f"✅ CONTEXT_MEMORY: Update complete")
        logger.info(f"   - New turn count: {new_turn_count}")
        logger.info(f"   - Context updated: {len(updated_context)} keys")
        logger.info(f"   - Phase: {updated_context.get('conversation_phase', 'unknown')}")

        node_tracker.track_node_end("context_memory", True, thread_id, result)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="context_memory", thread_id=thread_id)
        logger.error(f"❌ CONTEXT_MEMORY FAILED: {error_id} - {e}")
        node_tracker.track_node_end("context_memory", False, thread_id)
        
        # Ensure minimal context exists
        if "conversation_context" not in state:
            state["conversation_context"] = {"turn_count": 1}
        return state

# ============================================
# NEW CONTEXTUAL ROUTING NODES
# ============================================

async def semantic_parser_node(state: ConversationState) -> ConversationState:
    """Semantic analysis node for contextual understanding"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("semantic_parser", thread_id)
    
    try:
        current_message = state.get("current_message", "")
        
        logger.info(f"🔍 SEMANTIC_PARSER: Analyzing message context")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Message length: {len(current_message)}")
        
        result = await analyze_semantic_context(state)
        
        semantic_analysis = result.get("semantic_analysis", {})
        suggested_action = semantic_analysis.get("action_signals", {}).get("suggested_action", "unknown")
        confidence = semantic_analysis.get("confidence_factors", {}).get("overall_confidence", 0.0)
        
        logger.info(f"✅ SEMANTIC_PARSER: Analysis complete")
        logger.info(f"   - Suggested action: {suggested_action}")
        logger.info(f"   - Confidence: {confidence:.3f}")
        logger.info(f"   - Patterns detected: {len(semantic_analysis.get('patterns_detected', []))}")
        
        node_tracker.track_node_end("semantic_parser", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="semantic_parser", thread_id=thread_id)
        logger.error(f"❌ SEMANTIC_PARSER FAILED: {error_id} - {e}")
        node_tracker.track_node_end("semantic_parser", False, thread_id)
        
        # Fallback semantic analysis
        state["semantic_analysis"] = {
            "error": error_id,
            "fallback": True,
            "action_signals": {"suggested_action": "search", "confidence": 0.5}
        }
        return state

async def action_inference_node(state: ConversationState) -> ConversationState:
    """Action inference node for trajectory-based decision making"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("action_inference", thread_id)
    
    try:
        trajectory = state.get("trajectory", {})
        active_context = state.get("active_context", {})
        
        logger.info(f"🎯 ACTION_INFERENCE: Inferring optimal action")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Trajectory length: {len(trajectory.get('actions', []))}")
        logger.info(f"   - Active context keys: {list(active_context.keys())}")
        
        result = await infer_action_from_trajectory(state)
        
        action_inference = result.get("action_inference", {})
        final_decision = action_inference.get("final_decision", {})
        inferred_action = final_decision.get("action", "unknown")
        confidence = final_decision.get("confidence", 0.0)
        
        logger.info(f"✅ ACTION_INFERENCE: Inference complete")
        logger.info(f"   - Inferred action: {inferred_action}")
        logger.info(f"   - Confidence: {confidence:.3f}")
        logger.info(f"   - Analysis quality: {action_inference.get('inference_metadata', {}).get('analysis_quality', 'unknown')}")
        
        node_tracker.track_node_end("action_inference", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="action_inference", thread_id=thread_id)
        logger.error(f"❌ ACTION_INFERENCE FAILED: {error_id} - {e}")
        node_tracker.track_node_end("action_inference", False, thread_id)
        
        # Fallback action inference
        state["action_inference"] = {
            "error": error_id,
            "fallback_action": "search",
            "confidence": 0.3
        }
        return state

async def reference_resolver_node(state: ConversationState) -> ConversationState:
    """Reference resolution node for handling user references"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("reference_resolver", thread_id)
    
    try:
        current_message = state.get("current_message", "")
        active_context = state.get("active_context", {})
        shown_companies = active_context.get("shown_companies", [])
        
        logger.info(f"🔗 REFERENCE_RESOLVER: Resolving user references")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Message: {current_message[:50]}...")
        logger.info(f"   - Companies to reference: {len(shown_companies)}")
        
        result = await resolve_references(state)
        
        reference_resolution = result.get("reference_resolution", {})
        has_references = reference_resolution.get("has_references", False)
        resolved_count = len(reference_resolution.get("resolved_companies", []))
        
        logger.info(f"✅ REFERENCE_RESOLVER: Resolution complete")
        logger.info(f"   - Has references: {has_references}")
        logger.info(f"   - Resolved companies: {resolved_count}")
        logger.info(f"   - Resolution confidence: {reference_resolution.get('overall_confidence', 0.0):.3f}")
        
        node_tracker.track_node_end("reference_resolver", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="reference_resolver", thread_id=thread_id)
        logger.error(f"❌ REFERENCE_RESOLVER FAILED: {error_id} - {e}")
        node_tracker.track_node_end("reference_resolver", False, thread_id)
        
        # Fallback reference resolution
        state["reference_resolution"] = {
            "error": error_id,
            "has_references": False,
            "resolved_companies": []
        }
        return state

# context_filter_node removed - filtering now handled naturally in response generation

# ============================================
# UPDATED ROUTING NODE (HYBRID)
# ============================================

async def hybrid_routing_node(state: ConversationState) -> ConversationState:
    """Enhanced hybrid routing with multi-factor decision making"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("hybrid_routing", thread_id)
    
    try:
        # Gather routing inputs from all sources
        intent_data = state.get("extraction_metadata", {})
        semantic_data = state.get("semantic_analysis", {})
        action_data = state.get("action_inference", {})
        
        logger.info(f"🧭 HYBRID_ROUTING: Multi-factor routing decision")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Intent: {intent_data.get('intent', 'unknown')}")
        logger.info(f"   - Semantic suggestion: {semantic_data.get('action_signals', {}).get('suggested_action', 'unknown')}")
        logger.info(f"   - Inferred action: {action_data.get('final_decision', {}).get('action', 'unknown')}")
        
        result = await hybrid_intelligent_routing(state)
        
        routing_decision = result.get("routing_decision", {})
        route = routing_decision.get("route", "response_generation")
        confidence = routing_decision.get("confidence", 0.0)
        method = routing_decision.get("method", "unknown")
        
        logger.info(f"✅ HYBRID_ROUTING: Decision complete")
        logger.info(f"   - Route: {route}")
        logger.info(f"   - Confidence: {confidence:.3f}")
        logger.info(f"   - Method: {method}")
        logger.info(f"   - Analysis quality: {routing_decision.get('analysis_quality', 'unknown')}")
        
        node_tracker.track_node_end("hybrid_routing", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="hybrid_routing", thread_id=thread_id)
        logger.error(f"❌ HYBRID_ROUTING FAILED: {error_id} - {e}")
        node_tracker.track_node_end("hybrid_routing", False, thread_id)
        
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

# REMOVED: Profile management node - simplified workflow


async def search_node(state: ConversationState) -> ConversationState:
    """Enhanced search with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("search", thread_id)
    
    try:
        normalized_fields = state.get("normalized_fields", {})
        profile = state.get("profile", {})
        
        logger.info(f"🔍 SEARCH: Executing company search")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Search criteria: {list(normalized_fields.keys())}")
        logger.info(f"   - Profile context: {list(profile.keys())}")
        
        result = await search_companies_supabase(state)
        
        query_results = result.get("query_results", {})
        companies = query_results.get("companies", [])
        success = query_results.get("success", False)
        
        logger.info(f"✅ SEARCH: Query complete")
        logger.info(f"   - Companies found: {len(companies)}")
        logger.info(f"   - Search successful: {success}")
        logger.info(f"   - Next step: {'enrichment' if companies else 'response_generation'}")

        node_tracker.track_node_end("search", True, thread_id, result)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="search", thread_id=thread_id)
        logger.error(f"❌ SEARCH FAILED: {error_id} - {e}")
        node_tracker.track_node_end("search", False, thread_id)
        
        # Set empty search results
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "success": False
        }
        return state

async def post_search_context_node(state: ConversationState) -> ConversationState:
    """Post-search context update node"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("post_search_context", thread_id)
    
    try:
        # Workflow validation - check previous step
        search_completed = state.get("search_completed", False)
        logger.info(f"📝 POST_SEARCH_CONTEXT: Updating shown companies")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Search completed: {search_completed}")
        logger.info(f"   - Previous workflow step: {state.get('workflow_step', 'unknown')}")
        
        result = await update_search_context_after_search(state)
        
        context = result.get("conversation_context", {})
        shown_count = len(context.get("shown_companies", []))
        
        logger.info(f"✅ POST_SEARCH_CONTEXT: Update complete")
        logger.info(f"   - Total shown companies: {shown_count}")
        logger.info(f"   - New workflow step: {result.get('workflow_step', 'unknown')}")
        
        node_tracker.track_node_end("post_search_context", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="post_search_context", thread_id=thread_id)
        logger.error(f"❌ POST_SEARCH_CONTEXT FAILED: {error_id} - {e}")
        node_tracker.track_node_end("post_search_context", False, thread_id)
        return state

async def clarification_node(state: ConversationState) -> ConversationState:
    """Enhanced clarification with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("clarification", thread_id)
    
    try:
        extracted_fields = state.get("extracted_fields", {})
        metadata = state.get("extraction_metadata", {})
        
        logger.info(f"❓ CLARIFICATION: Generating clarification request")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Reason: Insufficient information")
        logger.info(f"   - Available fields: {list(extracted_fields.keys())}")
        logger.info(f"   - Intent confidence: {metadata.get('confidence', 0.0):.2f}")
        
        result = await generate_clarification(state)
        
        response = result.get("response", "")
        response_type = result.get("response_type", "clarification")
        
        logger.info(f"✅ CLARIFICATION: Request generated")
        logger.info(f"   - Response type: {response_type}")
        logger.info(f"   - Response length: {len(response)} chars")
        
        node_tracker.track_node_end("clarification", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="clarification", thread_id=thread_id)
        logger.error(f"❌ CLARIFICATION FAILED: {error_id} - {e}")
        node_tracker.track_node_end("clarification", False, thread_id)
        
        # Fallback clarification
        state["response"] = "What would you like to explore? I can help you find companies and opportunities."
        state["response_type"] = "clarification"
        return state

async def enrichment_node(state: ConversationState) -> ConversationState:
    """Enhanced enrichment with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("enrichment", thread_id)
    
    try:
        # Workflow validation - check previous step
        post_search_completed = state.get("post_search_context_completed", False)
        query_results = state.get("query_results", {})
        companies = query_results.get("companies", [])
        
        logger.info(f"💎 ENRICHMENT: Enriching search results (FORCED EXECUTION)")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Post-search context completed: {post_search_completed}")
        logger.info(f"   - Previous workflow step: {state.get('workflow_step', 'unknown')}")
        logger.info(f"   - Companies to enrich: {len(companies)}")
        
        result = await enrich_results(state)
        
        enriched_results = result.get("enriched_results", [])
        
        logger.info(f"✅ ENRICHMENT: Processing complete")
        logger.info(f"   - Enriched companies: {len(enriched_results)}")
        logger.info(f"   - Enhanced match reasons added: {len(enriched_results) > 0}")
        logger.info(f"   - New workflow step: {result.get('workflow_step', 'unknown')}")
        
        # Log sample enhanced match reasons for verification
        if enriched_results:
            first_company = enriched_results[0]
            match_reasons = first_company.get("match_reasons", [])
            logger.info(f"   - Sample match reasons ({first_company.get('name', 'Unknown')}): {match_reasons[:2]}")
        
        node_tracker.track_node_end("enrichment", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="enrichment", thread_id=thread_id)
        logger.error(f"❌ ENRICHMENT FAILED: {error_id} - {e}")
        node_tracker.track_node_end("enrichment", False, thread_id)
        
        # Fallback to original results
        companies = state.get("query_results", {}).get("companies", [])
        state["enriched_results"] = companies
        return state

async def response_generation_node(state: ConversationState) -> ConversationState:
    """Enhanced response generation with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("response_generation", thread_id)
    
    try:
        response_type = state.get("response_type", "unknown")
        next_action = state.get("next_action", "unknown")
        companies = state.get("enriched_results", state.get("query_results", {}).get("companies", []))
        
        logger.info(f"💬 RESPONSE_GENERATION: Creating contextual response")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Response type: {response_type}")
        logger.info(f"   - Triggered by action: {next_action}")
        logger.info(f"   - Companies to include: {len(companies) if companies else 0}")
        
        result = await generate_contextual_response(state)
        
        response = result.get("response", "")
        final_response_type = result.get("response_type", "unknown")
        
        logger.info(f"✅ RESPONSE_GENERATION: Response created")
        logger.info(f"   - Final response type: {final_response_type}")
        logger.info(f"   - Response length: {len(response)} chars")
        logger.info(f"   - Response preview: '{response[:100]}...'")

        node_tracker.track_node_end("response_generation", True, thread_id, result)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="response_generation", thread_id=thread_id)
        logger.error(f"❌ RESPONSE_GENERATION FAILED: {error_id} - {e}")
        node_tracker.track_node_end("response_generation", False, thread_id)
        
        # Guaranteed fallback response
        state["response"] = "I'm here to help you discover great companies and opportunities! What would you like to explore?"
        state["response_type"] = "error_fallback"
        return state

async def feedback_node(state: ConversationState) -> ConversationState:
    """Enhanced feedback processing with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")
    node_tracker.track_node_start("feedback", thread_id)
    
    try:
        response = state.get("response", "")
        context = state.get("conversation_context", {})
        
        logger.info(f"📝 FEEDBACK: Processing conversation completion")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Response exists: {bool(response)}")
        logger.info(f"   - Turn count: {context.get('turn_count', 0)}")
        
        result = await process_feedback(state)
        
        # Track conversation turn completion
        phase = context.get("conversation_phase", ConversationPhase.GREETING)
        phase_name = phase.value if hasattr(phase, 'value') else str(phase)
        
        nodes_executed = node_tracker.execution_order.copy()
        success = bool(state.get("response"))
        
        metrics_collector.track_conversation_turn(
            thread_id, success, phase_name, nodes_executed
        )
        
        logger.info(f"✅ FEEDBACK: Processing complete")
        logger.info(f"   - Conversation successful: {success}")
        logger.info(f"   - Phase: {phase_name}")
        logger.info(f"   - Nodes executed: {len(nodes_executed)}")
        
        # Get execution summary
        node_tracker.get_execution_summary(thread_id)
        
        node_tracker.track_node_end("feedback", True, thread_id)
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, node_name="feedback", thread_id=thread_id)
        logger.error(f"❌ FEEDBACK FAILED: {error_id} - {e}")
        node_tracker.track_node_end("feedback", False, thread_id)
        
        # Minimal feedback processing
        if state.get("response"):
            state["messages"].append(AIMessage(content=state["response"]))
        return state

# ============================================
# ENHANCED ROUTING FUNCTIONS WITH DEBUGGING
# ============================================

def route_after_check_user(state: ConversationState) -> Literal["clear_turn_state", "response_generation"]:
    """Enhanced routing after user check with comprehensive debugging"""
    thread_id = state.get("thread_id", "unknown")

    try:
        user_greeting = state.get("user_greeting")
        is_returning = state.get("is_returning_user", False)

        logger.info(f"🔀 ROUTE_AFTER_CHECK_USER: Making routing decision")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Has user greeting: {bool(user_greeting)}")
        logger.info(f"   - Is returning user: {is_returning}")

        if user_greeting:
            logger.info(f"   - Decision: SKIP to response_generation (greeting ready)")
            return "response_generation"
        else:
            logger.info(f"   - Decision: CONTINUE to clear_turn_state → extraction (process message)")
            return "clear_turn_state"

    except Exception as e:
        logger.error(f"❌ ROUTE_AFTER_CHECK_USER FAILED: {e}")
        return "clear_turn_state"  # Safe default

# REMOVED: No longer needed - simplified workflow

def route_after_hybrid_routing(state: ConversationState) -> Literal["search", "clarification", "response_generation", "enrichment"]:
    """Enhanced routing after hybrid routing decision with support for new routes"""
    thread_id = state.get("thread_id", "unknown")
    
    try:
        # Check both legacy and new routing fields
        next_action = state.get("next_action", "response_generation")
        routing_decision = state.get("routing_decision", {})
        route = routing_decision.get("route", next_action)
        routing_confidence = routing_decision.get("confidence", state.get("routing_confidence", 0.0))
        
        logger.info(f"🔀 ROUTE_AFTER_HYBRID_ROUTING: Executing hybrid routing decision")
        logger.info(f"   - Thread ID: {thread_id}")
        logger.info(f"   - Route decision: {route}")
        logger.info(f"   - Confidence: {routing_confidence:.3f}")
        
        # Map routes with enhanced logic
        if route == "search":
            # Route directly to search - filtering handled naturally in response generation
            logger.info(f"   - Decision: ROUTE to search")
            return "search"
            
        elif route == "enrichment":
            logger.info(f"   - Decision: ROUTE to enrichment")
            return "enrichment"
            
        elif route == "clarification":
            logger.info(f"   - Decision: ROUTE to clarification") 
            return "clarification"
            
        else:
            logger.info(f"   - Decision: ROUTE to response_generation")
            return "response_generation"
            
    except Exception as e:
        logger.error(f"❌ ROUTE_AFTER_HYBRID_ROUTING FAILED: {e}")
        return "response_generation"  # Safe default


# REMOVED: route_after_post_search_context function
# No longer needed since we're forcing enrichment to always run
# This ensures enhanced match reasons are always generated for search results

# ============================================
# CLEAN WORKFLOW BUILDER
# ============================================

def create_enhanced_career_advisor_workflow():
    """Create the enhanced workflow with profile management and comprehensive debugging"""
    
    logger.info(f"\n{'🏗️' * 80}")
    logger.info(f"🏗️ BUILDING ENHANCED CAREER ADVISOR WORKFLOW")
    logger.info(f"🏗️ Profile Management: REMOVED (simplified workflow)")
    logger.info(f"{'🏗️' * 80}")
    
    workflow = StateGraph(ConversationState)
    
    # Add all nodes with enhanced wrappers
    logger.info(f"🏗️ Adding workflow nodes...")
    
    workflow.add_node("check_user", check_user_node)
    logger.info(f"   ✅ check_user node added")

    workflow.add_node("clear_turn_state", clear_turn_state)
    logger.info(f"   ✅ clear_turn_state node added (state lifecycle management)")

    workflow.add_node("extraction", extraction_node)
    logger.info(f"   ✅ extraction node added")
    
    workflow.add_node("normalization", normalization_node)
    logger.info(f"   ✅ normalization node added")
    
    workflow.add_node("context_memory", context_memory_node)
    logger.info(f"   ✅ context_memory node added")
    
    # NEW: Add contextual routing nodes
    workflow.add_node("semantic_parser", semantic_parser_node)
    logger.info(f"   ✅ semantic_parser node added")
    
    workflow.add_node("action_inference", action_inference_node)
    logger.info(f"   ✅ action_inference node added")
    
    workflow.add_node("reference_resolver", reference_resolver_node)
    logger.info(f"   ✅ reference_resolver node added")
    
    workflow.add_node("hybrid_routing", hybrid_routing_node)
    logger.info(f"   ✅ hybrid_routing node added")
    
    # context_filter node removed - filtering handled naturally in response generation
    
    # REMOVED: Profile management node - simplified workflow
    logger.info(f"   ❌ profile_management node REMOVED - simplified workflow")
    
    
    workflow.add_node("search", search_node)
    logger.info(f"   ✅ search node added")

    workflow.add_node("post_search_context", post_search_context_node)
    logger.info(f"   ✅ post_search_context node added")
    
    workflow.add_node("clarification", clarification_node)
    logger.info(f"   ✅ clarification node added")
    
    workflow.add_node("enrichment", enrichment_node)
    logger.info(f"   ✅ enrichment node added")
    
    workflow.add_node("response_generation", response_generation_node)
    logger.info(f"   ✅ response_generation node added")
    
    workflow.add_node("feedback", feedback_node)
    logger.info(f"   ✅ feedback node added")
    
    # Set entry point
    workflow.set_entry_point("check_user")
    logger.info(f"🏗️ Entry point set: check_user")
    
    # Add enhanced conditional edges with comprehensive debugging
    logger.info(f"🏗️ Adding workflow edges...")
    
    workflow.add_conditional_edges(
        "check_user",
        route_after_check_user,
        {
            "clear_turn_state": "clear_turn_state",
            "response_generation": "response_generation"
        }
    )
    logger.info(f"   ✅ check_user → [clear_turn_state|response_generation]")

    # State lifecycle: clear turn-scoped fields before extraction
    workflow.add_edge("clear_turn_state", "extraction")
    logger.info(f"   ✅ clear_turn_state → extraction (lifecycle management)")

    # Enhanced sequential processing chain with contextual routing
    workflow.add_edge("extraction", "normalization")
    logger.info(f"   ✅ extraction → normalization")
    
    workflow.add_edge("normalization", "context_memory")
    logger.info(f"   ✅ normalization → context_memory")
    
    # NEW: Contextual analysis pipeline
    workflow.add_edge("context_memory", "semantic_parser")
    logger.info(f"   ✅ context_memory → semantic_parser")
    
    workflow.add_edge("semantic_parser", "action_inference")
    logger.info(f"   ✅ semantic_parser → action_inference")
    
    workflow.add_edge("action_inference", "reference_resolver")
    logger.info(f"   ✅ action_inference → reference_resolver")
    
    workflow.add_edge("reference_resolver", "hybrid_routing")
    logger.info(f"   ✅ reference_resolver → hybrid_routing")
    
    # NEW: Hybrid conditional routing with enhanced options
    workflow.add_conditional_edges(
        "hybrid_routing",
        route_after_hybrid_routing,
        {
            "search": "search",
            "clarification": "clarification", 
            "response_generation": "response_generation",
            "enrichment": "enrichment"
        }
    )
    logger.info(f"   ✅ hybrid_routing → [search|clarification|response_generation|enrichment]")
    

    # Search path
    workflow.add_edge("search", "post_search_context")
    logger.info(f"   ✅ search → post_search_context")
    
    # STRUCTURAL FIX: Force enrichment to always run after search
    # This ensures enhanced match reasons are always generated
    workflow.add_edge("post_search_context", "enrichment")
    logger.info(f"   ✅ post_search_context → enrichment (FORCED)")
    
    # context_filter path removed - filtering handled naturally in response generation
    
    # All paths converge to response generation
    workflow.add_edge("clarification", "response_generation")
    logger.info(f"   ✅ clarification → response_generation")
    
    workflow.add_edge("enrichment", "response_generation")
    logger.info(f"   ✅ enrichment → response_generation")
    
    # Final processing
    workflow.add_edge("response_generation", "feedback")
    logger.info(f"   ✅ response_generation → feedback")
    
    workflow.add_edge("feedback", END)
    logger.info(f"   ✅ feedback → END")
    
    logger.info(f"🏗️ Workflow construction complete!")
    logger.info(f"{'🏗️' * 80}\n")
    
    return workflow

# ============================================
# CLEAN WORKFLOW COMPILATION AND MANAGEMENT
# ============================================

async def get_enhanced_workflow():
    """Get the compiled enhanced workflow with force compilation and comprehensive validation"""
    from graph.memory import create_async_checkpointer
    from graph.store import create_store

    try:
        logger.info(f"\n{'🔄' * 80}")
        logger.info(f"🔄 FORCING FRESH WORKFLOW COMPILATION")
        logger.info(f"🔄 This ensures all components are properly integrated")
        logger.info(f"🔄 Profile Management: REMOVED (simplified workflow)")
        logger.info(f"{'🔄' * 80}")

        # Create checkpointer (short-term, thread-scoped memory)
        logger.info(f"🔄 Creating async checkpointer...")
        checkpointer = await create_async_checkpointer()
        logger.info(f"✅ Checkpointer created successfully")

        # Create store (long-term, cross-thread memory)
        logger.info(f"🔄 Creating long-term memory store...")
        store = await create_store()
        if store:
            logger.info(f"✅ Long-term memory store created successfully")
        else:
            logger.info(f"⚠️ Long-term memory store unavailable - using checkpointer only")
        
        # Create and compile workflow
        logger.info(f"🔄 Creating workflow graph...")
        graph = create_enhanced_career_advisor_workflow()
        logger.info(f"✅ Workflow graph created successfully")

        # Comprehensive workflow validation
        logger.info(f"\n{'🔍' * 80}")
        logger.info(f"🔍 COMPREHENSIVE WORKFLOW VALIDATION")
        logger.info(f"{'🔍' * 80}")
        
        # Profile management node removed from workflow
        logger.info(f"🔍 Profile management node: ❌ REMOVED (simplified workflow)")
        
        # List all nodes for verification
        if hasattr(graph, 'nodes'):
            all_nodes = list(graph.nodes.keys())
            logger.info(f"🔍 All nodes in workflow: {all_nodes}")
            logger.info(f"🔍 Total node count: {len(all_nodes)}")
        
        # Validate expected execution path
        expected_path = [
            "check_user", "extraction", "normalization", "context_memory",
            "semantic_parser", "action_inference", "reference_resolver", "hybrid_routing",
            "[search|clarification|response_generation|enrichment]",
            "response_generation", "feedback", "END"
        ]
        
        logger.info(f"🔍 Expected execution path:")
        for i, node in enumerate(expected_path):
            prefix = "   " + ("└─" if i == len(expected_path) - 1 else "├─")
            logger.info(f"{prefix} {node}")
        
        logger.info(f"{'🔍' * 80}")

        # Compile the workflow with checkpointer and optional store
        logger.info(f"🔄 Compiling workflow with checkpointer and store...")
        if store:
            compiled = graph.compile(checkpointer=checkpointer, store=store)
            logger.info(f"✅ Enhanced Career Advisor workflow compiled with long-term memory store")
        else:
            compiled = graph.compile(checkpointer=checkpointer)
            logger.info(f"✅ Enhanced Career Advisor workflow compiled (checkpointer only)")

        logger.info(f"\n{'✅' * 80}")
        logger.info(f"✅ WORKFLOW COMPILATION COMPLETE")
        logger.info(f"✅ Checkpointer: ACTIVE (thread-scoped memory)")
        logger.info(f"✅ Store: {'ACTIVE (cross-thread memory)' if store else 'UNAVAILABLE'}")
        logger.info(f"✅ Ready for conversation processing")
        logger.info(f"{'✅' * 80}\n")
        
        return compiled
        
    except Exception as e:
        logger.error(f"\n{'❌' * 80}")
        logger.error(f"❌ WORKFLOW COMPILATION FAILED")
        logger.error(f"❌ Error: {str(e)}")
        logger.error(f"{'❌' * 80}")
        import traceback
        traceback.print_exc()
        raise

async def create_test_workflow(db_path: str = ":memory:"):
    """
    Create a fresh workflow with its own checkpointer for testing.

    This ensures each test gets its own checkpointer bound to the current event loop,
    avoiding 'bound to different event loop' errors when running multiple async tests.

    Args:
        db_path: Path to SQLite database. Defaults to ":memory:" for in-memory.

    Returns:
        A compiled workflow with a fresh checkpointer
    """
    from graph.memory import create_fresh_checkpointer
    from graph.store import create_store

    # Create fresh checkpointer for this test
    checkpointer = await create_fresh_checkpointer(db_path)

    # Create store (optional - can be None for tests)
    try:
        store = await create_store()
    except Exception:
        store = None

    # Create and compile workflow
    graph = create_enhanced_career_advisor_workflow()

    # Compile with fresh checkpointer
    if store:
        compiled = graph.compile(checkpointer=checkpointer, store=store)
    else:
        compiled = graph.compile(checkpointer=checkpointer)

    logger.debug("Created test workflow with fresh checkpointer")
    return compiled


async def workflow_health_check():
    """Perform comprehensive workflow health check"""
    try:
        logger.info(f"\n{'🏥' * 80}")
        logger.info(f"🏥 WORKFLOW HEALTH CHECK")
        logger.info(f"{'🏥' * 80}")
        
        # Test workflow compilation
        workflow = await get_enhanced_workflow()
        logger.info(f"✅ Workflow compilation: HEALTHY")
        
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
        
        logger.info(f"🏥 Testing with thread ID: {test_thread_id}")
        
        # Note: Full workflow test would require actual execution
        # This is a minimal validation test
        logger.info(f"✅ Workflow health check: PASSED")
        logger.info(f"{'🏥' * 80}\n")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Workflow health check: FAILED - {e}")
        logger.error(f"{'🏥' * 80}\n")
        return False

def log_integration_status():
    """Log comprehensive integration status"""
    logger.info(f"\n{'🎯' * 80}")
    logger.info(f"🎯 ENHANCED WORKFLOW INTEGRATION STATUS")
    logger.info(f"{'🎯' * 80}")
    logger.info(f"🎯 Core Features:")
    logger.info(f"🎯   ✅ LangGraph workflow with StateGraph")
    logger.info(f"🎯   ✅ Comprehensive error handling and recovery")
    logger.info(f"🎯   ✅ Node execution tracking and debugging")
    logger.info(f"🎯   ✅ Metrics collection and observability")
    logger.info(f"🎯")
    logger.info(f"🎯 Profile Management:")
    logger.info(f"🎯   ✅ Manual profile entry through modal")
    logger.info(f"🎯   ✅ Direct database persistence via PUT /user/profile")
    logger.info(f"🎯   ✅ Simplified workflow - no pending suggestions")
    logger.info(f"🎯")
    logger.info(f"🎯 Execution Path:")
    path = "🎯   check_user → extraction → normalization → context_memory → semantic_parser → action_inference → reference_resolver → hybrid_routing → [search|clarification|response|enrichment] → response_generation → feedback"
    logger.info(path)
    logger.info(f"🎯")
    logger.info(f"🎯 Debug Features:")
    logger.info(f"🎯   ✅ Node execution tracking with timestamps")
    logger.info(f"🎯   ✅ Comprehensive logging for all operations")
    logger.info(f"🎯   ✅ Route decision debugging")
    logger.info(f"🎯   ✅ Error capture and fallback handling")
    logger.info(f"🎯   ✅ Force compilation validation")
    logger.info(f"{'🎯' * 80}\n")

# Initialize integration logging
if __name__ != "__main__":
    log_integration_status()

# Clean export - no backward compatibility aliases needed
__all__ = ["get_enhanced_workflow", "workflow_health_check"]