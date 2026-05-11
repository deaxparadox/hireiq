# backend/core/metrics.py
"""
Comprehensive metrics and observability system with LangSmith integration
"""

import time
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta, timezone
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
import threading
import os

logger = logging.getLogger(__name__)

class MetricType(Enum):
    COUNTER = "counter"
    HISTOGRAM = "histogram"
    GAUGE = "gauge"
    TIMER = "timer"

@dataclass
class NodeMetrics:
    """Metrics for a single node"""
    node_name: str
    total_executions: int = 0
    successful_executions: int = 0
    failed_executions: int = 0
    total_execution_time: float = 0.0
    avg_execution_time: float = 0.0
    min_execution_time: float = float('inf')
    max_execution_time: float = 0.0
    recent_execution_times: deque = field(default_factory=lambda: deque(maxlen=100))
    error_rate: float = 0.0
    last_execution: Optional[datetime] = None
    custom_metrics: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ConversationMetrics:
    """Metrics for conversation flow"""
    thread_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    total_turns: int = 0
    successful_turns: int = 0
    failed_turns: int = 0
    nodes_executed: List[str] = field(default_factory=list)
    extraction_success_rate: float = 0.0
    search_success_rate: float = 0.0
    user_satisfaction: Optional[float] = None
    conversation_phase: str = "unknown"

@dataclass
class LangSmithTrace:
    """LangSmith-compatible trace data"""
    run_id: str
    name: str
    run_type: str
    start_time: str
    end_time: str
    inputs: Dict[str, Any]
    outputs: Dict[str, Any]
    error: Optional[Dict[str, Any]] = None
    extra: Dict[str, Any] = field(default_factory=dict)
    parent_run_id: Optional[str] = None
    child_runs: List[str] = field(default_factory=list)

class MetricsCollector:
    """Central metrics collection system"""
    
    # CA.8: Cap sizes so long-running processes don't accumulate metrics
    # forever. `cleanup_old_metrics()` is also invoked opportunistically
    # from `track_conversation_start()` once we exceed the soft cap,
    # because nothing was calling it before.
    _MAX_CONVERSATION_METRICS = 5000
    _MAX_LANGSMITH_TRACES = 2000

    def __init__(self):
        self.node_metrics = {}
        self.conversation_metrics = {}
        self.system_metrics = defaultdict(float)
        self.langsmith_traces = []
        self.lock = threading.Lock()

        # Configuration
        self.langsmith_enabled = os.getenv("LANGSMITH_API_KEY") is not None
        self.metrics_retention_days = 7
        
    def start_node_execution(self, node_name: str, thread_id: str, inputs: Dict[str, Any]) -> str:
        """Start tracking node execution"""
        run_id = f"{thread_id}_{node_name}_{int(time.time()*1000)}"
        
        with self.lock:
            # Initialize node metrics if not exists
            if node_name not in self.node_metrics:
                self.node_metrics[node_name] = NodeMetrics(node_name=node_name)
            
            # Create LangSmith trace
            if self.langsmith_enabled:
                trace = LangSmithTrace(
                    run_id=run_id,
                    name=node_name,
                    run_type="chain",
                    start_time=datetime.now(timezone.utc).isoformat(),
                    end_time="",
                    inputs=inputs,
                    outputs={},
                    extra={
                        "thread_id": thread_id,
                        "node_type": "workflow_node"
                    }
                )
                self.langsmith_traces.append(trace)
        
        logger.info(f"[METRICS] Started execution: {node_name} | Run ID: {run_id} | Thread: {thread_id}")
        return run_id
    
    def end_node_execution(self, 
                          run_id: str, 
                          node_name: str, 
                          success: bool, 
                          execution_time: float,
                          outputs: Dict[str, Any],
                          error: Optional[Exception] = None):
        """End tracking node execution"""
        
        with self.lock:
            metrics = self.node_metrics[node_name]
            
            # Update execution counts
            metrics.total_executions += 1
            if success:
                metrics.successful_executions += 1
            else:
                metrics.failed_executions += 1
            
            # Update timing metrics
            metrics.total_execution_time += execution_time
            metrics.avg_execution_time = metrics.total_execution_time / metrics.total_executions
            metrics.min_execution_time = min(metrics.min_execution_time, execution_time)
            metrics.max_execution_time = max(metrics.max_execution_time, execution_time)
            metrics.recent_execution_times.append(execution_time)
            
            # Update error rate
            metrics.error_rate = metrics.failed_executions / metrics.total_executions
            metrics.last_execution = datetime.now(timezone.utc)
            
            # Update LangSmith trace
            if self.langsmith_enabled:
                for trace in self.langsmith_traces:
                    if trace.run_id == run_id:
                        trace.end_time = datetime.now(timezone.utc).isoformat()
                        trace.outputs = outputs
                        if error:
                            trace.error = {
                                "type": type(error).__name__,
                                "message": str(error)
                            }
                        break
        
        status = "SUCCESS" if success else "FAILED"
        logger.info(f"[METRICS] Completed execution: {node_name} | {status} | Time: {execution_time:.3f}s | Run ID: {run_id}")
    
    def track_conversation_start(self, thread_id: str):
        """Track conversation start"""
        with self.lock:
            self.conversation_metrics[thread_id] = ConversationMetrics(
                thread_id=thread_id,
                start_time=datetime.now(timezone.utc)
            )
            # CA.8: Opportunistic cleanup so we don't grow beyond the cap
            # even if nothing else ever calls cleanup_old_metrics().
            if len(self.conversation_metrics) > self._MAX_CONVERSATION_METRICS:
                self._cleanup_old_metrics_locked()

        logger.info(f"[METRICS] Conversation started: {thread_id}")
    
    def track_conversation_turn(self, 
                              thread_id: str, 
                              success: bool, 
                              phase: str,
                              nodes_executed: List[str]):
        """Track conversation turn"""
        with self.lock:
            if thread_id not in self.conversation_metrics:
                self.track_conversation_start(thread_id)
            
            metrics = self.conversation_metrics[thread_id]
            metrics.total_turns += 1
            if success:
                metrics.successful_turns += 1
            else:
                metrics.failed_turns += 1
            
            metrics.conversation_phase = phase
            metrics.nodes_executed.extend(nodes_executed)
        
        logger.info(f"[METRICS] Turn completed: {thread_id} | Phase: {phase} | Success: {success}")
    
    def track_extraction_success(self, thread_id: str, success: bool, confidence: float):
        """Track extraction metrics"""
        with self.lock:
            if thread_id in self.conversation_metrics:
                # Update extraction success rate (simple moving average)
                current_rate = self.conversation_metrics[thread_id].extraction_success_rate
                new_rate = (current_rate + (1.0 if success else 0.0)) / 2
                self.conversation_metrics[thread_id].extraction_success_rate = new_rate
        
        logger.info(f"[METRICS] Extraction: {thread_id} | Success: {success} | Confidence: {confidence:.3f}")
    
    def track_search_success(self, thread_id: str, success: bool, results_count: int):
        """Track search metrics"""
        with self.lock:
            if thread_id in self.conversation_metrics:
                current_rate = self.conversation_metrics[thread_id].search_success_rate
                new_rate = (current_rate + (1.0 if success else 0.0)) / 2
                self.conversation_metrics[thread_id].search_success_rate = new_rate
        
        logger.info(f"[METRICS] Search: {thread_id} | Success: {success} | Results: {results_count}")
    
    def track_user_feedback(self, thread_id: str, satisfaction: float):
        """Track user feedback"""
        with self.lock:
            if thread_id in self.conversation_metrics:
                self.conversation_metrics[thread_id].user_satisfaction = satisfaction
        
        logger.info(f"[METRICS] User feedback: {thread_id} | Satisfaction: {satisfaction}")
    
    def track_system_metric(self, metric_name: str, value: float):
        """Track system-level metrics"""
        with self.lock:
            self.system_metrics[metric_name] = value

        logger.debug(f"[METRICS] System metric: {metric_name} = {value}")

    def track_concept_accuracy(
        self,
        thread_id: str,
        raw_term: str,
        canonical_term: str,
        total_companies: int,
        filtered_companies: int,
        match_rate: float,
        filtered_out_names: List[str] = None
    ):
        """
        Track concept accuracy metrics for intent-aware search.

        This tracks the "concept drift" problem where ontology over-generalization
        causes searches to return irrelevant results (e.g., Dell for "semiconductor").

        Args:
            thread_id: Conversation thread ID
            raw_term: User's raw search term (e.g., "semiconductor")
            canonical_term: Ontology canonical form (e.g., "Computer & Electronic Product Manufacturing")
            total_companies: Total companies before intent filtering
            filtered_companies: Companies that passed intent filter
            match_rate: Percentage of companies that were "producers" (0.0 to 1.0)
            filtered_out_names: Names of companies that were filtered out
        """
        removed_count = total_companies - filtered_companies
        filtered_out_names = filtered_out_names or []

        # Track as system metric
        with self.lock:
            # Track running average of concept match rates by term
            metric_key = f"concept_match_rate_{raw_term.lower().replace(' ', '_')}"
            current_avg = self.system_metrics.get(metric_key, match_rate)
            new_avg = (current_avg + match_rate) / 2
            self.system_metrics[metric_key] = new_avg

            # Track total concept drift incidents
            if match_rate < 0.5:
                drift_key = "concept_drift_incidents"
                self.system_metrics[drift_key] = self.system_metrics.get(drift_key, 0) + 1

        # Log with appropriate level based on severity
        if match_rate < 0.3:
            logger.error(
                f"[METRICS] 🚨 SEVERE CONCEPT DRIFT: {thread_id} | "
                f"term='{raw_term}' | canonical='{canonical_term}' | "
                f"match_rate={match_rate:.1%} | removed={removed_count}/{total_companies} | "
                f"filtered_out={filtered_out_names[:5]}"
            )
        elif match_rate < 0.5:
            logger.warning(
                f"[METRICS] ⚠️ CONCEPT DRIFT DETECTED: {thread_id} | "
                f"term='{raw_term}' | canonical='{canonical_term}' | "
                f"match_rate={match_rate:.1%} | removed={removed_count}/{total_companies}"
            )
        else:
            logger.info(
                f"[METRICS] ✅ Concept accuracy: {thread_id} | "
                f"term='{raw_term}' | match_rate={match_rate:.1%} | "
                f"kept={filtered_companies}/{total_companies}"
            )
    
    def get_node_metrics(self, node_name: str) -> Optional[NodeMetrics]:
        """Get metrics for a specific node"""
        return self.node_metrics.get(node_name)
    
    def get_conversation_metrics(self, thread_id: str) -> Optional[ConversationMetrics]:
        """Get metrics for a specific conversation"""
        return self.conversation_metrics.get(thread_id)
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get overall system health metrics"""
        with self.lock:
            total_executions = sum(m.total_executions for m in self.node_metrics.values())
            total_errors = sum(m.failed_executions for m in self.node_metrics.values())
            avg_error_rate = (total_errors / total_executions) if total_executions > 0 else 0.0
            
            # Calculate average response times
            avg_response_times = {}
            for node_name, metrics in self.node_metrics.items():
                if metrics.recent_execution_times:
                    avg_response_times[node_name] = sum(metrics.recent_execution_times) / len(metrics.recent_execution_times)
            
            return {
                "total_executions": total_executions,
                "total_errors": total_errors,
                "overall_error_rate": avg_error_rate,
                "active_conversations": len(self.conversation_metrics),
                "node_performance": {
                    name: {
                        "executions": metrics.total_executions,
                        "error_rate": metrics.error_rate,
                        "avg_time": metrics.avg_execution_time,
                        "last_execution": metrics.last_execution.isoformat() if metrics.last_execution else None
                    }
                    for name, metrics in self.node_metrics.items()
                },
                "avg_response_times": avg_response_times,
                "system_metrics": dict(self.system_metrics)
            }
    
    def get_langsmith_traces(self) -> List[Dict[str, Any]]:
        """Get traces formatted for LangSmith"""
        with self.lock:
            traces = [
                {
                    "run_id": trace.run_id,
                    "name": trace.name,
                    "run_type": trace.run_type,
                    "start_time": trace.start_time,
                    "end_time": trace.end_time,
                    "inputs": trace.inputs,
                    "outputs": trace.outputs,
                    "error": trace.error,
                    "extra": trace.extra,
                    "parent_run_id": trace.parent_run_id,
                    "child_runs": trace.child_runs
                }
                for trace in self.langsmith_traces
            ]
            
            # Clear traces after retrieval to prevent memory buildup
            self.langsmith_traces.clear()
            
            return traces
    
    def export_metrics(self) -> Dict[str, Any]:
        """Export all metrics for external systems"""
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "node_metrics": {
                name: {
                    "total_executions": metrics.total_executions,
                    "successful_executions": metrics.successful_executions,
                    "failed_executions": metrics.failed_executions,
                    "avg_execution_time": metrics.avg_execution_time,
                    "error_rate": metrics.error_rate,
                    "last_execution": metrics.last_execution.isoformat() if metrics.last_execution else None
                }
                for name, metrics in self.node_metrics.items()
            },
            "conversation_metrics": {
                thread_id: {
                    "start_time": metrics.start_time.isoformat(),
                    "total_turns": metrics.total_turns,
                    "successful_turns": metrics.successful_turns,
                    "extraction_success_rate": metrics.extraction_success_rate,
                    "search_success_rate": metrics.search_success_rate,
                    "user_satisfaction": metrics.user_satisfaction,
                    "conversation_phase": metrics.conversation_phase
                }
                for thread_id, metrics in self.conversation_metrics.items()
            },
            "system_metrics": dict(self.system_metrics)
        }
    
    def cleanup_old_metrics(self):
        """Clean up old metrics to prevent memory buildup"""
        with self.lock:
            self._cleanup_old_metrics_locked()

    def _cleanup_old_metrics_locked(self):
        """Internal cleanup that assumes self.lock is already held."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.metrics_retention_days)

        # Clean up old conversations past retention window.
        old_conversations = [
            thread_id for thread_id, metrics in self.conversation_metrics.items()
            if metrics.start_time < cutoff
        ]
        for thread_id in old_conversations:
            del self.conversation_metrics[thread_id]

        # CA.8: If we're still over the cap after retention-based cleanup
        # (e.g. huge burst of activity in the last 7 days), evict oldest
        # entries by start_time until we're under the cap.
        if len(self.conversation_metrics) > self._MAX_CONVERSATION_METRICS:
            sorted_items = sorted(
                self.conversation_metrics.items(),
                key=lambda kv: kv[1].start_time,
            )
            overflow = len(self.conversation_metrics) - self._MAX_CONVERSATION_METRICS
            for thread_id, _ in sorted_items[:overflow]:
                del self.conversation_metrics[thread_id]

        # Also bound the langsmith_traces list.
        if len(self.langsmith_traces) > self._MAX_LANGSMITH_TRACES:
            drop = len(self.langsmith_traces) - self._MAX_LANGSMITH_TRACES
            self.langsmith_traces = self.langsmith_traces[drop:]

        logger.info(
            f"[METRICS] Cleanup: removed {len(old_conversations)} retention-expired; "
            f"active={len(self.conversation_metrics)} conversations, "
            f"{len(self.langsmith_traces)} traces"
        )

# Global metrics collector
metrics_collector = MetricsCollector()

class NodeExecutionTimer:
    """Context manager for timing node execution"""
    
    def __init__(self, node_name: str, thread_id: str, inputs: Dict[str, Any]):
        self.node_name = node_name
        self.thread_id = thread_id
        self.inputs = inputs
        self.start_time = None
        self.run_id = None
    
    def __enter__(self):
        self.start_time = time.time()
        self.run_id = metrics_collector.start_node_execution(
            self.node_name, 
            self.thread_id, 
            self.inputs
        )
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        execution_time = time.time() - self.start_time
        success = exc_type is None
        
        outputs = {}
        error = exc_val if exc_type else None
        
        metrics_collector.end_node_execution(
            self.run_id,
            self.node_name,
            success,
            execution_time,
            outputs,
            error
        )

def track_node_execution(node_name: str):
    """Decorator for tracking node execution"""
    def decorator(func):
        async def wrapper(state, *args, **kwargs):
            thread_id = state.get("thread_id", "unknown")
            inputs = {"state_keys": list(state.keys())}
            
            with NodeExecutionTimer(node_name, thread_id, inputs):
                return await func(state, *args, **kwargs)
        
        return wrapper
    return decorator
