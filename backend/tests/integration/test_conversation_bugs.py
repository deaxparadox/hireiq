"""
Conversation Bugs Reproduction Test Suite

This test suite reproduces specific conversation bugs identified in production
to validate fixes and prevent regression. Each test targets a specific failure
pattern with detailed logging and validation.

Focus: Context preservation, intent detection, reference resolution, and 
company source attribution across multi-turn conversations.
"""

import pytest
import requests
import json
import time
from typing import Dict, List, Any, Optional


class ConversationBugTestClient:
    """Test client for reproducing specific conversation bugs"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.conversation_history = []
    
    def initialize_conversation(self) -> str:
        """Initialize a new conversation and return thread_id"""
        response = self.session.post(f"{self.base_url}/chat/initialize", json={})
        assert response.status_code == 200, f"Initialize failed: {response.text}"
        
        data = response.json()
        print(f"Initialize response: {data}")
        thread_id = data.get("session_id")  # API returns session_id, not thread_id
        assert thread_id, f"No session_id returned from initialize. Response: {data}"
        
        return thread_id
    
    def chat(self, thread_id: str, message: str, turn_number: int) -> Dict[str, Any]:
        """Send chat message and return response data"""
        payload = {
            "content": message,
            "session_id": thread_id
        }
        
        print(f"\n=== TURN {turn_number}: '{message}' ===")
        
        response = self.session.post(f"{self.base_url}/chat", json=payload)
        assert response.status_code == 200, f"Chat failed: {response.text}"
        
        data = response.json()
        
        # DEBUG: Print full response structure
        print(f"\\n=== RAW API RESPONSE ===")
        print(f"Response keys: {list(data.keys())}")
        for key, value in data.items():
            if isinstance(value, (dict, list)) and len(str(value)) > 200:
                print(f"{key}: {type(value).__name__} (length: {len(value) if isinstance(value, list) else len(value)})")
            else:
                print(f"{key}: {value}")
        print("========================\\n")
        
        # Extract comprehensive logging information
        conversation_context = data.get("conversation_context", {})
        workflow_log = data.get("workflow_log", {})
        
        # Extract companies from panel_data
        panel_data = data.get("panel_data", {})
        companies = panel_data.get("companies", []) if panel_data else []
        
        result = {
            "turn": turn_number,
            "message": message,
            "response": data.get("message", ""),  # API uses 'message' not 'response'
            "companies": companies,
            "conversation_context": conversation_context,
            "workflow_log": workflow_log,
            "extracted_fields": data.get("extracted_fields", {}),  # Direct from API
            "normalized_fields": workflow_log.get("normalization", {}),
            "current_search": conversation_context.get("current_search", {}),
            "routing_decision": workflow_log.get("routing", {}),
            "response_type": self._detect_response_type(data),
            "search_executed": "search" in workflow_log,
            "context_filter_executed": "context_filter" in workflow_log,
            "clarification_executed": "clarification" in workflow_log
        }
        
        # Log detailed debugging information
        print(f"EXTRACTED: {json.dumps(result['extracted_fields'], indent=2)}")
        print(f"NORMALIZED: {json.dumps(result['normalized_fields'], indent=2)}")
        print(f"CONTEXT: {json.dumps(result['current_search'], indent=2)}")
        print(f"ROUTING: {json.dumps(result['routing_decision'], indent=2)}")
        companies = result.get('companies', []) or []
        print(f"COMPANIES: {len(companies)}")
        print(f"RESPONSE TYPE: {result['response_type']}")
        
        if companies:
            print("TOP COMPANIES:")
            for i, company in enumerate(companies[:3], 1):
                print(f"  {i}. {company.get('name')} - {company.get('industry')} - {company.get('location')} - {company.get('source', 'unknown')}")
        
        self.conversation_history.append(result)
        return result
    
    def _detect_response_type(self, data: Dict[str, Any]) -> str:
        """Detect the type of response"""
        response = data.get("response", "").lower()
        companies = data.get("companies", [])
        
        if companies:
            return "company_list"
        elif any(word in response for word in ["what", "which", "can you", "would you like"]):
            return "clarification"
        elif any(word in response for word in ["tell", "about", "information", "details"]):
            return "company_info"
        else:
            return "general"
    
    def assert_companies_match(self, response: Dict[str, Any], **criteria):
        """Assert companies match specified criteria"""
        companies = response["companies"]
        assert companies, f"No companies returned, expected companies matching {criteria}"
        
        for company in companies:
            company_name = company.get('name', '')
            company_industry = company.get('industry', '')
            company_size = company.get('size', '')
            company_location = company.get('location', '')
            company_type = company.get('type', '')
            
            # Check each criterion
            for key, expected_value in criteria.items():
                if key == "industry":
                    assert expected_value.lower() in company_industry.lower(), \
                        f"Company {company_name} industry '{company_industry}' doesn't contain '{expected_value}'"
                
                elif key == "size":
                    assert expected_value.lower() in company_size.lower(), \
                        f"Company {company_name} size '{company_size}' doesn't contain '{expected_value}'"
                
                elif key == "location":
                    # Handle various location formats
                    location_matches = (
                        expected_value.lower() in company_location.lower() or
                        (expected_value.lower() == "netherlands" and any(city in company_location.lower() 
                         for city in ["amsterdam", "utrecht", "rotterdam", "eindhoven", "delft", "tilburg"])) or
                        (expected_value.lower() == "nl" and any(city in company_location.lower()
                         for city in ["amsterdam", "utrecht", "rotterdam", "netherlands", "dutch"]))
                    )
                    assert location_matches, \
                        f"Company {company_name} location '{company_location}' doesn't match '{expected_value}'"
                
                elif key == "type":
                    assert expected_value.lower() in company_type.lower(), \
                        f"Company {company_name} type '{company_type}' doesn't contain '{expected_value}'"
                
                elif key == "source":
                    assert company.get('source') == expected_value, \
                        f"Company {company_name} source '{company.get('source')}' doesn't match '{expected_value}'"


@pytest.fixture
def client():
    """Test client fixture"""
    return ConversationBugTestClient()


@pytest.fixture
def thread_counter():
    """Thread counter for unique conversations"""
    counter = {"value": 0}
    
    def get_next():
        counter["value"] += 1
        return counter["value"]
    
    return get_next


class TestConversationBugs:
    """Test suite for specific conversation bugs"""
    
    def test_bug1_industry_switch_preserves_location_and_size(self, client, thread_counter):
        """
        BUG 1: Partial Context Loss on Industry Switch
        
        When switching industries, should preserve location and size criteria
        from previous search context.
        """
        thread_id = client.initialize_conversation()
        
        # Turn 1: AI + mid-sized + Netherlands
        r1 = client.chat(thread_id, "Show me AI companies which are mid sized and in netherlands", 1)
        client.assert_companies_match(r1, industry="AI", size="mid", location="Netherlands")
        
        # Turn 2: Switch to BESS
        r2 = client.chat(thread_id, "What about BESS companies", 2)
        
        print(f"\n=== BUG 1 VALIDATION ===")
        print(f"Turn 1 context: {r1['current_search']}")
        print(f"Turn 2 context: {r2['current_search']}")
        
        # CRITICAL: Should preserve location and size when switching industry
        try:
            client.assert_companies_match(r2, industry="BESS", size="mid", location="Netherlands")
            print("✅ BUG 1 FIXED: Context preserved on industry switch")
        except AssertionError as e:
            print(f"❌ BUG 1 REPRODUCED: {e}")
            
            # Check what was actually preserved
            actual_context = r2['current_search']
            print(f"Expected: BESS + mid + Netherlands")
            print(f"Actual context: {actual_context}")
            
            # This is the broken behavior - only industry switch, losing other criteria
            if (actual_context.get('industry', '').lower() == 'bess' and 
                'size' not in actual_context and 'location' not in actual_context):
                print("CONFIRMED: Bug shows industry switch without preserving location/size")
            
            raise
    
    def test_bug2_orphaned_location_refinement(self, client, thread_counter):
        """
        BUG 2: Orphaned Location Refinement
        
        When adding location to existing search, should preserve the industry
        from previous search, not default to generic "tech".
        """
        thread_id = client.initialize_conversation()
        
        # Turn 1: BESS worldwide
        r1 = client.chat(thread_id, "Show me BESS companies", 1)
        client.assert_companies_match(r1, industry="BESS")
        
        # Turn 2: Add location
        r2 = client.chat(thread_id, "in netherlands", 2)
        
        print(f"\n=== BUG 2 VALIDATION ===")
        print(f"Turn 1 context: {r1['current_search']}")
        print(f"Turn 2 context: {r2['current_search']}")
        
        # CRITICAL: Should still be BESS, just filtered to Netherlands
        try:
            client.assert_companies_match(r2, industry="BESS", location="Netherlands")
            print("✅ BUG 2 FIXED: Industry preserved on location refinement")
        except AssertionError as e:
            print(f"❌ BUG 2 REPRODUCED: {e}")
            
            # Check if it defaulted to generic "tech"
            actual_companies = r2['companies']
            if actual_companies and 'tech' in actual_companies[0].get('industry', '').lower():
                print("CONFIRMED: Bug shows location refinement defaulting to 'tech' instead of preserving BESS")
            
            print(f"Expected: BESS companies in Netherlands")
            print(f"Actual: {[(c['name'], c['industry'], c['location']) for c in actual_companies[:3]]}")
            
            raise
    
    def test_bug3_source_misattribution(self, client, thread_counter):
        """
        BUG 3: Source Misattribution
        
        Database companies should be correctly marked with source='database',
        not source='llm' or missing source attribution.
        """
        thread_id = client.initialize_conversation()
        
        r = client.chat(thread_id, "Show me tech companies in Netherlands", 1)
        
        print(f"\n=== BUG 3 VALIDATION ===")
        
        # Known Dutch database companies
        known_database_companies = ['Adyen', 'Booking.com', 'Mollie', 'ASML', 'Philips', 'ING', 'TomTom', 'Exact']
        
        found_database_companies = []
        misattributed_companies = []
        
        for company in r['companies']:
            company_name = company.get('name', '')
            company_source = company.get('source', 'unknown')
            
            # Check if this is a known database company
            if any(known.lower() in company_name.lower() for known in known_database_companies):
                found_database_companies.append((company_name, company_source))
                
                if company_source != 'database':
                    misattributed_companies.append((company_name, company_source))
        
        print(f"Found database companies: {found_database_companies}")
        
        if misattributed_companies:
            print(f"❌ BUG 3 REPRODUCED: Misattributed companies: {misattributed_companies}")
            for name, source in misattributed_companies:
                print(f"  {name} marked as '{source}' instead of 'database'")
            
            assert False, f"Database companies incorrectly attributed: {misattributed_companies}"
        else:
            print("✅ BUG 3 FIXED: All database companies correctly attributed")
    
    def test_bug4_company_exploration_intent_detection(self, client, thread_counter):
        """
        BUG 4: Company Exploration Intent Detection
        
        "Tell me about [company]" should trigger company exploration,
        not clarification or new company search.
        """
        thread_id = client.initialize_conversation()
        
        # First get companies to establish context
        r1 = client.chat(thread_id, "Show me tech companies", 1)
        
        # Then ask about specific company
        r2 = client.chat(thread_id, "Tell me more about Hygraph", 2)
        
        print(f"\n=== BUG 4 VALIDATION ===")
        print(f"Response type: {r2['response_type']}")
        print(f"Response length: {len(r2['response'])}")
        print(f"Contains 'hygraph': {'hygraph' in r2['response'].lower()}")
        print(f"Companies returned: {len(r2['companies'])}")
        
        # Should get company info, not clarification
        try:
            assert r2['response_type'] != 'clarification', \
                f"Got clarification instead of company info: {r2['response'][:200]}"
            
            assert 'hygraph' in r2['response'].lower(), \
                f"Response doesn't mention Hygraph: {r2['response'][:200]}"
            
            assert len(r2['response']) > 200, \
                f"Response too short for detailed info: {len(r2['response'])} chars"
            
            print("✅ BUG 4 FIXED: Company exploration intent correctly detected")
            
        except AssertionError as e:
            print(f"❌ BUG 4 REPRODUCED: {e}")
            print(f"Full response: {r2['response']}")
            raise
    
    def test_bug5_reference_resolution_for_options(self, client, thread_counter):
        """
        BUG 5: Reference Resolution for Options
        
        When system asks "what aspects?" and user responds "all of them",
        should provide comprehensive company info, not start new company search.
        """
        thread_id = client.initialize_conversation()
        
        # Ask about company
        r1 = client.chat(thread_id, "Tell me about Hygraph", 1)
        
        print(f"\n=== BUG 5 VALIDATION ===")
        print(f"Turn 1 response: {r1['response'][:200]}...")
        
        # Check if system asks for clarification about what aspects
        if any(word in r1['response'].lower() for word in ['what', 'which', 'aspects', 'would you like']):
            print("System asked for clarification - testing reference resolution")
            
            # Respond with "all of them"
            r2 = client.chat(thread_id, "All of them", 2)
            
            print(f"Turn 2 response type: {r2['response_type']}")
            print(f"Turn 2 companies: {len(r2.get('companies', []))}")
            print(f"Contains 'hygraph': {'hygraph' in r2['response'].lower()}")
            
            # Should provide company info, not new company search
            try:
                assert 'hygraph' in r2['response'].lower(), \
                    f"Response should mention Hygraph: {r2['response'][:200]}"
                
                assert len(r2.get('companies', [])) == 0, \
                    f"Should NOT return company list, got {len(r2['companies'])} companies"
                
                assert r2['response_type'] == 'company_info', \
                    f"Should return company info, got {r2['response_type']}"
                
                print("✅ BUG 5 FIXED: Reference 'all of them' correctly resolved")
                
            except AssertionError as e:
                print(f"❌ BUG 5 REPRODUCED: {e}")
                print(f"Full response: {r2['response']}")
                raise
        else:
            print("System provided direct answer - no clarification step to test")
    
    def test_full_conversation_flow_integration(self, client, thread_counter):
        """
        INTEGRATION TEST: Full Conversation Flow
        
        Test the exact conversation pattern from the bug report to ensure
        all context preservation works correctly across multiple turns.
        """
        thread_id = client.initialize_conversation()
        
        conversation_turns = [
            ("AI companies mid sized Netherlands", 
             {"industry": "AI", "size": "mid", "location": "NL"}),
            
            ("What about BESS companies",
             {"industry": "BESS", "size": "mid", "location": "NL"}),  # Should preserve size & location
            
            ("in netherlands",
             {"industry": "BESS", "location": "NL"}),  # Should preserve industry, refine location
        ]
        
        print(f"\n=== FULL CONVERSATION FLOW TEST ===")
        
        for i, (query, expected_criteria) in enumerate(conversation_turns, 1):
            response = client.chat(thread_id, query, i)
            
            print(f"\n--- TURN {i} ANALYSIS ---")
            print(f"Query: '{query}'")
            print(f"Expected criteria: {expected_criteria}")
            print(f"Actual context: {response['current_search']}")
            
            if response['companies']:
                sample_companies = [(c['name'], c['industry'], c.get('location', 'N/A')) 
                                  for c in response['companies'][:3]]
                print(f"Sample companies: {sample_companies}")
            
            # Validate each turn's expectations
            validation_errors = []
            
            try:
                for company in response['companies']:
                    # Check industry
                    if 'industry' in expected_criteria:
                        expected_industry = expected_criteria['industry']
                        if expected_industry.lower() not in company['industry'].lower():
                            validation_errors.append(
                                f"Industry mismatch: expected '{expected_industry}', "
                                f"got '{company['industry']}' for {company['name']}"
                            )
                    
                    # Check size (if expected)
                    if 'size' in expected_criteria:
                        expected_size = expected_criteria['size']
                        company_size = company.get('size', '')
                        if expected_size.lower() not in company_size.lower():
                            validation_errors.append(
                                f"Size mismatch: expected '{expected_size}', "
                                f"got '{company_size}' for {company['name']}"
                            )
                    
                    # Check location (if expected)
                    if 'location' in expected_criteria:
                        expected_location = expected_criteria['location']
                        company_location = company.get('location', '')
                        
                        # Handle Netherlands variations
                        location_match = (
                            expected_location.lower() in company_location.lower() or
                            (expected_location.lower() in ['nl', 'netherlands'] and 
                             any(city in company_location.lower() for city in 
                                 ['amsterdam', 'utrecht', 'rotterdam', 'netherlands', 'dutch']))
                        )
                        
                        if not location_match:
                            validation_errors.append(
                                f"Location mismatch: expected '{expected_location}', "
                                f"got '{company_location}' for {company['name']}"
                            )
                
                if validation_errors:
                    print(f"❌ TURN {i} VALIDATION ERRORS:")
                    for error in validation_errors[:3]:  # Show first 3 errors
                        print(f"  {error}")
                    
                    # Still raise assertion for test failure
                    assert False, f"Turn {i} validation failed: {validation_errors[0]}"
                else:
                    print(f"✅ TURN {i} PASSED: All criteria validated")
                    
            except IndexError:
                print(f"❌ TURN {i} FAILED: No companies returned")
                assert False, f"Turn {i}: No companies returned for query '{query}'"
        
        print(f"\n✅ FULL CONVERSATION FLOW TEST PASSED")
        print("All context preservation working correctly across conversation")


@pytest.mark.parametrize("switch_pattern", [
    ("AI companies", "What about fintech"),
    ("Show me BESS companies", "How about renewable energy"),  
    ("Tech startups", "What about healthcare companies")
])
def test_industry_switch_patterns(client, thread_counter, switch_pattern):
    """Test various industry switch patterns for context preservation"""
    thread_id = client.initialize_conversation()
    
    initial_query, switch_query = switch_pattern
    
    # Add size/location to initial query
    full_initial = f"{initial_query} which are mid sized in Netherlands"
    
    r1 = client.chat(thread_id, full_initial, 1)
    r2 = client.chat(thread_id, switch_query, 2)
    
    print(f"\n=== SWITCH PATTERN TEST ===")
    print(f"Pattern: '{initial_query}' → '{switch_query}'")
    print(f"Turn 1 context: {r1['current_search']}")
    print(f"Turn 2 context: {r2['current_search']}")
    
    # Should preserve size and location from Turn 1
    turn2_context = r2['current_search']
    
    # Extract expected industry from switch query
    expected_industry = switch_query.lower().replace("what about ", "").replace("how about ", "").strip()
    
    assert 'size' in turn2_context or 'mid' in str(turn2_context.get('size', '')).lower(), \
        f"Size criteria lost in industry switch: {turn2_context}"
    
    assert 'location' in turn2_context or 'netherlands' in str(turn2_context.get('location', '')).lower(), \
        f"Location criteria lost in industry switch: {turn2_context}"
    
    print(f"✅ Switch pattern preserved context correctly")


if __name__ == "__main__":
    # Direct execution for debugging
    client = ConversationBugTestClient()
    
    print("Running Conversation Bug Reproduction Tests...")
    print("=" * 60)
    
    # Test one bug directly
    thread_id = client.initialize_conversation()
    r1 = client.chat(thread_id, "Show me AI companies which are mid sized and in netherlands", 1)
    r2 = client.chat(thread_id, "What about BESS companies", 2)
    
    print(f"\nBug reproduction test completed")
    print(f"Turn 1 companies: {len(r1['companies'])}")
    print(f"Turn 2 companies: {len(r2['companies'])}")