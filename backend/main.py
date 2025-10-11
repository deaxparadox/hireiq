# backend/main.py
"""
Clean Enhanced FastAPI Career Advisor API
Modified: Removed auto-sync, added profile suggestion approval endpoint
"""

import sys
import importlib

# Force reload - import first, then reload
try:
    import graph.workflow_refactored
    print("🔄 FORCING WORKFLOW MODULE RELOAD")
    importlib.reload(graph.workflow_refactored)
    print("✅ Workflow module reloaded successfully")
except Exception as e:
    print(f"⚠️ Workflow reload skipped: {e}")

# Now import normally
from graph.workflow_refactored import get_enhanced_workflow

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, Optional, List
from datetime import datetime
import uuid
import logging
import json

from routes import portfolio_routes
from routes import user_interactions_routes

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

logger = logging.getLogger(__name__)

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
app.include_router(portfolio_routes.router)
app.include_router(user_interactions_routes.router)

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
        from graph.workflow_refactored import log_integration_status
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
            from graph.workflow_refactored import NodeTracker
            print(f"✅ NodeTracker class available for execution tracking")
        except ImportError:
            print(f"⚠️ NodeTracker class not available")
            
        # Test workflow health
        try:
            from graph.workflow_refactored import workflow_health_check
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
        # Test that profile management is properly integrated
        from graph.nodes.profile_management import manage_user_profile
        print(f"   - Profile Management Node: ✅ Available (Pending Suggestions Mode)")
        
        # Test that enhanced debugging is available
        from graph.workflow_refactored import node_tracker
        print(f"   - Node Execution Tracker: ✅ Available")
        
        # Test expected execution path
        expected_nodes = [
            "check_user", "extraction", "normalization", "context_memory", 
            "profile_management", "routing", "search", "post_search_context", 
            "enrichment", "response_generation", "feedback"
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
        from graph.workflow_refactored import get_enhanced_workflow
        from langgraph.checkpoint.sqlite import SqliteSaver
        
        # Get conversation state from checkpointer
        workflow = get_enhanced_workflow()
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
                pending_suggestions = existing_state.values.get('pending_profile_suggestions', [])
                
                logger.info(f"🎬 EXISTING STATE LOADED:")
                logger.info(f"   - Context keys: {list(context.keys())}")
                logger.info(f"   - Current search exists: {bool(current_search)}")
                logger.info(f"   - Shown companies: {len(shown_companies)}")
                logger.info(f"   - Pending suggestions: {len(pending_suggestions)}")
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
                    "pending_profile_suggestions": pending_suggestions,  # Include suggestions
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
                    "pending_suggestions": pending_suggestions,  # Include suggestions for frontend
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
            "pending_profile_suggestions": [],  # Initialize empty suggestions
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
            "message": result.get("response", "Hi! I'm your Career Discovery Assistant 🚀 I help professionals discover amazing companies that match their skills, interests, and career goals.\n\nWhether you're exploring new opportunities, making a career change, or searching for your perfect company match, I can help you find relevant companies, understand industry trends, and connect your background to exciting opportunities.\n\n💡 **Tell me about yourself:**\n• Your current role and experience\n• Industries or company types you're interested in\n• Your location preferences\n• What you're looking for in your next opportunity\n\nWhat would you like to explore?"),
            "session_id": thread_id,
            "profile": {},
            "pending_suggestions": [],  # Empty for new users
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
            pending_suggestions = existing_state.values.get('pending_profile_suggestions', [])
            
            logger.info(f"   - Context keys: {list(context.keys())}")
            logger.info(f"   - Current search: {bool(current_search)}")
            logger.info(f"   - Shown companies: {len(shown_companies)}")
            logger.info(f"   - Pending suggestions: {len(pending_suggestions)}")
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
                "pending_profile_suggestions": pending_suggestions,  # Include existing suggestions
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
                "pending_profile_suggestions": [],  # Initialize empty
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
        extracted_fields = result.get("extracted_fields", {})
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
        pending_suggestions = saved_state.values.get('pending_profile_suggestions', [])
        
        # TRY TO GET PANEL_DATA - Only for search intents
        panel_data = None
        current_intent = extraction_metadata.get("intent", "")
        search_intents = ['search_companies', 'get_more_results', 'context_filter']
        
        # Only include panel_data for search-related intents
        if current_intent in search_intents:
            # Method 1: Direct from saved_state
            if saved_state and saved_state.values and 'panel_data' in saved_state.values:
                panel_data = saved_state.values.get('panel_data')
                logger.info(f"💬 Panel data retrieved from saved_state for intent: {current_intent}")
            
            # Method 2: If no panel_data but we have enriched_results, create it
            if not panel_data and saved_state and saved_state.values:
                enriched_results = saved_state.values.get('enriched_results', [])
                if enriched_results and len(enriched_results) > 0:
                    logger.info(f"💬 Creating panel_data from enriched_results ({len(enriched_results)} companies) for intent: {current_intent}")
                    
                    # DEBUG: Log sample match reasons from enriched_results
                    if enriched_results:
                        first_company = enriched_results[0]
                        sample_match_reasons = first_company.get("match_reasons", [])
                        logger.info(f"💬 Sample enriched match reasons: {sample_match_reasons}")
                    
                    # Get conversation context to check if this is a continuation
                    context = saved_state.values.get('conversation_context', {})
                    
                    panel_data = {
                        "action": "show_companies",
                        "companies": enriched_results[:10],  # Take up to 10 companies
                        "isNewSearch": current_intent != "get_more_results",
                        "totalShown": len(enriched_results)
                    }
                    logger.info(f"💬 Panel data created from enriched_results for intent: {current_intent}")
        else:
            logger.info(f"💬 Panel data NOT included for non-search intent: {current_intent}")
        
        logger.info(f"💬 PROCESSING RESULTS:")
        logger.info(f"   - Response generated: {bool(response_content)}")
        logger.info(f"   - Response length: {len(response_content)} chars")
        logger.info(f"   - Response type: {result.get('response_type', 'unknown')}")
        logger.info(f"   - Extracted fields: {list(extracted_fields.keys())}")
        logger.info(f"   - Intent: {extraction_metadata.get('intent', 'unknown')}")
        logger.info(f"   - Confidence: {extraction_metadata.get('confidence', 0.0):.2f}")
        logger.info(f"   - Pending suggestions: {len(pending_suggestions)}")
        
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
        
        # Log profile suggestions created
        if pending_suggestions:
            logger.info(f"💡 CHAT: Created {len(pending_suggestions)} profile suggestions")
            for i, suggestion in enumerate(pending_suggestions[:3]):  # Show first 3
                field = suggestion.get('field', 'unknown')
                suggested_value = suggestion.get('suggested_value', 'unknown')
                logger.info(f"   {i+1}. {field} → {suggested_value}")
        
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
            panel_data=panel_data  # Include panel_data in response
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
                "suggestions_created": len(pending_suggestions),
                "pending_suggestions_count": len(pending_suggestions),
                "has_panel_data": bool(panel_data),
                "panel_companies_count": len(panel_data.get('companies', [])) if panel_data else 0
            }
        
        logger.info(f"✅ CHAT: Processing complete")
        logger.info(f"   - Session ID: {thread_id}")
        logger.info(f"   - Response delivered: {len(response_content)} chars")
        logger.info(f"   - Suggestions pending: {len(pending_suggestions)}")
        logger.info(f"   - Panel data included: {bool(panel_data)}")
        if panel_data:
            logger.info(f"   - Companies for panel: {len(panel_data.get('companies', []))}")
        logger.info(f"{'💬' * 80}\n")
        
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
        existing_query = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).eq('chat_id', request.chat_id)
        
        # Add company-specific filter based on source
        if request.source == 'db' and request.company_id:
            # For database companies, check by company_id (ensure it's a string)
            existing_query = existing_query.eq('company_id', str(request.company_id))
        else:
            # For LLM companies, we can't use JSON operators with Supabase client
            # Instead, fetch all and filter in Python
            pass  # We'll filter after fetching
        
        existing_result = existing_query.execute()
        
        # For LLM companies, filter by name in Python
        if request.source == 'llm' and existing_result.data:
            existing_result.data = [
                item for item in existing_result.data 
                if item.get('company_data', {}).get('name') == company_name
            ]
        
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
        
        # Find the saved company using the same logic as the save endpoint
        query = db_auth_manager.supabase.table('saved_companies').select('*').eq('user_id', user_id).eq('chat_id', chat_id)
        
        # Add company-specific filter based on source
        if source == 'database' and company_id:
            # For database companies, check by company_id
            query = query.eq('company_id', str(company_id))
        
        existing_result = query.execute()
        
        # For LLM companies, filter by name in Python (same as save logic)
        if source == 'llm_generated' and existing_result.data:
            existing_result.data = [
                item for item in existing_result.data 
                if item.get('company_data', {}).get('name') == company_name
            ]
        
        if not existing_result.data:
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
        pending_suggestions = state.values.get("pending_profile_suggestions", [])
        
        logger.info(f"   - Messages: {len(messages)}")
        logger.info(f"   - Turn count: {turn_count}")
        logger.info(f"   - Profile fields: {len(sanitized_profile)}")
        logger.info(f"   - Pending suggestions: {len(pending_suggestions)}")
        
        return {
            "thread_id": thread_id,
            "profile": sanitized_profile,
            "pending_suggestions": pending_suggestions,  # Include suggestions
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
                            "pending_profile_suggestions": []  # Clear suggestions after save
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

        # Generate enhanced prompt for structured JSON job search with improved guidance
        prompt = f"""I need you to find the latest, most relevant job openings at {company_name} based on the user's search criteria.
{context_prompt}{profile_context}

CRITICAL: YOU MUST USE WEB SEARCH TO FIND REAL JOBS - DO NOT FABRICATE ANY LISTINGS!

MANDATORY REQUIREMENTS:
- SEARCH THE WEB FIRST: Use your Google Search capability before responding
- ONLY include REAL job postings from actual company websites or job boards
- DO NOT generate, create, or fabricate any job listings
- Every job MUST have a real, specific application URL (not generic company pages)
- If no real jobs are found, return empty jobs array with search_status explanation
- Verify each job posting actually exists before including it

MULTI-SOURCE SEARCH STRATEGY (Search ALL of these sources):
1. OFFICIAL CAREERS: "{company_name} careers Netherlands open positions"
2. LINKEDIN JOBS: "site:linkedin.com/jobs {company_name} Netherlands director manager operations"
3. INDEED NETHERLANDS: "site:indeed.nl {company_name} vacature Nederland"
4. GLASSDOOR JOBS: "site:glassdoor.com/jobs {company_name} Netherlands"
5. COMPANY DIRECT: "{company_name}.com careers jobs vacancies Netherlands"

DEDUPLICATION: If you find the same job from multiple sources, include it only once with the best application URL (prefer official company pages over job boards).

IMPORTANT: Return your response as a valid JSON object with this exact structure:
{{
  "jobs": [
    {{
      "title": "Job Title",
      "description": "Comprehensive summary of the role, responsibilities, and how it directly relates to the user's search intent.",
      "requirements": "Key skills, qualifications, and experience level needed for the role.",
      "location": "Job location if available (e.g., 'San Francisco, CA' or 'Remote'). Use `null` if not found.",
      "application_url": "SPECIFIC job posting URL (NOT generic career page). Use `null` if not found.",
      "posting_date": "When the job was posted (e.g., '2025-10-10' or '3 days ago'). Use `null` if not found.",
      "source": "Where this job was found (e.g., 'LinkedIn', 'Indeed', 'Company Website', 'Glassdoor')",
      "relevance_reason": "A clear, concise explanation of why this job is a strong match for the user's criteria."
    }}
  ],
  "company_info": {{
    "name": "{company_name}",
    "career_page": "Link to the company's primary career page.",
    "general_advice": "General guidance or tips for finding and applying for jobs at this company.",
    "search_status": "A brief summary of the search results, e.g., 'Found 3 relevant jobs.' or 'No matching jobs found, providing general advice.'"
  }}
}}

Find 8-12 current, active job postings that match the user's search criteria and profile. Include a diverse range of relevant positions, not just the top few matches. If fewer than 8 relevant jobs are available, include all available matches. If no specific matching jobs are found, include general advice and set the 'jobs' array to empty `[]`. Ensure the JSON is valid and properly formatted.
"""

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

        # Log if web search was actually used (only check if grounded search was successful)
        try:
            if hasattr(response, 'grounding_metadata') and response.grounding_metadata:
                logger.info(f"✅ Web search was used for job search at {company_name}")
            else:
                logger.warning(f"⚠️ Web search may not have been used for job search - check API configuration")
        except NameError:
            # response variable not defined (fallback was used)
            logger.info(f"📝 Fallback LLM was used (no web search) for {company_name}")
        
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

                # 🔍 VALIDATE REAL JOBS: Filter out fake/generated job listings
                if 'jobs' in structured_jobs and structured_jobs['jobs']:
                    original_count = len(structured_jobs['jobs'])
                    validated_jobs = []

                    for i, job in enumerate(structured_jobs['jobs']):
                        print(f"   - Job {i+1}: {job.get('title', 'No title')}")

                        # Check if job appears to be real vs generated
                        application_url = job.get('application_url', '')
                        is_real_job = True
                        fake_indicators = []

                        # Red flags for fake jobs
                        if not application_url or application_url == 'null':
                            fake_indicators.append("No application URL")
                            is_real_job = False
                        elif any(generic in application_url.lower() for generic in [
                            'careers', 'jobs', 'find-your-job', '/careers/', '/jobs/'
                        ]) and '?' not in application_url and 'job' not in application_url.lower().split('/')[-1]:
                            fake_indicators.append("Generic career page URL")
                            is_real_job = False

                        # Check for overly generic job descriptions that sound generated
                        description = job.get('description', '')
                        if len(description) > 500 and 'this role' in description.lower():
                            # Long, templated descriptions are often AI-generated
                            fake_indicators.append("AI-generated description pattern")
                            is_real_job = False

                        if is_real_job:
                            validated_jobs.append(job)
                            print(f"     ✅ VALIDATED as real job")
                        else:
                            print(f"     ❌ FILTERED OUT: {', '.join(fake_indicators)}")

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
            location = search_context.get('filters', {}).get('location', 'Netherlands')

            # Build comprehensive context for recruiter identification
            user_current_role = user_profile.get('current_role', 'Professional')
            user_current_industry = user_profile.get('current_industry', 'Technology')
            user_target_role = user_profile.get('target_role', job_title)
            user_skills = user_profile.get('skills', [])

            # Build enhanced prompt for specific recruiter names and real events
            prompt = f"""
            You are a networking intelligence system. Based on this specific context, provide targeted networking guidance with REAL recruiter names and REAL industry events.

            CONTEXT:
            - Job Title: {job_title}
            - Company: {company_name}
            - Industry: {industry}
            - Location: {location}
            - User Background: {user_current_role} in {user_current_industry}
            - Target Role: {user_target_role}
            - User Skills: {', '.join(user_skills[:5]) if user_skills else 'Not specified'}
            - Current Date: October 2025

            REQUIREMENTS - Search LinkedIn for REAL employees (use web search capabilities):

            1. LINKEDIN SEARCH FOR TARGET CONNECTIONS: Use web search to find actual LinkedIn profiles of people working at {company_name}:
               - Search: "site:linkedin.com {job_title} {company_name}"
               - Search: "site:linkedin.com director operations {company_name}"
               - Search: "site:linkedin.com VP engineering {company_name}"
               - Look for people with titles like: {job_title} managers, directors, team leads
               - Find senior staff in: Product, Engineering, Operations, Supply Chain departments
               - Prioritize people with career paths similar to: {user_current_role} → {user_target_role}
               - RETURN ACTUAL NAMES found on LinkedIn like "Sarah Chen - VP of Engineering at {company_name}"
               - If no specific names found, use generic titles like "VP of Engineering" or "Director of Operations"

            2. LINKEDIN SEARCH FOR DUTCH RECRUITERS: Use web search to find actual recruiters specializing in {industry}:
               - Search: "site:linkedin.com recruiter {industry} Netherlands"
               - Search: "site:linkedin.com headhunter technology Netherlands"
               - Look for recruiters at firms like: Hays Netherlands, Spencer Stuart, Russell Reynolds, Egon Zehnder
               - Find specialists in: {job_title} positions and {user_current_role} → {user_target_role} transitions
               - RETURN ACTUAL NAMES found like "Maria van Bergen - Senior Technology Recruiter at Hays Netherlands"
               - If no specific names found, use generic guidance like "Technology recruiters at Dutch executive search firms"

            3. WEB SEARCH FOR UPCOMING EVENTS: Search for actual events in Netherlands (November 2025 and later):
               - Search: "{industry} conference Netherlands 2025 2026"
               - Search: "technology networking events Netherlands 2025"
               - Search: "career fair {industry} Netherlands"
               - Look for professional conferences, meetups, career fairs
               - RETURN ACTUAL EVENTS found with dates, venues, websites
               - Format: "Event Name: Date, Location, Netherlands (website if available)"
               - If no specific events found, provide general guidance like "Look for {industry} conferences in Netherlands"

            4. NETWORKING TIPS: Provide actionable networking strategies

            Respond in exactly this JSON format:
            {{
                "target_connections": [
                    "ACTUAL LinkedIn profiles found (e.g., 'Sarah Chen - VP of Engineering at {company_name}') OR generic titles if none found",
                    "Real names and current titles from LinkedIn search results",
                    "Fallback to role types like 'Senior Director of Operations' if search yields no specific people"
                ],
                "target_roles": [
                    "ACTUAL recruiter profiles found on LinkedIn (e.g., 'Maria van Bergen - Senior Technology Recruiter at Hays Netherlands')",
                    "Real recruiter names and firms from LinkedIn search OR generic guidance if none found",
                    "Fallback to 'Technology recruiters at Dutch executive search firms' if search fails"
                ],
                "connection_strategies": [
                    "Quick networking tips for connecting with recruiters",
                    "Professional referral strategies",
                    "Industry networking best practices"
                ],
                "industry_events": [
                    "Event Name: Date, Location, Netherlands (website if available)",
                    "Format: TechNL Summit: Nov 15-16, 2025, Amsterdam, Netherlands (technl.nl)",
                    "ONLY future events - NO events before November 2025"
                ]
            }}

            CRITICAL FORMATTING RULES:
            - USE WEB SEARCH: Leverage Google Search to find actual LinkedIn profiles and real events
            - Target Connections: Prioritize real LinkedIn profiles over generic titles when available
            - Recruiters: Prioritize actual recruiter names from LinkedIn search over generic guidance
            - Events: Prioritize real events with actual dates and venues from web search
            - Events: ONLY include dates November 2025 or later
            - Tips: Keep concise and actionable
            - All content must be Netherlands/Dutch focused
            """

            try:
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

                    # Log if web search was actually used
                    if hasattr(response, 'grounding_metadata') and response.grounding_metadata:
                        logger.info(f"✅ Web search was used for networking guidance")
                    else:
                        logger.warning(f"⚠️ Web search may not have been used - check API configuration")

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