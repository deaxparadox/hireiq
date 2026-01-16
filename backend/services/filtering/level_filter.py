"""
Level-based fact filtering.

Pure functions for checking career level compatibility between jobs and users.
No side effects, no logging, no DB access.

Responsibility: Level/seniority compatibility checks only.
"""

from typing import Dict, Tuple


def is_level_compatible(
    job_level: str,
    user_level: str,
    level_order: Tuple[str, ...],
    level_aliases: Dict[str, str],
    max_distance: int,
) -> bool:
    """
    Check if user's level is compatible with job's required level.

    Compatibility is based on distance in the level hierarchy.
    Example: If max_distance=2, a "mid" level user can apply to:
    - junior (distance=1) ✓
    - mid (distance=0) ✓
    - senior (distance=1) ✓
    - staff (distance=2) ✓
    - principal (distance=3) ✗

    This is a PURE FUNCTION:
    - Same inputs always produce same output
    - No side effects
    - No logging (caller handles that)

    Args:
        job_level: Level required by the job (e.g., "Senior", "Mid")
        user_level: User's current level (e.g., "Mid")
        level_order: Ordered tuple of levels from lowest to highest
        level_aliases: Mapping of aliases to canonical names
        max_distance: Maximum allowed distance between levels

    Returns:
        True if within max_distance, False otherwise.

    Examples:
        >>> level_order = ("junior", "mid", "senior", "staff")
        >>> is_level_compatible("senior", "mid", level_order, {}, 2)
        True
        >>> is_level_compatible("staff", "junior", level_order, {}, 2)
        False  # distance = 3
    """
    distance = compute_level_distance(
        job_level=job_level,
        user_level=user_level,
        level_order=level_order,
        level_aliases=level_aliases,
    )

    # If either level is unknown, we can't determine compatibility
    # Return True to avoid filtering (caller should flag this case)
    if distance is None:
        return True

    return distance <= max_distance


def compute_level_distance(
    job_level: str,
    user_level: str,
    level_order: Tuple[str, ...],
    level_aliases: Dict[str, str],
) -> int | None:
    """
    Compute the distance between two career levels.

    Distance is the absolute difference in position within the level hierarchy.

    Args:
        job_level: Level required by the job
        user_level: User's current level
        level_order: Ordered tuple of levels from lowest to highest
        level_aliases: Mapping of aliases to canonical names

    Returns:
        Absolute distance between levels, or None if either level is unknown.

    Examples:
        >>> level_order = ("junior", "mid", "senior", "staff")
        >>> compute_level_distance("senior", "mid", level_order, {})
        1
        >>> compute_level_distance("staff", "junior", level_order, {})
        3
        >>> compute_level_distance("unknown", "mid", level_order, {})
        None
    """
    # Normalize both levels
    job_level_normalized = _normalize_level(job_level, level_aliases)
    user_level_normalized = _normalize_level(user_level, level_aliases)

    # Try to find positions in the hierarchy
    job_position = _find_level_position(job_level_normalized, level_order)
    user_position = _find_level_position(user_level_normalized, level_order)

    # If either level is not found, we can't compute distance
    if job_position is None or user_position is None:
        return None

    return abs(job_position - user_position)


def _normalize_level(level: str, aliases: Dict[str, str]) -> str:
    """
    Normalize a level string to its canonical form.

    Args:
        level: Raw level string
        aliases: Mapping of aliases to canonical names

    Returns:
        Lowercase canonical level name

    Examples:
        >>> _normalize_level("Sr", {"sr": "senior"})
        "senior"
        >>> _normalize_level("Mid-Level", {})
        "mid-level"
    """
    if not level:
        return ""

    level_lower = level.lower().strip()

    # Check if it's an alias
    if level_lower in aliases:
        return aliases[level_lower]

    return level_lower


def _find_level_position(level: str, level_order: Tuple[str, ...]) -> int | None:
    """
    Find the position of a level in the hierarchy.

    Args:
        level: Normalized level string
        level_order: Ordered tuple of levels

    Returns:
        Index position (0-based), or None if not found.

    Examples:
        >>> _find_level_position("mid", ("junior", "mid", "senior"))
        1
        >>> _find_level_position("unknown", ("junior", "mid", "senior"))
        None
    """
    if not level:
        return None

    try:
        return level_order.index(level)
    except ValueError:
        # Level not in the hierarchy
        # Try partial matching (e.g., "senior engineer" matches "senior")
        for i, known_level in enumerate(level_order):
            if known_level in level or level in known_level:
                return i
        return None
