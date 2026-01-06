# backend/graph/nodes/search/metrics.py
"""
Search Metrics and Fallback Tracking

Phase 3: Track key-based vs label-based search usage to monitor
migration progress and identify gaps in ontology coverage.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional
from collections import defaultdict

logger = logging.getLogger(__name__)


@dataclass
class SearchMetrics:
    """Track search strategy usage and fallback rates."""

    # Counters
    key_based_success: int = 0
    key_based_no_results: int = 0
    label_fallback_used: int = 0
    total_searches: int = 0

    # Detailed tracking
    missing_keys: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    fallback_reasons: Dict[str, int] = field(default_factory=lambda: defaultdict(int))

    # Timestamps
    started_at: datetime = field(default_factory=datetime.now)

    def record_key_success(self, strategy: str, keys_used: List[str]):
        """Record successful key-based search."""
        self.key_based_success += 1
        self.total_searches += 1
        logger.info(f"🔑 METRICS: Key-based success ({strategy}) - keys: {keys_used}")

    def record_key_no_results(self, strategy: str, keys_used: List[str]):
        """Record key-based search that returned no results."""
        self.key_based_no_results += 1
        for key in keys_used:
            self.fallback_reasons[f"no_results:{key}"] += 1
        logger.warning(f"🔑 METRICS: Key-based no results ({strategy}) - keys: {keys_used}")

    def record_label_fallback(self, strategy: str, reason: str, field: str, label: str):
        """Record fallback to label-based search."""
        self.label_fallback_used += 1
        self.total_searches += 1
        self.missing_keys[f"{field}:{label}"] += 1
        self.fallback_reasons[reason] += 1
        logger.warning(f"📝 SEARCH_FALLBACK: {strategy} | {reason} | {field}={label}")

    def record_no_key_available(self, strategy: str, field: str):
        """Record when no key was available for search."""
        self.missing_keys[f"{field}:no_key"] += 1
        logger.debug(f"🔑 METRICS: No {field} key available for {strategy}")

    def get_fallback_rate(self) -> float:
        """Calculate fallback rate percentage."""
        if self.total_searches == 0:
            return 0.0
        return (self.label_fallback_used / self.total_searches) * 100

    def get_key_success_rate(self) -> float:
        """Calculate key-based success rate percentage."""
        if self.total_searches == 0:
            return 0.0
        return (self.key_based_success / self.total_searches) * 100

    def get_summary(self) -> Dict:
        """Get metrics summary."""
        return {
            "total_searches": self.total_searches,
            "key_based_success": self.key_based_success,
            "key_based_no_results": self.key_based_no_results,
            "label_fallback_used": self.label_fallback_used,
            "key_success_rate_pct": round(self.get_key_success_rate(), 1),
            "fallback_rate_pct": round(self.get_fallback_rate(), 1),
            "top_missing_keys": sorted(
                [{"key": k, "count": v} for k, v in self.missing_keys.items()],
                key=lambda x: -x["count"]
            )[:10],
            "fallback_reasons": dict(self.fallback_reasons),
            "uptime_seconds": (datetime.now() - self.started_at).total_seconds()
        }

    def reset(self):
        """Reset all counters."""
        self.key_based_success = 0
        self.key_based_no_results = 0
        self.label_fallback_used = 0
        self.total_searches = 0
        self.missing_keys.clear()
        self.fallback_reasons.clear()
        self.started_at = datetime.now()


# Global metrics instance
_search_metrics: Optional[SearchMetrics] = None


def get_search_metrics() -> SearchMetrics:
    """Get global search metrics instance."""
    global _search_metrics
    if _search_metrics is None:
        _search_metrics = SearchMetrics()
    return _search_metrics


def reset_search_metrics():
    """Reset global search metrics."""
    global _search_metrics
    _search_metrics = SearchMetrics()


__all__ = ["SearchMetrics", "get_search_metrics", "reset_search_metrics"]
