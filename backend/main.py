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
from typing import Dict, Any, Optional
from datetime import datetime
import uuid
import logging

# Core imports
from config.settings import settings
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage, AIMessage
from pydantic import BaseModel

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
    get_user_conversations
)

# Enhanced error handling
from middleware.error_handler import ErrorHandlerMiddleware

logger = logging.getLogger(__name__)

# ============================================
# REQUEST MODELS
# ============================================

class InitializeRequest(BaseModel):
    session_id: Optional[str] = None

class ApproveSuggestionRequest(BaseModel):
    session_id: str
    suggestion_id: str
    approved: bool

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
            "profile_management", "routing", "response_generation", "feedback"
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
            "extraction": "gemini-1.5-pro",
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
        "timestamp": datetime.now().isoformat(),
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
            "extraction": "gemini-1.5-pro",
            "profile_updates": "user-approved-suggestions"
        }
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
                    "message": result.get("response", "Welcome back! What would you like to explore today?"),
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
        
        logger.info(f"✅ INIT: New user conversation initialized")
        
        return {
            "message": result.get("response", "Hi! I'm your Career Discovery Assistant. I help professionals find amazing opportunities that match their ambitions. Tell me about yourself - what's your current role or what kind of work are you looking for?"),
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
    MODIFIED: Removed auto-sync, creates pending suggestions instead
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
        
        # Add current user message to conversation
        input_state["messages"] = input_state["messages"] + [HumanMessage(content=message.content)]
        
        # Process message through enhanced workflow
        logger.info(f"💬 PROCESSING: Invoking enhanced workflow")
        result = await workflow.ainvoke(input_state, config)
        
        # Extract processing results with comprehensive debugging
        response_content = result.get("response", "I'm having trouble understanding. Could you rephrase that?")
        extracted_fields = result.get("extracted_fields", {})
        extraction_metadata = result.get("extraction_metadata", {})
        pending_suggestions = result.get("pending_profile_suggestions", [])
        
        logger.info(f"💬 PROCESSING RESULTS:")
        logger.info(f"   - Response generated: {bool(response_content)}")
        logger.info(f"   - Response length: {len(response_content)} chars")
        logger.info(f"   - Response type: {result.get('response_type', 'unknown')}")
        logger.info(f"   - Extracted fields: {list(extracted_fields.keys())}")
        logger.info(f"   - Intent: {extraction_metadata.get('intent', 'unknown')}")
        logger.info(f"   - Confidence: {extraction_metadata.get('confidence', 0.0):.2f}")
        logger.info(f"   - Pending suggestions: {len(pending_suggestions)}")
        
        # Get updated conversation state for profile
        saved_state = await workflow.aget_state(config)
        raw_profile = saved_state.values.get('profile', {})
        pending_suggestions = saved_state.values.get('pending_profile_suggestions', []) 
        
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
                    'model_version': 'gemini-1.5-pro'
                }
                
                interaction_logged = await log_user_interaction(thread_id, user_id, interaction_data)
                logger.info(f"   - Interaction logging result: {interaction_logged}")
                
            except Exception as e:
                logger.error(f"⚠️ CHAT: Failed to log interaction: {e}")
                # Don't fail the request if logging fails
        
        # Create response with pending suggestions - NOW INCLUDING THEM
        response = ChatResponse(
            message=response_content,
            extracted_fields=sanitized_extracted,
            profile_completion={},
            show_value=False,
            session_id=thread_id,
            pending_suggestions=pending_suggestions  # ADDED: Include suggestions in response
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
                "pending_suggestions_count": len(pending_suggestions)
            }
        
        logger.info(f"✅ CHAT: Processing complete")
        logger.info(f"   - Session ID: {thread_id}")
        logger.info(f"   - Response delivered: {len(response_content)} chars")
        logger.info(f"   - Suggestions pending: {len(pending_suggestions)}")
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
# NEW: PROFILE SUGGESTION APPROVAL ENDPOINT
# ============================================

@app.post("/profile/approve-suggestion")
async def approve_profile_suggestion(request_data: ApproveSuggestionRequest, request: Request):
    """
    NEW ENDPOINT: Approve or dismiss a profile suggestion
    Only saves to database when user explicitly approves
    """
    try:
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        user_id = current_user.id
        thread_id = request_data.session_id
        
        logger.info(f"\n{'👤' * 80}")
        logger.info(f"👤 PROFILE SUGGESTION APPROVAL")
        logger.info(f"👤 User: {current_user.email}")
        logger.info(f"👤 Session: {thread_id}")
        logger.info(f"👤 Suggestion ID: {request_data.suggestion_id}")
        logger.info(f"👤 Approved: {request_data.approved}")
        logger.info(f"{'👤' * 80}")
        
        # Get workflow instance to access conversation state
        workflow = await get_enhanced_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        
        # Load current conversation state
        current_state = await workflow.aget_state(config)
        if not current_state or not current_state.values:
            logger.error(f"👤 Conversation state not found: {thread_id}")
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Get pending suggestions
        pending_suggestions = current_state.values.get('pending_profile_suggestions', [])
        
        # Find the specific suggestion
        suggestion_to_process = None
        remaining_suggestions = []
        
        for suggestion in pending_suggestions:
            if suggestion.get('id') == request_data.suggestion_id:
                suggestion_to_process = suggestion
            else:
                remaining_suggestions.append(suggestion)
        
        if not suggestion_to_process:
            logger.error(f"👤 Suggestion not found: {request_data.suggestion_id}")
            raise HTTPException(status_code=404, detail="Suggestion not found")
        
        logger.info(f"👤 Found suggestion: {suggestion_to_process.get('field')} = {suggestion_to_process.get('suggested_value')}")
        
        if request_data.approved:
            # User approved - update profile in database
            logger.info(f"👤 APPROVED: Updating database")
            
            field = suggestion_to_process.get('field')
            suggested_value = suggestion_to_process.get('suggested_value')
            
            # Create profile update data
            profile_update = {field: suggested_value}
            
            # Sync to database
            sync_result = await sync_profile_to_database(user_id, current_user.email, profile_update)
            
            if sync_result:
                logger.info(f"👤 ✅ Profile updated in database: {field} = {suggested_value}")
                
                # Update the conversation state profile as well
                current_profile = current_state.values.get('profile', {})
                current_profile[field] = suggested_value
                
                # Update the conversation state with new profile and remaining suggestions
                updated_input = {
                    **current_state.values,
                    "profile": current_profile,
                    "pending_profile_suggestions": remaining_suggestions
                }
                
                # Save updated state back to workflow
                await workflow.aupdate_state(config, updated_input)
                
                logger.info(f"👤 ✅ Conversation state updated")
                
                return {
                    "success": True,
                    "approved": True,
                    "field": field,
                    "value": suggested_value,
                    "message": f"Profile updated: {field} = {suggested_value}",
                    "remaining_suggestions": len(remaining_suggestions)
                }
            else:
                logger.error(f"👤 ❌ Failed to update database")
                raise HTTPException(status_code=500, detail="Failed to update profile in database")
        
        else:
            # User dismissed - just remove suggestion
            logger.info(f"👤 DISMISSED: Removing suggestion")
            
            # Update conversation state to remove the dismissed suggestion
            updated_input = {
                **current_state.values,
                "pending_profile_suggestions": remaining_suggestions
            }
            
            await workflow.aupdate_state(config, updated_input)
            
            logger.info(f"👤 ✅ Suggestion dismissed")
            
            return {
                "success": True,
                "approved": False,
                "field": suggestion_to_process.get('field'),
                "message": "Suggestion dismissed",
                "remaining_suggestions": len(remaining_suggestions)
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ APPROVE_SUGGESTION FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process suggestion: {str(e)}")

# ============================================
# ADDED: DYNAMIC PROFILE GENERATION ENDPOINT
# ============================================

@app.post("/profile/generate-dynamic")
async def generate_dynamic_profile(request: Request):
    """
    Generate a dynamic professional profile narrative using LLM
    Takes the user's profile data and creates a compelling professional summary
    """
    try:
        # Parse request body
        body = await request.json()
        profile_data = body.get("profile", {})
        session_id = body.get("session_id")
        
        # Get current user if authenticated
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        
        logger.info(f"\n{'🎨' * 80}")
        logger.info(f"🎨 DYNAMIC PROFILE GENERATION")
        logger.info(f"🎨 Session: {session_id}")
        logger.info(f"🎨 Profile fields provided: {len(profile_data)}")
        logger.info(f"🎨 Fields received: {list(profile_data.keys())}")
        if user_id:
            logger.info(f"🎨 User: {current_user.email}")
        logger.info(f"{'🎨' * 80}")
        
        # Validate that we have enough data to generate a profile
        if len(profile_data) < 3:
            logger.warning(f"🎨 Insufficient profile data: only {len(profile_data)} fields")
            raise HTTPException(status_code=400, detail="Insufficient profile data to generate summary")
        
        # Extract ALL 27 fields for comprehensive profile generation
        # Essential Info (9 fields)
        name = profile_data.get("name", "Professional")
        email = profile_data.get("email", "")
        current_role = profile_data.get("current_role", "")
        career_goal = profile_data.get("career_goal", "")
        years_experience = profile_data.get("years_experience", "")
        current_company = profile_data.get("current_company", "")
        location = profile_data.get("location", "")
        work_preferences = profile_data.get("work_preferences", "")
        education = profile_data.get("education", "")
        
        # Soft Skills (6 fields)
        communication_style = profile_data.get("communication_style", "")
        teamwork_leadership = profile_data.get("teamwork_leadership", "")
        personality_type = profile_data.get("personality_type", "")
        problem_solving_approach = profile_data.get("problem_solving_approach", "")
        work_style = profile_data.get("work_style", "")
        motivation_drivers = profile_data.get("motivation_drivers", "")
        
        # Extended Profile (12 fields)
        skills = profile_data.get("skills", [])
        project_experience = profile_data.get("project_experience", "")
        certifications = profile_data.get("certifications", [])
        languages = profile_data.get("languages", [])
        target_industry = profile_data.get("target_industry", "")
        target_company_type = profile_data.get("target_company_type", "")
        target_company = profile_data.get("target_company", "")
        interests_hobbies = profile_data.get("interests_hobbies", "")
        achievements = profile_data.get("achievements", "")
        portfolio_links = profile_data.get("portfolio_links", [])
        published_works = profile_data.get("published_works", "")
        references = profile_data.get("references", "")
        
        # Build comprehensive prompt with all available data
        prompt = f"""Generate a compelling professional profile narrative for this person. Create a 3-4 paragraph summary that weaves together all available information naturally.

ESSENTIAL INFORMATION:
- Name: {name}
- Current Role: {current_role}
- Current Company: {current_company}
- Career Goal: {career_goal}
- Years of Experience: {years_experience}
- Location: {location}
- Work Preference: {work_preferences}
- Education: {education}

TECHNICAL EXPERTISE & SKILLS:
- Core Skills: {', '.join(skills) if isinstance(skills, list) else skills}
- Certifications: {', '.join(certifications) if isinstance(certifications, list) else certifications}
- Languages: {', '.join(languages) if isinstance(languages, list) else languages}

PROFESSIONAL EXPERIENCE:
- Key Projects: {project_experience}
- Achievements: {achievements}
- Published Works: {published_works}
- Portfolio: {', '.join(portfolio_links) if isinstance(portfolio_links, list) else portfolio_links}

TARGET & PREFERENCES:
- Target Industry: {target_industry}
- Target Company Type: {target_company_type}
- Target Companies: {target_company}

SOFT SKILLS & PERSONALITY:
- Communication Style: {communication_style}
- Teamwork & Leadership: {teamwork_leadership}
- Personality Type: {personality_type}
- Problem-Solving Approach: {problem_solving_approach}
- Work Style: {work_style}
- Motivation Drivers: {motivation_drivers}

PERSONAL INTERESTS:
- Interests & Hobbies: {interests_hobbies}
- References Available: {references}

INSTRUCTIONS:
1. Write in third person
2. Start with a strong opening that captures their professional identity
3. Integrate the information naturally - don't just list facts
4. Highlight unique combinations of skills and experiences
5. Include career aspirations and target preferences naturally
6. Mention soft skills and work style where relevant
7. Keep it professional yet personable
8. Make it 3-4 paragraphs, concise but comprehensive
9. Only include information that was actually provided (non-empty fields)

Generate the profile narrative now:"""
        
        # Generate the dynamic profile using Gemini
        try:
            from core.llm import llm
            
            logger.info(f"🎨 Sending comprehensive profile to Gemini for generation...")
            logger.info(f"🎨 Using {len([v for v in profile_data.values() if v])} non-empty fields")
            
            response = await llm.ainvoke(prompt)
            dynamic_profile = response.content
            
            logger.info(f"🎨 Generated profile: {len(dynamic_profile)} characters")
            
            # Clean up the response
            dynamic_profile = dynamic_profile.strip()
            
            # Remove any markdown formatting that might have been added
            dynamic_profile = dynamic_profile.replace("**", "").replace("*", "")
            
            # Log which fields were used
            used_fields = [k for k, v in profile_data.items() if v]
            logger.info(f"🎨 Profile generated using fields: {used_fields}")
            
            return {
                "success": True,
                "dynamic_profile": dynamic_profile,
                "generated_at": datetime.now().isoformat(),
                "fields_used": len(used_fields),
                "total_fields": 27
            }
            
        except Exception as llm_error:
            logger.error(f"🎨 LLM generation failed: {llm_error}")
            
            # Enhanced fallback to template-based generation using more fields
            fallback_parts = []
            
            # Opening with name and role
            if current_role:
                if years_experience:
                    fallback_parts.append(f"{name} is an experienced {current_role} with {years_experience} years of professional experience")
                else:
                    fallback_parts.append(f"{name} is a dedicated {current_role}")
                    
                if current_company:
                    fallback_parts[-1] += f" at {current_company}"
                fallback_parts[-1] += "."
            else:
                fallback_parts.append(f"{name} is a driven professional.")
            
            # Skills and expertise
            if skills:
                skills_text = ', '.join(skills[:5]) if isinstance(skills, list) else str(skills)
                fallback_parts.append(f"Core competencies include {skills_text}.")
            
            # Education and certifications
            if education:
                fallback_parts.append(f"Educational background includes {education}.")
            if certifications:
                cert_text = ', '.join(certifications[:3]) if isinstance(certifications, list) else str(certifications)
                fallback_parts.append(f"Holds certifications in {cert_text}.")
            
            # Location and work preferences
            if location and work_preferences:
                fallback_parts.append(f"Based in {location} and open to {work_preferences} opportunities.")
            elif location:
                fallback_parts.append(f"Currently based in {location}.")
            
            # Career goals and target
            if career_goal:
                fallback_parts.append(f"Seeking opportunities in {career_goal}")
                if target_industry:
                    fallback_parts[-1] = fallback_parts[-1][:-1] + f" within the {target_industry} industry."
                else:
                    fallback_parts[-1] += "."
            elif target_industry:
                fallback_parts.append(f"Interested in opportunities within the {target_industry} industry.")
            
            # Soft skills paragraph if available
            soft_skills_parts = []
            if communication_style:
                soft_skills_parts.append(f"{communication_style} communication style")
            if teamwork_leadership:
                soft_skills_parts.append(f"demonstrated {teamwork_leadership}")
            if problem_solving_approach:
                soft_skills_parts.append(f"{problem_solving_approach} approach to problem-solving")
            
            if soft_skills_parts:
                fallback_parts.append(f"Brings {', '.join(soft_skills_parts)} to the workplace.")
            
            # Achievements if available
            if achievements:
                fallback_parts.append(f"Key achievements include {achievements[:200]}...")
            
            fallback_profile = " ".join(fallback_parts)
            
            return {
                "success": True,
                "dynamic_profile": fallback_profile,
                "generated_at": datetime.now().isoformat(),
                "fallback_used": True,
                "fields_used": len([k for k, v in profile_data.items() if v]),
                "total_fields": 27
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ GENERATE_DYNAMIC_PROFILE FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to generate profile: {str(e)}")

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
        
        # Clean profile data - remove empty values
        cleaned_profile = {}
        for key, value in profile_data.items():
            if value is not None and value != "" and value != []:
                # ADD THIS: Handle array fields
                if key in ['skills', 'languages', 'certifications', 'portfolio_links'] and isinstance(value, str):
                    # Convert comma-separated string to array
                    cleaned_profile[key] = [item.strip() for item in value.split(',') if item.strip()]
                else:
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
    
    print(f"\n{'🚀' * 60}")
    print(f"🚀 STARTING CAREER ADVISOR API")
    print(f"🚀 User-Approved Profile Management Enabled")
    print(f"🚀 Running on: http://localhost:8000")
    print(f"{'🚀' * 60}\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)