"""
Comprehensive test suite for refactored search.py
Tests multi-strategy search, scoring systems, and LLM fallback
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from graph.state import ConversationState
from graph.nodes.search import (
    search_companies_supabase,
    _search_supabase_multi_strategy,
    calculate_multi_dimensional_score,
    _generate_application_experience_scores,
    _rank_companies,
    _llm_generate_companies,
    _calculate_dimension_alignment
)
from graph.nodes.search_config import (
    DIMENSION_SCORING_WEIGHTS,
    DIMENSION_SCORING_CONFIG,
    SEARCH_STRATEGIES
)

# ============================================
# 1. MULTI-STRATEGY SEARCH TESTS
# ============================================

@pytest.mark.asyncio
async def test_multi_strategy_enabled_in_params():
    """Test that search parameters include multiple strategies"""
    from graph.nodes.search import _build_search_parameters

    state = {
        "thread_id": "test-123",
        "normalized_fields": {"target_industry": "AI"},
        "extracted_fields": {},
        "conversation_context": {},
        "extraction_metadata": {"intent": "search_companies"}
    }

    context = {"intent": "search_companies", "target_industry": "AI"}
    params = _build_search_parameters(context, state, "test-123")

    # Verify multi-strategy enabled
    assert "search_strategies" in params
    assert len(params["search_strategies"]) >= 2
    assert "exact_match" in params["search_strategies"]
    assert "fuzzy_match" in params["search_strategies"]
    print("✅ Multi-strategy enabled in parameters")

@pytest.mark.asyncio
async def test_multi_strategy_execution_cascade():
    """Test that strategies execute in cascade with early termination"""

    mock_client = Mock()

    # Mock exact_match returns 10 companies (enough)
    mock_exact_result = Mock()
    mock_exact_result.data = [{"name": f"Company {i}", "industry": "AI"} for i in range(10)]

    with patch('graph.nodes.search._supabase_exact_match', return_value=mock_exact_result.data) as mock_exact:
        with patch('graph.nodes.search._supabase_fuzzy_match') as mock_fuzzy:
            with patch('graph.nodes.search._supabase_semantic_search') as mock_semantic:

                params = {
                    "search_strategies": ["exact_match", "fuzzy_match", "semantic_search"],
                    "filters": {"industry": "AI"},
                    "limit": 10,
                    "offset": 0
                }

                result = await _search_supabase_multi_strategy(mock_client, params, "test-123")

                # Verify exact_match was called
                assert mock_exact.called

                # Verify early termination (fuzzy/semantic should NOT be called)
                assert not mock_fuzzy.called
                assert not mock_semantic.called

                # Verify we got companies
                assert len(result["companies"]) == 10

                print("✅ Multi-strategy cascade with early termination works")

@pytest.mark.asyncio
async def test_multi_strategy_fallback_when_insufficient():
    """Test that multiple strategies run when first strategy returns < limit"""

    mock_client = Mock()

    # Mock exact_match returns only 3 companies (not enough)
    mock_exact_result = [{"name": f"Exact {i}", "industry": "AI"} for i in range(3)]

    # Mock fuzzy_match returns 5 more
    mock_fuzzy_result = [{"name": f"Fuzzy {i}", "industry": "AI"} for i in range(5)]

    with patch('graph.nodes.search._supabase_exact_match', return_value=mock_exact_result):
        with patch('graph.nodes.search._supabase_fuzzy_match', return_value=mock_fuzzy_result):
            with patch('graph.nodes.search._supabase_semantic_search', return_value=[]):

                params = {
                    "search_strategies": ["exact_match", "fuzzy_match", "semantic_search"],
                    "filters": {"industry": "AI"},
                    "limit": 10,
                    "offset": 0
                }

                result = await _search_supabase_multi_strategy(mock_client, params, "test-123")

                # Verify we got companies from multiple strategies
                assert len(result["companies"]) == 8  # 3 + 5

                # Verify strategy_results shows multiple strategies executed
                assert "exact_match" in result["strategy_results"]
                assert "fuzzy_match" in result["strategy_results"]

                print("✅ Multi-strategy fallback when insufficient results works")

# ============================================
# 2. SCORING SYSTEM TESTS
# ============================================

def test_multi_dimensional_scoring_calculation():
    """Test that multi-dimensional scoring produces valid scores"""

    company = {
        "name": "Test AI Company",
        "industry": "Artificial Intelligence",
        "description": "Leading AI research and development company",
        "location": "Amsterdam, Netherlands",
        "size": "medium",
        "company_type": "private"
    }

    dimensions = {
        "industry_alignment": {"score": 0.9, "confidence": 0.8},
        "work_life_balance": {"score": 0.7, "confidence": 0.6}
    }

    profile = {
        "target_industry": "Artificial Intelligence",
        "location": "Netherlands",
        "skills": "python, machine learning"
    }

    result = calculate_multi_dimensional_score(company, dimensions, profile, "test-123")

    # Verify result structure
    assert "overall_score" in result
    assert "dimension_scores" in result
    assert "match_quality" in result
    assert "explanation" in result

    # Verify score is in valid range
    assert 0.0 <= result["overall_score"] <= 1.0

    # Verify dimension scores calculated
    assert "industry_alignment" in result["dimension_scores"]

    # Verify match quality assigned
    assert result["match_quality"] in ["excellent", "good", "decent", "poor", "minimal"]

    print(f"✅ Multi-dimensional scoring works: score={result['overall_score']:.2f}, quality={result['match_quality']}")

def test_dimension_alignment_data_driven():
    """Test that dimension alignment uses config correctly"""

    company = {
        "name": "Remote Tech Co",
        "description": "Fully remote distributed team working from anywhere",
        "industry": "Technology"
    }

    profile = {"skills": "python, javascript"}

    # Test location_flexibility dimension
    score = _calculate_dimension_alignment(
        company,
        "location_flexibility",
        user_strength=0.8,
        profile=profile
    )

    # Should score high due to remote indicators
    assert score > 0.7

    print(f"✅ Data-driven dimension alignment works: location_flexibility={score:.2f}")

def test_application_experience_scores_generation():
    """Test that application experience scores are generated correctly"""

    company = {
        "name": "Test Company",
        "industry": "technology",
        "size": "startup",
        "company_type": "private"
    }

    scores = _generate_application_experience_scores(company)

    # Verify all required score fields present
    assert "response_quality_score" in scores
    assert "application_ease_score" in scores
    assert "communication_score" in scores
    assert "flexibility" in scores
    assert "working_language" in scores

    # Verify numeric scores in valid range
    numeric_fields = [
        "response_quality_score", "application_ease_score",
        "candidate_respect_score", "fair_treatment_score",
        "communication_score", "response_time_score"
    ]

    for field in numeric_fields:
        if field in scores:
            assert 2.0 <= scores[field] <= 5.0

    # Verify categorical fields
    assert scores["flexibility"] in ["low", "medium", "high"]
    assert isinstance(scores["working_language"], str)

    print(f"✅ Application experience scores generated: {len(scores)} fields")

def test_ranking_separates_relevance_and_display():
    """Test that ranking uses relevance while preserving display metrics"""

    companies = [
        {"name": "Company A", "industry": "AI", "description": "AI startup"},
        {"name": "Company B", "industry": "AI", "description": "AI enterprise"},
        {"name": "Company C", "industry": "AI", "description": "AI scale-up"}
    ]

    params = {"filters": {"industry": "AI"}}

    context = {
        "dimensions": {
            "industry_alignment": {"score": 0.9, "confidence": 0.8}
        },
        "user_profile": {"target_industry": "AI"}
    }

    with patch('graph.nodes.search.IntelligentDisplayService.generate_display_metrics') as mock_display:
        mock_display.return_value = {
            "application_experience": {"score": 4.0},
            "work_life_balance": {"level": "High"}
        }

        ranked = _rank_companies(companies, params, context, "test-123")

        # Verify all companies have relevance_score (for ranking)
        for company in ranked:
            assert "relevance_score" in company
            assert "multi_dimensional_score" in company

        # Verify all companies have display_metrics (for UI)
        for company in ranked:
            assert "display_metrics" in company

        # Verify ranking by relevance_score
        for i in range(len(ranked) - 1):
            assert ranked[i]["relevance_score"] >= ranked[i + 1]["relevance_score"]

        print(f"✅ Ranking separates relevance (sorting) from display (UI): {len(ranked)} companies ranked")

# ============================================
# 3. LLM COMPANY GENERATION TESTS
# ============================================

@pytest.mark.asyncio
async def test_llm_generation_when_no_database_results():
    """Test LLM fallback when database returns 0 companies"""

    mock_llm_response = Mock()
    mock_llm_response.content = """
    [
        {
            "name": "AI Innovations BV",
            "industry": "Artificial Intelligence",
            "location": "Amsterdam, Netherlands",
            "company_type": "private",
            "size": "startup",
            "employee_count": 25,
            "description": "AI research company",
            "website": "https://aiinnovations.nl",
            "tech_stack": ["Python", "TensorFlow"],
            "required_skills": ["ML", "Python"],
            "seniority_level": "mid",
            "experience_range": "3-5 years",
            "funding_status": {"stage": "seed", "amount": "2M"},
            "employee_benefits": ["Remote work", "Health insurance"],
            "work_arrangement": "hybrid",
            "founded": 2020
        }
    ]
    """

    with patch('graph.nodes.search.llm.ainvoke', return_value=mock_llm_response):
        with patch('graph.nodes.search.validation_service.validate_companies', return_value=[Mock()]):

            companies = await _llm_generate_companies(
                industry="Artificial Intelligence",
                location="Amsterdam",
                company_type="startup",
                limit=5,
                thread_id="test-123"
            )

            # Verify companies generated
            assert len(companies) > 0

            # Verify source attribution
            for company in companies:
                assert company.get("source") == "llm_generated"

            # Verify application scores added
            for company in companies:
                assert "response_quality_score" in company
                assert "flexibility" in company

            print(f"✅ LLM generation fallback works: {len(companies)} companies generated")

@pytest.mark.asyncio
async def test_llm_supplementation_hybrid_mode():
    """Test LLM supplements database results when insufficient"""

    # Simulate database returns 3 companies (need 10)
    mock_db_companies = [
        {"name": f"DB Company {i}", "source": "database", "industry": "AI"}
        for i in range(3)
    ]

    mock_llm_response = Mock()
    mock_llm_response.content = """
    [
        {
            "name": "LLM Company 1",
            "industry": "AI",
            "location": "Amsterdam, Netherlands",
            "company_type": "private",
            "size": "startup",
            "employee_count": 30,
            "description": "AI startup",
            "website": "https://llmco1.nl",
            "tech_stack": ["Python"],
            "required_skills": ["ML"],
            "seniority_level": "mid",
            "experience_range": "2-4 years",
            "funding_status": {"stage": "seed", "amount": "1M"},
            "employee_benefits": ["Remote"],
            "work_arrangement": "remote",
            "founded": 2021
        }
    ]
    """

    with patch('graph.nodes.search.get_supabase_client', return_value=(Mock(), None)):
        with patch('graph.nodes.search._search_supabase_multi_strategy') as mock_db:
            mock_db.return_value = {
                "companies": mock_db_companies,
                "strategy_results": {},
                "performance_metrics": {}
            }

            with patch('graph.nodes.search.llm.ainvoke', return_value=mock_llm_response):
                with patch('graph.nodes.search.validation_service.validate_companies', return_value=[Mock()]):

                    from graph.nodes.search import _execute_multi_strategy_search_simplified

                    params = {"filters": {"industry": "AI"}, "limit": 10, "offset": 0, "exclusions": []}
                    context = {"user_profile": {}}
                    state = {"conversation_context": {}}
                    database_status = {"available": True, "companies_table_accessible": True}

                    result = await _execute_multi_strategy_search_simplified(
                        params, context, "test-123", database_status, state
                    )

                    # Verify hybrid mode: both DB and LLM companies
                    assert result["source"] in ["hybrid_db_llm", "llm_fallback"]

                    # Verify we have companies from both sources
                    db_count = len([c for c in result["companies"] if c.get("source") == "database"])
                    llm_count = len([c for c in result["companies"] if c.get("source") == "llm_generated"])

                    assert db_count > 0
                    assert llm_count > 0

                    print(f"✅ Hybrid mode works: {db_count} DB + {llm_count} LLM companies")

# ============================================
# 4. END-TO-END INTEGRATION TEST
# ============================================

@pytest.mark.asyncio
async def test_full_search_flow_end_to_end():
    """Test complete search flow from state to results"""

    state = ConversationState(
        thread_id="test-e2e",
        normalized_fields={"target_industry": "Artificial Intelligence"},
        extracted_fields={"target_industry": "AI"},
        conversation_context={},
        extraction_metadata={"intent": "search_companies", "confidence": 0.9},
        dimensions={
            "industry_alignment": {"score": 0.9, "confidence": 0.8}
        },
        profile={"target_industry": "AI"}
    )

    # Mock database to return companies
    mock_db_result = Mock()
    mock_db_result.data = [
        {
            "name": "AI Company 1",
            "industry": "Artificial Intelligence",
            "description": "AI research",
            "location": "Amsterdam",
            "size": "medium",
            "company_type": "private",
            "response_quality_score": 4.0,
            "application_ease_score": 3.8
        }
    ]

    with patch('graph.nodes.search.get_supabase_client', return_value=(Mock(), None)):
        with patch('graph.nodes.search.Client.table') as mock_table:
            mock_query = Mock()
            mock_query.execute.return_value = mock_db_result
            mock_table.return_value.select.return_value = mock_query

            with patch('graph.nodes.search.IntelligentDisplayService.generate_display_metrics') as mock_display:
                mock_display.return_value = {"application_experience": {"score": 4.0}}

                result_state = await search_companies_supabase(state)

                # Verify state updated with results
                assert "query_results" in result_state
                assert "companies" in result_state["query_results"]

                # Verify companies have both ranking and display scores
                companies = result_state["query_results"]["companies"]
                if len(companies) > 0:
                    company = companies[0]

                    # Ranking score
                    assert "relevance_score" in company
                    assert "multi_dimensional_score" in company

                    # Display metrics
                    assert "display_metrics" in company

                    # Source attribution
                    assert "source" in company

                print(f"✅ End-to-end flow works: {len(companies)} companies returned")

# ============================================
# 5. MANUAL TEST SCENARIOS
# ============================================

class ManualTestScenarios:
    """
    Manual test scenarios to run in development environment
    Copy these queries into your UI and verify expected behavior
    """

    @staticmethod
    def print_test_plan():
        print("""
╔══════════════════════════════════════════════════════════════════════╗
║              MANUAL TEST SCENARIOS - SEARCH REFACTOR                 ║
╚══════════════════════════════════════════════════════════════════════╝

📋 Test 1: Multi-Strategy Database Search
Query: "Show me AI companies in Netherlands"
Expected:
  ✓ Logs show: "Executing strategies: ['exact_match', 'fuzzy_match', 'semantic_search']"
  ✓ Logs show early termination if exact_match returns enough: "Got X companies, stopping cascade"
  ✓ Returns 10 companies from database
  ✓ Each company has source="database"

📋 Test 2: Multi-Strategy Fallback
Query: "Show me quantum computing companies in Bhutan"  # Unlikely to have many
Expected:
  ✓ Logs show all strategies executed: exact → fuzzy → semantic
  ✓ May trigger LLM supplementation if <10 companies
  ✓ Returns mix of database + LLM companies
  ✓ Source attribution correct for each

📋 Test 3: Pure LLM Fallback
Query: "Show me holographic display companies in Iceland"  # Very niche + location
Expected:
  ✓ Database returns 0 results
  ✓ Logs show: "Using LLM fallback (no database results)"
  ✓ Returns 10 companies from LLM
  ✓ Each company has source="llm_generated"
  ✓ All companies have application_experience_scores

📋 Test 4: Ranking System Verification
Query: "Show me tech startups in Amsterdam"
Expected:
  ✓ Companies returned in ranked order
  ✓ Each has relevance_score (0.0-1.0)
  ✓ Each has multi_dimensional_score
  ✓ Each has match_quality (excellent/good/decent/poor/minimal)
  ✓ Each has display_metrics with 8 categories

📋 Test 5: Context Preservation & Refinement
Query 1: "Show me AI companies in Netherlands"
Query 2: "What about startups only"
Expected:
  ✓ Second query preserves location (Netherlands)
  ✓ Adds company_type filter (startup)
  ✓ Shows different companies (refined results)
  ✓ Logs show: "Using merged context"

📋 Test 6: Hybrid Mode (DB + LLM)
Query: "Show me BESS companies in Europe"
Expected:
  ✓ Database returns ~3-5 companies
  ✓ Logs show: "Using LLM supplementation (X DB + Y LLM)"
  ✓ Total 10 companies returned
  ✓ Mix of source="database" and source="llm_generated"
  ✓ Source verification logs show correct counts

📋 Test 7: Continuation Search
Query 1: "Show me tech companies in Berlin"
Query 2: "Show me more"
Expected:
  ✓ Second query uses exclusions (not offset)
  ✓ Returns NEW companies (no duplicates)
  ✓ Logs show: "Continuation with X exclusions"
  ✓ If no more companies: shows exhaustion message

📋 Test 8: Scoring Verification
Query: "Find machine learning companies in Amsterdam"
Check logs for:
  ✓ "Applying multi-dimensional scoring to X companies"
  ✓ "Active dimensions: Y"
  ✓ Top company log: "score=0.XXX, quality=excellent/good"
  ✓ Each company has scoring_details with dimension breakdown

📋 Test 9: Application Metrics Verification
Query: Any search
Check response:
  ✓ Each company has display_metrics object
  ✓ Contains: application_experience, interview_experience, compensation,
              benefits, job_stability, career_growth, work_life_balance,
              working_language, company_reputation
  ✓ Scores in valid ranges (2.0-5.0 for numeric)

📋 Test 10: Fresh Search vs Refinement
Query 1: "Show me AI companies"
Query 2: "What about blockchain companies"  # Different industry
Expected:
  ✓ Logs show: "FORCED FRESH SEARCH"
  ✓ Logs show: "Context change detected"
  ✓ Previous results cleared
  ✓ New search from scratch

╔══════════════════════════════════════════════════════════════════════╗
║                         LOG VERIFICATION                              ║
╚══════════════════════════════════════════════════════════════════════╝

For each test, verify these log patterns:

✓ Multi-strategy:
  "Executing Supabase strategies: ['exact_match', 'fuzzy_match', 'semantic_search']"
  "Strategy exact_match: X results in Y.YYYs"

✓ Early termination:
  "Got X companies, stopping strategy cascade"

✓ LLM fallback:
  "Using LLM fallback (no database results)"
  OR "Using LLM supplementation (X DB + Y LLM)"

✓ Scoring:
  "Applying multi-dimensional scoring to X companies"
  "Company 'Name': score=0.XXX, quality=excellent"

✓ Source attribution:
  "Source verification: X database, Y llm_generated companies"

✓ Context:
  "Using merged context - industry='X', location='Y'"
  OR "FORCED FRESH SEARCH: Context change detected"
        """)

# ============================================
# RUN TESTS
# ============================================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("SEARCH REFACTOR TEST SUITE")
    print("="*70 + "\n")

    # Print manual test plan
    ManualTestScenarios.print_test_plan()

    print("\n" + "="*70)
    print("RUNNING AUTOMATED TESTS")
    print("="*70 + "\n")

    # Run pytest
    pytest.main([__file__, "-v", "--tb=short"])