# backend/utils/diagnostics/contracts.py
"""
Contract Validation - Declares and validates component input/output contracts.

Each component declares:
- requires: Fields it MUST have as input
- produces: Fields it MUST produce as output
- optional: Fields it MAY use if present
- consumes: Fields it reads but doesn't require

This helps catch issues where:
- A component expects a field that was never passed
- A component's output doesn't match downstream expectations
- State flow breaks across service boundaries

Usage:
    from utils.diagnostics import validate_state_contract, CONTRACTS

    # Validate before calling normalization
    issues = validate_state_contract("normalization", state)
    if issues:
        logger.warning(f"Contract violations: {issues}")

    # Or use the decorator
    @validate_contract("normalization")
    async def normalize_fields(state):
        ...
"""

import os
import logging
from dataclasses import dataclass, field
from typing import Set, Dict, Any, List, Optional, Callable
from functools import wraps

logger = logging.getLogger("contracts")

# Enable/disable contract validation via environment
_VALIDATION_ENABLED = os.environ.get("CONTRACT_VALIDATION_ENABLED", "").lower() in ("true", "1", "yes")


@dataclass
class ComponentContract:
    """
    Defines the input/output contract for a component.

    Attributes:
        name: Component name (for logging)
        requires: Fields that MUST be present and non-None in input
        produces: Fields that MUST be present and non-None in output
        optional: Fields that MAY be present (used but not required)
        consumes: Fields that are read (for documentation purposes)
        nested_requires: Nested paths that must exist (e.g., "extraction_metadata.intent")
    """
    name: str
    requires: Set[str] = field(default_factory=set)
    produces: Set[str] = field(default_factory=set)
    optional: Set[str] = field(default_factory=set)
    consumes: Set[str] = field(default_factory=set)
    nested_requires: Set[str] = field(default_factory=set)


# ============================================================================
# COMPONENT CONTRACTS
# Define contracts for each major component in the pipeline
# ============================================================================

CONTRACTS: Dict[str, ComponentContract] = {
    # Extract and Normalize Node (composite)
    "extract_and_normalize": ComponentContract(
        name="extract_and_normalize",
        requires={"current_message", "thread_id"},
        produces={
            "extracted_fields", "extraction_metadata", "raw_extractions",
            "normalized_fields", "normalized_keys", "normalization_metadata",
            "query_rewrite_metadata",
        },
        optional={"conversation_context", "profile", "active_context", "messages"},
        consumes={"turn_count", "search_context"},
    ),

    # Query Rewrite Service
    "query_rewrite": ComponentContract(
        name="query_rewrite",
        requires={"current_message"},
        produces=set(),  # Returns RewrittenQuery object, not state
        optional={"search_context"},
        consumes=set(),
    ),

    # Extraction Service
    "extraction": ComponentContract(
        name="extraction",
        requires={"current_message", "thread_id"},
        produces={"extracted_fields", "extraction_metadata", "raw_extractions"},
        optional={
            "conversation_context", "profile", "messages",
            "query_rewrite_metadata",  # PR1: Now passed from extract_and_normalize
        },
        consumes={"turn_count"},
        nested_requires=set(),
    ),

    # Normalization Service
    "normalization": ComponentContract(
        name="normalization",
        requires={"extracted_fields", "thread_id"},
        produces={"normalized_fields", "normalized_keys", "normalization_metadata"},
        optional={
            "raw_extractions", "conversation_context", "active_context",
            "extraction_metadata", "profile", "normalized_keys",
            "query_rewrite_metadata",  # PR1: Critical for field switch detection
        },
        consumes={"turn_count"},
        nested_requires={
            "extraction_metadata.turn_classification",  # For anchor decisions
        },
    ),

    # Context Memory Service
    "context_memory": ComponentContract(
        name="context_memory",
        requires={"conversation_context", "thread_id"},
        produces={"conversation_context", "profile"},
        optional={
            "extracted_fields", "normalized_fields", "extraction_metadata",
            "query_results", "active_context", "dimensions", "search_context",
        },
        consumes={"current_message"},
    ),

    # Search Node
    "search": ComponentContract(
        name="search",
        requires={"normalized_fields", "thread_id"},
        produces={"query_results", "search_metadata"},
        optional={
            "conversation_context", "profile", "search_context",
            "normalized_keys", "normalization_metadata",
        },
        consumes={"turn_count"},
    ),

    # Response Generation
    "response_generation": ComponentContract(
        name="response_generation",
        requires={"thread_id"},
        produces={"response", "response_metadata"},
        optional={
            "query_results", "normalized_fields", "extraction_metadata",
            "conversation_context", "profile",
        },
        consumes={"current_message"},
    ),

    # Routing/Decision Node
    "decide_route": ComponentContract(
        name="decide_route",
        requires={"extraction_metadata", "thread_id"},
        produces={"routing_decision"},
        optional={
            "normalized_fields", "conversation_context", "query_results",
        },
        consumes={"current_message"},
        nested_requires={"extraction_metadata.intent"},
    ),
}


def register_contract(name: str, contract: ComponentContract):
    """Register a new contract or override an existing one."""
    CONTRACTS[name] = contract
    logger.debug(f"Registered contract for '{name}'")


def _get_nested_value(data: Dict, path: str) -> Any:
    """Get a nested value using dot notation."""
    parts = path.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def validate_state_contract(
    component_name: str,
    state: Dict[str, Any],
    phase: str = "input",
    raise_on_error: bool = False
) -> List[str]:
    """
    Validate that state meets a component's contract.

    Args:
        component_name: Name of the component (must be in CONTRACTS)
        state: The state dict to validate
        phase: "input" to check requires, "output" to check produces
        raise_on_error: If True, raise ValueError on validation failure

    Returns:
        List of validation issue strings (empty if valid)
    """
    if component_name not in CONTRACTS:
        logger.warning(f"No contract defined for '{component_name}'")
        return []

    contract = CONTRACTS[component_name]
    issues = []
    thread_id = state.get("thread_id", "?")

    # Check required fields based on phase
    if phase == "input":
        check_fields = contract.requires
        nested_check = contract.nested_requires
    else:  # output
        check_fields = contract.produces
        nested_check = set()

    # Validate top-level required fields
    for field in check_fields:
        val = state.get(field)
        if val is None:
            issues.append(f"MISSING: {contract.name} {phase} requires '{field}' but it's None/missing")

    # Validate nested required paths
    for path in nested_check:
        val = _get_nested_value(state, path)
        if val is None:
            issues.append(f"MISSING_NESTED: {contract.name} {phase} requires '{path}' but it's None/missing")

    # Log issues
    if issues:
        for issue in issues:
            logger.warning(f"[{thread_id}] CONTRACT: {issue}")

        if raise_on_error:
            raise ValueError(f"Contract validation failed for {component_name}: {issues}")

    return issues


def validate_contract(component_name: str, raise_on_error: bool = False):
    """
    Decorator to validate state contracts at component entry/exit.

    Usage:
        @validate_contract("normalization")
        async def normalize_fields(state):
            ...
    """
    def decorator(func: Callable):
        @wraps(func)
        async def async_wrapper(state: Dict[str, Any], *args, **kwargs):
            if not _VALIDATION_ENABLED:
                return await func(state, *args, **kwargs)

            # Validate input
            input_issues = validate_state_contract(component_name, state, "input", raise_on_error)

            # Execute function
            result = await func(state, *args, **kwargs)

            # Validate output
            if isinstance(result, dict):
                output_issues = validate_state_contract(component_name, result, "output", raise_on_error)

            return result

        @wraps(func)
        def sync_wrapper(state: Dict[str, Any], *args, **kwargs):
            if not _VALIDATION_ENABLED:
                return func(state, *args, **kwargs)

            # Validate input
            input_issues = validate_state_contract(component_name, state, "input", raise_on_error)

            # Execute function
            result = func(state, *args, **kwargs)

            # Validate output
            if isinstance(result, dict):
                output_issues = validate_state_contract(component_name, result, "output", raise_on_error)

            return result

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


def get_all_contracts_summary() -> str:
    """Get a formatted summary of all registered contracts."""
    lines = ["=" * 60, "COMPONENT CONTRACTS SUMMARY", "=" * 60, ""]

    for name, contract in sorted(CONTRACTS.items()):
        lines.append(f"{contract.name}:")
        lines.append(f"  requires: {sorted(contract.requires)}")
        lines.append(f"  produces: {sorted(contract.produces)}")
        if contract.optional:
            lines.append(f"  optional: {sorted(contract.optional)}")
        if contract.nested_requires:
            lines.append(f"  nested_requires: {sorted(contract.nested_requires)}")
        lines.append("")

    return "\n".join(lines)


def check_pipeline_connectivity() -> List[str]:
    """
    Check that component contracts are compatible (outputs match downstream inputs).

    Returns list of potential issues.
    """
    issues = []

    # Define the pipeline order
    pipeline = [
        "query_rewrite",
        "extraction",
        "normalization",
        "context_memory",
        "decide_route",
        "search",
        "response_generation",
    ]

    # Track what fields have been produced so far
    available_fields: Set[str] = {"current_message", "thread_id", "turn_count"}

    for component_name in pipeline:
        if component_name not in CONTRACTS:
            continue

        contract = CONTRACTS[component_name]

        # Check if required fields are available
        for field in contract.requires:
            if field not in available_fields:
                issues.append(
                    f"PIPELINE GAP: '{component_name}' requires '{field}' "
                    f"but no upstream component produces it"
                )

        # Add produced fields to available set
        available_fields.update(contract.produces)
        available_fields.update(contract.optional)  # Optional fields might be passed through

    return issues
