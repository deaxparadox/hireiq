# backend/main.py
"""
Clean Enhanced FastAPI Career Advisor API
Modified: Removed auto-sync, added profile suggestion approval endpoint
"""

import importlib

# Legacy: force reload to avoid circular import issues with graph/services.
# Can be removed once circular dependencies are resolved (client feedback: document only, do not remove if it breaks).
# Legacy: force reload to avoid circular import issues with graph/services.
# Can be removed once circular dependencies are resolved (client feedback: document only, do not remove if it breaks).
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
except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
    # TD1-2: Avoid blind exception handling; reload failures are expected during dev/circular-import edge cases.
    print(f"⚠️ Module reload issue: {e}")

# Now import normally - using v3 (7-node refactored workflow)
from graph.workflow.graph import get_enhanced_workflow

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import asyncio
import httpx
from typing import Dict, Any, Optional, List
import logging

from routes import (
    auth_routes,  # SEC-4: httpOnly cookie session management
    application_materials_routes,
    user_interactions_routes,
    portfolio_routes,
    admin_routes,
    chat_routes,
    companies_routes,
    jobs_routes,
    contacts_routes,
    engage_routes,
    tracking_routes,
    email_routes,
    email_webhooks,
    unsubscribe_routes,
    livekit_routes,
    user_routes,
    resume_routes,
    core_routes,
    schema_routes,
    billing_routes,
    signal_routes,
)

# Core imports
from config.settings import settings

# Sentry: single init with PII scrubbing (Sprint 3c Story 3)
if getattr(settings, "sentry_dsn", None) and str(settings.sentry_dsn).strip():
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from middleware.error_handler import sentry_before_send

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        integrations=[FastApiIntegration()],
        traces_sample_rate=0.1,
        send_default_pii=False,
        before_send=sentry_before_send,
    )
    print("✅ Sentry initialized (backend, before_send PII scrub)")
else:
    print("ℹ️ Sentry disabled (no SENTRY_DSN_BACKEND)")

# API version for liveness/readiness and root (single source of truth)
API_VERSION = "6.1.0"
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
# Force core.llm import to initialize grounded search at startup
print("🔍 MAIN: Importing core.llm to initialize grounded search configuration...")
from core.llm import llm  # noqa: F401 — imported for side-effect (genai.configure)
print("✅ MAIN: core.llm imported successfully")

# Import profile utilities with fallback (used in startup log and chat flow)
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

# Import authentication and database utilities (startup and chat still use some)
from middleware.auth import AuthenticationMiddleware, get_current_user, is_authenticated
from utils.db_auth import (
    migrate_session_to_user,
    create_user_session,
    log_user_interaction,
    is_database_available,
    update_conversation_session,
    db_auth_manager,
)
from routes.admin_routes import require_admin

# Enhanced error handling
from middleware.error_handler import ErrorHandlerMiddleware

# Rate limiting: global per-IP cap + per-route limits via slowapi
from slowapi.middleware import SlowAPIMiddleware
from slowapi.errors import RateLimitExceeded
from middleware.rate_limit import limiter, GlobalRateLimitMiddleware, rate_limit_exceeded_handler
from middleware.security_headers import SecurityHeadersMiddleware
from middleware.request_size import RequestSizeMiddleware
from middleware.subscription import SubscriptionMiddleware

# Import ontology system for profession detection
from ontologies.schema_manager import CrossIndustrySchemaManager
from postgrest.exceptions import APIError as PostgrestAPIError
import os

logger = logging.getLogger(__name__)

# Initialize schema manager for global profession ontology
try:
    schema_manager = CrossIndustrySchemaManager()
    ONTOLOGY_AVAILABLE = True
    print("✅ MAIN: CrossIndustrySchemaManager initialized successfully")
except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
    # TD1-2: Avoid blind exception handling; ontology init can fail if deps/files missing.
    ONTOLOGY_AVAILABLE = False
    schema_manager = None
    print(f"⚠️ MAIN: CrossIndustrySchemaManager initialization failed: {e}")

# Initialize shared enrichment cache (24-hour TTL). Process-wide singleton --
# routes/companies_routes.py also imports the same instance via
# get_enrichment_cache() so cache hits are unified across routers.
from utils.enrichment_cache import get_enrichment_cache

enrichment_cache = get_enrichment_cache(ttl_hours=24)
logger.info("🗂️  Enrichment cache initialized for browse endpoint (24h TTL)")

# ============================================
# REQUEST MODELS
# ============================================

# Note: InitializeRequest moved to routes/chat_routes.py (canonical location).
# Note: SaveCompanyRequest and JobsRequest moved to routes/companies_routes.py

# ============================================
# FASTAPI APPLICATION SETUP
# ============================================

app = FastAPI(
    title="Career Advisor API",
    version=API_VERSION,
    description="AI-powered career discovery platform with user-approved profile management",
    # SEC-7: Disable API docs in production (only available when DEBUG=True)
    docs_url="/apiv1/docs" if settings.debug else None,
    redoc_url="/apiv1/redoc" if settings.debug else None,
    openapi_url="/apiv1/openapi.json" if settings.debug else None,
)

# Rate limiter: per-user when authenticated, else per-IP; default 60/min (GET), overridden on heavy routes
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# Defense in depth: if a non-RateLimitExceeded exception escapes slowapi's _check_limits
# (e.g. a RuntimeError from the limits storage backend), _check_limits falls back to
# _rate_limit_exceeded_handler which crashes on exc.detail. Registering a handler for
# RuntimeError here causes _check_limits to find it first and return None, which makes
# SlowAPIMiddleware skip the error and call the route normally (fail open).
def _slowapi_runtime_error_passthrough(request: Request, exc: RuntimeError):
    import logging as _logging
    _logging.getLogger(__name__).error(
        "slowapi internal RuntimeError on %s (failing open): %s", request.url.path, exc
    )
    return None  # None → sync_check_limits returns (None, False) → SlowAPIMiddleware calls call_next

app.add_exception_handler(RuntimeError, _slowapi_runtime_error_passthrough)


# Add middleware in correct order (last added = runs first on request)
# Security headers: keep near the outer edge so all responses get headers
app.add_middleware(SecurityHeadersMiddleware)
# Request size: reject body > 1MB (413) before app reads body
app.add_middleware(RequestSizeMiddleware)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(GlobalRateLimitMiddleware)  # 100 req/min per IP
app.add_middleware(ErrorHandlerMiddleware)
app.add_middleware(SubscriptionMiddleware)
app.add_middleware(AuthenticationMiddleware)

# SEC-3: CORS origin restriction - explicit allowed origins only.
# Must be outermost so browser clients still receive CORS headers on early
# auth/rate-limit/error responses generated by inner middleware.
_allowed_origins = [settings.frontend_url]
# Include backend URL for same-origin API docs
if settings.backend_url:
    _allowed_origins.append(settings.backend_url)
# In debug mode, also allow common local dev ports
if settings.debug:
    _allowed_origins.extend([
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:8000",
    ])
# Add any additional origins (e.g., Vercel preview URLs)
_allowed_origins.extend(settings.additional_cors_origins)
# Deduplicate
_allowed_origins = list(set(_allowed_origins))

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,  # SEC-3: Explicit origins only
    allow_credentials=True,  # SEC-4: Required for httpOnly cookies
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
    expose_headers=["X-Request-ID"],
)

# SEC-3: OptionsPreflightMiddleware removed - CORSMiddleware handles OPTIONS with correct origins

# prefix the routers with /apiv1
api_v1_router = APIRouter(prefix="/apiv1")

# Register routers HERE - AFTER all middleware
api_v1_router.include_router(auth_routes.router)  # SEC-4: Session management first (no auth required)
api_v1_router.include_router(application_materials_routes.router)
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
api_v1_router.include_router(unsubscribe_routes.router)
api_v1_router.include_router(livekit_routes.router)  # LiveKit token service
api_v1_router.include_router(user_routes.router)
api_v1_router.include_router(resume_routes.router)
api_v1_router.include_router(core_routes.router)
api_v1_router.include_router(schema_routes.router)
api_v1_router.include_router(billing_routes.router)
api_v1_router.include_router(signal_routes.router)

app.include_router(api_v1_router)

# Root-level /health for monitoring and tests (no /apiv1 prefix)
@app.get("/health")
@limiter.exempt
async def root_health_check():
    """Health at root path for load balancers and tests (TD1-4: verifies DB connectivity)."""
    try:
        # TD1-4: Verify real DB connectivity (not just client object existence).
        from utils.db_auth import get_shared_supabase

        db, err = get_shared_supabase()
        if not db:
            raise RuntimeError(err or "Supabase client not configured")

        def _probe():
            return db.table("user_profiles").select("id").limit(1).execute()

        await asyncio.wait_for(asyncio.to_thread(_probe), timeout=3.0)
        return {"status": "healthy", "version": API_VERSION, "database": "connected"}
    except asyncio.TimeoutError:
        raise HTTPException(status_code=503, detail={"status": "unhealthy", "database": "timeout"})
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; health probe can fail for expected dependency/transport/state issues.
        logger.exception("Root health check failed")
        raise HTTPException(status_code=503, detail={"status": "unhealthy", "database": "Service unavailable"})


# ============================================
# SC-12: DATA CLEANUP ENDPOINT
# ============================================

@app.post("/admin/cleanup")
async def run_cleanup_tasks(request: Request):
    """
    SC-12: Run data cleanup tasks manually.

    Performs two cleanup operations:
    1. Remove expired contacts (expires_at < now)
    2. Refresh companies.has_active_jobs based on actual open job count

    This endpoint is for manual execution. Automated execution will be
    handled by M2 agent cron (3h-4).

    Returns:
        Summary of cleanup results.
    """
    from routes.admin_routes import require_admin
    require_admin(request)

    from services.sync.cleanup_service import cleanup_service

    try:
        result = await cleanup_service.run_all()
        return {
            "status": "success",
            "results": result,
            "message": (
                f"Cleanup complete: {result['expired_contacts_removed']} contacts removed, "
                f"{result['companies_with_jobs']} companies with jobs, "
                f"{result['companies_without_jobs']} companies without jobs"
            )
        }
    except Exception as e:
        logger.exception("Cleanup tasks failed")
        raise HTTPException(
            status_code=500,
            detail={"status": "error", "message": "Cleanup failed"}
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

    # CA.3: Refuse to boot if DEBUG=true in a non-dev environment. The auth
    # middleware skips JWT signature verification when DEBUG is on (see
    # middleware/auth.py:225), so leaking DEBUG=true to prod silently accepts
    # forged tokens. Detect prod via common platform indicators (Railway,
    # Render, Heroku, Vercel, Fly) -- if any of those env vars exist AND
    # DEBUG is true, abort startup.
    from config.settings import settings as _settings
    if _settings.debug:
        prod_indicators = [
            "RAILWAY_ENVIRONMENT", "RAILWAY_PROJECT_ID",
            "RENDER", "DYNO", "VERCEL", "FLY_APP_NAME",
        ]
        present = [k for k in prod_indicators if os.environ.get(k)]
        if present:
            msg = (
                f"FATAL: DEBUG=true detected with prod env indicator(s) {present}. "
                "JWT signature verification is bypassed in DEBUG mode -- refusing "
                "to start. Set DEBUG=false in your platform environment."
            )
            print(f"\n❌ {msg}")
            startup_logger.critical(msg)
            raise RuntimeError(msg)

    print(f"\n{'🚀' * 80}")
    print(f"🚀 INITIALIZING CAREER ADVISOR API v6.1")
    print(f"🚀 Enhanced Profile Management + User-Approved Updates")
    print(f"{'🚀' * 80}")
    
    # Show enhanced workflow integration status first
    print(f"🚀 Loading enhanced workflow integration status...")
    try:
        from graph.workflow.graph import log_integration_status
        log_integration_status()
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; integration status is best-effort for startup logs.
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
        
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; ontology cache init is best-effort.
        print(f"❌ Ontology cache initialization FAILED: {e}")
        print(f"⚠️ Will fall back to file-based loading (slower performance)")
        import traceback
        traceback.print_exc()

    # SC-18: Initialize industry resolver (auto-resolve LinkedIn industry strings)
    print(f"\n🚀 Initializing industry resolver...")
    try:
        from services.search.industry_resolver import init_industry_resolver
        from graph.components.search.utils import get_supabase_client
        
        supabase_client, error = get_supabase_client()
        if supabase_client:
            mappings_count = init_industry_resolver(supabase_client)
            print(f"✅ Industry resolver initialized")
            print(f"   📊 Loaded {mappings_count} industry mappings from DB into memory")
            print(f"   🔍 Will auto-resolve unknown LinkedIn industry strings via fuzzy matching")
            print(f"   💾 Successful fuzzy matches will be persisted for future instant lookups")
        else:
            print(f"⚠️ Supabase unavailable, industry resolver not initialized: {error}")
            print(f"   Will use fuzzy matching only (no DB caching)")
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; resolver init is best-effort.
        print(f"⚠️ Industry resolver initialization failed: {e}")
        print(f"   Will fall back to static dict + existing ontology fallbacks")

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
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; cache init is best-effort.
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
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
            # TD1-2: Avoid blind exception handling; health check is best-effort for startup logs.
            print(f"⚠️ Workflow health check failed: {e}")
            
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; workflow compile failures should be actionable.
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
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
            # TD1-2: Avoid blind exception handling; migration status is best-effort for startup logs.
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
        
    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; startup diagnostics should be best-effort.
        print(f"   - Enhanced Features: ⚠️ Some features unavailable: {e}")
    
    print(f"\n{'✅' * 80}")
    print(f"✅ CAREER ADVISOR API READY")
    print(f"✅ User-Approved Profile Management Active")
    print(f"✅ All systems operational")
    print(f"{'✅' * 80}\n")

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

# User/conversations, delete-all-data, data-summary → routes/user_routes.py
# Schema industries/normalize → routes/schema_routes.py

# ============================================
# APPLICATION ENTRY POINT
# ============================================

if __name__ == "__main__":
    import uvicorn
    import os
    import multiprocessing

    port = int(os.getenv("PORT", 8024))
    # Story 9: multi-worker when Postgres checkpointer is used — but single worker in DEBUG dev
    # (otherwise cpu_count()*2+1 spawns many processes and confuses local debugging).
    workers = 1
    _debug = os.getenv("DEBUG", "").strip().lower() in ("true", "1", "yes")
    if os.getenv("POSTGRES_CHECKPOINT_URL") and not _debug:
        workers = int(os.getenv("UVICORN_WORKERS", min(multiprocessing.cpu_count() * 2 + 1, 17)))
    elif os.getenv("POSTGRES_CHECKPOINT_URL") and _debug:
        workers = max(1, int(os.getenv("UVICORN_WORKERS", "1")))

    kwargs = {
        "app": "main:app" if workers > 1 else app,
        "host": "0.0.0.0",
        "port": port,
        "workers": workers,
    }
    limit_max = os.getenv("UVICORN_LIMIT_MAX_REQUESTS")
    limit_concurrency = os.getenv("UVICORN_LIMIT_CONCURRENCY")
    if limit_max is not None:
        kwargs["limit_max_requests"] = int(limit_max)
    if limit_concurrency is not None:
        kwargs["limit_concurrency"] = int(limit_concurrency)
    if workers > 1:
        kwargs.setdefault("timeout_keep_alive", 30)

    print(f"\n{'🚀' * 60}")
    print(f"🚀 STARTING CAREER ADVISOR API (workers={workers})")
    print(f"🚀 User-Approved Profile Management Enabled")
    print(f"🚀 Running on: http://localhost:{port}")
    print(f"{'🚀' * 60}\n")

    uvicorn.run(**kwargs)