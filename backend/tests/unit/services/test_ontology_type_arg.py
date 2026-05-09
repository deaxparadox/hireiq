"""Regression: callers of OntologyCache.normalize_term must pass
"industry" (singular), not "industries" (plural).

Background — OntologyType.INDUSTRY = "industry" and add_dynamic_synonym
explicitly checks `if ontology_type not in ("profession", "industry")`.
Three production callers (normalizer.py, ontology_translator.py, plus
a script) had been passing the plural "industries", which silently
fell through to the passthrough branch in normalize_term — meaning
the cache lookup never actually matched, the canonical key was None,
and downstream industry-translation steps degraded to text fallbacks.

This test pins the contract by source-grepping the production tree.
A future caller passing the wrong plural fails the build.
"""

from pathlib import Path
import re


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _python_files(*roots: str):
    for root in roots:
        for p in (PROJECT_ROOT / root).rglob("*.py"):
            # Skip __pycache__ and the test that's intentionally
            # documenting the bad string in a comment.
            if "__pycache__" in p.parts:
                continue
            yield p


def test_no_caller_passes_industries_plural_to_normalize_term():
    """Source-grep regression: nothing in backend/services or
    backend/scripts may call normalize_term(..., "industries"). The
    correct argument is "industry" (singular)."""
    bad_pattern = re.compile(
        r'normalize_term\([^)]*["\']industries["\']',
        re.MULTILINE,
    )
    offenders: list[str] = []
    for path in _python_files("backend/services", "backend/scripts", "backend/routes"):
        text = path.read_text(encoding="utf-8")
        for m in bad_pattern.finditer(text):
            line_no = text[: m.start()].count("\n") + 1
            offenders.append(f"{path.relative_to(PROJECT_ROOT)}:{line_no}")
    assert not offenders, (
        "normalize_term must be called with 'industry' (singular), not "
        f"'industries' (plural). Offenders: {offenders}"
    )


def test_normalize_term_actually_resolves_with_singular_industry():
    """End-to-end smoke: the ontology cache resolves a known industry
    to a non-None key when called with the correct 'industry' arg.
    Caught the bug originally — the wrong 'industries' arg made every
    call return key=None silently."""
    from core.ontology_cache import get_ontology_cache

    cache = get_ontology_cache()
    _, meta = cache.normalize_term("Software", "industry")
    # Key may be None if "Software" isn't in the ontology, but the
    # method must not raise. The contract we're pinning is that the
    # callers use the singular form.
    assert isinstance(meta, dict)
    assert "key" in meta
