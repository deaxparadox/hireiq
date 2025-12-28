"""
Flight Recorder: Optional JSONL trace logging for multi-turn conversation debugging.

DISABLED BY DEFAULT - No runtime overhead or file I/O in production.

To enable deep tracing (dev/debugging only):
    export TRACE_LEVEL=deep

Usage (when enabled):
    from utils.flight_recorder import get_flight_recorder

    recorder = get_flight_recorder()
    recorder.log_node_entry("normalization", thread_id, trace_id, {...})
    recorder.log_node_exit("normalization", thread_id, trace_id, {...})
"""

import os
import uuid
from typing import Any, Dict, Optional

# Trace level: "off" (default, no-op) or "deep" (full JSONL logging)
TRACE_LEVEL = os.environ.get("TRACE_LEVEL", "off").lower()


class NoOpFlightRecorder:
    """No-op implementation - zero overhead in production."""

    def generate_trace_id(self, thread_id: str) -> str:
        """Generate trace ID (still useful for request correlation)."""
        return f"{thread_id}_{uuid.uuid4().hex[:8]}"

    def log_event(
        self,
        event_type: str,
        node: str,
        thread_id: str,
        trace_id: str,
        data: Dict[str, Any],
        turn: Optional[int] = None
    ):
        """No-op: skip logging in production."""
        pass

    def log_node_entry(
        self,
        node: str,
        thread_id: str,
        trace_id: str,
        data: Dict[str, Any],
        turn: Optional[int] = None
    ):
        """No-op: skip logging in production."""
        pass

    def log_node_exit(
        self,
        node: str,
        thread_id: str,
        trace_id: str,
        data: Dict[str, Any],
        turn: Optional[int] = None
    ):
        """No-op: skip logging in production."""
        pass

    def get_traces_for_thread(self, thread_id: str) -> list:
        """No-op: return empty list."""
        return []

    def get_traces_for_date(self, date_str: str) -> list:
        """No-op: return empty list."""
        return []

    def close(self):
        """No-op: nothing to close."""
        pass


class DeepFlightRecorder:
    """Full JSONL trace logging - only enabled with TRACE_LEVEL=deep."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        import json
        import logging
        import threading
        from datetime import datetime
        from pathlib import Path

        self._json = json
        self._datetime = datetime
        self._logger = logging.getLogger(__name__)

        # Output directory for trace files
        cwd = Path.cwd()
        if cwd.name == "backend":
            self.trace_dir = cwd / "reports" / "traces"
        else:
            self.trace_dir = cwd / "backend" / "reports" / "traces"

        self.trace_dir.mkdir(parents=True, exist_ok=True)
        self._logger.info(f"[FlightRecorder] DEEP TRACING ENABLED - traces: {self.trace_dir}")

        self._current_date = None
        self._file_handle = None
        self._file_lock = threading.Lock()

    def _get_trace_file(self):
        from pathlib import Path
        today = self._datetime.now().strftime("%Y-%m-%d")
        return self.trace_dir / f"traces_{today}.jsonl"

    def _ensure_file_open(self):
        today = self._datetime.now().strftime("%Y-%m-%d")
        if self._current_date != today or self._file_handle is None:
            if self._file_handle:
                self._file_handle.close()
            self._current_date = today
            self._file_handle = open(self._get_trace_file(), "a")

    def generate_trace_id(self, thread_id: str) -> str:
        return f"{thread_id}_{uuid.uuid4().hex[:8]}"

    def log_event(
        self,
        event_type: str,
        node: str,
        thread_id: str,
        trace_id: str,
        data: Dict[str, Any],
        turn: Optional[int] = None
    ):
        event = {
            "timestamp": self._datetime.now().isoformat(),
            "trace_id": trace_id,
            "thread_id": thread_id,
            "turn": turn,
            "node": node,
            "event": event_type,
            "data": self._sanitize_data(data)
        }

        try:
            with self._file_lock:
                self._ensure_file_open()
                self._file_handle.write(self._json.dumps(event) + "\n")
                self._file_handle.flush()
        except Exception as e:
            self._logger.error(f"[FlightRecorder] Failed to write trace: {e}")

    def log_node_entry(
        self,
        node: str,
        thread_id: str,
        trace_id: str,
        data: Dict[str, Any],
        turn: Optional[int] = None
    ):
        self.log_event("entry", node, thread_id, trace_id, data, turn)

    def log_node_exit(
        self,
        node: str,
        thread_id: str,
        trace_id: str,
        data: Dict[str, Any],
        turn: Optional[int] = None
    ):
        self.log_event("exit", node, thread_id, trace_id, data, turn)

    def _sanitize_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        def sanitize(obj, depth=0):
            if depth > 10:
                return str(obj)[:200]
            if obj is None:
                return None
            if isinstance(obj, (str, int, float, bool)):
                if isinstance(obj, str) and len(obj) > 500:
                    return obj[:500] + "..."
                return obj
            if isinstance(obj, (list, tuple)):
                return [sanitize(x, depth + 1) for x in list(obj)[:20]]
            if isinstance(obj, dict):
                return {str(k): sanitize(v, depth + 1) for k, v in list(obj.items())[:50]}
            if hasattr(obj, "__dict__"):
                return sanitize(obj.__dict__, depth + 1)
            return str(obj)[:200]
        return sanitize(data)

    def get_traces_for_thread(self, thread_id: str) -> list:
        traces = []
        try:
            for trace_file in self.trace_dir.glob("traces_*.jsonl"):
                with open(trace_file) as f:
                    for line in f:
                        try:
                            event = self._json.loads(line)
                            if event.get("thread_id") == thread_id:
                                traces.append(event)
                        except self._json.JSONDecodeError:
                            continue
        except Exception as e:
            self._logger.error(f"[FlightRecorder] Failed to read traces: {e}")
        return sorted(traces, key=lambda x: x.get("timestamp", ""))

    def get_traces_for_date(self, date_str: str) -> list:
        traces = []
        trace_file = self.trace_dir / f"traces_{date_str}.jsonl"
        if trace_file.exists():
            try:
                with open(trace_file) as f:
                    for line in f:
                        try:
                            traces.append(self._json.loads(line))
                        except self._json.JSONDecodeError:
                            continue
            except Exception as e:
                self._logger.error(f"[FlightRecorder] Failed to read traces: {e}")
        return traces

    def close(self):
        with self._file_lock:
            if self._file_handle:
                self._file_handle.close()
                self._file_handle = None
                self._current_date = None


# Global singleton - type depends on TRACE_LEVEL
_recorder = None


def get_flight_recorder():
    """Get the global FlightRecorder instance (no-op by default)."""
    global _recorder
    if _recorder is None:
        if TRACE_LEVEL == "deep":
            _recorder = DeepFlightRecorder()
        else:
            _recorder = NoOpFlightRecorder()
    return _recorder
