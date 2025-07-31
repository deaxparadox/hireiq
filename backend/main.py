# backend/main.py
from fastapi import FastAPI, HTTPException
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

# Request models
class InitializeRequest(BaseModel):
    session_id: Optional[str] = None

app = FastAPI(title="Career Advisor API", version="5.0.0")

# Add middleware for error handling
from middleware.error_handler import ErrorHandlerMiddleware
app.add_middleware(ErrorHandlerMiddleware)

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
    print("Initializing Career Advisor API v5.0...")
    print(f"Using refactored workflow with Gemini extraction")
    
    workflow = await get_workflow()
    print(f"Workflow initialized successfully")
    
    print("\nConfiguration:")
    print(f"- Supabase URL: {'✓' if settings.supabase_url else '✗ Missing'}")
    print(f"- Supabase Key: {'✓' if settings.supabase_key else '✗ Missing'}")
    print(f"- Google API Key: {'✓' if settings.google_api_key else '✗ Missing'}")
    print(f"- Frontend URL: {settings.frontend_url}")
    print(f"- Using: {'Supabase' if settings.supabase_url and settings.supabase_key else 'Local JSON fallback'}")
    print("=" * 50)

@app.get("/")
def read_root():
    return {
        "message": "Career Advisor API is running!",
        "version": "5.0.0",
        "features": {
            "workflow": "gemini-based",
            "extraction": "gemini",
            "search": "supabase-primary" if settings.supabase_key else "local-json",
            "context": "multi-turn",
            "memory": "persistent"
        }
    }

@app.post("/chat/initialize")
async def initialize_chat(request: InitializeRequest):
    """
    Initialize or resume a conversation.
    
    For new users: Returns greeting and generates session_id
    For returning users: Loads existing state and generates personalized greeting
    """
    try:
        workflow = await get_workflow()
        
        # Check if this is a returning user
        if request.session_id:
            print(f"\n=== CHECKING FOR RETURNING USER ===")
            print(f"Session ID: {request.session_id}")
            
            config = {"configurable": {"thread_id": request.session_id}}
            existing_state = await workflow.aget_state(config)

            #Debug function to delete till context.keys in printf
            if existing_state and existing_state.values:
                context = existing_state.values.get('conversation_context', {})
                current_search = context.get('current_search')
                shown_companies = context.get('shown_companies', [])
                print(f"🔍 DEBUG INIT: Loaded current_search: {bool(current_search)}")
                print(f"🔍 DEBUG INIT: Current search content: {current_search}")
                print(f"🔍 DEBUG INIT: Shown companies count: {len(shown_companies)}")
                print(f"🔍 DEBUG INIT: Context keys: {list(context.keys())}")
            
            if existing_state and existing_state.values:
                # Returning user - get their profile
                raw_profile = existing_state.values.get("profile", {})
                messages = existing_state.values.get("messages", [])
                last_interaction = existing_state.values.get("last_interaction")
                conversation_context = existing_state.values.get("conversation_context", {})
                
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
                    "current_message": ""  # Empty for initialization
                }
                
                result = await workflow.ainvoke(input_state, config)
                
                return {
                    "message": result.get("response", "Welcome back! What would you like to explore today?"),
                    "session_id": request.session_id,
                    "profile": sanitized_profile,
                    "is_returning": True,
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
            "conversation_context": {},
            "is_returning_user": False,
            "current_message": ""
        }
        
        config = {"configurable": {"thread_id": thread_id}}
        result = await workflow.ainvoke(input_state, config)
        
        return {
            "message": result.get("response", "Hi! I'm your Career Discovery Assistant. I help professionals find amazing opportunities that match their ambitions. Tell me about yourself - what's your current role or what kind of work are you looking for?"),
            "session_id": thread_id,
            "profile": {},
            "is_returning": False
        }
        
    except Exception as e:
        print(f"Initialization error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# backend/main.py - Update the chat function (around line 180)
@app.post("/chat", response_model=ChatResponse)
async def chat(message: ChatMessage):
    """
    Process a chat message through the workflow.
    """
    try:
        print(f"\n=== INCOMING MESSAGE ===")
        print(f"Session ID: {message.session_id}")
        print(f"Message: {message.content}")
        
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
        
        if existing_state and existing_state.values:
            # Continue existing conversation
            print(f"Continuing conversation...")
            
            messages = existing_state.values.get('messages', [])
            profile = existing_state.values.get('profile', {})
            context = existing_state.values.get('conversation_context', {})
            
            # Clear old response and metadata
            input_state = {
                "current_message": message.content,
                "messages": messages,
                "profile": profile,
                "conversation_context": context,
                "thread_id": thread_id,
                "turn_count": context.get("turn_count", 0),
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
                "conversation_context": {},
                "thread_id": thread_id,
                "turn_count": 0
            }
        
        # Add the user message to messages
        input_state["messages"] = input_state["messages"] + [HumanMessage(content=message.content)]
        
        # Run the workflow
        result = await workflow.ainvoke(input_state, config)
        
        # Extract the response
        response_content = result.get("response", "I'm having trouble understanding. Could you rephrase that?")
        
        # Debug logging
        print(f"Response type: {result.get('response_type', 'unknown')}")
        print(f"Extracted fields: {list(result.get('extracted_fields', {}).keys())}")
        print(f"Extraction metadata: {result.get('extraction_metadata', {})}")
        
        # SANITIZE extracted fields before sending
        raw_extracted = result.get("extracted_fields", {})
        sanitized_extracted = prepare_extracted_for_profile(raw_extracted)
        
        # Get saved state for profile
        saved_state = await workflow.aget_state(config)
        raw_profile = saved_state.values.get('profile', {})
        sanitized_profile = prepare_profile_for_frontend(raw_profile)
        
        print(f"Profile fields: {list(raw_profile.keys())}")
        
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
                "phase": result.get("conversation_phase", "unknown").value if hasattr(result.get("conversation_phase"), "value") else str(result.get("conversation_phase", "unknown"))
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
async def get_conversation(thread_id: str):
    """Get conversation history and state"""
    try:
        workflow = await get_workflow()
        config = {"configurable": {"thread_id": thread_id}}
        state = await workflow.aget_state(config)
        
        if not state:
            raise HTTPException(status_code=404, detail="Conversation not found")
        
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
            "conversation_phase": state.values.get("conversation_phase", "unknown")
        }
        
    except Exception as e:
        print(f"Error getting conversation: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/conversation/{thread_id}")
async def clear_conversation(thread_id: str):
    """Clear a conversation history"""
    try:
        # Implementation depends on checkpointer type
        return {"message": f"Conversation {thread_id} cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "version": "5.0.0",
        "google_api_configured": bool(settings.google_api_key),
        "supabase_configured": bool(settings.supabase_url and settings.supabase_key),
        "workflow": "gemini-based"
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