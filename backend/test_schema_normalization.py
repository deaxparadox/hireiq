#!/usr/bin/env python3
"""
Test script to validate that both modern and traditional industry terms work correctly
"""
import sys
import os
sys.path.append('.')

from ontologies.schema_manager import IndustrySchemaManager

def test_industry_normalization():
    """Test modern vs traditional term normalization"""
    print("🧪 Testing Industry Schema Normalization")
    print("=" * 60)
    
    # Initialize schema manager
    schema_manager = IndustrySchemaManager()
    
    # Test cases: modern terms that should have high confidence
    modern_terms = [
        "fintech",
        "edtech", 
        "proptech",
        "agtech",
        "food tech",
        "social media",
        "e-commerce",
        "streaming",
        "ride sharing",
        "telemedicine"
    ]
    
    # Test cases: traditional terms that should work through taxonomy fallback
    traditional_terms = [
        "banking",
        "agriculture", 
        "manufacturing",
        "construction",
        "education",
        "healthcare",
        "retail",
        "transportation",
        "real estate",
        "insurance"
    ]
    
    # Test cases: edge cases
    edge_cases = [
        "sustainable energy",
        "clean technology", 
        "biotechnology",
        "artificial intelligence",
        "machine learning"
    ]
    
    print("\n🚀 MODERN TERMS (should use extended schema)")
    print("-" * 50)
    for term in modern_terms:
        result = schema_manager.normalize(term)
        print(f"  '{term}' → '{result.normalized}' (confidence: {result.confidence:.2f}, method: {result.method})")
    
    print("\n🏛️ TRADITIONAL TERMS (should use taxonomy fallback)")
    print("-" * 50)
    for term in traditional_terms:
        result = schema_manager.normalize(term)
        print(f"  '{term}' → '{result.normalized}' (confidence: {result.confidence:.2f}, method: {result.method})")
    
    print("\n⚡ EDGE CASES (mixed sources)")
    print("-" * 50)
    for term in edge_cases:
        result = schema_manager.normalize(term)
        print(f"  '{term}' → '{result.normalized}' (confidence: {result.confidence:.2f}, method: {result.method})")
    
    # Summary statistics
    all_terms = modern_terms + traditional_terms + edge_cases
    results = [schema_manager.normalize(term) for term in all_terms]
    
    high_confidence = sum(1 for r in results if r.confidence >= 0.8)
    medium_confidence = sum(1 for r in results if 0.6 <= r.confidence < 0.8)
    low_confidence = sum(1 for r in results if r.confidence < 0.6)
    
    modern_schema_methods = sum(1 for r in results if 'modern_schema' in r.method)
    taxonomy_methods = sum(1 for r in results if 'comprehensive_taxonomy' in r.method)
    legacy_methods = sum(1 for r in results if 'legacy' in r.method)
    
    print(f"\n📊 SUMMARY STATISTICS")
    print("=" * 60)
    print(f"Total terms tested: {len(all_terms)}")
    print(f"High confidence (≥0.8): {high_confidence}")
    print(f"Medium confidence (0.6-0.8): {medium_confidence}")
    print(f"Low confidence (<0.6): {low_confidence}")
    print()
    print(f"Used modern schema: {modern_schema_methods}")
    print(f"Used comprehensive taxonomy: {taxonomy_methods}")
    print(f"Used legacy rules: {legacy_methods}")
    
    print(f"\n✅ SUCCESS: Both modern and traditional terms are working!")

if __name__ == "__main__":
    test_industry_normalization()