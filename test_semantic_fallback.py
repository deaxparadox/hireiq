#!/usr/bin/env python3
"""
Semantic Fallback Testing Script

Tests pattern detection vs pattern + semantic fallback to measure improvement.
Evaluates semantic fallback coverage on semantic/blind spot queries.
"""

import asyncio
import json
import logging
from typing import Dict, List, Any
import sys
import os

# Add backend to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from graph.nodes.extraction import map_to_10_dimensions, _apply_semantic_fallback
from graph.state import ConversationState

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Test data
SEMANTIC_FALLBACK_TESTS = {
    "semantic_fallback_tests": [
        {
            "dimension": "industry_alignment",
            "pattern_queries": [
                "Show me fintech companies",
                "Looking for biotech firms"
            ],
            "semantic_queries": [
                "I want to work in digital health",
                "Find me businesses in renewable energy"
            ],
            "blind_spot_queries": [
                "green-tech ventures",
                "life sciences outfits"
            ]
        },
        {
            "dimension": "compensation_package",
            "pattern_queries": [
                "jobs with high salary",
                "roles that pay above $120k"
            ],
            "semantic_queries": [
                "positions with lucrative pay",
                "well-compensated roles"
            ],
            "blind_spot_queries": [
                "cushy gigs",
                "fat paycheck jobs"
            ]
        },
        {
            "dimension": "work_life_balance",
            "pattern_queries": [
                "companies with flexible hours",
                "jobs with good work-life balance"
            ],
            "semantic_queries": [
                "roles that let me unplug after work",
                "companies that respect personal time"
            ],
            "blind_spot_queries": [
                "chill workplaces",
                "no grind culture"
            ]
        },
        {
            "dimension": "career_growth",
            "pattern_queries": [
                "companies with promotion opportunities",
                "jobs with career advancement"
            ],
            "semantic_queries": [
                "organizations where I can climb the ladder",
                "roles that accelerate my career trajectory"
            ],
            "blind_spot_queries": [
                "rocketship startups",
                "fast-track careers"
            ]
        },
        {
            "dimension": "leadership_management",
            "pattern_queries": [
                "companies with supportive managers",
                "good leadership culture"
            ],
            "semantic_queries": [
                "firms with empowering bosses",
                "places where leaders mentor employees"
            ],
            "blind_spot_queries": [
                "no micromanagers",
                "visionary leadership"
            ]
        },
        {
            "dimension": "company_stability",
            "pattern_queries": [
                "companies with stable finances",
                "well-funded organizations"
            ],
            "semantic_queries": [
                "employers with long-term staying power",
                "organizations that aren't risky bets"
            ],
            "blind_spot_queries": [
                "bulletproof firms",
                "recession-proof employers"
            ]
        },
        {
            "dimension": "reputation",
            "pattern_queries": [
                "companies with strong brand name",
                "highly respected organizations"
            ],
            "semantic_queries": [
                "firms admired in the industry",
                "well-regarded employers"
            ],
            "blind_spot_queries": [
                "blue-chip names",
                "household name companies"
            ]
        },
        {
            "dimension": "diversity_inclusion",
            "pattern_queries": [
                "inclusive workplaces",
                "companies with strong diversity programs"
            ],
            "semantic_queries": [
                "employers where everyone feels represented",
                "workplaces that embrace different backgrounds"
            ],
            "blind_spot_queries": [
                "no boys club",
                "culturally rich companies"
            ]
        },
        {
            "dimension": "client_base_projects",
            "pattern_queries": [
                "companies with top-tier clients",
                "organizations with exciting projects"
            ],
            "semantic_queries": [
                "firms working on impactful initiatives",
                "employers with big-name customers"
            ],
            "blind_spot_queries": [
                "marquee accounts",
                "flagship projects"
            ]
        },
        {
            "dimension": "purpose_culture",
            "pattern_queries": [
                "mission-driven companies",
                "firms with strong company culture"
            ],
            "semantic_queries": [
                "workplaces that care about social impact",
                "companies where purpose matters"
            ],
            "blind_spot_queries": [
                "ethical employers",
                "values-first firms"
            ]
        }
    ]
}

def test_pattern_only_detection(message: str) -> Dict[str, Any]:
    """Test pattern-only detection (no semantic fallback)"""
    # Call the dimension mapping function with minimal input
    extracted_fields = {}  # Empty extracted fields to focus on pattern detection
    intent = "search_companies"  # Default intent
    
    # Get dimensions with pattern detection only
    dimensions = map_to_10_dimensions(extracted_fields, message, intent)
    
    # Return results with detection method tracking  
    detected = {}
    for dim_name, dim_data in dimensions.items():
        # Dimensions are detected when score > 0.2
        if dim_data.get('score', 0.0) > 0.2:
            detected[dim_name] = {
                'detected': True,
                'confidence': dim_data.get('confidence', 0.0),
                'detection_method': 'pattern',
                'patterns': dim_data.get('matches', []),
                'triggers': dim_data.get('field_triggers', [])
            }
    
    return detected

def test_pattern_plus_semantic_detection(message: str) -> Dict[str, Any]:
    """Test pattern + semantic fallback detection"""
    # First get pattern results
    extracted_fields = {}
    intent = "search_companies"
    pattern_dimensions = map_to_10_dimensions(extracted_fields, message, intent)
    
    # Then apply semantic fallback
    enhanced_dimensions = _apply_semantic_fallback(message, pattern_dimensions)
    
    # Track detection methods
    detected = {}
    for dim_name, dim_data in enhanced_dimensions.items():
        # Dimensions are detected when score > 0.2
        if dim_data.get('score', 0.0) > 0.2:
            # Determine if this was detected by pattern or semantic
            was_pattern_detected = pattern_dimensions.get(dim_name, {}).get('score', 0.0) > 0.2
            detection_method = 'pattern' if was_pattern_detected else 'semantic'
            
            detected[dim_name] = {
                'detected': True,
                'confidence': dim_data.get('confidence', 0.0),
                'detection_method': detection_method,
                'patterns': dim_data.get('matches', []),
                'triggers': dim_data.get('field_triggers', []),
                'semantic_similarity': dim_data.get('semantic_similarity', 0.0) if detection_method == 'semantic' else None
            }
    
    return detected

def analyze_test_results(test_data: Dict) -> Dict[str, Any]:
    """Analyze test results and calculate metrics"""
    results = {
        'dimensions': {},
        'summary': {
            'total_queries': 0,
            'pattern_only_detections': 0,
            'semantic_improvements': 0,
            'semantic_coverage_rate': 0.0
        }
    }
    
    for dimension_test in test_data['semantic_fallback_tests']:
        dimension = dimension_test['dimension']
        results['dimensions'][dimension] = {
            'pattern_queries': {'tested': 0, 'detected': 0},
            'semantic_queries': {'tested': 0, 'pattern_detected': 0, 'semantic_detected': 0},
            'blind_spot_queries': {'tested': 0, 'pattern_detected': 0, 'semantic_detected': 0}
        }
        
        dim_results = results['dimensions'][dimension]
        
        # Test pattern queries (should be detected by patterns)
        for query in dimension_test['pattern_queries']:
            dim_results['pattern_queries']['tested'] += 1
            results['summary']['total_queries'] += 1
            
            pattern_result = test_pattern_only_detection(query)
            semantic_result = test_pattern_plus_semantic_detection(query)
            
            if dimension in pattern_result:
                dim_results['pattern_queries']['detected'] += 1
                results['summary']['pattern_only_detections'] += 1
            
            logger.info(f"PATTERN QUERY: '{query}'")
            logger.info(f"  Pattern only: {dimension in pattern_result}")
            logger.info(f"  Pattern+Semantic: {dimension in semantic_result}")
            print()
        
        # Test semantic queries (should benefit from semantic fallback)
        for query in dimension_test['semantic_queries']:
            dim_results['semantic_queries']['tested'] += 1
            results['summary']['total_queries'] += 1
            
            pattern_result = test_pattern_only_detection(query)
            semantic_result = test_pattern_plus_semantic_detection(query)
            
            if dimension in pattern_result:
                dim_results['semantic_queries']['pattern_detected'] += 1
                results['summary']['pattern_only_detections'] += 1
            
            if dimension in semantic_result:
                dim_results['semantic_queries']['semantic_detected'] += 1
                
                # Check if this was a semantic improvement
                if dimension not in pattern_result:
                    results['summary']['semantic_improvements'] += 1
            
            logger.info(f"SEMANTIC QUERY: '{query}'")
            logger.info(f"  Pattern only: {dimension in pattern_result}")
            logger.info(f"  Pattern+Semantic: {dimension in semantic_result}")
            if dimension in semantic_result:
                method = semantic_result[dimension]['detection_method']
                logger.info(f"  Detection method: {method}")
                if method == 'semantic':
                    similarity = semantic_result[dimension]['semantic_similarity']
                    logger.info(f"  Semantic similarity: {similarity:.3f}")
            print()
        
        # Test blind spot queries (should be caught by semantic fallback)
        for query in dimension_test['blind_spot_queries']:
            dim_results['blind_spot_queries']['tested'] += 1
            results['summary']['total_queries'] += 1
            
            pattern_result = test_pattern_only_detection(query)
            semantic_result = test_pattern_plus_semantic_detection(query)
            
            if dimension in pattern_result:
                dim_results['blind_spot_queries']['pattern_detected'] += 1
                results['summary']['pattern_only_detections'] += 1
            
            if dimension in semantic_result:
                dim_results['blind_spot_queries']['semantic_detected'] += 1
                
                # Check if this was a semantic improvement
                if dimension not in pattern_result:
                    results['summary']['semantic_improvements'] += 1
            
            logger.info(f"BLIND SPOT QUERY: '{query}'")
            logger.info(f"  Pattern only: {dimension in pattern_result}")
            logger.info(f"  Pattern+Semantic: {dimension in semantic_result}")
            if dimension in semantic_result:
                method = semantic_result[dimension]['detection_method']
                logger.info(f"  Detection method: {method}")
                if method == 'semantic':
                    similarity = semantic_result[dimension]['semantic_similarity']
                    logger.info(f"  Semantic similarity: {similarity:.3f}")
            print()
    
    # Calculate semantic coverage rate
    semantic_and_blind_queries = sum(
        dim_data['semantic_queries']['tested'] + dim_data['blind_spot_queries']['tested']
        for dim_data in results['dimensions'].values()
    )
    
    if semantic_and_blind_queries > 0:
        results['summary']['semantic_coverage_rate'] = results['summary']['semantic_improvements'] / semantic_and_blind_queries
    
    return results

def print_summary_report(results: Dict[str, Any]):
    """Print a comprehensive summary report"""
    summary = results['summary']
    
    print("=" * 80)
    print("SEMANTIC FALLBACK EVALUATION REPORT")
    print("=" * 80)
    print()
    
    print("OVERALL METRICS:")
    print(f"  Total queries tested: {summary['total_queries']}")
    print(f"  Pattern-only detections: {summary['pattern_only_detections']}")
    print(f"  Semantic improvements: {summary['semantic_improvements']}")
    print(f"  Semantic coverage rate: {summary['semantic_coverage_rate']:.1%}")
    print()
    
    # Target evaluation
    target_coverage = 0.80
    meets_target = summary['semantic_coverage_rate'] >= target_coverage
    status = "✅ PASSES TARGET" if meets_target else "❌ BELOW TARGET"
    
    print(f"TARGET EVALUATION:")
    print(f"  Target: ≥{target_coverage:.0%} semantic/blind spot coverage")
    print(f"  Actual: {summary['semantic_coverage_rate']:.1%}")
    print(f"  Status: {status}")
    print()
    
    print("DIMENSION BREAKDOWN:")
    for dimension, dim_data in results['dimensions'].items():
        print(f"\n  {dimension.upper()}:")
        
        # Pattern queries
        pattern_rate = dim_data['pattern_queries']['detected'] / max(dim_data['pattern_queries']['tested'], 1)
        print(f"    Pattern queries: {dim_data['pattern_queries']['detected']}/{dim_data['pattern_queries']['tested']} ({pattern_rate:.1%})")
        
        # Semantic queries
        semantic_pattern_rate = dim_data['semantic_queries']['pattern_detected'] / max(dim_data['semantic_queries']['tested'], 1)
        semantic_total_rate = dim_data['semantic_queries']['semantic_detected'] / max(dim_data['semantic_queries']['tested'], 1)
        semantic_improvement = dim_data['semantic_queries']['semantic_detected'] - dim_data['semantic_queries']['pattern_detected']
        
        print(f"    Semantic queries: {dim_data['semantic_queries']['pattern_detected']}/{dim_data['semantic_queries']['tested']} pattern ({semantic_pattern_rate:.1%})")
        print(f"                     {dim_data['semantic_queries']['semantic_detected']}/{dim_data['semantic_queries']['tested']} total ({semantic_total_rate:.1%})")
        print(f"                     +{semantic_improvement} semantic improvement")
        
        # Blind spot queries
        blind_pattern_rate = dim_data['blind_spot_queries']['pattern_detected'] / max(dim_data['blind_spot_queries']['tested'], 1)
        blind_total_rate = dim_data['blind_spot_queries']['semantic_detected'] / max(dim_data['blind_spot_queries']['tested'], 1)
        blind_improvement = dim_data['blind_spot_queries']['semantic_detected'] - dim_data['blind_spot_queries']['pattern_detected']
        
        print(f"    Blind spot queries: {dim_data['blind_spot_queries']['pattern_detected']}/{dim_data['blind_spot_queries']['tested']} pattern ({blind_pattern_rate:.1%})")
        print(f"                       {dim_data['blind_spot_queries']['semantic_detected']}/{dim_data['blind_spot_queries']['tested']} total ({blind_total_rate:.1%})")
        print(f"                       +{blind_improvement} semantic improvement")

def main():
    """Main test execution"""
    print("Starting semantic fallback evaluation...")
    print("Testing pattern detection vs pattern + semantic fallback")
    print()
    
    # Run analysis
    results = analyze_test_results(SEMANTIC_FALLBACK_TESTS)
    
    # Print detailed results
    print_summary_report(results)
    
    # Final evaluation
    coverage_rate = results['summary']['semantic_coverage_rate']
    if coverage_rate >= 0.80:
        print("\n🎉 SUCCESS: Semantic fallback meets ≥80% coverage target!")
    else:
        print(f"\n⚠️  WARNING: Semantic fallback below target ({coverage_rate:.1%} < 80%)")
        print("Consider:")
        print("- Lowering similarity threshold")
        print("- Adding more phrases to dimension phrase banks")
        print("- Improving embedding model or preprocessing")

if __name__ == "__main__":
    main()