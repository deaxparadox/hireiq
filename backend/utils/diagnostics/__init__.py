# backend/utils/diagnostics/__init__.py
"""
Diagnostic utilities for debugging state flow, contract validation, and pipeline issues.

These tools are designed to be opt-in and non-invasive to the main workflow.

Usage:
    # Enable state tracing (set env var or call directly)
    from utils.diagnostics import enable_state_tracing, disable_state_tracing
    enable_state_tracing()

    # Validate contracts
    from utils.diagnostics import validate_state_contract, CONTRACTS
    issues = validate_state_contract("normalization", state)

    # Diff state changes
    from utils.diagnostics import diff_state
    changes = diff_state(state_before, state_after)
"""

from utils.diagnostics.state_tracer import (
    trace_state,
    enable_state_tracing,
    disable_state_tracing,
    is_tracing_enabled,
    StateTraceLogger,
)

from utils.diagnostics.contracts import (
    ComponentContract,
    validate_state_contract,
    CONTRACTS,
    register_contract,
)

from utils.diagnostics.state_diff import (
    diff_state,
    format_diff,
    StateDiffTracker,
)

__all__ = [
    # State Tracer
    'trace_state',
    'enable_state_tracing',
    'disable_state_tracing',
    'is_tracing_enabled',
    'StateTraceLogger',
    # Contracts
    'ComponentContract',
    'validate_state_contract',
    'CONTRACTS',
    'register_contract',
    # State Diff
    'diff_state',
    'format_diff',
    'StateDiffTracker',
]
