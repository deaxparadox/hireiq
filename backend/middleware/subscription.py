import logging

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from config.settings import settings
from middleware.auth import get_current_user, is_auth_exempt_route
from services.user.subscription_service import subscription_service

logger = logging.getLogger(__name__)


class SubscriptionMiddleware(BaseHTTPMiddleware):
    """Gate authenticated app features behind subscription status."""

    async def dispatch(self, request: Request, call_next):
        if not settings.subscription_gating_enabled:
            return await call_next(request)

        if request.method == "OPTIONS":
            return await call_next(request)

        if is_auth_exempt_route(request.url.path):
            return await call_next(request)

        current_user = get_current_user(request)
        if not current_user:
            # AuthenticationMiddleware is the source of truth for auth errors.
            return await call_next(request)

        access = await subscription_service.get_access(
            user_id=current_user.id,
            email=current_user.email,
        )
        request.state.subscription = access

        if access.access_allowed:
            return await call_next(request)

        logger.info(
            "SUBSCRIPTION: blocked user=%s path=%s status=%s reason=%s",
            current_user.id[:8],
            request.url.path,
            access.status,
            access.reason,
        )
        return JSONResponse(
            status_code=402,
            content={
                "error": "subscription_required",
                "message": "Subscribe to continue.",
                "subscription_status": access.status,
                "reason": access.reason,
                "trial_expires_at": access.trial_expires_at,
                "current_period_end": access.current_period_end,
            },
        )
