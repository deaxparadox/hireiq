# backend/utils/diagnostics/state_diff.py
"""
State Diff Tool - Compares state before/after component execution.

This helps identify:
- Unexpected field changes
- Fields that should have changed but didn't
- State corruption or overwrites

Usage:
    from utils.diagnostics import diff_state, format_diff, StateDiffTracker

    # Simple diff
    changes = diff_state(state_before, state_after)
    print(format_diff(changes))

    # With tracker (automatically captures snapshots)
    tracker = StateDiffTracker("normalization")
    tracker.capture_before(state)
    # ... run component ...
    tracker.capture_after(state)
    changes = tracker.get_diff()
"""

import copy
import logging
from dataclasses import dataclass
from typing import Dict, Any, List, Tuple, Optional, Set
from datetime import datetime

logger = logging.getLogger("state_diff")


@dataclass
class StateChange:
    """Represents a single state change."""
    field: str
    change_type: str  # "ADDED", "REMOVED", "CHANGED", "UNCHANGED"
    old_value: Any
    new_value: Any
    nested_path: Optional[str] = None  # For nested field changes


def _deep_copy_safe(obj: Any) -> Any:
    """Safely deep copy an object, handling non-copyable types."""
    try:
        return copy.deepcopy(obj)
    except (TypeError, ValueError, RecursionError):
        # TD1-2: Avoid blind exception handling; deepcopy can fail for expected non-serializable/recursive structures.
        # If deep copy fails, return a summary instead
        if isinstance(obj, dict):
            return {"__summary__": f"dict with {len(obj)} keys"}
        elif isinstance(obj, list):
            return {"__summary__": f"list with {len(obj)} items"}
        else:
            return {"__summary__": f"<{type(obj).__name__}>"}


def _summarize_value(val: Any, max_len: int = 100) -> str:
    """Create a human-readable summary of a value."""
    if val is None:
        return "None"
    elif isinstance(val, dict):
        if "__summary__" in val:
            return val["__summary__"]
        keys = list(val.keys())[:5]
        more = f" +{len(val)-5}" if len(val) > 5 else ""
        return f"{{keys: {keys}{more}}}"
    elif isinstance(val, list):
        return f"[{len(val)} items]"
    elif isinstance(val, str):
        if len(val) > max_len:
            return f"'{val[:max_len]}...'"
        return f"'{val}'"
    elif isinstance(val, bool):
        return str(val)
    elif isinstance(val, (int, float)):
        return str(val)
    else:
        return f"<{type(val).__name__}>"


def _compare_values(old: Any, new: Any) -> bool:
    """Compare two values, handling complex types."""
    if type(old) != type(new):
        return False

    if isinstance(old, dict) and isinstance(new, dict):
        if set(old.keys()) != set(new.keys()):
            return False
        for key in old.keys():
            if not _compare_values(old[key], new[key]):
                return False
        return True

    if isinstance(old, list) and isinstance(new, list):
        if len(old) != len(new):
            return False
        for o, n in zip(old, new):
            if not _compare_values(o, n):
                return False
        return True

    return old == new


def diff_state(
    before: Dict[str, Any],
    after: Dict[str, Any],
    ignore_fields: Set[str] = None,
    track_nested: Set[str] = None
) -> List[StateChange]:
    """
    Compare state before and after a component execution.

    Args:
        before: State snapshot before execution
        after: State snapshot after execution
        ignore_fields: Fields to ignore in comparison (e.g., "messages", "thread_id")
        track_nested: Fields to track at nested level (e.g., {"active_context"} will
                     show changes within active_context, not just "changed")

    Returns:
        List of StateChange objects describing each change
    """
    ignore_fields = ignore_fields or {"messages", "thread_id"}
    track_nested = track_nested or set()
    changes = []

    all_keys = set(before.keys()) | set(after.keys())

    for key in sorted(all_keys):
        if key in ignore_fields:
            continue

        old_val = before.get(key)
        new_val = after.get(key)

        if old_val is None and new_val is not None:
            changes.append(StateChange(
                field=key,
                change_type="ADDED",
                old_value=None,
                new_value=new_val
            ))
        elif old_val is not None and new_val is None:
            changes.append(StateChange(
                field=key,
                change_type="REMOVED",
                old_value=old_val,
                new_value=None
            ))
        elif not _compare_values(old_val, new_val):
            changes.append(StateChange(
                field=key,
                change_type="CHANGED",
                old_value=old_val,
                new_value=new_val
            ))

            # Track nested changes for specified fields
            if key in track_nested and isinstance(old_val, dict) and isinstance(new_val, dict):
                nested_changes = diff_state(old_val, new_val, ignore_fields=set())
                for nc in nested_changes:
                    changes.append(StateChange(
                        field=key,
                        change_type=nc.change_type,
                        old_value=nc.old_value,
                        new_value=nc.new_value,
                        nested_path=nc.field
                    ))

    return changes


def format_diff(changes: List[StateChange], verbose: bool = False) -> str:
    """
    Format a list of state changes into a human-readable string.

    Args:
        changes: List of StateChange objects
        verbose: If True, show full values; if False, show summaries
    """
    if not changes:
        return "No changes detected"

    lines = ["State Changes:", "-" * 40]

    for change in changes:
        field_name = change.field
        if change.nested_path:
            field_name = f"{change.field}.{change.nested_path}"

        if verbose:
            old_str = repr(change.old_value)
            new_str = repr(change.new_value)
        else:
            old_str = _summarize_value(change.old_value)
            new_str = _summarize_value(change.new_value)

        if change.change_type == "ADDED":
            lines.append(f"  + {field_name}: {new_str}")
        elif change.change_type == "REMOVED":
            lines.append(f"  - {field_name}: was {old_str}")
        elif change.change_type == "CHANGED":
            lines.append(f"  ~ {field_name}: {old_str} -> {new_str}")

    return "\n".join(lines)


class StateDiffTracker:
    """
    Tracks state changes through a component's execution.

    Usage:
        tracker = StateDiffTracker("normalization")
        tracker.capture_before(state)
        # ... run component ...
        tracker.capture_after(state)

        # Get changes
        changes = tracker.get_diff()
        print(tracker.format_report())

        # Check for specific fields
        if tracker.field_changed("normalized_fields"):
            print("normalized_fields was updated")
    """

    def __init__(
        self,
        component_name: str,
        ignore_fields: Set[str] = None,
        track_nested: Set[str] = None
    ):
        """
        Initialize the tracker.

        Args:
            component_name: Name of the component being tracked
            ignore_fields: Fields to ignore in diff
            track_nested: Fields to track at nested level
        """
        self.component_name = component_name
        self.ignore_fields = ignore_fields or {"messages", "thread_id"}
        self.track_nested = track_nested or {"active_context", "extraction_metadata", "normalization_metadata"}

        self.before_snapshot: Optional[Dict] = None
        self.after_snapshot: Optional[Dict] = None
        self.before_time: Optional[datetime] = None
        self.after_time: Optional[datetime] = None
        self._changes: Optional[List[StateChange]] = None

    def capture_before(self, state: Dict[str, Any]):
        """Capture state snapshot before component execution."""
        self.before_snapshot = {}
        for key, val in state.items():
            if key not in self.ignore_fields:
                self.before_snapshot[key] = _deep_copy_safe(val)
        self.before_time = datetime.now()
        self._changes = None  # Reset cached changes

    def capture_after(self, state: Dict[str, Any]):
        """Capture state snapshot after component execution."""
        self.after_snapshot = {}
        for key, val in state.items():
            if key not in self.ignore_fields:
                self.after_snapshot[key] = _deep_copy_safe(val)
        self.after_time = datetime.now()
        self._changes = None  # Reset cached changes

    def get_diff(self) -> List[StateChange]:
        """Get list of state changes between before and after snapshots."""
        if self.before_snapshot is None or self.after_snapshot is None:
            raise ValueError("Must call capture_before() and capture_after() first")

        if self._changes is None:
            self._changes = diff_state(
                self.before_snapshot,
                self.after_snapshot,
                self.ignore_fields,
                self.track_nested
            )

        return self._changes

    def field_changed(self, field: str) -> bool:
        """Check if a specific field changed."""
        changes = self.get_diff()
        return any(c.field == field and c.change_type != "UNCHANGED" for c in changes)

    def field_added(self, field: str) -> bool:
        """Check if a specific field was added."""
        changes = self.get_diff()
        return any(c.field == field and c.change_type == "ADDED" for c in changes)

    def field_removed(self, field: str) -> bool:
        """Check if a specific field was removed."""
        changes = self.get_diff()
        return any(c.field == field and c.change_type == "REMOVED" for c in changes)

    def get_field_before(self, field: str) -> Any:
        """Get a field's value from the before snapshot."""
        if self.before_snapshot is None:
            return None
        return self.before_snapshot.get(field)

    def get_field_after(self, field: str) -> Any:
        """Get a field's value from the after snapshot."""
        if self.after_snapshot is None:
            return None
        return self.after_snapshot.get(field)

    def format_report(self, verbose: bool = False) -> str:
        """Generate a formatted report of all changes."""
        changes = self.get_diff()

        elapsed_ms = 0
        if self.before_time and self.after_time:
            elapsed_ms = (self.after_time - self.before_time).total_seconds() * 1000

        lines = [
            "=" * 60,
            f"STATE DIFF REPORT: {self.component_name}",
            f"Execution time: {elapsed_ms:.1f}ms",
            "=" * 60,
            "",
        ]

        if not changes:
            lines.append("No state changes detected")
        else:
            lines.append(f"Total changes: {len(changes)}")
            lines.append("")

            # Group by change type
            added = [c for c in changes if c.change_type == "ADDED"]
            removed = [c for c in changes if c.change_type == "REMOVED"]
            changed = [c for c in changes if c.change_type == "CHANGED"]

            if added:
                lines.append("ADDED:")
                for c in added:
                    field_name = f"{c.field}.{c.nested_path}" if c.nested_path else c.field
                    lines.append(f"  + {field_name}: {_summarize_value(c.new_value)}")
                lines.append("")

            if removed:
                lines.append("REMOVED:")
                for c in removed:
                    field_name = f"{c.field}.{c.nested_path}" if c.nested_path else c.field
                    lines.append(f"  - {field_name}")
                lines.append("")

            if changed:
                lines.append("CHANGED:")
                for c in changed:
                    field_name = f"{c.field}.{c.nested_path}" if c.nested_path else c.field
                    old_sum = _summarize_value(c.old_value)
                    new_sum = _summarize_value(c.new_value)
                    lines.append(f"  ~ {field_name}:")
                    lines.append(f"      before: {old_sum}")
                    lines.append(f"      after:  {new_sum}")
                lines.append("")

        return "\n".join(lines)

    def log_report(self, log_level: int = logging.INFO):
        """Log the diff report."""
        report = self.format_report()
        for line in report.split("\n"):
            logger.log(log_level, line)
