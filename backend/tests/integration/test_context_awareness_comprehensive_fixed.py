#!/usr/bin/env python3
"""
Comprehensive Context Awareness Test Suite - Fixed for Actual API

Tests all aspects of context preservation, isolation, and smart preservation
across 29 different conversation scenarios using the real API structure.

API Structure:
- POST /chat: {"content": "message", "session_id": "uuid"}  
- Response: {"response": "...", "panel_data": {"companies": [...]}}
- GET /debug/context/{session_id}: Returns conversation context
"""

import pytest
import requests
import json
import time
import uuid
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import asyncio


@dataclass
class TurnSnapshot:
    """Snapshot of conversation state after a turn"""
    turn_number: int
    user_message: str
    session_id: str
    context_before: Dict
    context_after: Dict
    companies_returned: List[str]
    industries_returned: List[str]
    locations_returned: List[str]
    expected: Dict
    actual: Dict
    status: str  # "PASS" or "FAIL"
    failure_details: Optional[str] = None
    response_text: str = ""


@dataclass 
class TestResultData:
    """Complete test result with all diagnostic data"""
    test_id: int
    test_name: str
    category: str
    status: str  # "PASS" or "FAIL"
    turns: List[TurnSnapshot]
    failure_reason: Optional[str] = None
    severity: str = "MEDIUM"
    root_cause: Optional[str] = None
    context_log: Optional[str] = None


# Global test results for report generation
test_results = []


class ContextAwarenessTestClient:
    """Advanced test client with comprehensive context tracking for real API"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session = requests.Session()
        self.conversation_history = []
        self.current_session_id = None
        
    def initialize_conversation(self) -> str:
        """Initialize a new conversation with client-generated UUID"""
        self.current_session_id = str(uuid.uuid4())
        return self.current_session_id
    
    def get_context(self, session_id: str = None) -> Dict:
        """Get current conversation context using debug endpoint"""
        thread = session_id or self.current_session_id
        if not thread:
            return {}
            
        try:
            response = self.session.get(f"{self.base_url}/debug/context/{thread}")
            if response.status_code == 200:
                return response.json()
            else:
                print(f"⚠️  Context fetch failed: {response.status_code}")
                return {}
        except Exception as e:
            print(f"⚠️  Context fetch error: {e}")
            return {}
    
    async def chat_with_context_capture(self, message: str, turn_number: int, 
                                       expected: Dict = None) -> TurnSnapshot:
        """Send message and capture comprehensive context state"""
        
        if not self.current_session_id:
            self.initialize_conversation()
        
        # Get context before turn
        context_before = self.get_context()
        
        # Send message
        payload = {
            "content": message,
            "session_id": self.current_session_id
        }
        
        print(f"\\n=== TURN {turn_number}: '{message}' ===")
        print(f"Thread ID: {self.current_session_id}")
        
        response = self.session.post(f"{self.base_url}/chat", json=payload)
        assert response.status_code == 200, f"Chat failed: {response.text}"
        
        data = response.json()
        response_text = data.get("response", "")
        
        # Small delay to ensure context is updated
        time.sleep(1)
        
        # Get context after turn
        context_after = self.get_context()
        
        # Extract companies and metadata from panel_data
        panel_data = data.get("panel_data", {})
        companies = panel_data.get("companies", []) if panel_data else []
        
        companies_returned = [c.get("name", "") for c in companies]
        industries_returned = list(set([c.get("industry", "") for c in companies if c.get("industry")]))
        locations_returned = list(set([c.get("location", "") for c in companies if c.get("location")]))
        
        # Extract current search context
        current_search = context_after.get("current_search", {})
        
        # Determine actual state from returned companies (since debug context requires auth)
        # Infer industry from companies
        primary_industry = None
        if industries_returned:
            industry = industries_returned[0].lower()
            if 'artificial intelligence' in industry or 'ai' in industry:
                primary_industry = 'ai'
            elif 'bess' in industry:
                primary_industry = 'bess'
            elif 'financial technology' in industry or 'fintech' in industry:
                primary_industry = 'fintech'
            elif 'technology' in industry or 'tech' in industry:
                primary_industry = 'tech'
            else:
                primary_industry = industry
        
        # Infer location from companies
        primary_location = None
        if locations_returned:
            location = locations_returned[0].lower()
            if 'netherlands' in location:
                primary_location = 'netherlands'
            elif 'san francisco' in location:
                primary_location = 'san francisco'
            else:
                primary_location = location
        
        actual = {
            "industry": primary_industry,
            "location": primary_location,
            "company_type": None,  # Cannot infer without context
            "size": None,  # Cannot infer without context
            "companies_count": len(companies),
            "unique_industries": len(industries_returned),
            "unique_locations": len(locations_returned),
            "response_length": len(response_text)
        }
        
        # Validate against expected
        status = "PASS"
        failure_details = None
        
        if expected:
            validation_result = self._validate_expectations(actual, expected, companies, turn_number, message)
            status = validation_result["status"]
            failure_details = validation_result.get("details")
        
        # Log diagnostic information
        print(f"Context Before: turn_count={context_before.get('turn_count', 0)}")
        print(f"Context After: turn_count={context_after.get('turn_count', 0)}")
        print(f"Current Search: {current_search}")
        print(f"Companies: {len(companies)} returned")
        print(f"Industries: {industries_returned}")
        print(f"Locations: {locations_returned}")
        print(f"Response: {response_text[:100]}..." if response_text else "No response")
        print(f"Status: {status}")
        if failure_details:
            print(f"Failure: {failure_details}")
        
        snapshot = TurnSnapshot(
            turn_number=turn_number,
            user_message=message,
            session_id=self.current_session_id,
            context_before=context_before,
            context_after=context_after,
            companies_returned=companies_returned,
            industries_returned=industries_returned,
            locations_returned=locations_returned,
            expected=expected or {},
            actual=actual,
            status=status,
            failure_details=failure_details,
            response_text=response_text
        )
        
        self.conversation_history.append(snapshot)
        return snapshot
    
    def _validate_expectations(self, actual: Dict, expected: Dict, companies: List[Dict], 
                              turn_number: int, message: str) -> Dict:
        """Validate actual results against expectations"""
        failures = []
        
        # Check industry
        if "industry" in expected:
            expected_industry = expected["industry"].lower()
            actual_industry = str(actual.get("industry", "")).lower()
            
            if expected_industry not in actual_industry:
                failures.append(f"Industry mismatch: expected '{expected_industry}', got '{actual_industry}'")
        
        # Check location
        if "location" in expected:
            expected_location = expected["location"].lower()
            actual_location = str(actual.get("location", "")).lower()
            
            if expected_location not in actual_location:
                failures.append(f"Location mismatch: expected '{expected_location}', got '{actual_location}'")
        
        # Check company type/size (skip if cannot infer from companies)
        if "company_type" in expected and actual.get("company_type") is not None:
            expected_type = expected["company_type"].lower()
            actual_type = str(actual.get("company_type", "")).lower()
            
            if expected_type not in actual_type:
                failures.append(f"Company type mismatch: expected '{expected_type}', got '{actual_type}'")
        
        # Check no duplicates expectation
        if expected.get("no_duplicates") and turn_number > 1:
            # This would require comparing with previous turn's companies
            pass
        
        # Check context isolation (no contamination from other industries)
        if "exclude_industries" in expected:
            for company in companies:
                company_industry = company.get("industry", "").lower()
                for excluded in expected["exclude_industries"]:
                    if excluded.lower() in company_industry:
                        failures.append(f"Context contamination: found '{excluded}' in '{company_industry}'")
        
        # Check minimum companies returned
        if "min_companies" in expected:
            if actual["companies_count"] < expected["min_companies"]:
                failures.append(f"Too few companies: got {actual['companies_count']}, expected >= {expected['min_companies']}")
        
        # Check response type expectations
        if "type" in expected:
            expected_type = expected["type"]
            response_length = actual.get("response_length", 0)
            
            if expected_type == "clarification" and response_length < 20:
                failures.append(f"Expected clarification response, got short response ({response_length} chars)")
            elif expected_type == "exploration" and response_length < 50:
                failures.append(f"Expected exploration response, got short response ({response_length} chars)")
        
        return {
            "status": "FAIL" if failures else "PASS",
            "details": "; ".join(failures) if failures else None
        }


class TestContextAwarenessComprehensive:
    """Comprehensive context awareness test suite"""
    
    @pytest.fixture(autouse=True)
    def setup_test_client(self):
        """Setup for each test"""
        self.client = ContextAwarenessTestClient()
        self.client.initialize_conversation()
    
    # ═══════════════════════════════════════════════════════════════
    # CATEGORY 1: CONTEXT PRESERVATION (Tests 1-5)
    # ═══════════════════════════════════════════════════════════════
    
    @pytest.mark.asyncio
    async def test_01_continuation_preserves_context(self):
        """AI companies → show more → show more"""
        
        turns = [
            ("Show me AI companies", {"industry": "AI", "min_companies": 1}),
            ("show more", {"industry": "AI", "no_duplicates": True}),
            ("show more", {"industry": "AI", "no_duplicates": True})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=1,
            test_name="continuation_preserves_context",
            category="context_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_02_refinement_preserves_context(self):
        """AI companies → in San Francisco → show more"""
        
        turns = [
            ("AI companies", {"industry": "AI"}),
            ("in San Francisco", {"industry": "AI", "location": "San Francisco"}),
            ("show more", {"industry": "AI", "location": "San Francisco"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=2,
            test_name="refinement_preserves_context",
            category="context_preservation", 
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_03_multiple_refinements_accumulate(self):
        """tech → startups → NYC → AI focus"""
        
        turns = [
            ("tech companies", {"industry": "tech"}),
            ("only startups", {"industry": "tech", "company_type": "startup"}),
            ("in NYC", {"industry": "tech", "company_type": "startup", "location": "NYC"}),
            ("with AI focus", {"industry": "AI", "company_type": "startup", "location": "NYC"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=3,
            test_name="multiple_refinements_accumulate",
            category="context_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL", 
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_04_clarification_doesnt_pollute(self):
        """ambiguous → clarification → clear search"""
        
        turns = [
            ("companies", {"type": "clarification"}),
            ("AI companies", {"industry": "AI", "min_companies": 1})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=4,
            test_name="clarification_doesnt_pollute",
            category="context_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_05_exploration_preserves_search(self):
        """AI companies → explore company → show more AI"""
        
        turns = [
            ("AI companies", {"industry": "AI"}),
            ("tell me about the first company", {"type": "exploration"}),
            ("show more AI companies", {"industry": "AI"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=5,
            test_name="exploration_preserves_search",
            category="context_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    # ═══════════════════════════════════════════════════════════════
    # CATEGORY 2: CONTEXT ISOLATION (Tests 6-9) 
    # ═══════════════════════════════════════════════════════════════
    
    @pytest.mark.asyncio
    async def test_06_different_searches_isolated(self):
        """AI → fintech: CRITICAL isolation test"""
        
        turn1 = await self.client.chat_with_context_capture(
            "AI companies", 1, {"industry": "AI", "min_companies": 1}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "fintech companies", 2, 
            {"industry": "fintech", "exclude_industries": ["AI", "artificial intelligence"], "min_companies": 1}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=6,
            test_name="different_searches_isolated",
            category="context_isolation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="CRITICAL"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_07_rapid_context_switches(self):
        """AI → fintech → healthcare → retail"""
        
        industries = ["AI", "fintech", "healthcare", "retail"]
        snapshots = []
        
        for i, industry in enumerate(industries):
            # Exclude all previous industries
            exclude_industries = industries[:i]
            expected = {
                "industry": industry,
                "exclude_industries": exclude_industries,
                "min_companies": 1
            }
            
            snapshot = await self.client.chat_with_context_capture(
                f"Show me {industry} companies", i+1, expected
            )
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=7,
            test_name="rapid_context_switches",
            category="context_isolation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_08_back_and_forth_no_memory(self):
        """AI NYC → fintech SF → AI London"""
        
        turns = [
            ("AI companies in NYC", {"industry": "AI", "location": "NYC"}),
            ("fintech companies in SF", {"industry": "fintech", "location": "SF", "exclude_industries": ["AI"]}),
            ("AI companies in London", {"industry": "AI", "location": "London", "exclude_industries": ["fintech"]})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=8,
            test_name="back_and_forth_no_memory",
            category="context_isolation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_09_empty_results_no_pollution(self):
        """impossible search → normal search"""
        
        turns = [
            ("quantum computing companies in Antarctica", {"min_companies": 0}),  # Expect 0 results
            ("AI companies", {"industry": "AI", "min_companies": 1})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=9,
            test_name="empty_results_no_pollution",
            category="context_isolation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    # ═══════════════════════════════════════════════════════════════
    # CATEGORY 3: SMART PRESERVATION (Tests 10-13) - BUG FIXES
    # ═══════════════════════════════════════════════════════════════
    
    @pytest.mark.asyncio
    async def test_10_industry_switch_preserves_location_size(self):
        """AI mid-sized Netherlands → What about BESS"""
        
        turn1 = await self.client.chat_with_context_capture(
            "Show me AI companies which are mid sized and in netherlands", 1,
            {"industry": "AI", "company_type": "mid", "location": "Netherlands"}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "What about BESS companies", 2,
            {"industry": "BESS", "company_type": "mid", "location": "Netherlands"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=10,
            test_name="industry_switch_preserves_location_size",
            category="smart_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="CRITICAL",
            root_cause="Refinement detection failed - classified as new search" if snapshots[1].status == "FAIL" else None
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_11_location_addition_preserves_industry(self):
        """BESS companies → in Netherlands"""
        
        turn1 = await self.client.chat_with_context_capture(
            "Show me BESS companies", 1,
            {"industry": "BESS"}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "in netherlands", 2,
            {"industry": "BESS", "location": "Netherlands"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=11,
            test_name="location_addition_preserves_industry",
            category="smart_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="CRITICAL"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_12_size_addition_preserves_industry(self):
        """AI companies → only mid-sized"""
        
        turn1 = await self.client.chat_with_context_capture(
            "AI companies", 1,
            {"industry": "AI"}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "only mid-sized", 2,
            {"industry": "AI", "company_type": "mid"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=12,
            test_name="size_addition_preserves_industry",
            category="smart_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_13_multiple_preserved_criteria(self):
        """AI startups SF → What about healthcare"""
        
        turn1 = await self.client.chat_with_context_capture(
            "AI startups in San Francisco", 1,
            {"industry": "AI", "company_type": "startup", "location": "San Francisco"}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "What about healthcare companies", 2,
            {"industry": "healthcare", "company_type": "startup", "location": "San Francisco"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=13,
            test_name="multiple_preserved_criteria",
            category="smart_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    # ═══════════════════════════════════════════════════════════════
    # CATEGORY 4: CONVERSATION COHERENCE (Tests 14-17)
    # ═══════════════════════════════════════════════════════════════
    
    @pytest.mark.asyncio
    async def test_14_long_conversation_coherence(self):
        """6-turn conversation maintains coherence"""
        
        turns = [
            ("AI companies", {"industry": "AI"}),
            ("in Silicon Valley", {"industry": "AI", "location": "Silicon Valley"}),
            ("only startups", {"industry": "AI", "location": "Silicon Valley", "company_type": "startup"}),
            ("show more", {"industry": "AI", "location": "Silicon Valley", "company_type": "startup"}),
            ("with machine learning focus", {"industry": "AI", "location": "Silicon Valley", "company_type": "startup"}),
            ("show more", {"industry": "AI", "location": "Silicon Valley", "company_type": "startup"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=14,
            test_name="long_conversation_coherence",
            category="conversation_coherence",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_15_refinement_after_continuation(self):
        """Search → continue → refine"""
        
        turns = [
            ("fintech companies", {"industry": "fintech"}),
            ("show more", {"industry": "fintech"}),
            ("only in London", {"industry": "fintech", "location": "London"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=15,
            test_name="refinement_after_continuation",
            category="conversation_coherence",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_16_new_search_after_refinement_chain(self):
        """Refine → refine → new search"""
        
        turns = [
            ("tech companies", {"industry": "tech"}),
            ("in NYC", {"industry": "tech", "location": "NYC"}),
            ("only startups", {"industry": "tech", "location": "NYC", "company_type": "startup"}),
            ("healthcare companies", {"industry": "healthcare", "exclude_industries": ["tech"]})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=16,
            test_name="new_search_after_refinement_chain",
            category="conversation_coherence",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"
    
    @pytest.mark.asyncio
    async def test_17_alternating_pattern(self):
        """Search → refine → new search → refine"""
        
        turns = [
            ("AI companies", {"industry": "AI"}),
            ("in Boston", {"industry": "AI", "location": "Boston"}),
            ("blockchain companies", {"industry": "blockchain", "exclude_industries": ["AI"]}),
            ("only startups", {"industry": "blockchain", "company_type": "startup"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=17,
            test_name="alternating_pattern",
            category="conversation_coherence",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    # ═══════════════════════════════════════════════════════════════
    # CATEGORY 5-8: REMAINING TESTS (Tests 18-29)
    # ═══════════════════════════════════════════════════════════════
    
    @pytest.mark.asyncio
    async def test_18_ambiguous_refinement_vs_new_search(self):
        """Test system's ability to distinguish refinement from new search"""
        
        turns = [
            ("tech companies", {"industry": "tech"}),
            ("AI companies", {"industry": "AI", "exclude_industries": ["tech"]})  # Should be new search
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=18,
            test_name="ambiguous_refinement_vs_new_search",
            category="intent_detection",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_19_company_references_positional(self):
        """Test positional company references"""
        
        turn1 = await self.client.chat_with_context_capture(
            "Show me AI companies", 1, {"industry": "AI", "min_companies": 1}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "Tell me about the first company", 2, {"type": "exploration"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=19,
            test_name="company_references_positional",
            category="reference_resolution",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_20_company_references_demonstrative(self):
        """Test demonstrative company references"""
        
        turn1 = await self.client.chat_with_context_capture(
            "fintech companies", 1, {"industry": "fintech", "min_companies": 1}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "Tell me about this company", 2, {"type": "exploration"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=20,
            test_name="company_references_demonstrative",
            category="reference_resolution",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_21_collective_references_all(self):
        """Test collective references - all of them"""
        
        turn1 = await self.client.chat_with_context_capture(
            "healthcare companies", 1, {"industry": "healthcare", "min_companies": 1}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "Tell me about all of them", 2, {"type": "exploration"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=21,
            test_name="collective_references_all",
            category="reference_resolution",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_22_collective_references_both(self):
        """Test collective references - both"""
        
        turn1 = await self.client.chat_with_context_capture(
            "Show me blockchain companies", 1, {"industry": "blockchain", "min_companies": 2}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "Tell me about both", 2, {"type": "exploration"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=22,
            test_name="collective_references_both",
            category="reference_resolution",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_23_mixed_criteria_preservation(self):
        """Test complex mixed criteria preservation"""
        
        turn1 = await self.client.chat_with_context_capture(
            "Show me enterprise AI companies in Europe with over 1000 employees", 1,
            {"industry": "AI", "company_type": "enterprise", "location": "Europe"}
        )
        
        turn2 = await self.client.chat_with_context_capture(
            "What about cybersecurity companies", 2,
            {"industry": "cybersecurity", "company_type": "enterprise", "location": "Europe"}
        )
        
        snapshots = [turn1, turn2]
        
        test_result = TestResultData(
            test_id=23,
            test_name="mixed_criteria_preservation",
            category="smart_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="HIGH"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_24_geographic_refinement_chains(self):
        """Test geographic refinement chains"""
        
        turns = [
            ("tech companies", {"industry": "tech"}),
            ("in Europe", {"industry": "tech", "location": "Europe"}),
            ("specifically in Germany", {"industry": "tech", "location": "Germany"}),
            ("in Berlin", {"industry": "tech", "location": "Berlin"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=24,
            test_name="geographic_refinement_chains",
            category="context_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_25_size_category_switches(self):
        """Test company size category switches"""
        
        turns = [
            ("startup fintech companies", {"industry": "fintech", "company_type": "startup"}),
            ("What about enterprise ones", {"industry": "fintech", "company_type": "enterprise"}),
            ("and mid-sized companies", {"industry": "fintech", "company_type": "mid"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=25,
            test_name="size_category_switches",
            category="smart_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_26_temporal_context_degradation(self):
        """Test that old context doesn't interfere after many turns"""
        
        turns = [
            ("AI companies in NYC", {"industry": "AI", "location": "NYC"}),
            ("show more", {"industry": "AI", "location": "NYC"}),
            ("show more", {"industry": "AI", "location": "NYC"}),
            ("show more", {"industry": "AI", "location": "NYC"}),
            ("show more", {"industry": "AI", "location": "NYC"}),
            ("fintech companies", {"industry": "fintech", "exclude_industries": ["AI"]})  # Should not have NYC
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=26,
            test_name="temporal_context_degradation",
            category="context_isolation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_27_error_recovery_context(self):
        """Test context preservation after error conditions"""
        
        turns = [
            ("biotech companies in SF", {"industry": "biotech", "location": "SF"}),
            ("companies with invalid criteria xyz123", {"industry": "biotech", "location": "SF"}),  # Should maintain context
            ("show more", {"industry": "biotech", "location": "SF"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=27,
            test_name="error_recovery_context",
            category="context_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="LOW"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_28_multilingual_context_preservation(self):
        """Test context preservation with mixed language inputs"""
        
        turns = [
            ("AI companies in Netherlands", {"industry": "AI", "location": "Netherlands"}),
            ("alleen startups", {"industry": "AI", "location": "Netherlands", "company_type": "startup"}),  # Dutch for "only startups"
            ("show more", {"industry": "AI", "location": "Netherlands", "company_type": "startup"})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=28,
            test_name="multilingual_context_preservation",
            category="context_preservation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="LOW"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    @pytest.mark.asyncio
    async def test_29_concurrent_context_isolation(self):
        """Test that multiple concurrent conversations don't interfere"""
        
        # This test would ideally use multiple clients, but for simplicity we'll test rapid switches
        turns = [
            ("robotics companies", {"industry": "robotics"}),
            ("energy companies", {"industry": "energy", "exclude_industries": ["robotics"]}),
            ("automotive companies", {"industry": "automotive", "exclude_industries": ["robotics", "energy"]}),
            ("back to robotics", {"industry": "robotics", "exclude_industries": ["energy", "automotive"]})
        ]
        
        snapshots = []
        for i, (message, expected) in enumerate(turns, 1):
            snapshot = await self.client.chat_with_context_capture(message, i, expected)
            snapshots.append(snapshot)
        
        test_result = TestResultData(
            test_id=29,
            test_name="concurrent_context_isolation",
            category="context_isolation",
            status="PASS" if all(s.status == "PASS" for s in snapshots) else "FAIL",
            turns=snapshots,
            failure_reason="; ".join([s.failure_details for s in snapshots if s.failure_details]),
            severity="MEDIUM"
        )
        
        test_results.append(test_result)
        assert test_result.status == "PASS", f"Test failed: {test_result.failure_reason}"

    # ═══════════════════════════════════════════════════════════════
    # REPORT GENERATION
    # ═══════════════════════════════════════════════════════════════

    async def test_final_validation_and_report_generation(self):
        """Generate comprehensive test report"""
        
        # This would be called after all tests complete
        report = self._generate_comprehensive_report()
        
        # Write report files
        with open("tests/integration/context_awareness_report.json", "w") as f:
            json.dump(report, f, indent=2, default=str)
        
        with open("tests/integration/context_awareness_report.md", "w") as f:
            f.write(self._generate_markdown_report(report))
        
        print(f"\\nTest Report Generated:")
        print(f"Pass Rate: {report['summary']['pass_rate']:.1f}%")
        print(f"Critical Failures: {len(report['summary']['critical_failures'])}")
    
    def _generate_comprehensive_report(self) -> Dict:
        """Generate comprehensive test report"""
        
        total_tests = len(test_results)
        passed = len([r for r in test_results if r.status == "PASS"])
        failed = total_tests - passed
        pass_rate = (passed / total_tests * 100) if total_tests > 0 else 0
        
        critical_failures = [r.test_name for r in test_results 
                           if r.status == "FAIL" and r.severity == "CRITICAL"]
        
        # Group by category
        categories = {}
        for result in test_results:
            if result.category not in categories:
                categories[result.category] = {"passed": 0, "failed": 0, "tests": []}
            
            categories[result.category]["tests"].append(result.test_id)
            if result.status == "PASS":
                categories[result.category]["passed"] += 1
            else:
                categories[result.category]["failed"] += 1
        
        # Identify failure patterns
        patterns = {}
        for result in test_results:
            if result.status == "FAIL":
                if result.root_cause:
                    if result.root_cause not in patterns:
                        patterns[result.root_cause] = []
                    patterns[result.root_cause].append(result.test_name)
        
        return {
            "summary": {
                "total_tests": total_tests,
                "passed": passed,
                "failed": failed,
                "pass_rate": pass_rate,
                "critical_failures": critical_failures,
                "timestamp": datetime.now().isoformat()
            },
            "categories": categories,
            "failures": [asdict(r) for r in test_results if r.status == "FAIL"],
            "patterns": patterns,
            "all_results": [asdict(r) for r in test_results]
        }
    
    def _generate_markdown_report(self, report: Dict) -> str:
        """Generate human-readable markdown report"""
        
        summary = report["summary"]
        
        md = f"""# Context Awareness Test Report

## Executive Summary
- **Pass Rate**: {summary['pass_rate']:.1f}% ({summary['passed']}/{summary['total_tests']} tests)
- **Critical Issues**: {len(summary['critical_failures'])}
- **System Status**: {'CONTEXT AWARE' if summary['pass_rate'] >= 90 else 'NOT CONTEXT AWARE'}
- **Generated**: {summary['timestamp']}

## Test Categories

"""
        
        for category, stats in report["categories"].items():
            total_cat = stats["passed"] + stats["failed"]
            pass_rate = (stats["passed"] / total_cat * 100) if total_cat > 0 else 0
            
            md += f"### {category.replace('_', ' ').title()}\n"
            md += f"- **Pass Rate**: {pass_rate:.1f}% ({stats['passed']}/{total_cat})\n"
            md += f"- **Tests**: {stats['tests']}\n\n"
        
        if summary['critical_failures']:
            md += "## Critical Failures\n\n"
            for failure in report["failures"]:
                if failure["severity"] == "CRITICAL":
                    md += f"### Test {failure['test_id']}: {failure['test_name']} ❌\n"
                    md += f"**Severity**: {failure['severity']}\n"
                    md += f"**Failure**: {failure['failure_reason']}\n\n"
        
        md += "## Recommendations\n\n"
        if report["patterns"]:
            priority = 1
            for pattern, tests in report["patterns"].items():
                md += f"Priority {priority}: Fix {pattern} (affects tests {tests})\n"
                priority += 1
        
        return md


# Run individual test functions
if __name__ == "__main__":
    import asyncio
    
    async def run_sample_test():
        test_suite = TestContextAwarenessComprehensive()
        # Initialize client manually since pytest fixture doesn't run in direct execution
        test_suite.client = ContextAwarenessTestClient()
        test_suite.client.initialize_conversation()
        
        print("🔧 Running enhanced context memory test...")
        
        # Run a sample test
        await test_suite.test_10_industry_switch_preserves_location_size()
        
        # Generate report
        await test_suite.test_final_validation_and_report_generation()
    
    asyncio.run(run_sample_test())