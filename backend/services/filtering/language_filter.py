"""
Language-based fact filtering.

Pure functions for checking language compatibility between jobs and users.
No side effects, no logging, no DB access.

Responsibility: Language compatibility checks only.
"""

from typing import Dict, Set


def is_language_compatible(
    job_language: str,
    user_language: str,
    language_aliases: Dict[str, str],
) -> bool:
    """
    Check if user can work in the job's required language.

    This is a PURE FUNCTION:
    - Same inputs always produce same output
    - No side effects
    - No logging (caller handles that)

    Args:
        job_language: Language required by the job (e.g., "Dutch", "English")
        user_language: Language the user speaks (e.g., "English")
        language_aliases: Mapping of aliases to canonical names

    Returns:
        True if user can work in the job's language, False otherwise.

    Examples:
        >>> is_language_compatible("english", "english", {})
        True
        >>> is_language_compatible("dutch", "english", {})
        False
        >>> is_language_compatible("en", "english", {"en": "english"})
        True
    """
    # Normalize both to lowercase canonical form
    job_lang_normalized = _normalize_language(job_language, language_aliases)
    user_lang_normalized = _normalize_language(user_language, language_aliases)

    return job_lang_normalized == user_lang_normalized


def is_language_compatible_multi(
    job_languages: list[str],
    user_language: str,
    language_aliases: Dict[str, str],
) -> bool:
    """
    Check if user can work when job accepts multiple languages.

    If ANY of the job's accepted languages matches the user's language,
    the job is compatible.

    Args:
        job_languages: List of languages accepted by the job
        user_language: Language the user speaks
        language_aliases: Mapping of aliases to canonical names

    Returns:
        True if user's language is in the job's accepted languages.

    Examples:
        >>> is_language_compatible_multi(["Dutch", "English"], "english", {})
        True
        >>> is_language_compatible_multi(["Dutch", "German"], "english", {})
        False
    """
    user_lang_normalized = _normalize_language(user_language, language_aliases)

    for job_lang in job_languages:
        job_lang_normalized = _normalize_language(job_lang, language_aliases)
        if job_lang_normalized == user_lang_normalized:
            return True

    return False


def parse_language_field(language_field: str) -> list[str]:
    """
    Parse a job's language field into a list of languages.

    Handles various formats:
    - Single language: "English" -> ["english"]
    - Multiple with comma: "Dutch, English" -> ["dutch", "english"]
    - Multiple with or: "Dutch or English" -> ["dutch", "english"]
    - Multiple with slash: "Dutch/English" -> ["dutch", "english"]

    Args:
        language_field: Raw language field from job data

    Returns:
        List of individual languages (lowercase, stripped)

    Examples:
        >>> parse_language_field("English")
        ["english"]
        >>> parse_language_field("Dutch, English")
        ["dutch", "english"]
        >>> parse_language_field("Dutch or English")
        ["dutch", "english"]
    """
    if not language_field:
        return []

    # Normalize to lowercase
    field_lower = language_field.lower().strip()

    # Try different separators
    separators = [",", " or ", "/", " and ", ";"]

    for sep in separators:
        if sep in field_lower:
            return [lang.strip() for lang in field_lower.split(sep) if lang.strip()]

    # Single language
    return [field_lower]


def _normalize_language(language: str, aliases: Dict[str, str]) -> str:
    """
    Normalize a language string to its canonical form.

    Args:
        language: Raw language string
        aliases: Mapping of aliases to canonical names

    Returns:
        Lowercase canonical language name

    Examples:
        >>> _normalize_language("EN", {"en": "english"})
        "english"
        >>> _normalize_language("English", {})
        "english"
    """
    if not language:
        return ""

    lang_lower = language.lower().strip()

    # Check if it's an alias
    if lang_lower in aliases:
        return aliases[lang_lower]

    return lang_lower
