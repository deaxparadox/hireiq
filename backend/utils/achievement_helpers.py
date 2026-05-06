"""Shared helpers for structured achievement objects.

Handles both legacy string format and new dict format transparently.
"""
from __future__ import annotations

from typing import Any, Dict, List


def get_achievement_text(achievement: Any) -> str:
    """Return the best display text for an achievement (dict or legacy string).

    Prefers enriched_text (voicebot-enhanced) over original CV text.
    """
    if isinstance(achievement, dict):
        return (achievement.get("enriched_text") or achievement.get("text") or "").strip()
    return str(achievement).strip()


def get_relevant_achievements(
    achievements: List[Any],
    job_skills: List[str],
    limit: int = 4,
) -> List[Dict[str, Any]]:
    """Return up to `limit` achievements most relevant to `job_skills`.

    Scoring:
    - +3 per overlapping relevance_tag with job_skills
    - +2 if has_metric is True
    - +1 if enriched_text is set
    Falls back gracefully for legacy string entries.
    """
    if not achievements:
        return []

    job_skill_set = {s.lower() for s in job_skills if s}

    scored: list[tuple[int, Dict[str, Any]]] = []
    for a in achievements:
        if not a:
            continue
        if isinstance(a, str):
            item: Dict[str, Any] = {
                "text": a,
                "has_metric": False,
                "relevance_tags": [],
                "enriched_text": None,
            }
        elif isinstance(a, dict):
            item = a
        else:
            continue

        tags = item.get("relevance_tags") or []
        tag_overlap = len({t.lower() for t in tags if t} & job_skill_set)
        score = (
            tag_overlap * 3
            + int(bool(item.get("has_metric"))) * 2
            + int(bool(item.get("enriched_text")))
        )
        scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:limit]]
