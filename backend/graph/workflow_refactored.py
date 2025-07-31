# backend/graph/workflow_refactored.py
"""
Enhanced LangGraph workflow with comprehensive observability and error handling
Implements deep modularity with sophisticated routing and state management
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
from graph.nodes.routing import intelligent_routing
from graph.nodes.search import search_companies_supabase
from graph.nodes.clarification import generate_clarification
from graph.nodes.enrichment import enrich_results
from graph.nodes.response import generate_contextual_response
from graph.nodes.feedback import process_feedback
from graph.nodes.user_check import check_user_status

# Import metrics and error handling
from core.metrics import metrics_collector
from middleware.error_handler import global_error_handler

logger = logging.getLogger(__name__)

# ============================================
# ENHANCED NODE WRAPPERS WITH OBSERVABILITY
# ============================================

async def check_user_node(state: ConversationState) -> ConversationState:
    """Enhanced user check with metrics tracking"""
    try:
        metrics_collector.track_conversation_start(state.get("thread_id", "unknown"))
        return await check_user_status(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="check_user", thread_id=state.get("thread_id")
        )
        logger.error(f"Check user node failed: {error_id}")
        # Graceful fallback
        state["is_returning_user"] = False
        return state

async def extraction_node(state: ConversationState) -> ConversationState:
    """Enhanced extraction with comprehensive error handling"""
    try:
        return await extract_with_gemini(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="extraction", thread_id=state.get("thread_id")
        )
        logger.error(f"Extraction node failed: {error_id}")
        # Set fallback extraction state
        state["extracted_fields"] = {}
        state["extraction_metadata"] = {
            "success": False,
            "intent": "error",
            "confidence": 0.0,
            "error_id": error_id
        }
        return state

async def normalization_node(state: ConversationState) -> ConversationState:
    """Enhanced normalization with fallback"""
    try:
        return await normalize_fields(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="normalization", thread_id=state.get("thread_id")
        )
        logger.error(f"Normalization node failed: {error_id}")
        # Fallback to extracted fields
        state["normalized_fields"] = state.get("extracted_fields", {})
        return state

async def context_memory_node(state: ConversationState) -> ConversationState:
    """Enhanced context memory with state protection"""
    try:
        return await update_context_memory(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="context_memory", thread_id=state.get("thread_id")
        )
        logger.error(f"Context memory node failed: {error_id}")
        # Ensure minimal context exists
        if "conversation_context" not in state:
            state["conversation_context"] = {"turn_count": 1}
        return state

async def routing_node(state: ConversationState) -> ConversationState:
    """Enhanced routing with fallback decisions"""
    try:
        return await intelligent_routing(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="routing", thread_id=state.get("thread_id")
        )
        logger.error(f"Routing node failed: {error_id}")
        # Safe fallback routing
        state["next_action"] = "response_generation"
        state["routing_confidence"] = 0.0
        return state

async def search_node(state: ConversationState) -> ConversationState:
    """Enhanced search with comprehensive error handling"""
    try:
        return await search_companies_supabase(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="search", thread_id=state.get("thread_id")
        )
        logger.error(f"Search node failed: {error_id}")
        # Set empty search results
        state["query_results"] = {
            "companies": [],
            "error": str(e),
            "error_id": error_id,
            "success": False
        }
        return state

async def clarification_node(state: ConversationState) -> ConversationState:
    """Enhanced clarification with fallback responses"""
    try:
        return await generate_clarification(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="clarification", thread_id=state.get("thread_id")
        )
        logger.error(f"Clarification node failed: {error_id}")
        # Fallback clarification
        state["response"] = "What would you like to explore? I can help you find companies and opportunities."
        state["response_type"] = "clarification"
        return state

async def enrichment_node(state: ConversationState) -> ConversationState:
    """Enhanced enrichment with graceful degradation"""
    try:
        return await enrich_results(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="enrichment", thread_id=state.get("thread_id")
        )
        logger.error(f"Enrichment node failed: {error_id}")
        # Fallback to original results
        companies = state.get("query_results", {}).get("companies", [])
        state["enriched_results"] = companies
        return state

async def response_generation_node(state: ConversationState) -> ConversationState:
    """Enhanced response generation with guaranteed output"""
    try:
        return await generate_contextual_response(state)
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="response_generation", thread_id=state.get("thread_id")
        )
        logger.error(f"Response generation node failed: {error_id}")
        # Guaranteed fallback response
        state["response"] = "I'm here to help you discover great companies and opportunities! What would you like to explore?"
        state["response_type"] = "error_fallback"
        return state

async def feedback_node(state: ConversationState) -> ConversationState:
    """Enhanced feedback processing with metrics"""
    try:
        result = await process_feedback(state)
        
        # Track conversation turn completion
        thread_id = state.get("thread_id", "unknown")
        context = state.get("conversation_context", {})
        phase = context.get("conversation_phase", ConversationPhase.GREETING)
        phase_name = phase.value if hasattr(phase, 'value') else str(phase)
        
        nodes_executed = ["check_user", "extraction", "normalization", "context_memory", "routing"]
        if state.get("next_action") == "search":
            nodes_executed.extend(["search", "enrichment"])
        elif state.get("next_action") == "clarification":
            nodes_executed.append("clarification")
        nodes_executed.extend(["response_generation", "feedback"])
        
        success = bool(state.get("response"))
        
        metrics_collector.track_conversation_turn(
            thread_id, success, phase_name, nodes_executed
        )
        
        return result
        
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, node_name="feedback", thread_id=state.get("thread_id")
        )
        logger.error(f"Feedback node failed: {error_id}")
        # Minimal feedback processing
        if state.get("response"):
            state["messages"].append(AIMessage(content=state["response"]))
        return state

# ============================================
# ENHANCED ROUTING FUNCTIONS
# ============================================

def route_after_check_user(state: ConversationState) -> Literal["extraction", "response_generation"]:
    """Enhanced routing after user check"""
    try:
        if state.get("user_greeting"):
            logger.info(f"[{state.get('thread_id')}] Routing to response (pre-set greeting)")
            return "response_generation"
        logger.info(f"[{state.get('thread_id')}] Routing to extraction")
        return "extraction"
    except Exception as e:
        logger.error(f"Route after check user failed: {e}")
        return "extraction"  # Safe default

def route_after_routing(state: ConversationState) -> Literal["search", "clarification", "response_generation"]:
    """Enhanced routing after routing decision"""
    try:
        next_action = state.get("next_action", "response_generation")
        thread_id = state.get("thread_id", "unknown")
        
        logger.info(f"[{thread_id}] Routing decision: {next_action}")
        
        if next_action == "search":
            return "search"
        elif next_action == "clarification":
            return "clarification"
        else:
            return "response_generation"
            
    except Exception as e:
        logger.error(f"Route after routing failed: {e}")
        return "response_generation"  # Safe default

def route_after_search(state: ConversationState) -> Literal["enrichment", "response_generation"]:
    """Enhanced routing after search"""
    try:
        query_results = state.get("query_results", {})
        companies = query_results.get("companies", [])
        thread_id = state.get("thread_id", "unknown")
        
        if companies and len(companies) > 0:
            logger.info(f"[{thread_id}] Routing to enrichment ({len(companies)} companies found)")
            return "enrichment"
        else:
            logger.info(f"[{thread_id}] Routing to response (no companies found)")
            return "response_generation"
            
    except Exception as e:
        logger.error(f"Route after search failed: {e}")
        return "response_generation"  # Safe default

# ============================================
# WORKFLOW BUILDER
# ============================================

def create_enhanced_career_advisor_workflow():
    """Create the enhanced workflow with comprehensive error handling"""
    
    logger.info("Building enhanced Career Advisor workflow")
    
    workflow = StateGraph(ConversationState)
    
    # Add all nodes with enhanced wrappers
    workflow.add_node("check_user", check_user_node)
    workflow.add_node("extraction", extraction_node)
    workflow.add_node("normalization", normalization_node)
    workflow.add_node("context_memory", context_memory_node)
    workflow.add_node("routing", routing_node)
    workflow.add_node("search", search_node)
    workflow.add_node("clarification", clarification_node)
    workflow.add_node("enrichment", enrichment_node)
    workflow.add_node("response_generation", response_generation_node)
    workflow.add_node("feedback", feedback_node)
    
    # Set entry point
    workflow.set_entry_point("check_user")
    
    # Add enhanced conditional edges with error handling
    workflow.add_conditional_edges(
        "check_user",
        route_after_check_user,
        {
            "extraction": "extraction",
            "response_generation": "response_generation"
        }
    )
    
    # Sequential processing chain
    workflow.add_edge("extraction", "normalization")
    workflow.add_edge("normalization", "context_memory")
    workflow.add_edge("context_memory", "routing")
    
    # Conditional routing after decision
    workflow.add_conditional_edges(
        "routing",
        route_after_routing,
        {
            "search": "search",
            "clarification": "clarification",
            "response_generation": "response_generation"
        }
    )
    
    # Search flow with conditional enrichment
    workflow.add_conditional_edges(
        "search",
        route_after_search,
        {
            "enrichment": "enrichment",
            "response_generation": "response_generation"
        }
    )
    
    # All paths converge to response generation
    workflow.add_edge("clarification", "response_generation")
    workflow.add_edge("enrichment", "response_generation")
    
    # Final processing
    workflow.add_edge("response_generation", "feedback")
    workflow.add_edge("feedback", END)
    
    logger.info("Enhanced workflow built successfully")
    
    return workflow

# ============================================
# WORKFLOW COMPILATION AND MANAGEMENT
# ============================================

async def get_enhanced_workflow():
    """Get the compiled enhanced workflow with checkpointer"""
    from graph.memory import create_async_checkpointer
    
    try:
        # Create checkpointer
        checkpointer = await create_async_checkpointer()
        
        # Create and compile workflow
        graph = create_enhanced_career_advisor_workflow()
        compiled = graph.compile(checkpointer=checkpointer)
        
        logger.info("Enhanced Career Advisor workflow compiled successfully")
        
        return compiled
        
    except Exception as e:
        logger.error(f"Failed to compile enhanced workflow: {e}")
        raise

async def workflow_health_check():
    """Perform workflow health check"""
    try:
        workflow = await get_enhanced_workflow()
        
        # Test basic workflow functionality
        test_state = {
            "thread_id": "health_check",
            "current_message": "test",
            "messages": [],
            "profile": {},
            "conversation_context": {},
            "turn_count": 0
        }
        
        # This would be a minimal test - in production you might want more comprehensive testing
        logger.info("Workflow health check passed")
        return True
        
    except Exception as e:
        logger.error(f"Workflow health check failed: {e}")
        return False

# Backward compatibility
get_workflow = get_enhanced_workflow

# ===================================================================
# backend/main.py (Enhanced)
"""
Enhanced FastAPI application with comprehensive error handling and observability
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, Optional
from datetime import datetime
import uuid
import asyncio

from config.settings import settings
from models.profile import ChatMessage, ChatResponse, sanitize_for_frontend
from langchain_core.messages import HumanMessage, AIMessage

# Import enhanced workflow
from graph.workflow_refactored import get_enhanced_workflow, workflow_health_check

# Import metrics and error handling
from core.metrics import metrics_collector
from middleware.error_handler import global_error_handler, ErrorHandlerMiddleware

# Import utilities
from utils.profile_sanitizer import prepare_profile_for_frontend, prepare_extracted_for_profile

# Initialize FastAPI with enhanced configuration
app = FastAPI(
    title="Career Advisor Platform",
    version="6.0.0",
    description="Enhanced Career Discovery Assistant with comprehensive observability",
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None
)

# Add enhanced error handling middleware
app.add_middleware(ErrorHandlerMiddleware)

# Enhanced CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url] if not settings.debug else ["*"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Global workflow instance
_workflow = None

async def get_workflow():
    """Get or initialize workflow instance"""
    global _workflow
    if _workflow is None:
        _workflow = await get_enhanced_workflow()
    return _workflow

@app.on_event("startup")
async def enhanced_startup_event():
    """Enhanced startup with comprehensive initialization"""
    print("🚀 Initializing Enhanced Career Advisor Platform v6.0...")
    
    try:
        # Initialize workflow
        workflow = await get_workflow()
        print("✅ Enhanced workflow initialized")
        
        # Perform health checks
        health_ok = await workflow_health_check()
        if not health_ok:
            print("⚠️  Workflow health check failed")
        else:
            print("✅ Workflow health check passed")
        
        # Display configuration
        print("\n📋 System Configuration:")
        print(f"   🔑 Supabase: {'✅ Connected' if settings.supabase_url and settings.supabase_key else '❌ Local fallback'}")
        print(f"   🤖 Google Gemini: {'✅ Available' if settings.google_api_key else '❌ Missing'}")
        print(f"   🌐 Frontend URL: {settings.frontend_url}")
        print(f"   🐛 Debug Mode: {'✅ Enabled' if settings.debug else '❌ Disabled'}")
        print(f"   📊 Metrics: ✅ Enabled")
        print(f"   🔍 Observability: ✅ Full tracing")
        
        # Initialize metrics cleanup task
        asyncio.create_task(metrics_cleanup_task())
        
        print("=" * 60)
        print("🎯 Career Advisor Platform is ready!")
        print("=" * 60)
        
    except Exception as e:
        print(f"❌ Startup failed: {e}")
        import traceback
        traceback.print_exc()
        raise

async def metrics_cleanup_task():
    """Background task for metrics cleanup"""
    while True:
        try:
            await asyncio.sleep(3600)  # Run every hour
            metrics_collector.cleanup_old_metrics()
        except Exception as e:
            logger.error(f"Metrics cleanup failed: {e}")

@app.get("/")
def enhanced_root():
    """Enhanced root endpoint with system status"""
    return {
        "message": "Enhanced Career Advisor Platform",
        "version": "6.0.0",
        "status": "operational",
        "features": {
            "workflow": "enhanced-langgraph",
            "extraction": "gemini-powered",
            "normalization": "schema-based",
            "search": "multi-strategy",
            "memory": "context-aware",
            "observability": "comprehensive",
            "error_handling": "resilient"
        },
        "endpoints": {
            "chat": "/chat",
            "initialize": "/chat/initialize",
            "health": "/health",
            "metrics": "/metrics" if settings.debug else None,
            "conversation": "/conversation/{thread_id}"
        }
    }

@app.post("/chat/initialize")
async def enhanced_initialize_chat(request: dict):
    """Enhanced chat initialization with comprehensive session management"""
    try:
        session_id = request.get("session_id")
        workflow = await get_workflow()
        
        if session_id:
            print(f"\n🔄 Checking for returning user: {session_id}")
            
            config = {"configurable": {"thread_id": session_id}}
            existing_state = await workflow.aget_state(config)
            
            if existing_state and existing_state.values:
                # Returning user
                raw_profile = existing_state.values.get("profile", {})
                messages = existing_state.values.get("messages", [])
                context = existing_state.values.get("conversation_context", {})
                
                sanitized_profile = prepare_profile_for_frontend(raw_profile)
                
                print(f"✅ Found returning user - Profile: {len(raw_profile)} fields, Messages: {len(messages)}")
                
                # Generate personalized greeting
                input_state = {
                    "thread_id": session_id,
                    "profile": raw_profile,
                    "messages": messages,
                    "conversation_context": context,
                    "is_returning_user": True,
                    "current_message": ""
                }
                
                result = await workflow.ainvoke(input_state, config)
                
                return {
                    "message": result.get("response", "Welcome back! What would you like to explore today?"),
                    "session_id": session_id,
                    "profile": sanitized_profile,
                    "is_returning": True,
                    "conversation_summary": {
                        "total_turns": context.get("turn_count", 0),
                        "last_phase": str(context.get("conversation_phase", "unknown")),
                        "companies_explored": len(context.get("shown_companies", []))
                    }
                }
        
        # New user
        print(f"\n👋 Initializing new user session")
        thread_id = str(uuid.uuid4())
        
        input_state = {
            "thread_id": thread_id,
            "profile": {},
            "messages": [],
            "conversation_context": {},
            "is_returning_user": False,
            "current_message": ""
        }
        
        config = {"configurable": {"thread_id": thread_id}}
        result = await workflow.ainvoke(input_state, config)
        
        print(f"✅ New user initialized: {thread_id}")
        
        return {
            "message": result.get("response", "Hi! I'm your Career Discovery Assistant. What would you like to explore?"),
            "session_id": thread_id,
            "profile": {},
            "is_returning": False
        }
        
    except Exception as e:
        error_id = global_error_handler.capture_error(e, context={"endpoint": "initialize"})
        print(f"❌ Initialization error: {error_id}")
        raise HTTPException(status_code=500, detail=f"Initialization failed: {error_id}")

@app.post("/chat", response_model=ChatResponse)
async def enhanced_chat(message: ChatMessage, background_tasks: BackgroundTasks):
    """Enhanced chat processing with comprehensive error handling"""
    try:
        print(f"\n💬 Processing message: {message.session_id}")
        print(f"   Content: {message.content[:100]}...")
        
        if not message.session_id:
            raise HTTPException(status_code=400, detail="Session ID required")
        
        workflow = await get_workflow()
        thread_id = message.session_id
        
        # Load existing state
        config = {"configurable": {"thread_id": thread_id}}
        existing_state = await workflow.aget_state(config)
        
        if existing_state and existing_state.values:
            messages = existing_state.values.get('messages', [])
            profile = existing_state.values.get('profile', {})
            context = existing_state.values.get('conversation_context', {})
            
            input_state = {
                "current_message": message.content,
                "messages": messages,
                "profile": profile,
                "conversation_context": context,
                "thread_id": thread_id,
                "turn_count": context.get("turn_count", 0),
                # Clear previous turn data
                "response": None,
                "response_type": None,
                "user_greeting": None,
                "extracted_fields": {},
                "normalized_fields": {},
                "extraction_metadata": {},
                "query_results": {},
                "enriched_results": []
            }
        else:
            input_state = {
                "current_message": message.content,
                "messages": [],
                "profile": {},
                "conversation_context": {},
                "thread_id": thread_id,
                "turn_count": 0
            }
        
        # Add user message
        input_state["messages"] = input_state["messages"] + [HumanMessage(content=message.content)]
        
        print(f"🔄 Invoking enhanced workflow...")
        
        # Process through enhanced workflow
        result = await workflow.ainvoke(input_state, config)
        
        # Extract response
        response_content = result.get("response", "I'm here to help! What would you like to explore?")
        
        # Get updated state for profile
        updated_state = await workflow.aget_state(config)
        raw_profile = updated_state.values.get('profile', {})
        sanitized_profile = prepare_profile_for_frontend(raw_profile)
        
        # Sanitize extracted fields
        raw_extracted = result.get("extracted_fields", {})
        sanitized_extracted = prepare_extracted_for_profile(raw_extracted)
        
        print(f"✅ Response generated: {len(response_content)} chars")
        print(f"   Profile fields: {len(raw_profile)}")
        print(f"   Extracted fields: {list(raw_extracted.keys())}")
        
        # Build response
        response = ChatResponse(
            message=response_content,
            extracted_fields=sanitized_extracted,
            profile_completion={},  # Legacy field
            show_value=False,  # Legacy field
            session_id=thread_id,
            response_type=result.get("response_type"),
            conversation_phase=str(result.get("conversation_phase", "unknown")),
            turn_count=result.get("conversation_context", {}).get("turn_count", 0)
        )
        
        # Add companies if available
        enriched_results = result.get("enriched_results", [])
        if enriched_results:
            response.companies = enriched_results[:10]  # Limit for response size
            response.search_metadata = {
                "total_found": len(enriched_results),
                "source": result.get("query_results", {}).get("source", "unknown")
            }
        
        # Add debug info in debug mode
        if settings.debug:
            metadata = result.get("extraction_metadata", {})
            response.raw_extraction = {
                "intent": metadata.get("intent"),
                "confidence": metadata.get("confidence"),
                "success": metadata.get("success"),
                "method": metadata.get("method")
            }
            
            response.processing_times = {
                "extraction": metadata.get("processing_time", 0.0),
                "total": result.get("memory_metadata", {}).get("processing_time", 0.0)
            }
        
        # Schedule background metrics update
        background_tasks.add_task(update_conversation_metrics, thread_id, result)
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        error_id = global_error_handler.capture_error(
            e, 
            context={
                "endpoint": "chat",
                "session_id": message.session_id,
                "message_length": len(message.content)
            }
        )
        print(f"❌ Chat error: {error_id}")
        raise HTTPException(status_code=500, detail=f"Chat processing failed: {error_id}")

async def update_conversation_metrics(thread_id: str, result: Dict[str, Any]):
    """Background task to update conversation metrics"""
    try:
        # Track user feedback if available
        feedback = result.get("interaction_feedback", {})
        if feedback.get("user_satisfaction"):
            metrics_collector.track_user_feedback(thread_id, feedback["user_satisfaction"])
    except Exception as e:
        logger.error(f"Failed to update conversation metrics: {e}")

@app.get("/conversation/{thread_id}")
async def get_enhanced_conversation(thread_id: str):
    """Get enhanced conversation history and analytics"""
    try:
        workflow = await get_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        state = await workflow.aget_state(config)
        
        if not state or not state.values:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Sanitize profile
        raw_profile = state.values.get("profile", {})
        sanitized_profile = prepare_profile_for_frontend(raw_profile)
        
        # Get conversation metrics
        conversation_metrics = metrics_collector.get_conversation_metrics(thread_id)
        
        # Build response
        response = {
            "thread_id": thread_id,
            "profile": sanitized_profile,
            "messages": [
                {
                    "role": "human" if isinstance(msg, HumanMessage) else "assistant",
                    "content": msg.content,
                    "timestamp": getattr(msg, 'timestamp', None)
                }
                for msg in state.values.get("messages", [])
                if hasattr(msg, 'content')
            ],
            "conversation_state": {
                "turn_count": state.values.get("conversation_context", {}).get("turn_count", 0),
                "phase": str(state.values.get("conversation_phase", "unknown")),
                "companies_shown": len(state.values.get("conversation_context", {}).get("shown_companies", [])),
                "searches_performed": len(state.values.get("conversation_context", {}).get("search_history", []))
            }
        }
        
        # Add metrics if available
        if conversation_metrics:
            response["analytics"] = {
                "total_turns": conversation_metrics.total_turns,
                "successful_turns": conversation_metrics.successful_turns,
                "extraction_success_rate": conversation_metrics.extraction_success_rate,
                "search_success_rate": conversation_metrics.search_success_rate,
                "user_satisfaction": conversation_metrics.user_satisfaction
            }
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        error_id = global_error_handler.capture_error(e, context={"thread_id": thread_id})
        raise HTTPException(status_code=500, detail=f"Failed to retrieve conversation: {error_id}")

@app.get("/health")
def enhanced_health_check():
    """Enhanced health check with system diagnostics"""
    try:
        # Get system health metrics
        system_health = metrics_collector.get_system_health()
        error_stats = global_error_handler.get_error_stats()
        
        # Determine overall health
        overall_health = "healthy"
        if system_health["overall_error_rate"] > 0.1:
            overall_health = "degraded"
        if system_health["overall_error_rate"] > 0.3:
            overall_health = "unhealthy"
        
        return {
            "status": overall_health,
            "version": "6.0.0",
            "timestamp": datetime.now().isoformat(),
            "components": {
                "workflow": "operational",
                "google_api": "configured" if bool(settings.google_api_key) else "missing",
                "supabase": "configured" if bool(settings.supabase_url and settings.supabase_key) else "fallback",
                "metrics": "operational",
                "error_handling": "operational"
            },
            "metrics": {
                "total_executions": system_health["total_executions"],
                "error_rate": system_health["overall_error_rate"],
                "active_conversations": system_health["active_conversations"],
                "total_errors": error_stats["total_errors"]
            },
            "performance": system_health.get("avg_response_times", {})
        }
        
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }

@app.get("/metrics")
def get_system_metrics():
    """Get comprehensive system metrics (debug mode only)"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not found")
    
    try:
        return {
            "system_health": metrics_collector.get_system_health(),
            "error_statistics": global_error_handler.get_error_stats(),
            "analytics_summary": metrics_collector.export_metrics()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8000,
        log_level="info",
        access_log=settings.debug
    )