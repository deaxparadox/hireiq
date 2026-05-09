"""Audit fix #7 — cached_lmr_industries must be invalidated when the
user changes target_role or target_industry on the profile page.

Background — post_voice_tasks._generate_lmr writes the user's top
labor-market-relevant industries to user_profiles.cached_lmr_industries
after a voice session. The ranker reads that list and applies a small
boost to companies in those industries (LMR_INDUSTRY_BOOST). If the
user changes their target_role on the profile page, the cached list
becomes stale (it's based on the OLD role), and the ranker keeps
boosting the wrong industries until the user runs another voice
session.

This test pins the contract: when sync_profile_to_database updates
target_role or target_industry to a different value, the UPDATE
payload also nulls cached_lmr_industries. Cache repopulates on the
next voice session naturally.
"""

from unittest.mock import MagicMock, patch

import pytest

from utils.db_auth import DatabaseAuthManager


def _make_manager_with_existing_profile(existing_row):
    """Mock supabase where SELECT returns existing_row and UPDATE
    is observable via .update.call_args."""
    chain = MagicMock(name="chain")
    for method in ("select", "eq", "limit"):
        getattr(chain, method).return_value = chain
    chain.execute.return_value = MagicMock(data=[existing_row])

    update_chain = MagicMock(name="update_chain")
    update_chain.eq.return_value = update_chain
    update_chain.execute.return_value = MagicMock(data=[{"id": "row"}])
    chain.update.return_value = update_chain

    db = MagicMock(name="supabase")
    db.table.return_value = chain

    mgr = DatabaseAuthManager.__new__(DatabaseAuthManager)
    mgr.supabase = db
    return mgr, chain, update_chain


def _patch_split_profile(monkeypatch):
    """sync_profile_to_database calls split_profile from models.profile.
    Stub it out to return the input dict — we're testing the SQL layer."""
    monkeypatch.setattr(
        "models.profile.split_profile",
        lambda p: (None, None, None, p),
    )


@pytest.mark.asyncio
async def test_role_change_invalidates_cached_lmr(monkeypatch):
    """Changing target_role nulls cached_lmr_industries in the same UPDATE."""
    _patch_split_profile(monkeypatch)
    mgr, _chain, update_chain = _make_manager_with_existing_profile(
        {
            "user_id": "u-1",
            "target_role": "Data Scientist",
            "target_industry": "Fintech",
            "cached_lmr_industries": ["Software", "Fintech"],
        }
    )

    await mgr.upsert_user_profile(
        user_id="u-1",
        email="u@example.com",
        profile_data={"target_role": "Product Manager"},
    )

    update_payload = _chain.update.call_args.args[0]
    assert update_payload.get("target_role") == "Product Manager"
    assert update_payload.get("cached_lmr_industries") is None, (
        "role change must null cached_lmr_industries; got "
        f"{update_payload.get('cached_lmr_industries')!r}"
    )


@pytest.mark.asyncio
async def test_industry_change_invalidates_cached_lmr(monkeypatch):
    """Changing target_industry nulls cached_lmr_industries."""
    _patch_split_profile(monkeypatch)
    mgr, _chain, update_chain = _make_manager_with_existing_profile(
        {
            "user_id": "u-1",
            "target_role": "Data Scientist",
            "target_industry": "Fintech",
            "cached_lmr_industries": ["Fintech", "Banking"],
        }
    )

    await mgr.upsert_user_profile(
        user_id="u-1",
        email="u@example.com",
        profile_data={"target_industry": "Healthcare"},
    )

    update_payload = _chain.update.call_args.args[0]
    assert update_payload.get("target_industry") == "Healthcare"
    assert update_payload.get("cached_lmr_industries") is None


@pytest.mark.asyncio
async def test_unrelated_field_change_does_not_invalidate(monkeypatch):
    """Updating something else (e.g. resume_skills) leaves the cache
    alone — we only invalidate on inputs that change LMR derivation."""
    _patch_split_profile(monkeypatch)
    mgr, _chain, update_chain = _make_manager_with_existing_profile(
        {
            "user_id": "u-1",
            "target_role": "Data Scientist",
            "target_industry": "Fintech",
            "cached_lmr_industries": ["Fintech", "Banking"],
        }
    )

    await mgr.upsert_user_profile(
        user_id="u-1",
        email="u@example.com",
        profile_data={"resume_skills": ["python", "sql"]},
    )

    update_payload = _chain.update.call_args.args[0]
    # cached_lmr_industries key must NOT have been added.
    assert "cached_lmr_industries" not in update_payload, (
        "no LMR-related field changed; cache should remain untouched"
    )


@pytest.mark.asyncio
async def test_same_role_no_invalidation(monkeypatch):
    """Submitting the SAME target_role (e.g. user re-saves the form
    without editing) must NOT null the cache — only changes do."""
    _patch_split_profile(monkeypatch)
    mgr, _chain, update_chain = _make_manager_with_existing_profile(
        {
            "user_id": "u-1",
            "target_role": "Data Scientist",
            "target_industry": "Fintech",
            "cached_lmr_industries": ["Fintech", "Banking"],
        }
    )

    await mgr.upsert_user_profile(
        user_id="u-1",
        email="u@example.com",
        profile_data={"target_role": "Data Scientist"},  # unchanged
    )

    update_payload = _chain.update.call_args.args[0]
    assert "cached_lmr_industries" not in update_payload


@pytest.mark.asyncio
async def test_no_cache_means_no_invalidation_step(monkeypatch):
    """If cached_lmr_industries is already null, don't bother adding
    the redundant null to the UPDATE payload."""
    _patch_split_profile(monkeypatch)
    mgr, _chain, update_chain = _make_manager_with_existing_profile(
        {
            "user_id": "u-1",
            "target_role": "Data Scientist",
            "target_industry": "Fintech",
            "cached_lmr_industries": None,  # nothing to invalidate
        }
    )

    await mgr.upsert_user_profile(
        user_id="u-1",
        email="u@example.com",
        profile_data={"target_role": "Product Manager"},
    )

    update_payload = _chain.update.call_args.args[0]
    assert "cached_lmr_industries" not in update_payload
