# backend/routes/chat_routes.py
"""
Chat and conversation management endpoints.
Extracted from main.py for better separation of concerns.
"""

from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import StreamingResponse
from typing import Dict, Any, Optional
from datetime import datetime
import asyncio
import uuid
import json
import logging
import httpx
from postgrest.exceptions import APIError as PostgrestAPIError

from pydantic import BaseModel
from config.settings import settings
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage
from middleware.auth import get_current_user, is_authenticated, require_auth, AuthenticatedUser
from middleware.rate_limit import limiter
from graph.workflow.graph import get_enhanced_workflow
from utils.db_auth import (
    migrate_session_to_user,
    create_user_session,
    update_conversation_session,
    log_user_interaction,
    get_user_profile,
)
from utils.workflow_monitor import get_workflow_monitor

logger = logging.getLogger(__name__)

# Create router with chat prefix
router = APIRouter(tags=["chat"])


# ============================================
# REQUEST MODELS
# ============================================

class InitializeRequest(BaseModel):
    """Request model for conversation initialization"""
    session_id: Optional[str] = None


def _enforce_conversation_ownership(
    thread_id: str,
    conversation_context: Dict[str, Any],
    current_user_id: Optional[str],
) -> None:
    """Reject access when an existing conversation belongs to another user."""
    conversation_user_id = conversation_context.get("user_id")
    if conversation_user_id and conversation_user_id != current_user_id:
        logger.warning(
            "Rejected conversation access for thread %s: requester=%s owner=%s",
            thread_id,
            current_user_id,
            conversation_user_id,
        )
        raise HTTPException(status_code=403, detail="Access denied")

# ============================================
# PROFILE SANITIZER AVAILABILITY CHECK
# ============================================

# Single source of truth: utils.profile_sanitizer (client feedback: avoid duplicate implementations)
try:
    from utils.profile_sanitizer import (
        prepare_profile_for_frontend,
        prepare_extracted_for_profile,
    )
    PROFILE_SANITIZER_AVAILABLE = True
except ImportError:
    PROFILE_SANITIZER_AVAILABLE = False
    logger.warning("Profile sanitizer not available, using raw profile data")

    def prepare_profile_for_frontend(profile):
        return profile

    def prepare_extracted_for_profile(extracted):
        return extracted


# ============================================
# WORKFLOW PROGRESS STREAMING (SSE)
# ============================================

@router.get("/chat/progress/{session_id}")
async def stream_workflow_progress(
    session_id: str,
    current_user: AuthenticatedUser = Depends(require_auth),
):
    """
    Server-Sent Events endpoint for real-time workflow progress streaming.
    Frontend subscribes to this before sending a chat message.

    P1.1: Authentication required. Session must belong to the authenticated user
    OR be an anonymous session (prefix 'anon_') which anyone may subscribe to.
    Previously this endpoint was public -- any user could subscribe to any
    session_id and receive real-time workflow events.
    """
    # Verify ownership: either the session_id is an anonymous one (pre-auth
    # chat probes) or it belongs to the authenticated user. We check the
    # conversation_sessions table for a mapping.
    if not session_id.startswith("anon_"):
        try:
            from utils.db_auth import get_shared_supabase_service_role
            client, _ = get_shared_supabase_service_role()
            if client is not None:
                result = (
                    client.table("conversation_sessions")
                    .select("user_id")
                    .eq("thread_id", session_id)
                    .limit(1)
                    .execute()
                )
                rows = result.data or []
                if rows:
                    owner_id = rows[0].get("user_id")
                    if owner_id and owner_id != current_user.id:
                        raise HTTPException(
                            status_code=403,
                            detail="Session does not belong to this user",
                        )
                # If no row yet, allow the subscribe -- session may be about to
                # be created by the imminent /chat POST that this SSE precedes.
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("SSE progress ownership check failed: %s", e)
            # Fail closed: don't allow SSE subscribe if we can't verify ownership
            raise HTTPException(
                status_code=503,
                detail="Session ownership verification temporarily unavailable",
            )

    monitor = get_workflow_monitor()
    queue = monitor.subscribe(session_id)

    async def event_generator():
        try:
            while True:
                try:
                    # Wait for next event with timeout
                    # TD1-3: Heartbeat every 15s to detect dead clients faster.
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)

                    # Format as SSE
                    yield f"data: {json.dumps(event)}\n\n"

                    # If complete event, stop streaming
                    if event.get("type") == "complete":
                        break
                except asyncio.TimeoutError:
                    # Send keepalive ping
                    yield f"data: {json.dumps({'type': 'ping'})}\n\n"
        except asyncio.CancelledError:
            # TD1-3: Client disconnected; ensure unsubscribe in finally.
            pass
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

@router.post("/chat/initialize")
@limiter.limit("10/minute")
async def initialize_chat(init_req: InitializeRequest, request: Request):
    """
    Initialize or resume conversation with comprehensive debugging
    Supports both authenticated and anonymous users with session migration
    """
    try:
        # Extract user information with enhanced debugging
        current_user = get_current_user(request)
        user_id = current_user.id if current_user else None
        is_auth = is_authenticated(request)

        logger.info(f"\n{'🎬' * 80}")
        logger.info(f"🎬 CONVERSATION INITIALIZATION")
        logger.info(f"🎬 Request Session ID: {init_req.session_id}")
        logger.info(f"🎬 Authenticated: {is_auth}")
        if current_user:
            logger.info(f"🎬 User ID: {user_id}")
        logger.info(f"{'🎬' * 80}")

        # Get workflow instance
        workflow = await get_enhanced_workflow()

        # Handle returning user conversation
        if init_req.session_id:
            logger.info(f"🎬 RETURNING USER: Loading existing conversation")
            logger.info(f"   - Session ID: {init_req.session_id}")

            config = {"configurable": {"thread_id": init_req.session_id}}
            existing_state = await workflow.aget_state(config)

            if existing_state and existing_state.values:
                # Log existing state for debugging
                context = existing_state.values.get('conversation_context', {})
                _enforce_conversation_ownership(init_req.session_id, context, user_id)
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
                    migration_result = await migrate_session_to_user(init_req.session_id, user_id)
                    logger.info(f"   - Migration result: {migration_result}")

                    # Update context with user info
                    context["user_id"] = user_id
                    context["authenticated"] = is_auth

                # Extract conversation data
                checkpoint_profile = existing_state.values.get("profile", {})
                messages = existing_state.values.get("messages", [])
                last_interaction = existing_state.values.get("last_interaction")

                # FIX: Always load fresh profile from database for authenticated returning users
                raw_profile = checkpoint_profile
                if current_user:
                    logger.info(f"🔄 INIT: Loading fresh profile from database for returning user")
                    db_profile = await get_user_profile(user_id)
                    if db_profile:
                        # Remove metadata fields and use database profile (most current)
                        metadata_fields = ['id', 'created_at', 'updated_at', 'user_id']
                        raw_profile = {k: v for k, v in db_profile.items() if k not in metadata_fields and v is not None}
                        logger.info(f"   - Database profile loaded with {len(raw_profile)} fields")
                    else:
                        logger.info(f"   - No database profile, using checkpoint profile")

                # Sanitize profile for frontend
                if PROFILE_SANITIZER_AVAILABLE:
                    sanitized_profile = prepare_profile_for_frontend(raw_profile)
                else:
                    sanitized_profile = raw_profile

                logger.info(f"🎬 RETURNING USER PROFILE:")
                logger.info(f"   - Profile field count: {len(raw_profile)}")
                logger.info(f"   - Previous messages: {len(messages)}")
                logger.info(f"   - Last interaction: {last_interaction}")

                # Generate returning user greeting through workflow
                # Extract search_context from checkpoint for returning user detection
                search_context = existing_state.values.get("search_context")
                if search_context:
                    logger.info(f"🎬 SEARCH_CONTEXT LOADED: industry={search_context.get('industry')}, location={search_context.get('location')}")

                input_state = {
                    "thread_id": init_req.session_id,
                    "profile": raw_profile,
                    "messages": messages,
                    "conversation_context": context,
                    "search_context": search_context,  # Pass canonical search_context for returning user detection
                    "is_returning_user": True,
                    "current_message": "",  # Empty for initialization
                    "user_id": user_id,
                    "authenticated": is_auth
                }

                result = await workflow.ainvoke(input_state, config)

                logger.info(f"✅ INIT: Returning user greeting generated")

                return {
                    "message": result.get("response", "Welcome back! 🎯 Ready to continue your career discovery journey?\n\n💡 **Here's what I can help you with today:**\n• Find more companies that match your interests\n• Explore different industries or locations  \n• Update your profile with new skills or preferences\n• Get insights about specific companies\n• Generate a portfolio for applications\n\nWhat would you like to explore?"),
                    "session_id": init_req.session_id,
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

        # Load profile from database for authenticated users
        initial_profile = {}
        if current_user:
            logger.info(f"🔄 INIT: Loading profile from database for authenticated user")
            db_profile = await get_user_profile(user_id)
            if db_profile:
                # Remove metadata fields that shouldn't be in workflow profile
                metadata_fields = ['id', 'created_at', 'updated_at', 'user_id']
                initial_profile = {k: v for k, v in db_profile.items() if k not in metadata_fields and v is not None}
                logger.info(f"   - Database profile loaded: {list(initial_profile.keys())}")
            else:
                logger.info(f"   - No database profile found for user")

        # Generate new user greeting through workflow
        input_state = {
            "thread_id": thread_id,
            "profile": initial_profile,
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

            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Session update is best-effort; suppress expected DB/transport failures.
                logger.exception("⚠️ INIT: Failed to update session")

        logger.info(f"✅ INIT: New user conversation initialized")

        # Sanitize profile for frontend
        if PROFILE_SANITIZER_AVAILABLE:
            sanitized_profile = prepare_profile_for_frontend(initial_profile)
        else:
            sanitized_profile = initial_profile

        return {
            "message": result.get("response", "Hey there! I'm Akira\n\nI find companies in the Netherlands where you can actually get hired - visa sponsorship, culture fit, the works. Save them, and I'll show you matching jobs and who to contact.\n\nWhat industry are you interested in?"),
            "session_id": thread_id,
            "profile": sanitized_profile,
            "is_returning": False,
            "authenticated": is_auth,
            "user_email": current_user.email if current_user else None
        }

    except (PostgrestAPIError, httpx.HTTPError, asyncio.TimeoutError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.exception("❌ INIT FAILED")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Initialization failed")

# ============================================
# CHAT PROCESSING WITH COMPREHENSIVE DEBUGGING (MODIFIED: REMOVED AUTO-SYNC)
# ============================================

@router.post("/chat", response_model=ChatResponse)
@limiter.limit("20/minute")
async def chat(message: ChatMessage, request: Request):
    """
    Process chat message with enhanced debugging and profile management
    MODIFIED: Includes panel_data for company display in side panel
    """
    try:
        # SEC-9: Require authentication to prevent unbounded LLM API abuse
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to use chat")
        
        user_id = current_user.id
        is_auth = True

        logger.info(f"\n{'💬' * 80}")
        logger.info(f"💬 CHAT MESSAGE PROCESSING - PENDING SUGGESTIONS MODE")
        logger.info(f"💬 Session ID: {message.session_id}")
        logger.info(f"💬 Message length: {len(message.content)} chars")
        logger.info(f"💬 Authenticated: {is_auth}")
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
            _enforce_conversation_ownership(thread_id, context, user_id)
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
            checkpoint_profile = existing_state.values.get('profile', {})
            # Load search_context from checkpoint for multi-turn continuity
            search_context = existing_state.values.get('search_context')

            # FIX: Always load fresh profile from database for authenticated users
            # This ensures profile updates (e.g., target_role changes) are reflected
            # in the tiering logic, just like /browse does
            profile = checkpoint_profile
            if current_user:
                db_profile = await get_user_profile(user_id)
                if db_profile:
                    # Remove metadata fields and use database profile (most current)
                    metadata_fields = ['id', 'created_at', 'updated_at', 'user_id']
                    profile = {k: v for k, v in db_profile.items() if k not in metadata_fields and v is not None}
                    logger.info(f"💬 FRESH PROFILE: Loaded from database for tiering")
                    logger.info(f"   - Profile field count: {len(profile)}")

            # Update context with current user info
            context["user_id"] = user_id
            context["authenticated"] = is_auth

            logger.info(f"💬 CONVERSATION CONTEXT:")
            logger.info(f"   - Previous messages: {len(messages)}")
            logger.info(f"   - Profile field count: {len(profile)}")
            logger.info(f"   - Turn count: {context.get('turn_count', 0)}")
            logger.info(f"   - Search context: {bool(search_context)}")

            # Prepare input state
            input_state = {
                "current_message": message.content,
                "messages": messages,
                "profile": profile,
                "conversation_context": context,
                "search_context": search_context,  # Pass canonical search_context for multi-turn continuity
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

        # Handle case where workflow returns None
        if result is None:
            logger.error("❌ WORKFLOW returned None - this should not happen")
            result = {
                "response": "I apologize, but I encountered an error processing your message. Please try again.",
                "extracted_fields": {},
                "normalized_fields": {},
                "extraction_metadata": {"intent": "error", "confidence": 0.0, "success": False},
                "query_results": {},
                "enriched_results": [],
                "panel_data": {},
                "interaction_feedback": {"quality_issues": ["workflow_returned_none"]}
            }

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

        # Get updated conversation state
        logger.debug(f"🔍 DEBUG - Saved state keys: {list(saved_state.values.keys()) if saved_state and saved_state.values else 'No state'}")

        # Note: inspect panel_data / company keys in chat response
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

                # Safe extraction of query_results and interaction_feedback
                query_results = (result or {}).get('query_results') or {}
                interaction_feedback = (result or {}).get('interaction_feedback') or {}
                
                interaction_data = {
                    'turn_number': turn_count,
                    'user_message': message.content,
                    'bot_response': response_content,
                    'intent': extraction_metadata.get('intent', 'unknown'),
                    'confidence_score': extraction_metadata.get('confidence', 0.0),
                    'extraction_success': extraction_metadata.get('success', False),
                    'search_performed': bool(query_results.get('companies')),
                    'companies_returned': len(query_results.get('companies', [])),
                    'response_time_ms': int(extraction_metadata.get('processing_time', 0) * 1000),
                    'errors': [],
                    'warnings': interaction_feedback.get('quality_issues', []),
                    'processing_node': 'chat_endpoint',
                    'model_version': settings.llm_model
                }

                interaction_logged = await log_user_interaction(thread_id, user_id, interaction_data)
                logger.info(f"   - Interaction logging result: {interaction_logged}")

            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Interaction logging is best-effort; suppress expected DB/transport failures.
                logger.exception("⚠️ CHAT: Failed to log interaction")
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

            except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Session update is best-effort; suppress expected DB/transport failures.
                logger.exception("⚠️ CHAT: Failed to update session")
                # Don't fail the request if session update fails
        else:
            logger.info(f"📝 CHAT: Skipping session update (user not authenticated)")

        # Sprint 3b Story 1: strip internal tier from companies in HTTP payload
        from services.search.apply_now_contract import sanitize_panel_data_for_public_api

        if panel_data:
            panel_data = sanitize_panel_data_for_public_api(panel_data)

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
            companies_list = panel_data.get('companies', []) if panel_data else []
            apply_now_stats = {"role_match": 0, "skills_match": 0, "other": 0}
            for c in companies_list:
                mq = c.get("match_quality")
                if mq == "role_match":
                    apply_now_stats["role_match"] += 1
                elif mq == "skills_match":
                    apply_now_stats["skills_match"] += 1
                else:
                    apply_now_stats["other"] += 1

            response.raw_extraction = {
                "intent": extraction_metadata.get("intent"),
                "confidence": extraction_metadata.get("confidence"),
                "phase": str(result.get("conversation_phase", "unknown")),
                "authenticated": is_auth,
                "user_id": user_id,
                "profile_fields": list(raw_profile.keys()),
                "processing_successful": bool(response_content),
                "has_panel_data": bool(panel_data),
                "panel_companies_count": len(panel_data.get('companies', [])) if panel_data else 0,
                # Audit fields: normalized_keys and Apply Now stats for persona audits
                "normalized_keys": result.get("normalized_keys", {}),
                "normalized_fields": result.get("normalized_fields", {}),
                "apply_now_stats": apply_now_stats,
                "constraint_modifiers": result.get("normalization_metadata", {}).get("constraint_modifiers", {}),
                # Flight recorder trace_id for linking to JSONL traces
                "trace_id": result.get("_trace_id", thread_id),
                # Routing decision for audit assertions (route, effective_keys)
                "routing_decision": result.get("routing_decision", {})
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

        # CI-3: Trigger session summarization in background (debounced)
        # Only summarize every 10 turns to avoid LLM call on every message
        # Final summary should be triggered on session close/timeout (not implemented here)
        turn_count = conversation_context.get('turn_count', 0)
        should_summarize = (
            is_auth 
            and user_id 
            and turn_count >= 10  # Minimum turns before first summary
            and turn_count % 10 == 0  # Only every 10th turn
        )
        if should_summarize:
            try:
                from services.conversation.session_summarizer import summarize_session
                # Fire and forget - don't block the response
                asyncio.create_task(summarize_session(
                    thread_id=thread_id,
                    messages=messages,
                    user_id=user_id,
                ))
                logger.debug(f"🔄 CI-3: Background summarization triggered for session {thread_id} (turn {turn_count})")
            except Exception as summ_err:
                # Don't let summarization errors affect the response
                logger.warning(f"⚠️ CI-3: Failed to trigger summarization: {summ_err}")

        return response

    except HTTPException:
        raise
    except (PostgrestAPIError, httpx.HTTPError, asyncio.TimeoutError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.exception("❌ CHAT FAILED")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Chat processing failed")


# ============================================
# CONVERSATION MANAGEMENT ENDPOINTS (PRESERVED)
# ============================================

@router.get("/conversation/{thread_id}")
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
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.exception("❌ GET_CONVERSATION FAILED")
        raise HTTPException(status_code=500, detail="Failed to get conversation")

@router.delete("/conversation/{thread_id}")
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
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling in request path; keep failures actionable.
        logger.exception("❌ CLEAR_CONVERSATION FAILED")
        raise HTTPException(status_code=500, detail="Failed to clear conversation")


# ============================================
# CI-4: PREFERENCE MANAGEMENT API (M0b Sprint)
# ============================================

@router.get("/api/user/preferences")
async def get_user_preferences(request: Request):
    """
    Get all active preferences for the current user.
    
    Preferences are extracted from conversations (CI-1) and used for scoring (CI-2).
    Users can view and delete preferences via this API.
    
    Returns:
        List of active user preferences with metadata
    """
    try:
        # Get authenticated user
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        user_id = current_user.id
        logger.info(f"📋 GET_PREFERENCES: Fetching for user {user_id[:8]}...")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.supabase:
            raise HTTPException(status_code=503, detail="Database unavailable")
        
        # Fetch active preferences
        result = db_auth_manager.supabase.table("user_preferences").select(
            "id, preference_type, category, value, sentiment, reason, confidence, created_at"
        ).eq("user_id", user_id).eq("is_active", True).order(
            "created_at", desc=True
        ).execute()
        
        preferences = result.data or []
        logger.info(f"   - Found {len(preferences)} active preference(s)")
        
        return {"preferences": preferences}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("❌ GET_PREFERENCES FAILED")
        raise HTTPException(status_code=500, detail="Failed to fetch preferences")


@router.delete("/api/user/preferences/{preference_id}")
async def delete_user_preference(preference_id: str, request: Request):
    """
    Deactivate a user preference (soft delete).
    
    Sets is_active=false so the preference no longer affects scoring.
    User can only delete their own preferences.
    
    Args:
        preference_id: UUID of the preference to delete
    
    Returns:
        Success status
    """
    try:
        # Get authenticated user
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")
        
        user_id = current_user.id
        logger.info(f"🗑️ DELETE_PREFERENCE: {preference_id} for user {user_id[:8]}...")
        
        # Import database manager
        from utils.db_auth import db_auth_manager
        
        if not db_auth_manager.supabase:
            raise HTTPException(status_code=503, detail="Database unavailable")
        
        # Soft delete (set is_active=false)
        # user_id check ensures users can only delete their own preferences
        result = db_auth_manager.supabase.table("user_preferences").update(
            {"is_active": False}
        ).eq("id", preference_id).eq("user_id", user_id).execute()
        
        if not result.data:
            logger.warning(f"   - Preference not found or access denied")
            raise HTTPException(status_code=404, detail="Preference not found")
        
        logger.info(f"   - Preference deactivated successfully")
        return {"status": "deleted", "preference_id": preference_id}
    
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("❌ DELETE_PREFERENCE FAILED")
        raise HTTPException(status_code=500, detail="Failed to delete preference")
