"""
Workflow monitoring system to track all node executions with real-time broadcasting
"""
import logging
import asyncio
from typing import Dict, List
from datetime import datetime
import json
import httpx

logger = logging.getLogger(__name__)

# Human-readable step names for frontend display
NODE_DISPLAY_NAMES = {
    "check_user": "Checking user context",
    "clear_turn_state": "Preparing conversation",
    "extraction": "Understanding your request",
    "normalization": "Normalizing search terms",
    "context_memory": "Loading conversation context",
    "semantic_parser": "Analyzing query semantics",
    "action_inference": "Determining intent",
    "reference_resolver": "Resolving references",
    "hybrid_routing": "Planning search strategy",
    "search": "Searching company database",
    "post_search_context": "Processing search results",
    "clarification": "Preparing clarification",
    "enrichment": "Enriching company data",
    "response_generation": "Preparing recommendations",
    "feedback": "Finalizing response"
}

# Steps that are meaningful to show to users (skip internal/fast steps)
USER_VISIBLE_STEPS = [
    "extraction",           # Understanding your request
    "semantic_parser",      # Analyzing query semantics
    "hybrid_routing",       # Planning search strategy
    "search",               # Searching company database
    "enrichment",           # Enriching company data
    "response_generation",  # Preparing recommendations
]


class WorkflowMonitor:
    """Monitor workflow execution and node tracking with real-time broadcasting"""

    def __init__(self):
        self.execution_logs = {}
        self._subscribers: Dict[str, List[asyncio.Queue]] = {}  # thread_id -> list of queues

    def subscribe(self, thread_id: str) -> asyncio.Queue:
        """Subscribe to progress updates for a thread"""
        if thread_id not in self._subscribers:
            self._subscribers[thread_id] = []
        queue = asyncio.Queue()
        self._subscribers[thread_id].append(queue)
        logger.info(f"📡 WORKFLOW_MONITOR: New subscriber for {thread_id}")
        return queue

    def unsubscribe(self, thread_id: str, queue: asyncio.Queue):
        """Unsubscribe from progress updates"""
        if thread_id in self._subscribers:
            try:
                self._subscribers[thread_id].remove(queue)
                logger.info(f"📡 WORKFLOW_MONITOR: Unsubscribed from {thread_id}")
            except ValueError:
                pass

    async def _broadcast(self, thread_id: str, event: Dict):
        """Broadcast event to all subscribers of a thread"""
        if thread_id in self._subscribers:
            for queue in self._subscribers[thread_id]:
                try:
                    await queue.put(event)
                except (httpx.HTTPError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Broadcasting is best-effort; suppress expected runtime/shape failures.
                    logger.error(f"📡 WORKFLOW_MONITOR: Broadcast error: {e}")

    def track_node_execution(self, thread_id: str, node_name: str, status: str = "started", data: Dict = None):
        """Track node execution with detailed logging and broadcast"""
        if thread_id not in self.execution_logs:
            self.execution_logs[thread_id] = {
                "started_at": datetime.now().isoformat(),
                "nodes": []
            }

        node_info = {
            "node": node_name,
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "data": data or {}
        }

        self.execution_logs[thread_id]["nodes"].append(node_info)

        # Log to console for immediate visibility
        logger.info(f"🎯 WORKFLOW_MONITOR [{thread_id}]: {node_name} -> {status}")
        # Sprint 3c Story 3: node `data` may include profile or messages — avoid INFO leaks
        if data and logger.isEnabledFor(logging.DEBUG):
            logger.debug(
                "   📊 Data: %s...",
                json.dumps(data, indent=2, default=str)[:500],
            )

        # Broadcast to subscribers if this is a user-visible step
        if node_name in USER_VISIBLE_STEPS and status == "started":
            display_name = NODE_DISPLAY_NAMES.get(node_name, node_name)
            step_index = USER_VISIBLE_STEPS.index(node_name)
            total_steps = len(USER_VISIBLE_STEPS)

            event = {
                "type": "progress",
                "node": node_name,
                "display_name": display_name,
                "step_index": step_index,
                "total_steps": total_steps,
                "timestamp": node_info["timestamp"]
            }

            # Use asyncio.create_task if we're in an async context
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._broadcast(thread_id, event))
            except RuntimeError:
                # No running loop, skip broadcast
                pass

    async def track_node_execution_async(self, thread_id: str, node_name: str, status: str = "started", data: Dict = None):
        """Async version of track_node_execution for use in async contexts"""
        if thread_id not in self.execution_logs:
            self.execution_logs[thread_id] = {
                "started_at": datetime.now().isoformat(),
                "nodes": []
            }

        node_info = {
            "node": node_name,
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "data": data or {}
        }

        self.execution_logs[thread_id]["nodes"].append(node_info)

        # Log to console
        logger.info(f"🎯 WORKFLOW_MONITOR [{thread_id}]: {node_name} -> {status}")

        # Broadcast to subscribers if this is a user-visible step
        if node_name in USER_VISIBLE_STEPS and status == "started":
            display_name = NODE_DISPLAY_NAMES.get(node_name, node_name)
            step_index = USER_VISIBLE_STEPS.index(node_name)
            total_steps = len(USER_VISIBLE_STEPS)

            event = {
                "type": "progress",
                "node": node_name,
                "display_name": display_name,
                "step_index": step_index,
                "total_steps": total_steps,
                "timestamp": node_info["timestamp"]
            }

            await self._broadcast(thread_id, event)

    async def broadcast_complete(self, thread_id: str):
        """Broadcast completion event"""
        event = {
            "type": "complete",
            "timestamp": datetime.now().isoformat()
        }
        await self._broadcast(thread_id, event)

        # Clean up subscribers for this thread
        if thread_id in self._subscribers:
            del self._subscribers[thread_id]

    def get_execution_summary(self, thread_id: str) -> Dict:
        """Get execution summary for a thread"""
        if thread_id not in self.execution_logs:
            return {"error": "Thread not found"}

        logs = self.execution_logs[thread_id]
        nodes_executed = [node["node"] for node in logs["nodes"] if node["status"] == "started"]

        return {
            "thread_id": thread_id,
            "started_at": logs["started_at"],
            "total_nodes": len(nodes_executed),
            "nodes_executed": nodes_executed,
            "execution_path": " → ".join(nodes_executed),
            "full_logs": logs["nodes"]
        }

    def log_workflow_path(self, thread_id: str):
        """Log the complete workflow execution path"""
        summary = self.get_execution_summary(thread_id)
        if "error" in summary:
            logger.warning(f"🚨 WORKFLOW_MONITOR: No execution data for {thread_id}")
            return

        logger.info(f"🛤️ WORKFLOW_PATH [{thread_id}]: {summary['execution_path']}")
        logger.info(f"📊 WORKFLOW_STATS [{thread_id}]: {summary['total_nodes']} nodes executed")

# Global monitor instance
_workflow_monitor = None

def get_workflow_monitor() -> WorkflowMonitor:
    """Get singleton workflow monitor"""
    global _workflow_monitor
    if _workflow_monitor is None:
        _workflow_monitor = WorkflowMonitor()
    return _workflow_monitor

def track_node(thread_id: str, node_name: str, status: str = "started", data: Dict = None):
    """Convenience function to track node execution"""
    monitor = get_workflow_monitor()
    monitor.track_node_execution(thread_id, node_name, status, data)

async def track_node_async(thread_id: str, node_name: str, status: str = "started", data: Dict = None):
    """Async convenience function to track node execution"""
    monitor = get_workflow_monitor()
    await monitor.track_node_execution_async(thread_id, node_name, status, data)

def log_workflow_summary(thread_id: str):
    """Log workflow execution summary"""
    monitor = get_workflow_monitor()
    monitor.log_workflow_path(thread_id)
