"""
Workflow monitoring system to track all node executions with real-time broadcasting
"""
import logging
import asyncio
from typing import Dict, List
from datetime import datetime, timezone
import json
import httpx

from utils.background_tasks import safe_create_task

logger = logging.getLogger(__name__)

# TD1-3: Prevent SSE memory leak by bounding per-subscriber queues.
SUBSCRIBER_QUEUE_MAXSIZE = 100

# TD1-3: Prevent unbounded growth of execution_logs/subscribers for abandoned threads.
EXECUTION_LOG_TTL_SECONDS = 300  # 5 minutes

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
        # TD1-3: Bound queue to avoid unbounded memory growth per subscriber.
        queue = asyncio.Queue(maxsize=SUBSCRIBER_QUEUE_MAXSIZE)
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
            # TD1-3: Clean up empty subscriber lists to avoid dict growth.
            if not self._subscribers.get(thread_id):
                self._subscribers.pop(thread_id, None)

    async def cleanup_stale_logs(self, max_age_seconds: int = EXECUTION_LOG_TTL_SECONDS):
        """Remove execution logs/subscribers older than max_age_seconds."""
        # TD1-3: Prevent execution_logs dict from growing forever.
        now = datetime.now(timezone.utc)
        stale_thread_ids: List[str] = []
        for tid, log in list(self.execution_logs.items()):
            started_at = log.get("started_at")
            if not started_at:
                continue
            try:
                started_dt = datetime.fromisoformat(str(started_at))
            except (ValueError, TypeError):
                continue
            age_s = (now - started_dt).total_seconds()
            if age_s > max_age_seconds:
                stale_thread_ids.append(tid)

        for tid in stale_thread_ids:
            self.execution_logs.pop(tid, None)
            self._subscribers.pop(tid, None)

    async def _broadcast(self, thread_id: str, event: Dict):
        """Broadcast event to all subscribers of a thread"""
        if thread_id in self._subscribers:
            dead_queues: List[asyncio.Queue] = []
            for queue in list(self._subscribers.get(thread_id, [])):
                try:
                    # TD1-3: Non-blocking broadcast; if queue is full, drop subscriber.
                    queue.put_nowait(event)
                except asyncio.QueueFull:
                    dead_queues.append(queue)
                    logger.warning("📡 WORKFLOW_MONITOR: Queue full for %s, dropping subscriber", thread_id)
                except (httpx.HTTPError, RuntimeError, ValueError, TypeError, KeyError) as e:
                    # TD1-2: Broadcasting is best-effort; suppress expected runtime/shape failures.
                    logger.error(f"📡 WORKFLOW_MONITOR: Broadcast error: {e}")
            if dead_queues:
                for q in dead_queues:
                    self.unsubscribe(thread_id, q)

    def track_node_execution(self, thread_id: str, node_name: str, status: str = "started", data: Dict = None):
        """Track node execution with detailed logging and broadcast"""
        if thread_id not in self.execution_logs:
            self.execution_logs[thread_id] = {
                "started_at": datetime.now(timezone.utc).isoformat(),
                "nodes": []
            }

        node_info = {
            "node": node_name,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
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

            # Schedule broadcast + opportunistic cleanup via safe_create_task
            # so any failure in _broadcast / cleanup_stale_logs is logged
            # instead of being silently swallowed by Python's GC of the
            # task object (audit CR-1).
            try:
                asyncio.get_running_loop()
                safe_create_task(
                    self._broadcast(thread_id, event),
                    name=f"workflow_monitor_broadcast:{thread_id[:8]}",
                )
                # TD1-3: Opportunistic cleanup in hot path (best-effort).
                safe_create_task(
                    self.cleanup_stale_logs(),
                    name="workflow_monitor_cleanup_stale_logs",
                )
            except RuntimeError:
                # No running loop, skip broadcast
                pass

    async def track_node_execution_async(self, thread_id: str, node_name: str, status: str = "started", data: Dict = None):
        """Async version of track_node_execution for use in async contexts"""
        if thread_id not in self.execution_logs:
            self.execution_logs[thread_id] = {
                "started_at": datetime.now(timezone.utc).isoformat(),
                "nodes": []
            }

        node_info = {
            "node": node_name,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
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
            # TD1-3: Opportunistic cleanup in async path (best-effort).
            await self.cleanup_stale_logs()

    async def broadcast_complete(self, thread_id: str):
        """Broadcast completion event"""
        event = {
            "type": "complete",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        await self._broadcast(thread_id, event)

        # Clean up subscribers for this thread
        if thread_id in self._subscribers:
            del self._subscribers[thread_id]
        # TD1-3: Clean up log after completion to avoid unbounded growth.
        self.execution_logs.pop(thread_id, None)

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
