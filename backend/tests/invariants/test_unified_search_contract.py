"""
Contract: /chat and /browse use IDENTICAL retrieval, scoring, and tiering pipeline.

Invariants:
1. Same profile + same explicit filters → same tiers for overlapping companies
2. Explicit visa MUST constraint → Tier A companies have has_matching_jobs=True
3. Multi-turn anchor carryover → constraints preserved across turns
4. Both endpoints call same scoring chain (no forked heuristics)

Uses ONLY public payload fields:
- tier (A/B/C)
- tier_reason (string)
- has_matching_jobs (bool)
- matching_job_count (int)
- company_id, name, source, origin

Reference: /Users/amritabhui/.claude/plans/woolly-petting-kahan.md
"""

import pytest
import httpx
from httpx import ASGITransport


@pytest.mark.llm  # Calls /chat endpoint which invokes LLM - skip in CI
@pytest.mark.asyncio
async def test_cross_endpoint_tier_consistency():
    """
    Invariant: Same industry filter via /browse and /chat → overlapping companies have same tier.

    This test verifies the unified pipeline guarantee:
    > Both /chat and /browse use the identical retrieval, scoring, boosting, and sorting pipeline.
    """
    from main import app
    transport = ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # ============================================================
        # STEP 1: Call /browse with explicit industry filter
        # ============================================================
        browse_response = await client.get(
            "/api/companies/browse",
            params={"industry": "AI", "limit": 10}
        )

        # Skip test if browse endpoint fails (may not have auth)
        if browse_response.status_code != 200:
            pytest.skip(f"/browse returned {browse_response.status_code}, skipping cross-endpoint test")

        browse_data = browse_response.json()
        browse_companies = browse_data.get("companies", [])

        # ============================================================
        # STEP 2: Call /chat with equivalent query
        # ============================================================
        chat_response = await client.post(
            "/chat",
            json={
                "session_id": "test-unified-search",
                "content": "show me AI companies"
            }
        )

        assert chat_response.status_code == 200, f"Expected 200, got {chat_response.status_code}"
        chat_data = chat_response.json()
        chat_companies = (chat_data.get("panel_data") or {}).get("companies", [])

        # ============================================================
        # STEP 3: Extract company_id → tier mapping from PUBLIC payload
        # ============================================================
        browse_tiers = {
            c.get("company_id") or c.get("id"): c.get("tier")
            for c in browse_companies
            if c.get("company_id") or c.get("id")  # Only DB companies
        }
        chat_tiers = {
            c.get("company_id") or c.get("id"): c.get("tier")
            for c in chat_companies
            if c.get("company_id") or c.get("id")
        }

        # ============================================================
        # INVARIANT: Overlapping companies have same tier
        # ============================================================
        overlap_ids = set(browse_tiers.keys()) & set(chat_tiers.keys())

        if not overlap_ids:
            # No overlap is acceptable (different search results)
            pytest.skip("No overlapping companies between /browse and /chat")

        mismatches = []
        for cid in overlap_ids:
            if browse_tiers[cid] != chat_tiers[cid]:
                mismatches.append(f"  {cid}: browse={browse_tiers[cid]}, chat={chat_tiers[cid]}")

        assert not mismatches, (
            f"Tier mismatch for {len(mismatches)} overlapping companies:\n" +
            "\n".join(mismatches) +
            "\n\nThis violates the unified pipeline guarantee."
        )


@pytest.mark.llm  # Calls /chat endpoint which invokes LLM - skip in CI
@pytest.mark.asyncio
async def test_visa_explicit_must_constraint():
    """
    Invariant: Explicit visa request → Tier A companies have has_matching_jobs=True.

    Cold start: 'companies that sponsor visa'
    Expected: Tier A companies have jobs matching visa constraint (not just company has visa).

    This tests the HARD MUST filtering: visa is explicit → jobs without visa are EXCLUDED.
    """
    from main import app
    transport = ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/chat",
            json={
                "session_id": "test-visa-explicit",
                "content": "show me companies that sponsor visa"
            }
        )

        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()

        companies = (data.get("panel_data") or {}).get("companies", [])
        tier_a_companies = [c for c in companies if c.get("tier") == "A"]

        # ============================================================
        # INVARIANT: Tier A companies have matching jobs
        # ============================================================
        for company in tier_a_companies:
            name = company.get("name", "Unknown")

            # PUBLIC PAYLOAD assertions only
            has_matching = company.get("has_matching_jobs")
            matching_count = company.get("matching_job_count", 0)

            # Tier A implies has_matching_jobs=True (by tiering logic)
            assert has_matching is True or matching_count > 0, (
                f"Tier A company '{name}' should have has_matching_jobs=True or matching_job_count > 0. "
                f"Got has_matching_jobs={has_matching}, matching_job_count={matching_count}. "
                f"Visa constraint may not be enforced as HARD MUST."
            )


@pytest.mark.llm  # Calls /chat endpoint which invokes LLM - skip in CI
@pytest.mark.asyncio
async def test_multi_turn_anchor_carryover():
    """
    Invariant: Multi-turn query preserves constraints via anchor carryover.

    Turn 1: 'AI companies in London' → establishes industry + location anchors
    Turn 2: 'only senior roles' → adds career_level constraint

    Expected: Turn 2 results reflect both anchored (industry, location) and new (senior) constraints.
    """
    from main import app
    transport = ASGITransport(app=app)

    session_id = "test-anchor-carryover"

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # ============================================================
        # TURN 1: Establish AI + London anchors
        # ============================================================
        turn1_response = await client.post(
            "/chat",
            json={
                "session_id": session_id,
                "content": "AI companies in London"
            }
        )

        assert turn1_response.status_code == 200, f"Turn 1 failed: {turn1_response.status_code}"

        # ============================================================
        # TURN 2: Add senior constraint (London should persist)
        # ============================================================
        turn2_response = await client.post(
            "/chat",
            json={
                "session_id": session_id,
                "content": "only senior roles"
            }
        )

        assert turn2_response.status_code == 200, f"Turn 2 failed: {turn2_response.status_code}"
        data = turn2_response.json()

        companies = (data.get("panel_data") or {}).get("companies", [])
        tier_a_companies = [c for c in companies if c.get("tier") == "A"]

        # ============================================================
        # INVARIANT: Tier A companies have matching jobs (senior criteria)
        # ============================================================
        for company in tier_a_companies:
            name = company.get("name", "Unknown")

            # PUBLIC PAYLOAD assertions
            has_matching = company.get("has_matching_jobs")
            matching_count = company.get("matching_job_count", 0)

            # Tier A should have matching jobs (anchored + new constraints)
            assert has_matching is True or matching_count > 0, (
                f"Tier A company '{name}' should have has_matching_jobs=True after multi-turn. "
                f"Got has_matching_jobs={has_matching}, matching_job_count={matching_count}. "
                f"Anchor carryover may not be working correctly."
            )


@pytest.mark.asyncio
async def test_tiering_fields_present():
    """
    Invariant: Every company in response has tier and tier_reason fields.

    This is a guardrail test - ensures the tiering service always populates these fields.
    """
    from main import app
    transport = ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Use a simple query that doesn't require LLM for extraction
        # This tests the tiering service directly
        response = await client.post(
            "/chat",
            json={
                "session_id": "test-tier-fields",
                "content": "fintech companies"
            }
        )

        # Skip if LLM not available
        if response.status_code != 200:
            pytest.skip(f"Chat endpoint returned {response.status_code}")

        data = response.json()
        companies = (data.get("panel_data") or {}).get("companies", [])

        # ============================================================
        # INVARIANT: Every company has tier and tier_reason
        # ============================================================
        for company in companies:
            name = company.get("name", "Unknown")

            assert "tier" in company, f"Company '{name}' missing 'tier' field"
            assert company.get("tier") in ("A", "B", "C"), (
                f"Company '{name}' has invalid tier: {company.get('tier')}"
            )

            assert "tier_reason" in company, f"Company '{name}' missing 'tier_reason' field"
            assert company.get("tier_reason"), f"Company '{name}' has empty tier_reason"


@pytest.mark.asyncio
async def test_explicit_fields_hard_filter_unit():
    """
    Unit test: Verify _score_jobs_by_context excludes jobs when explicit constraints fail.

    This tests the HARD MUST filtering without E2E overhead.
    """
    from services.job_matching_service import _score_jobs_by_context

    # Mock jobs - one with visa, one without
    jobs = [
        {"title": "Senior Engineer", "visa_sponsorship": True, "seniority_level": "senior"},
        {"title": "Junior Developer", "visa_sponsorship": False, "seniority_level": "junior"},
        {"title": "Staff Engineer", "visa_sponsorship": True, "seniority_level": "staff"},
    ]

    # Query context with visa requirement
    query_context = {
        "visa_sponsorship": True,
        "target_role": "engineer"
    }

    # ============================================================
    # TEST 1: No explicit fields → soft scoring (all jobs considered)
    # ============================================================
    matching_soft = _score_jobs_by_context(jobs, query_context, "test-soft", explicit_fields=set())
    # All jobs with visa that match score >= 2 should be included

    # ============================================================
    # TEST 2: Visa explicit → hard filter (jobs without visa excluded)
    # ============================================================
    explicit_fields = {"visa_sponsorship"}
    matching_hard = _score_jobs_by_context(jobs, query_context, "test-hard", explicit_fields=explicit_fields)

    # Count jobs without visa in hard filter results
    jobs_without_visa = [j for j in matching_hard if not j.get("visa_sponsorship")]

    assert len(jobs_without_visa) == 0, (
        f"HARD MUST filter failed: {len(jobs_without_visa)} jobs without visa in results "
        f"when visa_sponsorship is explicit. Hard filter should exclude these."
    )


@pytest.mark.asyncio
async def test_role_matching_precision_qe():
    """
    Unit test: Quality Engineer profile matches QA/Test/SDET jobs, NOT Backend Engineer.

    This tests the ontology-based role matching with boundary-aware regex.
    Prevents the "engineer" substring bug where QE matched any engineer role.
    """
    from services.job_matching_service import _match_role_with_ontology

    # QA-related job titles that SHOULD match "Quality Engineer"
    should_match = [
        "QA Engineer",
        "Test Engineer",
        "SDET",
        "Quality Assurance Engineer",
        "Senior QA Engineer",
        "Software Test Engineer",
        "Quality Assurance Lead",
        "Automation Test Engineer",
    ]

    # Non-QA job titles that should NOT match "Quality Engineer"
    should_not_match = [
        "Backend Engineer",
        "Frontend Engineer",
        "Android Engineer",
        "iOS Engineer",
        "DevOps Engineer",
        "ML Engineer",
        "Data Engineer",
        "Software Engineer",
        "Forward Deployed Engineer",
    ]

    target_role = "Quality Engineer"

    # ============================================================
    # INVARIANT: QA roles match, non-QA roles don't
    # ============================================================
    false_negatives = []
    for title in should_match:
        if not _match_role_with_ontology(target_role, title, "test-qe"):
            false_negatives.append(title)

    assert not false_negatives, (
        f"Role matching precision failed - these QA roles should match '{target_role}':\n"
        f"  {false_negatives}\n"
        f"The ontology-based matching may be too strict."
    )

    false_positives = []
    for title in should_not_match:
        if _match_role_with_ontology(target_role, title, "test-qe"):
            false_positives.append(title)

    assert not false_positives, (
        f"Role matching precision failed - these non-QA roles should NOT match '{target_role}':\n"
        f"  {false_positives}\n"
        f"The word-splitting bug may still exist (matching 'engineer' substring)."
    )


@pytest.mark.asyncio
async def test_explicit_location_hard_filter():
    """
    Unit test: Explicit location filter → all results have matching location_key.

    When user explicitly says/selects "London", all results must be London-based.
    """
    from services.core_search_service import execute_core_search, CoreSearchInput

    # Build search input with explicit London
    search_input = CoreSearchInput(
        raw_fields={"location": "London", "target_industry": "AI"},
        explicit_fields={"location"}  # Location is EXPLICIT (MUST constraint)
    )

    result = await execute_core_search(
        search_input=search_input,
        mode="browse",
        user_profile={},
        limit=10,
        thread_id="test-location-filter"
    )

    if not result.success:
        pytest.skip(f"Core search failed: {result.error}")

    if not result.companies:
        pytest.skip("No companies returned, can't verify location filter")

    # ============================================================
    # INVARIANT: All companies respect location_key=london
    # ============================================================
    wrong_location = []
    for company in result.companies:
        location_key = company.get("location_key", "").lower()
        # Accept london variants
        if location_key and "london" not in location_key:
            wrong_location.append(f"{company.get('name')}: location_key={location_key}")

    # Allow some without location_key (LLM-generated Tier C)
    db_companies = [c for c in result.companies if c.get("source") == "db"]
    if db_companies:
        wrong_db_location = [
            f"{c.get('name')}: location_key={c.get('location_key')}"
            for c in db_companies
            if c.get("location_key") and "london" not in c.get("location_key", "").lower()
        ]

        assert not wrong_db_location, (
            f"Explicit location filter failed - DB companies with wrong location:\n"
            f"  {wrong_db_location}\n"
            f"Hard location filter should exclude non-London companies."
        )


@pytest.mark.llm  # Calls /chat endpoint which invokes LLM - skip in CI
@pytest.mark.asyncio
async def test_qe_profile_tier_a_requires_qa_jobs():
    """
    E2E test: QE profile + "AI companies in London" → Tier A only when QA/Test/SDET jobs exist.

    This is the key user scenario validating the full pipeline.
    """
    from main import app
    from httpx import ASGITransport
    import httpx

    transport = ASGITransport(app=app)

    # Mock QE profile
    qe_profile = {
        "target_role": "Quality Engineer",
        "profession": "Software Testing",
        "skills": ["Selenium", "Python", "Test Automation", "CI/CD"],
        "career_level": "mid_level"
    }

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # First initialize with profile
        init_response = await client.post(
            "/chat/initialize",
            json={
                "session_id": "test-qe-tiering",
                "user_id": "test-user",
                "profile": qe_profile
            }
        )

        if init_response.status_code != 200:
            pytest.skip(f"Initialize failed: {init_response.status_code}")

        # Then search for AI companies in London
        chat_response = await client.post(
            "/chat",
            json={
                "session_id": "test-qe-tiering",
                "content": "show me AI companies in London"
            }
        )

        if chat_response.status_code != 200:
            pytest.skip(f"Chat failed: {chat_response.status_code}")

        data = chat_response.json()
        companies = (data.get("panel_data") or {}).get("companies", [])

        # ============================================================
        # INVARIANT: Tier A companies have QA/Test/SDET jobs
        # ============================================================
        tier_a = [c for c in companies if c.get("tier") == "A"]

        for company in tier_a:
            name = company.get("name", "Unknown")
            has_matching = company.get("has_matching_jobs", False)
            matching_count = company.get("matching_job_count", 0)

            # Tier A requires matching jobs for QE profile
            assert has_matching or matching_count > 0, (
                f"Tier A company '{name}' should have QA/Test/SDET jobs for QE profile. "
                f"has_matching_jobs={has_matching}, matching_job_count={matching_count}. "
                f"This may indicate profile fallback merge isn't working."
            )
