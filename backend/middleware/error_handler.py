# backend/middleware/error_handler.py
"""
Enhanced error handling middleware with structured logging, LangSmith and Sentry integration.
"""

import logging
import traceback
import time
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

from utils.pii import scrub_context_for_sentry


def _get_request_id(request: Request) -> str:
    """Pull the request_id off request.state (set by RequestIDMiddleware)
    or fall back to the contextvar, or empty string. Audit D7."""
    rid = getattr(request.state, "request_id", "") if hasattr(request, "state") else ""
    if rid:
        return rid
    try:
        from middleware.request_id import current_request_id
        return current_request_id() or ""
    except Exception:
        return ""


def sentry_before_send(event: Dict[str, Any], hint: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Strip user/chat payloads from Sentry events (Sprint 3c Story 3).

    Keeps stack traces and tags; redacts request bodies and known PII-bearing keys.
    """
    try:
        req = event.get("request")
        if isinstance(req, dict):
            if req.get("data") is not None:
                req["data"] = "[REDACTED]"
            if req.get("cookies"):
                req["cookies"] = "[REDACTED]"
        extra = event.get("extra")
        if isinstance(extra, dict):
            for k in list(extra.keys()):
                ks = str(k).lower()
                if k in ("profile", "messages", "current_message", "body", "input_state") or "password" in ks:
                    extra[k] = "[REDACTED]"
    except (AttributeError, KeyError, TypeError, ValueError):
        # TD1-2: Avoid blind exception handling; Sentry scrub should only swallow expected shape errors.
        pass
    return event


def _report_to_sentry(error: Exception, error_id: str, node_name: Optional[str], thread_id: Optional[str], context: Optional[Dict[str, Any]]) -> None:
    """Report error to Sentry when SDK is initialized; no-op if Sentry is disabled."""
    try:
        import sentry_sdk
        with sentry_sdk.configure_scope() as scope:
            scope.set_tag("error_id", error_id)
            # Audit D7: tag the Sentry event with the same request_id we
            # echo on the response header + use in log lines. Lets an
            # incident responder jump from Sentry → log aggregator with
            # one filter.
            try:
                from middleware.request_id import current_request_id
                rid = current_request_id()
                if rid:
                    scope.set_tag("request_id", rid)
            except Exception:
                # The Sentry tag is best-effort. Never block reporting.
                pass
            if node_name:
                scope.set_tag("node_name", node_name)
            if thread_id:
                scope.set_tag("thread_id", thread_id)
            if context:
                scope.set_context("career_advisor", scrub_context_for_sentry(context))
        sentry_sdk.capture_exception(error)
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):  # never let Sentry reporting break the app
        # TD1-2: Avoid blind exception handling; Sentry reporting should only swallow expected import/shape errors.
        pass

class StructuredError:
    """Structured error for consistent logging"""
    
    def __init__(self, 
                 error_id: str,
                 error_type: str,
                 message: str,
                 node_name: Optional[str] = None,
                 thread_id: Optional[str] = None,
                 stack_trace: Optional[str] = None,
                 context: Optional[Dict[str, Any]] = None):
        self.error_id = error_id
        self.error_type = error_type
        self.message = message
        self.node_name = node_name
        self.thread_id = thread_id
        self.stack_trace = stack_trace
        self.context = context or {}
        self.timestamp = datetime.now(timezone.utc).isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_id": self.error_id,
            "error_type": self.error_type,
            "message": self.message,
            "node_name": self.node_name,
            "thread_id": self.thread_id,
            "stack_trace": self.stack_trace,
            "context": self.context,
            "timestamp": self.timestamp
        }
    
    def to_langsmith_format(self) -> Dict[str, Any]:
        """Format for LangSmith observability"""
        return {
            "run_id": self.error_id,
            "name": f"error_{self.node_name or 'unknown'}",
            "run_type": "llm",
            "start_time": self.timestamp,
            "end_time": self.timestamp,
            "error": {
                "type": self.error_type,
                "message": self.message,
                "stack": self.stack_trace
            },
            "extra": {
                "thread_id": self.thread_id,
                "context": self.context
            }
        }

class GlobalErrorHandler:
    """Global error handler for the application"""

    # CA.8: Cap in-process caches so long-running processes don't leak
    # memory. FIFO eviction via OrderedDict once the caps are reached.
    _MAX_ERRORS = 1000            # structured error records
    _MAX_LANGSMITH_ERRORS = 500   # queued for LangSmith export

    def __init__(self):
        # OrderedDict gives us O(1) FIFO eviction via popitem(last=False).
        from collections import OrderedDict
        self.errors: "OrderedDict[str, StructuredError]" = OrderedDict()
        self.error_counts: Dict[str, int] = {}
        self.langsmith_errors: List[Any] = []

    def capture_error(self,
                     error: Exception,
                     node_name: Optional[str] = None,
                     thread_id: Optional[str] = None,
                     context: Optional[Dict[str, Any]] = None) -> str:
        """Capture and log structured error"""

        error_id = str(uuid.uuid4())
        error_type = type(error).__name__
        message = str(error)
        stack_trace = traceback.format_exc()

        structured_error = StructuredError(
            error_id=error_id,
            error_type=error_type,
            message=message,
            node_name=node_name,
            thread_id=thread_id,
            stack_trace=stack_trace,
            context=context
        )

        # Store error with FIFO eviction cap.
        self.errors[error_id] = structured_error
        while len(self.errors) > self._MAX_ERRORS:
            self.errors.popitem(last=False)

        # Track error counts (bounded naturally by unique node:error_type combos).
        error_key = f"{node_name or 'unknown'}:{error_type}"
        self.error_counts[error_key] = self.error_counts.get(error_key, 0) + 1

        # Log error
        logger.error(f"[ERROR] {error_id} | {node_name or 'UNKNOWN'} | {error_type}: {message}",
                    extra={"error_data": structured_error.to_dict()})

        # Add to LangSmith queue (cap to avoid unbounded growth if the
        # consumer never drains it).
        self.langsmith_errors.append(structured_error.to_langsmith_format())
        if len(self.langsmith_errors) > self._MAX_LANGSMITH_ERRORS:
            # Drop oldest half to avoid churn on every insert.
            drop = len(self.langsmith_errors) - self._MAX_LANGSMITH_ERRORS
            self.langsmith_errors = self.langsmith_errors[drop:]

        # Report to Sentry for production visibility (wired into GlobalErrorHandler)
        _report_to_sentry(error, error_id, node_name, thread_id, context)

        return error_id
    
    def get_error(self, error_id: str) -> Optional[StructuredError]:
        """Get error by ID"""
        return self.errors.get(error_id)
    
    def get_error_stats(self) -> Dict[str, Any]:
        """Get error statistics"""
        return {
            "total_errors": len(self.errors),
            "error_counts": self.error_counts,
            "recent_errors": [
                error.to_dict() for error in 
                sorted(self.errors.values(), 
                      key=lambda x: x.timestamp, reverse=True)[:10]
            ]
        }
    
    def get_langsmith_errors(self) -> list:
        """Get errors formatted for LangSmith"""
        errors = self.langsmith_errors.copy()
        self.langsmith_errors.clear()  # Clear after retrieval
        return errors

# Global instance
global_error_handler = GlobalErrorHandler()

class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for error handling"""
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        try:
            response = await call_next(request)
            
            process_time = time.time() - start_time
            status = response.status_code
            path = request.url.path
            # Skip health check noise; log slow (>1s) or non-2xx at INFO, rest at DEBUG
            if path in ("/health", "/ready", "/apiv1/health"):
                pass
            elif process_time > 1.0 or status >= 400:
                logger.info("[REQUEST] %s %s | Status: %d | Time: %.3fs",
                            request.method, path, status, process_time)
            else:
                logger.debug("[REQUEST] %s %s | Status: %d | Time: %.3fs",
                             request.method, path, status, process_time)
            
            return response
            
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # Expected runtime/shape errors — capture and return structured 500.
            error_id = global_error_handler.capture_error(
                error=e,
                context={
                    "method": request.method,
                    "path": str(request.url.path),
                    "query_params": dict(request.query_params),
                    "client_host": request.client.host if request.client else None,
                    "request_id": _get_request_id(request),
                }
            )
            rid = _get_request_id(request)
            return JSONResponse(
                status_code=500,
                content={
                    "error": "Internal server error",
                    "error_id": error_id,
                    "request_id": rid,
                    "message": "An error occurred while processing your request"
                },
                headers={"X-Request-ID": rid} if rid else None,
            )
        except Exception as e:
            # Catch-all for everything else: PostgrestAPIError, httpx.HTTPError,
            # AttributeError, asyncio.TimeoutError, anything from a third-party
            # SDK, etc. Without this, those leak as raw 500s with stack traces
            # in the response body (FastAPI's default error rendering).
            # capture_error reports to Sentry if configured; the response body
            # only carries the error_id so users can quote it in support
            # without exposing internal details.
            error_id = global_error_handler.capture_error(
                error=e,
                context={
                    "method": request.method,
                    "path": str(request.url.path),
                    "query_params": dict(request.query_params),
                    "client_host": request.client.host if request.client else None,
                    "exception_class": type(e).__name__,
                    "request_id": _get_request_id(request),
                }
            )
            logger.exception(
                "UNHANDLED_EXCEPTION error_id=%s path=%s class=%s",
                error_id, request.url.path, type(e).__name__,
            )
            rid = _get_request_id(request)
            return JSONResponse(
                status_code=500,
                content={
                    "error": "Internal server error",
                    "error_id": error_id,
                    "request_id": rid,
                    "message": "An unexpected error occurred. Please try again or contact support with this ID.",
                },
                headers={"X-Request-ID": rid} if rid else None,
            )

class NodeErrorHandler:
    """Error handler for workflow nodes"""
    
    def __init__(self, node_name: str):
        self.node_name = node_name
    
    def capture_error(self, 
                     error: Exception,
                     thread_id: Optional[str] = None,
                     context: Optional[Dict[str, Any]] = None) -> str:
        """Capture error for this node"""
        return global_error_handler.capture_error(
            error=error,
            node_name=self.node_name,
            thread_id=thread_id,
            context=context
        )
    
    def safe_execute(self, func, *args, **kwargs):
        """Safely execute a function with error handling"""
        try:
            return func(*args, **kwargs)
        except (RuntimeError, ValueError, TypeError, KeyError) as e:
            # TD1-2: Avoid blind exception handling; safe_execute should catch expected runtime/shape errors.
            error_id = self.capture_error(
                error=e,
                thread_id=kwargs.get('thread_id'),
                context={"function": func.__name__, "args_count": len(args)}
            )
            logger.error(f"[{self.node_name}] Function {func.__name__} failed with error {error_id}")
            raise

def get_error_handler(node_name: str) -> NodeErrorHandler:
    """Get error handler for a specific node"""
    return NodeErrorHandler(node_name)
