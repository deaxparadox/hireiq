# graph/nodes/context_memory/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/context_memory.py
"""

from domains.conversation import update_context_memory

__all__ = ['update_context_memory']
