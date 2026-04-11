"""
Dual-stream session logging for the Akira voice agent.

Two log streams per session, both tagged with session_id:
  1. System log  (.jsonl) -- structured events for debugging and metrics
  2. Conversation log (.log) -- human-readable transcript with timestamps

Usage:
    slog = SessionLogger(session_id="voice-123", user_id="abc", log_dir=LOG_DIR)
    slog.system("session_start", mode="NEW", user_id="abc")
    slog.conversation("Akira", "Welcome to Trajectry!")
    slog.conversation("User", "Hi, I'm looking for a role in fintech.")
    slog.system("tool_called", tool="save_profile_fields", fields=["target_industry"])
    slog.flush()
"""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

DEFAULT_LOG_DIR = Path(__file__).resolve().parent.parent / "logs" / "voice_sessions"


def _truncate_user_id(user_id: Optional[str]) -> str:
    if user_id is None:
        return "None"
    s = (user_id or "").strip()
    if not s:
        return "***"
    return s[:8] + "..." if len(s) > 8 else "***"


def _safe_session_prefix(session_id: str) -> str:
    return "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in session_id)[:60]


class SessionLogger:
    """Dual-stream logger for voice sessions. All entries tagged with session_id."""

    def __init__(
        self,
        session_id: str,
        user_id: Optional[str] = None,
        log_dir: Optional[Path] = None,
        session_mode: str = "NEW",
    ) -> None:
        self.session_id = session_id
        self.user_id = user_id
        self.session_mode = session_mode
        self.log_dir = log_dir or DEFAULT_LOG_DIR
        self._system_events: list[dict[str, Any]] = []
        self._conversation_lines: list[str] = []
        self._start_time = time.monotonic()
        self._start_utc = datetime.now(timezone.utc)
        self._fields_collected: int = 0
        self._success: bool = False

    # ------------------------------------------------------------------
    # Stream 1: Structured system events
    # ------------------------------------------------------------------

    def system(self, event: str, **data: Any) -> None:
        """Append a structured JSON event to the system log buffer.

        Also emits a summary line to Python logging (stdout / Railway).
        """
        entry: dict[str, Any] = {
            "sid": self.session_id,
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "event": event,
        }
        if data:
            entry.update(data)
        self._system_events.append(entry)

        # Summary line for stdout (Railway / container logs)
        short_sid = self.session_id[:20]
        flat = " ".join(f"{k}={v}" for k, v in data.items()) if data else ""
        logger.info("VOICE [%s] %s %s", short_sid, event, flat)

    # ------------------------------------------------------------------
    # Stream 2: Human-readable conversation transcript
    # ------------------------------------------------------------------

    def conversation(self, speaker: str, text: str) -> None:
        """Append a timestamped conversation line to the transcript buffer."""
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self._conversation_lines.append(f"[{ts}] {speaker}: {text}")

    def conversation_event(self, text: str) -> None:
        """Append a non-speaker event line (e.g. [SAVED: ...], [unclear audio])."""
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        self._conversation_lines.append(f"[{ts}] {text}")

    # ------------------------------------------------------------------
    # Metadata setters (called as session progresses)
    # ------------------------------------------------------------------

    def set_fields_collected(self, count: int) -> None:
        self._fields_collected = count

    def set_success(self, success: bool) -> None:
        self._success = success

    def set_user_id(self, user_id: str) -> None:
        self.user_id = user_id

    def set_session_mode(self, mode: str) -> None:
        self.session_mode = mode

    # ------------------------------------------------------------------
    # Flush: write both log files to disk
    # ------------------------------------------------------------------

    def flush(self) -> tuple[Optional[Path], Optional[Path]]:
        """Write both log files to disk. Returns (system_path, conversation_path).

        Safe to call multiple times -- appends if files exist.
        Returns (None, None) if writing fails.
        """
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            logger.warning("SessionLogger: cannot create log dir %s: %s", self.log_dir, e)
            return None, None

        timestamp = self._start_utc.strftime("%Y%m%d-%H%M%S")
        safe_sid = _safe_session_prefix(self.session_id)
        duration_sec = round(time.monotonic() - self._start_time, 1)

        # --- System JSONL ---
        system_path = self.log_dir / f"{timestamp}-{safe_sid}-system.jsonl"
        try:
            # Add session_end event if not already present
            events = list(self._system_events)
            if not events or events[-1].get("event") != "session_end":
                events.append({
                    "sid": self.session_id,
                    "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "event": "session_end",
                    "duration_sec": duration_sec,
                    "fields_collected": self._fields_collected,
                    "success": self._success,
                })

            lines = [json.dumps(e, ensure_ascii=False) for e in events]
            system_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as e:
            logger.warning("SessionLogger: failed to write system log: %s", e)
            system_path = None

        # --- Conversation log ---
        convo_path = self.log_dir / f"{timestamp}-{safe_sid}-conversation.log"
        try:
            header = [
                f"SESSION: {self.session_id}",
                f"USER: {_truncate_user_id(self.user_id)}",
                f"MODE: {self.session_mode}",
                f"STARTED: {self._start_utc.isoformat(timespec='seconds')}",
                "",
            ]
            footer = [
                "",
                f"RESULT: {self._fields_collected} fields collected, "
                f"{'profile saved' if self._success else 'profile NOT saved'}",
                f"DURATION: {duration_sec} seconds",
            ]
            all_lines = header + self._conversation_lines + footer
            convo_path.write_text("\n".join(all_lines) + "\n", encoding="utf-8")
        except OSError as e:
            logger.warning("SessionLogger: failed to write conversation log: %s", e)
            convo_path = None

        logger.info(
            "VOICE [%s] logs flushed duration=%.1fs fields=%d success=%s",
            self.session_id[:20],
            duration_sec,
            self._fields_collected,
            self._success,
        )
        return system_path, convo_path
