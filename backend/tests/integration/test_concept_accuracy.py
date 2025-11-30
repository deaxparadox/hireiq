# backend/tests/integration/test_concept_accuracy.py
"""
Concept Accuracy Test Suite

This test suite validates that search results match the user's actual intent,
not just the ontology's canonical form. It catches "concept drift" where
searches for specific terms (e.g., "semiconductor") return overly-broad
results (e.g., computer hardware companies).

Key Test Cases:
1. Semiconductor search → Returns chip PRODUCERS (Intel, NVIDIA), not USERS (Dell, Lenovo)
2. AI search → Returns AI COMPANIES (OpenAI, Anthropic), not AI USERS (Salesforce, Adobe)
3. Fintech search → Returns FINTECH companies (Stripe, Plaid), not traditional BANKS (Chase, Wells Fargo)
4. EV search → Returns EV MANUFACTURERS (Tesla, Rivian), not car DEALERS

Created: 2025-11-30
Purpose: Automated regression testing for the Dell-for-semiconductor bug class
"""

import pytest
import logging
from typing import Dict, List, Any, Set
from graph.nodes.search.processing.intent_filter import (
    filter_by_intent,
    verify_company_intent,
    calculate_concept_match_rate,
    KNOWN_PRODUCERS,
)

logger = logging.getLogger(__name__)


# ============================================================================
# TEST DATA: Known PRODUCERS vs USERS for each industry
# ============================================================================

CONCEPT_TEST_CASES = {
    "semiconductor": {
        "description": "Semiconductor chip design and manufacturing",
        "expected_producers": [
            "TSMC", "Intel", "NVIDIA", "AMD", "Qualcomm", "Broadcom",
            "Micron", "Texas Instruments", "Samsung Semiconductor",
            "Infineon", "NXP", "STMicroelectronics", "Analog Devices",
            "Marvell", "ON Semiconductor", "Skyworks", "Microchip"
        ],
        "expected_users": [
            "Dell", "Lenovo", "HP", "Cisco", "Apple", "Microsoft",
            "Amazon", "Google", "Facebook", "Meta"
        ],
        "canonical_form": "Computer & Electronic Product Manufacturing",
    },
    "AI": {
        "description": "Artificial Intelligence as primary business",
        "expected_producers": [
            "OpenAI", "Anthropic", "DeepMind", "Google DeepMind",
            "Hugging Face", "Cohere", "Stability AI", "Mistral",
            "Inflection", "Character.AI", "Midjourney"
        ],
        "expected_users": [
            "Salesforce", "Adobe", "SAP", "Oracle", "IBM",
            "Accenture", "Infosys", "TCS", "Wipro"
        ],
        "canonical_form": "Information",
    },
    "fintech": {
        "description": "Financial technology as primary business",
        "expected_producers": [
            "Stripe", "Adyen", "Plaid", "Revolut", "Nubank",
            "Square", "Block", "PayPal", "Klarna", "Affirm",
            "Checkout.com", "Brex", "Ramp", "Chime"
        ],
        "expected_users": [
            "Chase", "JPMorgan", "Wells Fargo", "Bank of America",
            "Citibank", "ING", "ABN AMRO", "Deutsche Bank", "HSBC"
        ],
        "canonical_form": "Finance and Insurance",
    },
}


# ============================================================================
# UNIT TESTS: Intent Filter Functions
# ============================================================================

class TestIntentFilterFunctions:
    """Test the intent_filter.py functions directly"""

    @pytest.mark.asyncio
    async def test_verify_semiconductor_producer(self):
        """Verify that Intel is correctly identified as a semiconductor producer"""
        company = {
            "name": "Intel Corporation",
            "description": "Intel designs and manufactures semiconductor chips",
            "industry": "Semiconductors"
        }

        should_include, match_type, confidence = await verify_company_intent(
            company=company,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="test"
        )

        assert should_include is True, "Intel should be included for semiconductor search"
        assert match_type == "producer", f"Intel should be a producer, got {match_type}"
        assert confidence > 0.8, f"Confidence should be high, got {confidence}"

    @pytest.mark.asyncio
    async def test_verify_semiconductor_user(self):
        """Verify that Dell is correctly identified as a semiconductor USER (should be filtered)"""
        company = {
            "name": "Dell Technologies",
            "description": "Dell makes computers and enterprise IT solutions",
            "industry": "Computer Hardware"
        }

        should_include, match_type, confidence = await verify_company_intent(
            company=company,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="test"
        )

        assert should_include is False, "Dell should NOT be included for semiconductor search"
        assert match_type == "user", f"Dell should be a user, got {match_type}"

    @pytest.mark.asyncio
    async def test_verify_ai_producer(self):
        """Verify that OpenAI is correctly identified as an AI producer"""
        company = {
            "name": "OpenAI",
            "description": "OpenAI develops artificial intelligence systems including GPT",
            "industry": "Artificial Intelligence"
        }

        should_include, match_type, confidence = await verify_company_intent(
            company=company,
            raw_term="AI",
            llm_client=None,
            thread_id="test"
        )

        assert should_include is True, "OpenAI should be included for AI search"
        assert match_type == "producer", f"OpenAI should be a producer, got {match_type}"

    @pytest.mark.asyncio
    async def test_verify_ai_user(self):
        """Verify that Salesforce is correctly identified as an AI USER"""
        company = {
            "name": "Salesforce",
            "description": "Salesforce is a CRM platform that uses AI features",
            "industry": "CRM Software"
        }

        should_include, match_type, confidence = await verify_company_intent(
            company=company,
            raw_term="AI",
            llm_client=None,
            thread_id="test"
        )

        assert should_include is False, "Salesforce should NOT be included for AI search"
        assert match_type == "user", f"Salesforce should be a user, got {match_type}"

    @pytest.mark.asyncio
    async def test_verify_fintech_producer(self):
        """Verify that Stripe is correctly identified as a fintech producer"""
        company = {
            "name": "Stripe",
            "description": "Stripe builds payment processing infrastructure",
            "industry": "Financial Technology"
        }

        should_include, match_type, confidence = await verify_company_intent(
            company=company,
            raw_term="fintech",
            llm_client=None,
            thread_id="test"
        )

        assert should_include is True, "Stripe should be included for fintech search"
        assert match_type == "producer", f"Stripe should be a producer, got {match_type}"

    @pytest.mark.asyncio
    async def test_verify_fintech_user(self):
        """Verify that Chase is correctly identified as a fintech USER (traditional bank)"""
        company = {
            "name": "Chase",
            "description": "Chase is a major US bank with retail and commercial banking",
            "industry": "Banking"
        }

        should_include, match_type, confidence = await verify_company_intent(
            company=company,
            raw_term="fintech",
            llm_client=None,
            thread_id="test"
        )

        assert should_include is False, "Chase should NOT be included for fintech search"
        assert match_type == "user", f"Chase should be a user, got {match_type}"


# ============================================================================
# INTEGRATION TESTS: Full Filter Pipeline
# ============================================================================

class TestIntentFilterPipeline:
    """Test the full filter_by_intent pipeline"""

    @pytest.mark.asyncio
    async def test_filter_semiconductor_companies(self):
        """Test that semiconductor filter removes computer hardware companies"""
        companies = [
            {"name": "Intel", "description": "Designs semiconductor chips", "industry": "Semiconductors"},
            {"name": "NVIDIA", "description": "Produces GPUs and AI chips", "industry": "Semiconductors"},
            {"name": "Dell", "description": "Makes computers and laptops", "industry": "Computer Hardware"},
            {"name": "Lenovo", "description": "Manufactures PCs and tablets", "industry": "Computer Hardware"},
            {"name": "Qualcomm", "description": "Designs mobile processors", "industry": "Semiconductors"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="test",
            use_llm_verification=False
        )

        filtered_names = {c["name"] for c in filtered}

        # Should include chip makers
        assert "Intel" in filtered_names, "Intel should be included"
        assert "NVIDIA" in filtered_names, "NVIDIA should be included"
        assert "Qualcomm" in filtered_names, "Qualcomm should be included"

        # Should exclude computer makers
        assert "Dell" not in filtered_names, "Dell should be filtered out"
        assert "Lenovo" not in filtered_names, "Lenovo should be filtered out"

    @pytest.mark.asyncio
    async def test_filter_ai_companies(self):
        """Test that AI filter removes companies that just use AI"""
        companies = [
            {"name": "OpenAI", "description": "AI research company creating GPT", "industry": "AI"},
            {"name": "Anthropic", "description": "AI safety company creating Claude", "industry": "AI"},
            {"name": "Salesforce", "description": "CRM with AI features", "industry": "CRM"},
            {"name": "Adobe", "description": "Creative software with AI tools", "industry": "Software"},
            {"name": "Hugging Face", "description": "Open source AI models", "industry": "AI"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="AI",
            llm_client=None,
            thread_id="test",
            use_llm_verification=False
        )

        filtered_names = {c["name"] for c in filtered}

        # Should include AI companies
        assert "OpenAI" in filtered_names, "OpenAI should be included"
        assert "Anthropic" in filtered_names, "Anthropic should be included"
        assert "Hugging Face" in filtered_names, "Hugging Face should be included"

        # Should exclude AI users
        assert "Salesforce" not in filtered_names, "Salesforce should be filtered out"
        assert "Adobe" not in filtered_names, "Adobe should be filtered out"

    @pytest.mark.asyncio
    async def test_filter_fintech_companies(self):
        """Test that fintech filter removes traditional banks"""
        companies = [
            {"name": "Stripe", "description": "Payment processing platform", "industry": "Fintech"},
            {"name": "Plaid", "description": "Financial data connectivity", "industry": "Fintech"},
            {"name": "Chase", "description": "Major US retail bank", "industry": "Banking"},
            {"name": "Wells Fargo", "description": "Commercial and retail banking", "industry": "Banking"},
            {"name": "Revolut", "description": "Digital banking and fintech", "industry": "Fintech"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="fintech",
            llm_client=None,
            thread_id="test",
            use_llm_verification=False
        )

        filtered_names = {c["name"] for c in filtered}

        # Should include fintech companies
        assert "Stripe" in filtered_names, "Stripe should be included"
        assert "Plaid" in filtered_names, "Plaid should be included"
        assert "Revolut" in filtered_names, "Revolut should be included"

        # Should exclude traditional banks
        assert "Chase" not in filtered_names, "Chase should be filtered out"
        assert "Wells Fargo" not in filtered_names, "Wells Fargo should be filtered out"


# ============================================================================
# REGRESSION TESTS: The Dell-for-Semiconductor Bug
# ============================================================================

class TestDellForSemiconductorBug:
    """
    Regression tests for the original bug that motivated this feature:
    Searching "semiconductor" returned Dell, Lenovo, Cisco instead of Intel, NVIDIA, AMD.

    This was caused by:
    1. "semiconductor" → mapped to "Computer & Electronic Product Manufacturing" (ontology)
    2. LLM grounded search used canonical form instead of raw term
    3. Results included ANY computer company, not just chip makers
    """

    @pytest.mark.asyncio
    async def test_semiconductor_search_no_dell(self):
        """CRITICAL: Semiconductor search must NOT return Dell"""
        companies = [
            {"name": "Dell Technologies", "description": "Computer and IT solutions", "industry": "Computer Hardware"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="regression_test"
        )

        assert len(filtered) == 0, "Dell should be completely filtered out for semiconductor search"

    @pytest.mark.asyncio
    async def test_semiconductor_search_no_lenovo(self):
        """CRITICAL: Semiconductor search must NOT return Lenovo"""
        companies = [
            {"name": "Lenovo", "description": "PC and tablet manufacturer", "industry": "Computer Hardware"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="regression_test"
        )

        assert len(filtered) == 0, "Lenovo should be completely filtered out for semiconductor search"

    @pytest.mark.asyncio
    async def test_semiconductor_search_no_cisco(self):
        """CRITICAL: Semiconductor search must NOT return Cisco"""
        companies = [
            {"name": "Cisco Systems", "description": "Networking equipment and solutions", "industry": "Networking"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="regression_test"
        )

        assert len(filtered) == 0, "Cisco should be completely filtered out for semiconductor search"

    @pytest.mark.asyncio
    async def test_semiconductor_search_keeps_intel(self):
        """Semiconductor search must KEEP Intel"""
        companies = [
            {"name": "Intel Corporation", "description": "Semiconductor chip design and manufacturing", "industry": "Semiconductors"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="regression_test"
        )

        assert len(filtered) == 1, "Intel should be kept for semiconductor search"
        assert filtered[0]["name"] == "Intel Corporation"

    @pytest.mark.asyncio
    async def test_semiconductor_search_keeps_nvidia(self):
        """Semiconductor search must KEEP NVIDIA"""
        companies = [
            {"name": "NVIDIA", "description": "GPU and AI chip design", "industry": "Semiconductors"},
        ]

        filtered = await filter_by_intent(
            companies=companies,
            raw_term="semiconductor",
            llm_client=None,
            thread_id="regression_test"
        )

        assert len(filtered) == 1, "NVIDIA should be kept for semiconductor search"


# ============================================================================
# METRICS TESTS: Concept Match Rate
# ============================================================================

class TestConceptMatchRate:
    """Test the concept match rate calculation for telemetry"""

    def test_perfect_match_rate(self):
        """Test match rate when all companies are producers"""
        companies = [
            {"name": "Intel", "intent_match": "producer"},
            {"name": "NVIDIA", "intent_match": "producer"},
            {"name": "AMD", "intent_match": "producer"},
        ]

        rate = calculate_concept_match_rate(companies, "semiconductor")

        assert rate == 1.0, f"All producers should give 100% match rate, got {rate}"

    def test_zero_match_rate(self):
        """Test match rate when no companies are producers"""
        companies = [
            {"name": "Dell", "intent_match": "user"},
            {"name": "Lenovo", "intent_match": "user"},
        ]

        rate = calculate_concept_match_rate(companies, "semiconductor")

        assert rate == 0.0, f"All users should give 0% match rate, got {rate}"

    def test_mixed_match_rate(self):
        """Test match rate with mixed producers and users"""
        companies = [
            {"name": "Intel", "intent_match": "producer"},
            {"name": "Dell", "intent_match": "user"},
            {"name": "NVIDIA", "intent_match": "producer"},
            {"name": "Lenovo", "intent_match": "user"},
        ]

        rate = calculate_concept_match_rate(companies, "semiconductor")

        assert rate == 0.5, f"50% producers should give 50% match rate, got {rate}"

    def test_empty_list_rate(self):
        """Test match rate with empty company list"""
        rate = calculate_concept_match_rate([], "semiconductor")

        assert rate == 0.0, "Empty list should give 0% match rate"


# ============================================================================
# KNOWN PRODUCERS LIST TESTS
# ============================================================================

class TestKnownProducersLists:
    """Test that the KNOWN_PRODUCERS dict is properly configured"""

    def test_semiconductor_producers_list_exists(self):
        """Verify semiconductor producers list exists and has entries"""
        assert "semiconductor" in KNOWN_PRODUCERS
        assert "producers" in KNOWN_PRODUCERS["semiconductor"]
        assert len(KNOWN_PRODUCERS["semiconductor"]["producers"]) > 10

    def test_semiconductor_users_list_exists(self):
        """Verify semiconductor users list exists and has entries"""
        assert "users" in KNOWN_PRODUCERS["semiconductor"]
        assert len(KNOWN_PRODUCERS["semiconductor"]["users"]) > 5

    def test_ai_producers_list_exists(self):
        """Verify AI producers list exists"""
        assert "ai" in KNOWN_PRODUCERS
        assert "openai" in KNOWN_PRODUCERS["ai"]["producers"]
        assert "anthropic" in KNOWN_PRODUCERS["ai"]["producers"]

    def test_fintech_producers_list_exists(self):
        """Verify fintech producers list exists"""
        assert "fintech" in KNOWN_PRODUCERS
        assert "stripe" in KNOWN_PRODUCERS["fintech"]["producers"]
        assert "plaid" in KNOWN_PRODUCERS["fintech"]["producers"]

    def test_no_overlap_between_producers_and_users(self):
        """Verify no company appears in both producers and users for any category"""
        for category, data in KNOWN_PRODUCERS.items():
            producers = set(data["producers"])
            users = set(data["users"])
            overlap = producers & users

            assert len(overlap) == 0, f"Category '{category}' has overlap: {overlap}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
