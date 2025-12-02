import pytest
from graph.nodes.normalization import normalize_fields


async def _run_normalization(extracted_fields=None, raw_extractions=None):
    # Use a plain dict as state – normalization only uses .get and item assignment
    state = {
        "thread_id": "norm-smoke",
        "extracted_fields": extracted_fields or {},
        "raw_extractions": raw_extractions or [],
        "active_context": {},
    }
    return await normalize_fields(state)


@pytest.mark.asyncio
async def test_01_industry_location_basic():
    """
    Basic: fintech + amsterdam should produce non-empty normalized_fields
    with industry + location set to something.
    """
    state = await _run_normalization(
        extracted_fields={
            "target_industry": "fintech",
            "location": "amsterdam",
        }
    )

    nf = state.get("normalized_fields", {})
    assert nf, "normalized_fields is empty"
    assert nf.get("target_industry"), "target_industry not normalized"
    assert nf.get("location"), "location not normalized"


@pytest.mark.asyncio
async def test_02_skills_normalization():
    """
    Skills: js, py should be normalized to proper skill names.
    """
    state = await _run_normalization(
        extracted_fields={
            "skills": "js, py",
        }
    )

    nf = state.get("normalized_fields", {})
    skills = nf.get("skills")
    assert skills, "skills not normalized"
    assert isinstance(skills, list), "skills should be a list after normalization"
    assert any("JavaScript" in s for s in skills), "JavaScript not detected in skills"
    assert any("Python" in s for s in skills), "Python not detected in skills"


@pytest.mark.asyncio
async def test_03_company_type_enum():
    """
    Company type: "start-up" should normalize to a standard type (e.g. 'startup').
    """
    state = await _run_normalization(
        extracted_fields={
            "target_company_type": "start-up",
        }
    )

    nf = state.get("normalized_fields", {})
    ctype = nf.get("target_company_type")
    assert ctype, "target_company_type not normalized"
    assert ctype in {
        "startup",
        "start-up",
        "scaleup",
        "mid-size",
        "enterprise",
        "public",
        "private",
    }, f"Unexpected company type normalization: {ctype}"


@pytest.mark.asyncio
async def test_04_raw_extractions_phase0():
    """
    Phase 0: raw_extractions→normalized_fields should work even if extracted_fields is empty.
    """
    state = await _run_normalization(
        extracted_fields={},  # legacy path empty
        raw_extractions=[
            {
                "term": "fintech",
                "type_hint": "industry",
                "field_hint": "target",
                "detection_method": "test_smoke",
                "confidence": 0.9,
            }
        ],
    )

    nf = state.get("normalized_fields", {})
    assert nf, "normalized_fields is empty for raw_extractions"
    assert nf.get("target_industry"), "target_industry not created from raw_extractions"
