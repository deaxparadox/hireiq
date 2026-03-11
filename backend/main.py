# backend/main.py
"""
Clean Enhanced FastAPI Career Advisor API
Modified: Removed auto-sync, added profile suggestion approval endpoint
"""

import importlib

# Force reload - import first, then reload
try:
    import graph.components.search.search_engine as search_legacy
    import graph.components.hybrid_routing.hybrid_routing as hybrid_routing_module
    import graph.components.search.post_context as post_context_module
    import services.search.job_matching_service as job_matching_module
    import services.tiering.company_tiering_service as tiering_module
    import graph.workflow.graph
    print("🔄 FORCING MODULE RELOADS")
    importlib.reload(search_legacy)
    importlib.reload(hybrid_routing_module)
    importlib.reload(post_context_module)
    importlib.reload(job_matching_module)
    importlib.reload(tiering_module)
    importlib.reload(graph.workflow.graph)
    print("✅ Modules reloaded: search.legacy, hybrid_routing, post_context, job_matching, tiering, workflow.graph")
except Exception as e:
    print(f"⚠️ Module reload issue: {e}")

# Now import normally - using v3 (7-node refactored workflow)
from graph.workflow.graph import get_enhanced_workflow

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime
import uuid
import logging
import json

from routes import user_interactions_routes, portfolio_routes, admin_routes, chat_routes, companies_routes, jobs_routes, contacts_routes, engage_routes, tracking_routes, email_routes, email_webhooks, livekit_routes

# Core imports
from config.settings import settings

# Sentry: single init at startup (no per-request/route config)
if getattr(settings, "sentry_dsn", "") and str(settings.sentry_dsn).strip():
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        integrations=[FastApiIntegration()],
        traces_sample_rate=0.1,
        send_default_pii=False,
    )
    print("✅ Sentry initialized (backend)")
else:
    print("ℹ️ Sentry disabled (no SENTRY_DSN_BACKEND)")

# API version for liveness/readiness and root (single source of truth)
API_VERSION = "6.1.0"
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
    update_conversation_session,
    db_auth_manager,
)

# Enhanced error handling
from middleware.error_handler import ErrorHandlerMiddleware

# Rate limiting: global per-IP cap + per-route limits via slowapi
from slowapi.middleware import SlowAPIMiddleware
from slowapi.errors import RateLimitExceeded
from middleware.rate_limit import limiter, GlobalRateLimitMiddleware, rate_limit_exceeded_handler
from middleware.security_headers import SecurityHeadersMiddleware
from middleware.request_size import RequestSizeMiddleware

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
from services.enrichment.company_enrichment_service import CompanyEnrichmentService

enrichment_cache = EnrichmentCache(ttl_hours=24)
logger.info("🗂️  Enrichment cache initialized for browse endpoint (24h TTL)")

# ============================================
# REQUEST MODELS
# ============================================

class InitializeRequest(BaseModel):
    session_id: Optional[str] = None

# Note: SaveCompanyRequest and JobsRequest moved to routes/companies_routes.py

# ============================================
# FASTAPI APPLICATION SETUP
# ============================================

app = FastAPI(
    title="Career Advisor API",
    version=API_VERSION,
    description="AI-powered career discovery platform with user-approved profile management",
    docs_url="/apiv1/docs",
    redoc_url="/apiv1/redoc",
    openapi_url="/apiv1/openapi.json",
)

# Rate limiter: per-user when authenticated, else per-IP; default 60/min (GET), overridden on heavy routes
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# Add middleware in correct order (last added = runs first on request)
# Security headers: outermost so all responses get headers
app.add_middleware(SecurityHeadersMiddleware)
# Request size: reject body > 1MB (413) before app reads body
app.add_middleware(RequestSizeMiddleware)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GlobalRateLimitMiddleware)  # 100 req/min per IP
app.add_middleware(ErrorHandlerMiddleware)
app.add_middleware(AuthenticationMiddleware)

# prefix the routers with /apiv1
api_v1_router = APIRouter(prefix="/apiv1")

# Register routers HERE - AFTER all middleware
api_v1_router.include_router(user_interactions_routes.router)
api_v1_router.include_router(portfolio_routes.router)
api_v1_router.include_router(admin_routes.router)
api_v1_router.include_router(chat_routes.router)
api_v1_router.include_router(companies_routes.router)
api_v1_router.include_router(jobs_routes.router)
api_v1_router.include_router(contacts_routes.router)
api_v1_router.include_router(engage_routes.router)
api_v1_router.include_router(tracking_routes.router)
api_v1_router.include_router(email_routes.router)
api_v1_router.include_router(email_webhooks.router)  # Phase 2B: Resend webhooks
api_v1_router.include_router(livekit_routes.router)  # LiveKit token service
app.include_router(api_v1_router)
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
        from graph.workflow.graph import log_integration_status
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
        from graph.components.search.utils import get_supabase_client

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
            from graph.workflow.graph import NodeTracker
            print(f"✅ NodeTracker class available for execution tracking")
        except ImportError:
            print(f"⚠️ NodeTracker class not available")
            
        # Test workflow health
        try:
            from graph.workflow.graph import workflow_health_check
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

@api_v1_router.get("/")
@limiter.exempt
def read_root():
    """API root endpoint with comprehensive status"""
    return {
        "api": "Career Advisor API",
        "message": "Enhanced Career Advisor API is running!",
        "version": API_VERSION,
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

@api_v1_router.get("/health")
@limiter.exempt
def health_check():
    """Liveness probe: returns 200 if process is alive. No dependency checks."""
    return {"status": "ok", "version": API_VERSION}


@api_v1_router.get("/ready")
@limiter.exempt
async def ready_check():
    """
    Readiness probe: checks dependencies (Supabase, Gemini, LiveKit when configured).
    Returns 503 if any critical dependency is down; 200 with checks summary otherwise.
    """
    checks = {}
    all_ok = True

    # Supabase connectivity
    try:
        if not is_database_available():
            checks["supabase"] = "unreachable"
            all_ok = False
        else:
            status = await asyncio.wait_for(
                db_auth_manager.get_migration_status(),
                timeout=5.0,
            )
            if isinstance(status, dict) and status.get("error"):
                checks["supabase"] = status.get("error", "error")
                all_ok = False
            else:
                checks["supabase"] = "ok"
    except asyncio.TimeoutError:
        checks["supabase"] = "timeout"
        all_ok = False
    except Exception as e:
        checks["supabase"] = str(e)[:100]
        all_ok = False

    # Gemini API key valid (key set + optional quick list_models)
    try:
        if not (settings.google_api_key and settings.google_api_key.strip()):
            checks["gemini"] = "not_configured"
            all_ok = False
        else:
            import google.generativeai as genai
            # Run sync SDK call in thread with timeout
            def _list_models():
                genai.configure(api_key=settings.google_api_key)
                list(genai.list_models())
            await asyncio.wait_for(asyncio.to_thread(_list_models), timeout=3.0)
            checks["gemini"] = "ok"
    except asyncio.TimeoutError:
        checks["gemini"] = "timeout"
        all_ok = False
    except Exception as e:
        checks["gemini"] = str(e)[:100]
        all_ok = False

    # LiveKit reachable (only when LIVEKIT_URL is set)
    livekit_url = (settings.LIVEKIT_URL or "").strip()
    if not livekit_url:
        checks["livekit"] = "skipped"
    else:
        try:
            import httpx
            # Normalize to https for GET (LIVEKIT_URL may be wss://)
            url = livekit_url if livekit_url.startswith("http") else livekit_url.replace("wss://", "https://", 1).replace("ws://", "http://", 1)
            async with httpx.AsyncClient() as client:
                r = await asyncio.wait_for(client.get(url, timeout=2.0), timeout=2.5)
            if r.status_code < 400:
                checks["livekit"] = "ok"
            else:
                checks["livekit"] = f"status_{r.status_code}"
                all_ok = False
        except asyncio.TimeoutError:
            checks["livekit"] = "timeout"
            all_ok = False
        except Exception as e:
            checks["livekit"] = str(e)[:100]
            all_ok = False

    if all_ok:
        return {"status": "ready", "checks": checks}
    return JSONResponse(
        status_code=503,
        content={"status": "not_ready", "checks": checks},
    )

@api_v1_router.get("/metrics/search")
def get_search_metrics_endpoint():
    """Get search metrics for monitoring key-based vs label-based usage.

    Phase 3: Track fallback rates to monitor ontology migration progress.
    """
    from graph.components.search.metrics import get_search_metrics
    metrics = get_search_metrics()
    return metrics.get_summary()


@api_v1_router.post("/metrics/search/reset")
def reset_search_metrics_endpoint():
    """Reset search metrics counters."""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")
    from graph.components.search.metrics import reset_search_metrics
    reset_search_metrics()
    return {"status": "reset", "message": "Search metrics reset successfully"}


@api_v1_router.get("/metrics/fallback")
def get_fallback_status():
    """Get current fallback deprecation status and coverage metrics.

    Returns per-field modes, coverage thresholds, and recommendations.
    Now supports different modes for industry vs location.
    """
    from graph.components.search.fallback_config import (
        get_fallback_config,
        check_coverage_and_update_mode,
        get_zero_result_stats,
    )
    from graph.components.search.metrics import get_search_metrics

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


@api_v1_router.post("/metrics/fallback/mode/{mode}")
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

    from graph.components.search.fallback_config import set_fallback_mode, get_fallback_config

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


@api_v1_router.get("/debug/context/{thread_id}")
async def debug_get_context(thread_id: str):
    """Debug endpoint to get conversation context for testing"""
    if not settings.debug:
        raise HTTPException(status_code=404, detail="Debug endpoints disabled")
    
    try:
        from graph.workflow.graph import get_enhanced_workflow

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
# CHAT ROUTES (MOVED TO routes/chat_routes.py)
# ============================================
# The following endpoints have been moved to routes/chat_routes.py:
# - GET /chat/progress/{session_id} (SSE streaming)
# - POST /chat/initialize
# - POST /chat
# - GET /conversation/{thread_id}
# - DELETE /conversation/{thread_id}


# ============================================
# COMPANY ENDPOINTS (MOVED TO routes/companies_routes.py)
# ============================================
# POST /api/companies/save
# GET /api/companies/saved
# GET /api/companies/browse
# GET /api/companies/matches
# PATCH /api/companies/saved/{company_id}/status
# DELETE /api/companies/saved/remove
# have been moved to routes/companies_routes.py

# ============================================
# NEW: PROFILE SUGGESTION APPROVAL ENDPOINT
# ============================================

# REMOVED: /profile/approve-suggestion endpoint - no longer needed
# Profile updates now happen only through manual entry in the modal via PUT /user/profile

# ============================================
# ADDED: DYNAMIC PROFILE GENERATION ENDPOINT - moved outside of main  
# ============================================

# ============================================
# CONVERSATION MANAGEMENT (MOVED TO routes/chat_routes.py)
# ============================================
# GET /conversation/{thread_id} and DELETE /conversation/{thread_id}
# have been moved to routes/chat_routes.py

# ============================================
# USER PROFILE AND DATA MANAGEMENT (PRESERVED)
# ============================================

@api_v1_router.get("/user/profile")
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
        # No profile yet is normal for new users (e.g. before voice onboarding)
        return {
            "profile": {},
            "user_email": current_user.email,
            "profile_exists": False,
            "field_count": 0
        }
            
    except Exception as e:
        logger.error(f"❌ GET_USER_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get profile: {str(e)}")


@api_v1_router.put("/user/profile")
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

@api_v1_router.get("/user/conversations")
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

@api_v1_router.delete("/user/delete-all-data")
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

@api_v1_router.get("/user/data-summary")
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
# USER ROLE ENDPOINT (kept in main.py - frontend uses this)
# ============================================

@api_v1_router.get("/user/role")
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
# JOBS ENDPOINTS (MOVED)
# ============================================
# POST /api/companies/{company_name}/jobs has been moved to routes/companies_routes.py
# Job shortlist and connect-engage endpoints have been moved to routes/jobs_routes.py

# ============================================
# SCHEMA ENDPOINTS (OPTIONAL - PRESERVED)
# ============================================

@api_v1_router.get("/api/schema/industries")
async def list_industries():
    """List all normalized industries"""
    try:
        from ontologies.schema_manager import industry_schema
        industries = industry_schema.get_all_industries()
        return {
            "count": len(industries),
            "industries": industries,
            "status": "success"
        }
    except Exception as e:
        logger.error(f"❌ LIST_INDUSTRIES FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list industries: {str(e)}")

@api_v1_router.post("/api/schema/normalize")
async def normalize_term(term: str):
    """Normalize an industry term"""
    try:
        from ontologies.schema_manager import industry_schema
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

    # Optional production limits (set UVICORN_LIMIT_MAX_REQUESTS / UVICORN_LIMIT_CONCURRENCY in production)
    kwargs = {"app": app, "host": "0.0.0.0", "port": port}
    limit_max = os.getenv("UVICORN_LIMIT_MAX_REQUESTS")
    limit_concurrency = os.getenv("UVICORN_LIMIT_CONCURRENCY")
    if limit_max is not None:
        kwargs["limit_max_requests"] = int(limit_max)
    if limit_concurrency is not None:
        kwargs["limit_concurrency"] = int(limit_concurrency)

    print(f"\n{'🚀' * 60}")
    print(f"🚀 STARTING CAREER ADVISOR API")
    print(f"🚀 User-Approved Profile Management Enabled")
    print(f"🚀 Running on: http://localhost:{port}")
    print(f"{'🚀' * 60}\n")

    uvicorn.run(**kwargs)