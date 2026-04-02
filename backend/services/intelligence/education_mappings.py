# backend/services/intelligence/education_mappings.py
"""
Education Mapping Service

Week 3 Feature: Uses E→P and E→I indexes to suggest matching professions and industries
based on user's education field. Integrates with enrichment pipeline for "Why this works" tags.

Architecture Notes:
- Uses OntologyCache.get_professions_for_education() for E→P lookups
- Uses OntologyCache.get_industries_for_education() for E→I lookups
- Memoization: Results cached via lru_cache for repeated queries
- Pure functions: No side effects, deterministic output
- Single responsibility: Only handles education-based suggestions

Example usage:
    >>> from services.intelligence.education_mappings import suggest_professions_for_education
    >>> suggestions = suggest_professions_for_education("computer_science")
    >>> print(suggestions[0].profession_name)  # "Software Developers"
    >>> print(suggestions[0].why_match)  # "Your Computer Science degree..."

Feature Flag: EDUCATION_PROFESSION_MAPPINGS (default: True)
Feature Flag: EDUCATION_INDUSTRY_MAPPINGS (default: True)
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from functools import lru_cache
import logging

logger = logging.getLogger(__name__)


@dataclass
class EducationProfessionSuggestion:
    """
    A profession suggestion based on user's education field.

    Attributes:
        profession_key: Normalized profession key (e.g., "software_developers")
        profession_name: Display name (e.g., "Software Developers")
        education_key: The education field that led to this suggestion
        education_name: Display name of the education field
        confidence: Match confidence from ontology (0.0-1.0)
        pathway_type: "direct", "specialized", "crossover", "emerging"
        entry_level: Typical entry level ("bachelor", "master", etc.)
        match_strength: "strong", "moderate", or "emerging"
        why_match: Human-readable explanation of why this profession matches
        graph_path: The graph path showing E→P relationship
    """
    profession_key: str
    profession_name: str
    education_key: str
    education_name: str
    confidence: float = 0.5
    pathway_type: str = "direct"
    entry_level: str = "bachelor"
    match_strength: str = "emerging"
    why_match: str = ""
    graph_path: str = ""


@dataclass
class EducationIndustrySuggestion:
    """
    An industry suggestion based on user's education field.

    Attributes:
        industry_key: Normalized industry key (e.g., "information")
        industry_name: Display name (e.g., "Information Technology")
        education_key: The education field that led to this suggestion
        education_name: Display name of the education field
        relevance: Match relevance from ontology (0.0-1.0)
        typical_roles: List of typical job titles in this industry
        match_strength: "strong", "moderate", or "emerging"
        why_match: Human-readable explanation of why this industry matches
        graph_path: The graph path showing E→I relationship
    """
    industry_key: str
    industry_name: str
    education_key: str
    education_name: str
    relevance: float = 0.5
    typical_roles: List[str] = field(default_factory=list)
    match_strength: str = "emerging"
    why_match: str = ""
    graph_path: str = ""


def _get_education_display_name(education_key: str) -> str:
    """
    Get display name for an education field key.

    Uses OntologyCache education taxonomy for lookup.
    Falls back to humanizing the key if not found.
    """
    # Lazy import to avoid circular dependencies at module load time
    from core.ontology_cache import get_ontology_cache

    try:
        cache = get_ontology_cache()
        if cache and cache.is_loaded():
            # Try to find education in the education taxonomy
            edu_taxonomy = cache.education_taxonomy.get("fields", {})
            entry = edu_taxonomy.get(education_key.lower())
            if entry and isinstance(entry, dict):
                return entry.get("canonical_name", education_key.replace("_", " ").title())
    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; display name lookup is best-effort.
        logger.debug(f"Could not get education display name for {education_key}: {e}")

    # Fallback: humanize the key
    return education_key.replace("_", " ").title()


def _determine_match_strength(confidence: float) -> str:
    """
    Determine match strength based on confidence score.

    Args:
        confidence: Confidence score from ontology (0.0-1.0)

    Returns:
        "strong", "moderate", or "emerging"
    """
    if confidence >= 0.85:
        return "strong"
    elif confidence >= 0.7:
        return "moderate"
    else:
        return "emerging"


def _build_profession_why_match(
    profession_name: str,
    education_name: str,
    pathway_type: str,
    confidence: float,
    match_strength: str
) -> str:
    """
    Build a human-readable explanation for why a profession matches the education.

    Args:
        profession_name: Display name of the profession
        education_name: Display name of the education field
        pathway_type: Type of career pathway
        confidence: Match confidence
        match_strength: "strong", "moderate", or "emerging"

    Returns:
        Human-readable explanation string
    """
    confidence_pct = int(confidence * 100)

    if match_strength == "strong":
        if pathway_type == "direct":
            return f"Your {education_name} degree is a primary pathway to {profession_name} roles ({confidence_pct}% match)."
        elif pathway_type == "specialized":
            return f"Your {education_name} specialization strongly aligns with {profession_name} positions."
        else:
            return f"Your {education_name} background strongly supports transition to {profession_name}."
    elif match_strength == "moderate":
        if pathway_type == "crossover":
            return f"Your {education_name} degree provides valuable crossover skills for {profession_name} roles."
        else:
            return f"Your {education_name} education aligns with {profession_name} career paths."
    else:
        return f"Your {education_name} background shows potential for {profession_name} roles."


def _build_industry_why_match(
    industry_name: str,
    education_name: str,
    typical_roles: List[str],
    relevance: float,
    match_strength: str
) -> str:
    """
    Build a human-readable explanation for why an industry matches the education.

    Args:
        industry_name: Display name of the industry
        education_name: Display name of the education field
        typical_roles: Typical job titles in this industry
        relevance: Match relevance
        match_strength: "strong", "moderate", or "emerging"

    Returns:
        Human-readable explanation string
    """
    relevance_pct = int(relevance * 100)

    # Format roles list
    if typical_roles:
        if len(typical_roles) <= 2:
            roles_text = " and ".join(typical_roles)
        else:
            roles_text = f"{', '.join(typical_roles[:2])}, and more"
    else:
        roles_text = ""

    if match_strength == "strong":
        if roles_text:
            return f"Your {education_name} degree is highly relevant to {industry_name} ({relevance_pct}% match). Common roles: {roles_text}."
        return f"Your {education_name} degree is highly relevant to the {industry_name} industry ({relevance_pct}% match)."
    elif match_strength == "moderate":
        if roles_text:
            return f"Your {education_name} education opens doors in {industry_name}. Typical roles include {roles_text}."
        return f"Your {education_name} education provides good alignment with {industry_name}."
    else:
        return f"Your {education_name} background shows potential in the {industry_name} sector."


def _build_graph_path_e2p(education_name: str, profession_name: str, pathway_type: str) -> str:
    """
    Build a graph path representation for E→P relationship.

    Example: "Computer Science →[direct]→ Software Developers"
    """
    return f"{education_name} →[{pathway_type}]→ {profession_name}"


def _build_graph_path_e2i(education_name: str, industry_name: str) -> str:
    """
    Build a graph path representation for E→I relationship.

    Example: "Computer Science → Technology Industry"
    """
    return f"{education_name} → {industry_name}"


def suggest_professions_for_education(
    education_key: str,
    limit: int = 5,
    min_confidence: float = 0.0
) -> List[EducationProfessionSuggestion]:
    """
    Suggest professions based on user's education field.

    Main entry point for the E→P profession suggestion feature.

    Args:
        education_key: Normalized education field key (e.g., "computer_science")
        limit: Maximum suggestions to return (default: 5)
        min_confidence: Minimum confidence to include (default: 0.0)

    Returns:
        Ranked list of profession suggestions with explanations

    Example:
        >>> suggestions = suggest_professions_for_education("computer_science")
        >>> print(suggestions[0].profession_name)
        "Software Developers"
        >>> print(suggestions[0].why_match)
        "Your Computer Science degree is a primary pathway to Software Developers roles (95% match)."
    """
    if not education_key:
        logger.debug("No education key provided, returning empty suggestions")
        return []

    # Lazy import to avoid circular dependencies at module load time
    from core.ontology_cache import get_ontology_cache
    from config.settings import settings

    # Check feature flag
    if not settings.education_profession_mappings_enabled:
        logger.debug("Education profession mappings feature is disabled")
        return []

    try:
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            logger.warning("Ontology cache not loaded, cannot suggest professions from education")
            return []

        # Get profession matches from the E→P index
        professions = cache.get_professions_for_education(education_key)

        if not professions:
            logger.debug(f"No professions found for education: {education_key}")
            return []

        # Get education display name
        education_name = _get_education_display_name(education_key)

        # Filter by confidence and convert to suggestion objects
        suggestions = []
        for prof in professions:
            confidence = prof.get("confidence", 0.5)
            if confidence < min_confidence:
                continue

            # Determine match strength
            match_strength = _determine_match_strength(confidence)
            pathway_type = prof.get("pathway_type", "direct")

            # Build explanation
            why_match = _build_profession_why_match(
                profession_name=prof["profession_name"],
                education_name=education_name,
                pathway_type=pathway_type,
                confidence=confidence,
                match_strength=match_strength
            )

            # Build graph path
            graph_path = _build_graph_path_e2p(
                education_name=education_name,
                profession_name=prof["profession_name"],
                pathway_type=pathway_type
            )

            suggestion = EducationProfessionSuggestion(
                profession_key=prof["profession_key"],
                profession_name=prof["profession_name"],
                education_key=education_key,
                education_name=education_name,
                confidence=confidence,
                pathway_type=pathway_type,
                entry_level=prof.get("entry_level", "bachelor"),
                match_strength=match_strength,
                why_match=why_match,
                graph_path=graph_path
            )
            suggestions.append(suggestion)

        # Sort by confidence (highest first)
        suggestions.sort(key=lambda s: s.confidence, reverse=True)

        logger.info(
            f"Education profession suggestions: {education_key} → "
            f"{len(suggestions[:limit])} professions suggested"
        )
        return suggestions[:limit]

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; suggestions should degrade on expected dependency/shape errors.
        logger.error(f"Error suggesting professions for education: {e}")
        return []


def suggest_industries_for_education(
    education_key: str,
    limit: int = 5,
    min_relevance: float = 0.0
) -> List[EducationIndustrySuggestion]:
    """
    Suggest industries based on user's education field.

    Main entry point for the E→I industry suggestion feature.

    Args:
        education_key: Normalized education field key (e.g., "computer_science")
        limit: Maximum suggestions to return (default: 5)
        min_relevance: Minimum relevance to include (default: 0.0)

    Returns:
        Ranked list of industry suggestions with explanations

    Example:
        >>> suggestions = suggest_industries_for_education("computer_science")
        >>> print(suggestions[0].industry_name)
        "Information Technology"
        >>> print(suggestions[0].why_match)
        "Your Computer Science degree is highly relevant to Information Technology (95% match)."
    """
    if not education_key:
        logger.debug("No education key provided, returning empty suggestions")
        return []

    # Lazy import to avoid circular dependencies at module load time
    from core.ontology_cache import get_ontology_cache
    from config.settings import settings

    # Check feature flag
    if not settings.education_industry_mappings_enabled:
        logger.debug("Education industry mappings feature is disabled")
        return []

    try:
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            logger.warning("Ontology cache not loaded, cannot suggest industries from education")
            return []

        # Get industry matches from the E→I index
        industries = cache.get_industries_for_education(education_key)

        if not industries:
            logger.debug(f"No industries found for education: {education_key}")
            return []

        # Get education display name
        education_name = _get_education_display_name(education_key)

        # Filter by relevance and convert to suggestion objects
        suggestions = []
        for ind in industries:
            relevance = ind.get("relevance", 0.5)
            if relevance < min_relevance:
                continue

            # Determine match strength
            match_strength = _determine_match_strength(relevance)
            typical_roles = ind.get("typical_roles", [])

            # Build explanation
            why_match = _build_industry_why_match(
                industry_name=ind["industry_name"],
                education_name=education_name,
                typical_roles=typical_roles,
                relevance=relevance,
                match_strength=match_strength
            )

            # Build graph path
            graph_path = _build_graph_path_e2i(
                education_name=education_name,
                industry_name=ind["industry_name"]
            )

            suggestion = EducationIndustrySuggestion(
                industry_key=ind["industry_key"],
                industry_name=ind["industry_name"],
                education_key=education_key,
                education_name=education_name,
                relevance=relevance,
                typical_roles=typical_roles,
                match_strength=match_strength,
                why_match=why_match,
                graph_path=graph_path
            )
            suggestions.append(suggestion)

        # Sort by relevance (highest first)
        suggestions.sort(key=lambda s: s.relevance, reverse=True)

        logger.info(
            f"Education industry suggestions: {education_key} → "
            f"{len(suggestions[:limit])} industries suggested"
        )
        return suggestions[:limit]

    except (ImportError, AttributeError, RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; suggestions should degrade on expected dependency/shape errors.
        logger.error(f"Error suggesting industries for education: {e}")
        return []


def get_education_suggestions_for_enrichment(
    education_key: str,
    limit_professions: int = 3,
    limit_industries: int = 3
) -> Dict[str, Any]:
    """
    Get education-based suggestions formatted for enrichment context.

    Returns a dictionary suitable for adding to enrichment_context
    in the company enrichment service.

    Args:
        education_key: Normalized education field key
        limit_professions: Maximum profession suggestions to return (default: 3)
        limit_industries: Maximum industry suggestions to return (default: 3)

    Returns:
        Dictionary with suggested_roles, suggested_industries, and "Why this works" explanations
    """
    result: Dict[str, Any] = {}

    # Get profession suggestions
    prof_suggestions = suggest_professions_for_education(education_key, limit=limit_professions)
    if prof_suggestions:
        result["suggested_roles_from_education"] = [s.profession_name for s in prof_suggestions]
        result["education_profession_paths"] = [
            {
                "profession_key": s.profession_key,
                "profession_name": s.profession_name,
                "match_strength": s.match_strength,
                "why_match": s.why_match,
                "graph_path": s.graph_path,
                "confidence": s.confidence
            }
            for s in prof_suggestions
        ]

    # Get industry suggestions
    ind_suggestions = suggest_industries_for_education(education_key, limit=limit_industries)
    if ind_suggestions:
        result["suggested_industries_from_education"] = [s.industry_name for s in ind_suggestions]
        result["education_industry_paths"] = [
            {
                "industry_key": s.industry_key,
                "industry_name": s.industry_name,
                "match_strength": s.match_strength,
                "why_match": s.why_match,
                "graph_path": s.graph_path,
                "relevance": s.relevance,
                "typical_roles": s.typical_roles
            }
            for s in ind_suggestions
        ]

    return result


def get_career_path_explanation(
    education_key: str,
    profession_key: Optional[str] = None,
    industry_key: Optional[str] = None
) -> Optional[str]:
    """
    Build a "Why this works" explanation showing the graph path from education
    to profession and/or industry.

    This is used for enrichment to show users why a company/role matches their education.

    Args:
        education_key: User's education field key
        profession_key: Optional target profession key
        industry_key: Optional target industry key

    Returns:
        Human-readable explanation or None if no path found

    Example:
        >>> explanation = get_career_path_explanation("computer_science", "software_developers", "information")
        >>> print(explanation)
        "Your Computer Science degree leads to Software Developers roles, which are common in the Information industry."
    """
    if not education_key:
        return None

    # Lazy import
    from core.ontology_cache import get_ontology_cache
    from config.settings import settings

    if not settings.graph_edge_explanations_enabled:
        return None

    try:
        cache = get_ontology_cache()
        if not cache or not cache.is_loaded():
            return None

        education_name = _get_education_display_name(education_key)
        parts = []

        # Check E→P path
        if profession_key:
            professions = cache.get_professions_for_education(education_key)
            matching_prof = next(
                (p for p in professions if p["profession_key"].lower() == profession_key.lower()),
                None
            )
            if matching_prof:
                prof_name = matching_prof["profession_name"]
                confidence = matching_prof.get("confidence", 0.5)
                pathway = matching_prof.get("pathway_type", "direct")
                confidence_pct = int(confidence * 100)
                parts.append(f"Your {education_name} degree is a {pathway} path to {prof_name} roles ({confidence_pct}% match)")

        # Check E→I path
        if industry_key:
            industries = cache.get_industries_for_education(education_key)
            matching_ind = next(
                (i for i in industries if i["industry_key"].lower() == industry_key.lower()),
                None
            )
            if matching_ind:
                ind_name = matching_ind["industry_name"]
                relevance = matching_ind.get("relevance", 0.5)
                relevance_pct = int(relevance * 100)
                if parts:
                    parts.append(f"which is highly relevant to the {ind_name} industry ({relevance_pct}% alignment)")
                else:
                    parts.append(f"Your {education_name} degree is relevant to the {ind_name} industry ({relevance_pct}% alignment)")

        if parts:
            return ", ".join(parts) + "."
        return None

    except (RuntimeError, ValueError, TypeError, KeyError) as e:
        # TD1-2: Avoid blind exception handling; explanation building should degrade on expected shape errors.
        logger.error(f"Error building career path explanation: {e}")
        return None


# ============================================
# Module-level convenience functions
# ============================================

def clear_education_cache() -> None:
    """
    Clear any internal caches.

    Useful for testing or when ontology data changes.
    Note: Currently no internal caching beyond OntologyCache.
    """
    logger.info("Education mappings: cache cleared (no-op)")
