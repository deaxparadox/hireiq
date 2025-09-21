"""
Workflow monitoring system to track all node executions
"""
import logging
from typing import Dict, List, Any
from datetime import datetime
import json

logger = logging.getLogger(__name__)

class WorkflowMonitor:
    """Monitor workflow execution and node tracking"""
    
    def __init__(self):
        self.execution_logs = {}
    
    def track_node_execution(self, thread_id: str, node_name: str, status: str = "started", data: Dict = None):
        """Track node execution with detailed logging"""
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
        if data:
            logger.info(f"   📊 Data: {json.dumps(data, indent=2)[:200]}...")
    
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

def log_workflow_summary(thread_id: str):
    """Log workflow execution summary"""
    monitor = get_workflow_monitor()
    monitor.log_workflow_path(thread_id)