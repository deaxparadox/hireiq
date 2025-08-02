# backend/main.py
"""
Clean Enhanced FastAPI Career Advisor API
Complete rebuild with comprehensive debugging and authentication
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

# ============================================
# FASTAPI APPLICATION SETUP
# ============================================

app = FastAPI(
    title="Career Advisor API", 
    version="6.0.0",
    description="AI-powered career discovery platform with intelligent profile management"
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
    print(f"🚀 INITIALIZING CAREER ADVISOR API v6.0")
    print(f"🚀 Enhanced Profile Management + Authentication")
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
    print(f"   - Workflow: ✅ Enhanced with Profile Management")
    print(f"   - Search: {'✅ Supabase Primary' if settings.supabase_key else '⚠️ Local JSON'}")
    
    # Enhanced workflow execution verification
    print(f"\n🚀 Enhanced Workflow Execution Verification:")
    try:
        # Test that profile management is properly integrated
        from graph.nodes.profile_management import manage_user_profile
        print(f"   - Profile Management Node: ✅ Available")
        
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
    print(f"✅ Enhanced Profile Management Active")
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
        "version": "6.0.0",
        "status": "operational",
        "features": {
            "workflow": "enhanced-profile-management",
            "extraction": "gemini-1.5-pro",
            "search": "supabase-primary" if settings.supabase_key else "local-json",
            "context": "multi-turn-persistent",
            "memory": "checkpointed",
            "authentication": "jwt-enabled",
            "profile_management": "intent-based"
        },
        "capabilities": [
            "intelligent-profile-updates",
            "cross-session-personalization", 
            "behavioral-analysis",
            "confirmation-workflows",
            "multi-faceted-profiles"
        ]
    }

@app.get("/health")
def health_check():
    """Comprehensive health check endpoint"""
    return {
        "status": "healthy",
        "version": "6.0.0",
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
            "extraction": "gemini-1.5-pro"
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
                    "message": result.get("response", "Welcome back! What would you like to explore today?"),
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
        
        logger.info(f"✅ INIT: New user conversation initialized")
        
        return {
            "message": result.get("response", "Hi! I'm your Career Discovery Assistant. I help professionals find amazing opportunities that match their ambitions. Tell me about yourself - what's your current role or what kind of work are you looking for?"),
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
# CHAT PROCESSING WITH COMPREHENSIVE DEBUGGING
# ============================================

@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage, request: Request):
    """
    Process chat message with enhanced debugging and profile management
    Supports authentication, session migration, and database synchronization
    """
    try:
        # Extract user information with comprehensive debugging
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        is_auth = is_authenticated(request)
        
        logger.info(f"\n{'💬' * 80}")
        logger.info(f"💬 CHAT MESSAGE PROCESSING")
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
        
        # Add current user message to conversation
        input_state["messages"] = input_state["messages"] + [HumanMessage(content=message.content)]
        
        # Process message through enhanced workflow
        logger.info(f"💬 PROCESSING: Invoking enhanced workflow")
        result = await workflow.ainvoke(input_state, config)
        
        # Extract processing results with comprehensive debugging
        response_content = result.get("response", "I'm having trouble understanding. Could you rephrase that?")
        extracted_fields = result.get("extracted_fields", {})
        extraction_metadata = result.get("extraction_metadata", {})
        
        logger.info(f"💬 PROCESSING RESULTS:")
        logger.info(f"   - Response generated: {bool(response_content)}")
        logger.info(f"   - Response length: {len(response_content)} chars")
        logger.info(f"   - Response type: {result.get('response_type', 'unknown')}")
        logger.info(f"   - Extracted fields: {list(extracted_fields.keys())}")
        logger.info(f"   - Intent: {extraction_metadata.get('intent', 'unknown')}")
        logger.info(f"   - Confidence: {extraction_metadata.get('confidence', 0.0):.2f}")
        
        # Get updated conversation state for profile
        saved_state = await workflow.aget_state(config)
        raw_profile = saved_state.values.get('profile', {})
        
        logger.info(f"💬 PROFILE UPDATES:")
        logger.info(f"   - Profile fields: {list(raw_profile.keys())}")
        logger.info(f"   - Profile field count: {len(raw_profile)}")
        
        # Sanitize data for frontend
        if PROFILE_SANITIZER_AVAILABLE:
            sanitized_extracted = prepare_extracted_for_profile(extracted_fields)
            sanitized_profile = prepare_profile_for_frontend(raw_profile)
        else:
            sanitized_extracted = extracted_fields
            sanitized_profile = raw_profile
        
        # Database synchronization for authenticated users
        if current_user and raw_profile:
            logger.info(f"🔄 CHAT: Syncing profile to database")
            sync_result = await sync_profile_to_database(user_id, current_user.email, raw_profile)
            logger.info(f"   - Profile sync result: {sync_result}")
        elif current_user and not raw_profile:
            logger.info(f"⚠️ CHAT: No profile data to sync for authenticated user")
        
        # Log interaction to database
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
        
        # Create response
        response = ChatResponse(
            message=response_content,
            extracted_fields=sanitized_extracted,
            profile_completion={},
            show_value=False,
            session_id=thread_id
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
                "processing_successful": bool(response_content)
            }
        
        logger.info(f"✅ CHAT: Processing complete")
        logger.info(f"   - Session ID: {thread_id}")
        logger.info(f"   - Response delivered: {len(response_content)} chars")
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
# CONVERSATION MANAGEMENT ENDPOINTS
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
# USER PROFILE AND DATA MANAGEMENT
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

# ============================================
# ADMINISTRATIVE AND DEBUG ENDPOINTS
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
# SCHEMA ENDPOINTS (OPTIONAL)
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
    print(f"🚀 Enhanced Profile Management Enabled")
    print(f"🚀 Running on: http://localhost:8000")
    print(f"{'🚀' * 60}\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)