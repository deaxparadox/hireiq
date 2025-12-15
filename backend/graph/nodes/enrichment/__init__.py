# graph/nodes/enrichment/__init__.py
"""
SHIM: This module re-exports from domains/response.
Implementation moved to: backend/domains/response/enrichment.py
"""

from domains.response import enrich_results

__all__ = ['enrich_results']
