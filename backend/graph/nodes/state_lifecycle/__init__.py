# graph/nodes/state_lifecycle/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/state_lifecycle.py
"""

from domains.conversation import clear_turn_state, get_turn_scoped_summary

__all__ = ['clear_turn_state', 'get_turn_scoped_summary']
