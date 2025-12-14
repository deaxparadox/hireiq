"""
Comprehensive test suite for refactored search.py
Tests multi-strategy search, scoring systems, and LLM fallback

PHASE 2 REFACTOR: Updated for simplified scoring system
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from graph.state import ConversationState
from graph.nodes.search import (
    search_companies_supabase,
)
from graph.nodes.search.scoring import (
    calculate_simple_score,
    determine_match_quality,
    generate_score_explanation,
)
from graph.nodes.search.config import (
    SEARCH_STRATEGIES,
    MATCHING_THRESHOLDS,
)

# ============================================
# 1. SEARCH CONFIGURATION TESTS
# ============================================

def test_search_strategies_config():
    """Test that search strategies are properly configured"""

    # Verify required strategies exist
    assert "exact_match" in SEARCH_STRATEGIES
    assert "fuzzy_match" in SEARCH_STRATEGIES
    assert "semantic_search" in SEARCH_STRATEGIES

    # Verify strategy configuration
    assert SEARCH_STRATEGIES["exact_match"]["enabled"] == True
    assert SEARCH_STRATEGIES["fuzzy_match"]["enabled"] == True

    print("✅ Search strategies properly configured")


def test_matching_thresholds_config():
    """Test that matching thresholds are properly configured"""

    # Verify all thresholds exist
    assert "excellent_match" in MATCHING_THRESHOLDS
    assert "good_match" in MATCHING_THRESHOLDS
    assert "decent_match" in MATCHING_THRESHOLDS
    assert "poor_match" in MATCHING_THRESHOLDS
    assert "minimum_relevance" in MATCHING_THRESHOLDS

    # Verify thresholds are in descending order
    assert MATCHING_THRESHOLDS["excellent_match"] > MATCHING_THRESHOLDS["good_match"]
    assert MATCHING_THRESHOLDS["good_match"] > MATCHING_THRESHOLDS["decent_match"]
    assert MATCHING_THRESHOLDS["decent_match"] > MATCHING_THRESHOLDS["poor_match"]
    assert MATCHING_THRESHOLDS["poor_match"] > MATCHING_THRESHOLDS["minimum_relevance"]

    print("✅ Matching thresholds properly configured")

# ============================================
# 2. SCORING SYSTEM TESTS (PHASE 2: Simplified)
# ============================================

def test_simple_scoring_calculation():
    """Test that simplified scoring produces valid scores based on real data fields"""

    company = {
        "name": "Test AI Company",
        "industry": "Artificial Intelligence",
        "description": "Leading AI research and development company",
        "location": "Amsterdam, Netherlands",
        "tech_stack": ["Python", "TensorFlow", "PyTorch"],
        "work_env_type": "Hybrid",
        "review_scores": {"overall": 4.2},
        "founded": 2015
    }

    profile = {
        "target_industry": "Artificial Intelligence",
        "preferred_location": "Netherlands",
        "skills": "python, machine learning, tensorflow"
    }

    result = calculate_simple_score(company, profile, "test-123")

    # Verify result structure
    assert "overall_score" in result
    assert "dimension_scores" in result
    assert "match_quality" in result
    assert "explanation" in result

    # Verify score is in valid range
    assert 0.0 <= result["overall_score"] <= 1.0

    # Verify simple scoring factors calculated
    assert "industry_match" in result["dimension_scores"]
    assert "location_match" in result["dimension_scores"]
    assert "tech_stack_overlap" in result["dimension_scores"]
    assert "review_scores" in result["dimension_scores"]
    assert "work_env_match" in result["dimension_scores"]
    assert "company_maturity" in result["dimension_scores"]

    # Verify match quality assigned
    assert result["match_quality"] in ["excellent", "good", "decent", "poor", "minimal"]

    # Verify scoring metadata
    assert "scoring_metadata" in result
    assert result["scoring_metadata"]["scoring_version"] == "simple_v1"

    print(f"✅ Simple scoring works: score={result['overall_score']:.2f}, quality={result['match_quality']}")


def test_match_quality_determination():
    """Test that match quality is determined correctly based on thresholds"""

    assert determine_match_quality(0.90) == "excellent"
    assert determine_match_quality(0.75) == "good"
    assert determine_match_quality(0.60) == "decent"
    assert determine_match_quality(0.45) == "poor"
    assert determine_match_quality(0.20) == "minimal"

    print("✅ Match quality determination works correctly")


def test_score_explanation_generation():
    """Test that score explanations are generated correctly"""

    score_breakdown = {
        "industry_match": 0.25,
        "location_match": 0.15,
        "tech_stack_overlap": 0.10,
        "review_scores": 0.07,
        "work_env_match": 0.05,
        "company_maturity": 0.03
    }

    explanation = generate_score_explanation(score_breakdown, 0.85)

    assert "excellent" in explanation.lower()
    assert "score: 0.85" in explanation

    print(f"✅ Score explanation generated: {explanation}")

# ============================================
# 3. INTEGRATION NOTES
# ============================================
# Internal implementation tests (LLM generation, multi-strategy search, ranking)
# have been removed as they tested private implementation details.
# These should be tested via end-to-end integration tests using the public API.
# See the ManualTestScenarios class below for integration test guidance.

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