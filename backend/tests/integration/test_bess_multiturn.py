"""
Multi-Turn BESS Conversation Test Suite

Tests specific multi-turn conversation patterns to validate context preservation,
continuation logic, and refinement handling across conversation turns.

Focus: BESS (Battery Energy Storage Systems) industry use case with detailed
logging of extracted fields, normalized fields, context state, and results.
"""

import pytest
import requests
import json
import time
from typing import Dict, List, Any, Optional


class BESSMultiTurnTestClient:
    """Test client for BESS multi-turn conversation validation"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.conversation_logs = []
    
    def initialize_conversation(self) -> str:
        """Initialize a new conversation and return thread_id"""
        response = self.session.post(f"{self.base_url}/chat/initialize", json={})
        assert response.status_code == 200, f"Initialize failed: {response.text}"
        
        data = response.json()
        thread_id = data.get("session_id")  # API returns session_id, not thread_id
        assert thread_id, "No session_id returned from initialize"

        return thread_id
    
    def send_message(self, thread_id: str, message: str, turn_number: int) -> Dict[str, Any]:
        """Send message and capture detailed logging"""
        payload = {
            "message": message,
            "thread_id": thread_id
        }
        
        print(f"\n=== TURN {turn_number}: '{message}' ===")
        
        response = self.session.post(f"{self.base_url}/chat", json=payload)
        assert response.status_code == 200, f"Chat failed: {response.text}"
        
        data = response.json()
        
        # Extract key logging information
        conversation_context = data.get("conversation_context", {})
        workflow_log = data.get("workflow_log", {})
        
        turn_log = {
            "turn": turn_number,
            "message": message,
            "extracted_fields": workflow_log.get("extraction", {}),
            "normalized_fields": workflow_log.get("normalization", {}),
            "current_search": conversation_context.get("current_search", {}),
            "companies_count": len(data.get("companies", [])),
            "companies": data.get("companies", []),
            "response": data.get("response", ""),
            "routing_decision": workflow_log.get("routing", {}),
            "search_executed": "search" in workflow_log,
            "context_filter_executed": "context_filter" in workflow_log
        }
        
        # Log detailed information
        print(f"EXTRACTED FIELDS: {json.dumps(turn_log['extracted_fields'], indent=2)}")
        print(f"NORMALIZED FIELDS: {json.dumps(turn_log['normalized_fields'], indent=2)}")
        print(f"CURRENT SEARCH CONTEXT: {json.dumps(turn_log['current_search'], indent=2)}")
        print(f"COMPANIES RETURNED: {turn_log['companies_count']}")
        print(f"ROUTING DECISION: {json.dumps(turn_log['routing_decision'], indent=2)}")
        print(f"SEARCH EXECUTED: {turn_log['search_executed']}")
        print(f"CONTEXT FILTER EXECUTED: {turn_log['context_filter_executed']}")
        
        if turn_log['companies']:
            print("COMPANY NAMES:")
            for i, company in enumerate(turn_log['companies'][:5], 1):
                print(f"  {i}. {company.get('name', 'Unknown')} - {company.get('industry', 'Unknown')}")
        
        self.conversation_logs.append(turn_log)
        return turn_log
    
    def validate_context_preservation(self, turn_log: Dict[str, Any], expected_criteria: Dict[str, Any]):
        """Validate that context is properly preserved"""
        current_search = turn_log["current_search"]
        
        for key, expected_value in expected_criteria.items():
            actual_value = current_search.get(key)
            
            if isinstance(expected_value, list):
                # For lists, check if all expected values are present
                if actual_value:
                    actual_list = actual_value if isinstance(actual_value, list) else [actual_value]
                    for exp_val in expected_value:
                        assert any(exp_val.lower() in str(act_val).lower() for act_val in actual_list), \
                            f"Expected {key} to contain '{exp_val}', got: {actual_value}"
            else:
                # For strings, check if expected value is contained
                assert actual_value, f"Expected {key} to be present in context"
                assert expected_value.lower() in str(actual_value).lower(), \
                    f"Expected {key} to contain '{expected_value}', got: {actual_value}"
    
    def validate_no_duplicates(self, turn1_companies: List[Dict], turn2_companies: List[Dict]):
        """Validate no duplicate companies between turns"""
        turn1_names = {company.get('name', '').lower() for company in turn1_companies}
        turn2_names = {company.get('name', '').lower() for company in turn2_companies}
        
        duplicates = turn1_names.intersection(turn2_names)
        assert not duplicates, f"Found duplicate companies: {duplicates}"
    
    def validate_companies_meet_criteria(self, companies: List[Dict], criteria: Dict[str, Any]):
        """Validate that returned companies meet the specified criteria"""
        assert companies, "No companies returned"
        
        for company in companies:
            company_name = company.get('name', '')
            company_industry = company.get('industry', '')
            company_size = company.get('size', '')
            company_location = company.get('location', '')
            
            # Check industry criteria
            if 'industry' in criteria:
                expected_industry = criteria['industry'].lower()
                assert (expected_industry in company_industry.lower() or 
                       expected_industry in company_name.lower()), \
                    f"Company {company_name} doesn't match industry '{expected_industry}'. Industry: {company_industry}"
            
            # Check size criteria
            if 'size' in criteria:
                expected_size = criteria['size'].lower()
                assert expected_size in company_size.lower(), \
                    f"Company {company_name} doesn't match size '{expected_size}'. Size: {company_size}"
            
            # Check location criteria
            if 'location' in criteria:
                expected_location = criteria['location'].lower()
                assert expected_location in company_location.lower(), \
                    f"Company {company_name} doesn't match location '{expected_location}'. Location: {company_location}"


@pytest.fixture
def client():
    """Test client fixture"""
    return BESSMultiTurnTestClient()


@pytest.fixture
def thread_counter():
    """Thread counter to ensure unique conversations"""
    counter = {"value": 0}
    
    def get_next():
        counter["value"] += 1
        return counter["value"]
    
    return get_next


class TestBESSMultiTurnConversations:
    """Test suite for BESS multi-turn conversation patterns"""
    
    def test_search_and_continuation(self, client, thread_counter):
        """
        Test Case 1: Search + Continuation
        - Turn 1: "show me BESS companies which are mid sized"
        - Turn 2: "show more"
        - Assert: Turn 2 has BESS + mid-sized, no duplicates from Turn 1
        """
        thread_id = client.initialize_conversation()
        
        # Turn 1: Initial BESS search
        turn1 = client.send_message(thread_id, "show me BESS companies which are mid sized", 1)
        
        # Validate Turn 1 context
        client.validate_context_preservation(turn1, {
            "industry": "BESS",
            "size": "mid"
        })
        
        # Validate Turn 1 results
        client.validate_companies_meet_criteria(turn1["companies"], {
            "industry": "BESS",
            "size": "mid"
        })
        
        # Turn 2: Continuation
        turn2 = client.send_message(thread_id, "show more", 2)
        
        # Validate Turn 2 preserves context
        client.validate_context_preservation(turn2, {
            "industry": "BESS", 
            "size": "mid"
        })
        
        # Validate no duplicates
        client.validate_no_duplicates(turn1["companies"], turn2["companies"])
        
        # Validate Turn 2 results still meet original criteria
        client.validate_companies_meet_criteria(turn2["companies"], {
            "industry": "BESS",
            "size": "mid"
        })
        
        print(f"\n✅ Test Case 1 PASSED: Search + Continuation")
        print(f"Turn 1: {len(turn1['companies'])} companies")
        print(f"Turn 2: {len(turn2['companies'])} companies")
        print(f"No duplicates found between turns")
    
    def test_search_and_location_refinement(self, client, thread_counter):
        """
        Test Case 2: Search + Location Refinement  
        - Turn 1: "show me BESS companies which are mid sized"
        - Turn 2: "in Netherlands please"
        - Assert: Turn 2 has BESS + mid-sized + Netherlands location
        """
        thread_id = client.initialize_conversation()
        
        # Turn 1: Initial BESS search
        turn1 = client.send_message(thread_id, "show me BESS companies which are mid sized", 1)
        
        # Validate Turn 1 context
        client.validate_context_preservation(turn1, {
            "industry": "BESS",
            "size": "mid"
        })
        
        # Turn 2: Location refinement
        turn2 = client.send_message(thread_id, "in Netherlands please", 2)
        
        # Validate Turn 2 preserves original context AND adds location
        client.validate_context_preservation(turn2, {
            "industry": "BESS",
            "size": "mid",
            "location": "Netherlands"
        })
        
        # Validate Turn 2 results meet all criteria
        client.validate_companies_meet_criteria(turn2["companies"], {
            "industry": "BESS",
            "size": "mid",
            "location": "Netherlands"
        })
        
        print(f"\n✅ Test Case 2 PASSED: Search + Location Refinement")
        print(f"Turn 1: {len(turn1['companies'])} companies (global)")
        print(f"Turn 2: {len(turn2['companies'])} companies (Netherlands only)")
    
    def test_search_continuation_refinement(self, client, thread_counter):
        """
        Test Case 3: Search + Continuation + Refinement
        - Turn 1: "show me BESS companies which are mid sized"
        - Turn 2: "show more"
        - Turn 3: "in Netherlands please"
        - Assert: Turn 3 has BESS + mid-sized + Netherlands
        """
        thread_id = client.initialize_conversation()
        
        # Turn 1: Initial BESS search
        turn1 = client.send_message(thread_id, "show me BESS companies which are mid sized", 1)
        
        # Validate Turn 1 context
        client.validate_context_preservation(turn1, {
            "industry": "BESS",
            "size": "mid"
        })
        
        # Turn 2: Continuation
        turn2 = client.send_message(thread_id, "show more", 2)
        
        # Validate Turn 2 preserves context
        client.validate_context_preservation(turn2, {
            "industry": "BESS",
            "size": "mid"
        })
        
        # Validate no duplicates
        client.validate_no_duplicates(turn1["companies"], turn2["companies"])
        
        # Turn 3: Location refinement
        turn3 = client.send_message(thread_id, "in Netherlands please", 3)
        
        # Validate Turn 3 preserves all context
        client.validate_context_preservation(turn3, {
            "industry": "BESS",
            "size": "mid", 
            "location": "Netherlands"
        })
        
        # Validate Turn 3 results meet all criteria
        client.validate_companies_meet_criteria(turn3["companies"], {
            "industry": "BESS",
            "size": "mid",
            "location": "Netherlands"
        })
        
        print(f"\n✅ Test Case 3 PASSED: Search + Continuation + Refinement")
        print(f"Turn 1: {len(turn1['companies'])} companies")
        print(f"Turn 2: {len(turn2['companies'])} companies (continuation)")
        print(f"Turn 3: {len(turn3['companies'])} companies (Netherlands)")
    
    def test_implicit_refinement_chain(self, client, thread_counter):
        """
        Test Case 4: Implicit Refinement (no explicit "refinement" word)
        - Turn 1: "show me tech startups"
        - Turn 2: "only in San Francisco"  
        - Turn 3: "with AI focus"
        - Assert: Turn 3 has tech + startup + SF + AI
        """
        thread_id = client.initialize_conversation()
        
        # Turn 1: Initial tech startup search
        turn1 = client.send_message(thread_id, "show me tech startups", 1)
        
        # Validate Turn 1 context
        client.validate_context_preservation(turn1, {
            "industry": "tech",
            "type": "startup"
        })
        
        # Turn 2: Location refinement (implicit)
        turn2 = client.send_message(thread_id, "only in San Francisco", 2)
        
        # Validate Turn 2 preserves original + adds location
        client.validate_context_preservation(turn2, {
            "industry": "tech",
            "type": "startup",
            "location": "San Francisco"
        })
        
        # Turn 3: Industry refinement (implicit)
        turn3 = client.send_message(thread_id, "with AI focus", 3)
        
        # Validate Turn 3 preserves all context + adds AI focus
        client.validate_context_preservation(turn3, {
            "industry": ["tech", "AI"],
            "type": "startup",
            "location": "San Francisco"
        })
        
        # Validate Turn 3 results meet all criteria
        client.validate_companies_meet_criteria(turn3["companies"], {
            "industry": "AI",
            "location": "San Francisco"
        })
        
        print(f"\n✅ Test Case 4 PASSED: Implicit Refinement Chain")
        print(f"Turn 1: {len(turn1['companies'])} tech startups")
        print(f"Turn 2: {len(turn2['companies'])} tech startups in SF")
        print(f"Turn 3: {len(turn3['companies'])} AI startups in SF")
    
    def test_context_loss_detection(self, client, thread_counter):
        """
        Test Case 5: Context Loss Detection
        Comprehensive logging to detect where context might be getting lost
        """
        thread_id = client.initialize_conversation()
        
        # Multi-turn conversation with detailed logging
        turns = [
            ("show me BESS companies", {"industry": "BESS"}),
            ("mid sized ones", {"industry": "BESS", "size": "mid"}),
            ("in Europe", {"industry": "BESS", "size": "mid", "location": "Europe"}),
            ("show more", {"industry": "BESS", "size": "mid", "location": "Europe"}),
            ("what about large companies", {"industry": "BESS", "size": "large", "location": "Europe"})
        ]
        
        for turn_num, (message, expected_context) in enumerate(turns, 1):
            turn_log = client.send_message(thread_id, message, turn_num)
            
            print(f"\n--- CONTEXT VALIDATION TURN {turn_num} ---")
            print(f"Message: '{message}'")
            print(f"Expected: {expected_context}")
            print(f"Actual: {turn_log['current_search']}")
            
            # Validate context preservation
            try:
                client.validate_context_preservation(turn_log, expected_context)
                print(f"✅ Context preserved correctly")
            except AssertionError as e:
                print(f"❌ Context loss detected: {e}")
                
                # Log detailed debugging information
                print("\n=== DEBUGGING CONTEXT LOSS ===")
                print(f"Extracted fields: {turn_log['extracted_fields']}")
                print(f"Normalized fields: {turn_log['normalized_fields']}")
                print(f"Current search: {turn_log['current_search']}")
                print(f"Routing decision: {turn_log['routing_decision']}")
                
                # Re-raise for test failure
                raise
        
        print(f"\n✅ Test Case 5 PASSED: No context loss detected across 5 turns")


@pytest.mark.parametrize("delay_seconds", [0, 1, 3])
def test_timing_effects_on_context(client, thread_counter, delay_seconds):
    """Test if timing between messages affects context preservation"""
    thread_id = client.initialize_conversation()
    
    # Turn 1: Initial search
    turn1 = client.send_message(thread_id, "show me BESS companies which are mid sized", 1)
    
    # Add delay
    if delay_seconds > 0:
        time.sleep(delay_seconds)
    
    # Turn 2: Refinement
    turn2 = client.send_message(thread_id, "in Netherlands please", 2)
    
    # Validate context preservation regardless of timing
    client.validate_context_preservation(turn2, {
        "industry": "BESS",
        "size": "mid",
        "location": "Netherlands"
    })
    
    print(f"\n✅ Timing test PASSED: {delay_seconds}s delay had no effect on context")


if __name__ == "__main__":
    # Run tests directly for debugging
    client = BESSMultiTurnTestClient()
    
    print("Running BESS Multi-Turn Test Suite...")
    print("=" * 60)
    
    # Test Case 1
    thread_id = client.initialize_conversation()
    turn1 = client.send_message(thread_id, "show me BESS companies which are mid sized", 1)
    turn2 = client.send_message(thread_id, "show more", 2)
    
    print(f"\nSample run completed:")
    print(f"Turn 1: {len(turn1['companies'])} companies")
    print(f"Turn 2: {len(turn2['companies'])} companies")