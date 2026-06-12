# backend/main.py
"""
Clean Enhanced FastAPI Career Advisor API
Modified: Removed auto-sync, added profile suggestion approval endpoint
"""

import importlib

# Now import normally - using v3 (7-node refactored workflow)
from graph.workflow.graph import get_enhanced_workflow

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import asyncio
import httpx
from typing import Dict, Any, Optional, List
import logging

logger = logging.getLogger(__name__)

from routes import (
    auth_routes,  # SEC-4: httpOnly cookie session management
    application_materials_routes,
    user_interactions_routes,
    portfolio_routes,
    admin_routes,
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
    billing_routes,
    signal_routes,
    digest_routes,
    referral_routes,
    salary_routes,
    notifications_routes,
    retention_routes,
)
from routes.chat_routes import router as chat_router
from employer.routes.employer_routes import router as employer_router, admin_router as employer_admin_router
from employer.routes.discovery_routes import router as employer_discovery_router
from employer.routes.jd_review_routes import router as jd_review_router
from employer.routes.alignment_routes import router as alignment_router
from employer.routes.evaluation_routes import router as evaluation_router
from employer.routes.interview_routes import router as interview_router
from employer.routes.offer_routes import router as offer_router
from employer.routes.interest_routes import router as employer_interest_router
from employer.routes.arika_chat_routes import router as employer_arika_router
from employer.routes.pipeline_routes import router as employer_pipeline_router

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
    logger.info("Sentry initialized (backend, before_send PII scrub)")
else:
    logger.info("Sentry disabled (no SENTRY_DSN_BACKEND)")

from config.version import APP_VERSION as API_VERSION
from models.profile import ChatMessage, ChatResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
# Force core.llm import to initialize grounded search at startup
logger.info("MAIN: Importing core.llm to initialize grounded search configuration...")
from core.llm import llm  # noqa: F401 — imported for side-effect (genai.configure)
logger.info("MAIN: core.llm imported successfully")

# Import profile utilities with fallback (used in startup log and chat flow)
try:
    from utils.profile_sanitizer import prepare_profile_for_frontend, prepare_extracted_for_profile
    PROFILE_SANITIZER_AVAILABLE = True
    logger.info("MAIN: Profile sanitizer import SUCCESS")
except ImportError:
    PROFILE_SANITIZER_AVAILABLE = False
    logger.warning("MAIN: Profile sanitizer not found, using fallback")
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
from middleware.request_id import RequestIDMiddleware, configure_logging, current_request_id

# Audit D7: configure structured logging + request_id filter at import time
# so the very early startup log lines (Sentry init, ontology cache, etc.)
# also pick up the right format. Idempotent — startup_event re-runs it
# safely and prod sets LOG_FORMAT=json there too.
configure_logging(level=logging.INFO)

# Import ontology system for profession detection
from ontologies.schema_manager import CrossIndustrySchemaManager
from postgrest.exceptions import APIError as PostgrestAPIError
import os

# Initialize schema manager for global profession ontology
try:
    schema_manager = CrossIndustrySchemaManager()
    ONTOLOGY_AVAILABLE = True
    logger.info("MAIN: CrossIndustrySchemaManager initialized successfully")
except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
    # TD1-2: Avoid blind exception handling; ontology init can fail if deps/files missing.
    ONTOLOGY_AVAILABLE = False
    schema_manager = None
    logger.warning("MAIN: CrossIndustrySchemaManager initialization failed: %s", e)

# Initialize shared enrichment cache (24-hour TTL). Process-wide singleton --
# routes/companies_routes.py also imports the same instance via
# get_enrichment_cache() so cache hits are unified across routers.
from utils.enrichment_cache import get_enrichment_cache

enrichment_cache = get_enrichment_cache(ttl_hours=24)
logger.info("🗂️  Enrichment cache initialized for browse endpoint (24h TTL)")

# ============================================
# REQUEST MODELS
# ============================================

# Note: InitializeRequest was in legacy chat_routes.py (deleted).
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
    return JSONResponse(
        status_code=503,
        content={"detail": "Service temporarily unavailable. Please try again."},
    )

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
        "http://localhost:3002",
        "http://localhost:3003",
        "http://localhost:3004",
        "http://localhost:8000",
        "http://localhost:8001",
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

# Audit D7: RequestIDMiddleware sits OUTERMOST (added last = runs first) so
# every inner middleware (auth, errors, rate limiting, CORS preflight) logs
# under the right request_id. The middleware also echoes the ID on the
# response header — CORS expose_headers above already includes it so the
# frontend can read X-Request-ID from cross-origin responses.
app.add_middleware(RequestIDMiddleware)

# SEC-3: OptionsPreflightMiddleware removed - CORSMiddleware handles OPTIONS with correct origins

# prefix the routers with /apiv1
api_v1_router = APIRouter(prefix="/apiv1")

# Register routers HERE - AFTER all middleware
api_v1_router.include_router(auth_routes.router)  # SEC-4: Session management first (no auth required)
api_v1_router.include_router(application_materials_routes.router)
api_v1_router.include_router(user_interactions_routes.router)
api_v1_router.include_router(portfolio_routes.router)
api_v1_router.include_router(admin_routes.router)
api_v1_router.include_router(chat_router)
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
api_v1_router.include_router(billing_routes.router)
api_v1_router.include_router(signal_routes.router)
api_v1_router.include_router(digest_routes.router)
api_v1_router.include_router(referral_routes.router)
api_v1_router.include_router(salary_routes.router)
api_v1_router.include_router(notifications_routes.router)
api_v1_router.include_router(retention_routes.router)
api_v1_router.include_router(employer_router)          # Employer bounded context
api_v1_router.include_router(employer_admin_router)    # Admin: employer verification
api_v1_router.include_router(employer_discovery_router)  # E-MVP-2: candidate discovery
api_v1_router.include_router(jd_review_router)           # S3: JD review workflow
api_v1_router.include_router(alignment_router)           # S3-08: Role alignment review (Enterprise Pack)
api_v1_router.include_router(evaluation_router)          # S4: Team evaluation
api_v1_router.include_router(interview_router)           # S5: Interview workflow
api_v1_router.include_router(offer_router)               # S5: Offers + debriefs + prep packs
api_v1_router.include_router(employer_interest_router)   # E-MVP-2: express interest + consent
api_v1_router.include_router(employer_arika_router)      # E-MVP-2: Ask Arika about candidate
api_v1_router.include_router(employer_pipeline_router)   # E-MVP-3: Candidate pipeline

app.include_router(api_v1_router)

# Audit E1: legacy /apiv1/api/* alias. The router definitions no longer carry
# a redundant /api/ prefix — paths are now /apiv1/<resource>/... — but
# external integrations still pointing at /apiv1/api/<resource>/... (Stripe
# webhook, GitHub Actions cron, mobile clients that haven't redeployed)
# must keep working through the transition. We re-include every router
# under /apiv1/api so the old URLs continue to serve. Once all external
# consumers are migrated, delete this block.
_api_legacy_router = APIRouter(prefix="/apiv1/api")
_api_legacy_router.include_router(auth_routes.router)
_api_legacy_router.include_router(application_materials_routes.router)
_api_legacy_router.include_router(user_interactions_routes.router)
_api_legacy_router.include_router(portfolio_routes.router)
_api_legacy_router.include_router(admin_routes.router)
_api_legacy_router.include_router(chat_router)
_api_legacy_router.include_router(companies_routes.router)
_api_legacy_router.include_router(jobs_routes.router)
_api_legacy_router.include_router(contacts_routes.router)
_api_legacy_router.include_router(engage_routes.router)
_api_legacy_router.include_router(tracking_routes.router)
_api_legacy_router.include_router(email_routes.router)
_api_legacy_router.include_router(email_webhooks.router)
_api_legacy_router.include_router(unsubscribe_routes.router)
_api_legacy_router.include_router(livekit_routes.router)
_api_legacy_router.include_router(user_routes.router)
_api_legacy_router.include_router(resume_routes.router)
_api_legacy_router.include_router(core_routes.router)
_api_legacy_router.include_router(billing_routes.router)
_api_legacy_router.include_router(signal_routes.router)
_api_legacy_router.include_router(digest_routes.router)
_api_legacy_router.include_router(referral_routes.router)
_api_legacy_router.include_router(salary_routes.router)
_api_legacy_router.include_router(notifications_routes.router)
_api_legacy_router.include_router(retention_routes.router)
app.include_router(_api_legacy_router, include_in_schema=False)

# Root-level /health for monitoring and tests (no /apiv1 prefix)
@app.get("/health")
@limiter.exempt
async def root_health_check():
    """Health probe used by Railway / load balancers.

    Audit CR-8: probes the three dependencies that, when missing,
    materially degrade request handling:

      - DB (Supabase): a pod with no DB is fully broken → 503.
      - Redis: distributed locks + slowapi rate limiting fall back to
        no-op / in-memory when Redis is gone. The pod still serves
        traffic, but per-pod counters lose their shared meaning.
        Returns `status="degraded"` (200) so the LB keeps routing but
        ops sees the signal.
      - Gemini: only a config check (`bool(settings.google_api_key)`);
        an actual API call here would be expensive on every probe.

    Response shape:
      { "status": "healthy" | "degraded" | "unhealthy",
        "version": ..., "checks": { "database": ..., "redis": ...,
        "gemini": ... } }
    """
    checks: dict[str, str] = {}

    # DB — hard requirement
    try:
        from utils.db_auth import get_shared_supabase

        db, err = await get_shared_supabase()
        if not db:
            raise RuntimeError(err or "Supabase client not configured")

        await asyncio.wait_for(
            db.table("user_profiles").select("id").limit(1).execute(),
            timeout=3.0,
        )
        checks["database"] = "ok"
    except asyncio.TimeoutError:
        checks["database"] = "timeout"
        raise HTTPException(
            status_code=503,
            detail={"status": "unhealthy", "checks": checks, "version": API_VERSION},
        )
    except (PostgrestAPIError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError):
        logger.exception("Root health check: DB probe failed")
        checks["database"] = "error"
        raise HTTPException(
            status_code=503,
            detail={"status": "unhealthy", "checks": checks, "version": API_VERSION},
        )

    # Redis — soft requirement (degraded, not unhealthy)
    try:
        from utils.redis_client import get_redis

        r = await asyncio.wait_for(get_redis(), timeout=1.0)
        if r is None:
            # REDIS_URL absent OR initial connect failed earlier; either
            # way, locks + rate limit are running on their fallbacks.
            checks["redis"] = "unavailable"
        else:
            pong = await asyncio.wait_for(r.ping(), timeout=0.2)
            checks["redis"] = "ok" if pong else "no-pong"
    except (asyncio.TimeoutError, RuntimeError, ConnectionError, OSError):
        # Don't log.exception — Redis being down isn't a 503 condition
        # and we don't want to spam Sentry every health probe.
        checks["redis"] = "error"

    # Gemini — config-only check (no API call per probe)
    try:
        from config.settings import settings

        checks["gemini"] = "configured" if settings.google_api_key else "missing"
    except (ImportError, AttributeError, RuntimeError):
        checks["gemini"] = "error"

    degraded = any(v not in {"ok", "configured"} for v in checks.values())
    status = "degraded" if degraded else "healthy"
    return {"status": status, "version": API_VERSION, "checks": checks}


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

    # Audit D7: structured logging + per-request correlation. configure_logging
    # is idempotent — safe to re-run on startup. Format is plain-text by
    # default; set LOG_FORMAT=json in prod env for JSON output that log
    # aggregators (Datadog/Loki/CloudWatch) can index by request_id, user_id,
    # called_from, etc.
    configure_logging(level=logging.INFO)
    startup_logger = logging.getLogger(__name__)

    # Initialize async Supabase clients (must be first — other startup steps use them)
    try:
        await db_auth_manager.initialize()
        startup_logger.info("Redis: Supabase async clients initialized")
    except Exception as e:
        startup_logger.warning("Supabase async client initialization failed: %s", e)

    # Initialize Redis (graceful — no-op if REDIS_URL unset)
    try:
        from utils.redis_client import get_redis
        await get_redis()
        startup_logger.info("✅ Redis: connection probed at startup")
    except Exception as e:
        startup_logger.warning("⚠️ Redis startup probe failed (continuing without Redis): %s", e)

    # Audit CR-9 / A2: probe for the four tables that code paths reference
    # but that may not exist in this environment. Each call site already
    # try/excepts → degrades silently — that's how the audit found the
    # gap. Probing here turns silent into loud: ops sees one ERROR line
    # at startup naming the missing table + the feature it gates, instead
    # of users hitting "feature looks like it worked" at runtime.
    try:
        from utils.db_auth import get_shared_supabase

        db_client, db_err = await get_shared_supabase()
        if db_client is None:
            startup_logger.warning(
                "⚠️ A2 startup probe skipped — Supabase client unavailable (%s)", db_err
            )
        else:
            OPTIONAL_TABLES: list[tuple[str, str]] = [
                ("referral_codes",      "referral codes (Trajectry CTA in outreach footer)"),
                ("referral_clicks",     "referral click tracking"),
                ("digest_preferences",  "weekly/daily digest scheduler"),
                ("job_pipeline",        "intent-tracking on apply/save_for_later"),
            ]
            for table, feature in OPTIONAL_TABLES:
                try:
                    await db_client.table(table).select("*").limit(1).execute()
                    startup_logger.info("✅ Optional table present: %s", table)
                except (PostgrestAPIError, httpx.HTTPError, RuntimeError, ValueError, KeyError) as probe_exc:
                    msg = str(probe_exc).lower()
                    if "does not exist" in msg or "schema cache" in msg or "could not find" in msg:
                        startup_logger.warning(
                            "MISSING_OPTIONAL_TABLE table=%s feature=%r — "
                            "no-op until migration is shipped (P-112).",
                            table, feature,
                        )
                    else:
                        # Some other error (transient network, RLS, etc.) —
                        # don't turn that into a missing-table assertion.
                        startup_logger.warning(
                            "⚠️ A2 probe for %s returned an unexpected error (likely transient): %s",
                            table, probe_exc,
                        )
    except Exception as exc:  # noqa: BLE001 — diagnostic; never fail startup
        startup_logger.warning("⚠️ A2 startup probe failed: %s", exc)

    # CA.3: Refuse to boot if DEBUG=true in any non-dev environment. The auth
    # middleware skips JWT signature verification when DEBUG is on (see
    # middleware/auth.py:222), so leaking DEBUG=true to prod silently accepts
    # forged tokens. Three independent checks — any one of them fires fatal:
    #   1. ENVIRONMENT in {production, prod, staging} (explicit signal)
    #   2. Common platform indicators present (RAILWAY_*, RENDER, DYNO, VERCEL, FLY_*)
    #   3. SUPABASE_URL points at a non-localhost host (best-effort tripwire
    #      for self-hosted/AWS/k8s/Docker-on-VPS deploys that don't set any of
    #      the platform env vars above)
    from config.settings import settings as _settings
    if _settings.debug:
        env_name = os.environ.get("ENVIRONMENT", "").lower().strip()
        prod_env_names = {"production", "prod", "staging"}
        env_says_prod = env_name in prod_env_names

        prod_indicators = [
            "RAILWAY_ENVIRONMENT", "RAILWAY_PROJECT_ID",
            "RENDER", "DYNO", "VERCEL", "FLY_APP_NAME",
        ]
        platform_present = [k for k in prod_indicators if os.environ.get(k)]

        supabase_url = os.environ.get("SUPABASE_URL", "")
        supabase_is_remote = bool(supabase_url) and not any(
            s in supabase_url for s in ("localhost", "127.0.0.1", ".local", "host.docker.internal")
        )
        # Only treat the Supabase tripwire as fatal when we ALSO see another
        # prod signal — otherwise local dev pointing at a hosted Supabase
        # project for testing would crash on every boot.
        supabase_tripwire = supabase_is_remote and (env_says_prod or platform_present)

        reasons = []
        if env_says_prod:
            reasons.append(f"ENVIRONMENT={env_name!r}")
        if platform_present:
            reasons.append(f"platform indicators: {platform_present}")
        if supabase_tripwire:
            reasons.append("SUPABASE_URL points at a remote host")

        if reasons:
            msg = (
                f"FATAL: DEBUG=true detected with prod signal(s): {'; '.join(reasons)}. "
                "JWT signature verification is bypassed in DEBUG mode — refusing "
                "to start. Set DEBUG=false in your platform environment."
            )
            startup_logger.error(f"\n❌ {msg}")
            startup_logger.critical(msg)
            raise RuntimeError(msg)
        startup_logger.warning(
            "⚠️  DEBUG=true is active. JWT signature verification is BYPASSED. "
            "Local dev only — never deploy this to production."
        )

    startup_logger.info(f"\n{'🚀' * 80}")
    startup_logger.info(f"🚀 INITIALIZING CAREER ADVISOR API v6.1")
    startup_logger.info(f"🚀 Enhanced Profile Management + User-Approved Updates")
    startup_logger.info(f"{'🚀' * 80}")
    
    # Initialize ontology cache for high-performance access
    startup_logger.info(f"\n🚀 Initializing ontology cache...")
    try:
        from core.ontology_cache import init_ontology_cache
        cache_stats = init_ontology_cache()
        
        startup_logger.info(f"✅ Ontology cache initialized successfully")
        startup_logger.info(f"   📊 Load time: {cache_stats.load_time:.2f}s")
        startup_logger.info(f"   📊 Cache size: {cache_stats.cache_size_mb:.1f}MB")
        startup_logger.info(f"   📊 Education fields: {cache_stats.education_entries:,}")
        startup_logger.info(f"   📊 Industry entries: {cache_stats.industry_entries:,}")
        startup_logger.info(f"   📊 Professional mappings: {cache_stats.profession_mappings:,}")
        startup_logger.info(f"   🚀 Expected performance gain: ~300ms per request")
        
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; ontology cache init is best-effort.
        startup_logger.error(f"❌ Ontology cache initialization FAILED: {e}")
        startup_logger.warning(f"⚠️ Will fall back to file-based loading (slower performance)")
        import traceback
        startup_logger.debug("", exc_info=True)

    # SC-18: Initialize industry resolver (auto-resolve LinkedIn industry strings)
    startup_logger.info(f"\n🚀 Initializing industry resolver...")
    try:
        from services.search.industry_resolver import init_industry_resolver
        from graph.components.search.utils import get_supabase_client
        
        supabase_client, error = await get_supabase_client()
        if supabase_client:
            mappings_count = await init_industry_resolver(supabase_client)
            startup_logger.info(f"✅ Industry resolver initialized")
            startup_logger.info(f"   📊 Loaded {mappings_count} industry mappings from DB into memory")
            startup_logger.info(f"   🔍 Will auto-resolve unknown LinkedIn industry strings via fuzzy matching")
            startup_logger.info(f"   💾 Successful fuzzy matches will be persisted for future instant lookups")
        else:
            startup_logger.warning(f"⚠️ Supabase unavailable, industry resolver not initialized: {error}")
            startup_logger.info(f"   Will use fuzzy matching only (no DB caching)")
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; resolver init is best-effort.
        startup_logger.warning(f"⚠️ Industry resolver initialization failed: {e}")
        startup_logger.info(f"   Will fall back to static dict + existing ontology fallbacks")

    # Initialize field coverage cache for data-aware filtering
    startup_logger.info(f"\n🚀 Initializing field coverage cache...")
    try:
        from core.field_coverage import refresh_coverage_cache, get_coverage_stats
        from graph.components.search.utils import get_supabase_client

        supabase_client, error = await get_supabase_client()
        if supabase_client:
            await refresh_coverage_cache(supabase_client)
            stats = get_coverage_stats()
            startup_logger.info(f"✅ Field coverage cache initialized")
            startup_logger.info(f"   📊 Coverages: {stats['coverages']}")
            startup_logger.info(f"   📊 Always-hard fields: {stats['always_hard']}")
            startup_logger.info(f"   📊 Dynamic fields: {stats['dynamic_fields']}")
            startup_logger.info(f"   📊 Threshold: {stats['threshold']}%")
        else:
            startup_logger.warning(f"⚠️ Supabase unavailable, field coverage cache not initialized: {error}")
            startup_logger.info(f"   Will use safe defaults (all dynamic fields → soft boost)")
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; cache init is best-effort.
        startup_logger.warning(f"⚠️ Field coverage cache initialization failed: {e}")
        startup_logger.info(f"   Will use safe defaults (all dynamic fields → soft boost)")

    # Test workflow initialization with enhanced logging
    startup_logger.info(f"\n🚀 Testing enhanced workflow compilation...")
    try:
        workflow = await get_enhanced_workflow()
        startup_logger.info(f"✅ Enhanced workflow compiled and ready")
        
        startup_logger.info(f"✅ 1-node chat graph compiled successfully")
            
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
        # TD1-2: Avoid blind exception handling; workflow compile failures should be actionable.
        startup_logger.error(f"❌ Enhanced workflow compilation FAILED: {e}")
        import traceback
        startup_logger.debug("", exc_info=True)
        raise
    
    # Database configuration validation
    startup_logger.info(f"\n🚀 Database Configuration Validation:")
    if settings.supabase_url:
        startup_logger.info(f"   - Supabase URL: ✅ Configured")
        startup_logger.info(f"     Preview: {settings.supabase_url[:30]}...")
    else:
        startup_logger.error(f"   - Supabase URL: ❌ Missing")
    if settings.supabase_key:
        startup_logger.info(f"   - Supabase Key: ✅ Configured ({len(settings.supabase_key)} chars)")
    else:
        startup_logger.error(f"   - Supabase Key: ❌ Missing")

    # Test database connectivity
    db_available = is_database_available()
    if db_available:
        startup_logger.info(f"   - Database Manager: ✅ Available")
    else:
        startup_logger.warning(f"   - Database Manager: ❌ Unavailable")
    
    if db_available:
        try:
            test_status = await db_auth_manager.get_migration_status()
            startup_logger.info(f"   - Migration Status: ✅ Accessible")
            if isinstance(test_status, dict) and 'error' not in test_status:
                table_count = len([k for k in test_status.keys() if not k.startswith('error')])
                startup_logger.info(f"   - Tables Found: {table_count}")
            else:
                startup_logger.warning(f"   - Tables Status: ⚠️ Error in query")
        except (ImportError, AttributeError, RuntimeError, ValueError, TypeError) as e:
            # TD1-2: Avoid blind exception handling; migration status is best-effort for startup logs.
            startup_logger.error(f"   - Migration Status: ❌ Failed - {str(e)[:100]}")
    
    # API configuration validation
    startup_logger.info(f"\n🚀 API Configuration:")
    if settings.google_api_key:
        startup_logger.info(f"   - Google API Key: ✅ Configured")
    else:
        startup_logger.error(f"   - Google API Key: ❌ Missing")
    startup_logger.info(f"   - Frontend URL: {settings.frontend_url}")
    startup_logger.info(f"   - Debug Mode: {'✅ Enabled' if settings.debug else 'Disabled'}")
    
    # Feature availability summary
    startup_logger.info(f"\n🚀 Feature Availability:")
    startup_logger.info(f"   - Authentication: ✅ JWT Validation Enabled")
    startup_logger.info(f"   - Database Auth: {'✅ Supabase Connected' if db_available else '⚠️ Local Fallback'}")
    startup_logger.info(f"   - Profile Sanitizer: {'✅ Available' if PROFILE_SANITIZER_AVAILABLE else '⚠️ Fallback (using passthrough)'}")
    startup_logger.info(f"   - Workflow: ✅ Enhanced with Pending Suggestions")
    startup_logger.info(f"   - Search: {'✅ Supabase Primary' if settings.supabase_key else '⚠️ Local JSON'}")
    startup_logger.info(f"   - Profile Updates: ✅ User-Approved Only")
    
    startup_logger.info(f"\n{'✅' * 80}")
    startup_logger.info(f"✅ CAREER ADVISOR API READY")
    startup_logger.info(f"✅ User-Approved Profile Management Active")
    startup_logger.info(f"✅ All systems operational")

    # Audit D1 + D2: register job-queue handlers (decorators fire at import
    # time) and launch the polling worker. Stash the task on app.state so
    # the shutdown hook can cancel it cleanly.
    try:
        from services import job_handlers  # noqa: F401 — registers handlers
        from services.job_queue import launch_worker_at_startup, JOB_HANDLERS

        app.state.job_queue_worker = launch_worker_at_startup()
        startup_logger.info(
            "✅ Job queue worker started (handlers: %s)",
            sorted(JOB_HANDLERS.keys()),
        )
    except Exception as e:
        # Worker startup MUST NOT block the API. Auto-prep degrades to
        # "user does it on demand" — the regular endpoints still work.
        startup_logger.warning("⚠️ Job queue worker failed to start: %s", e)

    startup_logger.info(f"{'✅' * 80}\n")

@app.on_event("shutdown")
async def shutdown_event():
    """Graceful shutdown: close async HTTP clients and flush pending tasks."""
    shutdown_logger = logging.getLogger(__name__)
    shutdown_logger.info("🔻 Graceful shutdown initiated")

    # Cancel the job queue worker first so it stops claiming new jobs while
    # we tear down the HTTP clients it depends on.
    worker_task = getattr(app.state, "job_queue_worker", None)
    if worker_task is not None and not worker_task.done():
        worker_task.cancel()
        try:
            await worker_task
        except (asyncio.CancelledError, Exception):
            pass
        shutdown_logger.info("   Job queue worker cancelled")

    try:
        from services.contacts.contact_service import get_contact_service
        await get_contact_service().close()
        shutdown_logger.info("   Contact provider HTTP clients closed")
    except Exception as e:
        shutdown_logger.warning("   Contact provider close failed: %s", e)

    try:
        from utils.redis_client import close_redis
        await close_redis()
        shutdown_logger.info("   Redis connection closed")
    except Exception:
        pass

    shutdown_logger.info("✅ Graceful shutdown complete")


# ============================================
# CHAT ROUTES (Gemini tool-calling agent — see routes/chat_routes.py)
# ============================================
# Active endpoint: POST /api/chat in routes/chat_routes.py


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
# CONVERSATION MANAGEMENT (was in routes/chat_routes.py — deleted with v1)
# ============================================
# GET /conversation/{thread_id} and DELETE /conversation/{thread_id}
# were part of the v1 chat_routes.py which has been removed.

# User/conversations, delete-all-data, data-summary → routes/user_routes.py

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

    logger.info("STARTING CAREER ADVISOR API workers=%d host=localhost port=%d", workers, port)

    uvicorn.run(**kwargs)