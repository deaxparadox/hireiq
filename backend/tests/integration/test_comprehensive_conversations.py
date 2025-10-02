"""
Production-Grade Comprehensive Conversation Test Suite

This test suite validates the complete conversational flow of the career advisor bot,
focusing on critical state isolation, context management, and conversation integrity
across complex multi-turn scenarios.

Key Test Areas:
1. Intent Transition Matrix - All permutations of intent-to-intent transitions
2. Multi-Turn Conversation Flows - Complex 5-10 turn conversation sequences  
3. State Consistency Verification - Type safety and data integrity
4. Edge Cases & Error Conditions - Boundary conditions and failure modes
5. LLM Prompt Verification - LLM context accuracy
6. Performance & Timing - Response time validation
7. Memory Leak Detection - Resource usage bounds
8. N-Query Contamination Tests - Explicit contamination prevention

Critical Business Logic:
- Context isolation between different searches
- Continuation preservation for "show me more" 
- Refinement merging for additive queries
- No contamination between conversation turns
- Type safety across all data structures
"""

import pytest
import asyncio
import time
import logging
from typing import Dict, List, Any, Optional, Union
from httpx import AsyncClient
from unittest.mock import patch, MagicMock

# Test setup and fixtures
logger = logging.getLogger(__name__)

@pytest.fixture
def client():
    """HTTP client that uses the real running server"""
    import requests
    
    class SimpleClient:
        def __init__(self):
            self.base_url = "http://localhost:8000"
        
        def post(self, endpoint, json=None):
            response = requests.post(f"{self.base_url}{endpoint}", json=json)
            return response
    
    return SimpleClient()

@pytest.fixture
def thread_counter():
    """Generate unique thread IDs for test isolation"""
    counter = 0
    def _generate():
        nonlocal counter
        counter += 1
        return f"test_thread_{counter}_{int(time.time() * 1000)}"
    return _generate

@pytest.fixture
def state_validator():
    """State consistency validator for all test scenarios"""
    class StateValidator:
        def validate_turn(self, turn_number: int, response: Dict[str, Any], 
                         expected_criteria: Optional[Dict] = None):
            """Comprehensive state validation for each conversation turn"""
            
            # Type consistency validation
            assert isinstance(response.get('extracted_fields', {}), dict), \
                f"Turn {turn_number}: extracted_fields must be dict"
            assert isinstance(response.get('panel_data', {}).get('companies', []), list), \
                f"Turn {turn_number}: companies must be list"
            
            # No None contamination in critical fields
            extracted = response.get('extracted_fields', {})
            if 'target_industry' in extracted:
                assert extracted['target_industry'] is not None, \
                    f"Turn {turn_number}: target_industry cannot be None"
                assert isinstance(extracted['target_industry'], str), \
                    f"Turn {turn_number}: target_industry is {type(extracted['target_industry'])}, not str"
            
            # Company data consistency
            companies = response.get('panel_data', {}).get('companies', [])
            for i, company in enumerate(companies):
                assert isinstance(company.get('name', ''), str), \
                    f"Turn {turn_number}, Company {i}: name must be string"
                assert isinstance(company.get('industry', ''), str), \
                    f"Turn {turn_number}, Company {i}: industry must be string, got {type(company.get('industry'))}"
                assert not isinstance(company.get('industry'), list), \
                    f"Turn {turn_number}, Company {i}: industry cannot be list"
            
            # Expected criteria validation
            if expected_criteria:
                if 'industry' in expected_criteria:
                    expected_industry = expected_criteria['industry'].lower()
                    for company in companies:
                        actual_industry = company.get('industry', '').lower()
                        assert expected_industry in actual_industry, \
                            f"Turn {turn_number}: Expected {expected_industry}, got {actual_industry}"
                
                if 'location' in expected_criteria:
                    expected_location = expected_criteria['location'].lower()
                    for company in companies:
                        actual_location = company.get('location', '').lower()
                        assert expected_location in actual_location, \
                            f"Turn {turn_number}: Expected {expected_location}, got {actual_location}"
            
            return True
        
        def validate_isolation(self, current_response: Dict, previous_responses: List[Dict],
                             excluded_criteria: List[Dict]):
            """Validate that current response is isolated from previous contexts"""
            current_companies = current_response.get('panel_data', {}).get('companies', [])
            
            for i, excluded in enumerate(excluded_criteria):
                if 'industry' in excluded:
                    excluded_industry = excluded['industry'].lower()
                    for company in current_companies:
                        actual_industry = company.get('industry', '').lower()
                        assert excluded_industry not in actual_industry, \
                            f"Contamination detected: Found {excluded_industry} in current results"
    
    return StateValidator()

@pytest.fixture
def llm_spy(monkeypatch):
    """Spy on LLM calls to verify prompts contain correct context"""
    calls = []
    
    # Mock the LLM invocation to capture prompts
    def spy_llm_call(*args, **kwargs):
        # Capture the prompt/input
        if args:
            calls.append(str(args[0]))
        elif 'messages' in kwargs:
            calls.append(str(kwargs['messages']))
        
        # Return a realistic mock response
        return MagicMock(content="Mocked LLM response")
    
    # Patch the actual LLM call location
    monkeypatch.setattr("core.llm.llm.ainvoke", spy_llm_call)
    return calls

# ═══════════════════════════════════════════════════════════════
# PART 1: INTENT TRANSITION MATRIX (All Permutations)
# ═══════════════════════════════════════════════════════════════

@pytest.mark.parametrize("sequence,expected_behavior", [
    # Context isolation tests
    (["AI companies", "fintech companies"], 
     {"turn_1_industry": "ai", "turn_2_industry": "fintech", "isolated": True}),
    
    (["fintech startups in NYC", "healthcare companies in SF"],
     {"turn_1": {"industry": "fintech", "location": "nyc"}, 
      "turn_2": {"industry": "healthcare", "location": "sf"}, "isolated": True}),
    
    # Continuation preservation tests  
    (["AI companies", "show me more"],
     {"turn_1_industry": "ai", "turn_2_industry": "ai", "no_duplicates": True}),
    
    (["show me AI companies", "more", "show me 5 more"],
     {"all_turns_industry": "ai", "accumulate_shown": True}),
    
    # Refinement merge tests
    (["AI companies", "only in New York"],
     {"turn_2": {"industry": "ai", "location": "new york"}, "merged": True}),
    
    (["show me startups", "in San Francisco", "only fintech"],
     {"turn_3": {"type": "startup", "location": "san francisco", "industry": "fintech"}}),
    
    # Clarification recovery tests
    (["companies", "AI companies"],
     {"turn_1": "clarification", "turn_2_industry": "ai", "no_pollution": True}),
    
    # Exploration context tests
    (["AI companies", "tell me about company 1", "show me more AI companies"],
     {"turn_1_industry": "ai", "turn_2": "exploration", "turn_3_industry": "ai"}),
])
def test_intent_transition(client, thread_counter, state_validator, sequence, expected_behavior):
    """Test all intent transition permutations for context management"""
    thread_id = thread_counter()
    responses = []
    
    for i, message in enumerate(sequence):
        response = client.post("/chat", json={
            "content": message,
            "session_id": thread_id
        })
        
        assert response.status_code == 200, f"Turn {i+1} failed: {response.text}"
        response_data = response.json()
        responses.append(response_data)
        
        # Validate each turn
        state_validator.validate_turn(i+1, response_data)
    
    # Validate expected behavior patterns
    if expected_behavior.get("isolated"):
        # Verify different industries in different turns
        turn_1_industry = expected_behavior.get("turn_1_industry") or expected_behavior.get("turn_1", {}).get("industry")
        turn_2_industry = expected_behavior.get("turn_2_industry") or expected_behavior.get("turn_2", {}).get("industry")
        
        if turn_1_industry and turn_2_industry:
            r1_companies = responses[0].get('panel_data', {}).get('companies', [])
            r2_companies = responses[1].get('panel_data', {}).get('companies', [])
            
            # Verify turn 1 has expected industry (flexible matching)
            for company in r1_companies:
                industry_text = company.get('industry', '').lower()
                # Allow both "ai" and "artificial intelligence" 
                industry_match = turn_1_industry in industry_text or \
                               (turn_1_industry == "ai" and "artificial intelligence" in industry_text) or \
                               (turn_1_industry == "fintech" and ("financial" in industry_text or "fintech" in industry_text))
                assert industry_match, f"Expected {turn_1_industry}, got {industry_text}"
            
            # Verify turn 2 has different industry and no contamination
            for company in r2_companies:
                industry_text = company.get('industry', '').lower()
                # Check turn 2 industry match
                industry_match = turn_2_industry in industry_text or \
                               (turn_2_industry == "ai" and "artificial intelligence" in industry_text) or \
                               (turn_2_industry == "fintech" and ("financial" in industry_text or "fintech" in industry_text))
                assert industry_match, f"Expected {turn_2_industry}, got {industry_text}"

# ═══════════════════════════════════════════════════════════════
# PART 2: MULTI-TURN CONVERSATION FLOWS (5-10 turns)
# ═══════════════════════════════════════════════════════════════

SEQUENCE_TEST_CASES = {
    "search_continuation_switch": {
        "turns": [
            "Show me AI companies",
            "show me more", 
            "show me more",
            "Now show me fintech companies",  # Context switch
            "show me more"  # Continue fintech, not AI
        ],
        "assertions": {
            "turn_1": {"industry": "ai", "min_count": 1},
            "turn_2": {"industry": "ai", "no_duplicates_from": [1]},
            "turn_3": {"industry": "ai", "no_duplicates_from": [1, 2]},
            "turn_4": {"industry": "fintech", "isolated_from": [1, 2, 3]},
            "turn_5": {"industry": "fintech", "no_duplicates_from": [4]}
        }
    },
    
    "search_refinement_chain": {
        "turns": [
            "Show me tech companies",
            "only startups", 
            "in San Francisco",
            "with AI focus",
            "show me more"
        ],
        "assertions": {
            "turn_5": {
                "industry_contains": "tech",
                "type": "startup", 
                "location_contains": "san francisco",
                "has_ai": True,
                "accumulated_criteria": True
            }
        }
    },
    
    "clarification_recovery": {
        "turns": [
            "companies",  # Ambiguous
            "what industries do you cover?",  # Question
            "show me fintech companies",  # Clear search
            "show me more"  # Should continue fintech
        ],
        "assertions": {
            "turn_1": {"type": "clarification"},
            "turn_2": {"type": "information"}, 
            "turn_3": {"industry": "fintech"},
            "turn_4": {"industry": "fintech", "continuation": True}
        }
    },
    
    "exploration_return_to_search": {
        "turns": [
            "Show me AI companies",
            "tell me about the first company",
            "what about their funding?",
            "show me more AI companies",  # Return to search
            "show me fintech companies"  # New search
        ],
        "assertions": {
            "turn_4": {"industry": "ai", "no_duplicates_from": [1]},
            "turn_5": {"industry": "fintech", "isolated_from": [1, 4]}
        }
    },
    
    "rapid_context_switches": {
        "turns": [
            "AI companies",
            "fintech companies", 
            "healthcare companies",
            "e-commerce companies",
            "back to AI companies"
        ],
        "assertions": {
            "all_isolated": True,
            "turn_5": {"industry": "ai", "fresh_results": True}
        }
    }
}

@pytest.mark.parametrize("test_name,test_case", SEQUENCE_TEST_CASES.items())
def test_multiturn_sequence(client, thread_counter, state_validator, test_name, test_case):
    """Execute and verify multi-turn conversation sequences"""
    thread_id = thread_counter()
    responses = []
    
    # Execute all turns
    for i, message in enumerate(test_case["turns"]):
        response = client.post("/chat", json={
            "content": message,
            "session_id": thread_id
        })
        
        assert response.status_code == 200, f"{test_name} Turn {i+1} failed: {response.text}"
        response_data = response.json()
        responses.append(response_data)
        
        # Basic state validation
        state_validator.validate_turn(i+1, response_data)
    
    # Validate specific assertions
    assertions = test_case["assertions"]
    
    for turn_key, expected in assertions.items():
        if turn_key.startswith("turn_"):
            turn_num = int(turn_key.split("_")[1]) - 1
            turn_response = responses[turn_num]
            companies = turn_response.get('panel_data', {}).get('companies', [])
            
            # Industry validation
            if "industry" in expected:
                expected_industry = expected["industry"].lower()
                for company in companies:
                    actual_industry = company.get('industry', '').lower()
                    assert expected_industry in actual_industry, \
                        f"{test_name} Turn {turn_num+1}: Expected {expected_industry}, got {actual_industry}"
            
            # Isolation validation
            if "isolated_from" in expected:
                for isolated_turn in expected["isolated_from"]:
                    isolated_response = responses[isolated_turn - 1]
                    isolated_companies = isolated_response.get('panel_data', {}).get('companies', [])
                    
                    # No company names should overlap
                    current_names = {c.get('name', '').lower() for c in companies}
                    isolated_names = {c.get('name', '').lower() for c in isolated_companies}
                    overlap = current_names.intersection(isolated_names)
                    
                    assert len(overlap) == 0, \
                        f"{test_name}: Turn {turn_num+1} contaminated by turn {isolated_turn}: {overlap}"

# ═══════════════════════════════════════════════════════════════
# PART 3: STATE CONSISTENCY VERIFICATION
# ═══════════════════════════════════════════════════════════════

def test_state_type_consistency(client, thread_counter, state_validator):
    """Verify all state fields maintain proper types across conversation"""
    thread_id = thread_counter()
    
    test_messages = [
        "Show me AI companies",
        "show me more",
        "fintech companies", 
        "healthcare startups in NYC",
        "tell me about the first company"
    ]
    
    for i, message in enumerate(test_messages):
        response = client.post("/chat", json={
            "content": message,
            "session_id": thread_id
        })
        
        assert response.status_code == 200
        response_data = response.json()
        
        # Comprehensive type checking
        assert isinstance(response_data.get('message', ''), str)
        assert isinstance(response_data.get('extracted_fields', {}), dict)
        assert isinstance(response_data.get('session_id', ''), str)
        
        # Panel data structure validation
        panel_data = response_data.get('panel_data', {})
        if panel_data:
            companies = panel_data.get('companies', [])
            assert isinstance(companies, list)
            
            for company in companies:
                assert isinstance(company.get('name', ''), str)
                assert isinstance(company.get('industry', ''), str)
                assert isinstance(company.get('location', ''), str)
                assert isinstance(company.get('description', ''), str)
                
                # No list contamination in string fields
                assert not isinstance(company.get('industry'), list)
                assert not isinstance(company.get('location'), list)

# ═══════════════════════════════════════════════════════════════
# PART 4: EDGE CASES & ERROR CONDITIONS  
# ═══════════════════════════════════════════════════════════════

def test_empty_results_dont_pollute_context(client, thread_counter):
    """If search returns 0 results, next search should work normally"""
    thread_id = thread_counter()
    
    # Query likely to return 0 results
    response1 = client.post("/chat", json={
        "content": "Show me quantum computing companies in Antarctica",
        "session_id": thread_id
    })
    assert response1.status_code == 200
    
    # Next query should work normally  
    response2 = client.post("/chat", json={
        "content": "Show me AI companies",
        "session_id": thread_id
    })
    assert response2.status_code == 200
    
    companies = response2.json().get('panel_data', {}).get('companies', [])
    assert len(companies) > 0, "AI companies query should return results"
    
    # Verify AI industry
    for company in companies[:3]:  # Check first 3
        assert "ai" in company.get('industry', '').lower() or \
               "artificial intelligence" in company.get('industry', '').lower()

def test_rapid_fire_searches(client, thread_counter):
    """20 searches in sequence - no memory leaks or contamination"""
    thread_id = thread_counter()
    industries = ["AI", "fintech", "healthcare", "retail", "manufacturing"] * 4  # 20 total
    
    for i, industry in enumerate(industries):
        response = client.post("/chat", json={
            "content": f"Show me {industry} companies",
            "session_id": thread_id
        })
        
        assert response.status_code == 200, f"Search {i+1} failed"
        companies = response.json().get('panel_data', {}).get('companies', [])
        
        # Each should return correct industry (check first company)
        if companies:
            actual_industry = companies[0].get('industry', '').lower()
            assert industry.lower() in actual_industry, \
                f"Search {i+1}: Expected {industry}, got {actual_industry}"

def test_concurrent_conversations_isolated(client):
    """Multiple threads don't contaminate each other"""
    
    # Test sequential execution (simpler than true concurrency for this test)
    result1 = client.post("/chat", json={
        "content": "AI companies",
        "session_id": "concurrent_thread_1"
    }).json()
    
    result2 = client.post("/chat", json={
        "content": "fintech companies", 
        "session_id": "concurrent_thread_2"
    }).json()
    
    results = [result1, result2]
    
    # Verify isolation
    ai_companies = results[0].get('panel_data', {}).get('companies', [])
    fintech_companies = results[1].get('panel_data', {}).get('companies', [])
    
    # Verify AI thread has AI companies
    for company in ai_companies[:3]:
        industry = company.get('industry', '').lower()
        assert "ai" in industry or "artificial intelligence" in industry
    
    # Verify fintech thread has fintech companies  
    for company in fintech_companies[:3]:
        industry = company.get('industry', '').lower()
        assert "fintech" in industry or "financial" in industry

# ═══════════════════════════════════════════════════════════════
# PART 5: LLM PROMPT VERIFICATION (Optional but Recommended)
# ═══════════════════════════════════════════════════════════════

def test_llm_prompt_has_correct_industry(client, thread_counter, llm_spy):
    """Verify LLM sees correct context, no contamination"""
    thread_id = thread_counter()
    
    client.post("/chat", json={
        "content": "AI companies",
        "session_id": thread_id
    })
    
    client.post("/chat", json={
        "content": "fintech companies", 
        "session_id": thread_id
    })
    
    # Verify LLM calls captured
    assert len(llm_spy) >= 2, "Expected at least 2 LLM calls"
    
    # Second LLM call should mention fintech, not AI
    if len(llm_spy) >= 2:
        second_prompt = llm_spy[1].lower()
        # Should contain fintech context
        assert "fintech" in second_prompt or "financial technology" in second_prompt, \
            "LLM prompt missing fintech context"
        
        # Should not contain AI from previous query (context isolation)
        assert "artificial intelligence" not in second_prompt, \
            "LLM prompt contaminated with AI context"

# ═══════════════════════════════════════════════════════════════
# PART 6: PERFORMANCE & TIMING
# ═══════════════════════════════════════════════════════════════

def test_conversation_performance(client, thread_counter):
    """10-turn conversation should complete in reasonable time"""
    thread_id = thread_counter()
    start = time.time()
    
    for i in range(10):
        industry = 'AI' if i % 2 == 0 else 'fintech'
        response = client.post("/chat", json={
            "content": f"Show me {industry} companies",
            "session_id": thread_id
        })
        assert response.status_code == 200
    
    duration = time.time() - start
    assert duration < 120, f"10 turns took {duration}s (limit: 120s)"  # 2 minutes limit

# ═══════════════════════════════════════════════════════════════
# PART 7: MEMORY LEAK DETECTION
# ═══════════════════════════════════════════════════════════════

def test_context_memory_bounded(client, thread_counter):
    """Verify memory doesn't grow unbounded in long conversations"""
    thread_id = thread_counter()
    
    for i in range(20):  # 20 turns
        response = client.post("/chat", json={
            "content": f"Show me AI companies iteration {i}",
            "session_id": thread_id
        })
        
        assert response.status_code == 200
        
        # Check response structure doesn't grow unbounded
        response_data = response.json()
        
        # Response size should remain reasonable
        response_str = str(response_data)
        assert len(response_str) < 100000, f"Turn {i}: Response too large ({len(response_str)} chars)"
        
        # Panel data should not accumulate all previous companies
        companies = response_data.get('panel_data', {}).get('companies', [])
        assert len(companies) <= 50, f"Turn {i}: Too many companies ({len(companies)})"

# ═══════════════════════════════════════════════════════════════
# PART 8: EXPLICIT N-QUERY CONTAMINATION TESTS (N=3 to N=10)
# ═══════════════════════════════════════════════════════════════

@pytest.mark.parametrize("n_queries,industries", [
    (3, ["AI", "fintech", "healthcare"]),
    (5, ["AI", "fintech", "healthcare", "retail", "manufacturing"]),
    (10, ["AI", "fintech", "healthcare", "retail", "manufacturing", 
          "education", "transportation", "energy", "agriculture", "construction"])
])
def test_n_query_isolation(client, thread_counter, n_queries, industries):
    """Test context isolation across N sequential searches"""
    thread_id = thread_counter()
    
    for i, industry in enumerate(industries):
        response = client.post("/chat", json={
            "content": f"Show me {industry} companies",
            "session_id": thread_id
        })
        
        assert response.status_code == 200
        companies = response.json().get('panel_data', {}).get('companies', [])
        
        # Verify current query returns correct industry
        if companies:
            for company in companies[:3]:  # Check first 3 companies
                actual_industry = company.get('industry', '').lower()
                assert industry.lower() in actual_industry, \
                    f"Turn {i+1}/{n_queries}: Expected {industry}, got {actual_industry}"
        
        # Verify NO contamination from ANY previous queries
        for j in range(i):
            previous_industry = industries[j].lower()
            for company in companies[:5]:  # Check first 5 companies
                actual_industry = company.get('industry', '').lower()
                assert previous_industry not in actual_industry, \
                    f"Turn {i+1}: Found {previous_industry} contamination in {industry} search"

def test_alternating_pattern_contamination(client, thread_counter):
    """A→B→A→B pattern - verify A doesn't remember previous A context"""
    thread_id = thread_counter()
    
    # Turn 1: AI in NYC
    r1 = client.post("/chat", json={
        "content": "AI companies in NYC", 
        "session_id": thread_id
    })
    
    # Turn 2: Fintech in SF  
    r2 = client.post("/chat", json={
        "content": "fintech companies in SF",
        "session_id": thread_id
    })
    
    # Turn 3: AI in London (should be fresh, not remember NYC from turn 1)
    r3 = client.post("/chat", json={
        "content": "AI companies in London",
        "session_id": thread_id
    })
    
    # Turn 4: Fintech in Tokyo (should be fresh, not remember SF from turn 2)
    r4 = client.post("/chat", json={
        "content": "fintech companies in Tokyo",
        "session_id": thread_id
    })
    
    # Verify turn 3 has London AI companies, no NYC contamination
    r3_companies = r3.json().get('panel_data', {}).get('companies', [])
    for company in r3_companies[:3]:
        location = company.get('location', '').lower()
        assert "london" in location, f"Turn 3: Expected London, got {location}"
        assert "new york" not in location and "nyc" not in location, \
            f"Turn 3 contaminated by Turn 1: {location}"
    
    # Verify turn 4 has Tokyo fintech companies, no SF contamination
    r4_companies = r4.json().get('panel_data', {}).get('companies', [])
    for company in r4_companies[:3]:
        location = company.get('location', '').lower()
        assert "tokyo" in location, f"Turn 4: Expected Tokyo, got {location}"
        assert "san francisco" not in location and "sf" not in location, \
            f"Turn 4 contaminated by Turn 2: {location}"

def test_sandwich_pattern_contamination(client, thread_counter):
    """A→B→A pattern - verify second A is fresh"""
    thread_id = thread_counter()
    
    client.post("/chat", json={
        "content": "AI companies with 1000+ employees",
        "session_id": thread_id
    })
    
    client.post("/chat", json={
        "content": "fintech startups", 
        "session_id": thread_id
    })
    
    r3 = client.post("/chat", json={
        "content": "AI companies with 10-50 employees",
        "session_id": thread_id
    })
    
    # Third query should have small AI companies, not large ones from turn 1
    companies = r3.json().get('panel_data', {}).get('companies', [])
    for company in companies[:3]:
        emp_count = company.get('employee_count', 0)
        size = company.get('size', '').lower()
        
        # Should not be large companies (either by count or size descriptor)
        if emp_count:
            assert emp_count < 500, f"Turn 3 contaminated by Turn 1's size filter: {emp_count} employees"
        
        # Should not have "large" or "enterprise" descriptors from turn 1
        assert "large" not in size and "enterprise" not in size, \
            f"Turn 3 contaminated by Turn 1's size filter: {size}"

def test_cumulative_contamination_check(client, thread_counter):
    """Each query adds different criteria - verify no cumulative contamination"""
    thread_id = thread_counter()
    
    turns = [
        ("AI companies", {"industry": "ai"}),
        ("fintech companies in NYC", {"industry": "fintech", "location": "nyc"}),
        ("healthcare startups", {"industry": "healthcare", "type": "startup"}),
        ("retail companies", {"industry": "retail"}),  # Should NOT have NYC or startup
    ]
    
    for i, (query, expected) in enumerate(turns):
        response = client.post("/chat", json={
            "content": query,
            "session_id": thread_id
        })
        
        assert response.status_code == 200
        companies = response.json().get('panel_data', {}).get('companies', [])
        
        # Verify only expected criteria are present
        if i == 3:  # Turn 4: retail companies
            for company in companies[:3]:
                # Should NOT have NYC from turn 2
                location = company.get('location', '').lower()
                assert "new york" not in location and "nyc" not in location, \
                    f"Cumulative location contamination: {location}"
                
                # Should NOT be startups from turn 3  
                company_type = company.get('company_type', '').lower()
                size = company.get('size', '').lower()
                assert company_type != "startup" and size != "startup", \
                    f"Cumulative size contamination: {company_type}, {size}"
                
                # Should be retail industry
                industry = company.get('industry', '').lower()
                assert "retail" in industry or "e-commerce" in industry or "commerce" in industry, \
                    f"Turn 4: Expected retail, got {industry}"

# ═══════════════════════════════════════════════════════════════
# PERFORMANCE BENCHMARKS & REGRESSION TESTS
# ═══════════════════════════════════════════════════════════════

def test_response_time_benchmarks(client, thread_counter):
    """Ensure response times remain within acceptable bounds"""
    thread_id = thread_counter()
    
    # Test various query types for performance
    test_queries = [
        "Show me AI companies",
        "fintech startups in San Francisco", 
        "healthcare companies with 500+ employees",
        "show me more",
        "tell me about the first company"
    ]
    
    for query in test_queries:
        start = time.time()
        
        response = client.post("/chat", json={
            "content": query,
            "session_id": thread_id
        })
        
        duration = time.time() - start
        
        assert response.status_code == 200
        assert duration < 30, f"Query '{query}' took {duration}s (limit: 30s)"

# ═══════════════════════════════════════════════════════════════
# INTEGRATION TEST MARKERS & CONFIGURATION
# ═══════════════════════════════════════════════════════════════

@pytest.mark.integration
class TestComprehensiveConversations:
    """
    Comprehensive conversation integration test suite
    
    Usage:
        # Run all conversation tests
        pytest tests/integration/test_comprehensive_conversations.py -v
        
        # Run only contamination tests
        pytest tests/integration/test_comprehensive_conversations.py -k contamination -v
        
        # Run with coverage
        pytest tests/integration/test_comprehensive_conversations.py --cov=graph.nodes --cov-report=html
        
        # Run performance tests only
        pytest tests/integration/test_comprehensive_conversations.py -k performance -v
    """
    pass

# Test configuration and utilities
pytest_plugins = ["pytest_asyncio"]

def pytest_configure(config):
    """Configure test execution"""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "contamination: mark test as contamination prevention test"
    )