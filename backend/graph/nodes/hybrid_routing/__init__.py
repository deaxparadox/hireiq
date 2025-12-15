# graph/nodes/hybrid_routing/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/routing.py
"""

from domains.conversation import hybrid_intelligent_routing

__all__ = ['hybrid_intelligent_routing']
