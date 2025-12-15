# graph/nodes/clarification/__init__.py
"""
SHIM: This module re-exports from domains/response.
Implementation moved to: backend/domains/response/clarification.py
"""

from domains.response import (
    generate_clarification,
    generate_contextual_clarification,
    should_request_clarification,
)

__all__ = [
    'generate_clarification',
    'generate_contextual_clarification',
    'should_request_clarification',
]
