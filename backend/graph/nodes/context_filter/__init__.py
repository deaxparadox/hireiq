# graph/nodes/context_filter/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/context_filter.py
"""

from domains.conversation import filter_shown_companies, has_filterable_context

__all__ = ['filter_shown_companies', 'has_filterable_context']
