"""
Supabase JWT Authentication Middleware
Validates JWT tokens and extracts user information for API requests.
When DEBUG=false, verifies signature against Supabase JWKS (RS256).
When DEBUG=true, uses unverified decode for local development.
"""

import logging
import time
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Optional, Dict, Any

import jwt
import httpx
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from config.settings import settings

logger = logging.getLogger(__name__)

_request_access_token: ContextVar[Optional[str]] = ContextVar("request_access_token", default=None)
_request_context_active: ContextVar[bool] = ContextVar("request_context_active", default=False)

# All API routes are under /apiv1 prefix (nginx + FastAPI api_v1_router)
# Root /health is used by load balancers and unit tests
PUBLIC_ROUTES = {
    "/",
    "/health",
    "/apiv1",
    "/apiv1/",
    "/apiv1/health",
    "/apiv1/ready",
    "/apiv1/livekit/health",
    "/apiv1/api/billing/webhook",
    # Resend delivery / bounce / complaint webhooks. Authenticated in-handler
    # via HMAC signature against WEBHOOK_SIGNATURE_HEADER (email_webhooks.py:60).
    # Without this exemption, every Resend callback returns 401 from the
    # middleware before the signature check runs and we get zero delivery
    # telemetry. Same pattern as /apiv1/api/billing/webhook (Stripe HMAC).
    "/apiv1/webhooks/resend",
    "/apiv1/webhooks/resend/health",
    # One-click unsubscribe. Authenticated in-handler via a signed itsdangerous
    # token (unsubscribe_routes.py:22). Required to be reachable without a
    # session cookie or bearer token — recipients click the link from their
    # mail client. CAN-SPAM and GDPR both require this to actually work.
    "/apiv1/api/unsubscribe",
    # Digest cron trigger. Authenticated in-handler via X-Cron-Key HMAC
    # against settings.secret_key (digest_routes.py:81). Same pattern as
    # the Stripe/Resend webhook exemptions — without this, the GHA cron
    # workflow gets 401 from the middleware before the X-Cron-Key check
    # runs and zero digests ever go out.
    "/apiv1/api/digest/run",
    # Digest unsubscribe link. Authenticated in-handler via a signed
    # itsdangerous token (digest_routes.py:115). Recipients click from
    # their mail client — no session cookie or bearer token possible.
    "/apiv1/api/digest/unsubscribe",
    "/apiv1/docs",
    "/apiv1/redoc",
    "/apiv1/openapi.json",
    # Employer signup: creates a new account via service role key.
    # No token exists yet — user is registering for the first time.
    "/apiv1/api/employer/signup",
    # Employer health: used by infra checks, no auth needed.
    "/apiv1/api/employer/health",
}

# SEC-9: Cleaned up optional-auth routes - chat now requires auth to prevent LLM abuse
# 3h-1: Browse stays free forever for anonymous landing-page Explore.
OPTIONAL_AUTH_ROUTES = {
    "/apiv1/chat/initialize",  # Initialize can work without auth (creates anon session)
    "/apiv1/api/feedback",  # Anonymous feedback allowed
    "/apiv1/portfolio/templates",  # Template list is public reference data
    "/apiv1/portfolio/field-mappings",  # Field mappings are public reference data
    "/apiv1/auth/session",  # SEC-4: Session creation endpoint (needs JWT in body)
    "/apiv1/auth/session/verify",  # SEC-4: Session verification (will check cookie)
    "/apiv1/api/companies/browse",  # 3h-1: Free Explore search remains anonymous
    "/apiv1/chat",                  # Guest explore: unauthenticated users can chat without saving
    "/apiv1/chat/stream",           # Guest explore: SSE stream for unauthenticated users
}


def is_public_route(path: str) -> bool:
    """Return True when the request path is fully public."""
    return path in PUBLIC_ROUTES


def is_optional_auth_route(path: str) -> bool:
    """Return True when auth is optional for the request path."""
    return path in OPTIONAL_AUTH_ROUTES


def is_auth_exempt_route(path: str) -> bool:
    """Return True when the route should bypass strict auth enforcement."""
    return is_public_route(path) or is_optional_auth_route(path)


# JWKS cache lifespan: 24 hours (refresh so key rotation is picked up)
JWKS_CACHE_LIFESPAN_SEC = 86400


class AuthenticatedUser:
    """Represents an authenticated user from JWT token"""

    def __init__(self, user_data: Dict[str, Any]):
        self.id = user_data.get("sub")  # User ID
        self.email = user_data.get("email")
        self.email_confirmed = user_data.get("email_confirmed_at") is not None
        self.role = user_data.get("role", "authenticated")
        self.exp = user_data.get("exp")
        self.iat = user_data.get("iat")
        self.raw_claims = user_data

    def is_valid(self) -> bool:
        """Check if user token is still valid"""
        if not self.id or not self.email:
            return False
        if self.exp:
            return datetime.now(timezone.utc).timestamp() < self.exp
        return True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/debugging"""
        return {
            "user_id": self.id,
            "email": self.email,
            "email_confirmed": self.email_confirmed,
            "role": self.role,
        }


class SupabaseJWTValidator:
    """
    Validates Supabase JWT tokens.

    Production (DEBUG=false):
      1. Try HS256 with SUPABASE_JWT_SECRET (Supabase default signing).
      2. Fallback to RS256 via JWKS if HS256 secret not configured.
    Development (DEBUG=true): decodes without verification for local/mock tokens.
    """

    def __init__(self):
        self.supabase_url = (settings.supabase_url or "").rstrip("/")
        self.jwt_secret = settings.supabase_jwt_secret or ""
        self._jwks_client: Optional[Any] = None
        self._jwks_client_created_at: float = 0.0

    def _jwks_uri(self) -> str:
        """Supabase JWKS endpoint."""
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json"

    def _get_jwks_client(self) -> Any:
        """Lazy-create JWKS client with 24h cache. Recreate if older than lifespan."""
        from jwt import PyJWKClient

        now = time.monotonic()
        if (
            self._jwks_client is not None
            and (now - self._jwks_client_created_at) < JWKS_CACHE_LIFESPAN_SEC
        ):
            return self._jwks_client
        if not self.supabase_url:
            raise ValueError("SUPABASE_URL is required for JWT verification")
        self._jwks_client = PyJWKClient(
            self._jwks_uri(),
            cache_jwk_set=True,
            lifespan=JWKS_CACHE_LIFESPAN_SEC,
        )
        self._jwks_client_created_at = now
        return self._jwks_client

    def _invalidate_jwks_cache(self) -> None:
        """Force next validation to fetch fresh JWKS (e.g. after signature failure)."""
        self._jwks_client = None
        self._jwks_client_created_at = 0.0

    def _validate_token_production(self, token: str) -> Optional[AuthenticatedUser]:
        """
        Verify JWT signature in production.

        Strategy:
          1. If SUPABASE_JWT_SECRET is configured, verify with HS256 (Supabase
             default). This is the fast path — no network call needed.
          2. Otherwise fall back to RS256 via JWKS endpoint (for projects that
             have switched to asymmetric signing).

        Returns None on any verification failure.
        """
        # --- Path 1: HS256 with JWT secret (Supabase default) ---
        if self.jwt_secret:
            try:
                payload = jwt.decode(
                    token,
                    self.jwt_secret,
                    algorithms=["HS256"],
                    audience="authenticated",
                )
                return self._payload_to_user(payload)
            except jwt.ExpiredSignatureError:
                logger.warning("JWT has expired (HS256)")
                return None
            except jwt.InvalidAudienceError:
                logger.warning("JWT audience invalid (HS256)")
                return None
            except jwt.InvalidSignatureError:
                logger.warning("JWT HS256 signature invalid — wrong SUPABASE_JWT_SECRET?")
                return None
            except jwt.InvalidTokenError as e:
                logger.warning("Invalid JWT (HS256): %s", e)
                return None

        # --- Path 2: RS256 via JWKS (fallback if no JWT secret) ---
        try:
            client = self._get_jwks_client()
            signing_key = client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience="authenticated",
            )
        except jwt.InvalidSignatureError:
            logger.warning("JWT signature invalid; refreshing JWKS and retrying once")
            self._invalidate_jwks_cache()
            try:
                client = self._get_jwks_client()
                signing_key = client.get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=["RS256"],
                    audience="authenticated",
                )
            except (
                jwt.InvalidTokenError,
                httpx.HTTPError,
                TimeoutError,
                RuntimeError,
                ValueError,
                TypeError,
                KeyError,
            ) as e:
                logger.warning("JWT verification failed after JWKS refresh: %s", e)
                return None
        except jwt.ExpiredSignatureError:
            logger.warning("JWT has expired")
            return None
        except jwt.InvalidAudienceError:
            logger.warning("JWT audience invalid")
            return None
        except jwt.InvalidTokenError as e:
            logger.warning("Invalid JWT: %s", e)
            return None
        except (
            jwt.InvalidTokenError,
            httpx.HTTPError,
            TimeoutError,
            RuntimeError,
            ValueError,
            TypeError,
            KeyError,
        ) as e:
            logger.error("JWT verification error: %s", e)
            return None

        return self._payload_to_user(payload)

    def _validate_token_debug(self, token: str) -> Optional[AuthenticatedUser]:
        """
        Decode without signature verification (DEBUG only).
        Validates structure and exp only.
        """
        try:
            payload = jwt.decode(token, options={"verify_signature": False})
        except jwt.InvalidTokenError as e:
            logger.warning("Invalid JWT token structure: %s", e)
            return None
        return self._payload_to_user(payload)

    def _payload_to_user(self, payload: Dict[str, Any]) -> Optional[AuthenticatedUser]:
        """Build AuthenticatedUser from payload; return None if invalid."""
        if "sub" not in payload or "email" not in payload:
            logger.warning("JWT token missing required claims (sub, email)")
            return None
        if "exp" in payload and datetime.now(timezone.utc).timestamp() >= payload["exp"]:
            logger.warning("JWT token has expired")
            return None
        user = AuthenticatedUser(payload)
        if not user.is_valid():
            logger.warning("Invalid user data in token: %s", user.to_dict())
            return None
        return user

    async def validate_token(self, token: str) -> Optional[AuthenticatedUser]:
        """
        Validate JWT and return user info.
        When DEBUG=true: unverified decode (fallback for local dev).
        When DEBUG=false: full RS256 verification against Supabase JWKS.
        Invalid/forged tokens return None (caller returns 401).
        """
        if not token or not token.strip():
            return None

        if settings.debug:
            # SECURITY: signature verification BYPASSED. The startup already
            # logs a one-time WARNING about DEBUG=true. Per-request bypass log
            # is INFO (file only) to avoid terminal flood in dev.
            logger.info("AUTH_BYPASS: JWT decoded without signature check (DEBUG=true)")
            user = self._validate_token_debug(token)
        elif not self.jwt_secret and not self.supabase_url:
            logger.warning(
                "Neither SUPABASE_JWT_SECRET nor SUPABASE_URL set; cannot verify JWT in production mode"
            )
            return None
        else:
            user = self._validate_token_production(token)

        if user is None:
            return None

        # Check the revocation list. Supabase JWTs carry session_id (not jti);
        # we check session_id first and fall back to jti for non-Supabase tokens.
        # If neither claim is present, the check no-ops — those tokens just
        # stay valid until exp.
        try:
            raw_payload = jwt.decode(token, options={"verify_signature": False})
            revocation_id = raw_payload.get("session_id") or raw_payload.get("jti")
            if revocation_id:
                from utils.redis_client import is_jti_revoked

                if await is_jti_revoked(revocation_id):
                    logger.info("Token revoked (id=%s, logged out)", revocation_id[:8])
                    return None
        except Exception:  # noqa: BLE001 — blacklist check is best-effort; never block on Redis failure
            pass

        return user


# Global validator instance
jwt_validator = SupabaseJWTValidator()


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """Middleware to handle JWT authentication"""

    async def dispatch(self, request: Request, call_next):
        request_context_token = _request_context_active.set(True)
        request_access_token = _request_access_token.set(None)
        try:
            if is_public_route(request.url.path):
                return await call_next(request)

            # CORS preflight: browser sends OPTIONS without Authorization; let it through so CORS can respond with 200 + headers
            if request.method == "OPTIONS":
                return await call_next(request)

            # SEC-4: Check for JWT in either Authorization header or httpOnly cookie
            auth_header = request.headers.get("Authorization")
            cookie_token = request.cookies.get("session_token")

            # Prefer Authorization header (backward compatibility), fallback to cookie
            token = None
            if auth_header and auth_header.startswith("Bearer "):
                token = auth_header[7:]
            elif cookie_token:
                token = cookie_token

            user = None
            if token:
                user = await jwt_validator.validate_token(token)
                if user:
                    _request_access_token.set(token)
                    # Pre-build the request-scoped async Supabase client so
                    # db_auth_manager.supabase property can return it synchronously.
                    # This restores user-JWT auth for RLS without making the property async.
                    try:
                        from utils.db_auth import get_request_scoped_supabase
                        await get_request_scoped_supabase(token)
                    except Exception:
                        pass  # Best-effort; falls back to anon client
                    # SEC: log user.id[:8] (UUID slice, not PII) instead of email.
                    # This fires on EVERY authenticated request — at scale that's
                    # thousands of email-tagged log lines/day in CloudWatch/Datadog,
                    # which violates GDPR data minimization.
                    logger.info(
                        "Authenticated request: user=%s -> %s",
                        (user.id or "")[:8],
                        request.url.path,
                    )
                    # Audit auth for state-changing or admin paths (avoid logging every GET)
                    method = request.method.upper()
                    path = request.url.path or ""
                    if method != "GET" or "/admin/" in path or "/user/" in path:
                        try:
                            from utils.audit_log import log_audit_event

                            log_audit_event(
                                action="AUTH_SUCCESS",
                                actor_id=user.id,
                                actor_email=user.email,
                                target_type="api",
                                target_id=None,
                                details={"path": path, "method": method},
                                ip_address=request.client.host if request.client else None,
                            )
                        except (
                            ImportError,
                            AttributeError,
                            RuntimeError,
                            ValueError,
                            TypeError,
                            KeyError,
                        ):
                            # TD1-2: Avoid blind exception handling; audit logging is best-effort.
                            pass
                else:
                    logger.warning("Invalid token for request: %s", request.url.path)

            if request.url.path.startswith("/apiv1/chat") or is_optional_auth_route(
                request.url.path
            ):
                request.state.user = user
                request.state.authenticated = user is not None
                return await call_next(request)

            if not user:
                logger.warning("Unauthenticated access attempt to: %s", request.url.path)
                return Response(
                    content='{"error": "Authentication required"}',
                    status_code=401,
                    headers={"Content-Type": "application/json"},
                )

            request.state.user = user
            request.state.authenticated = True
            return await call_next(request)
        finally:
            _request_access_token.reset(request_access_token)
            _request_context_active.reset(request_context_token)


def get_current_user(request: Request) -> Optional[AuthenticatedUser]:
    """Get current authenticated user from request."""
    return getattr(request.state, "user", None)


def require_auth(request: Request) -> AuthenticatedUser:
    """Require authentication; raise 401 if not authenticated."""
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def require_employer(request: Request) -> AuthenticatedUser:
    """Require authenticated employer; raise 401/403 if not.

    Checks app_metadata.role (E-MVP-1+ accounts created via backend signup)
    and user_metadata.role (E-MVP-0 accounts created via frontend Supabase call).
    Remove the user_metadata fallback once all test accounts are migrated.
    """
    user = require_auth(request)
    app_meta = user.raw_claims.get("app_metadata", {})
    user_meta = user.raw_claims.get("user_metadata", {})
    if app_meta.get("role") != "employer" and user_meta.get("role") != "employer":
        raise HTTPException(status_code=403, detail="Employer access required")
    return user


def optional_auth(request: Request) -> Optional[AuthenticatedUser]:
    """Return authenticated user or None — never raises 401."""
    return get_current_user(request)


def is_authenticated(request: Request) -> bool:
    """Return whether the request is authenticated."""
    return getattr(request.state, "authenticated", False)


def get_request_access_token() -> Optional[str]:
    """Return the validated Supabase JWT for the current request context, if any."""
    return _request_access_token.get()


def is_request_context_active() -> bool:
    """Return whether code is running inside an HTTP request middleware scope."""
    return _request_context_active.get()
