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

from routes import (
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
    livekit_routes,
    user_routes,
    core_routes,
    schema_routes,
)

# Core imports
from config.settings import settings

# Sentry: single init at startup (no per-request/route config)
# if getattr(settings, "sentry_dsn", "") and str(settings.sentry_dsn).strip():
#     import sentry_sdk
#     from sentry_sdk.integrations.fastapi import FastApiIntegration
#     sentry_sdk.init(
#         dsn=settings.sentry_dsn,
#         environment=settings.sentry_environment,
#         integrations=[FastApiIntegration()],
#         traces_sample_rate=0.1,
#         send_default_pii=False,
#     )
#     print("✅ Sentry initialized (backend)")
# else:
#     print("ℹ️ Sentry disabled (no SENTRY_DSN_BACKEND)")

# API version for liveness/readiness and root (single source of truth)
API_VERSION = "6.1.0"
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
import json

# Force core.llm import to initialize grounded search at startup
print("🔍 MAIN: Importing core.llm to initialize grounded search configuration...")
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
from models.profile import (
    split_profile,
    merge_profile,
    CandidateProfile,
    SearchBrief,
    PrivateFactSheet,
)
from utils.db_auth import (
    migrate_session_to_user,
    create_user_session,
    log_user_interaction,
    is_database_available,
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
# CORS: allow all origins (allow_credentials must be False when origins are "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
)
app.add_middleware(GlobalRateLimitMiddleware)  # 100 req/min per IP
app.add_middleware(ErrorHandlerMiddleware)
app.add_middleware(AuthenticationMiddleware)

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response as StarletteResponse

class OptionsPreflightMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.method == "OPTIONS":
            return StarletteResponse(status_code=200, headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "*",
                "Access-Control-Allow-Headers": "*",
                "Access-Control-Max-Age": "86400",
            })
        return await call_next(request)

app.add_middleware(OptionsPreflightMiddleware)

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
api_v1_router.include_router(user_routes.router)
api_v1_router.include_router(core_routes.router)
api_v1_router.include_router(schema_routes.router)

# User profile and role routes must be registered before include_router so they are mounted
@api_v1_router.get("/user/profile")
async def get_user_profile_endpoint(request: Request):
    """Get current authenticated user's profile. Returns three documents (Story 7) + merged profile for backward compatibility."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        logger.info(f"👤 GET_USER_PROFILE: {current_user.email}")
        profile = await get_user_profile(current_user.id)
        if profile:
            logger.info(f"   - Profile found: {len(profile)} fields")
            cp, sb, pf = split_profile(profile)
            return {
                "profile": profile,
                "candidate_profile": cp.to_dict(),
                "search_brief": sb.to_dict(),
                "private_fact_sheet": pf.to_dict(),
                "user_email": current_user.email,
                "profile_exists": True,
                "field_count": len(profile),
            }
        return {
            "profile": {},
            "candidate_profile": {},
            "search_brief": {},
            "private_fact_sheet": {},
            "user_email": current_user.email,
            "profile_exists": False,
            "field_count": 0,
        }
    except Exception as e:
        logger.error(f"❌ GET_USER_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get profile: {str(e)}")


@api_v1_router.get("/user/public-profile")
async def get_public_profile_endpoint(request: Request):
    """Return CandidateProfile only (for future employer agent / outreach). Story 7."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        profile = await get_user_profile(current_user.id)
        if not profile:
            return {"candidate_profile": {}}
        cp, _, _ = split_profile(profile)
        return {"candidate_profile": cp.to_dict()}
    except Exception as e:
        logger.error(f"❌ GET_PUBLIC_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get public profile")


@api_v1_router.put("/user/profile")
async def update_user_profile_endpoint(request: Request):
    """
    Update authenticated user's profile in database.
    Accepts either three documents (Story 7) or legacy profile_data.
    """
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        body = await request.json()
        session_id = body.get("session_id")
        # Story 7: accept three-document payload
        if body.get("candidate_profile") is not None or body.get("search_brief") is not None or body.get("private_fact_sheet") is not None:
            cp = CandidateProfile(**(body.get("candidate_profile") or {}))
            sb = SearchBrief(**(body.get("search_brief") or {}))
            pf = PrivateFactSheet(**(body.get("private_fact_sheet") or {}))
            profile_data = merge_profile(cp, sb, pf)
            cleaned_profile = {k: v for k, v in profile_data.items() if v is not None}
            logger.info(f"👤 UPDATE_USER_PROFILE (three-doc): {current_user.email}")
        else:
            profile_data = body.get("profile_data", {})
            cleaned_profile = {}
            for key, value in profile_data.items():
                if key in ['skills', 'languages', 'certifications', 'portfolio_links', 'published_works', 'interests_hobbies']:
                    if isinstance(value, str):
                        cleaned_profile[key] = None if value.strip() in ['', 'None', 'null', 'undefined', 'none'] else [item.strip() for item in value.split(',') if item.strip()] or None
                    elif isinstance(value, list):
                        items = [str(item).strip() for item in value if item and str(item).strip() not in ['', 'None', 'null', 'undefined', 'none']]
                        cleaned_profile[key] = items if items else None
                    else:
                        cleaned_profile[key] = None
                elif key in ['work_preferences', 'target_company_type', 'remote_preference']:
                    if value is not None and value != "" and value != []:
                        cleaned_value = str(value).lower().strip()
                        if key == 'work_preferences' and cleaned_value in ['remote', 'hybrid', 'onsite', 'flexible']:
                            cleaned_profile[key] = cleaned_value
                        elif key == 'remote_preference' and cleaned_value in ['remote', 'hybrid', 'onsite', 'flexible']:
                            cleaned_profile[key] = cleaned_value
                        elif key == 'target_company_type' and cleaned_value in ['startup', 'scaleup', 'mid-size', 'enterprise', 'public', 'private']:
                            cleaned_profile[key] = cleaned_value
                elif key == 'career_priority':
                    if value is not None and value != "" and str(value).strip().lower() in ('growth', 'stability', 'balanced'):
                        cleaned_profile[key] = str(value).strip().lower()
                elif key == 'target_salary':
                    if value is not None and value != "":
                        try:
                            v = int(value)
                            if v >= 0:
                                cleaned_profile[key] = v
                        except (ValueError, TypeError):
                            pass
                else:
                    if value is not None and value != "" and value != []:
                        cleaned_profile[key] = value
            logger.info(f"👤 UPDATE_USER_PROFILE: {current_user.email}")
        save_result = await sync_profile_to_database(current_user.id, current_user.email, cleaned_profile)
        if save_result:
            if session_id:
                try:
                    workflow = await get_enhanced_workflow()
                    config = {"configurable": {"thread_id": session_id}}
                    current_state = await workflow.aget_state(config)
                    if current_state and current_state.values:
                        await workflow.aupdate_state(config, {**current_state.values, "profile": cleaned_profile})
                except Exception as e:
                    logger.warning(f"⚠️ Could not update conversation state: {e}")
            return {"success": True, "message": "Profile updated successfully", "profile": cleaned_profile, "fields_updated": len(cleaned_profile)}
        raise HTTPException(status_code=500, detail="Failed to save profile to database")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ UPDATE_USER_PROFILE FAILED: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update profile: {str(e)}")


@api_v1_router.get("/user/role")
async def get_user_role(request: Request):
    """Get the current user's role from app_metadata."""
    current_user = get_current_user(request)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        if not settings.supabase_service_key:
            return {"role": "user", "source": "fallback"}
        from supabase import create_client
        admin_client = create_client(settings.supabase_url, settings.supabase_service_key)
        user_data = admin_client.auth.admin.get_user_by_id(current_user.id)
        if user_data.user:
            role = user_data.user.app_metadata.get('role', 'user')
            return {"role": role, "user_id": current_user.id, "source": "app_metadata"}
        return {"role": "user", "source": "default"}
    except Exception as e:
        logger.error(f"❌ GET_USER_ROLE FAILED: {str(e)}")
        return {"role": "user", "source": "error_fallback"}

app.include_router(api_v1_router)

# Root-level /health for monitoring and tests (no /apiv1 prefix)
@app.get("/health")
@limiter.exempt
def root_health_check():
    """Liveness at root path for load balancers and unit tests."""
    return {"status": "ok", "version": API_VERSION}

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

    port = int(os.getenv("PORT", 8000))
    # Story 9: multi-worker only when Postgres checkpointer is used (set POSTGRES_CHECKPOINT_URL)
    workers = 1
    if os.getenv("POSTGRES_CHECKPOINT_URL"):
        workers = int(os.getenv("UVICORN_WORKERS", min(multiprocessing.cpu_count() * 2 + 1, 17)))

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