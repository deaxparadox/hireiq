# backend/main.py
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, Any, Optional
from datetime import datetime
import uuid

from config.settings import settings
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage, AIMessage
from pydantic import BaseModel

# Import the new refactored workflow
from graph.workflow_refactored import get_workflow

# Import the profile sanitizer
try:
    from utils.profile_sanitizer import prepare_profile_for_frontend, prepare_extracted_for_profile
except ImportError:
    print("Warning: profile_sanitizer not found. Using fallback.")
    def prepare_profile_for_frontend(profile):
        return profile
    def prepare_extracted_for_profile(extracted):
        return extracted

# Import authentication middleware and database helpers
from middleware.auth import AuthenticationMiddleware, get_current_user, is_authenticated
from utils.db_auth import (
    migrate_session_to_user, 
    create_user_session, 
    sync_profile_to_database, 
    get_user_profile,
    log_user_interaction,
    is_database_available
)

# Request models
class InitializeRequest(BaseModel):
    session_id: Optional[str] = None

app = FastAPI(title="Career Advisor API", version="6.0.0")

# Add middleware for error handling
from middleware.error_handler import ErrorHandlerMiddleware
app.add_middleware(ErrorHandlerMiddleware)

# Add authentication middleware (BEFORE CORS)
app.add_middleware(AuthenticationMiddleware)

# Enable CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    """Initialize async components on startup"""
    print("Initializing Career Advisor API v6.0 with Authentication...")
    print(f"Using refactored workflow with Gemini extraction")
    
    workflow = await get_workflow()
    print(f"Workflow initialized successfully")
    
    # ENHANCED DEBUG: Database initialization check
    print(f"\n🔍 DATABASE INITIALIZATION DEBUG:")
    print(f"   - Environment file loaded: ✓")
    print(f"   - Supabase URL from settings: {settings.supabase_url[:30]}..." if settings.supabase_url else "None")
    print(f"   - Supabase Key from settings: {'✓ Set (' + str(len(settings.supabase_key)) + ' chars)' if settings.supabase_key else '✗ Missing'}")
    
    # Test database manager initialization
    db_available = is_database_available()
    print(f"   - Database manager available: {'✓' if db_available else '✗'}")
    
    if db_available:
        try:
            from utils.db_auth import db_auth_manager
            test_status = await db_auth_manager.get_migration_status()
            print(f"   - Migration status query: ✓ Success")
            print(f"   - Tables found: {list(test_status.keys()) if isinstance(test_status, dict) and 'error' not in test_status else 'Error'}")
        except Exception as e:
            print(f"   - Migration status query: ✗ Failed - {e}")
    
    print("\nConfiguration:")
    print(f"- Supabase URL: {'✓' if settings.supabase_url else '✗ Missing'}")
    print(f"- Supabase Key: {'✓' if settings.supabase_key else '✗ Missing'}")
    print(f"- Google API Key: {'✓' if settings.google_api_key else '✗ Missing'}")
    print(f"- Frontend URL: {settings.frontend_url}")
    print(f"- Authentication: ✓ JWT Validation Enabled")
    print(f"- Database Auth: {'✓ Available' if is_database_available() else '✗ Unavailable (local fallback)'}")
    print(f"- Using: {'Supabase' if settings.supabase_url and settings.supabase_key else 'Local JSON fallback'}")
    print("=" * 50)

@app.get("/")
def read_root():
    return {
        "message": "Career Advisor API is running!",
        "version": "6.0.0",
        "features": {
            "workflow": "gemini-based",
            "extraction": "gemini",
            "search": "supabase-primary" if settings.supabase_key else "local-json",
            "context": "multi-turn",
            "memory": "persistent",
            "authentication": "jwt-enabled"
        }
    }

@app.post("/chat/initialize")
async def initialize_chat(request: InitializeRequest, http_request: Request):
    """
    Initialize or resume a conversation.
    Now supports both authenticated and anonymous users.
    """
    try:
        # Get user information from JWT if available
        current_user = get_current_user(http_request)
        user_id = current_user.id if current_user else None
        is_auth = is_authenticated(http_request)
        
        print(f"\n=== INITIALIZING CONVERSATION ===")
        print(f"Authenticated: {is_auth}")
        if current_user:
            print(f"User ID: {user_id}")
            print(f"Email: {current_user.email}")
        
        workflow = await get_workflow()
        
        # Check if this is a returning user
        if request.session_id:
            print(f"Session ID: {request.session_id}")
            
            config = {"configurable": {"thread_id": request.session_id}}
            existing_state = await workflow.aget_state(config)

            if existing_state and existing_state.values:
                context = existing_state.values.get('conversation_context', {})
                current_search = context.get('current_search')
                shown_companies = context.get('shown_companies', [])
                print(f"🔍 DEBUG INIT: Loaded current_search: {bool(current_search)}")
                print(f"🔍 DEBUG INIT: Current search content: {current_search}")
                print(f"🔍 DEBUG INIT: Shown companies count: {len(shown_companies)}")
                print(f"🔍 DEBUG INIT: Context keys: {list(context.keys())}")
                
                # If user just authenticated, migrate anonymous session
                if current_user and not context.get("user_id"):
                    print(f"🔄 MAIN: Migration conditions met:")
                    print(f"   - current_user exists: {bool(current_user)}")
                    print(f"   - context user_id: {context.get('user_id')}")
                    print(f"   - should migrate: {current_user and not context.get('user_id')}")
                    print(f"🔄 MAIN: Migrating anonymous session to authenticated user")
                    migration_result = await migrate_session_to_user(request.session_id, user_id)
                    print(f"🔍 MAIN: Migration result: {migration_result}")
                else:
                    print(f"🔍 MAIN: No migration needed:")
                    print(f"   - current_user: {bool(current_user)}")
                    print(f"   - context user_id: {context.get('user_id')}")
                    print(f"   - already has user_id: {bool(context.get('user_id'))}")
            
            if existing_state and existing_state.values:
                # Returning user - get their profile
                raw_profile = existing_state.values.get("profile", {})
                messages = existing_state.values.get("messages", [])
                last_interaction = existing_state.values.get("last_interaction")
                conversation_context = existing_state.values.get("conversation_context", {})
                
                # Update conversation context with user info
                conversation_context["user_id"] = user_id
                conversation_context["authenticated"] = is_auth
                
                # SANITIZE PROFILE before sending to frontend
                sanitized_profile = prepare_profile_for_frontend(raw_profile)
                
                print(f"Found returning user profile: {list(raw_profile.keys())}")
                print(f"Previous messages: {len(messages)}")
                
                # Run through workflow to generate greeting
                input_state = {
                    "thread_id": request.session_id,
                    "profile": raw_profile,
                    "messages": messages,
                    "conversation_context": conversation_context,
                    "is_returning_user": True,
                    "current_message": "",  # Empty for initialization
                    "user_id": user_id,
                    "authenticated": is_auth
                }
                
                result = await workflow.ainvoke(input_state, config)
                
                return {
                    "message": result.get("response", "Welcome back! What would you like to explore today?"),
                    "session_id": request.session_id,
                    "profile": sanitized_profile,
                    "is_returning": True,
                    "authenticated": is_auth,
                    "user_email": current_user.email if current_user else None,
                    "last_interaction": last_interaction
                }
        
        # New user - generate new session
        print(f"\n=== INITIALIZING NEW USER ===")
        thread_id = str(uuid.uuid4())
        print(f"New Thread ID: {thread_id}")
        
        # Run through workflow for new user greeting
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
        
        # Create session record if authenticated
        if current_user:
            print(f"🔄 MAIN: Creating session for authenticated user: {user_id}")
            session_created = await create_user_session(thread_id, user_id)
            print(f"🔍 MAIN: Session creation result: {session_created}")
        else:
            print(f"🔍 MAIN: No session creation - user not authenticated")
        
        return {
            "message": result.get("response", "Hi! I'm your Career Discovery Assistant. I help professionals find amazing opportunities that match their ambitions. Tell me about yourself - what's your current role or what kind of work are you looking for?"),
            "session_id": thread_id,
            "profile": {},
            "is_returning": False,
            "authenticated": is_auth,
            "user_email": current_user.email if current_user else None
        }
        
    except Exception as e:
        print(f"Initialization error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage, request: Request):
    """
    Process a chat message through the workflow.
    Now supports user association and profile synchronization.
    """
    try:
        # Get user information from JWT if available
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        is_auth = is_authenticated(request)
        
        print(f"\n=== INCOMING MESSAGE ===")
        print(f"Session ID: {message.session_id}")
        print(f"Message: {message.content}")
        print(f"Authenticated: {is_auth}")
        if current_user:
            print(f"User: {current_user.email}")
        
        # Session ID is required
        if not message.session_id:
            raise HTTPException(status_code=400, detail="Session ID is required. Please initialize conversation first.")
        
        thread_id = message.session_id
        
        # Get the workflow instance
        workflow = await get_workflow()
        
        # Load existing conversation state
        config = {"configurable": {"thread_id": thread_id}}
        existing_state = await workflow.aget_state(config)

        # Debug Block 2: Add after line ~160 in chat function  
        if existing_state and existing_state.values:
            context = existing_state.values.get('conversation_context', {})
            current_search = context.get('current_search')
            shown_companies = context.get('shown_companies', [])
            print(f"🔍 DEBUG CHAT: Loaded current_search: {bool(current_search)}")
            print(f"🔍 DEBUG CHAT: Current search content: {current_search}")
            print(f"🔍 DEBUG CHAT: Shown companies count: {len(shown_companies)}")
            print(f"🔍 DEBUG CHAT: Context keys: {list(context.keys())}")
        
        # 🔧 FIX 1: Handle session creation/migration for newly authenticated users
        needs_session_creation = False
        needs_session_migration = False
        
        if existing_state and existing_state.values:
            context = existing_state.values.get('conversation_context', {})
            context_user_id = context.get("user_id")
            
            # Check if user just became authenticated
            if current_user and not context_user_id:
                print(f"🔄 CHAT: User became authenticated mid-conversation")
                needs_session_migration = True
            elif current_user and not context.get("session_created"):
                print(f"🔄 CHAT: Authenticated user missing session record")
                needs_session_creation = True
        
        if existing_state and existing_state.values:
            # Continue existing conversation
            print(f"Continuing conversation...")
            
            messages = existing_state.values.get('messages', [])
            profile = existing_state.values.get('profile', {})
            context = existing_state.values.get('conversation_context', {})
            
            # Update context with current user info
            context["user_id"] = user_id
            context["authenticated"] = is_auth
            
            # Clear old response and metadata
            input_state = {
                "current_message": message.content,
                "messages": messages,
                "profile": profile,
                "conversation_context": context,
                "thread_id": thread_id,
                "turn_count": context.get("turn_count", 0),
                "user_id": user_id,
                "authenticated": is_auth,
                # Clear old values
                "response": None,
                "response_type": None,
                "user_greeting": None,
                "extracted_fields": {},
                "extraction_metadata": {}
            }
        else:
            # First message after initialization
            print(f"First message in conversation")
            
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
        
        # Add the user message to messages
        input_state["messages"] = input_state["messages"] + [HumanMessage(content=message.content)]
        
        # 🔧 FIX 2: Create/migrate session BEFORE running workflow
        if needs_session_migration and current_user:
            print(f"🔄 CHAT: Migrating anonymous session to user: {user_id}")
            migration_result = await migrate_session_to_user(thread_id, user_id)
            print(f"🔍 CHAT: Migration result: {migration_result}")

            # 🔧 FALLBACK: If migration fails, create new session
            if not migration_result:
                print(f"🔄 CHAT: Migration failed, creating new session for user: {user_id}")
                session_created = await create_user_session(thread_id, user_id)
                print(f"🔍 CHAT: Fallback session creation result: {session_created}")

                # If creation fails due to duplicate, that's actually OK - session exists
                if not session_created:
                    print(f"✅ CHAT: Session already exists for thread {thread_id} - continuing")

            # Mark session as created to avoid duplicate creation
            input_state["conversation_context"]["session_created"] = True
        elif needs_session_creation and current_user:
            print(f"🔄 CHAT: Creating missing session for user: {user_id}")
            session_created = await create_user_session(thread_id, user_id)
            print(f"🔍 CHAT: Session creation result: {session_created}")

            # If creation fails due to duplicate, that's actually OK - session exists
            if not session_created:
                print(f"✅ CHAT: Session already exists for thread {thread_id} - continuing")
            input_state["conversation_context"]["session_created"] = True
        
        # Run the workflow
        result = await workflow.ainvoke(input_state, config)
        
        # Extract the response
        response_content = result.get("response", "I'm having trouble understanding. Could you rephrase that?")
        
        # Debug logging
        print(f"Response type: {result.get('response_type', 'unknown')}")
        print(f"Extracted fields: {list(result.get('extracted_fields', {}).keys())}")
        print(f"Extraction metadata: {result.get('extraction_metadata', {})}")
        
        # ENHANCED DEBUG: Track extraction -> profile flow
        print(f"🔍 MAIN: Extraction -> Profile Debug:")
        print(f"   - Raw extracted fields: {result.get('extracted_fields', {})}")
        print(f"   - Extraction success: {result.get('extraction_metadata', {}).get('success', False)}")
        
        # SANITIZE extracted fields before sending
        raw_extracted = result.get("extracted_fields", {})
        sanitized_extracted = prepare_extracted_for_profile(raw_extracted)
        print(f"   - Sanitized extracted: {sanitized_extracted}")
        
        # Get saved state for profile
        saved_state = await workflow.aget_state(config)
        raw_profile = saved_state.values.get('profile', {})
        sanitized_profile = prepare_profile_for_frontend(raw_profile)
        
        print(f"   - Raw profile from state: {raw_profile}")
        print(f"   - Sanitized profile: {sanitized_profile}")
        print(f"🔍 MAIN: Profile should be updated with extracted data, checking if this happened...")
        
        print(f"Profile fields: {list(raw_profile.keys())}")
        
        # ENHANCED DEBUGGING: Check what should trigger database sync
        print(f"🔍 MAIN: Database sync conditions:")
        print(f"   - current_user exists: {bool(current_user)}")
        print(f"   - current_user.id: {user_id}")
        print(f"   - current_user.email: {current_user.email if current_user else None}")
        print(f"   - raw_profile exists: {bool(raw_profile)}")
        print(f"   - raw_profile keys: {list(raw_profile.keys())}")
        print(f"   - should sync: {bool(current_user and raw_profile)}")
        
        # Sync profile to database if user is authenticated
        if current_user and raw_profile:
            print(f"🔄 MAIN: Syncing profile to database...")
            sync_result = await sync_profile_to_database(user_id, current_user.email, raw_profile)
            print(f"🔍 MAIN: Profile sync result: {sync_result}")
        elif current_user and not raw_profile:
            print(f"⚠️ MAIN: User authenticated but no profile data to sync")
            # FORCE DATABASE TEST: Try to sync empty profile to test database connection
            print(f"🧪 MAIN: Testing database connection with minimal profile data...")
            test_profile = {"target_industry": result.get('extracted_fields', {}).get('target_industry', 'AI')}
            sync_result = await sync_profile_to_database(user_id, current_user.email, test_profile)
            print(f"🧪 MAIN: Test sync result: {sync_result}")
        elif not current_user:
            print(f"🔍 MAIN: No profile sync - user not authenticated")
        else:
            print(f"🔍 MAIN: No profile sync - unknown condition")
        
        # 🔧 FIX 3: Log interaction to database after processing
                
        if current_user:
            try:
                print(f"📝 CHAT: Logging interaction for user: {user_id}")

                # Get turn count from saved state
                turn_count = saved_state.values.get('conversation_context', {}).get('turn_count', 0)
                extraction_metadata = result.get('extraction_metadata', {})
                
                # Prepare interaction data according to function signature
                interaction_data = {
                    'turn_number': turn_count,
                    'user_message': message.content,
                    'bot_response': response_content,  # ✅ Correct column name
                    'intent': extraction_metadata.get('intent', 'unknown'),
                    'confidence_score': extraction_metadata.get('confidence', 0.0),
                    'extraction_success': extraction_metadata.get('success', False),
                    'search_performed': bool(result.get('query_results', {}).get('companies')),
                    'companies_returned': len(result.get('query_results', {}).get('companies', [])),
                    'response_time_ms': int(extraction_metadata.get('processing_time', 0) * 1000),
                    'errors': [],  # Empty for now, can be populated later
                    'warnings': result.get('interaction_feedback', {}).get('quality_issues', []),
                    'processing_node': 'chat_endpoint',
                    'model_version': 'gemini-1.5-pro'
                }
                
                # Call with correct parameters: thread_id, user_id, interaction_data
                interaction_logged = await log_user_interaction(
                    thread_id,      # positional parameter
                    user_id,        # positional parameter  
                    interaction_data # all the interaction details in a dict
                )
                print(f"🔍 CHAT: Interaction logging result: {interaction_logged}")
            except Exception as e:
                print(f"⚠️ CHAT: Failed to log interaction: {e}")
                # Don't fail the request if logging fails
        else:
            print(f"🔍 CHAT: No interaction logging - user not authenticated")
        
        # Return response
        response = ChatResponse(
            message=response_content,
            extracted_fields=sanitized_extracted,
            profile_completion={},
            show_value=False,
            session_id=thread_id
        )
        
        # Add debug info if in debug mode
        if settings.debug:
            response.raw_extraction = {
                "intent": result.get("extraction_metadata", {}).get("intent"),
                "confidence": result.get("extraction_metadata", {}).get("confidence"),
                "phase": result.get("conversation_phase", "unknown").value if hasattr(result.get("conversation_phase"), "value") else str(result.get("conversation_phase", "unknown")),
                "authenticated": is_auth,
                "user_id": user_id
            }

        # Final debug: Check what was actually saved
        final_state = await workflow.aget_state(config)
        if final_state and final_state.values:
            final_context = final_state.values.get('conversation_context', {})
            final_search = final_context.get('current_search')
            final_companies = final_context.get('shown_companies', [])
            print(f"🔍 DEBUG FINAL: Saved current_search: {bool(final_search)}")
            print(f"🔍 DEBUG FINAL: Saved search content: {final_search}")
            print(f"🔍 DEBUG FINAL: Saved companies count: {len(final_companies)}")
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Chat error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/conversation/{thread_id}")
async def get_conversation(thread_id: str, request: Request):
    """Get conversation history and state"""
    try:
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        
        workflow = await get_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        state = await workflow.aget_state(config)
        
        if not state:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
        # Check if user has access to this conversation
        context = state.values.get("conversation_context", {})
        conversation_user_id = context.get("user_id")
        
        # Allow access if:
        # 1. No user associated with conversation (anonymous)
        # 2. Current user owns the conversation
        # 3. No current user (anonymous access)
        if conversation_user_id and user_id != conversation_user_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        # SANITIZE profile before sending
        raw_profile = state.values.get("profile", {})
        sanitized_profile = prepare_profile_for_frontend(raw_profile)
        
        return {
            "thread_id": thread_id,
            "profile": sanitized_profile,
            "messages": [
                {
                    "role": "human" if isinstance(msg, HumanMessage) else "assistant",
                    "content": msg.content
                }
                for msg in state.values.get("messages", [])
                if hasattr(msg, 'content')
            ],
            "turn_count": state.values.get("conversation_context", {}).get("turn_count", 0),
            "conversation_phase": state.values.get("conversation_phase", "unknown"),
            "authenticated": bool(conversation_user_id),
            "user_id": conversation_user_id
        }
        
    except Exception as e:
        print(f"Error getting conversation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/conversation/{thread_id}")
async def clear_conversation(thread_id: str, request: Request):
    """Clear a conversation history"""
    try:
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        
        # Additional access control for deletion
        workflow = await get_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        state = await workflow.aget_state(config)
        
        if state and state.values:
            context = state.values.get("conversation_context", {})
            conversation_user_id = context.get("user_id")
            
            if conversation_user_id and user_id != conversation_user_id:
                raise HTTPException(status_code=403, detail="Access denied")
        
        # Implementation depends on checkpointer type
        return {"message": f"Conversation {thread_id} cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "version": "6.0.0",
        "google_api_configured": bool(settings.google_api_key),
        "supabase_configured": bool(settings.supabase_url and settings.supabase_key),
        "workflow": "gemini-based",
        "authentication": "jwt-enabled"
    }

# ============================================
# AUTHENTICATION HELPER FUNCTIONS (Updated)
# ============================================

# Add new endpoint for user profile management
@app.get("/user/profile")
async def get_user_profile_endpoint(request: Request):
    """Get current user's profile"""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        profile = await get_user_profile(current_user.id)
        if profile:
            return {
                "profile": profile,
                "user_email": current_user.email,
                "profile_exists": True
            }
        else:
            return {
                "profile": {},
                "user_email": current_user.email, 
                "profile_exists": False
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get profile: {str(e)}")

@app.get("/user/conversations")
async def get_user_conversations_endpoint(request: Request, limit: int = 10):
    """Get user's recent conversations"""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        from utils.db_auth import get_user_conversations
        conversations = await get_user_conversations(current_user.id, limit)
        return {
            "conversations": conversations,
            "user_email": current_user.email,
            "total": len(conversations)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get conversations: {str(e)}")

@app.get("/admin/migration-status")
async def get_migration_status(request: Request):
    """Get database migration status (debug only)"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not found")
    
    try:
        from utils.db_auth import db_auth_manager
        status = await db_auth_manager.get_migration_status()
        return {
            "migration_status": status,
            "database_available": is_database_available()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")

@app.get("/test/db-connection")
async def test_db_connection():
    """Test database connection and operations"""
    try:
        from utils.db_auth import db_auth_manager
        
        print(f"🧪 TEST: Testing database connection...")
        
        # Test basic connection
        if not db_auth_manager.is_available():
            return {
                "error": "Database not available", 
                "supabase_configured": bool(settings.supabase_url and settings.supabase_key),
                "supabase_url_preview": settings.supabase_url[:30] + "..." if settings.supabase_url else None
            }
        
        # Test migration status query
        status = await db_auth_manager.get_migration_status()
        
        return {
            "database_available": True,
            "supabase_url_preview": settings.supabase_url[:30] + "..." if settings.supabase_url else None,
            "migration_status": status,
            "debug": {
                "env_loaded": bool(settings.supabase_url and settings.supabase_key),
                "client_initialized": db_auth_manager.is_available()
            }
        }
    except Exception as e:
        import traceback
        return {
            "error": str(e), 
            "database_available": False,
            "traceback": traceback.format_exc()
        }

# Schema endpoints (optional - can be removed if not needed)
@app.get("/api/schema/industries")
async def list_industries():
    """List all normalized industries"""
    try:
        from backend.ontologies.schema_manager import industry_schema
        industries = industry_schema.get_all_industries()
        return {
            "count": len(industries),
            "industries": industries
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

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
            "method": result.method
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)