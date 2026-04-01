# backend/utils/diagnostics/state_tracer.py
"""
State Flow Tracer - Traces how state fields flow through the pipeline.

This helps debug issues where:
- State fields don't reach components (like query_rewrite_metadata not reaching normalization)
- Fields are unexpectedly None or overwritten
- Data doesn't flow through service boundaries

Usage:
    # Enable globally via environment variable
    export STATE_TRACE_ENABLED=true

    # Or enable programmatically
    from utils.diagnostics import enable_state_tracing
    enable_state_tracing()

    # Use as decorator on functions
    @trace_state("my_component")
    async def my_function(state):
        ...

    # Or use the logger directly
    tracer = StateTraceLogger("my_component")
    tracer.log_entry(state)
    # ... do work ...
    tracer.log_exit(result_state)
"""

import os
import logging
from functools import wraps
from typing import Set, Dict, Any, Optional, Callable
from datetime import datetime

logger = logging.getLogger("state_tracer")

# Global toggle for state tracing
_TRACING_ENABLED = os.environ.get("STATE_TRACE_ENABLED", "").lower() in ("true", "1", "yes")

# Fields we care about tracking by default
DEFAULT_TRACKED_FIELDS = {
    # Query rewrite
    "query_rewrite_metadata",
    # Extraction
    "extracted_fields",
    "raw_extractions",
    "extraction_metadata",
    # Normalization
    "normalized_fields",
    "normalized_keys",
    "normalization_metadata",
    # Context
    "active_context",
    "conversation_context",
    "search_context",
    # Anchors
    "anchor_locks",
    # Turn info
    "turn_count",
    "current_message",
}

# Fields to always ignore (too verbose)
IGNORED_FIELDS = {
    "messages",  # Can be very large
    "profile",   # Contains PII
}


def enable_state_tracing():
    """Enable state tracing globally."""
    global _TRACING_ENABLED
    _TRACING_ENABLED = True
    logger.info("State tracing ENABLED")


def disable_state_tracing():
    """Disable state tracing globally."""
    global _TRACING_ENABLED
    _TRACING_ENABLED = False
    logger.info("State tracing DISABLED")


def is_tracing_enabled() -> bool:
    """Check if state tracing is enabled."""
    return _TRACING_ENABLED


def _summarize_value(val: Any, max_len: int = 50) -> str:
    """Create a concise summary of a value for logging."""
    if val is None:
        return "None"
    elif isinstance(val, dict):
        keys = list(val.keys())[:5]
        more = f" +{len(val)-5} more" if len(val) > 5 else ""
        return f"dict(keys={keys}{more})"
    elif isinstance(val, list):
        return f"list(len={len(val)})"
    elif isinstance(val, str):
        if len(val) > max_len:
            return f"'{val[:max_len]}...'"
        return f"'{val}'"
    elif isinstance(val, bool):
        return str(val)
    elif isinstance(val, (int, float)):
        return str(val)
    else:
        type_name = type(val).__name__
        return f"<{type_name}>"


def _get_nested_value(data: Dict, path: str) -> Any:
    """Get a nested value using dot notation (e.g., 'active_context.sticky_context.industry')."""
    parts = path.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


class StateTraceLogger:
    """
    Logger for tracing state through a specific component.

    Usage:
        tracer = StateTraceLogger("normalization")
        tracer.log_entry(state)
        # ... component logic ...
        tracer.log_exit(result_state)
    """

    def __init__(
        self,
        component_name: str,
        tracked_fields: Set[str] = None,
        nested_paths: Set[str] = None
    ):
        """
        Initialize the tracer.

        Args:
            component_name: Name of the component being traced
            tracked_fields: Set of top-level state fields to track (defaults to DEFAULT_TRACKED_FIELDS)
            nested_paths: Additional nested paths to track (e.g., "active_context.sticky_context.industry")
        """
        self.component_name = component_name
        self.tracked_fields = tracked_fields or DEFAULT_TRACKED_FIELDS
        self.nested_paths = nested_paths or set()
        self.entry_time: Optional[datetime] = None
        self.entry_state: Optional[Dict] = None

    def log_entry(self, state: Dict[str, Any], thread_id: str = None):
        """Log state at component entry."""
        if not _TRACING_ENABLED:
            return

        self.entry_time = datetime.now()
        self.entry_state = {k: state.get(k) for k in self.tracked_fields}

        thread_id = thread_id or state.get("thread_id", "?")

        logger.info(f"")
        logger.info(f"{'='*60}")
        logger.info(f"[{thread_id}] >>> ENTER {self.component_name}")
        logger.info(f"{'='*60}")

        # Log tracked fields
        for field in sorted(self.tracked_fields):
            if field in IGNORED_FIELDS:
                continue
            val = state.get(field)
            if val is not None:
                summary = _summarize_value(val)
                logger.info(f"[{thread_id}]   IN  {field}: {summary}")

        # Log nested paths
        for path in sorted(self.nested_paths):
            val = _get_nested_value(state, path)
            if val is not None:
                summary = _summarize_value(val)
                logger.info(f"[{thread_id}]   IN  {path}: {summary}")

        logger.info(f"")

    def log_exit(self, state: Dict[str, Any], thread_id: str = None):
        """Log state at component exit, highlighting changes."""
        if not _TRACING_ENABLED:
            return

        thread_id = thread_id or state.get("thread_id", "?")
        elapsed = ""
        if self.entry_time:
            elapsed_ms = (datetime.now() - self.entry_time).total_seconds() * 1000
            elapsed = f" ({elapsed_ms:.1f}ms)"

        logger.info(f"")
        logger.info(f"{'='*60}")
        logger.info(f"[{thread_id}] <<< EXIT {self.component_name}{elapsed}")
        logger.info(f"{'='*60}")

        # Log tracked fields with change indicators
        for field in sorted(self.tracked_fields):
            if field in IGNORED_FIELDS:
                continue
            val = state.get(field)
            old_val = self.entry_state.get(field) if self.entry_state else None

            # Determine change status
            if val is None and old_val is None:
                continue  # Skip fields that are None both before and after
            elif val is None and old_val is not None:
                indicator = "REMOVED"
            elif val is not None and old_val is None:
                indicator = "ADDED"
            elif val != old_val:
                indicator = "CHANGED"
            else:
                indicator = "unchanged"

            summary = _summarize_value(val)
            if indicator in ("ADDED", "REMOVED", "CHANGED"):
                logger.info(f"[{thread_id}]   OUT [{indicator}] {field}: {summary}")
            else:
                logger.debug(f"[{thread_id}]   OUT {field}: {summary}")

        # Log nested paths
        for path in sorted(self.nested_paths):
            val = _get_nested_value(state, path)
            if val is not None:
                summary = _summarize_value(val)
                logger.info(f"[{thread_id}]   OUT {path}: {summary}")

        logger.info(f"")

    def log_checkpoint(self, label: str, state: Dict[str, Any], fields: Set[str] = None):
        """Log specific fields at a checkpoint within the component."""
        if not _TRACING_ENABLED:
            return

        thread_id = state.get("thread_id", "?")
        check_fields = fields or self.tracked_fields

        logger.info(f"[{thread_id}] --- {self.component_name}::{label} ---")
        for field in sorted(check_fields):
            if field in IGNORED_FIELDS:
                continue
            val = state.get(field)
            if val is not None:
                summary = _summarize_value(val)
                logger.info(f"[{thread_id}]       {field}: {summary}")


def trace_state(
    component_name: str,
    tracked_fields: Set[str] = None,
    nested_paths: Set[str] = None
):
    """
    Decorator to trace state flow through a component.

    Usage:
        @trace_state("my_component")
        async def my_function(state):
            ...
            return state

    Args:
        component_name: Name of the component (for logging)
        tracked_fields: Set of state fields to track
        nested_paths: Nested paths to track (e.g., "active_context.sticky_context.industry")
    """
    def decorator(func: Callable):
        tracer = StateTraceLogger(component_name, tracked_fields, nested_paths)

        @wraps(func)
        async def async_wrapper(state: Dict[str, Any], *args, **kwargs):
            thread_id = state.get("thread_id", "?")
            tracer.log_entry(state, thread_id)

            try:
                result = await func(state, *args, **kwargs)
                tracer.log_exit(result if isinstance(result, dict) else state, thread_id)
                return result
            except (RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; tracer should re-raise unexpected runtime/shape issues.
                logger.error(f"[{thread_id}] !!! ERROR in {component_name}: {e}")
                raise

        @wraps(func)
        def sync_wrapper(state: Dict[str, Any], *args, **kwargs):
            thread_id = state.get("thread_id", "?")
            tracer.log_entry(state, thread_id)

            try:
                result = func(state, *args, **kwargs)
                tracer.log_exit(result if isinstance(result, dict) else state, thread_id)
                return result
            except (RuntimeError, ValueError, TypeError, KeyError) as e:
                # TD1-2: Avoid blind exception handling; tracer should re-raise unexpected runtime/shape issues.
                logger.error(f"[{thread_id}] !!! ERROR in {component_name}: {e}")
                raise

        # Return appropriate wrapper based on function type
        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


# Convenience function for quick tracing without decorator
def trace_state_inline(
    component_name: str,
    state: Dict[str, Any],
    phase: str = "checkpoint",
    fields: Set[str] = None
):
    """
    Quick inline state trace for debugging.

    Usage:
        trace_state_inline("normalization", state, "after_phase3", {"normalized_fields", "anchor_locks"})
    """
    if not _TRACING_ENABLED:
        return

    thread_id = state.get("thread_id", "?")
    check_fields = fields or DEFAULT_TRACKED_FIELDS

    logger.info(f"[{thread_id}] === {component_name}::{phase} ===")
    for field in sorted(check_fields):
        if field in IGNORED_FIELDS:
            continue
        val = state.get(field)
        if val is not None:
            summary = _summarize_value(val)
            logger.info(f"[{thread_id}]   {field}: {summary}")
