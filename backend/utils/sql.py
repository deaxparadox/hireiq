"""
SQL helpers — sanitization for parameterized queries.

PostgREST parameterizes the *value* of a filter, so this isn't a SQL-injection
defense. The risk is wildcard manipulation: a user submitting `%` to an
ILIKE pattern matches every row, blowing up result sets and timing out
queries. ILIKE wildcards are `%` (any string) and `_` (single char); the
escape character is `\\`.

Two strategies, pick by context:

1. ``escape_ilike`` — escapes `%`, `_`, and `\\` so the pattern matches the
   literal user input. Use when the user genuinely could type those
   characters (company names like ``C%C++``, locations like ``T_Mobile``).

2. ``strip_ilike`` — drops `%`, `_`, and a few syntactic chars. Use when
   the field is a curated taxonomy term where literal wildcards don't
   appear in real data. The pre-existing ``_sanitize_ilike`` in
   ``services/search/retriever.py`` follows this pattern; keep it for
   backward compatibility but new sites should prefer ``escape_ilike``.
"""

from __future__ import annotations


def escape_ilike(term: str | None) -> str:
    """Escape PostgreSQL ILIKE wildcards in user input.

    Order matters: escape the backslash first so newly-added escapes
    aren't doubled. Returns empty string for None / empty input — callers
    should guard the call site if they need to skip the filter entirely.
    """
    if not term:
        return ""
    return (
        term.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def strip_ilike(term: str | None) -> str:
    """Drop ILIKE wildcards and a few syntactic chars from user input.

    Mirror of the existing _sanitize_ilike pattern in
    services/search/retriever.py — kept here for completeness so callers
    can choose the right strategy from one location.
    """
    if not term:
        return ""
    return (
        term.replace("%", "")
        .replace("_", "")
        .replace("(", "")
        .replace(")", "")
        .replace(",", "")
    )
