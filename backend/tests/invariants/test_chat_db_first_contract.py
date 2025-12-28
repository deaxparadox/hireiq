"""
Contract: /chat workflow is DB-first with optional Tier C supplement.

Invariants:
1. Response includes session_id or request_id
2. If any company has company_id → at least one must have source="db" and tier in {A,B}
3. Tier C companies NEVER have company_id (identity separation)
4. Ordering: once Tier C appears, no later A/B appears (Tier C starts at index k, all <k are A/B)
5. If no company has company_id: all must be Tier C (DB empty fallback)
"""

import pytest
import httpx
from httpx import ASGITransport


@pytest.mark.llm  # Calls /chat endpoint which invokes LLM - skip in CI
@pytest.mark.asyncio
async def test_chat_db_first_contract():
    """
    E2E test: /chat returns DB-backed companies first.

    Input: "Show me fintech companies in Amsterdam"
    Asserts all 5 invariants for DB-first behavior.
    """
    from main import app
    transport = ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/chat",
            json={
                "session_id": "test-db-first-contract",
                "content": "Show me fintech companies in Amsterdam"
            }
        )

        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()

        # ══════════════════════════════════════════════════════════════════════
        # INVARIANT 1: session_id or request_id present
        # ══════════════════════════════════════════════════════════════════════
        session_or_request_id = (
            data.get("request_id") or
            data.get("session_id") or
            (data.get("panel_data") or {}).get("request_id") or
            (data.get("response_metadata") or {}).get("request_id")
        )
        assert session_or_request_id, "Missing session_id/request_id in response"

        # Get companies from panel_data
        panel_data = data.get("panel_data") or {}
        companies = panel_data.get("companies", [])

        # Separate by identity (company_id) and tier
        db_companies = [c for c in companies if c.get("company_id")]
        tier_ab = [c for c in companies if c.get("tier") in ("A", "B")]
        tier_c = [c for c in companies if c.get("tier") == "C"]

        # ══════════════════════════════════════════════════════════════════════
        # INVARIANT 2: If any company has company_id → at least one is source="db", tier A/B
        # Guards against "company_id present but misclassified as llm/tier C"
        # ══════════════════════════════════════════════════════════════════════
        if db_companies:
            # At least one DB company must be correctly classified
            correctly_classified = [
                c for c in db_companies
                if c.get("source") == "db" and c.get("tier") in ("A", "B")
            ]
            assert correctly_classified, (
                f"company_id present in {len(db_companies)} companies but none have "
                f"source='db' AND tier in {{A,B}}. Tiering drift detected."
            )

            # All DB companies must be correctly classified (stricter)
            for company in db_companies:
                assert company.get("source") == "db", \
                    f"{company.get('name')} has company_id but source='{company.get('source')}' (expected 'db')"
                assert company.get("tier") in ("A", "B"), \
                    f"{company.get('name')} has company_id but tier='{company.get('tier')}' (expected A/B)"

        # ══════════════════════════════════════════════════════════════════════
        # INVARIANT 3: Tier C companies NEVER have company_id (identity separation)
        # Prevents accidental mixed identity
        # ══════════════════════════════════════════════════════════════════════
        for company in tier_c:
            assert not company.get("company_id"), \
                f"Tier C company '{company.get('name')}' has company_id={company.get('company_id')} (should be None)"
            assert company.get("source") == "llm", \
                f"Tier C company '{company.get('name')}' has source='{company.get('source')}' (expected 'llm')"

        # ══════════════════════════════════════════════════════════════════════
        # INVARIANT 4: Ordering - Tier C starts at index k, all indices < k are A/B
        # Once Tier C appears, no later A/B appears
        # ══════════════════════════════════════════════════════════════════════
        tier_c_start_index = None
        for i, company in enumerate(companies):
            tier = company.get("tier")
            if tier == "C" and tier_c_start_index is None:
                tier_c_start_index = i
            elif tier in ("A", "B") and tier_c_start_index is not None:
                assert False, (
                    f"Tier {tier} company '{company.get('name')}' at index {i} appears "
                    f"after Tier C started at index {tier_c_start_index}"
                )

        # Verify all companies before tier_c_start_index are Tier A/B
        if tier_c_start_index is not None:
            for i in range(tier_c_start_index):
                tier = companies[i].get("tier")
                assert tier in ("A", "B"), \
                    f"Company at index {i} (before Tier C start) has tier='{tier}' (expected A/B)"

        # ══════════════════════════════════════════════════════════════════════
        # INVARIANT 5: If no company has company_id → all must be Tier C
        # DB empty fallback
        # ══════════════════════════════════════════════════════════════════════
        if not db_companies and companies:
            for company in companies:
                assert company.get("tier") == "C", \
                    f"No DB companies but '{company.get('name')}' is tier='{company.get('tier')}' (expected C)"
                assert company.get("source") == "llm", \
                    f"No DB companies but '{company.get('name')}' has source='{company.get('source')}' (expected llm)"

        # ══════════════════════════════════════════════════════════════════════
        # Summary logging
        # ══════════════════════════════════════════════════════════════════════
        tier_a_count = sum(1 for c in companies if c.get("tier") == "A")
        tier_b_count = sum(1 for c in companies if c.get("tier") == "B")
        tier_c_count = sum(1 for c in companies if c.get("tier") == "C")
        print(f"\n✅ Contract validated for {len(companies)} companies:")
        print(f"   Tier A: {tier_a_count}, Tier B: {tier_b_count}, Tier C: {tier_c_count}")
        print(f"   DB-backed (company_id): {len(db_companies)}")
        if tier_c_start_index is not None:
            print(f"   Tier C starts at index: {tier_c_start_index}")
        else:
            print(f"   No Tier C companies (all DB-backed)")
