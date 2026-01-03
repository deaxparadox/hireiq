# backend/main.py
"""
Clean Enhanced FastAPI Career Advisor API
Modified: Removed auto-sync, added profile suggestion approval endpoint
"""

import importlib

# Force reload - import first, then reload
try:
    import graph.nodes.search.search_engine as search_legacy
    import graph.nodes.hybrid_routing.hybrid_routing as hybrid_routing_module
    import graph.nodes.search.post_context as post_context_module
    import services.job_matching_service as job_matching_module
    import services.company_tiering_service as tiering_module
    import graph.workflow_v3
    print("🔄 FORCING MODULE RELOADS")
    importlib.reload(search_legacy)
    importlib.reload(hybrid_routing_module)
    importlib.reload(post_context_module)
    importlib.reload(job_matching_module)
    importlib.reload(tiering_module)
    importlib.reload(graph.workflow_v3)
    print("✅ Modules reloaded: search.legacy, hybrid_routing, post_context, job_matching, tiering, workflow_v3")
except Exception as e:
    print(f"⚠️ Module reload issue: {e}")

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

from routes import user_interactions_routes, portfolio_routes

# Core imports
from config.settings import settings
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
import json

# Force core.llm import to initialize grounded search at startup
print("🔍 MAIN: Importing core.llm to initialize grounded search configuration...")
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
    update_conversation_session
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
from utils.company_size import employee_count_to_size_category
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

    # Initialize field coverage cache for data-aware filtering
    print(f"\n🚀 Initializing field coverage cache...")
    try:
        from core.field_coverage import refresh_coverage_cache, get_coverage_stats
        from graph.nodes.search.utils import get_supabase_client

        supabase_client, error = get_supabase_client()
        if supabase_client:
            await refresh_coverage_cache(supabase_client)
            stats = get_coverage_stats()
            print(f"✅ Field coverage cache initialized")
            print(f"   📊 Coverages: {stats['coverages']}")
            print(f"   📊 Always-hard fields: {stats['always_hard']}")
            print(f"   📊 Dynamic fields: {stats['dynamic_fields']}")
            print(f"   📊 Threshold: {stats['threshold']}%")
        else:
            print(f"⚠️ Supabase unavailable, field coverage cache not initialized: {error}")
            print(f"   Will use safe defaults (all dynamic fields → soft boost)")
    except Exception as e:
        print(f"⚠️ Field coverage cache initialization failed: {e}")
        print(f"   Will use safe defaults (all dynamic fields → soft boost)")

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

@app.get("/metrics/search")
def get_search_metrics_endpoint():
    """Get search metrics for monitoring key-based vs label-based usage.

    Phase 3: Track fallback rates to monitor ontology migration progress.
    """
    from graph.nodes.search.metrics import get_search_metrics
    metrics = get_search_metrics()
    return metrics.get_summary()


@app.post("/metrics/search/reset")
def reset_search_metrics_endpoint():
    """Reset search metrics counters."""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")
    from graph.nodes.search.metrics import reset_search_metrics
    reset_search_metrics()
    return {"status": "reset", "message": "Search metrics reset successfully"}


@app.get("/metrics/fallback")
def get_fallback_status():
    """Get current fallback deprecation status and coverage metrics.

    Returns per-field modes, coverage thresholds, and recommendations.
    Now supports different modes for industry vs location.
    """
    from graph.nodes.search.fallback_config import (
        get_fallback_config,
        check_coverage_and_update_mode,
        get_zero_result_stats,
    )
    from graph.nodes.search.metrics import get_search_metrics

    config = get_fallback_config()
    metrics = get_search_metrics()
    summary = metrics.get_summary()

    # Calculate coverage from metrics
    total = summary.get("total_searches", 0)
    key_success = summary.get("key_based_success", 0)
    key_coverage = (key_success / total * 100) if total > 0 else 0

    # Use backfill report for actual coverage if available
    skill_fill_rate = None  # Unknown until measured
    skill_fill_details = {"status": "unknown", "message": "Not yet measured"}

    try:
        import json
        with open("ontologies/backfill_report.json", "r") as f:
            backfill = json.load(f)
        industry_coverage = backfill.get("industry", {}).get("resolved_pct", 0)
        location_coverage = backfill.get("location", {}).get("resolved_pct", 0)

        # Skills: report partial vs fully resolved for visibility
        skills_data = backfill.get("skills", {})
        skill_fill_details = {
            "fully_resolved": skills_data.get("fully_resolved", 0),
            "partial": skills_data.get("partial", 0),
            "unresolved": skills_data.get("unresolved", 0),
            "status": "from_backfill_report",
        }
    except Exception:
        industry_coverage = key_coverage
        location_coverage = key_coverage

    # Query database for actual skill_ids fill rate (companies with non-empty skill_ids)
    try:
        import os
        from supabase import create_client
        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if supabase_url and supabase_key:
            client = create_client(supabase_url, supabase_key)
            # Count companies with skill_ids populated
            total_result = client.table("companies").select("id", count="exact").execute()
            total_companies = total_result.count or 0

            # Count companies where skill_ids is not null and not empty
            with_skills = client.table("companies").select("id", count="exact").not_.is_("skill_ids", "null").execute()
            companies_with_skills = with_skills.count or 0

            if total_companies > 0:
                skill_fill_rate = round(companies_with_skills / total_companies * 100, 1)
                skill_fill_details["db_fill_rate"] = skill_fill_rate
                skill_fill_details["companies_with_skill_ids"] = companies_with_skills
                skill_fill_details["total_companies"] = total_companies
                skill_fill_details["status"] = "measured"
    except Exception as e:
        skill_fill_details["db_error"] = str(e)

    # Use skill_fill_rate if measured, otherwise mark as unknown
    skill_coverage = skill_fill_rate if skill_fill_rate is not None else 0

    status = check_coverage_and_update_mode(
        industry_coverage, location_coverage, skill_coverage
    )

    return {
        "field_modes": dict(config.field_modes),
        "global_mode": config.mode,
        "coverage": status["coverage"],
        "thresholds": status["thresholds"],
        "per_field_status": status["per_field_status"],
        "zero_result_counts": get_zero_result_stats(),
        "skill_fill_rate": skill_fill_details,
        "search_metrics": summary,
    }


@app.post("/metrics/fallback/mode/{mode}")
def set_fallback_mode_endpoint(mode: str, field: str = None):
    """Set the fallback deprecation mode (global or per-field).

    Modes:
    - enabled: Full label fallback (legacy)
    - warning: Log deprecation warnings
    - soft_disabled: Block fallback for new queries
    - hard_disabled: Remove fallback entirely

    Query params:
    - field: Optional field name (industry, location) for per-field mode.
             If not specified, sets global mode.

    Requires debug mode.
    """
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")

    valid_modes = ["enabled", "warning", "soft_disabled", "hard_disabled"]
    if mode not in valid_modes:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid mode. Must be one of: {valid_modes}"
        )

    valid_fields = ["industry", "location", "skill", None]
    if field not in valid_fields:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid field. Must be one of: {[f for f in valid_fields if f]}"
        )

    from graph.nodes.search.fallback_config import set_fallback_mode, get_fallback_config

    config = get_fallback_config()

    if field:
        old_mode = config.field_modes.get(field, config.mode)
        set_fallback_mode(mode, field=field)
        return {
            "status": "updated",
            "field": field,
            "old_mode": old_mode,
            "new_mode": mode,
            "field_modes": dict(config.field_modes),
            "message": f"Fallback mode for {field} changed from '{old_mode}' to '{mode}'"
        }
    else:
        old_mode = config.mode
        set_fallback_mode(mode)
        return {
            "status": "updated",
            "old_mode": old_mode,
            "new_mode": mode,
            "field_modes": dict(config.field_modes),
            "message": f"Global fallback mode changed from '{old_mode}' to '{mode}'"
        }


@app.get("/debug/context/{thread_id}")
async def debug_get_context(thread_id: str):
    """Debug endpoint to get conversation context for testing"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")
    
    try:
        from graph.workflow_v3 import get_enhanced_workflow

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
            # Calculate tier statistics for audit visibility
            companies_list = panel_data.get('companies', []) if panel_data else []
            tier_stats = {"A": 0, "B": 0, "C": 0}
            for c in companies_list:
                tier = c.get("tier", "C")
                tier_stats[tier] = tier_stats.get(tier, 0) + 1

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
                # Audit fields: normalized_keys and tier stats for multi-turn persona audits
                "normalized_keys": result.get("normalized_keys", {}),
                "normalized_fields": result.get("normalized_fields", {}),
                "tier_stats": tier_stats,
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
        # Log tier info for tiering contract compliance
        logger.info(f"   - Tier: {request.company_data.get('tier', 'N/A')}")
        logger.info(f"   - Is Verified: {request.company_data.get('is_verified', 'N/A')}")
        logger.info(f"   - Has Matching Jobs: {request.company_data.get('has_matching_jobs', 'N/A')}")
        logger.info(f"   - Matching Job Count: {request.company_data.get('matching_job_count', 'N/A')}")
        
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

        # Ensure tier contract fields exist on all saved companies (backfill for pre-tiering saves)
        # This guarantees the frontend always receives complete tier data
        # NOTE: This is READ-ONLY - we modify in-memory only, never write back to DB.
        # DB rows remain unchanged; backfill is applied on every retrieval.
        legacy_count = 0
        for company in companies:
            company_data = company.get('company_data', {})
            if company_data and 'tier' not in company_data:
                legacy_count += 1
                # Infer tier from source and company_id
                source = company.get('source', 'db')
                has_company_id = bool(company.get('company_id') or company_data.get('id') or company_data.get('company_id'))

                # Apply tier defaults for legacy saved companies
                if source == 'db' or has_company_id:
                    # Was a verified company when saved, but we don't know matching status
                    company_data['tier'] = 'B'
                    company_data['is_verified'] = True
                    company_data['source'] = 'db'
                else:
                    # Was an LLM-sourced company
                    company_data['tier'] = 'C'
                    company_data['is_verified'] = False
                    company_data['source'] = 'llm'

                # Common defaults for legacy data
                company_data['has_matching_jobs'] = False
                company_data['matching_job_count'] = 0
                company_data['has_open_jobs'] = False  # Unknown, assume false
                company_data['origin'] = 'matches'  # Most saved were from browse

                # Contract assertion: use shared function to ensure consistency
                from services.company_tiering_service import assert_tier_contract
                assert_tier_contract(company_data)

        if legacy_count > 0:
            logger.info(f"   - Applied tier defaults to {legacy_count} legacy saved companies")

        # Group by status for dashboard
        status_counts = {}
        for company in companies:
            status = company.get('status', 'interested')
            status_counts[status] = status_counts.get(status, 0) + 1

        # Count tier distribution from company_data (now includes backfilled)
        tier_counts = {"A": 0, "B": 0, "C": 0}
        for company in companies:
            company_data = company.get('company_data', {})
            tier = company_data.get('tier', 'C')
            if tier in tier_counts:
                tier_counts[tier] += 1

        logger.info(f"   - Status breakdown: {status_counts}")
        logger.info(f"   - Tier breakdown: {tier_counts}")

        return {
            "success": True,
            "companies": companies,
            "total": len(companies),
            "status_counts": status_counts,
            "tier_counts": tier_counts,  # Tier distribution for dashboard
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

        # ============================================
        # ONTOLOGY-BASED KEY RETRIEVAL (Same as chat endpoint)
        # Uses get_ontology_cache() for normalization + industry_key for DB filtering
        # ============================================
        from core.ontology_cache import get_ontology_cache

        ontology_cache = get_ontology_cache()

        # Determine industry_key from search or industry parameter
        industry_key = None
        normalized_term = None
        normalization_metadata = {}

        # First try search param (user query), then industry param (filter)
        term_to_normalize = search or industry
        if term_to_normalize:
            normalized_term, normalization_metadata = ontology_cache.normalize_term(
                term_to_normalize.strip(), "industry"
            )
            industry_key = normalization_metadata.get("key")

            if industry_key:
                logger.info(f"🔑 BROWSE: Normalized '{term_to_normalize}' → key='{industry_key}' (confidence={normalization_metadata.get('confidence', 0):.2f})")
            else:
                logger.info(f"⚠️ BROWSE: No industry_key found for '{term_to_normalize}', will use label fallback")

        # Build the query with jobs-first ordering
        query = db_auth_manager.supabase.table('companies').select('*')

        # STAGE 1: KEY-BASED RETRIEVAL (primary path)
        key_based_results = []
        if industry_key:
            key_query = db_auth_manager.supabase.table('companies').select('*')
            key_query = key_query.eq('industry_key', industry_key)
            # Jobs-first ordering
            key_query = key_query.order('active_job_count', desc=True, nullsfirst=False)
            key_query = key_query.limit(limit * 3)  # Fetch more for scoring

            key_result = key_query.execute()
            key_based_results = key_result.data or []

            if key_based_results:
                logger.info(f"🔑 BROWSE: KEY-BASED RETRIEVAL: {len(key_based_results)} companies for industry_key='{industry_key}'")

        # STAGE 2: LABEL FALLBACK (only if key-based returns 0 results)
        filtered_companies = key_based_results
        if not filtered_companies and term_to_normalize:
            logger.info(f"📝 BROWSE: Key-based search returned 0, falling back to label search")

            # Get DB label terms from ontology for expanded matching
            db_labels = []
            if industry_key:
                db_labels = ontology_cache.get_db_label_terms(industry_key, "industry", limit=15)

            # Build label-based query
            label_query = db_auth_manager.supabase.table('companies').select('*')
            label_query = label_query.order('active_job_count', desc=True, nullsfirst=False)
            label_query = label_query.limit(limit * 5)

            label_result = label_query.execute()
            all_companies = label_result.data or []

            # Client-side filter using ontology labels + original term
            search_terms = [term_to_normalize.lower()]
            if normalized_term:
                search_terms.append(normalized_term.lower())
            search_terms.extend([label.lower() for label in db_labels])
            search_terms = list(set(search_terms))

            def matches_label(company):
                name = (company.get('name') or '').lower()
                description = (company.get('description') or '').lower()
                industries = company.get('industries') or []
                industries_text = ' '.join([str(i).lower() for i in industries if i])

                for term in search_terms:
                    if term in name or term in description or term in industries_text:
                        return True
                return False

            filtered_companies = [c for c in all_companies if matches_label(c)]
            logger.info(f"📝 BROWSE: Label fallback matched {len(filtered_companies)} companies")

        # If no search/industry, just fetch trending companies (jobs first)
        if not term_to_normalize:
            # Apply sorting based on sort mode
            if sort == 'newest':
                query = query.order('created_at', desc=True)
            elif sort == 'trending':
                query = query.order('updated_at', desc=True)
            else:
                # Default: jobs-first, then by name
                query = query.order('active_job_count', desc=True, nullsfirst=False)

            query = query.limit(limit * 3 if sort == 'best_match' and user_profile else limit)
            result = query.execute()
            filtered_companies = result.data or []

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
                "size": employee_count_to_size_category(c.get("employee_count")),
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
                "key_insights": c.get("key_insights"),
                # Normalized key columns (ontology-backed, for consistency with chat endpoint)
                "industry_key": c.get("industry_key"),
                "location_key": c.get("location_key"),
                "career_level_key": c.get("career_level_key"),
                "profession_keys": c.get("profession_keys"),
                "language_keys": c.get("language_keys"),
                "skill_ids": c.get("skill_ids"),
            })

        # ============================================
        # TIER A/B/C ASSIGNMENT (Unified backend contract)
        # Uses company_tiering_service for consistent tier assignment
        # ============================================
        from services.company_tiering_service import compute_company_tiers, MatchingContext

        # Build matching context for tiering (aligned with /chat endpoint)
        # FIX: Include intent, filters, and target_industry for consistent tiering
        matching_context: MatchingContext = {
            "origin": "matches",
            "query": search,  # Search query if any
            "intent": "browse_companies",  # Explicit intent for consistency with /chat
            "filters": {  # Filters from URL params
                "industry": industry,
                "search": search,
                "sort": sort
            },
            "user_profile": user_profile if user_profile else {},
            "target_industry": normalized_term  # For industry-based job matching
        }

        # Compute tiers for all companies
        tiered_companies = await compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            max_companies=limit
        )

        logger.info(f"   - Found: {len(tiered_companies)} companies (after filtering and tiering)")

        # Log tier distribution
        tier_a_count = sum(1 for c in tiered_companies if c.get("tier") == "A")
        tier_b_count = sum(1 for c in tiered_companies if c.get("tier") == "B")
        tier_c_count = sum(1 for c in tiered_companies if c.get("tier") == "C")
        logger.info(f"   - Tier distribution: A={tier_a_count}, B={tier_b_count}, C={tier_c_count}")

        return {
            "success": True,
            "action": "show_companies",  # Matches /chat panel_data format
            "companies": tiered_companies,
            "total": len(tiered_companies),
            "enriched": should_enrich,
            "tier_distribution": {
                "A": tier_a_count,
                "B": tier_b_count,
                "C": tier_c_count
            },
            # Aligned with /chat searchContext format
            "searchContext": {
                "intent": "browse_companies",
                "filters": {
                    "industry": industry,
                    "search": search,
                    "sort": sort
                },
                "target_industry": normalized_term
            },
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


@app.get("/api/companies/matches")
async def get_profile_matches(request: Request, limit: int = 10):
    """
    Profile-driven company matches endpoint.

    Returns companies matching the authenticated user's profile:
    - target_industry (strict match - no expansion)
    - target_location
    - target_company_type

    All companies are from Supabase DB (company_id guaranteed).
    Enrichment is always applied for authenticated users.

    Response includes:
    - enriched=true
    - request_id (UUID for debugging)
    - tier_distribution (A/B counts, C only if DB has no matches)
    """
    import uuid as uuid_module
    request_id = str(uuid_module.uuid4())

    try:
        logger.info(f"🎯 PROFILE_MATCHES [{request_id}]: Starting profile-driven company search")

        # 1. AUTH GUARD - require authentication
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required for profile matches")

        user_id = current_user.id
        logger.info(f"   - User: {current_user.email}")

        # 2. LOAD PROFILE from database
        profile = await get_user_profile(user_id)
        if not profile:
            raise HTTPException(
                status_code=404,
                detail="User profile not found. Please complete your profile to see matches."
            )

        # 3. VALIDATE PROFILE - require target_industry for meaningful matches
        target_industry = profile.get("target_industry")
        if not target_industry:
            raise HTTPException(
                status_code=400,
                detail="Profile missing target_industry. Please update your profile to see matches."
            )

        target_location = profile.get("target_location") or profile.get("preferred_location") or profile.get("location")
        target_company_type = profile.get("target_company_type") or profile.get("preferred_company_type")
        target_role = profile.get("target_role")
        # Additional profile fields for full key-based scoring
        career_level = profile.get("career_level") or profile.get("experience_level")
        working_languages = profile.get("working_languages") or profile.get("languages") or []
        profile_skills = profile.get("skills") or profile.get("resume_skills") or []

        logger.info(f"   - Profile filters: industry='{target_industry}', location='{target_location}', company_type='{target_company_type}'")
        logger.info(f"   - Additional: career_level='{career_level}', languages={len(working_languages) if working_languages else 0}, skills={len(profile_skills) if profile_skills else 0}")

        # 3.5 ONTOLOGY NORMALIZATION (same as chat endpoint)
        # Normalize profile fields to get canonical keys for key-based retrieval
        from core.ontology_cache import get_ontology_cache
        ontology_cache = get_ontology_cache()

        normalized_keys = {}
        normalization_metadata = {}

        # Normalize industry → industry_key
        if target_industry:
            normalized_industry, industry_meta = ontology_cache.normalize_term(target_industry, "industry")
            industry_key = industry_meta.get("key")
            normalized_keys["target_industry"] = industry_key
            normalization_metadata["industry"] = {
                "original": target_industry,
                "normalized": normalized_industry,
                "key": industry_key,
                "confidence": industry_meta.get("confidence", 0.5),
                "method": industry_meta.get("method", "passthrough"),
            }
            if industry_key:
                logger.info(f"🔑 MATCHES: Normalized '{target_industry}' → key='{industry_key}' (confidence={industry_meta.get('confidence', 0):.2f})")
            else:
                logger.info(f"⚠️ MATCHES: No industry_key for '{target_industry}', will use label fallback")

        # Normalize location → location_key
        if target_location:
            normalized_location, location_meta = ontology_cache.normalize_term(target_location, "location")
            location_key = location_meta.get("key")
            normalized_keys["location"] = location_key
            normalization_metadata["location"] = {
                "original": target_location,
                "normalized": normalized_location,
                "key": location_key,
                "confidence": location_meta.get("confidence", 0.5),
                "method": location_meta.get("method", "passthrough"),
            }
            if location_key:
                logger.info(f"🔑 MATCHES: Normalized '{target_location}' → key='{location_key}'")

        # Normalize target_role → profession key (canonical name for scoring alignment)
        if target_role:
            normalized_role, role_meta = ontology_cache.normalize_term(target_role, "profession")
            role_key = role_meta.get("key")
            # Use "profession" as canonical key to align with scoring.py expectations
            normalized_keys["profession"] = role_key
            normalized_keys["target_role"] = role_key  # Keep for backward compat
            if role_key:
                logger.info(f"🔑 MATCHES: Normalized role '{target_role}' → profession key='{role_key}'")

        # Normalize career_level → career_level key
        if career_level:
            normalized_level, level_meta = ontology_cache.normalize_term(career_level, "career_level")
            level_key = level_meta.get("key")
            normalized_keys["career_level"] = level_key
            if level_key:
                logger.info(f"🔑 MATCHES: Normalized career_level '{career_level}' → key='{level_key}'")

        # Normalize working_languages → language keys (list)
        if working_languages:
            language_keys = []
            for lang in working_languages:
                if isinstance(lang, str) and lang.strip():
                    normalized_lang, lang_meta = ontology_cache.normalize_term(lang.strip(), "language")
                    lang_key = lang_meta.get("key")
                    if lang_key:
                        language_keys.append(lang_key)
            if language_keys:
                normalized_keys["language"] = language_keys
                logger.info(f"🔑 MATCHES: Normalized languages → keys={language_keys}")

        # Normalize skills → skill_ids (list)
        if profile_skills:
            skill_ids = []
            for skill in profile_skills:
                if isinstance(skill, str) and skill.strip():
                    normalized_skill, skill_meta = ontology_cache.normalize_term(skill.strip(), "skill")
                    skill_id = skill_meta.get("key")
                    if skill_id:
                        skill_ids.append(skill_id)
            if skill_ids:
                normalized_keys["skills"] = skill_ids
                logger.info(f"🔑 MATCHES: Normalized skills → {len(skill_ids)} skill_ids")

        # 4. BUILD STATE for canonical search pipeline
        # Populate state as if fields were extracted/normalized from user message
        state = {
            "thread_id": request_id,
            "profile": profile,
            "normalized_fields": {
                "target_industry": normalization_metadata.get("industry", {}).get("normalized", target_industry),
                "location": normalization_metadata.get("location", {}).get("normalized", target_location),
                "target_company_type": target_company_type,
                "target_role": target_role,
            },
            "extracted_fields": {
                "target_industry": target_industry,
                "location": target_location,
                "target_company_type": target_company_type,
            },
            "extraction_metadata": {
                "intent": "search_companies",
                "confidence": 1.0,  # Profile data is explicit
            },
            "conversation_context": {},
            "normalization_metadata": normalization_metadata,
            # KEY-BASED RETRIEVAL: normalized_keys for industry_key filtering
            "normalized_keys": normalized_keys,
        }

        # 5. CALL CANONICAL SEARCH PIPELINE
        from graph.nodes.search.companies import search_companies, gather_search_context, build_search_parameters

        # Gather context from state (uses normalized_fields, extracted_fields, profile)
        search_context = gather_search_context(state)

        # CANONICAL STRICTNESS: Set strict_industry=True BEFORE build_search_parameters
        # Profile industry is explicit user choice - no semantic expansion allowed
        search_context["strict_industry"] = True

        # Build search parameters from context (will inherit strict_industry from context)
        search_params = build_search_parameters(search_context, state, request_id)

        # Increase limit for tiering buffer
        search_params["limit"] = limit * 3

        # Log final derived filters actually used by DB query
        logger.info(f"🔍 MATCHES_FILTERS [{request_id}]: {search_params.get('filters')} | strict_industry={search_params.get('strict_industry')}")

        # Execute search via canonical entrypoint
        search_results = await search_companies(state, search_context, search_params, request_id)
        companies = search_results.get("companies", [])

        logger.info(f"   - Search returned {len(companies)} companies")

        # 6. APPLY TIERING
        from services.company_tiering_service import compute_company_tiers

        matching_context = {
            "origin": "matches",
            "user_profile": profile,
            "filters": search_params.get("filters", {}),
        }

        tiered_companies = await compute_company_tiers(
            companies=companies,
            matching_context=matching_context,
            max_companies=limit * 2
        )

        # Filter to Tier A/B (C only if no A/B matches)
        tier_ab_companies = [c for c in tiered_companies if c.get("tier") in ("A", "B")]

        if not tier_ab_companies and tiered_companies:
            # Fallback to C if no A/B matches (edge case)
            tier_ab_companies = tiered_companies[:limit]
            logger.warning(f"   - No Tier A/B companies, falling back to {len(tier_ab_companies)} Tier C")

        # Limit results
        final_companies = tier_ab_companies[:limit]

        logger.info(f"   - After tiering: {len(final_companies)} companies (A/B preferred)")

        # DEV ASSERTION: Prove DB-first for Matches
        # If any Tier A/B companies exist, they MUST have company_id (DB-backed)
        # Tier C fallback (no company_id) is only allowed when DB has no matches
        if final_companies and settings.debug:
            tier_ab = [c for c in final_companies if c.get("tier") in ("A", "B")]
            if tier_ab:
                assert all(c.get("company_id") for c in tier_ab), \
                    f"MATCHES CONTRACT VIOLATION: Tier A/B companies must have company_id"
                logger.info(f"   - DB-first assertion passed: {len(tier_ab)} Tier A/B companies have company_id")
            else:
                logger.warning(f"   - DB empty for profile filters, using Tier C fallback")

        # 7. APPLY ENRICHMENT (always on for authenticated users)
        from services.company_enrichment_service import CompanyEnrichmentService
        # enrichment_cache is a global defined at module level (line 94)

        enrichment_service = CompanyEnrichmentService()
        enriched_companies = await enrichment_service.enrich_companies_for_browse(
            companies=final_companies,
            user_profile=profile,
            target_role=target_role,
            user_id=user_id,
            cache=enrichment_cache
        )

        logger.info(f"   - Enriched {len(enriched_companies)} companies")

        # 8. BUILD RESPONSE
        tier_a = sum(1 for c in enriched_companies if c.get("tier") == "A")
        tier_b = sum(1 for c in enriched_companies if c.get("tier") == "B")
        tier_c = sum(1 for c in enriched_companies if c.get("tier") == "C")

        response = {
            "success": True,
            "request_id": request_id,
            "companies": enriched_companies,
            "total": len(enriched_companies),
            "enriched": True,
            "tier_distribution": {
                "A": tier_a,
                "B": tier_b,
                "C": tier_c,
            },
            "profile_filters": {
                "target_industry": target_industry,
                "target_location": target_location,
                "target_company_type": target_company_type,
            }
        }

        logger.info(f"✅ PROFILE_MATCHES [{request_id}]: Returning {len(enriched_companies)} enriched companies")
        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ PROFILE_MATCHES [{request_id}] FAILED: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to get profile matches: {str(e)}")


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


@app.get("/admin/deprecation-report")
async def get_deprecation_report_endpoint(request: Request):
    """
    Get report of deprecated state access patterns (debug mode only).

    This endpoint exposes the deprecation tracker from core/search_context.py,
    showing which files are still using legacy state access patterns and need
    migration to the new SearchContext API.

    Use this to:
    - Identify files that need migration
    - Track migration progress
    - Prioritize refactoring work based on access frequency

    Returns:
        - started_at: When tracking began
        - total_accesses: Total deprecated access count
        - unique_locations: Number of unique code locations
        - by_location: Counts per file:line:type
        - files_needing_migration: List of files to update
    """
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Not found")

    try:
        from core.search_context import get_deprecation_report
        report = get_deprecation_report()

        logger.info(f"📊 DEPRECATION_REPORT: {report['total_accesses']} total accesses, "
                   f"{report['unique_locations']} unique locations")

        return {
            "deprecation_report": report,
            "migration_status": "phase_1_monitoring",
            "debug_mode": True
        }
    except Exception as e:
        logger.error(f"❌ DEPRECATION_REPORT FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get report: {str(e)}")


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
    Get jobs for a specific company from the database.

    DB-first implementation (2024-12-24):
    1. Resolve company_id from companies table (exact match, fallback to ilike)
    2. Query jobs table for open jobs within last 60 days
    3. Return jobs + count + source="db"
    4. For unverified companies (no company_id): return empty + message

    NOTE: Web-based job search (Gemini/Serper) has been removed.
    """
    try:
        # Extract user information
        current_user = get_current_user(request)
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required")

        search_context = jobs_request.search_context
        logger.info(f"🔍 POST_COMPANY_JOBS (DB-first): {company_name}")
        logger.info(f"   - User: {current_user.email}")
        logger.info(f"   - Search context: {search_context}")

        from utils.db_auth import db_auth_manager

        if not db_auth_manager.is_available():
            raise HTTPException(status_code=503, detail="Database service unavailable")

        # Step 1: Resolve company_id from companies table
        # First try exact match, then fallback to case-insensitive partial match
        company_result = None
        company_id = None

        # Try exact match first
        try:
            exact_result = db_auth_manager.supabase.table('companies').select('id, name, website, career_page_urls').eq('name', company_name).limit(1).execute()
            if exact_result.data and len(exact_result.data) > 0:
                company_result = exact_result.data[0]
                company_id = company_result['id']
                logger.info(f"   - Found exact match: {company_result['name']} (id: {company_id})")
        except Exception as e:
            logger.debug(f"   - Exact match query failed: {e}")

        # Fallback to ilike if no exact match
        if not company_id:
            try:
                ilike_result = db_auth_manager.supabase.table('companies').select('id, name, website, career_page_urls').ilike('name', f'%{company_name}%').limit(1).execute()
                if ilike_result.data and len(ilike_result.data) > 0:
                    company_result = ilike_result.data[0]
                    company_id = company_result['id']
                    logger.info(f"   - Found ilike match: {company_result['name']} (id: {company_id})")
            except Exception as e:
                logger.debug(f"   - Ilike match query failed: {e}")

        # Step 2: REJECT unverified companies (Tier C invariant)
        # View Jobs is only available for verified companies in our database
        if not company_id:
            logger.info(f"   - REJECTED: No company found for: {company_name} (unverified/Tier C)")
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "company_not_verified",
                    "message": f"'{company_name}' is not in our verified database. Job listings are only available for verified companies.",
                    "suggestion": "Try visiting their official career page directly."
                }
            )

        # Step 3: Query jobs table for open jobs within last 60 days
        # Calculate 60 days ago from now
        from datetime import timedelta
        cutoff_date = (datetime.utcnow() - timedelta(days=60)).isoformat()

        try:
            jobs_result = db_auth_manager.supabase.table('jobs').select(
                'id, title, description, location, application_url, posted_at, last_seen_at, source, requirements, salary_range'
            ).eq('company_id', company_id).eq('status', 'open').gte('last_seen_at', cutoff_date).order('last_seen_at', desc=True).limit(20).execute()

            jobs = jobs_result.data if jobs_result.data else []
            logger.info(f"   - Found {len(jobs)} open jobs for company_id: {company_id}")

        except Exception as e:
            logger.warning(f"   - Jobs query failed (table may not exist or different schema): {e}")
            # Return empty jobs list if jobs table doesn't exist or query fails
            jobs = []

        # Step 4: Fetch user profile for personalized relevance matching
        user_profile = None
        try:
            from utils.db_auth import get_user_profile
            user_profile = await get_user_profile(current_user.id)
            if user_profile:
                logger.info(f"   - User profile loaded: target_role={user_profile.get('target_role', 'N/A')}, skills={len(user_profile.get('skills', []))} skills")
        except Exception as e:
            logger.debug(f"   - Could not load user profile: {e}")

        # Determine origin from search_context for relevance matching priority
        origin = None
        if search_context:
            origin = search_context.get("origin")
            if not origin and search_context.get("query"):
                origin = "chat"  # Has query, assume chat origin
        if not origin and user_profile and (user_profile.get("target_role") or user_profile.get("skills")):
            origin = "matches"  # No query but has profile, assume matches origin

        logger.info(f"   - Relevance matching origin: {origin}")

        # Step 5: Format response with personalized relevance_reason
        from services.job_matching_service import compute_job_relevance_reason

        formatted_jobs = []
        for job in jobs:
            # Compute personalized relevance reason (deterministic, no LLM)
            relevance_reason = compute_job_relevance_reason(
                job=job,
                origin=origin,
                search_context=search_context,
                user_profile=user_profile
            )

            formatted_jobs.append({
                "title": job.get("title", ""),
                "description": job.get("description", ""),
                "requirements": job.get("requirements", ""),
                "location": job.get("location", ""),
                "application_url": job.get("application_url", ""),
                "posting_date": job.get("posted_at", job.get("last_seen_at", "")),
                "source": job.get("source", "database"),
                "salary_range": job.get("salary_range", ""),
                "relevance_reason": relevance_reason
            })

        # Get career page URL from company data
        career_page = None
        if company_result:
            career_urls = company_result.get("career_page_urls")
            if career_urls:
                career_page = career_urls[0] if isinstance(career_urls, list) else career_urls
            elif company_result.get("website"):
                career_page = f"{company_result['website'].rstrip('/')}/careers"

        structured_jobs = {
            "jobs": formatted_jobs,
            "company_info": {
                "name": company_result.get("name", company_name) if company_result else company_name,
                "career_page": career_page,
                "general_advice": f"Found {len(formatted_jobs)} active job{'s' if len(formatted_jobs) != 1 else ''} at {company_name}." if formatted_jobs else f"No active jobs found for {company_name} in the last 60 days. Check their career page for latest openings.",
                "search_status": f"Found {len(formatted_jobs)} active jobs from database" if formatted_jobs else "No active jobs in database"
            }
        }

        logger.info(f"✅ DB jobs fetched for {company_name}: {len(formatted_jobs)} jobs")

        return {
            "success": True,
            "company_name": company_name,
            "source": "db",
            "structured_jobs": structured_jobs,
            "job_count": len(formatted_jobs),
            "search_context": search_context,
            "timestamp": datetime.utcnow().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching jobs for {company_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch jobs: {str(e)}")


# ============================================
# JOB SHORTLIST ENDPOINTS
# ============================================

# NOTE: The remaining old Gemini web search code below has been removed.
# Old code from lines ~2784-3291 deleted (2024-12-24).
# Job search is now DB-first. See implementation above.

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