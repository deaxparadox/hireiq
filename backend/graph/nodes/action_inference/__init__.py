# graph/nodes/action_inference/__init__.py
"""
Action Inference module.
"""

from graph.nodes.action_inference.action_inference import (
    infer_action_from_trajectory,
)

__all__ = [
    'infer_action_from_trajectory',
]
