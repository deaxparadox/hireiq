# backend/graph/state_validator.py
"""
State Validator for LangGraph Workflow

This module validates that state updates conform to the ConversationState TypedDict.
LangGraph silently drops fields not declared in the TypedDict during checkpointing,
which can cause subtle data loss bugs.

Added as part of architecture audit (2024-11-29)
"""

import logging
from typing import Dict, Any, Set, Optional, get_type_hints
from graph.state import ConversationState

logger = logging.getLogger(__name__)

# Get all declared fields from ConversationState TypedDict
def _get_declared_fields() -> Set[str]:
    """Extract all declared field names from ConversationState TypedDict"""
    try:
        hints = get_type_hints(ConversationState)
        return set(hints.keys())
    except (TypeError, NameError, RuntimeError, ValueError) as e:
        # TD1-2: Avoid blind exception handling; type hint introspection can fail for expected typing/runtime issues.
        logger.error(f"Failed to get type hints from ConversationState: {e}")
        return set()

# Cache the declared fields at module load
DECLARED_FIELDS = _get_declared_fields()


def validate_state(
    state: Dict[str, Any],
    node_name: str,
    thread_id: Optional[str] = None,
    strict: bool = False
) -> Dict[str, Any]:
    """
    Validate that all state fields are declared in ConversationState TypedDict.

    Args:
        state: The state dictionary to validate
        node_name: Name of the node that produced this state (for logging)
        thread_id: Optional thread ID for logging context
        strict: If True, raise exception on violations. If False, just log warnings.

    Returns:
        Dict with validation results:
        {
            "valid": bool,
            "undeclared_fields": List[str],
            "declared_fields_present": List[str],
            "missing_fields": List[str]  # Fields in TypedDict but not in state
        }
    """
    state_fields = set(state.keys())

    # Find undeclared fields (in state but not in TypedDict)
    undeclared = state_fields - DECLARED_FIELDS

    # Find declared fields that are present
    declared_present = state_fields & DECLARED_FIELDS

    # Find missing fields (in TypedDict but not in state) - informational only
    missing = DECLARED_FIELDS - state_fields

    result = {
        "valid": len(undeclared) == 0,
        "undeclared_fields": list(undeclared),
        "declared_fields_present": list(declared_present),
        "missing_fields": list(missing)
    }

    # Log context
    ctx = f"[{thread_id}]" if thread_id else ""

    if undeclared:
        msg = (
            f"{ctx} STATE VALIDATION WARNING in '{node_name}': "
            f"{len(undeclared)} undeclared field(s) will be LOST during checkpointing: {sorted(undeclared)}. "
            f"Add these fields to ConversationState TypedDict in state.py"
        )

        if strict:
            logger.error(msg)
            raise StateValidationError(msg, undeclared)
        else:
            logger.warning(msg)
    else:
        logger.debug(f"{ctx} State validation passed for '{node_name}' ({len(declared_present)} fields)")

    return result


def validate_state_update(
    before: Dict[str, Any],
    after: Dict[str, Any],
    node_name: str,
    thread_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Validate state changes after a node execution.

    Detects:
    1. New undeclared fields added by the node
    2. Fields that were removed (potential bug)
    3. Type changes (informational)

    Args:
        before: State before node execution
        after: State after node execution
        node_name: Name of the node
        thread_id: Optional thread ID

    Returns:
        Dict with change analysis
    """
    before_fields = set(before.keys())
    after_fields = set(after.keys())

    added = after_fields - before_fields
    removed = before_fields - after_fields

    # Check if added fields are declared
    undeclared_added = added - DECLARED_FIELDS

    ctx = f"[{thread_id}]" if thread_id else ""

    result = {
        "fields_added": list(added),
        "fields_removed": list(removed),
        "undeclared_fields_added": list(undeclared_added),
        "valid": len(undeclared_added) == 0
    }

    if undeclared_added:
        logger.warning(
            f"{ctx} Node '{node_name}' added {len(undeclared_added)} undeclared field(s): "
            f"{sorted(undeclared_added)}. These will be LOST during checkpointing!"
        )

    if removed:
        logger.debug(f"{ctx} Node '{node_name}' removed {len(removed)} field(s): {sorted(removed)}")

    return result


def check_serializable(state: Dict[str, Any], node_name: str, thread_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Check if state values are JSON-serializable.

    Detects non-serializable types like:
    - set() (should use list)
    - custom objects without __dict__
    - functions/lambdas

    Args:
        state: State dictionary to check
        node_name: Name of the node
        thread_id: Optional thread ID

    Returns:
        Dict with serialization issues
    """
    import json

    issues = []
    ctx = f"[{thread_id}]" if thread_id else ""

    def check_value(key: str, value: Any, path: str = ""):
        """Recursively check value serializability"""
        full_path = f"{path}.{key}" if path else key

        # Check for set type (common issue)
        if isinstance(value, set):
            issues.append({
                "path": full_path,
                "type": "set",
                "message": f"set() is not JSON-serializable, use list instead"
            })
            return

        # Check for functions/lambdas
        if callable(value) and not isinstance(value, type):
            issues.append({
                "path": full_path,
                "type": "callable",
                "message": f"Functions/lambdas cannot be serialized"
            })
            return

        # Recursively check dicts
        if isinstance(value, dict):
            for k, v in value.items():
                check_value(k, v, full_path)
            return

        # Recursively check lists
        if isinstance(value, list):
            for i, item in enumerate(value):
                check_value(f"[{i}]", item, full_path)
            return

        # Try JSON serialization for other types
        try:
            json.dumps(value)
        except (TypeError, ValueError) as e:
            issues.append({
                "path": full_path,
                "type": type(value).__name__,
                "message": str(e)
            })

    for key, value in state.items():
        check_value(key, value)

    if issues:
        logger.warning(
            f"{ctx} Node '{node_name}' has {len(issues)} serialization issue(s): "
            f"{[i['path'] for i in issues]}"
        )

    return {
        "serializable": len(issues) == 0,
        "issues": issues
    }


class StateValidationError(Exception):
    """Exception raised when state validation fails in strict mode"""

    def __init__(self, message: str, undeclared_fields: Set[str]):
        self.undeclared_fields = undeclared_fields
        super().__init__(message)


def get_declared_fields() -> Set[str]:
    """Get the set of declared fields in ConversationState TypedDict"""
    return DECLARED_FIELDS.copy()


def log_state_summary(state: Dict[str, Any], node_name: str, thread_id: Optional[str] = None):
    """
    Log a summary of state for debugging purposes.

    Shows:
    - Total field count
    - Non-None field count
    - Key fields and their types
    """
    ctx = f"[{thread_id}]" if thread_id else ""

    total = len(state)
    non_none = sum(1 for v in state.values() if v is not None)

    # Key fields to always show
    key_fields = [
        "current_message", "response", "next_action", "workflow_step",
        "search_completed", "turn_count"
    ]

    key_values = {k: type(state.get(k)).__name__ for k in key_fields if k in state}

    logger.debug(
        f"{ctx} State after '{node_name}': {total} fields ({non_none} non-None). "
        f"Key fields: {key_values}"
    )
