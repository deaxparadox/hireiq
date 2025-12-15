# graph/nodes/user_check/__init__.py
"""
SHIM: This module re-exports from domains/conversation.
Implementation moved to: backend/domains/conversation/user_identity.py
"""

from domains.conversation import check_user_status

__all__ = ['check_user_status']
