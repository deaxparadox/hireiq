"""
Transcript extraction and deduplication for LiveKit voice events.

Handles two event types:
  - user_input_transcribed: user speech → text
  - conversation_item_added: agent speech → text

Deduplicates repeated entries (fixes the duplicate message bug in CV_PREFILL mode).
Integrates with SessionLogger for both conversation and system log streams.
"""

import logging
import re
from typing import Any, Optional

from agents.session_logger import SessionLogger

logger = logging.getLogger(__name__)


# Defence-in-depth: if Whisper returns mostly non-Latin characters when the
# session is in English, the audio was almost certainly noise misheard as
# foreign text (we've seen Chinese, Japanese, Korean, Arabic, Urdu, Thai,
# Devanagari, Cyrillic hallucinations from background noise). We log these
# occurrences as a "noise" event so we can see how often VAD is false-firing.
# The prompt's rule #1 also tells the agent to ignore them.
_LATIN_ISH_RE = re.compile(r"[A-Za-z0-9]")


def _looks_like_noise_transcript(text: str) -> bool:
    """True if the transcript looks like Whisper hallucinated on noise."""
    if not text:
        return True
    stripped = text.strip()
    if len(stripped) <= 1:
        return True
    latin_count = len(_LATIN_ISH_RE.findall(stripped))
    if latin_count / len(stripped) < 0.3:
        return True
    return False


def _extract_user_transcript(payload: Any) -> tuple[Optional[str], bool]:
    """Extract user transcript text and is_final flag from a LiveKit event payload."""
    transcript = getattr(payload, "transcript", None)
    is_final = getattr(payload, "is_final", None)

    if transcript is None and isinstance(payload, dict):
        transcript = payload.get("transcript")
        is_final = payload.get("is_final")

    text = str(transcript or "").strip()
    return (text, bool(is_final)) if text else (None, False)


def _extract_agent_text(payload: Any) -> Optional[str]:
    """Extract agent text from a conversation_item_added event payload."""
    item = getattr(payload, "item", None)
    if item is None and isinstance(payload, dict):
        item = payload.get("item")

    if item is None:
        return None

    role = getattr(item, "role", None)
    text_content = getattr(item, "text_content", None)
    content = getattr(item, "content", None)

    if isinstance(item, dict):
        role = item.get("role")
        text_content = item.get("text_content")
        content = item.get("content")

    # Only capture assistant messages
    role_value = str(role or "").lower()
    if role_value != "assistant":
        return None

    # Try text_content first, then content
    text = ""
    if isinstance(text_content, str):
        text = text_content.strip()
    elif isinstance(content, str):
        text = content.strip()
    elif isinstance(content, list):
        parts: list[str] = []
        for entry in content:
            if isinstance(entry, str) and entry.strip():
                parts.append(entry.strip())
            elif isinstance(entry, dict):
                for key in ("text", "transcript", "content"):
                    value = entry.get(key)
                    if isinstance(value, str) and value.strip():
                        parts.append(value.strip())
                        break
        text = " ".join(parts).strip()

    return text if text else None


class TranscriptHandler:
    """Extracts and deduplicates transcript lines from LiveKit voice events.

    Integrates with SessionLogger for dual-stream logging.
    """

    def __init__(self, slog: SessionLogger) -> None:
        self._slog = slog
        self._last_user_text: str = ""
        self._last_agent_text: str = ""
        self._all_lines: list[str] = []  # raw transcript for post-session use

    @property
    def transcript_text(self) -> str:
        """Full transcript as a single string (for background assessment, etc.)."""
        return "\n".join(self._all_lines)

    @property
    def line_count(self) -> int:
        return len(self._all_lines)

    def handle_user_input(self, event: Any) -> Optional[str]:
        """Process a user_input_transcribed event. Returns text if new, None if dup/empty."""
        text, is_final = _extract_user_transcript(event)

        if not text or not is_final:
            return None

        # Dedup: skip if identical to last user utterance
        if text == self._last_user_text:
            return None

        # Log suspected noise transcripts so we can tune VAD. The agent's
        # prompt tells it to ignore these, but it's useful to see how often
        # Whisper is returning noise in the system log.
        if _looks_like_noise_transcript(text):
            self._slog.system(
                "user_transcript_suspected_noise",
                text_preview=text[:30],
                length=len(text),
            )

        self._last_user_text = text
        self._all_lines.append(f"User: {text}")
        self._slog.conversation("User", text)

        return text

    def handle_agent_output(self, event: Any) -> Optional[str]:
        """Process a conversation_item_added event. Returns text if new agent speech."""
        text = _extract_agent_text(event)

        if not text:
            return None

        # Dedup: skip if identical to last agent utterance
        if text == self._last_agent_text:
            return None

        self._last_agent_text = text
        self._all_lines.append(f"Akira: {text}")
        self._slog.conversation("Akira", text)

        return text
