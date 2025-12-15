# graph/nodes/response/__init__.py
"""
SHIM: This module re-exports from domains/response.
Implementation moved to: backend/domains/response/response.py
"""

from domains.response import generate_contextual_response

__all__ = ['generate_contextual_response']
