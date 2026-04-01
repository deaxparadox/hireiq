# backend/services/intelligence/profession_suggestions.py
"""
Profession Suggestion Service

Week 2 Feature: Uses S→P reverse index to suggest matching professions based on user skills.
Integrates with enrichment pipeline for "Why you match" suggestions.

Architecture Notes:
- Uses OntologyCache.get_professions_for_skills() for skill → profession lookups
- Memoization: Results cached via lru_cache for repeated queries
- Pure functions: No side effects, deterministic output
- Single responsibility: Only handles profession suggestions

Example usage:
    >>> from services.intelligence.profession_suggestions import suggest_professions_for_user
    >>> suggestions = suggest_professions_for_user(["SK001", "SK100", "SK050"])
    >>> print(suggestions[0].profession_name)  # "Software Engineer"
    >>> print(suggestions[0].why_match)  # "Your skills in Python, SQL, Git align with..."

Feature Flag: SKILL_PROFESSION_SUGGESTIONS (default: True)
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)


@dataclass
class ProfessionSuggestion:
    """
    A profession suggestion based on user skills.

    Attributes:
        profession_key: Normalized profession key (e.g., "software_engineer")
        profession_name: Display name (e.g., "Software Engineer")
        matching_skills: List of skill keys that matched
        matching_skill_names: List of skill display names that matched
        core_skill_count: Number of required/high-importance skills matched
        total_skill_count: Total skills matched
        match_strength: "strong", "moderate", or "emerging"
        why_match: Human-readable explanation of why this profession matches
    """
    profession_key: str
    profession_name: str
    matching_skills: List[str] = field(default_factory=list)
    matching_skill_names: List[str] = field(default_factory=list)
    core_skill_count: int = 0
    total_skill_count: int = 0
    match_strength: str = "emerging"
    why_match: str = ""


def _get_skill_display_name(skill_key: str) -> str:
    """
    Get display name for a skill key.

    Uses OntologyCache skill synonyms for lookup.
    Falls back to humanizing the key if not found.
    """
    # Lazy import to avoid circular dependencies at module load time
    from core.ontology_cache import get_ontology_cache

    try:
        cache = get_ontology_cache()
        if cache and cache.is_loaded():
            # Try to find skill in the skill synonyms map
            skill_synonyms = getattr(cache, '_skill_synonyms', {})
            entry = skill_synonyms.get(skill_key.lower())
            if entry and isinstance(entry, dict):
                return entry.get('canonical', skill_key)

            # Fallback: search in skill_profession_mappings
            mappings = cache.skill_profession_mappings.get("mappings", {})
            for prof_data in mappings.values():
                for level_data in prof_data.get("career_levels", {}).values():
                    for skill_list in [
                        level_data.get("required_skills", []),
                        level_data.get("preferred_skills", []),
                        level_data.get("nice_to_have_skills", [])
                    ]:
                        for skill in skill_list:
                            if skill.get("to_key", "").upper() == skill_key.upper():
                                return skill.get("to_name", skill_key)
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; display name lookup is best-effort.
        logger.debug(f"Could not get skill display name for {skill_key}: {e}")

    # Fallback: humanize the key
    return skill_key.replace("_", " ").replace("SK", "Skill ").title()


def _build_why_match_explanation(
    profession_name: str,
    skill_names: List[str],
    match_strength: str
) -> str:
    """
    Build a human-readable explanation for why a profession matches.

    Args:
        profession_name: Display name of the profession
        skill_names: List of matching skill display names
        match_strength: "strong", "moderate", or "emerging"

    Returns:
        Human-readable explanation string
    """
    if not skill_names:
        return f"Your profile suggests potential alignment with {profession_name} roles."

    # Format skill list for display
    if len(skill_names) <= 3:
        skill_text = ", ".join(skill_names)
    else:
        skill_text = f"{', '.join(skill_names[:3])} +{len(skill_names) - 3} more"

    if match_strength == "strong":
        return f"Your expertise in {skill_text} strongly aligns with {profession_name} roles."
    elif match_strength == "moderate":
        return f"Your skills in {skill_text} align with {profession_name} roles."
    else:
        return f"Your skills in {skill_text} show potential for {profession_name} roles."


def suggest_professions_for_user(
    user_skill_keys: List[str],
    limit: int = 5,
    min_core_skills: int = 0
) -> List[ProfessionSuggestion]:
    """
    Suggest professions based on user's skill set.

    Main entry point for the profession suggestion feature.

    Args:
        user_skill_keys: List of skill keys from user profile (e.g., ["SK001", "SK100"])
        limit: Maximum suggestions to return (default: 5)
        min_core_skills: Minimum required/high-importance skills to include (default: 0)

    Returns:
        Ranked list of profession suggestions with explanations

    Example:
        >>> suggestions = suggest_professions_for_user(["SK001", "SK100", "SK050"])
        >>> print(suggestions[0].profession_name)
        "Software Engineer"
        >>> print(suggestions[0].why_match)
        "Your expertise in Python, SQL, Git strongly aligns with Software Engineer roles."
    """
    if not user_skill_keys:
        logger.debug("No skill keys provided, returning empty suggestions")
        return []

    # Lazy import to avoid circular dependencies at module load time
    from core.ontology_cache import get_ontology_cache
    from config.settings import settings

    # Check feature flag
    if not settings.skill_profession_suggestions_enabled:
        logger.debug("Skill profession suggestions feature is disabled")
        return []

    try:
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            logger.warning("Ontology cache not loaded, cannot suggest professions")
            return []

        # Get profession matches from the S→P reverse index
        ranked_professions = cache.get_professions_for_skills(
            skill_keys=user_skill_keys,
            min_core_skills=min_core_skills
        )

        # Convert to ProfessionSuggestion objects
        suggestions = []
        for prof in ranked_professions[:limit]:
            # Get display names for matching skills
            skill_names = [
                _get_skill_display_name(sk)
                for sk in prof.get("matching_skills", [])
            ]

            # Build explanation
            why_match = _build_why_match_explanation(
                profession_name=prof["profession_name"],
                skill_names=skill_names,
                match_strength=prof.get("match_strength", "emerging")
            )

            suggestion = ProfessionSuggestion(
                profession_key=prof["profession_key"],
                profession_name=prof["profession_name"],
                matching_skills=prof.get("matching_skills", []),
                matching_skill_names=skill_names,
                core_skill_count=prof.get("core_skill_count", 0),
                total_skill_count=prof.get("total_skill_count", 0),
                match_strength=prof.get("match_strength", "emerging"),
                why_match=why_match
            )
            suggestions.append(suggestion)

        logger.info(
            f"Profession suggestions: {len(user_skill_keys)} skills → "
            f"{len(suggestions)} professions suggested"
        )
        return suggestions

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; suggestions should degrade on expected dependency/shape errors.
        logger.error(f"Error suggesting professions: {e}")
        return []


def get_profession_suggestions_for_enrichment(
    user_skills: List[str],
    limit: int = 3
) -> Dict[str, Any]:
    """
    Get profession suggestions formatted for enrichment context.

    Returns a dictionary suitable for adding to enrichment_context
    in the company enrichment service.

    Args:
        user_skills: List of skill keys from user profile
        limit: Maximum suggestions to return (default: 3)

    Returns:
        Dictionary with suggested_roles and suggestion details
    """
    suggestions = suggest_professions_for_user(user_skills, limit=limit)

    if not suggestions:
        return {}

    return {
        "suggested_roles": [s.profession_name for s in suggestions],
        "profession_suggestions": [
            {
                "profession_key": s.profession_key,
                "profession_name": s.profession_name,
                "match_strength": s.match_strength,
                "why_match": s.why_match,
                "matching_skills": s.matching_skill_names[:3]  # Limit for display
            }
            for s in suggestions
        ]
    }


# ============================================
# Module-level convenience functions
# ============================================

def clear_suggestion_cache() -> None:
    """
    Clear any internal caches.

    Useful for testing or when ontology data changes.
    Note: Currently no internal caching beyond OntologyCache.
    """
    logger.info("Profession suggestions: cache cleared (no-op)")
