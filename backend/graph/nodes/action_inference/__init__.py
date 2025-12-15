# graph/nodes/action_inference/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/action_inference.py
"""

from domains.conversation import infer_action_from_trajectory

__all__ = ['infer_action_from_trajectory']
