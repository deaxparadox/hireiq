# graph/nodes/feedback/__init__.py
"""
SHIM: This module re-exports from domains/response.
Implementation moved to: backend/domains/response/feedback.py
"""

from domains.response import process_feedback

__all__ = ['process_feedback']
