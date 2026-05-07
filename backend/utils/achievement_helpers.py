"""Shared helpers for structured achievement objects.

Handles both legacy string format and new dict format transparently.
"""
from __future__ import annotations

from typing import Any


def get_achievement_text(achievement: Any) -> str:
    """Return the best display text for an achievement (dict or legacy string).

    Prefers enriched_text (voicebot-enhanced) over original CV text.
    """
    if isinstance(achievement, dict):
        return (achievement.get("enriched_text") or achievement.get("text") or "").strip()
    return str(achievement).strip()
