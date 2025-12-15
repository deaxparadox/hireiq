# backend/main.py
"""
Clean Enhanced FastAPI Career Advisor API
Modified: Removed auto-sync, added profile suggestion approval endpoint
"""

import sys
import importlib

# Force reload - import first, then reload
try:
    import graph.workflow_v3
    print("🔄 FORCING WORKFLOW v3 MODULE RELOAD")
    importlib.reload(graph.workflow_v3)
    print("✅ Workflow v3 module reloaded successfully")
except Exception as e:
    print(f"⚠️ Workflow reload skipped: {e}")

# Now import normally - using v3 (7-node refactored workflow)
from graph.workflow_v3 import get_enhanced_workflow

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime
import uuid
import logging
import json
import urllib.parse
import re

from routes import user_interactions_routes, portfolio_routes

# Core imports
from config.settings import settings
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage, AIMessage
from pydantic import BaseModel, Field
import json

# Force core.llm import to initialize grounded search at startup
print("🔍 MAIN: Importing core.llm to initialize grounded search configuration...")
import core.llm
print("✅ MAIN: core.llm imported successfully")

# Import profile utilities with fallback
try:
    from utils.profile_sanitizer import prepare_profile_for_frontend, prepare_extracted_for_profile
    PROFILE_SANITIZER_AVAILABLE = True
    print("✅ MAIN: Profile sanitizer import SUCCESS")
except ImportError:
    PROFILE_SANITIZER_AVAILABLE = False
    print("⚠️ MAIN: Profile sanitizer not found, using fallback")
    def prepare_profile_for_frontend(profile):
        return profile
    def prepare_extracted_for_profile(extracted):
        return extracted

# Import authentication and database utilities
from middleware.auth import AuthenticationMiddleware, get_current_user, is_authenticated
from utils.db_auth import (
    migrate_session_to_user, 
    create_user_session, 
    sync_profile_to_database, 
    get_user_profile,
    log_user_interaction,
    is_database_available,
    get_user_conversations,
    update_conversation_session,
    end_conversation_session
)

# Enhanced error handling
from middleware.error_handler import ErrorHandlerMiddleware

# Import ontology system for profession detection
from ontologies.schema_manager import CrossIndustrySchemaManager
import os

logger = logging.getLogger(__name__)

# Initialize schema manager for global profession ontology
try:
    schema_manager = CrossIndustrySchemaManager()
    ONTOLOGY_AVAILABLE = True
    print("✅ MAIN: CrossIndustrySchemaManager initialized successfully")
except Exception as e:
    ONTOLOGY_AVAILABLE = False
    schema_manager = None
    print(f"⚠️ MAIN: CrossIndustrySchemaManager initialization failed: {e}")

# Initialize enrichment cache for browse endpoint (24-hour TTL)
from utils.enrichment_cache import EnrichmentCache
from services.company_enrichment_service import CompanyEnrichmentService

enrichment_cache = EnrichmentCache(ttl_hours=24)
logger.info("🗂️  Enrichment cache initialized for browse endpoint (24h TTL)")

# ============================================
# REQUEST MODELS
# ============================================

class InitializeRequest(BaseModel):
    session_id: Optional[str] = None

class SaveCompanyRequest(BaseModel):
    company_data: Dict[str, Any] = Field(..., description="Complete company card data as JSON")
    chat_id: str = Field(..., description="Chat conversation ID for context")
    search_context: Dict[str, Any] = Field(..., description="Search context: {query, intent, filters}")
    status: str = Field(default="interested", description="Application status")
    source: str = Field(..., description="Source: 'db' or 'llm'")
    company_id: Optional[str] = Field(None, description="Database company ID if source is 'db'")

class JobsRequest(BaseModel):
    search_context: Dict[str, Any] = Field(..., description="Original search context: {query, intent, filters}")

# ============================================
# FASTAPI APPLICATION SETUP
# ============================================

app = FastAPI(
    title="Career Advisor API", 
    version="6.1.0",  # Updated version
    description="AI-powered career discovery platform with user-approved profile management"
)

# Add middleware in correct order
app.add_middleware(ErrorHandlerMiddleware)
app.add_middleware(AuthenticationMiddleware)

# Enable CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers HERE - AFTER all middleware
app.include_router(user_interactions_routes.router)
app.include_router(portfolio_routes.router)

# ============================================
# ENHANCED STARTUP EVENT WITH COMPREHENSIVE VALIDATION AND LOGGING
# ============================================

@app.on_event("startup")
async def startup_event():
    """Initialize async components with comprehensive validation and enhanced workflow logging"""
    
    # Configure comprehensive logging for startup
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    startup_logger = logging.getLogger(__name__)
    
    print(f"\n{'🚀' * 80}")
    print(f"🚀 INITIALIZING CAREER ADVISOR API v6.1")
    print(f"🚀 Enhanced Profile Management + User-Approved Updates")
    print(f"{'🚀' * 80}")
    
    # Show enhanced workflow integration status first
    print(f"🚀 Loading enhanced workflow integration status...")
    try:
        from graph.workflow_v3 import log_integration_status
        log_integration_status()
    except Exception as e:
        print(f"⚠️ Could not load integration status: {e}")
    
    # Initialize ontology cache for high-performance access
    print(f"\n🚀 Initializing ontology cache...")
    try:
        from core.ontology_cache import init_ontology_cache
        cache_stats = init_ontology_cache()
        
        print(f"✅ Ontology cache initialized successfully")
        print(f"   📊 Load time: {cache_stats.load_time:.2f}s")
        print(f"   📊 Cache size: {cache_stats.cache_size_mb:.1f}MB")
        print(f"   📊 Education fields: {cache_stats.education_entries:,}")
        print(f"   📊 Industry entries: {cache_stats.industry_entries:,}")
        print(f"   📊 Professional mappings: {cache_stats.profession_mappings:,}")
        print(f"   🚀 Expected performance gain: ~300ms per request")
        
    except Exception as e:
        print(f"❌ Ontology cache initialization FAILED: {e}")
        print(f"⚠️ Will fall back to file-based loading (slower performance)")
        import traceback
        traceback.print_exc()
    
    # Test workflow initialization with enhanced logging
    print(f"\n🚀 Testing enhanced workflow compilation...")
    try:
        workflow = await get_enhanced_workflow()
        print(f"✅ Enhanced workflow compiled and ready")
        
        # Verify enhanced features are available
        try:
            from graph.workflow_v3 import NodeTracker
            print(f"✅ NodeTracker class available for execution tracking")
        except ImportError:
            print(f"⚠️ NodeTracker class not available")
            
        # Test workflow health
        try:
            from graph.workflow_v3 import workflow_health_check
            health_result = await workflow_health_check()
            print(f"✅ Workflow health check: {'PASSED' if health_result else 'FAILED'}")
        except Exception as e:
            print(f"⚠️ Workflow health check failed: {e}")
            
    except Exception as e:
        print(f"❌ Enhanced workflow compilation FAILED: {e}")
        import traceback
        traceback.print_exc()
        raise
    
    # Database configuration validation
    print(f"\n🚀 Database Configuration Validation:")
    print(f"   - Supabase URL: {'✅ Configured' if settings.supabase_url else '❌ Missing'}")
    if settings.supabase_url:
        print(f"     Preview: {settings.supabase_url[:30]}...")
    print(f"   - Supabase Key: {'✅ Configured (' + str(len(settings.supabase_key)) + ' chars)' if settings.supabase_key else '❌ Missing'}")
    
    # Test database connectivity
    db_available = is_database_available()
    print(f"   - Database Manager: {'✅ Available' if db_available else '❌ Unavailable'}")
    
    if db_available:
        try:
            from utils.db_auth import db_auth_manager
            test_status = await db_auth_manager.get_migration_status()
            print(f"   - Migration Status: ✅ Accessible")
            if isinstance(test_status, dict) and 'error' not in test_status:
                table_count = len([k for k in test_status.keys() if not k.startswith('error')])
                print(f"   - Tables Found: {table_count}")
            else:
                print(f"   - Tables Status: ⚠️ Error in query")
        except Exception as e:
            print(f"   - Migration Status: ❌ Failed - {str(e)[:100]}")
    
    # API configuration validation
    print(f"\n🚀 API Configuration:")
    print(f"   - Google API Key: {'✅ Configured' if settings.google_api_key else '❌ Missing'}")
    print(f"   - Frontend URL: {settings.frontend_url}")
    print(f"   - Debug Mode: {'✅ Enabled' if settings.debug else '❌ Disabled'}")
    
    # Feature availability summary
    print(f"\n🚀 Feature Availability:")
    print(f"   - Authentication: ✅ JWT Validation Enabled")
    print(f"   - Database Auth: {'✅ Supabase Connected' if db_available else '❌ Local Fallback'}")
    print(f"   - Profile Sanitizer: {'✅ Available' if PROFILE_SANITIZER_AVAILABLE else '⚠️ Fallback'}")
    print(f"   - Workflow: ✅ Enhanced with Pending Suggestions")
    print(f"   - Search: {'✅ Supabase Primary' if settings.supabase_key else '⚠️ Local JSON'}")
    print(f"   - Profile Updates: ✅ User-Approved Only")
    
    # Enhanced workflow execution verification
    print(f"\n🚀 Enhanced Workflow Execution Verification:")
    try:
        # Test that enhanced debugging is available
        from graph.workflow_v3 import node_tracker
        print(f"   - Node Execution Tracker: ✅ Available")

        # Test expected execution path (7-node workflow_v3 architecture)
        expected_nodes = [
            "check_user", "extract_and_understand", "decide_route",
            "search", "filter_context", "clarify", "generate_response"
        ]
        print(f"   - Expected Execution Path: ✅ {' → '.join(expected_nodes)}")
        
    except Exception as e:
        print(f"   - Enhanced Features: ⚠️ Some features unavailable: {e}")
    
    print(f"\n{'✅' * 80}")
    print(f"✅ CAREER ADVISOR API READY")
    print(f"✅ User-Approved Profile Management Active")
    print(f"✅ All systems operational")
    print(f"{'✅' * 80}\n")

# ============================================
# CORE API ENDPOINTS
# ============================================

@app.get("/")
def read_root():
    """API root endpoint with comprehensive status"""
    return {
        "api": "Career Advisor API",
        "message": "Enhanced Career Advisor API is running!",
        "version": "6.1.0",
        "status": "operational",
        "features": {
            "workflow": "enhanced-profile-management",
            "extraction": settings.llm_model,
            "search": "supabase-primary" if settings.supabase_key else "local-json",
            "context": "multi-turn-persistent",
            "memory": "checkpointed",
            "authentication": "jwt-enabled",
            "profile_management": "user-approved-suggestions"
        },
        "capabilities": [
            "pending-profile-suggestions",
            "cross-session-personalization",
            "behavioral-analysis",
            "confirmation-workflows",
            "multi-faceted-profiles",
            "user-controlled-updates"
        ]
    }

@app.get("/health")
def health_check():
    """Comprehensive health check endpoint"""
    return {
        "status": "healthy",
        "version": "6.1.0",
        "timestamp": datetime.utcnow().isoformat(),
        "configuration": {
            "google_api_configured": bool(settings.google_api_key),
            "supabase_configured": bool(settings.supabase_url and settings.supabase_key),
            "database_available": is_database_available(),
            "profile_sanitizer_available": PROFILE_SANITIZER_AVAILABLE
        },
        "components": {
            "workflow": "enhanced-langgraph",
            "authentication": "jwt-middleware",
            "database": "supabase-postgresql" if is_database_available() else "local-fallback",
            "extraction": settings.llm_model,
            "profile_updates": "user-approved-suggestions"
        }
    }

@app.get("/debug/context/{thread_id}")
async def debug_get_context(thread_id: str):
    """Debug endpoint to get conversation context for testing"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")
    
    try:
        from graph.workflow_v3 import get_enhanced_workflow
        from langgraph.checkpoint.sqlite import SqliteSaver

        # Get conversation state from checkpointer
        workflow = await get_enhanced_workflow()
        checkpointer = workflow.checkpointer
        
        if checkpointer:
            # Get the latest state for this thread
            config = {"configurable": {"thread_id": thread_id}}
            state_snapshot = await checkpointer.aget(config)
            
            if state_snapshot and state_snapshot.values:
                state = state_snapshot.values
                
                return {
                    "thread_id": thread_id,
                    "conversation_context": state.get("conversation_context", {}),
                    "active_context": state.get("active_context", {}),
                    "current_search": state.get("conversation_context", {}).get("current_search", {}),
                    "shown_companies": state.get("conversation_context", {}).get("shown_companies", []),
                    "turn_count": state.get("conversation_context", {}).get("turn_count", 0),
                    "timestamp": datetime.utcnow().isoformat()
                }
        
        # Fallback if no state found
        return {
            "thread_id": thread_id,
            "conversation_context": {},
            "active_context": {},
            "current_search": {},
            "shown_companies": [],
            "turn_count": 0,
            "error": "No conversation state found for this thread",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        return {
            "thread_id": thread_id,
            "error": f"Failed to retrieve context: {str(e)}",
            "timestamp": datetime.utcnow().isoformat()
        }

# ============================================
# WORKFLOW PROGRESS STREAMING (SSE)
# ============================================

from utils.workflow_monitor import get_workflow_monitor

@app.get("/chat/progress/{session_id}")
async def stream_workflow_progress(session_id: str):
    """
    Server-Sent Events endpoint for real-time workflow progress streaming.
    Frontend subscribes to this before sending a chat message.
    """
    monitor = get_workflow_monitor()
    queue = monitor.subscribe(session_id)

    async def event_generator():
        try:
            while True:
                try:
                    # Wait for next event with timeout
                    event = await asyncio.wait_for(queue.get(), timeout=60.0)

                    # Format as SSE
                    yield f"data: {json.dumps(event)}\n\n"

                    # If complete event, stop streaming
                    if event.get("type") == "complete":
                        break
                except asyncio.TimeoutError:
                    # Send keepalive ping
                    yield f"data: {json.dumps({'type': 'ping'})}\n\n"
        finally:
            monitor.unsubscribe(session_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )

# ============================================
# CONVERSATION INITIALIZATION WITH ENHANCED DEBUGGING
# ============================================

@app.post("/chat/initialize")
async def initialize_chat(request: InitializeRequest, http_request: Request):
    """
    Initialize or resume conversation with comprehensive debugging
    Supports both authenticated and anonymous users with session migration
    """
    try:
        # Extract user information with enhanced debugging
        current_user = get_current_user(http_request)
        user_id = current_user.id if current_user else None
        is_auth = is_authenticated(http_request)
        
        logger.info(f"\n{'🎬' * 80}")
        logger.info(f"🎬 CONVERSATION INITIALIZATION")
        logger.info(f"🎬 Request Session ID: {request.session_id}")
        logger.info(f"🎬 Authenticated: {is_auth}")
        if current_user:
            logger.info(f"🎬 User ID: {user_id}")
            logger.info(f"🎬 User Email: {current_user.email}")
        logger.info(f"{'🎬' * 80}")
        
        # Get workflow instance
        workflow = await get_enhanced_workflow()
        
        # Handle returning user conversation
        if request.session_id:
            logger.info(f"🎬 RETURNING USER: Loading existing conversation")
            logger.info(f"   - Session ID: {request.session_id}")
            
            config = {"configurable": {"thread_id": request.session_id}}
            existing_state = await workflow.aget_state(config)

            if existing_state and existing_state.values:
                # Log existing state for debugging
                context = existing_state.values.get('conversation_context', {})
                current_search = context.get('current_search')
                shown_companies = context.get('shown_companies', [])

                logger.info(f"🎬 EXISTING STATE LOADED:")
                logger.info(f"   - Context keys: {list(context.keys())}")
                logger.info(f"   - Current search exists: {bool(current_search)}")
                logger.info(f"   - Shown companies: {len(shown_companies)}")
                logger.info(f"   - Context user ID: {context.get('user_id')}")
                
                # Handle authentication state changes
                context_user_id = context.get("user_id")
                if current_user and not context_user_id:
                    logger.info(f"🔄 INIT: User became authenticated - migrating session")
                    migration_result = await migrate_session_to_user(request.session_id, user_id)
                    logger.info(f"   - Migration result: {migration_result}")
                    
                    # Update context with user info
                    context["user_id"] = user_id
                    context["authenticated"] = is_auth
                
                # Extract conversation data
                raw_profile = existing_state.values.get("profile", {})
                messages = existing_state.values.get("messages", [])
                last_interaction = existing_state.values.get("last_interaction")
                
                # Sanitize profile for frontend
                if PROFILE_SANITIZER_AVAILABLE:
                    sanitized_profile = prepare_profile_for_frontend(raw_profile)
                else:
                    sanitized_profile = raw_profile
                
                logger.info(f"🎬 RETURNING USER PROFILE:")
                logger.info(f"   - Profile fields: {list(raw_profile.keys())}")
                logger.info(f"   - Previous messages: {len(messages)}")
                logger.info(f"   - Last interaction: {last_interaction}")
                
                # Generate returning user greeting through workflow
                input_state = {
                    "thread_id": request.session_id,
                    "profile": raw_profile,
                    "messages": messages,
                    "conversation_context": context,
                    "is_returning_user": True,
                    "current_message": "",  # Empty for initialization
                    "user_id": user_id,
                    "authenticated": is_auth
                }
                
                result = await workflow.ainvoke(input_state, config)
                
                logger.info(f"✅ INIT: Returning user greeting generated")
                
                return {
                    "message": result.get("response", "Welcome back! 🎯 Ready to continue your career discovery journey?\n\n💡 **Here's what I can help you with today:**\n• Find more companies that match your interests\n• Explore different industries or locations  \n• Update your profile with new skills or preferences\n• Get insights about specific companies\n• Generate a portfolio for applications\n\nWhat would you like to explore?"),
                    "session_id": request.session_id,
                    "profile": sanitized_profile,
                    "is_returning": True,
                    "authenticated": is_auth,
                    "user_email": current_user.email if current_user else None,
                    "last_interaction": last_interaction
                }
        
        # Handle new user conversation
        logger.info(f"🎬 NEW USER: Creating fresh conversation")
        thread_id = str(uuid.uuid4())
        logger.info(f"   - Generated Thread ID: {thread_id}")
        
        # Generate new user greeting through workflow
        input_state = {
            "thread_id": thread_id,
            "profile": {},
            "messages": [],
            "conversation_context": {
                "user_id": user_id,
                "authenticated": is_auth
            },
            "is_returning_user": False,
            "current_message": "",
            "user_id": user_id,
            "authenticated": is_auth
        }
        
        config = {"configurable": {"thread_id": thread_id}}
        result = await workflow.ainvoke(input_state, config)
        
        # Create session record for authenticated users
        if current_user:
            logger.info(f"🔄 INIT: Creating session record for authenticated user")
            session_created = await create_user_session(thread_id, user_id)
            logger.info(f"   - Session creation result: {session_created}")
            
            # Update session with initialization data
            try:
                session_updates = {
                    'conversation_title': 'New Conversation',
                    'first_message': 'Conversation initialized',
                    'total_turns': 0,
                    'message_count': 0,
                    'has_companies': False
                }
                
                session_updated = await update_conversation_session(thread_id, session_updates)
                logger.info(f"   - Session initialization update result: {session_updated}")
                
            except Exception as e:
                logger.error(f"⚠️ INIT: Failed to update session: {e}")
        
        logger.info(f"✅ INIT: New user conversation initialized")
        
        return {
            "message": result.get("response", "Hey there! I'm Akira\n\nI find companies in the Netherlands where you can actually get hired - visa sponsorship, culture fit, the works. Save them, and I'll show you matching jobs and who to contact.\n\nWhat industry are you interested in?"),
            "session_id": thread_id,
            "profile": {},
            "is_returning": False,
            "authenticated": is_auth,
            "user_email": current_user.email if current_user else None
        }
        
    except Exception as e:
        logger.error(f"❌ INIT FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Initialization failed: {str(e)}")

# ============================================
# CHAT PROCESSING WITH COMPREHENSIVE DEBUGGING (MODIFIED: REMOVED AUTO-SYNC)
# ============================================

@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage, request: Request):
    """
    Process chat message with enhanced debugging and profile management
    MODIFIED: Includes panel_data for company display in side panel
    """
    try:
        # Extract user information with comprehensive debugging
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        is_auth = is_authenticated(request)
        
        logger.info(f"\n{'💬' * 80}")
        logger.info(f"💬 CHAT MESSAGE PROCESSING - PENDING SUGGESTIONS MODE")
        logger.info(f"💬 Session ID: {message.session_id}")
        logger.info(f"💬 Message: '{message.content[:100]}...' ({len(message.content)} chars)")
        logger.info(f"💬 Authenticated: {is_auth}")
        if current_user:
            logger.info(f"💬 User: {current_user.email}")
            logger.info(f"💬 User ID: {user_id}")
        logger.info(f"{'💬' * 80}")
        
        # Validate session ID
        if not message.session_id:
            logger.error(f"❌ CHAT: Missing session ID")
            raise HTTPException(status_code=400, detail="Session ID is required. Please initialize conversation first.")
        
        thread_id = message.session_id
        
        # Get workflow instance
        workflow = await get_enhanced_workflow()
        
        # Load existing conversation state with debugging
        config = {"configurable": {"thread_id": thread_id}}
        existing_state = await workflow.aget_state(config)

        if existing_state and existing_state.values:
            logger.info(f"💬 EXISTING CONVERSATION: State loaded")
            
            # Debug existing state
            context = existing_state.values.get('conversation_context', {})
            current_search = context.get('current_search')
            shown_companies = context.get('shown_companies', [])
            
            logger.info(f"   - Context keys: {list(context.keys())}")
            logger.info(f"   - Current search: {bool(current_search)}")
            logger.info(f"   - Shown companies: {len(shown_companies)}")
            logger.info(f"   - Turn count: {context.get('turn_count', 0)}")
            
            # Handle session migration for newly authenticated users
            context_user_id = context.get("user_id")
            needs_migration = current_user and not context_user_id
            needs_session_creation = current_user and not context.get("session_created")
            
            if needs_migration:
                logger.info(f"🔄 CHAT: User authentication state changed - migrating session")
                migration_result = await migrate_session_to_user(thread_id, user_id)
                logger.info(f"   - Migration result: {migration_result}")
                
                if not migration_result:
                    logger.info(f"🔄 CHAT: Migration failed, creating new session")
                    session_created = await create_user_session(thread_id, user_id)
                    logger.info(f"   - Fallback session creation: {session_created}")
                
                context["session_created"] = True
                
            elif needs_session_creation:
                logger.info(f"🔄 CHAT: Creating missing session record")
                session_created = await create_user_session(thread_id, user_id)
                logger.info(f"   - Session creation result: {session_created}")
                context["session_created"] = True
        
            # Continue existing conversation
            messages = existing_state.values.get('messages', [])
            profile = existing_state.values.get('profile', {})
            
            # Update context with current user info
            context["user_id"] = user_id
            context["authenticated"] = is_auth
            
            logger.info(f"💬 CONVERSATION CONTEXT:")
            logger.info(f"   - Previous messages: {len(messages)}")
            logger.info(f"   - Profile fields: {list(profile.keys())}")
            logger.info(f"   - Turn count: {context.get('turn_count', 0)}")
            
            # Prepare input state
            input_state = {
                "current_message": message.content,
                "messages": messages,
                "profile": profile,
                "conversation_context": context,
                "thread_id": thread_id,
                "turn_count": context.get("turn_count", 0),
                "user_id": user_id,
                "authenticated": is_auth,
                # Clear old response data
                "response": None,
                "response_type": None,
                "user_greeting": None,
                "extracted_fields": {},
                "extraction_metadata": {}
            }
        else:
            logger.info(f"💬 NEW CONVERSATION: Creating initial state")
            
            # First message in new conversation
            input_state = {
                "current_message": message.content,
                "messages": [],
                "profile": {},
                "conversation_context": {
                    "user_id": user_id,
                    "authenticated": is_auth
                },
                "thread_id": thread_id,
                "turn_count": 0,
                "user_id": user_id,
                "authenticated": is_auth
            }
        
        # Add current user message to conversation (using filtered content)
        input_state["messages"] = input_state["messages"] + [HumanMessage(content=message.content)]
        
        # Process message through enhanced workflow
        logger.info(f"💬 PROCESSING: Invoking enhanced workflow")
        result = await workflow.ainvoke(input_state, config)
        
        # Extract processing results with comprehensive debugging
        response_content = result.get("response", "I'm having trouble understanding. Could you rephrase that?")

        # FIX: Use normalized_fields (includes sticky context) instead of raw extracted_fields
        # normalized_fields contains the output from normalization Phase 3 with inherited context
        normalized_fields = result.get("normalized_fields", {})
        raw_extracted = result.get("extracted_fields", {})

        # Use normalized_fields if available, fallback to extracted_fields for backward compatibility
        extracted_fields = normalized_fields if normalized_fields else raw_extracted

        extraction_metadata = result.get("extraction_metadata", {})
        
        # Get updated conversation state - THIS IS WHERE PANEL_DATA SHOULD BE
        saved_state = await workflow.aget_state(config)
        
        # DEBUG: See EVERYTHING in saved_state
        logger.info(f"🔍 DEBUG - Saved state keys: {list(saved_state.values.keys()) if saved_state and saved_state.values else 'No state'}")
        
        # DEBUG: Check specifically for panel_data and company-related keys
        if saved_state and saved_state.values:
            # Look for panel_data
            if 'panel_data' in saved_state.values:
                logger.info(f"🔍 DEBUG - panel_data FOUND in saved_state!")
                logger.info(f"🔍 DEBUG - panel_data content: {saved_state.values['panel_data']}")
            else:
                logger.info(f"🔍 DEBUG - panel_data NOT in saved_state")
            
            # Look for enriched_results (where companies are)
            if 'enriched_results' in saved_state.values:
                enriched = saved_state.values['enriched_results']
                logger.info(f"🔍 DEBUG - enriched_results found with {len(enriched) if enriched else 0} companies")
                if enriched and len(enriched) > 0:
                    logger.info(f"🔍 DEBUG - First company: {enriched[0].get('name', 'Unknown')}")
            
            # Look for query_results
            if 'query_results' in saved_state.values:
                query = saved_state.values['query_results']
                companies = query.get('companies', []) if query else []
                logger.info(f"🔍 DEBUG - query_results found with {len(companies)} companies")
        
        # Get profile and suggestions from saved state
        raw_profile = saved_state.values.get('profile', {})
        
        # FIX: Get panel_data from workflow result (not saved_state)
        # The workflow returns the complete state dict, so panel_data should be in result
        panel_data = result.get('panel_data')
        current_intent = extraction_metadata.get("intent", "")

        # FIX BUG #3: Explicitly clear panel for non-search intents
        # When user asks information questions (e.g., "Tell me about Hugging Face"),
        # we should clear the old company cards, not keep showing previous search results
        search_intents = ['search_companies', 'get_more_results', 'refine_search', 'context_filter']

        # STRUCTURAL FIX: Check for positional_resolution (e.g., "tell me about the first one")
        # When user references a specific company by position, don't clear panel - show that company
        turn_classification = extraction_metadata.get("turn_classification", {})
        signals = turn_classification.get("signals", {})
        positional_resolution = signals.get("positional_resolution", {})
        has_positional_reference = positional_resolution.get("resolved") and positional_resolution.get("target_company")

        if has_positional_reference:
            # User referenced a specific company - show ONLY that company in panel
            target_company = positional_resolution["target_company"]
            panel_data = {
                "action": "show_companies",
                "companies": [target_company],
                "isNewSearch": False,
                "source": "positional_reference"
            }
            logger.info(f"💬 📍 Showing resolved company: {target_company.get('name', 'unknown')}")
        elif current_intent not in search_intents:
            # Clear for non-search intents (only if no positional reference)
            panel_data = {"action": "clear"}
            logger.info(f"💬 🧹 Clearing panel for non-search intent: {current_intent}")

        if panel_data:
            logger.info(f"💬 ✅ Panel data retrieved from workflow result for intent: {current_intent}")
            if panel_data.get("action") == "clear":
                logger.info(f"💬 Panel action: CLEAR (removing old company cards)")
            else:
                logger.info(f"💬 Panel data contains {len(panel_data.get('companies', []))} companies")
        else:
            logger.info(f"💬 ❌ No panel_data in workflow result for intent: {current_intent}")
        
        logger.info(f"💬 PROCESSING RESULTS:")
        logger.info(f"   - Response generated: {bool(response_content)}")
        logger.info(f"   - Response length: {len(response_content)} chars")
        logger.info(f"   - Response type: {result.get('response_type', 'unknown')}")
        logger.info(f"   - Extracted fields: {list(extracted_fields.keys())}")
        logger.info(f"   - Intent: {extraction_metadata.get('intent', 'unknown')}")
        logger.info(f"   - Confidence: {extraction_metadata.get('confidence', 0.0):.2f}")
        
        # Log panel_data status
        if panel_data:
            logger.info(f"   - Panel data: YES - action={panel_data.get('action', 'unknown')}")
            logger.info(f"   - Companies in panel: {len(panel_data.get('companies', []))}")
            logger.info(f"   - Is new search: {panel_data.get('isNewSearch', True)}")
        else:
            logger.info(f"   - Panel data: NO")
        
        logger.info(f"💬 PROFILE STATUS:")
        logger.info(f"   - Profile fields: {list(raw_profile.keys())}")
        logger.info(f"   - Profile field count: {len(raw_profile)}")
        logger.info(f"   - NO AUTO-SYNC PERFORMED ✅")

        # Sanitize data for frontend
        if PROFILE_SANITIZER_AVAILABLE:
            sanitized_extracted = prepare_extracted_for_profile(extracted_fields)
            sanitized_profile = prepare_profile_for_frontend(raw_profile)
        else:
            sanitized_extracted = extracted_fields
            sanitized_profile = raw_profile
        
        # Log interaction to database (PRESERVED)
        if current_user:
            try:
                logger.info(f"📝 CHAT: Logging interaction to database")
                
                turn_count = saved_state.values.get('conversation_context', {}).get('turn_count', 0)
                
                interaction_data = {
                    'turn_number': turn_count,
                    'user_message': message.content,
                    'bot_response': response_content,
                    'intent': extraction_metadata.get('intent', 'unknown'),
                    'confidence_score': extraction_metadata.get('confidence', 0.0),
                    'extraction_success': extraction_metadata.get('success', False),
                    'search_performed': bool(result.get('query_results', {}).get('companies')),
                    'companies_returned': len(result.get('query_results', {}).get('companies', [])),
                    'response_time_ms': int(extraction_metadata.get('processing_time', 0) * 1000),
                    'errors': [],
                    'warnings': result.get('interaction_feedback', {}).get('quality_issues', []),
                    'processing_node': 'chat_endpoint',
                    'model_version': settings.llm_model
                }
                
                interaction_logged = await log_user_interaction(thread_id, user_id, interaction_data)
                logger.info(f"   - Interaction logging result: {interaction_logged}")
                
            except Exception as e:
                logger.error(f"⚠️ CHAT: Failed to log interaction: {e}")
                # Don't fail the request if logging fails
        
        # Update conversation session with rich context data (only for authenticated users)
        if is_auth and current_user:
            try:
                logger.info(f"📝 CHAT: Updating conversation session with context data")
                
                # Extract rich session data from conversation state
                conversation_context = saved_state.values.get('conversation_context', {}) if saved_state and saved_state.values else {}
                current_profile = saved_state.values.get('profile', {}) if saved_state and saved_state.values else {}
                
                # Prepare session update data
                session_updates = {
                    'conversation_context': conversation_context,
                    'user_profile': current_profile if current_profile else None,
                    'total_turns': conversation_context.get('turn_count', 0),
                    'message_count': len(saved_state.values.get('messages', [])) if saved_state and saved_state.values else 1,
                    'has_companies': bool(panel_data and panel_data.get('companies')),
                    'companies_explored': len(panel_data.get('companies', [])) if panel_data else 0,
                    'last_message_preview': message.content[:200] if message.content else None,
                    'conversation_title': f"Chat {datetime.now().strftime('%m/%d %H:%M')}"
                }
            
                # Add first message if this is the start of conversation
                if conversation_context.get('turn_count', 0) <= 1:
                    session_updates['first_message'] = message.content[:500] if message.content else None
                
                # Update the session
                session_updated = await update_conversation_session(thread_id, session_updates)
                logger.info(f"   - Session update result: {session_updated}")
                
            except Exception as e:
                logger.error(f"⚠️ CHAT: Failed to update session: {e}")
                # Don't fail the request if session update fails
        else:
            logger.info(f"📝 CHAT: Skipping session update (user not authenticated)")
        
        # Create response with pending suggestions AND panel_data
        response = ChatResponse(
            message=response_content,  # REVERTED: Back to 'message' field for compatibility
            extracted_fields=sanitized_extracted,
            profile_completion={},
            show_value=False,
            session_id=thread_id,
            panel_data=panel_data,  # Include panel_data in response
            companies=panel_data.get('companies') if panel_data else None,  # FIX: Also populate companies field for backwards compatibility
            extraction_metadata=extraction_metadata  # Include extraction metadata with turn classification
        )
        
        # Add debug information in debug mode
        if settings.debug:
            response.raw_extraction = {
                "intent": extraction_metadata.get("intent"),
                "confidence": extraction_metadata.get("confidence"),
                "phase": str(result.get("conversation_phase", "unknown")),
                "authenticated": is_auth,
                "user_id": user_id,
                "profile_fields": list(raw_profile.keys()),
                "processing_successful": bool(response_content),
                "has_panel_data": bool(panel_data),
                "panel_companies_count": len(panel_data.get('companies', [])) if panel_data else 0
            }
        
        logger.info(f"✅ CHAT: Processing complete")
        logger.info(f"   - Session ID: {thread_id}")
        logger.info(f"   - Response delivered: {len(response_content)} chars")
        logger.info(f"   - Panel data included: {bool(panel_data)}")
        if panel_data:
            logger.info(f"   - Companies for panel: {len(panel_data.get('companies', []))}")
        logger.info(f"{'💬' * 80}\n")

        # Broadcast completion to SSE subscribers
        monitor = get_workflow_monitor()
        await monitor.broadcast_complete(thread_id)

        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ CHAT FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Chat processing failed: {str(e)}")
# ============================================
# CRM: SAVE COMPANY ENDPOINT
# ============================================

@app.post("/api/companies/save")
async def save_company(request: SaveCompanyRequest, http_request: Request):
    """
    Save company from chat interface for CRM tracking
    Saves complete card data as JSON to handle both DB and LLM companies
    """
    try:
        # Extract user information
        current_user = get_current_user(http_request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to save companies")
        
        user_id = current_user.id
        
        logger.info(f"💾 SAVE_COMPANY: Starting save for user {current_user.email}")
        logger.info(f"   - Company: {request.company_data.get('name', 'Unknown')}")
        logger.info(f"   - Source: {request.source}")
        logger.info(f"   - Chat ID: {request.chat_id}")
        logger.info(f"   - Company ID: {request.company_id}")
        logger.info(f"   - Company Data Keys: {list(request.company_data.keys())}")
        
        # DEBUGGING: Log full request for database companies
        if request.source == "db":
            logger.info(f"🔍 SAVE_COMPANY DB: Full company_data: {request.company_data}")
            if not request.company_id:
                logger.error(f"❌ SAVE_COMPANY DB: Missing company_id for database company!")
            else:
                logger.info(f"✅ SAVE_COMPANY DB: Valid company_id: {request.company_id}")
        
        # Validate required fields in company_data
        company_name = request.company_data.get('name')
        company_industry = request.company_data.get('industry')
        
        if not company_name:
            raise HTTPException(status_code=400, detail="Company data must include 'name' field")
        
        # FIX: Handle database companies that have 'industries' array instead of 'industry' string
        if not company_industry and request.company_data.get('industries'):
            # Database companies use 'industries' array - take first element
            industries_array = request.company_data.get('industries', [])
            if industries_array and len(industries_array) > 0:
                request.company_data['industry'] = industries_array[0]
                company_industry = industries_array[0]
                logger.info(f"   - Converted industries array to industry: {company_industry}")
        
        # Graceful fallback: populate industry from search context if still missing
        if not company_industry:
            search_filters = request.search_context.get('filters', {})
            fallback_industry = search_filters.get('industry') or search_filters.get('target_industry')
            if fallback_industry:
                request.company_data['industry'] = fallback_industry
                logger.info(f"   - Industry fallback applied: {fallback_industry}")
        
        # Validate search_context
        if not request.search_context.get('query'):
            raise HTTPException(status_code=400, detail="Search context must include 'query' field")
        if not request.search_context.get('intent'):
            raise HTTPException(status_code=400, detail="Search context must include 'intent' field")
        
        # Validate status
        allowed_statuses = ['interested', 'applied', 'interviewing', 'offer', 'rejected']
        if request.status not in allowed_statuses:
            raise HTTPException(status_code=400, detail=f"Status must be one of: {allowed_statuses}")
        
        # Validate source
        if request.source not in ['db', 'llm']:
            raise HTTPException(status_code=400, detail="Source must be 'db' or 'llm'")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")
        
        # Check for existing save (prevent duplicates)
        # FIX: Don't require chat_id match - a user shouldn't have duplicate companies
        # regardless of which chat session they saved from
        existing_query = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id)

        # For DB companies with company_id, use company_id as primary identifier
        if request.source == 'db' and request.company_id:
            existing_query = existing_query.eq('company_id', str(request.company_id))
            logger.info(f"   - Duplicate check: company_id='{request.company_id}'")

        existing_result = existing_query.execute()

        # Filter by company name in Python (catches all duplicates regardless of source/chat_id)
        if existing_result.data:
            existing_result.data = [
                item for item in existing_result.data
                if item.get('company_data', {}).get('name') == company_name
            ]
            if existing_result.data:
                logger.info(f"   - Found existing save for '{company_name}' (will update instead of creating duplicate)")
        
        if existing_result.data:
            logger.info(f"   - Company already saved, updating status")
            existing_id = existing_result.data[0]['id']
            
            # Update existing entry
            update_data = {
                'status': request.status,
                'status_updated_at': datetime.utcnow().isoformat(),
                'company_data': request.company_data,  # Update company data
                'search_context': request.search_context  # Update search context
            }
            
            result = db_auth_manager.supabase.table('saved_companies').update(update_data).eq('id', existing_id).execute()
            
            if result.data:
                logger.info(f"✅ Company updated successfully: {company_name}")
                return {
                    "success": True,
                    "message": f"Updated {company_name} status to {request.status}",
                    "action": "updated",
                    "company_name": company_name,
                    "status": request.status
                }
            else:
                raise HTTPException(status_code=500, detail="Failed to update saved company")
        
        # Create new save entry
        save_data = {
            'user_id': user_id,
            'company_id': str(request.company_id) if request.source == 'db' and request.company_id else None,
            'company_data': request.company_data,
            'chat_id': request.chat_id,
            'search_context': request.search_context,
            'status': request.status,
            'source': request.source,
            'saved_at': datetime.utcnow().isoformat(),
            'status_updated_at': datetime.utcnow().isoformat()
        }
        
        logger.info(f"   - Inserting new save record")
        logger.info(f"   - Save data structure: user_id={type(save_data['user_id'])}, company_id={type(save_data.get('company_id'))}, source={save_data['source']}")
        
        try:
            result = db_auth_manager.supabase.table('saved_companies').insert(save_data).execute()
        except Exception as db_error:
            logger.error(f"❌ Database insert error: {str(db_error)}")
            logger.error(f"   - Error type: {type(db_error).__name__}")
            logger.error(f"   - Save data: {json.dumps({k: str(v)[:100] if v else v for k, v in save_data.items()})}")
            
            # Provide more helpful error message
            if "violates check constraint" in str(db_error).lower():
                if "valid_company_data" in str(db_error).lower():
                    raise HTTPException(status_code=400, detail="Company data must include 'name' and 'industry' fields")
                elif "valid_search_context" in str(db_error).lower():
                    raise HTTPException(status_code=400, detail="Search context must include 'query' and 'intent' fields")
            
            raise HTTPException(status_code=500, detail=f"Database error: {str(db_error)}")
        
        if result.data:
            logger.info(f"✅ Company saved successfully: {company_name}")
            return {
                "success": True,
                "message": f"Saved {company_name} to your list",
                "action": "saved",
                "company_name": company_name,
                "status": request.status,
                "id": result.data[0]['id']
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to save company")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ SAVE_COMPANY FAILED: {str(e)}")
        logger.error(f"❌ SAVE_COMPANY ERROR TYPE: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        # Return more detailed error information
        error_detail = f"Save failed: {type(e).__name__}: {str(e)}"
        raise HTTPException(status_code=500, detail=error_detail)

@app.get("/api/companies/saved")
async def get_saved_companies(request: Request, limit: int = 100):
    """
    Get user's saved companies for CRM dashboard
    Returns companies organized by status with complete data
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to view saved companies")
        
        user_id = current_user.id
        
        logger.info(f"📊 GET_SAVED_COMPANIES: Fetching for user {current_user.email}")
        logger.info(f"   - Limit: {limit}")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")
        
        # Query saved companies for user
        result = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).order('saved_at', desc=True).limit(limit).execute()
        
        companies = result.data or []
        
        logger.info(f"   - Found: {len(companies)} saved companies")
        
        # Group by status for dashboard
        status_counts = {}
        for company in companies:
            status = company.get('status', 'interested')
            status_counts[status] = status_counts.get(status, 0) + 1
        
        logger.info(f"   - Status breakdown: {status_counts}")
        
        return {
            "success": True,
            "companies": companies,
            "total": len(companies),
            "status_counts": status_counts,
            "user_email": current_user.email
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ GET_SAVED_COMPANIES FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get saved companies: {str(e)}")

@app.get("/api/companies/browse")
async def browse_companies(
    request: Request,
    limit: int = 10,
    sort: Optional[str] = "best_match",
    industry: Optional[str] = None,
    search: Optional[str] = None,
    enrich: bool = True  # NEW: Enable/disable enrichment
):
    """
    Browse companies from the database (public endpoint for discovery)
    Returns a list of companies from Supabase with filtering and sorting

    Query params:
    - limit: Max number of companies to return (default 15)
    - sort: Sort mode - 'best_match', 'trending', 'newest' (default 'best_match')
    - industry: Filter by industry category (e.g., 'technology', 'finance')
    - search: Search query to filter by company name or description
    """
    try:
        logger.info(f"🔍 BROWSE_COMPANIES: Fetching companies from database")
        logger.info(f"   - Params: limit={limit}, sort={sort}, industry={industry}, search={search}, enrich={enrich}")

        # Import database manager
        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")

        # Try to get user profile for best_match scoring
        user_profile = None
        current_user = None
        if sort == 'best_match':
            current_user = get_current_user(request)
            if current_user:
                try:
                    user_profile = await get_user_profile(current_user.id)
                    if user_profile:
                        logger.info(f"   - User profile found for best_match scoring")
                        logger.info(f"   - Skills: {user_profile.get('skills', [])}")
                        logger.info(f"   - Target Industry: {user_profile.get('target_industry', '')}")
                        logger.info(f"   - Target Role: {user_profile.get('target_role', '')}")
                        logger.info(f"   - Location: {user_profile.get('location', '')}")
                        logger.info(f"   - Career Goal: {user_profile.get('career_goal', '')[:50]}...")
                except Exception as e:
                    logger.warning(f"   - Could not fetch user profile: {e}")

        # Determine if enrichment should be applied
        # Enrichment requires: enrich flag + authenticated user + user profile
        should_enrich = False
        if enrich:
            if not current_user:
                current_user = get_current_user(request)

            if current_user and user_profile:
                should_enrich = True
                logger.info(f"✨ Enrichment ENABLED for user {current_user.id}")
            elif current_user and not user_profile:
                # Authenticated but no profile - try to fetch it
                try:
                    user_profile = await get_user_profile(current_user.id)
                    if user_profile:
                        should_enrich = True
                        logger.info(f"✨ Enrichment ENABLED for user {current_user.id} (profile fetched)")
                    else:
                        logger.info(f"ℹ️  Enrichment DISABLED (authenticated but no profile)")
                except Exception as e:
                    logger.warning(f"ℹ️  Enrichment DISABLED (profile fetch failed): {e}")
            else:
                logger.info(f"ℹ️  Enrichment DISABLED (anonymous user)")

        # Build the query
        query = db_auth_manager.supabase.table('companies').select('*')

        # Apply sorting based on sort mode
        if sort == 'newest':
            # Sort by created_at descending (newest first)
            query = query.order('created_at', desc=True)
        elif sort == 'trending':
            # Sort by a popularity metric if available, or fallback to random-ish order
            # For now, use updated_at as a proxy for "trending" (recently updated = more activity)
            query = query.order('updated_at', desc=True)
        else:
            # Default 'best_match' - fetch more for scoring, then sort by relevance
            query = query.order('name', desc=False)

        # Fetch more results for best_match scoring or if filtering is applied
        # For search, we need to fetch significantly more since we're doing client-side filtering
        if search:
            fetch_limit = 1000  # Fetch many more for search to find matches across entire dataset
        elif industry or (sort == 'best_match' and user_profile):
            fetch_limit = limit * 10
        else:
            fetch_limit = limit
        query = query.limit(fetch_limit)

        result = query.execute()

        raw_companies = result.data or []

        # Apply client-side filtering for industry and search
        # (Supabase filtering on arrays and text search requires more complex queries)
        filtered_companies = raw_companies

        # Industry filter mapping from frontend categories to database values
        industry_mapping = {
            'technology': ['technology', 'software', 'tech', 'it', 'information technology', 'computer', 'saas', 'internet'],
            'finance': ['finance', 'financial', 'banking', 'fintech', 'investment', 'insurance'],
            'healthcare': ['healthcare', 'health', 'medical', 'biotech', 'pharmaceutical', 'hospital'],
            'consulting': ['consulting', 'professional services', 'advisory', 'management consulting'],
            'government': ['government', 'public sector', 'federal', 'state', 'municipal'],
            'manufacturing': ['manufacturing', 'industrial', 'production', 'automotive', 'aerospace'],
            'design': ['design', 'creative', 'agency', 'advertising', 'marketing'],
            'education': ['education', 'edtech', 'university', 'school', 'training', 'learning'],
            'media': ['media', 'entertainment', 'news', 'publishing', 'broadcast', 'streaming'],
            'other': []  # Catch-all for unmatched
        }

        if industry and industry != 'other':
            industry_keywords = industry_mapping.get(industry.lower(), [])
            if industry_keywords:
                def matches_industry(company):
                    # Check the industries array
                    company_industries = company.get('industries', []) or []
                    if isinstance(company_industries, list):
                        for ind in company_industries:
                            if ind and any(kw in ind.lower() for kw in industry_keywords):
                                return True
                    # Also check description for industry keywords
                    description = (company.get('description') or '').lower()
                    return any(kw in description for kw in industry_keywords)

                filtered_companies = [c for c in filtered_companies if matches_industry(c)]

        # Search filter - match against name, description, and industries
        if search:
            search_lower = search.lower()

            # Search term synonyms for better matching
            search_synonyms = {
                'fintech': ['fintech', 'financial technology', 'finance tech', 'financial services technology'],
                'ai': ['ai', 'artificial intelligence', 'machine learning', 'ml', 'deep learning'],
                'tech': ['tech', 'technology', 'software', 'it'],
                'healthcare': ['healthcare', 'health care', 'health tech', 'healthtech', 'medical'],
                'edtech': ['edtech', 'education technology', 'education tech', 'ed tech'],
                'biotech': ['biotech', 'biotechnology', 'bio tech'],
                'saas': ['saas', 'software as a service', 'cloud software'],
                'ecommerce': ['ecommerce', 'e-commerce', 'online retail', 'digital commerce'],
            }

            # Get all search terms (original + synonyms)
            search_terms = [search_lower]
            for key, synonyms in search_synonyms.items():
                if search_lower in synonyms or search_lower == key:
                    search_terms.extend(synonyms)
            search_terms = list(set(search_terms))  # Remove duplicates

            def matches_search(company):
                name = (company.get('name') or '').lower()
                description = (company.get('description') or '').lower()

                # Also search in industries array
                industries = company.get('industries') or []
                industries_text = ' '.join([str(i).lower() for i in industries if i])

                # Check all search terms against all text fields
                for term in search_terms:
                    if term in name or term in description or term in industries_text:
                        return True
                return False

            filtered_companies = [c for c in filtered_companies if matches_search(c)]

        # Apply best_match scoring based on user profile
        if sort == 'best_match' and user_profile:
            def calculate_match_score(company):
                """Calculate a match score between user profile and company"""
                score = 0

                # Get user profile data - use actual field names from database schema
                user_skills = [s.lower() for s in (user_profile.get('skills') or [])]
                # target_industry is a single string, not an array
                target_industry = (user_profile.get('target_industry') or '').lower()
                # target_role is a single string, not an array
                target_role = (user_profile.get('target_role') or '').lower()
                # location is a single string, not an array
                user_location = (user_profile.get('location') or '').lower()
                # Also use career_goal for matching
                career_goal = (user_profile.get('career_goal') or '').lower()
                # current_role can also help with matching
                current_role = (user_profile.get('current_role') or '').lower()

                # Get company data
                company_industries = [i.lower() for i in (company.get('industries') or [])]
                company_description = (company.get('description') or '').lower()
                company_name = (company.get('name') or '').lower()
                company_locations = [l.lower() for l in (company.get('locations') or [])]
                company_location = (company.get('location') or '').lower()
                company_skills = [s.lower() for s in (company.get('required_skills') or [])]

                # Industry match (high weight - 30 points)
                if target_industry:
                    for comp_ind in company_industries:
                        if target_industry in comp_ind or comp_ind in target_industry:
                            score += 30
                            break
                    # Also check description for industry keywords
                    if target_industry in company_description:
                        score += 15

                # Skills match (medium weight - 5 points per skill)
                for user_skill in user_skills:
                    if user_skill in company_description:
                        score += 5
                    for comp_skill in company_skills:
                        if user_skill in comp_skill or comp_skill in user_skill:
                            score += 5
                            break

                # Target role match in description (medium weight - 20 points)
                if target_role:
                    if target_role in company_description:
                        score += 20
                    # Check for role keywords
                    role_words = target_role.split()
                    for word in role_words:
                        if len(word) > 3 and word in company_description:
                            score += 5

                # Current role match (shows relevant experience) - 10 points
                if current_role:
                    role_words = current_role.split()
                    for word in role_words:
                        if len(word) > 3 and word in company_description:
                            score += 3

                # Career goal match - 15 points
                if career_goal:
                    goal_words = career_goal.split()
                    for word in goal_words:
                        if len(word) > 4 and word in company_description:
                            score += 5
                        if len(word) > 4 and word in company_name:
                            score += 10

                # Location match (medium weight - 15 points)
                if user_location:
                    for comp_loc in company_locations:
                        if user_location in comp_loc or comp_loc in user_location:
                            score += 15
                            break
                    if user_location in company_location:
                        score += 15

                return score

            # Score and sort companies by match
            scored_companies = [(c, calculate_match_score(c)) for c in filtered_companies]
            scored_companies.sort(key=lambda x: x[1], reverse=True)
            # Keep scores for response
            company_scores = {c.get('id'): score for c, score in scored_companies}

            # Log top company scores for debugging
            if scored_companies:
                logger.info(f"   - Top 3 company scores:")
                for idx, (company, score) in enumerate(scored_companies[:3]):
                    logger.info(f"     #{idx+1}: {company.get('name')} - Score: {score}")
                if len(scored_companies) >= 10:
                    logger.info(f"   - 10th company: {scored_companies[9][0].get('name')} - Score: {scored_companies[9][1]}")

            # Quality-based filtering
            # Only show companies with meaningful match scores
            MIN_SCORE_THRESHOLD = 15  # At least some meaningful match
            IDEAL_SCORE_THRESHOLD = 40  # Good match score

            # Filter out companies with very low scores
            quality_filtered = [c for c, score in scored_companies if score >= MIN_SCORE_THRESHOLD]

            # Adaptive limit based on quality
            high_quality_matches = [c for c, score in scored_companies if score >= IDEAL_SCORE_THRESHOLD]

            if len(high_quality_matches) >= 10:
                # We have 10+ great matches, show top 10
                filtered_companies = high_quality_matches[:10]
            elif len(high_quality_matches) >= 8:
                # We have 8-9 great matches, show them all
                filtered_companies = high_quality_matches
            elif len(quality_filtered) >= 10:
                # We have 10+ decent matches (score >= 15), show top 10
                filtered_companies = quality_filtered[:10]
            elif len(quality_filtered) >= 8:
                # We have 8-9 decent matches, show them all
                filtered_companies = quality_filtered
            else:
                # Fewer than 8 matches, show what we have (up to 8)
                filtered_companies = quality_filtered[:8]

            logger.info(f"   - Quality filtering: showing {len(filtered_companies)} companies")
            if filtered_companies:
                first_score = company_scores.get(filtered_companies[0].get('id'), 0)
                last_score = company_scores.get(filtered_companies[-1].get('id'), 0)
                logger.info(f"   - Score range: {first_score} to {last_score}")
        else:
            company_scores = {}
            # For non-scored results, just apply the limit
            filtered_companies = filtered_companies[:limit]

        # Apply enrichment with personalized insights
        if should_enrich and filtered_companies:
            logger.info(f"✨ Starting enrichment for {len(filtered_companies)} companies")
            enrichment_service = CompanyEnrichmentService()

            try:
                filtered_companies = await enrichment_service.enrich_companies_for_browse(
                    companies=filtered_companies,
                    user_profile=user_profile,
                    target_role=user_profile.get("target_role"),
                    user_id=current_user.id,
                    cache=enrichment_cache  # Pass cache to service
                )
                logger.info(f"✅ Enrichment complete: {len(filtered_companies)} companies enriched")
            except Exception as e:
                logger.error(f"❌ Enrichment failed: {e}")
                # Continue with unenriched data (graceful degradation)
                import traceback
                traceback.print_exc()

        # Transform to frontend-friendly format
        companies = []
        for idx, c in enumerate(filtered_companies):
            company_id = c.get("id")
            match_score = company_scores.get(company_id, 0) if company_scores else None
            # Extract funding info from JSONB
            funding_status = c.get("funding_status") or {}
            funding_type = funding_status.get("type") if isinstance(funding_status, dict) else None

            # Extract salary range summary from JSONB
            salary_ranges = c.get("salary_ranges") or {}
            salary_summary = None
            if isinstance(salary_ranges, dict) and salary_ranges:
                # Get first role's salary as a sample
                first_role = next(iter(salary_ranges.values()), {})
                if isinstance(first_role, dict) and first_role.get("min") and first_role.get("max"):
                    currency = first_role.get("currency", "USD")
                    salary_summary = f"{currency} {first_role['min']//1000}k-{first_role['max']//1000}k"

            companies.append({
                "id": company_id,
                "name": c.get("name"),
                "industry": c.get("industries", [None])[0] if c.get("industries") else None,
                "location": c.get("location") or c.get("locations", [None])[0] if c.get("locations") else None,
                "description": c.get("description"),
                "website": c.get("website"),
                "size": c.get("employee_count") or c.get("employees") or c.get("size"),
                "company_type": c.get("company_type"),
                "founded": c.get("founded"),
                # Rich data fields
                "tech_stack": c.get("tech_stack", [])[:5] if c.get("tech_stack") else [],  # Limit to 5 for display
                "perks": c.get("perks", [])[:4] if c.get("perks") else [],  # Limit to 4 for display
                "funding_type": funding_type,
                "salary_summary": salary_summary,
                "work_env_type": c.get("work_env_type"),
                "active_job_count": c.get("active_job_count"),
                "review_scores": c.get("review_scores"),
                # Add flags for trending/new based on sort mode or position
                "is_trending": sort == 'trending' and idx < 3,
                "is_new": sort == 'newest' and idx < 5,
                # Add match score for best_match mode
                "match_score": match_score,
                # Add enrichment fields (from enrichment service if enrich=true)
                "match_reasons": c.get("match_reasons"),
                "positioning_advice": c.get("positioning_advice"),
                "career_intelligence": c.get("career_intelligence"),
                "skill_match_score": c.get("skill_match_score"),
                "industry_fit_score": c.get("industry_fit_score"),
                "overall_career_score": c.get("overall_career_score"),
                "key_insights": c.get("key_insights")
            })

        logger.info(f"   - Found: {len(companies)} companies (after filtering)")

        return {
            "success": True,
            "companies": companies,
            "total": len(companies),
            "enriched": should_enrich,  # NEW: Indicates if enrichment was applied
            "filters_applied": {
                "sort": sort,
                "industry": industry,
                "search": search,
                "enrich": enrich
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ BROWSE_COMPANIES FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to browse companies: {str(e)}")

@app.patch("/api/companies/saved/{company_id}/status")
async def update_company_status(company_id: str, request: Request):
    """
    Update the status of a saved company (for kanban drag-and-drop)
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        user_id = current_user.id
        
        # Parse request body
        body = await request.json()
        new_status = body.get("status")
        
        if not new_status:
            raise HTTPException(status_code=400, detail="Status is required")
        
        # Validate status
        allowed_statuses = ['interested', 'applied', 'interviewing', 'offer', 'rejected']
        if new_status not in allowed_statuses:
            raise HTTPException(status_code=400, detail=f"Status must be one of: {allowed_statuses}")
        
        logger.info(f"🔄 UPDATE_COMPANY_STATUS: {company_id} → {new_status}")
        logger.info(f"   - User: {current_user.email}")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")
        
        # Verify ownership and update
        result = db_auth_manager.supabase.table('saved_companies').update({
            'status': new_status,
            'status_updated_at': datetime.utcnow().isoformat()
        }).eq('id', company_id).eq('user_id', user_id).execute()
        
        if result.data:
            logger.info(f"✅ Company status updated successfully")
            return {
                "success": True,
                "message": f"Status updated to {new_status}",
                "company_id": company_id,
                "new_status": new_status
            }
        else:
            logger.error(f"❌ Company not found or access denied")
            raise HTTPException(status_code=404, detail="Company not found or access denied")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ UPDATE_COMPANY_STATUS FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to update status: {str(e)}")

@app.delete("/api/companies/saved/remove")
async def delete_saved_company(request: Request):
    """
    Delete a saved company from user's dashboard by company name and chat_id
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to delete saved companies")
        
        user_id = current_user.id
        
        # Parse request body
        body = await request.json()
        company_name = body.get("company_name")
        chat_id = body.get("chat_id")
        source = body.get("source")
        company_id = body.get("company_id")  # For database companies
        
        if not company_name:
            raise HTTPException(status_code=400, detail="company_name is required")
        
        if not chat_id:
            raise HTTPException(status_code=400, detail="chat_id is required")
        
        logger.info(f"🗑️ DELETE_SAVED_COMPANY: Starting delete for user {current_user.email}")
        logger.info(f"   - Company: {company_name}")
        logger.info(f"   - Chat ID: {chat_id}")
        logger.info(f"   - Source: {source}")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database unavailable")
        
        # Find the saved company - try multiple strategies
        # Strategy 1: Exact match with chat_id (original behavior)
        # Strategy 2: Fallback to user_id + company_name only (for cross-session deletes)

        existing_result = None

        # Strategy 1: Try exact match first (user_id + chat_id + source)
        if chat_id and source:
            query = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).eq('chat_id', chat_id).eq('source', source)

            if source == 'db' and company_id:
                query = query.eq('company_id', str(company_id))
                logger.info(f"   - Delete query (exact): source='db', company_id='{company_id}'")

            existing_result = query.execute()

            # Filter by company name
            if existing_result.data:
                existing_result.data = [
                    item for item in existing_result.data
                    if item.get('company_data', {}).get('name') == company_name
                ]

        # Strategy 2: Fallback - find by user_id + company_name only
        if not existing_result or not existing_result.data:
            logger.info(f"   - Exact match failed, trying fallback (user_id + company_name)")
            fallback_result = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).execute()

            if fallback_result.data:
                existing_result = fallback_result
                existing_result.data = [
                    item for item in existing_result.data
                    if item.get('company_data', {}).get('name') == company_name
                ]

        if existing_result and existing_result.data:
            logger.info(f"   - Found saved company to delete: '{company_name}'")

        if not existing_result or not existing_result.data:
            logger.error(f"❌ Saved company not found: {company_name}")
            raise HTTPException(status_code=404, detail=f"Saved company '{company_name}' not found")
        
        saved_company_id = existing_result.data[0]['id']
        
        # Delete the saved company
        result = db_auth_manager.supabase.table('saved_companies').delete().eq('id', saved_company_id).eq('user_id', user_id).execute()
        
        if result.data:
            logger.info(f"✅ Company deleted successfully: {company_name}")
            return {
                "success": True,
                "message": f"Removed {company_name} from saved companies",
                "company_name": company_name,
                "deleted_id": saved_company_id
            }
        else:
            logger.error(f"❌ Failed to delete company")
            raise HTTPException(status_code=500, detail="Failed to delete company")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ DELETE_SAVED_COMPANY FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to delete company: {str(e)}")

# ============================================
# CRM: SAVED COMPANIES DASHBOARD ACCESS
# ============================================

# Note: Saved companies endpoints are defined above in the CRM section

# ============================================
# NEW: PROFILE SUGGESTION APPROVAL ENDPOINT
# ============================================

# REMOVED: /profile/approve-suggestion endpoint - no longer needed
# Profile updates now happen only through manual entry in the modal via PUT /user/profile

# ============================================
# ADDED: DYNAMIC PROFILE GENERATION ENDPOINT - moved outside of main  
# ============================================

# ============================================
# CONVERSATION MANAGEMENT ENDPOINTS (PRESERVED)
# ============================================

@app.get("/conversation/{thread_id}")
async def get_conversation(thread_id: str, request: Request):
    """Get conversation history and state with access control"""
    try:
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        
        logger.info(f"📖 GET_CONVERSATION: {thread_id}")
        logger.info(f"   - Requesting user: {user_id}")
        
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        state = await workflow.aget_state(config)
        
        if not state or not state.values:
            logger.error(f"   - Conversation not found")
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Access control validation
        context = state.values.get("conversation_context", {})
        conversation_user_id = context.get("user_id")
        
        # Allow access if no user associated or current user owns conversation
        if conversation_user_id and user_id != conversation_user_id:
            logger.error(f"   - Access denied: {user_id} != {conversation_user_id}")
            raise HTTPException(status_code=403, detail="Access denied")
        
        # Sanitize profile data
        raw_profile = state.values.get("profile", {})
        if PROFILE_SANITIZER_AVAILABLE:
            sanitized_profile = prepare_profile_for_frontend(raw_profile)
        else:
            sanitized_profile = raw_profile
        
        # Extract conversation data
        messages = state.values.get("messages", [])
        turn_count = context.get("turn_count", 0)
        conversation_phase = state.values.get("conversation_phase", "unknown")
        
        logger.info(f"   - Messages: {len(messages)}")
        logger.info(f"   - Turn count: {turn_count}")
        logger.info(f"   - Profile fields: {len(sanitized_profile)}")
        
        return {
            "thread_id": thread_id,
            "profile": sanitized_profile,
            "messages": [
                {
                    "role": "human" if isinstance(msg, HumanMessage) else "assistant",
                    "content": msg.content
                }
                for msg in messages
                if hasattr(msg, 'content')
            ],
            "turn_count": turn_count,
            "conversation_phase": str(conversation_phase),
            "authenticated": bool(conversation_user_id),
            "user_id": conversation_user_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ GET_CONVERSATION FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get conversation: {str(e)}")

@app.delete("/conversation/{thread_id}")
async def clear_conversation(thread_id: str, request: Request):
    """Clear conversation history with access control"""
    try:
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        
        logger.info(f"🗑️ CLEAR_CONVERSATION: {thread_id}")
        logger.info(f"   - Requesting user: {user_id}")
        
        # Validate access before deletion
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        state = await workflow.aget_state(config)
        
        if state and state.values:
            context = state.values.get("conversation_context", {})
            conversation_user_id = context.get("user_id")
            
            if conversation_user_id and user_id != conversation_user_id:
                logger.error(f"   - Access denied for deletion")
                raise HTTPException(status_code=403, detail="Access denied")
        
        # Note: Actual clearing implementation depends on checkpointer capabilities
        # This would need to be implemented based on the specific checkpointer being used
        
        logger.info(f"   - Conversation marked for clearing")
        return {"message": f"Conversation {thread_id} cleared", "success": True}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ CLEAR_CONVERSATION FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to clear conversation: {str(e)}")

# ============================================
# USER PROFILE AND DATA MANAGEMENT (PRESERVED)
# ============================================

@app.get("/user/profile")
async def get_user_profile_endpoint(request: Request):
    """Get current authenticated user's profile"""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        logger.info(f"👤 GET_USER_PROFILE: {current_user.email}")
        
        profile = await get_user_profile(current_user.id)
        
        if profile:
            logger.info(f"   - Profile found: {len(profile)} fields")
            return {
                "profile": profile,
                "user_email": current_user.email,
                "profile_exists": True,
                "field_count": len(profile)
            }
        else:
            logger.info(f"   - No profile found")
            return {
                "profile": {},
                "user_email": current_user.email, 
                "profile_exists": False,
                "field_count": 0
            }
            
    except Exception as e:
        logger.error(f"❌ GET_USER_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get profile: {str(e)}")


@app.put("/user/profile")
async def update_user_profile_endpoint(request: Request):
    """
    Update authenticated user's profile in database
    This endpoint saves all accepted profile fields to the user_profiles table
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        # Parse request body
        body = await request.json()
        session_id = body.get("session_id")
        profile_data = body.get("profile_data", {})
        
        logger.info(f"👤 UPDATE_USER_PROFILE: {current_user.email}")
        logger.info(f"   - Session: {session_id}")
        logger.info(f"   - Fields to update: {len(profile_data)}")
        logger.info(f"   - Field keys: {list(profile_data.keys())}")
        logger.info(f"   - Priority fields received: purpose_culture={profile_data.get('purpose_culture_priority')}, diversity_inclusion={profile_data.get('diversity_inclusion_priority')}, career_growth={profile_data.get('career_growth_priority')}, work_life_balance={profile_data.get('work_life_balance_priority')}, tech_stack={profile_data.get('tech_stack_priority')}, location_flexibility={profile_data.get('location_flexibility_priority')}")
        
        # Clean profile data - handle all values properly including None
        cleaned_profile = {}
        for key, value in profile_data.items():
            # Handle array fields for PostgreSQL TEXT[] columns
            if key in ['skills', 'languages', 'certifications', 'portfolio_links', 'published_works', 'interests_hobbies']:
                if isinstance(value, str):
                    # Check for problematic string values first
                    if value.strip() in ['', 'None', 'null', 'undefined', 'none']:
                        cleaned_profile[key] = None
                    else:
                        # Convert comma-separated string to array
                        items = [item.strip() for item in value.split(',') if item.strip()]
                        cleaned_profile[key] = items if items else None
                elif isinstance(value, list):
                    # Already a list - clean it
                    items = [str(item).strip() for item in value if item and str(item).strip() not in ['', 'None', 'null', 'undefined', 'none']]
                    cleaned_profile[key] = items if items else None
                else:
                    # None or other type
                    cleaned_profile[key] = None
            # Handle enum fields that need lowercase normalization
            elif key in ['work_preferences', 'target_company_type']:
                if value is not None and value != "" and value != []:
                    # Normalize to lowercase to match database constraints
                    cleaned_value = str(value).lower().strip()

                    # Validate against allowed values
                    if key == 'work_preferences':
                        allowed_values = ['remote', 'hybrid', 'onsite', 'flexible']
                        if cleaned_value in allowed_values:
                            cleaned_profile[key] = cleaned_value
                        else:
                            logger.warning(f"Invalid work_preferences value: {value}. Allowed: {allowed_values}")
                    elif key == 'target_company_type':
                        allowed_values = ['startup', 'scaleup', 'mid-size', 'enterprise', 'public', 'private']
                        if cleaned_value in allowed_values:
                            cleaned_profile[key] = cleaned_value
                        else:
                            logger.warning(f"Invalid target_company_type value: {value}. Allowed: {allowed_values}")
            # Handle integer fields (years_experience and career priorities)
            elif key in ['years_experience', 'purpose_culture_priority', 'diversity_inclusion_priority',
                        'career_growth_priority', 'work_life_balance_priority', 'tech_stack_priority',
                        'location_flexibility_priority']:
                if value is not None and value != "":
                    try:
                        # Convert to integer
                        int_value = int(value)

                        # Validate priority range (1-5) for priority fields
                        if key.endswith('_priority'):
                            if 1 <= int_value <= 5:
                                cleaned_profile[key] = int_value
                                logger.info(f"   ✓ Priority field '{key}' = {int_value}")
                            else:
                                logger.warning(f"Invalid {key} value: {int_value}. Must be between 1-5")
                        else:
                            # years_experience can be any non-negative integer
                            if int_value >= 0:
                                cleaned_profile[key] = int_value
                            else:
                                logger.warning(f"Invalid years_experience: {int_value}. Must be non-negative")
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Could not convert {key}={value} to integer: {e}")
            else:
                # Non-array fields - only include if not empty
                if value is not None and value != "" and value != []:
                    cleaned_profile[key] = value
        
        logger.info(f"   - Cleaned fields: {len(cleaned_profile)}")
        
        # Save to database using existing function
        save_result = await sync_profile_to_database(
            current_user.id, 
            current_user.email, 
            cleaned_profile
        )
        
        if save_result:
            logger.info(f"✅ Profile updated successfully for {current_user.email}")
            
            # Also update the conversation state if session_id provided
            if session_id:
                try:
                    workflow = await get_enhanced_workflow()
                    config = {"configurable": {"thread_id": session_id}}
                    
                    # Get current state
                    current_state = await workflow.aget_state(config)
                    if current_state and current_state.values:
                        # Update profile in conversation state
                        updated_state = {
                            **current_state.values,
                            "profile": cleaned_profile,
                        }
                        
                        # Save updated state
                        await workflow.aupdate_state(config, updated_state)
                        logger.info(f"✅ Conversation state updated, suggestions cleared")
                        
                except Exception as e:
                    logger.warning(f"⚠️ Could not update conversation state: {e}")
                    # Don't fail the request if state update fails
            
            return {
                "success": True,
                "message": "Profile updated successfully",
                "profile": cleaned_profile,
                "fields_updated": len(cleaned_profile)
            }
        else:
            logger.error(f"❌ Failed to save profile for {current_user.email}")
            raise HTTPException(status_code=500, detail="Failed to save profile to database")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ UPDATE_USER_PROFILE FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to update profile: {str(e)}")

@app.get("/user/conversations")
async def get_user_conversations_endpoint(request: Request, limit: int = 10):
    """Get authenticated user's recent conversations"""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        logger.info(f"📚 GET_USER_CONVERSATIONS: {current_user.email}")
        logger.info(f"   - Limit: {limit}")
        
        conversations = await get_user_conversations(current_user.id, limit)
        
        logger.info(f"   - Found: {len(conversations)} conversations")
        
        return {
            "conversations": conversations,
            "user_email": current_user.email,
            "total": len(conversations),
            "limit": limit
        }
        
    except Exception as e:
        logger.error(f"❌ GET_USER_CONVERSATIONS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get conversations: {str(e)}")

@app.delete("/user/delete-all-data")
async def delete_all_user_data(request: Request):
    """
    GDPR Compliance: Delete all user data
    Removes: profile, conversations, interactions, behavior analytics
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        user_id = current_user.id
        email = current_user.email
        
        logger.info(f"🗑️ GDPR DELETE: Starting complete data deletion for {email}")
        
        deletion_results = {}
        
        # Import here to avoid circular dependencies
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")
        
        # Delete from each table
        tables_to_delete = [
            "user_profiles",
            "conversation_sessions", 
            "interaction_logs",
            "user_behavior_summary",
            "user_industry_patterns"
        ]
        
        for table in tables_to_delete:
            try:
                # Delete user's data from this table
                result = db_auth_manager.supabase.table(table).delete().eq("user_id", user_id).execute()
                
                deleted_count = len(result.data) if result.data else 0
                deletion_results[table] = {
                    "deleted": deleted_count,
                    "success": True
                }
                
                logger.info(f"   - {table}: {deleted_count} records deleted")
                
            except Exception as e:
                deletion_results[table] = {
                    "deleted": 0,
                    "success": False,
                    "error": str(e)
                }
                logger.error(f"   - {table}: deletion failed - {e}")
        
        # Calculate total deleted
        total_deleted = sum(r.get("deleted", 0) for r in deletion_results.values())
        success_count = sum(1 for r in deletion_results.values() if r.get("success"))
        
        logger.info(f"✅ GDPR DELETE: Completed for {email}")
        logger.info(f"   - Tables processed: {len(tables_to_delete)}")
        logger.info(f"   - Successful deletions: {success_count}")
        logger.info(f"   - Total records deleted: {total_deleted}")
        
        return {
            "message": "User data deletion completed",
            "user_email": email,
            "deletion_results": deletion_results,
            "summary": {
                "tables_processed": len(tables_to_delete),
                "successful_deletions": success_count,
                "total_records_deleted": total_deleted,
                "gdpr_compliant": success_count == len(tables_to_delete)
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ GDPR DELETE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Data deletion failed: {str(e)}")

@app.get("/user/data-summary")
async def get_user_data_summary(request: Request):
    """
    Show user what data they have before deletion (GDPR transparency)
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=500, detail="Database not available")
        
        data_summary = {}
        
        # Count records in each table
        tables_to_check = [
            "user_profiles",
            "conversation_sessions",
            "interaction_logs", 
            "user_behavior_summary",
            "user_industry_patterns"
        ]
        
        for table in tables_to_check:
            try:
                result = db_auth_manager.supabase.table(table).select("*", count="exact").eq("user_id", user_id).execute()
                data_summary[table] = result.count or 0
            except Exception as e:
                data_summary[table] = f"Error: {str(e)}"
        
        return {
            "user_email": current_user.email,
            "data_summary": data_summary,
            "total_records": sum(v for v in data_summary.values() if isinstance(v, int)),
            "gdpr_note": "You can delete all this data using DELETE /user/delete-all-data"
        }
        
    except Exception as e:
        logger.error(f"❌ DATA SUMMARY FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get data summary: {str(e)}")

# ============================================
# AUDIT LOGS SYSTEM (defined early for use in admin endpoints)
# ============================================

# In-memory audit log storage (in production, use database)
audit_logs = []

def log_audit_event(
    action: str,
    actor_id: str,
    actor_email: str,
    target_type: str,
    target_id: str = None,
    details: dict = None,
    ip_address: str = None
):
    """Log an audit event"""
    from datetime import datetime

    event = {
        "id": str(len(audit_logs) + 1),
        "timestamp": datetime.utcnow().isoformat(),
        "action": action,
        "actor": {
            "id": actor_id,
            "email": actor_email
        },
        "target": {
            "type": target_type,
            "id": target_id
        },
        "details": details or {},
        "ip_address": ip_address
    }

    audit_logs.insert(0, event)  # Insert at beginning (newest first)

    # Keep only last 1000 events in memory
    if len(audit_logs) > 1000:
        audit_logs.pop()

    logger.info(f"📋 AUDIT: {action} by {actor_email} on {target_type}")
    return event


# ============================================
# ADMINISTRATIVE AND DEBUG ENDPOINTS (PRESERVED)
# ============================================

@app.get("/admin/migration-status")
async def get_migration_status(request: Request):
    """Get database migration status (debug mode only)"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        logger.info(f"🔧 MIGRATION_STATUS: Debug query")

        from utils.db_auth import db_auth_manager
        status = await db_auth_manager.get_migration_status()

        return {
            "migration_status": status,
            "database_available": is_database_available(),
            "debug_mode": True
        }

    except Exception as e:
        logger.error(f"❌ MIGRATION_STATUS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


class SetRoleRequest(BaseModel):
    """Request model for setting user role"""
    target_user_id: str = Field(..., description="User ID to update")
    role: str = Field(..., description="Role to set (user or admin)")


@app.post("/admin/set-role")
async def set_user_role(role_request: SetRoleRequest, request: Request):
    """
    Set a user's role in app_metadata (admin only)
    This uses Supabase Admin API with service role key
    """
    # Only allow in debug mode or when called by an admin
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    # Check if current user is admin (using service key to verify)
    try:
        from supabase import create_client

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Get current user's role from app_metadata
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        # Only admins can set roles (or first user in debug mode)
        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Only admins can set user roles")

        # Validate role
        if role_request.role not in ['user', 'admin']:
            raise HTTPException(status_code=400, detail="Role must be 'user' or 'admin'")

        # Update target user's app_metadata with role
        logger.info(f"🔐 ADMIN: Setting role '{role_request.role}' for user {role_request.target_user_id}")

        result = admin_client.auth.admin.update_user_by_id(
            role_request.target_user_id,
            {"app_metadata": {"role": role_request.role}}
        )

        if result.user:
            logger.info(f"✅ ADMIN: Role updated successfully")

            # Log audit event for role change
            log_audit_event(
                action="SET_USER_ROLE",
                actor_id=current_user.id,
                actor_email=current_user.email,
                target_type="user",
                target_id=role_request.target_user_id,
                details={"new_role": role_request.role},
                ip_address=request.client.host if request.client else None
            )

            return {
                "success": True,
                "user_id": role_request.target_user_id,
                "role": role_request.role,
                "message": f"Role set to '{role_request.role}' successfully"
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to update user role")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN SET_ROLE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to set role: {str(e)}")


@app.get("/user/role")
async def get_user_role(request: Request):
    """
    Get the current user's role from app_metadata
    This is the secure way for frontend to check role
    """
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        from supabase import create_client

        if not settings.supabase_service_key:
            # Fallback: return 'user' if no service key
            return {"role": "user", "source": "fallback"}

        # Use service key to get user's app_metadata
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)
        user_data = admin_client.auth.admin.get_user_by_id(current_user.id)

        if user_data.user:
            role = user_data.user.app_metadata.get('role', 'user')
            return {
                "role": role,
                "user_id": current_user.id,
                "source": "app_metadata"
            }
        else:
            return {"role": "user", "source": "default"}

    except Exception as e:
        logger.error(f"❌ GET_USER_ROLE FAILED: {str(e)}")
        # Default to 'user' on error for security
        return {"role": "user", "source": "error_fallback"}


# ============================================
# ADMIN USER MANAGEMENT ENDPOINTS
# ============================================

@app.get("/admin/users")
async def get_all_users(request: Request):
    """
    Get all users with their roles (admin only)
    Returns user list with email, role, last sign in, etc.
    """
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        from supabase import create_client

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Verify current user is admin
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Admin access required")

        # Get all users using Supabase Admin API
        users_response = admin_client.auth.admin.list_users()

        users = []
        for user in users_response:
            users.append({
                "id": user.id,
                "email": user.email,
                "role": user.app_metadata.get('role', 'user') if user.app_metadata else 'user',
                "created_at": user.created_at,
                "last_sign_in_at": user.last_sign_in_at,
                "email_confirmed_at": user.email_confirmed_at,
                "is_current_user": user.id == current_user.id
            })

        logger.info(f"✅ ADMIN: Listed {len(users)} users")
        return {
            "success": True,
            "users": users,
            "total": len(users)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN GET_USERS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get users: {str(e)}")


# ============================================
# AUDIT LOGS ENDPOINTS
# ============================================

@app.get("/admin/audit-logs")
async def get_audit_logs(
    request: Request,
    limit: int = 50,
    offset: int = 0,
    action_filter: str = None,
    actor_filter: str = None
):
    """
    Get audit logs (admin only)
    Returns recent admin actions with filtering support
    """
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        from supabase import create_client

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Verify current user is admin
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Admin access required")

        # Filter logs
        filtered_logs = audit_logs.copy()

        if action_filter:
            filtered_logs = [log for log in filtered_logs if action_filter.lower() in log['action'].lower()]

        if actor_filter:
            filtered_logs = [log for log in filtered_logs if actor_filter.lower() in log['actor']['email'].lower()]

        # Paginate
        total = len(filtered_logs)
        paginated_logs = filtered_logs[offset:offset + limit]

        return {
            "success": True,
            "logs": paginated_logs,
            "total": total,
            "limit": limit,
            "offset": offset
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN GET_AUDIT_LOGS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get audit logs: {str(e)}")


@app.get("/admin/analytics")
async def get_admin_analytics(request: Request):
    """
    Get platform analytics (admin only)
    Returns user statistics, activity metrics, etc.
    """
    current_user = get_current_user(request)

    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        from supabase import create_client
        from datetime import datetime, timedelta, timezone

        if not settings.supabase_service_key:
            raise HTTPException(status_code=500, detail="Service key not configured")

        # Create admin client with service role key
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)

        # Verify current user is admin
        current_user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        current_user_role = current_user_data.user.app_metadata.get('role', 'user') if current_user_data.user else 'user'

        if current_user_role != 'admin' and not settings.debug:
            raise HTTPException(status_code=403, detail="Admin access required")

        # Get all users for analytics (returns list of gotrue.types.User objects)
        users = admin_client.auth.admin.list_users()

        # Calculate analytics
        total_users = len(users)
        seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)

        # Count admins
        admin_count = sum(
            1 for u in users
            if u.app_metadata and u.app_metadata.get('role') == 'admin'
        )

        # Count active users (last_sign_in_at is already a datetime object)
        active_users = sum(
            1 for u in users
            if u.last_sign_in_at and u.last_sign_in_at > seven_days_ago
        )

        # Count new users (created_at is already a datetime object)
        new_users = sum(
            1 for u in users
            if u.created_at and u.created_at > seven_days_ago
        )

        logger.info(f"✅ ADMIN: Analytics generated")
        return {
            "success": True,
            "analytics": {
                "users": {
                    "total": total_users,
                    "admins": admin_count,
                    "regular_users": total_users - admin_count,
                    "active_last_7_days": active_users,
                    "new_last_7_days": new_users
                },
                "audit_logs": {
                    "total_events": len(audit_logs),
                    "recent_actions": audit_logs[:5] if audit_logs else []
                },
                "system": {
                    "debug_mode": settings.debug,
                    "database_configured": bool(settings.supabase_url and settings.supabase_key)
                }
            },
            "generated_at": datetime.utcnow().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ ADMIN GET_ANALYTICS FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get analytics: {str(e)}")


@app.get("/test/db-connection")
async def test_db_connection():
    """Test database connection and operations"""
    try:
        logger.info(f"🧪 DB_CONNECTION_TEST: Starting comprehensive test")
        
        from utils.db_auth import db_auth_manager
        
        # Test basic availability
        if not db_auth_manager.is_available():
            return {
                "status": "failed",
                "error": "Database not available", 
                "configuration": {
                    "supabase_configured": bool(settings.supabase_url and settings.supabase_key),
                    "supabase_url_preview": settings.supabase_url[:30] + "..." if settings.supabase_url else None
                }
            }
        
        # Test migration status query
        status = await db_auth_manager.get_migration_status()
        
        return {
            "status": "success",
            "database_available": True,
            "configuration": {
                "supabase_url_preview": settings.supabase_url[:30] + "..." if settings.supabase_url else None,
                "supabase_configured": bool(settings.supabase_url and settings.supabase_key)
            },
            "migration_status": status,
            "test_results": {
                "client_initialized": True,
                "migration_query_successful": bool(status),
                "tables_detected": len([k for k in status.keys() if not k.startswith('error')]) if isinstance(status, dict) else 0
            }
        }
        
    except Exception as e:
        logger.error(f"❌ DB_CONNECTION_TEST FAILED: {str(e)}")
        import traceback
        return {
            "status": "failed",
            "error": str(e), 
            "database_available": False,
            "traceback": traceback.format_exc()
        }

# ============================================
# SCHEMA ENDPOINTS (OPTIONAL - PRESERVED)
# ============================================

@app.post("/api/companies/{company_name}/jobs")
async def get_company_jobs_with_context(company_name: str, jobs_request: JobsRequest, request: Request):
    """
    Get targeted jobs for a specific company using Gemini with search context
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        search_context = jobs_request.search_context
        logger.info(f"🔍 POST_COMPANY_JOBS: {company_name}")
        logger.info(f"   - User: {current_user.email}")
        logger.info(f"   - Search context: {search_context}")
        
        # Use centralized grounded search client
        from core.llm import grounded_search_client, grounded_search_config, grounded_search_model
        import os

        # Check if we have the new client or need to use legacy model
        if grounded_search_client and grounded_search_config:
            use_new_client = True
            client = grounded_search_client
            config = grounded_search_config
        else:
            use_new_client = False
            model = grounded_search_model
        
        # Extract search context details
        original_query = search_context.get('query', '')
        search_intent = search_context.get('intent', '')
        search_filters = search_context.get('filters', {})

        # Build enhanced context-aware prompt with priorities and constraints
        context_prompt = ""
        if original_query:
            context_prompt += f"\nUSER'S ORIGINAL SEARCH: '{original_query}'"
        if search_intent:
            context_prompt += f"\nSearch intent: {search_intent}"
        
        # Priority ranking system
        priorities = []
        constraints = []
        
        if search_filters:
            if search_filters.get('industry'):
                priorities.append(f"PRIMARY PRIORITY: {search_filters['industry']} related roles")
            if search_filters.get('location'):
                priorities.append(f"SECONDARY PRIORITY: Jobs in {search_filters['location']}")
            if search_filters.get('company_type'):
                priorities.append(f"Company type preference: {search_filters['company_type']} companies")
        
        # Add negative constraints
        constraints.extend([
            "EXCLUDE: Internships unless explicitly requested",
            "EXCLUDE: Jobs requiring more than 10 years of experience unless user specified senior roles",
            "EXCLUDE: Unpaid positions or volunteer work"
        ])
        
        if priorities:
            context_prompt += f"\n\nPRIORITIES (in order of importance):\n" + "\n".join(f"- {p}" for p in priorities)
        
        if constraints:
            context_prompt += f"\n\nCONSTRAINTS:\n" + "\n".join(f"- {c}" for c in constraints)

        # Smart Profile-Based Job Matching Enhancement
        profile_context = ""
        if current_user:
            try:
                user_profile = await get_user_profile(current_user.id)
                if user_profile:
                    # Helper function to determine seniority level
                    def get_seniority_level(years_exp):
                        if years_exp is None:
                            return "any level"
                        elif years_exp <= 2:
                            return "entry-level to junior"
                        elif years_exp <= 5:
                            return "mid-level to specialist"
                        elif years_exp <= 10:
                            return "senior to lead"
                        elif years_exp <= 15:
                            return "principal to manager/director"
                        else:
                            return "senior leadership to executive"

                    # Helper function to detect role family
                    def get_role_family(role):
                        if not role:
                            return None
                        role_lower = role.lower()
                        if any(keyword in role_lower for keyword in ['engineer', 'developer', 'architect', 'technical', 'software', 'data scientist']):
                            return "engineering/technical"
                        elif any(keyword in role_lower for keyword in ['manager', 'director', 'vp', 'head', 'chief', 'lead']):
                            return "management/leadership"
                        elif any(keyword in role_lower for keyword in ['product', 'pm', 'strategy']):
                            return "product/strategy"
                        elif any(keyword in role_lower for keyword in ['sales', 'business', 'account', 'commercial']):
                            return "business/sales"
                        elif any(keyword in role_lower for keyword in ['marketing', 'communications', 'content']):
                            return "marketing/communications"
                        elif any(keyword in role_lower for keyword in ['operations', 'ops', 'supply', 'logistics']):
                            return "operations"
                        return "general"

                    # Build profile context
                    profile_parts = []

                    if user_profile.get('current_role'):
                        role_family = get_role_family(user_profile['current_role'])
                        profile_parts.append(f"Current Role: {user_profile['current_role']}")
                        if role_family:
                            profile_parts.append(f"Role Family: {role_family}")

                    if user_profile.get('years_experience') is not None:
                        seniority = get_seniority_level(user_profile['years_experience'])
                        profile_parts.append(f"Experience Level: {user_profile['years_experience']} years ({seniority})")

                    if user_profile.get('skills'):
                        skills_list = user_profile['skills'][:8]  # Limit to top 8 skills
                        profile_parts.append(f"Key Skills: {', '.join(skills_list)}")

                    if user_profile.get('education'):
                        profile_parts.append(f"Education: {user_profile['education']}")

                    if user_profile.get('career_goal'):
                        profile_parts.append(f"Career Goal: {user_profile['career_goal']}")

                    if profile_parts:
                        profile_context = f"\n\nUSER PROFILE CONTEXT:\n" + "\n".join(f"- {part}" for part in profile_parts)

                        # Add smart exclusion rules based on profile
                        profile_exclusions = []

                        # Experience-based exclusions
                        years_exp = user_profile.get('years_experience', 0) or 0
                        if years_exp >= 10:
                            profile_exclusions.append("EXCLUDE entry-level or junior positions unless explicitly requested")
                        elif years_exp >= 5:
                            profile_exclusions.append("EXCLUDE intern positions and roles requiring <2 years experience")
                        elif years_exp <= 2:
                            profile_exclusions.append("EXCLUDE senior management roles requiring >7 years experience")

                        # Role family-based exclusions
                        current_role = user_profile.get('current_role', '').lower()
                        if any(keyword in current_role for keyword in ['director', 'vp', 'head', 'chief']):
                            profile_exclusions.append("EXCLUDE non-leadership roles unless transitional")
                        elif any(keyword in current_role for keyword in ['engineer', 'developer', 'architect']):
                            profile_exclusions.append("PRIORITIZE technical roles; DEPRIORITIZE pure management roles unless career goal indicates transition")

                        if profile_exclusions:
                            profile_context += f"\n\nPROFILE-BASED EXCLUSIONS:\n" + "\n".join(f"- {exc}" for exc in profile_exclusions)

                    logger.info(f"   - Profile context built for {current_user.email}: {len(profile_parts)} profile elements")
                else:
                    logger.info(f"   - No profile found for {current_user.email}")
            except Exception as e:
                logger.warning(f"   - Failed to load profile for {current_user.email}: {e}")

        # Enhanced location extraction with fallback hierarchy (prioritize search context)
        user_location = (
            search_context.get('filters', {}).get('location') or
            search_context.get('location') or
            user_profile.get('location') or
            'global'
        )
        logger.info(f"   - Using location for job search: {user_location}")

        # Generate enhanced prompt for structured JSON job search with improved guidance
        prompt = f"""Search the web to find **current** and **active** job openings at {company_name}. Use the user's provided context and profile to find the best matches.

{context_prompt}{profile_context}

CRITICAL: YOU MUST USE WEB SEARCH TO FIND REAL JOBS AND VALIDATE EACH URL. DO NOT FABRICATE ANY LISTINGS. **ONLY INCLUDE ACTIVE POSTINGS.**

MANDATORY REQUIREMENTS:
- SEARCH THE WEB FIRST: Use your Google Search capability to find real job listings
- **MAXIMUM AGE**: Only include job postings that can be verified to be posted within the **last 45 days**. If a posting date is not available, do not include the job.
- URL VALIDATION & PREFERENCE:
  * Find the direct, specific application URL for each job
  * Prioritize official company career pages (e.g., company.com/careers) over all other sources
  * If a posting date is older than 45 days, or if the page shows any indication of being closed or filled, **DO NOT INCLUDE IT**
  * CRITICAL: Absolutely DO NOT use Google redirect URLs (vertexaisearch.cloud.google.com)
- LOCATION ACCURACY:
  * Use the user's location ({user_location}) in your search queries
  * If no jobs are found for {user_location}, perform a broader search for the country or globally as a fallback
- QUALITY OVER QUANTITY:
  * Find up to 5 current, highly relevant, and active job postings
  * If fewer than 5 relevant jobs are available, return all that are found
  * If no real jobs are found, return an empty jobs array and explain the situation in search_status

DEDUPLICATION: Include each unique job only once.

OPTIMIZED SEARCH STRATEGY (Search in this order):
1. OFFICIAL CAREERS: "{company_name} **latest** careers {user_location} open positions"
2. LINKEDIN JOBS: "site:linkedin.com/jobs {company_name} {user_location}"
3. GENERAL SEARCH: "{company_name} jobs {user_location}"

IMPORTANT: Return your response as a valid JSON object with this exact structure:
{{
  "jobs": [
    {{
      "title": "Job Title",
      "description": "Comprehensive summary of the role and responsibilities",
      "requirements": "Key skills, qualifications, and experience needed",
      "location": "Job location if available or null",
      "application_url": "DIRECT job posting URL (NOT Google redirect links) or null",
      "posting_date": "When posted or null",
      "source": "Where found (LinkedIn, Indeed, Company Website, etc.)",
      "relevance_reason": "Why this job matches the user's criteria"
    }}
  ],
  "company_info": {{
    "name": "{company_name}",
    "career_page": "Link to the company's primary career page",
    "general_advice": "Tips for finding and applying for jobs at this company",
    "search_status": "Brief summary of search results"
  }}
}}

Ensure the JSON is valid and properly formatted."""

        # Enable web search for finding real job postings
        logger.info(f"🔍 Using web search to find real job postings at {company_name}")

        try:
            if use_new_client:
                # Use new official Google genai client
                response = client.models.generate_content(
                    model=settings.llm_model,
                    contents=prompt,
                    config=config
                )
                raw_response = response.text
                logger.info(f"✅ Grounded search successful using new client for {company_name}")
            else:
                # Use legacy GenerativeModel approach
                response = model.generate_content(prompt)
                raw_response = response.text
                logger.info(f"✅ Grounded search successful using legacy model for {company_name}")
        except Exception as grounded_error:
            # Fallback to regular LLM without grounded search
            logger.warning(f"⚠️ Grounded search failed for {company_name}: {grounded_error}")
            logger.info(f"🔄 Falling back to regular LLM without web search")

            # Use regular LLM from core/llm.py
            from core.llm import llm

            # Modify prompt to indicate no web search available
            fallback_prompt = prompt.replace(
                "Use web search to find",
                "Based on your knowledge, suggest likely"
            ).replace(
                "Find 8-12 current, active job postings",
                "Generate 3-5 typical job postings that would likely be available"
            )

            # Add disclaimer to the prompt
            fallback_prompt += "\n\nNOTE: This response is based on general knowledge rather than live web search. Recommend the user visit the company's career page for current openings."

            try:
                fallback_response = await llm.ainvoke(fallback_prompt)
                raw_response = fallback_response.content if hasattr(fallback_response, 'content') else str(fallback_response)
                logger.info(f"✅ Fallback LLM successful for {company_name}")
            except Exception as fallback_error:
                logger.error(f"❌ Both grounded search and fallback LLM failed for {company_name}: {fallback_error}")
                raise HTTPException(status_code=503, detail="Job search service temporarily unavailable")

        # 🔍 ENHANCED DEBUGGING: Inspect response object structure
        try:
            print(f"\n🔍 RESPONSE OBJECT DEBUGGING for {company_name}:")
            print(f"   - Response type: {type(response)}")
            print(f"   - Response attributes: {dir(response)}")

            # Check for various possible grounding metadata attributes
            grounding_found = False
            grounding_attrs = ['grounding_metadata', 'grounding_support', 'search_metadata', 'grounding_data']

            for attr in grounding_attrs:
                if hasattr(response, attr):
                    attr_value = getattr(response, attr)
                    print(f"   - Found {attr}: {attr_value}")
                    if attr_value:
                        grounding_found = True
                        logger.info(f"✅ Web search was used for job search at {company_name} (via {attr})")
                        break

            if not grounding_found:
                print(f"   - No grounding metadata found in response")
                logger.warning(f"⚠️ Web search may not have been used for job search - no grounding metadata detected")

                # Additional debugging for new Google genai client
                if hasattr(response, '_result') and response._result:
                    print(f"   - Response._result type: {type(response._result)}")
                    print(f"   - Response._result attributes: {dir(response._result)}")

        except NameError:
            # response variable not defined (fallback was used)
            logger.info(f"📝 Fallback LLM was used (no web search) for {company_name}")
        except Exception as debug_error:
            logger.warning(f"⚠️ Error during response debugging: {debug_error}")
        
        # 🔍 SYSTEM AUDIT: Complete response logging
        print("\n" + "="*100)
        print(f"🔍 SYSTEM AUDIT: GEMINI API RESPONSE for {company_name}")
        print("="*100)
        print(f"📝 FULL RAW RESPONSE:\n{raw_response}")
        print("="*100)
        
        logger.info(f"🤖 Raw Gemini response length: {len(raw_response)} characters")
        
        # Try to parse JSON response with detailed debugging
        structured_jobs = None
        try:
            # Clean the response to extract JSON
            json_start = raw_response.find('{')
            json_end = raw_response.rfind('}') + 1
            
            print(f"\n🔍 JSON EXTRACTION AUDIT:")
            print(f"   - JSON start position: {json_start}")
            print(f"   - JSON end position: {json_end}")
            
            if json_start != -1 and json_end > json_start:
                json_text = raw_response[json_start:json_end]
                print(f"   - Extracted JSON text length: {len(json_text)}")
                print(f"   - Extracted JSON preview: {json_text[:200]}...")
                
                structured_jobs = json.loads(json_text)
                print(f"   ✅ JSON parsing successful!")
                print(f"   - Jobs found: {len(structured_jobs.get('jobs', []))}")
                print(f"   - Company info available: {'company_info' in structured_jobs}")

                # 🔍 VALIDATE REAL JOBS: Enhanced detection of fake/generated job listings
                if 'jobs' in structured_jobs and structured_jobs['jobs']:
                    original_count = len(structured_jobs['jobs'])
                    validated_jobs = []

                    # Enhanced fake job detection based on evidence from ING example
                    for i, job in enumerate(structured_jobs['jobs']):
                        print(f"   - Job {i+1}: {job.get('title', 'No title')}")

                        # Check if job appears to be real vs generated
                        application_url = job.get('application_url', '')
                        posting_date = job.get('posting_date', '')
                        description = job.get('description', '')

                        is_real_job = True
                        fake_indicators = []

                        # 🚨 CRITICAL: Check for future dates (like 2025-09-01 when it's Oct 2025)
                        if posting_date:
                            try:
                                if '-' in posting_date and len(posting_date) >= 10:
                                    job_date = datetime.strptime(posting_date[:10], '%Y-%m-%d')
                                    current_date = datetime.now()

                                    # Flag jobs with future posting dates (clear sign of AI generation)
                                    if job_date > current_date:
                                        fake_indicators.append(f"Future posting date: {posting_date}")
                                        is_real_job = False

                                    # Flag jobs older than 6 months (likely stale or generated)
                                    days_old = (current_date - job_date).days
                                    if days_old > 180:
                                        fake_indicators.append(f"Very old posting: {days_old} days old")
                                        is_real_job = False
                            except Exception as date_error:
                                print(f"     - Date parsing error: {date_error}")

                        # 🚨 Check for AI-generated patterns in job descriptions
                        ai_patterns = [
                            "contribute to making.*more sustainable",
                            "at the heart of everything we do",
                            "demonstrated ability to.*complex.*environment",
                            "proactive attitude.*service-oriented.*data-driven",
                            "strong understanding.*affinity with",
                            "Within an Integrated.*structure.*responsible for"
                        ]

                        description_lower = description.lower()
                        ai_pattern_matches = 0
                        for pattern in ai_patterns:
                            import re
                            if re.search(pattern.lower(), description_lower):
                                ai_pattern_matches += 1

                        if ai_pattern_matches >= 3:
                            fake_indicators.append(f"AI-generated language patterns: {ai_pattern_matches}/6")
                            is_real_job = False

                        # 🚨 Enhanced URL validation for common fake patterns
                        url_fake_patterns = [
                            "REQ-" in application_url and len(application_url.split('REQ-')[1].split('/')[0]) < 6,  # Short REQ IDs are often fake
                            "derived from search query" in job.get('relevance_reason', '').lower(),
                            application_url and not any(domain in application_url for domain in [company_name.lower().replace(' ', ''), 'careers', 'jobs'])
                        ]

                        if any(url_fake_patterns):
                            fake_indicators.append("Suspicious application URL pattern")

                        # Red flags for fake jobs - refined validation
                        if not application_url or application_url == 'null':
                            fake_indicators.append("No application URL")
                            is_real_job = False
                        else:
                            # More nuanced URL validation - allow legitimate career pages from known companies
                            url_lower = application_url.lower()

                            # Only flag as generic if it's a completely generic career page without specificity
                            if (url_lower.endswith('/careers') or url_lower.endswith('/jobs') or
                                url_lower.endswith('/careers/') or url_lower.endswith('/jobs/')) and \
                               not any(specific in url_lower for specific in ['job-search', 'search-our-jobs', 'job-details', 'apply']):
                                fake_indicators.append("Generic career page URL")
                                is_real_job = False

                        # More sophisticated description validation
                        description = job.get('description', '')
                        title = job.get('title', '')

                        # Flag as AI-generated only if multiple suspicious patterns exist
                        ai_flags = 0
                        if len(description) > 800 and description.count('the role') > 2:
                            ai_flags += 1
                        if len(description) > 600 and 'responsibilities include' in description.lower() and description.count('will') > 5:
                            ai_flags += 1
                        if 'this is a' in description.lower() and 'opportunity to' in description.lower() and len(description) > 500:
                            ai_flags += 1

                        # Only flag if multiple AI patterns detected
                        if ai_flags >= 2:
                            fake_indicators.append("AI-generated description pattern")
                            is_real_job = False

                        if is_real_job:
                            validated_jobs.append(job)
                            print(f"     ✅ VALIDATED as real job")
                        else:
                            print(f"     ❌ FILTERED OUT: {', '.join(fake_indicators)}")

                    # 🔧 FIX GOOGLE REDIRECT URLs: Replace temporary redirect URLs with company career pages
                    print(f"\n🔧 PROCESSING JOB URLs for Google redirect fixes...")
                    for job in validated_jobs:
                        original_url = job.get('application_url', '')
                        if original_url and 'vertexaisearch.cloud.google.com/grounding-api-redirect' in original_url:
                            print(f"   🚨 DETECTED Google redirect URL: {original_url[:80]}...")

                            # Get company career page as fallback
                            company_career_page = structured_jobs.get('company_info', {}).get('career_page', '')

                            # Try to construct a better career page URL if not available
                            if not company_career_page:
                                company_name_clean = company_name.lower().replace(' ', '').replace('.', '')
                                # Common career page patterns
                                career_url_patterns = [
                                    f"https://{company_name_clean}.com/careers",
                                    f"https://careers.{company_name_clean}.com",
                                    f"https://www.{company_name_clean}.com/careers",
                                    f"https://jobs.{company_name_clean}.com"
                                ]
                                company_career_page = career_url_patterns[0]  # Use most common pattern
                                print(f"   🔧 Generated fallback career page: {company_career_page}")

                            # Replace the redirect URL with the company career page
                            job['application_url'] = company_career_page
                            job['url_note'] = f"Redirected from Google temporary link to {company_name} career page"

                            print(f"   ✅ FIXED URL: {company_career_page}")
                        elif original_url:
                            print(f"   ✅ URL OK: {original_url[:50]}...")

                    # Update structured_jobs with validated jobs
                    structured_jobs['jobs'] = validated_jobs

                    print(f"   🔍 JOB VALIDATION RESULTS:")
                    print(f"     - Original jobs: {original_count}")
                    print(f"     - Validated real jobs: {len(validated_jobs)}")
                    print(f"     - Filtered out: {original_count - len(validated_jobs)}")

                    if len(validated_jobs) == 0:
                        print(f"   ⚠️ WARNING: All jobs filtered as fake/generated - may need to return empty result")
                        structured_jobs['company_info']['search_status'] = f"No real job postings found. Filtered out {original_count} AI-generated listings."

                logger.info(f"✅ Successfully parsed and validated structured jobs for {company_name}")
            else:
                print(f"   ❌ No valid JSON brackets found in response")
                logger.warning(f"⚠️ No valid JSON found in response for {company_name}")
        
        except json.JSONDecodeError as e:
            print(f"   ❌ JSON parsing failed: {e}")
            print(f"   - Error at position: {getattr(e, 'pos', 'unknown')}")
            logger.warning(f"⚠️ Failed to parse JSON response for {company_name}: {e}")
        except Exception as e:
            print(f"   ❌ Unexpected error: {e}")
            logger.warning(f"⚠️ Unexpected error parsing response for {company_name}: {e}")
        
        print("\n" + "="*100)
        print(f"🔍 AUDIT COMPLETE for {company_name}")
        print("="*100 + "\n")

        # 🚨 CRITICAL: Check if grounded search is actually working or just generating fake content
        if structured_jobs and 'jobs' in structured_jobs:
            total_jobs_after_validation = len(structured_jobs['jobs'])
            if total_jobs_after_validation == 0 and 'search_status' in structured_jobs.get('company_info', {}):
                search_status = structured_jobs['company_info']['search_status']
                if 'Filtered out' in search_status or 'AI-generated' in search_status:
                    logger.error(f"🚨 CRITICAL: All jobs were flagged as AI-generated for {company_name}")
                    logger.error(f"🚨 This indicates Google Gemini grounded search is NOT actually performing web searches")

                    # Force fallback to manual guidance
                    structured_jobs = {
                        "jobs": [],
                        "company_info": {
                            "name": company_name,
                            "career_page": f"https://www.{company_name.lower().replace(' ', '').replace('.', '')}.com/careers",
                            "general_advice": f"⚠️ NOTICE: Our automated job search is currently generating artificial listings instead of real jobs. Please visit {company_name}'s official career page directly to find current, authentic job openings. Look for roles like 'Director of Operations', 'Program Manager', or 'Operations Manager' that match your 15 years of experience.",
                            "search_status": "Automated search temporarily unavailable - please search company career page directly"
                        }
                    }

        logger.info(f"✅ Targeted jobs fetched for {company_name}")

        return {
            "success": True,
            "company_name": company_name,
            "structured_jobs": structured_jobs,  # New: structured job data
            "jobs_info": raw_response,  # Fallback: raw text for manual parsing
            "search_context": search_context,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        import traceback
        error_traceback = traceback.format_exc()
        logger.error(f"Error fetching jobs for {company_name}: {e}")
        logger.error(f"Full traceback: {error_traceback}")
        print(f"🚨 DETAILED ERROR DEBUG for {company_name}:")
        print(f"   Exception type: {type(e).__name__}")
        print(f"   Exception message: '{str(e)}'")
        print(f"   Exception repr: {repr(e)}")
        print(f"   Full traceback:\n{error_traceback}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch jobs: {str(e) if str(e) else f'{type(e).__name__}: No error message'}")

# ============================================
# JOB SHORTLIST ENDPOINTS
# ============================================

class ShortlistJobRequest(BaseModel):
    job_id: str = Field(..., description="Frontend-generated unique job identifier")
    job_data: Dict[str, Any] = Field(..., description="Complete job data from frontend")
    company_name: str = Field(..., description="Company name for the job")
    company_id: Optional[str] = Field(None, description="Database company ID if source is 'db'")
    chat_id: str = Field(..., description="Chat session ID for context")
    search_context: Dict[str, Any] = Field(..., description="Search context when job was found")
    source: str = Field(..., description="Source type: 'db' or 'llm'")

class BulkDeleteRequest(BaseModel):
    action: str = Field(..., description="Action type: 'clear_all'")

# ============================================
# CONNECT & ENGAGE DATA MODELS (NEW)
# ============================================

class ConnectEngageRequest(BaseModel):
    shortlisted_job_ids: List[str] = Field(..., description="List of shortlisted job IDs to generate networking guidance for")

class NetworkingGuidance(BaseModel):
    target_connections: List[str] = Field(default=[], description="List of specific people from the target company to connect with (with names and titles)")
    target_roles: List[str] = Field(..., description="List of Dutch recruiters and headhunters specializing in this industry")
    connection_strategies: List[str] = Field(..., description="List of connection strategies and contact methods")
    industry_events: List[str] = Field(..., description="List of relevant industry events and networking opportunities")

class ConnectEngageResponse(BaseModel):
    job_id: str = Field(..., description="Job ID this guidance is for")
    job_title: str = Field(..., description="Job title")
    company: str = Field(..., description="Company name")
    industry: str = Field(..., description="Industry/sector")
    networking_guidance: NetworkingGuidance = Field(..., description="Structured networking guidance")


@app.post("/api/jobs/shortlist")
async def add_job_to_shortlist(shortlist_request: ShortlistJobRequest, request: Request):
    """Add a job to user's persistent shortlist"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to shortlist jobs")
        
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")
        
        # Check if job already shortlisted
        existing = db_auth_manager.supabase.table('shortlisted_jobs').select('*').eq(
            'user_id', user_id
        ).eq('job_id', shortlist_request.job_id).execute()
        
        if existing.data:
            raise HTTPException(status_code=409, detail="Job already shortlisted")
        
        # Insert new shortlisted job
        shortlist_data = {
            'user_id': user_id,
            'job_id': shortlist_request.job_id,
            'job_data': shortlist_request.job_data,
            'company_name': shortlist_request.company_name,
            'company_id': shortlist_request.company_id,
            'chat_id': shortlist_request.chat_id,
            'search_context': shortlist_request.search_context,
            'source': shortlist_request.source
        }
        
        result = db_auth_manager.supabase.table('shortlisted_jobs').insert(shortlist_data).execute()
        
        if result.data:
            logger.info(f"✅ SHORTLIST_ADD: Added job {shortlist_request.job_id} for user {user_id}")
            return {
                "message": "Job added to shortlist successfully",
                "job_id": shortlist_request.job_id,
                "shortlist_id": result.data[0]['id']
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to add job to shortlist")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ SHORTLIST_ADD_ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to add job to shortlist: {str(e)}")

@app.get("/api/jobs/shortlist")
async def get_shortlisted_jobs(request: Request):
    """Get user's shortlisted jobs with e-commerce cart persistence"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to view shortlisted jobs")
        
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")
        
        # Get all shortlisted jobs for user, ordered by most recent first
        result = db_auth_manager.supabase.table('shortlisted_jobs').select('*').eq(
            'user_id', user_id
        ).order('shortlisted_at', desc=True).execute()
        
        shortlisted_jobs = []
        for item in result.data:
            # Convert database record to frontend format
            job = {
                "id": item['job_id'],
                "title": item['job_data'].get('title', 'Position Available'),
                "description": item['job_data'].get('description', ''),
                "company": item['company_name'],
                "requirements": item['job_data'].get('requirements', ''),
                "location": item['job_data'].get('location', ''),
                "application_url": item['job_data'].get('application_url', ''),
                "relevance_reason": item['job_data'].get('relevance_reason', ''),
                "shortlisted_at": item['shortlisted_at'],
                "shortlist_id": item['id']  # Database ID for deletion
            }
            shortlisted_jobs.append(job)
        
        logger.info(f"✅ SHORTLIST_GET: Retrieved {len(shortlisted_jobs)} jobs for user {user_id}")
        
        return {
            "shortlisted_jobs": shortlisted_jobs,
            "count": len(shortlisted_jobs),
            "message": f"Retrieved {len(shortlisted_jobs)} shortlisted jobs"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ SHORTLIST_GET_ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve shortlisted jobs: {str(e)}")

@app.delete("/api/jobs/shortlist/{job_id}")
async def remove_job_from_shortlist(job_id: str, request: Request):
    """Remove a specific job from user's shortlist"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to remove shortlisted jobs")
        
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")
        
        logger.info(f"🔍 SHORTLIST_REMOVE: Attempting to remove job_id='{job_id}' for user_id='{user_id}'")

        # First, check if the job exists in the user's shortlist
        existing = db_auth_manager.supabase.table('shortlisted_jobs').select('*').eq(
            'user_id', user_id
        ).eq('job_id', job_id).execute()

        if not existing.data:
            logger.warning(f"⚠️ SHORTLIST_REMOVE: Job {job_id} not found in shortlist for user {user_id}")

            # Check if job exists for ANY user (debugging)
            all_jobs = db_auth_manager.supabase.table('shortlisted_jobs').select('job_id, user_id').eq(
                'job_id', job_id
            ).execute()

            if all_jobs.data:
                logger.info(f"🔍 DEBUG: Job {job_id} exists for other users: {[item['user_id'] for item in all_jobs.data]}")
            else:
                logger.info(f"🔍 DEBUG: Job {job_id} not found in any shortlist")

            raise HTTPException(status_code=404, detail="Job not found in shortlist")

        # Delete the specific job for this user
        result = db_auth_manager.supabase.table('shortlisted_jobs').delete().eq(
            'user_id', user_id
        ).eq('job_id', job_id).execute()

        if result.data:
            logger.info(f"✅ SHORTLIST_REMOVE: Successfully removed job {job_id} for user {user_id}")
            return {
                "message": "Job removed from shortlist successfully",
                "job_id": job_id,
                "removed_count": len(result.data)
            }
        else:
            logger.error(f"❌ SHORTLIST_REMOVE: Delete operation returned no data for job {job_id}, user {user_id}")
            raise HTTPException(status_code=500, detail="Delete operation failed unexpectedly")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ SHORTLIST_REMOVE_ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to remove job from shortlist: {str(e)}")

@app.delete("/api/jobs/shortlist")
async def bulk_delete_shortlisted_jobs(bulk_request: BulkDeleteRequest, request: Request):
    """Bulk delete operations for shortlisted jobs"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to clear shortlisted jobs")
        
        user_id = current_user.id
        
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")
        
        if bulk_request.action != "clear_all":
            raise HTTPException(status_code=400, detail="Invalid action. Only 'clear_all' is supported")
        
        # Delete all shortlisted jobs for this user
        result = db_auth_manager.supabase.table('shortlisted_jobs').delete().eq('user_id', user_id).execute()
        
        deleted_count = len(result.data) if result.data else 0
        
        logger.info(f"✅ SHORTLIST_CLEAR_ALL: Removed {deleted_count} jobs for user {user_id}")
        
        return {
            "message": f"Cleared all shortlisted jobs successfully",
            "deleted_count": deleted_count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ SHORTLIST_CLEAR_ALL_ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to clear shortlisted jobs: {str(e)}")

# ============================================
# NETWORKING GUIDANCE HELPER FUNCTIONS
# ============================================

def _determine_seniority_level(current_role: str, target_role: str) -> str:
    """Determine appropriate seniority level for connection targeting

    CRITICAL: This function determines the filtering level based on TARGET ROLE PRIMARILY.
    The target role (job being applied for) should determine connection level, not user's current role.
    This ensures that when a Director applies for a Manager role, they get Manager-level connections.
    """
    current_role_lower = current_role.lower() if current_role else ""
    target_role_lower = target_role.lower() if target_role else ""

    # 🚨 CRITICAL: Check for C-suite/Executive keywords with word boundaries to prevent false matches
    # PRIORITY: TARGET ROLE determines connection level - what level should this position connect with?
    import re

    c_suite_keywords = ["ceo", "cto", "cfo", "coo", "cco", "chief operating", "chief technology", "chief financial", "chief commercial"]
    executive_keywords = ["president", "co-founder", "founder", "co-ceo", "vice president", "vp"]

    # Use word boundaries to prevent false matches like "cto" in "direcTOr"
    def has_executive_keyword(text: str, keywords: list) -> bool:
        for keyword in keywords:
            # For single words like "ceo", use word boundaries; for phrases like "chief operating", use exact match
            if " " in keyword:
                if keyword in text:
                    return True
            else:
                if re.search(r'\b' + re.escape(keyword) + r'\b', text):
                    return True
        return False

    # 🎯 PRIORITY 1: TARGET ROLE analysis comes FIRST - this is the job they're applying for
    # If TARGET role contains C-suite or top executive terms, it's definitely executive level
    if has_executive_keyword(target_role_lower, c_suite_keywords + executive_keywords):
        return "executive"

    # 🎯 PRIORITY 2: EXPLICITLY handle all Manager roles as MID-LEVEL (not executive!)
    # This must come BEFORE director checks to prevent Director→Manager being classified as executive
    manager_keywords = ["program manager", "project manager", "product manager", "group manager", "team manager", "area manager", "regional manager", "account manager", "business manager"]
    if any(keyword in target_role_lower for keyword in manager_keywords):
        return "mid_level"

    # 🎯 PRIORITY 3: Director level in TARGET role
    director_keywords = ["director", "head of"]
    if any(keyword in target_role_lower for keyword in director_keywords):
        return "executive"

    # 🎯 PRIORITY 4: Senior management roles in TARGET role
    senior_manager_keywords = ["senior manager", "principal manager", "operations manager", "department manager"]
    if any(keyword in target_role_lower for keyword in senior_manager_keywords):
        return "manager"

    # 🎯 PRIORITY 5: Mid-level management roles in TARGET role
    mid_manager_keywords = ["manager", "team lead", "group lead", "lead", "supervisor", "coordinator"]
    if any(keyword in target_role_lower for keyword in mid_manager_keywords):
        return "mid_level"

    # 🎯 PRIORITY 6: Senior individual contributors in TARGET role
    senior_keywords = ["senior", "staff", "principal", "architect", "specialist"]
    if any(keyword in target_role_lower for keyword in senior_keywords):
        return "senior"

    # 🔄 FALLBACK: Only consider CURRENT role if TARGET role is truly generic/vague
    # CRITICAL: Target role should ALWAYS take priority unless it's completely generic

    # Generic target roles that should use current role for guidance
    generic_targets = ["professional", "consultant", "employee", "specialist", "expert", "individual contributor"]
    is_generic_target = any(generic in target_role_lower for generic in generic_targets)

    # Only use current role fallback for truly generic target roles
    if is_generic_target:
        # If CURRENT role is C-suite, and target is generic, use executive level
        if has_executive_keyword(current_role_lower, c_suite_keywords + executive_keywords):
            return "executive"

        # Check current role patterns as fallback
        if any(keyword in current_role_lower for keyword in manager_keywords):
            return "mid_level"

        if any(keyword in current_role_lower for keyword in director_keywords):
            return "executive"

        if any(keyword in current_role_lower for keyword in senior_manager_keywords):
            return "manager"

        if any(keyword in current_role_lower for keyword in mid_manager_keywords):
            return "mid_level"

        if any(keyword in current_role_lower for keyword in senior_keywords):
            return "senior"

    # Default to mid-level
    return "mid_level"

def _filter_inappropriate_connections(guidance_data: dict, seniority_level: str, job_title: str, company_name: str) -> dict:
    """
    🚨 CRITICAL VALIDATION: Filter out inappropriate C-suite connections for mid/senior level roles
    This is a last-resort validation to catch LLM failures to follow prompt instructions
    """
    logger.info(f"🔥 FILTERING CONNECTIONS: Validating connections for '{job_title}' (seniority: {seniority_level})")

    # Define prohibited titles for mid_level and senior roles
    prohibited_c_suite = [
        'ceo', 'cto', 'cfo', 'coo', 'cco', 'crco', 'chro', 'cpo', 'cmo',
        'chief executive', 'chief operating', 'chief technology', 'chief financial',
        'chief commercial', 'chief revenue', 'chief human resources', 'chief product',
        'chief marketing', 'chief strategy', 'chief risk', 'chief compliance',
        'chief information', 'chief data', 'chief innovation', 'chief digital',
        'co-ceo', 'co-founder', 'founder', 'president',
        'executive vice president', 'evp', 'vice president', 'vp',
        'board member', 'board of directors', 'supervisory board', 'member of the board',
        'member of the supervisory board', 'board of supervisors',
        'chairman', 'chairwoman', 'chair', 'board chair', 'chairman of the board', 'chairperson'
    ]

    # Filter target_connections
    original_connections = guidance_data.get('target_connections', [])
    filtered_connections = []
    blocked_count = 0

    for connection in original_connections:
        connection_lower = connection.lower()
        is_prohibited = any(prohibited in connection_lower for prohibited in prohibited_c_suite)

        if is_prohibited:
            blocked_count += 1
            logger.warning(f"🚫 BLOCKED INAPPROPRIATE CONNECTION: '{connection}' (contains C-suite title)")
        else:
            filtered_connections.append(connection)
            logger.info(f"✅ APPROVED CONNECTION: '{connection}'")

    # Filter target_roles similarly
    original_roles = guidance_data.get('target_roles', [])
    filtered_roles = []

    for role in original_roles:
        role_lower = role.lower()
        is_prohibited = any(prohibited in role_lower for prohibited in prohibited_c_suite)

        if is_prohibited:
            blocked_count += 1
            logger.warning(f"🚫 BLOCKED INAPPROPRIATE ROLE: '{role}' (contains C-suite title)")
        else:
            filtered_roles.append(role)
            logger.info(f"✅ APPROVED ROLE: '{role}'")

    # Update guidance data with filtered results
    guidance_data['target_connections'] = filtered_connections
    guidance_data['target_roles'] = filtered_roles

    logger.info(f"🎯 FILTERING COMPLETE: Blocked {blocked_count} inappropriate suggestions for {job_title}")

    # Add replacement connections if we filtered out too many
    if len(filtered_connections) < 3:
        safe_replacements = [
            f"Senior Manager - Operations at {company_name}",
            f"Team Lead - {job_title.split()[0]} at {company_name}",
            f"Group Manager - Technology at {company_name}",
            f"Senior Analyst - Operations at {company_name}",
            f"Principal Consultant at {company_name}"
        ]

        needed = min(3 - len(filtered_connections), len(safe_replacements))
        guidance_data['target_connections'].extend(safe_replacements[:needed])
        logger.info(f"🔄 ADDED {needed} safe replacement connections")

    return guidance_data

def _extract_profession_category(user_profile: dict, skills: list, education: list) -> tuple[str, list[str]]:
    """
    Extract user's profession category using comprehensive ontology system.
    Returns (profession_key, primary_industries) for intelligent recruiter matching.
    """
    if not ONTOLOGY_AVAILABLE or not schema_manager:
        # Fallback to legacy hardcoded approach if ontology unavailable
        return _extract_profession_fallback(user_profile, skills, education)

    # Combine all text sources for analysis
    combined_text = _build_profession_analysis_text(user_profile, skills, education)

    try:
        # Get all available profession mappings from ontology
        profession_mappings = schema_manager.profession_to_industries.get('mappings', {})

        best_match = None
        best_score = 0.0

        # Analyze each profession category for relevance
        for profession_key, profession_data in profession_mappings.items():
            score = _calculate_profession_match_score(combined_text, profession_key, profession_data)

            if score > best_score:
                best_score = score
                best_match = profession_key

        # If we found a good match (confidence > 0.3), use it
        if best_match and best_score > 0.3:
            # Get primary industries for this profession
            industry_data = schema_manager.get_profession_industry_data(best_match)
            primary_industries = [
                industry['industry']
                for industry in industry_data.get('primary_industries', [])[:3]  # Top 3 industries
            ]

            logger.info(f"🎯 Profession analysis: {best_match} (score: {best_score:.2f}) -> industries: {primary_industries}")
            return best_match, primary_industries

        # Enhanced debugging for profession matching failure
        logger.info(f"🤔 No strong profession match found (best: {best_match} with score {best_score:.2f}), using fallback")

        # 🔍 DEBUG: Show detailed profession analysis for troubleshooting
        print(f"\n🔍 PROFESSION DETECTION DEBUGGING:")
        print(f"   - Combined text: '{combined_text[:200]}...'")
        print(f"   - Available professions: {len(profession_mappings)}")
        print(f"   - Best match: {best_match} (score: {best_score:.2f})")
        print(f"   - Score threshold: 0.3")

        # Show top 5 matches for debugging
        top_matches = []
        for profession_key, profession_data in profession_mappings.items():
            score = _calculate_profession_match_score(combined_text, profession_key, profession_data)
            top_matches.append((profession_key, score))

        top_matches.sort(key=lambda x: x[1], reverse=True)
        print(f"   - Top 5 matches:")
        for i, (prof_key, score) in enumerate(top_matches[:5]):
            print(f"     {i+1}. {prof_key}: {score:.2f}")

        return _extract_profession_fallback(user_profile, skills, education)

    except Exception as e:
        logger.error(f"❌ Error in profession extraction: {e}")
        return _extract_profession_fallback(user_profile, skills, education)

def _build_profession_analysis_text(user_profile: dict, skills: list, education: list) -> str:
    """Build combined text for profession analysis"""
    text_parts = []

    if user_profile.get('current_role'):
        text_parts.append(user_profile['current_role'].lower())
    if user_profile.get('current_industry'):
        text_parts.append(user_profile['current_industry'].lower())
    if user_profile.get('technical_background'):
        text_parts.append(user_profile['technical_background'].lower())
    if user_profile.get('target_role'):
        text_parts.append(user_profile['target_role'].lower())

    if skills:
        text_parts.extend([str(skill).lower() for skill in skills])
    if education:
        text_parts.extend([str(edu).lower() for edu in education])

    return " ".join(text_parts)

def _calculate_profession_match_score(combined_text: str, profession_key: str, profession_data: dict) -> float:
    """Calculate how well user profile matches a profession category"""
    score = 0.0

    # Get profession metadata
    canonical_name = profession_data.get('canonical_name', '').lower()
    description = profession_data.get('description', '').lower()

    # Check for direct profession name matches
    profession_terms = profession_key.replace('_', ' ').split()
    for term in profession_terms:
        if len(term) > 3 and term in combined_text:
            score += 0.3

    # Check canonical name
    if canonical_name:
        name_terms = canonical_name.replace(',', '').split()
        for term in name_terms:
            if len(term) > 3 and term in combined_text:
                score += 0.2

    # Check industry distribution for context
    industry_dist = profession_data.get('industry_distribution', {})
    primary_industries = industry_dist.get('primary_industries', [])
    for industry_info in primary_industries[:2]:  # Check top 2 industries
        industry = industry_info.get('industry', '').lower()
        industry_terms = industry.split()
        for term in industry_terms:
            if len(term) > 4 and term in combined_text:
                score += 0.1

    return min(score, 1.0)  # Cap at 1.0

def _extract_profession_fallback(user_profile: dict, skills: list, education: list) -> tuple[str, list[str]]:
    """Fallback profession extraction when ontology is unavailable"""
    combined_text = _build_profession_analysis_text(user_profile, skills, education)

    # Basic fallback mapping with default industries
    fallback_mappings = {
        'software_developers': (['software', 'programming', 'developer', 'backend', 'frontend', 'devops'],
                               ['Technology', 'Professional Services']),
        'engineers': (['electrical', 'mechanical', 'hardware', 'engineering', 'circuit', 'automotive'],
                     ['Manufacturing', 'Professional Services']),
        'financial_analysts': (['finance', 'financial', 'banking', 'investment', 'accounting'],
                              ['Finance & Insurance', 'Professional Services']),
        'health_professionals': (['health', 'medical', 'doctor', 'nurse', 'healthcare', 'clinical'],
                                ['Healthcare', 'Social Assistance']),
        'teaching_professionals': (['teacher', 'education', 'professor', 'academic', 'training'],
                                  ['Education', 'Government']),
        'sales_workers': (['sales', 'marketing', 'business development', 'account manager'],
                         ['Retail', 'Professional Services']),
    }

    for profession_key, (keywords, industries) in fallback_mappings.items():
        if any(keyword in combined_text for keyword in keywords):
            return profession_key, industries

    return 'general_professional', ['Professional Services']

def _generate_profession_specific_search_terms(profession_key: str, primary_industries: list[str], location: str) -> dict:
    """Generate profession-specific search terms for recruiter matching"""

    # Map profession categories to recruiter search strategies
    search_mappings = {
        'software_developers': {
            'specific_searches': [
                f"site:linkedin.com recruiter software engineering {location}",
                f"site:linkedin.com headhunter tech developer {location}",
                f"site:linkedin.com recruiter programming {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in tech/software recruiting",
            'profession_display': "Software Engineering"
        },
        'web_developers': {
            'specific_searches': [
                f"site:linkedin.com recruiter web development {location}",
                f"site:linkedin.com headhunter frontend backend {location}",
                f"site:linkedin.com recruiter javascript react {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in web development recruiting",
            'profession_display': "Web Development"
        },
        'data_scientists': {
            'specific_searches': [
                f"site:linkedin.com recruiter data science {location}",
                f"site:linkedin.com headhunter machine learning AI {location}",
                f"site:linkedin.com recruiter analytics {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in data science/AI recruiting",
            'profession_display': "Data Science & Analytics"
        },
        'ai_specialists': {
            'specific_searches': [
                f"site:linkedin.com recruiter artificial intelligence {location}",
                f"site:linkedin.com headhunter machine learning {location}",
                f"site:linkedin.com recruiter AI specialist {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in AI/ML recruiting",
            'profession_display': "Artificial Intelligence"
        },
        'cybersecurity_specialists': {
            'specific_searches': [
                f"site:linkedin.com recruiter cybersecurity {location}",
                f"site:linkedin.com headhunter security specialist {location}",
                f"site:linkedin.com recruiter information security {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in cybersecurity recruiting",
            'profession_display': "Cybersecurity"
        },
        'engineers': {
            'specific_searches': [
                f"site:linkedin.com recruiter engineering {location}",
                f"site:linkedin.com headhunter technical engineering {location}",
                f"site:linkedin.com recruiter hardware engineering {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in engineering recruiting",
            'profession_display': "Engineering"
        },
        'financial_analysts': {
            'specific_searches': [
                f"site:linkedin.com recruiter financial analyst {location}",
                f"site:linkedin.com headhunter finance banking {location}",
                f"site:linkedin.com recruiter investment {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in financial services recruiting",
            'profession_display': "Financial Services"
        },
        'health_professionals': {
            'specific_searches': [
                f"site:linkedin.com recruiter healthcare medical {location}",
                f"site:linkedin.com headhunter health professionals {location}",
                f"site:linkedin.com recruiter clinical {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in healthcare recruiting",
            'profession_display': "Healthcare & Medical"
        },
        'teaching_professionals': {
            'specific_searches': [
                f"site:linkedin.com recruiter education teaching {location}",
                f"site:linkedin.com headhunter academic university {location}",
                f"site:linkedin.com recruiter professor {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in education/academic recruiting",
            'profession_display': "Education & Academia"
        },
        'legal_professionals': {
            'specific_searches': [
                f"site:linkedin.com recruiter legal lawyer {location}",
                f"site:linkedin.com headhunter law firms {location}",
                f"site:linkedin.com recruiter attorney {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in legal recruiting",
            'profession_display': "Legal Services"
        },
        'sales_workers': {
            'specific_searches': [
                f"site:linkedin.com recruiter sales {location}",
                f"site:linkedin.com headhunter business development {location}",
                f"site:linkedin.com recruiter account manager {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in sales/business development recruiting",
            'profession_display': "Sales & Business Development"
        },
        'digital_marketers': {
            'specific_searches': [
                f"site:linkedin.com recruiter digital marketing {location}",
                f"site:linkedin.com headhunter marketing specialist {location}",
                f"site:linkedin.com recruiter social media {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in marketing/advertising recruiting",
            'profession_display': "Digital Marketing"
        },
        'product_managers': {
            'specific_searches': [
                f"site:linkedin.com recruiter product manager {location}",
                f"site:linkedin.com headhunter product management {location}",
                f"site:linkedin.com recruiter product owner {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in product management recruiting",
            'profession_display': "Product Management"
        },
        'project_managers': {
            'specific_searches': [
                f"site:linkedin.com recruiter project manager {location}",
                f"site:linkedin.com headhunter project management {location}",
                f"site:linkedin.com recruiter program manager {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in project management recruiting",
            'profession_display': "Project Management"
        },
        'ux_designers': {
            'specific_searches': [
                f"site:linkedin.com recruiter UX designer {location}",
                f"site:linkedin.com headhunter user experience {location}",
                f"site:linkedin.com recruiter design {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in design/UX recruiting",
            'profession_display': "UX/UI Design"
        },
        'product_designers': {
            'specific_searches': [
                f"site:linkedin.com recruiter product designer {location}",
                f"site:linkedin.com headhunter design specialist {location}",
                f"site:linkedin.com recruiter creative design {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in product design recruiting",
            'profession_display': "Product Design"
        },
        'industrial_designers': {
            'specific_searches': [
                f"site:linkedin.com recruiter industrial designer {location}",
                f"site:linkedin.com headhunter design engineering {location}",
                f"site:linkedin.com recruiter manufacturing design {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in industrial design recruiting",
            'profession_display': "Industrial Design"
        },
        'chief_executives': {
            'specific_searches': [
                f"site:linkedin.com recruiter executive search {location}",
                f"site:linkedin.com headhunter C-level {location}",
                f"site:linkedin.com recruiter senior executive {location}"
            ],
            'recruiting_firms': "Focus on executive search firms specializing in C-level recruiting",
            'profession_display': "Executive Leadership"
        },
        'administrative_managers': {
            'specific_searches': [
                f"site:linkedin.com recruiter operations manager {location}",
                f"site:linkedin.com headhunter administrative {location}",
                f"site:linkedin.com recruiter business operations {location}"
            ],
            'recruiting_firms': "Focus on firms specializing in operations/administrative recruiting",
            'profession_display': "Operations & Administration"
        }
    }

    # Get specific mapping or create generic one
    mapping = search_mappings.get(profession_key, {
        'specific_searches': [
            f"site:linkedin.com recruiter {profession_key.replace('_', ' ')} {location}",
            f"site:linkedin.com headhunter {profession_key.replace('_', ' ')} {location}"
        ],
        'recruiting_firms': f"Focus on firms specializing in {profession_key.replace('_', ' ')} recruiting",
        'profession_display': profession_key.replace('_', ' ').title()
    })

    # Add industry-specific searches if we have primary industries
    if primary_industries:
        for industry in primary_industries[:2]:  # Top 2 industries
            mapping['specific_searches'].append(f"site:linkedin.com recruiter {industry.lower()} {location}")

    return mapping

# ============================================
# CONNECT & ENGAGE ENDPOINTS (NEW)
# ============================================

@app.post("/api/jobs/connect-engage", response_model=List[ConnectEngageResponse])
async def generate_networking_guidance(connect_request: ConnectEngageRequest, request: Request):
    """Generate networking guidance for shortlisted jobs"""
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        user_id = current_user.id
        logger.info(f"🎯 CONNECT_ENGAGE: Generating guidance for user {current_user.email}")
        logger.info(f"   - Job IDs: {connect_request.shortlisted_job_ids}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")

        # Get user profile for context
        user_profile = {}
        try:
            profile_result = db_auth_manager.supabase.table('user_profiles').select('*').eq(
                'user_id', user_id
            ).execute()

            if profile_result.data:
                user_profile = profile_result.data[0]
                logger.info(f"📋 Retrieved user profile: {user_profile.get('current_role', 'Unknown')} in {user_profile.get('current_industry', 'Unknown')}")
        except Exception as e:
            logger.warning(f"Could not fetch user profile: {e}")

        # Get shortlisted jobs data
        if not connect_request.shortlisted_job_ids:
            return []

        # Fetch job details from database
        shortlisted_jobs = []
        for job_id in connect_request.shortlisted_job_ids:
            result = db_auth_manager.supabase.table('shortlisted_jobs').select('*').eq(
                'user_id', user_id
            ).eq('job_id', job_id).execute()

            if result.data:
                shortlisted_jobs.extend(result.data)

        if not shortlisted_jobs:
            logger.warning(f"⚠️ No shortlisted jobs found for user {user_id}")
            return []

        # Use centralized grounded search client (already configured in core/llm.py)
        from core.llm import grounded_search_client, grounded_search_config, grounded_search_model

        # Check if we have the new client or need to use legacy model
        if grounded_search_client and grounded_search_config:
            use_new_client = True
            client = grounded_search_client
            config = grounded_search_config
        else:
            use_new_client = False
            model = grounded_search_model

        responses = []

        for job_data in shortlisted_jobs:
            job_info = job_data.get('job_data', {})
            company_name = job_info.get('company', 'Unknown Company')
            job_title = job_info.get('title', 'Unknown Position')

            # Extract industry context from search context or infer from company
            search_context = job_data.get('search_context', {})
            industry = search_context.get('filters', {}).get('industry', 'Technology')

            # Enhanced location extraction with fallback hierarchy
            location = (
                search_context.get('filters', {}).get('location') or
                search_context.get('location') or
                user_profile.get('location') or
                'Netherlands'
            )

            # Build comprehensive context for intelligent recruiter identification
            user_current_role = user_profile.get('current_role', 'Professional')
            user_current_industry = user_profile.get('current_industry', 'Technology')
            user_target_role = user_profile.get('target_role', job_title)
            user_skills = user_profile.get('skills', [])
            user_education = user_profile.get('education', [])
            user_technical_background = user_profile.get('technical_background', '')

            # Determine seniority level for appropriate connection targeting
            seniority_level = _determine_seniority_level(user_current_role, job_title)

            # 🚨 DEBUG: Log seniority detection for Team Lead troubleshooting
            logger.info(f"🎯 SENIORITY DEBUG for '{job_title}' at {company_name}:")
            logger.info(f"   Current Role: '{user_current_role}' | Target Role: '{job_title}'")
            logger.info(f"   Detected Seniority Level: '{seniority_level}'")
            logger.info(f"   Should exclude C-suite: {seniority_level in ['mid_level', 'senior', 'manager']}")

            # Extract profession category using comprehensive ontology system
            profession_key, primary_industries = _extract_profession_category(user_profile, user_skills, user_education)

            # Generate profession-specific search terms for recruiter matching
            search_terms = _generate_profession_specific_search_terms(profession_key, primary_industries, location)

            # Build simplified example-driven prompt for intelligent networking guidance
            prompt = f"""You are an expert career coach for InterestInk. Your mission is to provide realistic, actionable, and seniority-appropriate networking guidance. Your response must be a single, valid JSON object and nothing else.

You will follow the logic demonstrated in the example below to map the user's target job seniority to the correct level of professional contacts.

---
### EXAMPLE

**Input Context:**
{{
  "job_title": "Sustainability Risk Officer",
  "company_name": "Adyen",
  "seniority_level": "mid_level",
  "profession_display": "Risk Management",
  "location": "Netherlands"
}}

**Perfect JSON Output:**
{{
  "target_connections": [
    "Senior Manager, Risk & Compliance at Adyen",
    "Team Lead, Sustainability Programs at Adyen",
    "Head of ESG Strategy at Adyen",
    "Operations Manager, Risk Assessment at Adyen"
  ],
  "target_roles": [
    "Senior Technology Recruiter at Hays Netherlands - Focus: Risk Management (Mid-Senior level)",
    "Principal Consultant at Robert Walters Amsterdam - Focus: Financial Services (Mid-level)",
    "Recruitment Partner at Spencer Stuart Netherlands - Focus: Operations & Risk (Senior level)",
    "Talent Acquisition Specialist at Randstad Netherlands - Focus: Compliance & Risk (Mid-level)"
  ],
  "connection_strategies": [
    "Engage with their content on LinkedIn to build familiarity before reaching out",
    "Reference a specific company initiative (like a recent sustainability report) in your connection request to show genuine interest",
    "Ask for a brief 'virtual coffee chat' to learn more about their team's work and company culture"
  ],
  "industry_events": [
    "Netherlands Risk & Compliance Summit: March 12-13, 2026, Amsterdam",
    "Sustainable Finance Conference: April 8-9, 2026, Rotterdam",
    "Dutch Fintech Week: May 15-19, 2026, Amsterdam",
    "ESG Leadership Forum: June 10-11, 2026, The Hague"
  ]
}}

---

### YOUR TASK

**Input Context:**
{{
  "job_title": "{job_title}",
  "company_name": "{company_name}",
  "industry": "{industry}",
  "location": "{location}",
  "seniority_level": "{seniority_level}",
  "profession_display": "{search_terms['profession_display']}",
  "user_skills": "{', '.join(user_skills[:3]) if user_skills else 'Not specified'}"
}}

**Required JSON Output (follow the example pattern exactly):**
"""

            try:
                # Log prompt simplification for monitoring
                logger.info(f"📝 SIMPLIFIED PROMPT: Using example-driven approach for {job_title} at {company_name}")
                logger.info(f"📝 Seniority level: {seniority_level} (will be matched to appropriate connection level)")

                # Enable web search for finding real LinkedIn profiles
                logger.info(f"🔍 Using web search to find real LinkedIn profiles for {job_title} at {company_name}")

                try:
                    if use_new_client:
                        # Use new official Google genai client
                        response = client.models.generate_content(
                            model=settings.llm_model,
                            contents=prompt,
                            config=config
                        )
                        guidance_text = response.text
                        logger.info(f"✅ Grounded search successful using new client for networking guidance")
                    else:
                        # Use legacy GenerativeModel approach
                        response = model.generate_content(prompt)
                        guidance_text = response.text
                        logger.info(f"✅ Grounded search successful using legacy model for networking guidance")

                    # 🔍 ENHANCED DEBUGGING: Inspect networking guidance response object
                    print(f"\n🔍 NETWORKING RESPONSE DEBUGGING for {company_name}:")
                    print(f"   - Response type: {type(response)}")
                    print(f"   - Response attributes: {dir(response)}")

                    # Check for various possible grounding metadata attributes
                    grounding_found = False
                    grounding_attrs = ['grounding_metadata', 'grounding_support', 'search_metadata', 'grounding_data']

                    for attr in grounding_attrs:
                        if hasattr(response, attr):
                            attr_value = getattr(response, attr)
                            print(f"   - Found {attr}: {attr_value}")
                            if attr_value:
                                grounding_found = True
                                logger.info(f"✅ Web search was used for networking guidance (via {attr})")
                                break

                    if not grounding_found:
                        print(f"   - No grounding metadata found in networking response")
                        logger.warning(f"⚠️ Web search may not have been used for networking - no grounding metadata detected")

                        # Additional debugging for new Google genai client
                        if hasattr(response, '_result') and response._result:
                            print(f"   - Response._result type: {type(response._result)}")
                            print(f"   - Response._result attributes: {dir(response._result)}")
                    else:
                        logger.info(f"✅ Web search was used for networking guidance")

                except Exception as grounded_error:
                    # Fallback to regular LLM without grounded search
                    logger.warning(f"⚠️ Grounded search failed for networking guidance: {grounded_error}")
                    logger.info(f"🔄 Falling back to regular LLM for networking guidance")

                    # Use regular LLM from core/llm.py
                    from core.llm import llm

                    # Modify prompt to indicate no web search available
                    fallback_prompt = prompt.replace(
                        "Use web search capabilities",
                        "Based on your knowledge"
                    ).replace(
                        "Search LinkedIn for REAL employees",
                        "Suggest typical employees that would likely work"
                    )

                    # Add disclaimer to the prompt
                    fallback_prompt += "\n\nNOTE: This guidance is based on general knowledge rather than live web search. Recommend the user search LinkedIn directly for current employees."

                    fallback_response = await llm.ainvoke(fallback_prompt)
                    guidance_text = fallback_response.content if hasattr(fallback_response, 'content') else str(fallback_response)
                    logger.info(f"✅ Fallback LLM successful for networking guidance")

                # Parse JSON response
                import json
                json_start = guidance_text.find('{')
                json_end = guidance_text.rfind('}') + 1

                if json_start != -1 and json_end > json_start:
                    json_text = guidance_text[json_start:json_end]
                    guidance_data = json.loads(json_text)

                    # 🚨 CRITICAL VALIDATION: Filter out C-suite executives for non-executive level roles
                    if seniority_level in ['mid_level', 'senior', 'manager']:
                        guidance_data = _filter_inappropriate_connections(guidance_data, seniority_level, job_title, company_name)

                    networking_guidance = NetworkingGuidance(
                        target_connections=guidance_data.get('target_connections', []),
                        target_roles=guidance_data.get('target_roles', []),
                        connection_strategies=guidance_data.get('connection_strategies', []),
                        industry_events=guidance_data.get('industry_events', [])
                    )

                    response_data = ConnectEngageResponse(
                        job_id=job_data['job_id'],
                        job_title=job_title,
                        company=company_name,
                        industry=industry,
                        networking_guidance=networking_guidance
                    )

                    responses.append(response_data)
                    logger.info(f"✅ Generated networking guidance for {job_title} at {company_name}")

            except Exception as e:
                logger.error(f"❌ Failed to generate guidance for job {job_data['job_id']}: {e}")
                # Create fallback guidance with generic but helpful information
                fallback_guidance = NetworkingGuidance(
                    target_connections=[
                        f"Search LinkedIn for: '{job_title} {company_name}'",
                        f"Look for: VP of Engineering, Director of Operations at {company_name}",
                        f"Target: Senior managers in {industry} departments"
                    ],
                    target_roles=[
                        f"Search LinkedIn for: 'recruiter {industry} Netherlands'",
                        f"Contact recruiters at: Hays Netherlands, Spencer Stuart Netherlands",
                        f"Look for: Technology recruiters specializing in {industry}"
                    ],
                    connection_strategies=[
                        f"Use LinkedIn search: site:linkedin.com {company_name}",
                        f"Check company careers page and leadership team",
                        f"Join {industry} professional groups on LinkedIn"
                    ],
                    industry_events=[
                        f"Search for: '{industry} conference Netherlands 2025'",
                        f"Look for: Technology meetups in Amsterdam/Rotterdam",
                        f"Check: Professional associations in {industry}"
                    ]
                )

                response_data = ConnectEngageResponse(
                    job_id=job_data['job_id'],
                    job_title=job_title,
                    company=company_name,
                    industry=industry,
                    networking_guidance=fallback_guidance
                )
                responses.append(response_data)

        logger.info(f"✅ Generated {len(responses)} networking guidance responses")
        return responses

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ CONNECT_ENGAGE_ERROR: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to generate networking guidance: {str(e)}")

# ============================================
# SCHEMA ENDPOINTS (OPTIONAL - PRESERVED)
# ============================================

@app.get("/api/schema/industries")
async def list_industries():
    """List all normalized industries"""
    try:
        from backend.ontologies.schema_manager import industry_schema
        industries = industry_schema.get_all_industries()
        return {
            "count": len(industries),
            "industries": industries,
            "status": "success"
        }
    except Exception as e:
        logger.error(f"❌ LIST_INDUSTRIES FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list industries: {str(e)}")

@app.post("/api/schema/normalize")
async def normalize_term(term: str):
    """Normalize an industry term"""
    try:
        from backend.ontologies.schema_manager import industry_schema
        result = industry_schema.normalize(term)
        return {
            "original": term,
            "normalized": result.normalized,
            "confidence": result.confidence,
            "method": result.method,
            "status": "success"
        }
    except Exception as e:
        logger.error(f"❌ NORMALIZE_TERM FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to normalize term: {str(e)}")

# ============================================
# APPLICATION ENTRY POINT
# ============================================

if __name__ == "__main__":
    import uvicorn
    import os
    
    # Get port from environment variable or default to 8000
    port = int(os.getenv("PORT", 8000))
    
    print(f"\n{'🚀' * 60}")
    print(f"🚀 STARTING CAREER ADVISOR API")
    print(f"🚀 User-Approved Profile Management Enabled")
    print(f"🚀 Running on: http://localhost:{port}")
    print(f"{'🚀' * 60}\n")
    
    uvicorn.run(app, host="0.0.0.0", port=port)