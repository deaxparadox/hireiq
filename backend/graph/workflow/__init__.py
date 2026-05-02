# backend/graph/workflow/__init__.py
"""
LangGraph Workflow Package

Contains:
- graph.py: The simplified 1-node StateGraph workflow definition
"""

from graph.workflow.graph import get_enhanced_workflow

__all__ = [
    "get_enhanced_workflow",
]
