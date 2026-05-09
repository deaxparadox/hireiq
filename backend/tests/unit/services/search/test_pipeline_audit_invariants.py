"""Audit Part 8: pipeline_audit invariants.

Two checks the original audit flagged as missing in pipeline_audit
infrastructure. Implemented here as plain pytest unit tests rather
than scripted diagnostics, because the assertions are about pipeline
behaviour and belong in the regression suite.

Check 1 — double-normalization stability
   browse_service.py:221 builds a NormalizedContext, then passes it
   into CoreSearchInput. Inside _execute_core_search_impl the
   `search_input.normalized_fields is None` branch fires (browse
   doesn't pre-fill that field today), so L1 normalize runs again at
   line 215. The second run's result OVERWRITES the first's
   normalized_context. This is wasteful but the audit also flagged it
   as a correctness risk if the two runs ever produced different
   output. These tests pin the invariant: with identical inputs, two
   independent calls to normalize() produce identical
   NormalizedContext objects.

Check 2 — profile-fallback asymmetry
   chat passes use_profile_fallback=False explicitly; browse uses the
   default True. The audit flagged this as intentional but
   undocumented. These tests pin the asymmetry as the intended
   behaviour: with profile fields set and raw_fields empty, fallback=True
   populates the role/industry FROM the profile while fallback=False
   leaves them unset. A regression that silently flips either default
   would break the chat-vs-browse contract.
"""

import pytest

from services.search.normalized_context import FieldSource
from services.search.normalizer import normalize as l1_normalize


PROFILE = {
    "target_role": "Mechanical Engineer",
    "target_industry": "Manufacturing",
    "target_location": "Netherlands",
    "resume_skills": ["CAD", "SolidWorks"],
    "working_language_pref": "English",
}


# ---------------------------------------------------------------------------
# Check 1: double-normalization stability
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_normalize_browse_is_idempotent_under_double_call():
    """Browse runs L1 twice (browse_service:221 then core_search_service:212).
    The two outputs must agree on the core fields."""
    raw_fields = {
        "target_role": "data scientist",
        "target_industry": "fintech",
        "target_location": "Amsterdam",
    }

    first = await l1_normalize(
        mode="browse",
        raw_fields=raw_fields,
        user_profile=PROFILE,
        explicit_fields={"target_role", "target_industry", "target_location"},
        thread_id="t1",
        use_profile_fallback=True,
    )
    second = await l1_normalize(
        mode="browse",
        raw_fields=raw_fields,
        user_profile=PROFILE,
        explicit_fields={"target_role", "target_industry", "target_location"},
        thread_id="t2",
        use_profile_fallback=True,
    )

    # Core fields must be identical across the two runs.
    assert first.role.value == second.role.value
    assert first.role.source == second.role.source
    assert first.industry.value == second.industry.value
    assert first.industry.source == second.industry.source
    assert first.location.value == second.location.value
    assert first.location.source == second.location.source

    # Raw user terms must also match (they feed ILIKE clauses downstream).
    assert first.raw_role == second.raw_role
    assert first.raw_industry == second.raw_industry
    assert first.raw_location == second.raw_location

    # Explicit-fields contract is the same on both runs.
    assert first.explicit_fields == second.explicit_fields


@pytest.mark.asyncio
async def test_normalize_chat_is_idempotent_under_double_call():
    """Chat runs L1 only once today, but the same idempotency invariant
    should hold so that a future caller adding a second normalize() call
    doesn't silently change behaviour."""
    raw_fields = {
        "target_role": "product manager",
        "target_industry": "fintech",
        "target_location": "Amsterdam",
    }

    first = await l1_normalize(
        mode="chat",
        raw_fields=raw_fields,
        user_profile=PROFILE,
        explicit_fields={"target_role", "target_industry", "target_location"},
        thread_id="t1",
        use_profile_fallback=False,  # chat default
    )
    second = await l1_normalize(
        mode="chat",
        raw_fields=raw_fields,
        user_profile=PROFILE,
        explicit_fields={"target_role", "target_industry", "target_location"},
        thread_id="t2",
        use_profile_fallback=False,
    )

    assert first.role.value == second.role.value
    assert first.industry.value == second.industry.value
    assert first.location.value == second.location.value


# ---------------------------------------------------------------------------
# Check 2: profile-fallback asymmetry
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_profile_fallback_true_populates_from_profile():
    """With raw_fields empty and use_profile_fallback=True (browse
    default), the profile's target_role and target_industry must end
    up in the NormalizedContext, sourced as PROFILE."""
    ctx = await l1_normalize(
        mode="browse",
        raw_fields={},  # nothing from the UI
        user_profile=PROFILE,
        explicit_fields=set(),  # no UI filters either
        thread_id="t",
        use_profile_fallback=True,
    )

    assert ctx.role.is_set, "profile fallback should populate role from profile"
    assert ctx.role.source == FieldSource.PROFILE
    assert ctx.industry.is_set, "profile fallback should populate industry from profile"
    assert ctx.industry.source == FieldSource.PROFILE


@pytest.mark.asyncio
async def test_profile_fallback_false_leaves_profile_fields_unset():
    """With raw_fields empty and use_profile_fallback=False (chat
    explicit), the profile must NOT be merged in. The audit calls this
    intentional — chat relies on Gemini extracting only what the user
    actually said."""
    ctx = await l1_normalize(
        mode="chat",
        raw_fields={},
        user_profile=PROFILE,
        explicit_fields=set(),
        thread_id="t",
        use_profile_fallback=False,
    )

    # Without fallback, profile-derived fields should not surface.
    # (None / NONE source are both acceptable "unset" representations.)
    if ctx.role.is_set:
        assert ctx.role.source != FieldSource.PROFILE, (
            "use_profile_fallback=False should not merge profile.target_role"
        )
    if ctx.industry.is_set:
        assert ctx.industry.source != FieldSource.PROFILE


@pytest.mark.asyncio
async def test_profile_fallback_default_is_true():
    """Audit Part 5: chat passes use_profile_fallback=False explicitly;
    browse uses the default. If the default flipped to False, browse
    would silently lose profile personalization."""
    import inspect

    sig = inspect.signature(l1_normalize)
    default = sig.parameters["use_profile_fallback"].default
    assert default is True, (
        "use_profile_fallback default must be True so browse keeps "
        "profile-driven fallback. Audit Part 5 documents the asymmetry: "
        "chat passes False explicitly, browse uses the default."
    )
