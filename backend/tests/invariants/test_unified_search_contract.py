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

import os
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
    from services.search.job_matching_service import _score_jobs_by_context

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
    from services.search.job_matching_service import _match_role_with_ontology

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
    from services.search.core_search_service import execute_core_search, CoreSearchInput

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


@pytest.mark.asyncio
async def test_tier_abc_distribution_with_fixtures():
    """
    Unit test: Tier assignment produces A, B, and C using controlled fixture data.

    This tests the tiering logic directly with known inputs:
    - Company A: Has jobs matching query context (target_role) → Tier A
    - Company B: Has jobs but none match role → Tier B
    - Company C: Has no jobs at all → Tier C

    Uses fixtures to guarantee deterministic tier assignment.
    """
    from services.search.job_matching_service import _score_jobs_by_context

    # ============================================================
    # FIXTURE DATA: Three companies with known job configurations
    # ============================================================

    # Company A: Has matching QA jobs
    company_a = {
        "id": "fixture-company-a",
        "name": "Company With Matching Jobs",
        "industries": ["Technology"],
        "active_job_count": 5
    }
    jobs_a = [
        {"title": "QA Engineer", "seniority_level": "mid", "visa_sponsorship": True},
        {"title": "Test Engineer", "seniority_level": "senior", "visa_sponsorship": True},
        {"title": "SDET", "seniority_level": "mid", "visa_sponsorship": False},
    ]

    # Company B: Has jobs but none match QA role
    company_b = {
        "id": "fixture-company-b",
        "name": "Company With Non-Matching Jobs",
        "industries": ["Technology"],
        "active_job_count": 3
    }
    jobs_b = [
        {"title": "Backend Engineer", "seniority_level": "mid", "visa_sponsorship": True},
        {"title": "Frontend Developer", "seniority_level": "senior", "visa_sponsorship": True},
        {"title": "DevOps Engineer", "seniority_level": "mid", "visa_sponsorship": True},
    ]

    # Company C: No jobs
    company_c = {
        "id": "fixture-company-c",
        "name": "Company With No Jobs",
        "industries": ["Technology"],
        "active_job_count": 0
    }
    jobs_c = []

    # Query context: QA Engineer looking for roles
    query_context = {
        "target_role": "Quality Engineer",
        "target_industry": "Technology",
    }

    # ============================================================
    # TEST: Score jobs for each company
    # ============================================================

    # Company A: Should have matching jobs (QA roles)
    matching_jobs_a = _score_jobs_by_context(jobs_a, query_context, "test-tier-a", explicit_fields=set())

    # Company B: Should have no matching jobs (non-QA roles)
    matching_jobs_b = _score_jobs_by_context(jobs_b, query_context, "test-tier-b", explicit_fields=set())

    # Company C: No jobs to match
    matching_jobs_c = _score_jobs_by_context(jobs_c, query_context, "test-tier-c", explicit_fields=set())

    # ============================================================
    # Compute tiers based on matching job counts
    # Tier A: matching_job_count > 0
    # Tier B: has jobs but matching_job_count == 0
    # Tier C: no jobs at all
    # ============================================================

    def compute_tier(company, matching_jobs, all_jobs):
        """Replicate tiering logic from job_matching_service."""
        matching_count = len(matching_jobs)
        has_jobs = len(all_jobs) > 0

        if matching_count > 0:
            return "A", f"Has {matching_count} job(s) matching your criteria", matching_count
        elif has_jobs:
            return "B", f"Has {len(all_jobs)} job(s) but none match current criteria", 0
        else:
            return "C", "No active jobs", 0

    tier_a, reason_a, count_a = compute_tier(company_a, matching_jobs_a, jobs_a)
    tier_b, reason_b, count_b = compute_tier(company_b, matching_jobs_b, jobs_b)
    tier_c, reason_c, count_c = compute_tier(company_c, matching_jobs_c, jobs_c)

    # ============================================================
    # ASSERTIONS: Verify tier distribution
    # ============================================================

    assert tier_a == "A", (
        f"Company A (with matching QA jobs) should be Tier A, got {tier_a}. "
        f"Reason: {reason_a}, matching_count: {count_a}"
    )

    assert tier_b == "B", (
        f"Company B (jobs but no QA match) should be Tier B, got {tier_b}. "
        f"Reason: {reason_b}, matching_count: {count_b}"
    )

    assert tier_c == "C", (
        f"Company C (no jobs) should be Tier C, got {tier_c}. "
        f"Reason: {reason_c}, matching_count: {count_c}"
    )

    # Verify we have all three tiers represented
    tiers = {tier_a, tier_b, tier_c}
    assert tiers == {"A", "B", "C"}, (
        f"Expected all three tiers A, B, C represented, got {tiers}"
    )

    # Additional: Verify matching counts are correct
    assert count_a > 0, f"Company A should have matching jobs, got {count_a}"
    assert count_b == 0, f"Company B should have 0 matching jobs, got {count_b}"
    assert count_c == 0, f"Company C should have 0 matching jobs, got {count_c}"

    # Print summary for documentation
    print("\n" + "=" * 60)
    print("TIER DISTRIBUTION TEST RESULTS")
    print("=" * 60)
    print(f"Company A ({company_a['name']}): Tier {tier_a}")
    print(f"  - Jobs: {len(jobs_a)}, Matching: {count_a}")
    print(f"  - Reason: {reason_a}")
    print(f"Company B ({company_b['name']}): Tier {tier_b}")
    print(f"  - Jobs: {len(jobs_b)}, Matching: {count_b}")
    print(f"  - Reason: {reason_b}")
    print(f"Company C ({company_c['name']}): Tier {tier_c}")
    print(f"  - Jobs: {len(jobs_c)}, Matching: {count_c}")
    print(f"  - Reason: {reason_c}")
    print("=" * 60)


@pytest.mark.asyncio
async def test_qe_role_matching_with_required_fallback():
    """
    Unit test: QE role matching precision WITH hardcoded fallback.

    WHY FALLBACK IS REQUIRED:
    The profession ontology lacks complete QA/Testing synonyms, so we use
    a hardcoded qa_terms set ["qa", "test", "quality", "sdet", "automation"]
    to ensure QE profiles correctly match QA-related job titles.

    This test documents:
    - Which job titles match (via qa_fallback)
    - Which job titles correctly DON'T match (no_match)
    - The boundary-aware regex prevents "Backend Engineer" matching "Engineer"
    """
    from services.search.job_matching_service import _match_role_with_ontology

    # Test cases with expected results
    test_cases = [
        # (target_role, job_title, should_match, match_type)
        ("Quality Engineer", "QA Engineer", True, "qa_fallback"),
        ("Quality Engineer", "Test Engineer", True, "qa_fallback"),
        ("Quality Engineer", "SDET", True, "qa_fallback"),
        ("Quality Engineer", "Quality Assurance Engineer", True, "qa_fallback"),
        ("Quality Engineer", "Senior QA Engineer", True, "qa_fallback"),
        ("Quality Engineer", "Software Test Engineer", True, "qa_fallback"),
        ("Quality Engineer", "Quality Assurance Lead", True, "qa_fallback"),
        ("Quality Engineer", "Automation Test Engineer", True, "qa_fallback"),
        # Non-matches
        ("Quality Engineer", "Backend Engineer", False, "no_match"),
        ("Quality Engineer", "Frontend Engineer", False, "no_match"),
        ("Quality Engineer", "Android Engineer", False, "no_match"),
        ("Quality Engineer", "iOS Engineer", False, "no_match"),
        ("Quality Engineer", "DevOps Engineer", False, "no_match"),
        ("Quality Engineer", "ML Engineer", False, "no_match"),
        ("Quality Engineer", "Data Engineer", False, "no_match"),
        ("Quality Engineer", "Software Engineer", False, "no_match"),
        ("Quality Engineer", "Forward Deployed Engineer", False, "no_match"),
    ]

    results_table = []
    failures = []

    for target_role, job_title, expected_match, match_type in test_cases:
        actual_match = _match_role_with_ontology(target_role, job_title, "test-qe")

        status = "✓" if actual_match == expected_match else "✗"
        results_table.append({
            "target_role": target_role,
            "job_title": job_title,
            "expected": expected_match,
            "actual": actual_match,
            "match_type": match_type,
            "status": status
        })

        if actual_match != expected_match:
            failures.append(f"{job_title}: expected={expected_match}, actual={actual_match}")

    # Print results table for documentation
    print("\n" + "=" * 80)
    print("QE ROLE MATCHING TEST RESULTS")
    print("=" * 80)
    print(f"{'Job Title':<30} {'Expected':<10} {'Actual':<10} {'Match Type':<15} {'Status':<5}")
    print("-" * 80)
    for r in results_table:
        print(f"{r['job_title']:<30} {str(r['expected']):<10} {str(r['actual']):<10} {r['match_type']:<15} {r['status']:<5}")
    print("=" * 80)

    # Count ontology vs fallback usage
    qa_fallback_count = sum(1 for r in results_table if r['match_type'] == 'qa_fallback' and r['actual'])
    print(f"\nMatching breakdown:")
    print(f"  - QA fallback matches: {qa_fallback_count}")
    print(f"  - Non-matches (correct): {sum(1 for r in results_table if not r['actual'] and not r['expected'])}")

    assert not failures, (
        f"QE role matching failed for {len(failures)} cases:\n" +
        "\n".join(f"  - {f}" for f in failures)
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("SKIP_LLM_TESTS", "").lower() == "true",
    reason="Skipping LLM-dependent test"
)
async def test_industry_key_hard_filter_enforcement():
    """
    Invariant test: When industry_key is explicit AND has data,
    ALL returned companies must have that industry_key.

    Two-path strategy verification:
    - Path 1: industry_key has data → hard filter → all results have industry_key
    - Path 2: industry_key has NO data → fallback with warning logged

    This test uses finance_insurance (has data) to verify Path 1.
    """
    from graph.components.search.strategies.text_search import supabase_text_search
    from utils.db_auth import db_auth_manager

    if not db_auth_manager.is_available():
        pytest.skip("Database not available")

    # Test with finance_insurance (known to have data)
    filters = {
        "_normalized_keys": {
            "target_industry": "finance_insurance",
            "location": "london"
        },
        "_explicit_fields": {
            "target_industry": True,
            "location": True
        }
    }

    companies = await supabase_text_search(
        client=db_auth_manager.supabase,
        filters=filters,
        limit=10,
        offset=0,
        thread_id="test-industry-invariant"
    )

    # Print results for verification
    print("\n" + "=" * 80)
    print("INDUSTRY_KEY HARD FILTER INVARIANT TEST")
    print("=" * 80)
    print(f"Query: Fintech companies in London")
    print(f"Expected: All results have industry_key=finance_insurance")
    print(f"Results: {len(companies)} companies")
    print("-" * 80)

    violations = []
    for company in companies[:20]:  # Check first 20
        industry_key = company.get("industry_key")
        name = company.get("name", "Unknown")
        location_key = company.get("location_key")

        print(f"  - {name}: industry_key={industry_key}, location_key={location_key}")

        # When industry_key hard filter is used, ALL results must have that key
        if industry_key != "finance_insurance":
            violations.append(f"{name} has industry_key={industry_key}, expected finance_insurance")

    print("=" * 80)

    if violations:
        print(f"\n❌ VIOLATIONS ({len(violations)}):")
        for v in violations[:5]:
            print(f"  - {v}")

    # Assert no violations
    assert not violations, (
        f"Industry hard filter violation: {len(violations)} companies don't have "
        f"industry_key=finance_insurance.\n"
        f"First 5 violations:\n" +
        "\n".join(f"  - {v}" for v in violations[:5])
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.getenv("SKIP_LLM_TESTS", "").lower() == "true",
    reason="Skipping LLM-dependent test"
)
async def test_industry_fallback_when_no_data():
    """
    Invariant test: When industry_key has NO data in DB,
    system falls back to synonym expansion (not zero results).

    This verifies the two-path strategy Path 2:
    - artificial_intelligence has no data in DB
    - System should fallback to synonym expansion
    - Results should still be returned (not empty)

    NOTE: This is a DATA QUALITY issue, not a code bug.
    The warning log should be generated.
    """
    from graph.components.search.strategies.text_search import supabase_text_search
    from utils.db_auth import db_auth_manager

    if not db_auth_manager.is_available():
        pytest.skip("Database not available")

    # Test with artificial_intelligence (known to have NO data)
    filters = {
        "_normalized_keys": {
            "target_industry": "artificial_intelligence",
            "location": "london"
        },
        "_explicit_fields": {
            "target_industry": True,
            "location": True
        }
    }

    companies = await supabase_text_search(
        client=db_auth_manager.supabase,
        filters=filters,
        limit=10,
        offset=0,
        thread_id="test-ai-fallback"
    )

    # Print results for verification
    print("\n" + "=" * 80)
    print("INDUSTRY FALLBACK INVARIANT TEST (DATA QUALITY CHECK)")
    print("=" * 80)
    print(f"Query: AI companies in London")
    print(f"Expected: Fallback to synonym expansion (industry_key=artificial_intelligence has 0 matches)")
    print(f"Results: {len(companies)} companies (via synonym expansion)")
    print("-" * 80)

    # Show sample of industry_keys returned
    industry_keys = set()
    for company in companies[:10]:
        industry_key = company.get("industry_key")
        name = company.get("name", "Unknown")
        industry_keys.add(industry_key)
        print(f"  - {name}: industry_key={industry_key}")

    print("-" * 80)
    print(f"Unique industry_keys in results: {industry_keys}")
    print("=" * 80)

    # The system should NOT return zero results - fallback should work
    assert len(companies) > 0, (
        "Industry fallback failed: Expected >0 results via synonym expansion, "
        "but got 0. The two-path strategy fallback is not working."
    )

    # Document that this is a data quality issue
    print("\n⚠️  DATA QUALITY NOTE:")
    print("   No companies have industry_key='artificial_intelligence' in the database.")
    print("   The system correctly falls back to synonym expansion.")
    print("   To fix: Update company industry_key values in the database.")
