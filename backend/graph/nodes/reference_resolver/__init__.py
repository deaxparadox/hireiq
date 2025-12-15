# graph/nodes/reference_resolver/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/reference_resolution.py
"""

from domains.conversation import (
    resolve_references,
    get_referenced_companies,
    has_company_references,
    get_reference_confidence,
)

__all__ = [
    'resolve_references',
    'get_referenced_companies',
    'has_company_references',
    'get_reference_confidence',
]
