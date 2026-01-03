"""
Search Context - Single Source of Truth for Active Search Parameters

This module provides a lightweight dataclass and helper functions to manage
search context, eliminating the scattered state problem (C2 from architecture audit).

Key Problems This Solves:
- C1: Key naming chaos (target_industry vs industry)
- C2: Context stored in 6+ different places
- C4: Hidden key transformations

Before SearchContext:
    - current_search.get("industry") or current_search.get("target_industry") or
      sticky_context.get("industry") or normalized_fields.get("target_industry")

After SearchContext:
    - search_ctx = get_search_context(state)
    - search_ctx.industry  # Always works, always consistent

Usage:
    from core.search_context import SearchContext, get_search_context, set_search_context

    # Reading
    search_ctx = get_search_context(state)
    if search_ctx.industry:
        filters["industry"] = search_ctx.industry

    # Writing
    new_ctx = SearchContext(
        industry="Financial Technology",
        location="Amsterdam",
        turn_number=state["turn_count"],
        source="search_companies"
    )
    set_search_context(state, new_ctx)
"""

import logging
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

logger = logging.getLogger(__name__)


@dataclass
class SearchContext:
    """
    Active search parameters - single source of truth.

    This replaces the scattered context across:
    - conversation_context["current_search"]
    - active_context["sticky_context"]
    - normalized_fields
    - extracted_fields

    All field names use CANONICAL forms (no more target_industry vs industry chaos).
    """

    # Core filters (canonical names - these are the standard)
    industry: Optional[str] = None
    location: Optional[str | List[str]] = None  # Can be string or list
    role: Optional[str] = None
    company_type: Optional[str] = None
    company_name: Optional[str] = None
    remote_friendly: Optional[bool] = None
    skills: List[str] = field(default_factory=list)

    # NEW: Profile-based preference filters (2024-12-04)
    visa_sponsorship: Optional[str] = None  # "yes" or "no"
    min_salary: Optional[int] = None
    working_language: Optional[str] = None

    # NEW: Priority metadata (NOT filters, just context for job verification)
    user_priorities: Dict[str, Any] = field(default_factory=dict)

    # Metadata for debugging
    turn_number: int = 0
    # source: The INTENT that triggered this context (e.g., "search_companies", "refine_search")
    # NOTE: For turn type ("new_search" | "refinement" | "continuation"),
    # use extraction_metadata["turn_classification"]["turn_type"] instead
    source: str = "unknown"

    def is_empty(self) -> bool:
        """Check if context has any actual search parameters."""
        return not any([
            self.industry,
            self.location,
            self.role,
            self.company_type,
            self.company_name,
            self.skills,
            self.visa_sponsorship,
            self.min_salary,
            self.working_language,
        ])

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dict for backwards compatibility with legacy code.

        Returns dict with only the search parameters (no metadata).
        """
        return {
            "industry": self.industry,
            "location": self.location,
            "role": self.role,
            "company_type": self.company_type,
            "company_name": self.company_name,
            "remote_friendly": self.remote_friendly,
            "skills": self.skills,
            "visa_sponsorship": self.visa_sponsorship,
            "min_salary": self.min_salary,
            "working_language": self.working_language,
            "user_priorities": self.user_priorities,
        }

    def to_json_safe_dict(self) -> Dict[str, Any]:
        """
        Convert to JSON-safe dict for state storage.

        Returns dict with all fields including metadata for serialization.
        """
        return {
            "industry": self.industry,
            "location": self.location,
            "role": self.role,
            "company_type": self.company_type,
            "company_name": self.company_name,
            "remote_friendly": self.remote_friendly,
            "skills": self.skills,
            "visa_sponsorship": self.visa_sponsorship,
            "min_salary": self.min_salary,
            "working_language": self.working_language,
            "user_priorities": self.user_priorities,
            "turn_number": self.turn_number,
            "source": self.source,
        }

    def __repr__(self) -> str:
        """Compact representation for logging."""
        parts = []
        if self.industry:
            parts.append(f"industry={self.industry}")
        if self.location:
            parts.append(f"location={self.location}")
        if self.role:
            parts.append(f"role={self.role}")
        if self.company_type:
            parts.append(f"type={self.company_type}")
        if self.company_name:
            parts.append(f"company={self.company_name}")
        if self.remote_friendly:
            parts.append(f"remote={self.remote_friendly}")
        if self.skills:
            parts.append(f"skills={len(self.skills)}")

        params_str = ", ".join(parts) if parts else "empty"
        return f"SearchContext({params_str} | turn={self.turn_number}, source={self.source})"


def get_search_context(state: Dict[str, Any]) -> SearchContext:
    """
    Read search context from state - THE ONLY way to read search parameters.

    Migration logic (gradually moving from messy to clean):
    1. Check if state["search_context"] exists (new way)
    2. Fall back to reading from scattered locations (old way)
    3. Build SearchContext from whatever we find

    This function eliminates all the fallback chains in legacy.py.

    Args:
        state: ConversationState dict

    Returns:
        SearchContext with search parameters (may be empty if no search active)
    """
    # Priority 1: Read from canonical location (after Phase 2 migration)
    if "search_context" in state:
        ctx = state["search_context"]
        # Always stored as dict now (JSON-safe)
        if isinstance(ctx, dict):
            return SearchContext(**ctx)
        # Legacy: if somehow still an object, return as-is
        if isinstance(ctx, SearchContext):
            return ctx

    # Priority 2: Build from scattered legacy locations
    # This is the "messy" code we're replacing, but we need it during migration

    current_search = state.get("conversation_context", {}).get("current_search", {})
    sticky = state.get("active_context", {}).get("sticky_context", {})
    normalized = state.get("normalized_fields", {})
    extracted = state.get("extracted_fields", {})

    # Reconstruct SearchContext from scattered state
    # Use fallback chains one last time, then this goes away after migration
    return SearchContext(
        # Industry: check all possible names
        industry=(
            current_search.get("industry") or
            sticky.get("industry") or
            normalized.get("target_industry") or
            extracted.get("target_industry")
        ),

        # Location: check all possible names
        location=(
            current_search.get("location") or
            sticky.get("location") or
            normalized.get("location") or
            extracted.get("location")
        ),

        # Role: usually current_role in normalized
        role=(
            current_search.get("role") or
            normalized.get("current_role") or
            extracted.get("current_role")
        ),

        # Company type
        company_type=(
            current_search.get("company_type") or
            normalized.get("target_company_type") or
            extracted.get("target_company_type")
        ),

        # Company name
        company_name=(
            current_search.get("company_name") or
            current_search.get("company") or  # Legacy key
            normalized.get("company") or
            extracted.get("company")
        ),

        # Remote friendly
        remote_friendly=current_search.get("remote_friendly"),

        # Skills
        skills=(
            current_search.get("skills", []) or
            normalized.get("target_skills", []) or
            extracted.get("target_skills", [])
        ),

        # Metadata
        turn_number=state.get("turn_count", 0),
        source=state.get("intent", "unknown"),
    )


def set_search_context(state: Dict[str, Any], ctx: SearchContext) -> None:
    """
    Write search context to state - THE ONLY way to write search parameters.

    During migration (Phase 2), we dual-write:
    1. To state["search_context"] (new canonical location)
    2. To conversation_context["current_search"] (legacy compatibility)

    After migration complete, we'll remove the legacy write.

    Args:
        state: ConversationState dict to update
        ctx: SearchContext to save
    """
    thread_id = state.get("thread_id", "unknown")
    logger.info(f"[{thread_id}] SET_SEARCH_CONTEXT: industry={ctx.industry}, location={ctx.location}, "
                f"role={ctx.role}, source={ctx.source}, turn={ctx.turn_number}")

    # Write to canonical location as JSON-safe dict (not the object)
    # This ensures state can be serialized for checkpointing
    state["search_context"] = ctx.to_json_safe_dict()

    # TEMPORARY: Mirror to legacy location for backwards compatibility
    # TODO: Remove this after all nodes are migrated to use get_search_context()

    if "conversation_context" not in state:
        state["conversation_context"] = {}

    state["conversation_context"]["current_search"] = {
        "industry": ctx.industry,
        "location": ctx.location,
        "role": ctx.role,
        "company_type": ctx.company_type,
        "company_name": ctx.company_name,
        "remote_friendly": ctx.remote_friendly,
        "skills": ctx.skills,
    }

    # Also mirror to sticky_context if this is a new search or continuation
    # Sticky context persists across turns
    if ctx.source in ["search_companies", "new_search", "continuation"]:
        if "active_context" not in state:
            state["active_context"] = {}
        if "sticky_context" not in state["active_context"]:
            state["active_context"]["sticky_context"] = {}

        sticky = state["active_context"]["sticky_context"]

        # Update sticky with non-None values
        if ctx.industry:
            sticky["industry"] = ctx.industry
        if ctx.location:
            sticky["location"] = ctx.location
        if ctx.role:
            sticky["role"] = ctx.role
        if ctx.company_type:
            sticky["company_type"] = ctx.company_type

        sticky["last_updated_turn"] = ctx.turn_number


# =============================================================================
# DEPRECATION TRACKING LAYER
# =============================================================================
# This section provides instrumentation to identify legacy state access patterns
# that need migration. It logs warnings with caller location for easy tracking.
#
# IMPORTANT: This is a temporary layer for Phase 1 migration visibility.
# Remove after all readers are migrated to get_search_context()/set_search_context().
# =============================================================================

import traceback
from dataclasses import dataclass as dc_dataclass, field as dc_field
from typing import Set
from collections import defaultdict
from datetime import datetime

# Dedicated logger for deprecation tracking - separate from main logger
_deprecation_logger = logging.getLogger("deprecated.state_access")


@dc_dataclass
class DeprecationTracker:
    """
    Tracks deprecated state access patterns for migration planning.

    This class collects and reports legacy access patterns, making it easy
    to identify which files need migration and how frequently they access
    deprecated paths.

    Thread-safe: Uses defaultdict for atomic increment.
    """
    # Access counts by (file, line, access_type)
    _access_counts: Dict[str, int] = dc_field(default_factory=lambda: defaultdict(int))
    # Unique caller locations
    _unique_callers: Set[str] = dc_field(default_factory=set)
    # When tracking started
    _started_at: str = dc_field(default_factory=lambda: datetime.now().isoformat())

    def record_access(self, caller_file: str, caller_line: int, access_type: str) -> None:
        """Record a deprecated access pattern."""
        key = f"{caller_file}:{caller_line}:{access_type}"
        self._access_counts[key] += 1
        self._unique_callers.add(f"{caller_file}:{caller_line}")

    def get_report(self) -> Dict[str, Any]:
        """Generate a summary report for migration planning."""
        return {
            "started_at": self._started_at,
            "total_accesses": sum(self._access_counts.values()),
            "unique_locations": len(self._unique_callers),
            "by_location": dict(self._access_counts),
            "files_needing_migration": sorted(set(
                loc.rsplit(":", 1)[0] for loc in self._unique_callers
            ))
        }


# Global tracker instance
_tracker = DeprecationTracker()


def _get_caller_info(stack_depth: int = 3) -> tuple:
    """
    Get caller file and line from stack.

    Args:
        stack_depth: How far up the stack to look (default 3 for wrapper calls)

    Returns:
        Tuple of (filename, line_number)
    """
    try:
        stack = traceback.extract_stack()
        if len(stack) >= stack_depth:
            caller = stack[-stack_depth]
            return caller.filename, caller.lineno
    except Exception:
        pass
    return "unknown", 0


def get_current_search_DEPRECATED(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: Use get_search_context() instead.

    This wrapper provides backwards compatibility while logging deprecation
    warnings to identify code that needs migration.

    Migration path:
        # OLD (deprecated):
        current_search = state.get("conversation_context", {}).get("current_search", {})
        industry = current_search.get("industry")

        # NEW (recommended):
        from core.search_context import get_search_context
        ctx = get_search_context(state)
        industry = ctx.industry

    Args:
        state: ConversationState dict

    Returns:
        Legacy current_search dict (may be empty)
    """
    caller_file, caller_line = _get_caller_info()

    # Record for migration tracking
    _tracker.record_access(caller_file, caller_line, "current_search")

    # Log warning with caller location
    _deprecation_logger.warning(
        f"[DEPRECATED] current_search accessed from {caller_file}:{caller_line} - "
        f"Migrate to get_search_context()"
    )

    # Return legacy data (backwards compatible)
    return state.get("conversation_context", {}).get("current_search", {})


def get_sticky_context_DEPRECATED(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    DEPRECATED: Use get_search_context() for search params, get_anchor_state() for anchors.

    This wrapper provides backwards compatibility while logging deprecation
    warnings to identify code that needs migration.

    Migration path:
        # OLD (deprecated):
        sticky = state.get("active_context", {}).get("sticky_context", {})
        industry = sticky.get("industry")

        # NEW for search params:
        from core.search_context import get_search_context
        ctx = get_search_context(state)
        industry = ctx.industry

        # NEW for anchor state (multi-turn preservation):
        # Use AnchorManager in normalization_anchor.py

    Args:
        state: ConversationState dict

    Returns:
        Legacy sticky_context dict (may be empty)
    """
    caller_file, caller_line = _get_caller_info()

    # Record for migration tracking
    _tracker.record_access(caller_file, caller_line, "sticky_context")

    # Log warning with caller location
    _deprecation_logger.warning(
        f"[DEPRECATED] sticky_context accessed from {caller_file}:{caller_line} - "
        f"Migrate to get_search_context() or AnchorManager"
    )

    # Return legacy data (backwards compatible)
    return state.get("active_context", {}).get("sticky_context", {})


def get_deprecation_report() -> Dict[str, Any]:
    """
    Get a report of all deprecated access patterns.

    Use this to identify which files need migration and prioritize work.

    Returns:
        Dict with:
        - started_at: When tracking began
        - total_accesses: Total deprecated access count
        - unique_locations: Number of unique code locations
        - by_location: Counts per file:line:type
        - files_needing_migration: List of files to update

    Example usage:
        from core.search_context import get_deprecation_report
        report = get_deprecation_report()
        print(f"Files to migrate: {report['files_needing_migration']}")
    """
    return _tracker.get_report()


def reset_deprecation_tracker() -> None:
    """
    Reset the deprecation tracker (for testing).

    This clears all recorded access patterns and restarts tracking.
    """
    global _tracker
    _tracker = DeprecationTracker()
