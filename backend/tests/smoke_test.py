"""Quick smoke test suite - verifies app works end-to-end."""
import pytest
import httpx
from httpx import ASGITransport


# ============================================================
# STEP 1: ONE-COMMAND SANITY
# ============================================================

@pytest.mark.asyncio
async def test_health_endpoint():
    """[1a] /health returns 200."""
    from main import app
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200, f"Health check failed: {response.status_code}"


@pytest.mark.llm
@pytest.mark.asyncio
async def test_chat_simple_prompt():
    """[1b] /chat returns 200 with non-empty response."""
    from main import app
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test", timeout=30.0) as client:
        response = await client.post("/chat", json={"session_id": "smoke-test", "content": "hello"})
        assert response.status_code == 200, f"Chat failed: {response.status_code}"
        data = response.json()
        has_response = bool(data.get("response") or data.get("message"))
        assert has_response, "Response body is empty"


@pytest.mark.asyncio
async def test_browse_no_500():
    """[1c] /api/companies/browse doesn't return 500."""
    from main import app
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/companies/browse", params={"limit": 5})
        assert response.status_code < 500, f"Browse returned 500 error"


# ============================================================
# STEP 2: CONTRACT SMOKE TESTS (A-D)
# ============================================================

@pytest.mark.asyncio
async def test_contract_A_chat_query_overrides_profile():
    """
    [A] /chat: query overrides profile (no silent profile hard filters).

    Profile: highly restrictive (startup + visa + English + min salary)
    Query: AI companies in London

    Expectation:
    - hard_filter_fields contains industry, location
    - Does NOT contain company_type, visa_sponsorship, working_language, min_salary
    - soft_preferences contains those preference fields
    - Returns companies (non-empty)
    """
    from services.search.core_search_service import execute_core_search, CoreSearchInput

    profile = {
        "target_industry": "artificial_intelligence",
        "target_location": "london",
        "target_company_type": "startup",
        "visa_sponsorship_required": True,
        "working_language_pref": "English",
        "min_salary_fulltime": 80000
    }

    search_input = CoreSearchInput(
        normalized_fields={"target_industry": "artificial_intelligence", "location": "london"},
        normalized_keys={"target_industry": "artificial_intelligence", "location": "london"},
        explicit_fields={"target_industry", "location"}
    )

    result = await execute_core_search(
        search_input=search_input,
        mode="chat",
        user_profile=profile,
        limit=10,
        thread_id="smoke-A"
    )

    assert result.success, f"Search failed: {result.error}"

    hard_filters = result.retrieval_metadata.get("hard_filter_fields", [])
    soft_prefs = result.retrieval_metadata.get("soft_preferences", {})

    # Verify hard_filter_fields
    assert "industry" in hard_filters or "target_industry" in hard_filters, f"industry not in hard_filters: {hard_filters}"
    assert "location" in hard_filters, f"location not in hard_filters: {hard_filters}"

    # Verify preference fields NOT in hard_filter_fields
    preference_fields = ["company_type", "visa_sponsorship", "working_language", "min_salary"]
    for field in preference_fields:
        assert field not in hard_filters, f"{field} should NOT be in hard_filter_fields: {hard_filters}"

    # Verify soft_preferences contains profile fields
    assert len(soft_prefs) > 0, "soft_preferences should not be empty with restrictive profile"

    # Verify results returned
    assert len(result.companies) > 0, "Should return companies"

    print(f"\n[A] PASS: hard_filter_fields={hard_filters}, soft_preferences={list(soft_prefs.keys())}, companies={len(result.companies)}")


@pytest.mark.asyncio
async def test_contract_B_explicit_preference_becomes_hard():
    """
    [B] /chat: explicit preference becomes hard when asked.

    Query: AI companies in London that sponsor visa

    Expectation:
    - hard_filter_fields or explicit_fields includes visa_sponsorship
    """
    from services.search.core_search_service import execute_core_search, CoreSearchInput

    search_input = CoreSearchInput(
        normalized_fields={
            "target_industry": "artificial_intelligence",
            "location": "london",
            "visa_sponsorship": True
        },
        normalized_keys={"target_industry": "artificial_intelligence", "location": "london"},
        explicit_fields={"target_industry", "location", "visa_sponsorship"}
    )

    result = await execute_core_search(
        search_input=search_input,
        mode="chat",
        user_profile={},
        limit=10,
        thread_id="smoke-B"
    )

    assert result.success, f"Search failed: {result.error}"

    explicit_fields = result.retrieval_metadata.get("explicit_fields", [])

    # Verify visa_sponsorship tracked as explicit
    assert "visa_sponsorship" in explicit_fields, f"visa_sponsorship should be in explicit_fields: {explicit_fields}"

    print(f"\n[B] PASS: explicit_fields={explicit_fields}, companies={len(result.companies)}")


@pytest.mark.asyncio
async def test_contract_C_browse_industry_only():
    """
    [C] /browse: industry-only (profile-driven discovery).

    Profile: target_industry=AI, no location

    Expectation:
    - hard_filter_fields includes industry
    - Results non-empty
    - Preference fields remain soft
    """
    from services.search.core_search_service import execute_core_search, CoreSearchInput

    profile = {"target_industry": "artificial_intelligence"}

    search_input = CoreSearchInput(
        normalized_fields={"target_industry": "artificial_intelligence"},
        normalized_keys={"target_industry": "artificial_intelligence"},
        explicit_fields=set()
    )

    result = await execute_core_search(
        search_input=search_input,
        mode="browse",
        user_profile=profile,
        limit=10,
        thread_id="smoke-C"
    )

    assert result.success, f"Search failed: {result.error}"

    hard_filters = result.retrieval_metadata.get("hard_filter_fields", [])

    # Verify industry is hard filter
    assert "industry" in hard_filters, f"industry should be in hard_filter_fields: {hard_filters}"

    # Verify location is NOT hard filter (not in profile)
    assert "location" not in hard_filters, f"location should NOT be in hard_filter_fields: {hard_filters}"

    # Verify results returned
    assert len(result.companies) > 0, "Should return companies for industry-only browse"

    print(f"\n[C] PASS: hard_filter_fields={hard_filters}, companies={len(result.companies)}")


@pytest.mark.asyncio
async def test_contract_D_browse_location_only():
    """
    [D] /browse: location-only.

    Profile: target_location=London, no industry

    Expectation:
    - hard_filter_fields includes location
    - Results non-empty
    - industry NOT in hard_filter_fields (no default Technology for browse)
    """
    from services.search.core_search_service import execute_core_search, CoreSearchInput

    profile = {"target_location": "london"}

    search_input = CoreSearchInput(
        normalized_fields={"location": "london"},
        normalized_keys={"location": "london"},
        explicit_fields=set()
    )

    result = await execute_core_search(
        search_input=search_input,
        mode="browse",
        user_profile=profile,
        limit=10,
        thread_id="smoke-D"
    )

    assert result.success, f"Search failed: {result.error}"

    hard_filters = result.retrieval_metadata.get("hard_filter_fields", [])

    # Verify location is hard filter
    assert "location" in hard_filters, f"location should be in hard_filter_fields: {hard_filters}"

    # Verify industry is NOT hard filter (shouldn't default to Technology in browse)
    assert "industry" not in hard_filters, f"industry should NOT be in hard_filter_fields for location-only browse: {hard_filters}"

    # Verify results returned
    assert len(result.companies) > 0, "Should return companies for location-only browse"

    print(f"\n[D] PASS: hard_filter_fields={hard_filters}, companies={len(result.companies)}")
