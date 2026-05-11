# backend/routes/core_routes.py
"""
Core API endpoints: root, health, readiness.
Extracted from main.py to slim main (client feedback refactor).
"""

import asyncio
import logging
from typing import Dict, List
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

import httpx
from config.settings import settings
from core.llm import genai as configured_genai
from middleware.rate_limit import limiter
from utils.db_auth import is_database_available, db_auth_manager, get_shared_supabase
from postgrest.exceptions import APIError as PostgrestAPIError

logger = logging.getLogger(__name__)

from config.version import APP_VERSION as API_VERSION

router = APIRouter(tags=["core"])


# ---- Response models ---- #

class RootInfo(BaseModel):
    """Documented contract for GET /."""

    class Config:
        extra = "allow"  # tolerate `features` / `capabilities` growth without breaking

    api: str
    message: str
    version: str
    status: str
    features: Dict[str, str]
    capabilities: List[str]


class HealthResult(BaseModel):
    """Documented contract for GET /health."""

    status: str = Field(..., description="'healthy' on 200, 'unhealthy' on 503")
    version: str
    database: str = Field(..., description="'connected' on success; 'timeout' / error string on failure")


class ReadyResult(BaseModel):
    """Documented contract for GET /ready.

    The `checks` map is per-dependency. Known keys today: supabase,
    gemini, redis, livekit. `extra="allow"` so adding a new dependency
    probe doesn't break callers parsing the existing keys.
    """

    class Config:
        extra = "allow"

    status: str = Field(..., description="'ready' (200) or 'not_ready' (503)")
    checks: Dict[str, str] = Field(..., description="Per-dependency status string.")


@router.get("/", response_model=RootInfo)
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


@router.get("/health", response_model=HealthResult)
@limiter.exempt
async def health_check():
    """Health check: verifies database connectivity (TD1-4)."""
    try:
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
        logger.exception("Health check failed")
        raise HTTPException(status_code=503, detail={"status": "unhealthy", "database": "Service unavailable"})


@router.get("/ready", response_model=ReadyResult)
@limiter.exempt
async def ready_check():
    """
    Readiness probe: checks dependencies (Supabase, Gemini, LiveKit when configured).
    Returns 503 if any critical dependency is down; 200 with checks summary otherwise.
    """
    checks = {}
    all_ok = True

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
    except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; readiness checks can fail for expected transport/state issues.
        logger.exception("Readiness check: Supabase failed")
        checks["supabase"] = "Service unavailable"
        all_ok = False

    try:
        if not (settings.google_api_key and settings.google_api_key.strip()):
            checks["gemini"] = "not_configured"
            all_ok = False
        else:
            def _list_models():
                list(configured_genai.list_models())
            await asyncio.wait_for(asyncio.to_thread(_list_models), timeout=3.0)
            checks["gemini"] = "ok"
    except asyncio.TimeoutError:
        checks["gemini"] = "timeout"
        all_ok = False
    except (ImportError, AttributeError, httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; readiness checks can fail for expected dependency/transport issues.
        logger.exception("Readiness check: Gemini failed")
        checks["gemini"] = "Service unavailable"
        all_ok = False

    # Audit H5: Redis is a soft dependency (auth-JTI blacklist + rate limiting).
    # When REDIS_URL is unset the app falls back to in-memory state, so we
    # report "skipped" rather than failing readiness. When REDIS_URL IS set,
    # the LB should pull the instance out if Redis is unreachable (rate
    # limiting + JTI revocation would silently degrade otherwise).
    redis_url = (settings.redis_url or "").strip() if hasattr(settings, "redis_url") else ""
    if not redis_url:
        checks["redis"] = "skipped"
    else:
        try:
            from utils.redis_client import get_redis
            redis = await asyncio.wait_for(get_redis(), timeout=2.0)
            if redis is None:
                checks["redis"] = "unreachable"
                all_ok = False
            else:
                await asyncio.wait_for(redis.ping(), timeout=2.0)
                checks["redis"] = "ok"
        except asyncio.TimeoutError:
            checks["redis"] = "timeout"
            all_ok = False
        except (ImportError, RuntimeError, ValueError, TypeError, KeyError) as e:
            logger.exception("Readiness check: Redis failed")
            checks["redis"] = "Service unavailable"
            all_ok = False

    livekit_url = (settings.LIVEKIT_URL or "").strip()
    if not livekit_url:
        checks["livekit"] = "skipped"
    else:
        try:
            import httpx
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
        except (httpx.HTTPError, TimeoutError, RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; LiveKit readiness check can fail for expected transport/state issues.
            logger.exception("Readiness check: LiveKit failed")
            checks["livekit"] = "Service unavailable"
            all_ok = False

    if all_ok:
        return {"status": "ready", "checks": checks}
    return JSONResponse(
        status_code=503,
        content={"status": "not_ready", "checks": checks},
    )
