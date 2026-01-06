# backend/graph/nodes/search/fallback_config.py
"""
Fallback Deprecation Configuration

Controls the transition from label-based to key-based search.

Modes:
- "enabled": Label fallback is fully enabled (current default)
- "warning": Label fallback logs deprecation warnings
- "soft_disabled": Label fallback disabled, returns empty results
- "hard_disabled": Label fallback completely removed, key-only queries

Per-Field Modes:
- Industry and location can have different fallback modes based on their coverage
- Example: location at soft_disabled (92% coverage) while industry at warning (82%)

Coverage Thresholds:
- warning_threshold: Enable warning mode when coverage >= this value
- soft_disable_threshold: Enable soft disable when coverage >= this value
- hard_disable_threshold: Enable hard disable when coverage >= this value
"""

import logging
import os
from dataclasses import dataclass, field
from typing import Dict, Literal

logger = logging.getLogger(__name__)

FallbackMode = Literal["enabled", "warning", "soft_disabled", "hard_disabled"]


@dataclass
class FallbackConfig:
    """Configuration for fallback behavior with per-field modes."""

    # Per-field modes - allows different modes for different fields
    field_modes: Dict[str, FallbackMode] = field(default_factory=lambda: {
        "industry": "warning",      # 81.9% coverage - keep in warning
        "location": "soft_disabled",  # 92.2% coverage - advance to soft_disabled
        "skill": "warning",         # Skills use different resolution path
    })

    # Legacy global mode for backward compatibility
    mode: FallbackMode = "warning"

    # Coverage thresholds (percentage)
    warning_threshold: float = 80.0
    soft_disable_threshold: float = 90.0
    hard_disable_threshold: float = 95.0

    # Logging settings
    log_every_fallback: bool = True
    log_summary_interval: int = 100  # Log summary every N searches

    # Zero-result tracking for regression monitoring
    zero_result_counts: Dict[str, int] = field(default_factory=lambda: {
        "industry": 0,
        "location": 0,
    })

    def __post_init__(self):
        # Allow environment variable override for global mode
        env_mode = os.getenv("FALLBACK_MODE")
        if env_mode and env_mode in ("enabled", "warning", "soft_disabled", "hard_disabled"):
            self.mode = env_mode
            logger.info(f"Global fallback mode set from environment: {self.mode}")

        # Allow per-field overrides
        for field_name in ["industry", "location", "skill"]:
            env_key = f"FALLBACK_MODE_{field_name.upper()}"
            env_val = os.getenv(env_key)
            if env_val and env_val in ("enabled", "warning", "soft_disabled", "hard_disabled"):
                self.field_modes[field_name] = env_val
                logger.info(f"Fallback mode for {field_name} set from environment: {env_val}")


# Global configuration instance
_config: FallbackConfig = None


def get_fallback_config() -> FallbackConfig:
    """Get the global fallback configuration."""
    global _config
    if _config is None:
        _config = FallbackConfig()
    return _config


def set_fallback_mode(mode: FallbackMode, field: str = None) -> None:
    """
    Set the fallback mode programmatically.

    Args:
        mode: The fallback mode to set
        field: Optional field name (industry, location, skill) for per-field mode.
               If None, sets both global and all field modes.
    """
    global _config
    if _config is None:
        _config = FallbackConfig()

    if field:
        old_mode = _config.field_modes.get(field, "warning")
        _config.field_modes[field] = mode
        logger.info(f"Fallback mode for {field} changed: {old_mode} -> {mode}")
    else:
        old_mode = _config.mode
        _config.mode = mode
        # Also update all field modes for backward compatibility
        for f in _config.field_modes:
            _config.field_modes[f] = mode
        logger.info(f"Global fallback mode changed: {old_mode} -> {mode}")


def is_fallback_allowed(field: str = None) -> bool:
    """
    Check if label fallback is currently allowed for a field.

    Args:
        field: Field name (industry, location, skill). If None, uses global mode.

    Returns:
        True if fallback is allowed (enabled or warning mode)
    """
    config = get_fallback_config()

    if field and field in config.field_modes:
        return config.field_modes[field] in ("enabled", "warning")

    return config.mode in ("enabled", "warning")


def should_log_warning(field: str = None) -> bool:
    """
    Check if we should log deprecation warnings for a field.

    Args:
        field: Field name (industry, location, skill). If None, uses global mode.
    """
    config = get_fallback_config()

    if field and field in config.field_modes:
        return config.field_modes[field] in ("warning", "soft_disabled")

    return config.mode in ("warning", "soft_disabled")


def record_zero_result(field: str) -> None:
    """
    Record a zero-result event for regression monitoring.

    Args:
        field: Field that caused zero results (industry or location)
    """
    config = get_fallback_config()
    if field in config.zero_result_counts:
        config.zero_result_counts[field] += 1
        count = config.zero_result_counts[field]
        if count % 10 == 0:  # Log every 10 occurrences
            logger.warning(
                f"ZERO_RESULT_MONITOR: {field} has caused {count} zero-result queries. "
                f"Current mode: {config.field_modes.get(field, 'unknown')}"
            )


def get_zero_result_stats() -> Dict[str, int]:
    """Get current zero-result counts for monitoring."""
    config = get_fallback_config()
    return dict(config.zero_result_counts)


def log_fallback_deprecation(
    strategy: str,
    field: str,
    label: str,
    reason: str = "key_missing",
    thread_id: str = ""
) -> None:
    """
    Log a fallback deprecation warning based on per-field mode.

    Args:
        strategy: Search strategy (exact, fuzzy, semantic, broad)
        field: Field being searched (industry, location, skill)
        label: The label value being used as fallback
        reason: Why fallback was triggered (key_missing, key_no_results, fallback_disabled)
        thread_id: Thread ID for correlation
    """
    config = get_fallback_config()

    if not config.log_every_fallback:
        return

    # Use per-field mode if available, otherwise global mode
    field_mode = config.field_modes.get(field, config.mode)

    if field_mode == "warning":
        logger.warning(
            f"[{thread_id}] DEPRECATION_WARNING: Label fallback used in {strategy} search. "
            f"field={field}, label='{label}', reason={reason}. "
            f"Add to ontology to improve coverage."
        )
    elif field_mode == "soft_disabled":
        logger.error(
            f"[{thread_id}] FALLBACK_BLOCKED: Label fallback attempted but soft-disabled for {field}. "
            f"label='{label}', strategy={strategy}. Query will return empty results."
        )
        # Record for regression monitoring
        record_zero_result(field)
    elif field_mode == "hard_disabled":
        logger.error(
            f"[{thread_id}] FALLBACK_REJECTED: Label fallback is hard-disabled for {field}. "
            f"label='{label}'. This should not happen in production."
        )
        record_zero_result(field)


def check_coverage_and_update_mode(
    industry_coverage: float,
    location_coverage: float,
    skill_coverage: float
) -> Dict[str, any]:
    """
    Check current coverage and recommend per-field modes.

    Args:
        industry_coverage: Industry key coverage percentage
        location_coverage: Location key coverage percentage
        skill_coverage: Skill resolution coverage percentage

    Returns:
        Dict with current status and per-field recommendations
    """
    config = get_fallback_config()

    def get_recommended_mode(coverage: float) -> FallbackMode:
        if coverage >= config.hard_disable_threshold:
            return "hard_disabled"
        elif coverage >= config.soft_disable_threshold:
            return "soft_disabled"
        elif coverage >= config.warning_threshold:
            return "warning"
        return "enabled"

    industry_recommended = get_recommended_mode(industry_coverage)
    location_recommended = get_recommended_mode(location_coverage)

    return {
        "global_mode": config.mode,
        "field_modes": dict(config.field_modes),
        "per_field_status": {
            "industry": {
                "current_mode": config.field_modes.get("industry", config.mode),
                "recommended_mode": industry_recommended,
                "coverage": industry_coverage,
                "can_advance": industry_recommended != config.field_modes.get("industry", config.mode)
            },
            "location": {
                "current_mode": config.field_modes.get("location", config.mode),
                "recommended_mode": location_recommended,
                "coverage": location_coverage,
                "can_advance": location_recommended != config.field_modes.get("location", config.mode)
            }
        },
        "coverage": {
            "industry": industry_coverage,
            "location": location_coverage,
            "skill": skill_coverage
        },
        "thresholds": {
            "warning": config.warning_threshold,
            "soft_disable": config.soft_disable_threshold,
            "hard_disable": config.hard_disable_threshold
        },
        "zero_result_counts": get_zero_result_stats()
    }


__all__ = [
    "FallbackConfig",
    "FallbackMode",
    "get_fallback_config",
    "set_fallback_mode",
    "is_fallback_allowed",
    "should_log_warning",
    "log_fallback_deprecation",
    "check_coverage_and_update_mode",
    "record_zero_result",
    "get_zero_result_stats",
]
