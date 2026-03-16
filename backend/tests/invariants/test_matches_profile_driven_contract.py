"""
Contract: /api/companies/matches is profile-driven, DB-backed, strict, enriched.

SINGLE TEST covering all invariants:
1. AUTH_REQUIRED: Returns 401 if not authenticated
2. PROFILE_REQUIRED: Returns 400 if missing target_industry
3. PROFILE_DRIVEN: Filters derived from user profile
4. STRICT_INDUSTRY: strict_industry=True (no expansion)
5. DB_BACKED: All companies have company_id
6. TIER_AB: Companies are Tier A/B (C only if DB empty)
7. REQUEST_ID: Response includes request_id
8. ENRICHED: enriched=True and match_reasons not null
"""

import pytest
import httpx
from httpx import ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.mark.asyncio
async def test_matches_profile_driven_contract():
    """
    SINGLE CONTRACT TEST covering: unauth 401, missing-industry 400, happy-path 200.
    """
    from main import app
    transport = ASGITransport(app=app)
    client = httpx.AsyncClient(transport=transport, base_url="http://test")

    # ═══════════════════════════════════════════════════════════════════
    # CASE 1: Unauthenticated → 401 (middleware returns "error"; route would use "detail")
    # ═══════════════════════════════════════════════════════════════════
    with patch("routes.companies_routes.get_current_user") as mock_auth:
        mock_auth.return_value = None
        response = await client.get("/apiv1/api/companies/matches")
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
        body = response.json()
        msg = body.get("detail") or body.get("error") or ""
        assert "Authentication required" in msg

    # ═══════════════════════════════════════════════════════════════════
    # CASE 2: Missing target_industry → 400
    # ═══════════════════════════════════════════════════════════════════
    mock_user = MagicMock()
    mock_user.id = "user-123"
    mock_user.email = "test@example.com"

    profile_no_industry = {"target_location": "Amsterdam", "target_role": "Engineer"}

    with patch("routes.companies_routes.get_current_user") as mock_auth, \
         patch("routes.companies_routes.get_user_profile", new_callable=AsyncMock) as mock_profile:
        mock_auth.return_value = mock_user
        mock_profile.return_value = profile_no_industry
        response = await client.get("/apiv1/api/companies/matches")
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        assert "target_industry" in response.json().get("detail", "").lower()

    # ═══════════════════════════════════════════════════════════════════
    # CASE 3: Happy path → 200 with all invariants
    # ═══════════════════════════════════════════════════════════════════
    mock_profile_data = {
        "target_industry": "Medical Technology",
        "target_location": "Eindhoven",
        "target_company_type": "startup",
        "target_role": "Quality Engineer",
        "resume_skills": ["Python", "ISO 13485"],
    }

    mock_db_companies = [
        {
            "id": "550e8400-e29b-41d4-a716-446655440001",
            "name": "Onera Health",
            "industries": ["Medical Technology"],
            "location": "Eindhoven",
            "source": "db",
            "website": "https://onerahealth.com",
        },
    ]

    mock_tiered = [
        {
            **mock_db_companies[0],
            "company_id": mock_db_companies[0]["id"],
            "tier": "B",
            "is_verified": True,
        },
    ]

    mock_enriched = [
        {
            **mock_tiered[0],
            "match_reasons": ["Your QE expertise aligns with Onera's medical devices."],
            "positioning_advice": ["Highlight ISO 13485 experience."],
        },
    ]

    with patch("routes.companies_routes.get_current_user") as mock_auth, \
         patch("routes.companies_routes.get_user_profile", new_callable=AsyncMock) as mock_get_profile, \
         patch("graph.components.search.companies.search_companies", new_callable=AsyncMock) as mock_search, \
         patch("services.tiering.company_tiering_service.compute_company_tiers", new_callable=AsyncMock) as mock_tier, \
         patch("services.enrichment.company_enrichment_service.CompanyEnrichmentService.enrich_companies_for_browse", new_callable=AsyncMock) as mock_enrich:

        mock_auth.return_value = mock_user
        mock_get_profile.return_value = mock_profile_data
        mock_search.return_value = {"companies": mock_db_companies, "success": True}
        mock_tier.return_value = mock_tiered
        mock_enrich.return_value = mock_enriched

        response = await client.get("/apiv1/api/companies/matches?limit=10")

        # INVARIANT: 200 OK
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()

        # INVARIANT 7: request_id present
        assert "request_id" in data and data["request_id"], "Missing request_id"

        # INVARIANT 8: enriched=True
        assert data.get("enriched") is True, "enriched must be True"

        companies = data.get("companies", [])
        assert len(companies) > 0, "Should return at least one company"

        for company in companies:
            # INVARIANT 5: company_id present (DB-backed)
            assert company.get("company_id"), f"{company.get('name')} missing company_id"

            # INVARIANT 6: Tier A/B
            assert company.get("tier") in ("A", "B"), f"{company.get('name')} has tier {company.get('tier')}"

            # INVARIANT 8: match_reasons present
            assert company.get("match_reasons"), f"{company.get('name')} missing match_reasons"

        # INVARIANT 3-4: Verify search was called with profile industry + strict_industry
        mock_search.assert_called_once()
        search_context = mock_search.call_args[0][1]
        # NOTE: target_industry in search_context is now the NORMALIZED value from ontology
        # "Medical Technology" normalizes to "Digital Health & Telemedicine" (key=digital_health)
        # This is expected behavior - matches endpoint now uses ontology normalization like chat
        assert search_context.get("target_industry") == "Digital Health & Telemedicine"
        assert search_context.get("strict_industry") is True

        # INVARIANT: tier_distribution present
        assert "tier_distribution" in data

    # Cleanup async client
    await client.aclose()
