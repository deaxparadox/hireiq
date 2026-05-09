"""Regression: HiringSignalsService._fetch_companies_by_industry must
expand ontology keys via get_db_label_terms and build the right Supabase
query.

Background — the Market Outlook section on the persona page was showing
"Hot & crowded" or "No data" for almost every industry. Root cause was
ILIKE mismatch: the caller passed a display name like
"Retail & E-Commerce" but companies.industry stores the actual LinkedIn
labels like "Retail" and "E-Commerce". The display-name substring never
matched.

Fix passed industry_keys (ontology keys) into the fetch helper, which
expands them via OntologyCache.get_db_label_terms() — already proven
in the search pipeline.

These tests pin three contracts that would break the fix if regressed:

1. When industry_keys is provided, the fetch builds an OR clause from
   the EXPANDED labels, not from the raw display name.
2. Duplicate labels across keys are deduped before the OR clause.
3. The hard 30-term cap protects PostgREST from URL-length blowup.
4. When ontology expansion fails OR yields nothing, the helper falls
   back to the raw display-name ILIKE so legacy callers don't break.
"""

from unittest.mock import MagicMock, patch

import pytest

from services.hiring_signals_service import HiringSignalsService


def _make_service():
    """Build a HiringSignalsService with a mocked Supabase client. The
    chain returns the same mock from every builder method so we can
    introspect what query was actually built."""
    chain = MagicMock(name="query_chain")
    for method in ("select", "ilike", "or_", "limit"):
        getattr(chain, method).return_value = chain
    chain.execute.return_value = MagicMock(data=[])

    db = MagicMock(name="supabase")
    db.table.return_value = chain

    svc = HiringSignalsService.__new__(HiringSignalsService)
    svc._db = db
    return svc, chain


def _patch_ontology_cache(label_map):
    """Patch get_ontology_cache so get_db_label_terms(key, ...) returns
    label_map[key]. Returns the patcher context manager."""
    cache = MagicMock(name="ontology_cache")

    def _get_db_label_terms(key, kind, limit=15):
        return label_map.get(key, [])[:limit]

    cache.get_db_label_terms.side_effect = _get_db_label_terms
    return patch("core.ontology_cache.get_ontology_cache", return_value=cache)


def test_with_industry_keys_uses_expanded_labels_not_display_name():
    svc, chain = _make_service()
    label_map = {"retail": ["Retail", "E-Commerce", "Online Media"]}

    with _patch_ontology_cache(label_map):
        svc._fetch_companies_by_industry(
            industry="Retail & E-Commerce",  # display name — must NOT be used
            industry_keys=["retail"],
        )

    # When >1 expanded label, we should hit the OR-clause branch.
    # The display-name "Retail & E-Commerce" must not appear in the query.
    assert chain.or_.called, "expected an OR query when multiple labels expand"
    or_arg = chain.or_.call_args.args[0]
    assert "Retail" in or_arg
    assert "E-Commerce" in or_arg
    assert "Online Media" in or_arg
    # The display name must NOT leak into the query.
    assert "Retail & E-Commerce" not in or_arg, (
        "display name should never appear in the query — that's the original bug"
    )


def test_single_expanded_label_uses_ilike_branch():
    svc, chain = _make_service()
    label_map = {"finance": ["Financial Services"]}  # one label only

    with _patch_ontology_cache(label_map):
        svc._fetch_companies_by_industry(
            industry="Finance",
            industry_keys=["finance"],
        )

    # Single label → .ilike() not .or_()
    assert chain.ilike.called
    ilike_args = chain.ilike.call_args.args
    assert ilike_args[0] == "industry"
    assert "Financial Services" in ilike_args[1]


def test_duplicate_labels_across_keys_are_deduplicated():
    svc, chain = _make_service()
    # Two keys both yield "Software Development" — should only appear once
    # in the OR clause.
    label_map = {
        "information": ["Information Technology", "Software Development"],
        "software": ["Software Development", "Software"],
    }

    with _patch_ontology_cache(label_map):
        svc._fetch_companies_by_industry(
            industry="Tech",
            industry_keys=["information", "software"],
        )

    or_arg = chain.or_.call_args.args[0]
    # Count occurrences of "Software Development" — must be exactly 1.
    assert or_arg.count("Software Development") == 1, (
        f"duplicate label leaked into OR clause: {or_arg!r}"
    )


def test_search_terms_capped_at_30():
    """Hard ceiling: PostgREST URL length blows up around a few hundred
    OR clauses. Cap protects against pathological inputs."""
    svc, chain = _make_service()
    # Build a label map with 50 unique labels split across 4 keys.
    label_map = {
        f"key{i}": [f"Label-{i * 15 + j}" for j in range(15)]
        for i in range(4)  # 4 keys × 15 labels = 60 raw labels
    }

    with _patch_ontology_cache(label_map):
        svc._fetch_companies_by_industry(
            industry="x",
            industry_keys=list(label_map.keys()),
        )

    or_arg = chain.or_.call_args.args[0]
    clause_count = or_arg.count("industry.ilike.")
    assert clause_count <= 30, f"OR clause must be capped at 30, got {clause_count}"


def test_no_industry_keys_falls_back_to_raw_ilike():
    """Backward compat: legacy callers that pass only `industry` (no
    keys) still get the original display-name ILIKE behavior."""
    svc, chain = _make_service()

    svc._fetch_companies_by_industry(industry="Healthcare")

    assert chain.ilike.called
    ilike_args = chain.ilike.call_args.args
    assert ilike_args[0] == "industry"
    assert "Healthcare" in ilike_args[1]
    # OR builder must NOT have fired in the legacy path.
    assert not chain.or_.called


def test_ontology_failure_falls_back_to_raw_ilike():
    """If get_ontology_cache() blows up (e.g. cache not loaded yet),
    fall back to the raw display-name ILIKE rather than returning an
    empty list — same observable behavior as the legacy code path."""
    svc, chain = _make_service()

    with patch(
        "core.ontology_cache.get_ontology_cache", side_effect=RuntimeError("cache not ready")
    ):
        svc._fetch_companies_by_industry(
            industry="Healthcare",
            industry_keys=["health"],
        )

    # Should still issue an ILIKE on the display name.
    assert chain.ilike.called
    assert "Healthcare" in chain.ilike.call_args.args[1]


def test_unknown_keys_yielding_no_labels_falls_back_to_raw_ilike():
    """If get_db_label_terms returns [] for every key, the helper
    must fall back to the raw display-name ILIKE rather than skipping
    the query entirely."""
    svc, chain = _make_service()
    with _patch_ontology_cache({}):  # no labels for any key
        svc._fetch_companies_by_industry(
            industry="Aerospace",
            industry_keys=["aerospace_unknown"],
        )

    assert chain.ilike.called
    assert "Aerospace" in chain.ilike.call_args.args[1]


def test_compute_market_signals_cache_key_uses_keys_when_provided():
    """compute_market_signals must key the cache on the sorted ontology
    keys (when provided) rather than the display name. Otherwise two
    callers with the same display name but different upstream keys
    collide in the cache and overwrite each other's results."""
    from services.hiring_signals_service import (
        _market_signals_cache,
        HiringSignalsService,
    )

    _market_signals_cache.clear()

    svc = HiringSignalsService.__new__(HiringSignalsService)
    svc._db = MagicMock()

    # Stub out _compute_market_signals_live so we don't hit the DB.
    def fake_live(role, ind, industry_keys=None):
        return {
            "activity": "no_data",
            "job_count_90d": 0,
            "employer_count": None,
            "fill_speed": None,
            "echo_keys": tuple(industry_keys or ()),
        }

    svc._compute_market_signals_live = fake_live  # type: ignore[assignment]

    # First call with two keys (sort order shouldn't matter).
    svc.compute_market_signals(
        target_role="r",
        target_industry="Tech",
        industry_keys=["software", "information"],
    )
    # Same call with keys reversed must hit the cache.
    svc.compute_market_signals(
        target_role="r",
        target_industry="Tech",
        industry_keys=["information", "software"],
    )
    # Cache key is sorted-joined; should be present exactly once.
    assert "information|software" in _market_signals_cache, (
        f"expected sorted cache key 'information|software'; got {list(_market_signals_cache.keys())!r}"
    )

    # Different keys → different cache entry.
    svc.compute_market_signals(
        target_role="r",
        target_industry="Tech",
        industry_keys=["finance"],
    )
    assert "finance" in _market_signals_cache
    # Two distinct entries now (the sorted-joined key + the single key).
    assert len(_market_signals_cache) >= 2
