#!/usr/bin/env python3
"""
Automated Test Suite for 10-Dimension Mapping System
Tests extraction + dimension mapping for various query types
"""

import json
import asyncio
import sys
import os
from typing import Dict, List, Any, Optional
from datetime import datetime
import traceback

# Add the backend directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from graph.nodes.extraction import extract_with_gemini, map_to_10_dimensions
from graph.state import ConversationState

# Test data from user
TEST_QUERIES = [
    {
        "id": 1,
        "query": "Which companies have the best Glassdoor reviews in Berlin?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["reputation", "location_flexibility"]
    },
    {
        "id": 2,
        "query": "Find mission-driven healthcare companies.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["purpose_culture", "industry_alignment"]
    },
    {
        "id": 3,
        "query": "List companies that pay software engineers above $150k.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["compensation_package", "role_fit"]
    },
    {
        "id": 4,
        "query": "I want flexible hours and 4-day workweeks.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["work_life_balance"]
    },
    {
        "id": 5,
        "query": "Which fintech firms invest in employee training?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["career_growth", "industry_alignment"]
    },
    {
        "id": 6,
        "query": "Show me firms with collaborative management styles.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["leadership_management"]
    },
    {
        "id": 7,
        "query": "Stable companies with no recent layoffs.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["company_stability"]
    },
    {
        "id": 8,
        "query": "Which companies are known for high-profile clients?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["client_base_projects"]
    },
    {
        "id": 9,
        "query": "Tech firms that use Python and Kubernetes.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["tech_stack", "industry_alignment"]
    },
    {
        "id": 10,
        "query": "Show me companies with strong DEI programs.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["diversity_inclusion"]
    },
    {
        "id": 11,
        "query": "AI startups with a focus on climate impact.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["industry_alignment", "impact_values", "company_stability"]
    },
    {
        "id": 12,
        "query": "Which companies let you work remote from Spain?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["location_flexibility"]
    },
    {
        "id": 13,
        "query": "Show me companies in finance and healthcare.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["industry_alignment"]
    },
    {
        "id": 14,
        "query": "Best firms for career growth and mentorship.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["career_growth", "leadership_management"]
    },
    {
        "id": 15,
        "query": "Which companies have the highest employee satisfaction?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["reputation"]
    },
    {
        "id": 16,
        "query": "What about companies in renewable energy?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["industry_alignment"],
        "contextual": True
    },
    {
        "id": 17,
        "query": "I mean specifically ones with strong funding.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["company_stability", "growth_potential"],
        "contextual": True
    },
    {
        "id": 18,
        "query": "Find law firms with flexible remote policies.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["industry_alignment", "work_life_balance", "location_flexibility"]
    },
    {
        "id": 19,
        "query": "Are there companies that support parental leave and childcare?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["compensation_package", "work_life_balance"]
    },
    {
        "id": 20,
        "query": "Which companies are good for software engineers in Canada?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["role_fit", "location_flexibility"]
    },
    {
        "id": 32,
        "query": "I'm not sure, maybe fintech or healthcare?",
        "expected_intent": "search_companies",
        "expected_dimensions": ["industry_alignment"],
        "ambiguous": True
    },
    {
        "id": 47,
        "query": "I just want to know which companies are fun to work at.",
        "expected_intent": "search_companies",
        "expected_dimensions": ["purpose_culture", "work_life_balance"],
        "ambiguous": True
    },
]

class DimensionTestResult:
    def __init__(self):
        self.test_id: int = 0
        self.query: str = ""
        self.expected_intent: str = ""
        self.expected_dimensions: List[str] = []
        self.actual_intent: str = ""
        self.actual_dimensions: List[str] = []
        self.extracted_fields: Dict[str, Any] = {}
        self.extraction_success: bool = False
        self.extraction_confidence: float = 0.0
        self.dimension_count: int = 0
        self.intent_match: bool = False
        self.dimension_overlap: float = 0.0
        self.missing_dimensions: List[str] = []
        self.unexpected_dimensions: List[str] = []
        self.error_message: Optional[str] = None
        self.processing_time: float = 0.0

class DimensionTestRunner:
    def __init__(self):
        self.results: List[DimensionTestResult] = []
        
    def map_our_dimensions_to_expected(self, our_dimensions: Dict[str, Any]) -> List[str]:
        """
        Map our internal dimension names to the expected test dimension names
        """
        dimension_mapping = {
            # Our dimension -> Expected test dimension
            'industry_alignment': 'industry_alignment',
            'role_fit': 'role_fit', 
            'culture_match': 'purpose_culture',
            'location_flexibility': 'location_flexibility',
            'compensation_package': 'compensation_package',
            'growth_potential': 'career_growth',
            'work_life_balance': 'work_life_balance',
            'company_stability': 'company_stability',
            'tech_stack': 'tech_stack',
            'impact_values': 'impact_values',
            # Additional mappings for test expectations
            'leadership_management': 'leadership_management',
            'reputation': 'reputation',
            'diversity_inclusion': 'diversity_inclusion',
            'client_base_projects': 'client_base_projects',
        }
        
        mapped_dimensions = []
        for our_dim in our_dimensions.keys():
            if our_dim in dimension_mapping:
                mapped_dimensions.append(dimension_mapping[our_dim])
        
        return mapped_dimensions
        
    async def run_single_test(self, test_case: Dict[str, Any]) -> DimensionTestResult:
        """Run a single test case"""
        result = DimensionTestResult()
        result.test_id = test_case["id"]
        result.query = test_case["query"]
        result.expected_intent = test_case["expected_intent"]
        result.expected_dimensions = test_case["expected_dimensions"]
        
        start_time = datetime.now()
        
        try:
            # Create mock state for extraction
            state = {
                "current_message": test_case["query"],
                "thread_id": f"test_{test_case['id']}",
                "messages": [],
                "profile": {},
                "conversation_context": {},
                "pending_profile_suggestions": [],
                "user_id": None,
                "authenticated": False,
                "turn_count": 0
            }
            
            # Run extraction
            result_state = await extract_with_gemini(state)
            
            # Extract results
            extraction_metadata = result_state.get("extraction_metadata", {})
            result.extraction_success = extraction_metadata.get("success", False)
            result.actual_intent = extraction_metadata.get("intent", "unknown")
            result.extraction_confidence = extraction_metadata.get("confidence", 0.0)
            result.extracted_fields = result_state.get("extracted_fields", {})
            
            # Get dimensions if available
            dimensions = result_state.get("dimensions", {})
            result.dimension_count = len(dimensions)
            result.actual_dimensions = self.map_our_dimensions_to_expected(dimensions)
            
            # Calculate matches
            result.intent_match = result.actual_intent == result.expected_intent
            
            if result.expected_dimensions and result.actual_dimensions:
                expected_set = set(result.expected_dimensions)
                actual_set = set(result.actual_dimensions)
                overlap = len(expected_set.intersection(actual_set))
                result.dimension_overlap = overlap / len(expected_set) if expected_set else 0.0
                result.missing_dimensions = list(expected_set - actual_set)
                result.unexpected_dimensions = list(actual_set - expected_set)
            
        except Exception as e:
            result.error_message = str(e)
            print(f"❌ Test {result.test_id} failed with error: {e}")
            traceback.print_exc()
            
        finally:
            result.processing_time = (datetime.now() - start_time).total_seconds()
            
        return result
        
    async def run_all_tests(self, test_cases: List[Dict[str, Any]] = None) -> List[DimensionTestResult]:
        """Run all test cases"""
        if test_cases is None:
            test_cases = TEST_QUERIES
            
        print(f"🧪 Running {len(test_cases)} dimension mapping tests...")
        print("=" * 80)
        
        for i, test_case in enumerate(test_cases):
            print(f"🔍 Test {test_case['id']}: {test_case['query'][:60]}...")
            result = await self.run_single_test(test_case)
            self.results.append(result)
            
            # Print immediate result
            status = "✅" if result.intent_match and result.dimension_overlap >= 0.5 else "❌"
            print(f"{status} Intent: {result.actual_intent} | Dimensions: {result.dimension_count} | Overlap: {result.dimension_overlap:.1%}")
            print()
            
        return self.results
        
    def generate_report(self) -> str:
        """Generate a detailed test report"""
        if not self.results:
            return "No test results available."
            
        # Calculate summary stats
        total_tests = len(self.results)
        successful_extractions = sum(1 for r in self.results if r.extraction_success)
        intent_matches = sum(1 for r in self.results if r.intent_match)
        avg_dimension_overlap = sum(r.dimension_overlap for r in self.results) / total_tests
        avg_processing_time = sum(r.processing_time for r in self.results) / total_tests
        
        # Categorize issues
        failed_extractions = [r for r in self.results if not r.extraction_success]
        intent_mismatches = [r for r in self.results if r.extraction_success and not r.intent_match]
        poor_dimension_coverage = [r for r in self.results if r.extraction_success and r.dimension_overlap < 0.5]
        
        report = f"""
🧪 DIMENSION MAPPING TEST REPORT
{'=' * 80}

📊 SUMMARY STATISTICS
- Total Tests: {total_tests}
- Successful Extractions: {successful_extractions}/{total_tests} ({successful_extractions/total_tests:.1%})
- Intent Matches: {intent_matches}/{total_tests} ({intent_matches/total_tests:.1%})
- Average Dimension Overlap: {avg_dimension_overlap:.1%}
- Average Processing Time: {avg_processing_time:.2f}s

🚨 ISSUES IDENTIFIED

1. FAILED EXTRACTIONS ({len(failed_extractions)})
"""
        
        for result in failed_extractions:
            report += f"   ❌ Test {result.test_id}: {result.query[:50]}...\n"
            report += f"      Error: {result.error_message}\n"
            
        report += f"""
2. INTENT MISMATCHES ({len(intent_mismatches)})
"""
        for result in intent_mismatches:
            report += f"   🎯 Test {result.test_id}: Expected '{result.expected_intent}' got '{result.actual_intent}'\n"
            report += f"      Query: {result.query[:50]}...\n"
            
        report += f"""
3. POOR DIMENSION COVERAGE ({len(poor_dimension_coverage)})
"""
        for result in poor_dimension_coverage:
            report += f"   📐 Test {result.test_id}: {result.dimension_overlap:.1%} overlap\n"
            report += f"      Query: {result.query[:50]}...\n"
            report += f"      Expected: {result.expected_dimensions}\n"
            report += f"      Actual: {result.actual_dimensions}\n"
            report += f"      Missing: {result.missing_dimensions}\n"
            report += f"      Unexpected: {result.unexpected_dimensions}\n"
            
        report += """
📈 DETAILED RESULTS
"""
        for result in self.results:
            status = "✅" if result.intent_match and result.dimension_overlap >= 0.5 else "❌"
            report += f"{status} Test {result.test_id:2d}: {result.query[:40]:<40} | "
            report += f"Intent: {result.actual_intent:15} | "
            report += f"Dims: {result.dimension_count:2d} | "
            report += f"Overlap: {result.dimension_overlap:5.1%} | "
            report += f"Time: {result.processing_time:5.2f}s\n"
            
        return report

async def main():
    """Run the dimension mapping test suite"""
    print("🚀 Starting Dimension Mapping Test Suite")
    print("=" * 80)
    
    # Initialize test runner
    runner = DimensionTestRunner()
    
    # Run all tests
    await runner.run_all_tests()
    
    # Generate and print report
    report = runner.generate_report()
    print(report)
    
    # Save report to file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = f"dimension_test_report_{timestamp}.md"
    
    with open(report_file, 'w') as f:
        f.write(report)
    
    print(f"\n📄 Full report saved to: {report_file}")
    
    # Return results for further analysis
    return runner.results

if __name__ == "__main__":
    asyncio.run(main())