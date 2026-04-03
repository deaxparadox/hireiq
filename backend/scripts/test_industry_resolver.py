"""
SC-18: Test script for industry resolver.

This script tests the fuzzy matching logic with sample unmapped strings.

Usage:
    cd backend && source venv/bin/activate
    python scripts/test_industry_resolver.py
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.search.industry_resolver import get_industry_resolver
from services.search.ontology_translator import resolve_industry_key

# Test cases: strings that might not be in static dict
TEST_CASES = [
    "Blockchain Services",  # Should fuzzy match to "information"
    "AI and Machine Learning",  # Should fuzzy match to "information"
    "Food & Beverages",  # Should fuzzy match to "accommodation_food"
    "Medical Devices",  # Should fuzzy match to "healthcare_social"
    "Software Publishing",  # Should fuzzy match to "information"
    "Furniture",  # Might be unmapped (as seen in your DB)
]

def main():
    print("\n" + "="*80)
    print("SC-18 INDUSTRY RESOLVER TEST")
    print("="*80 + "\n")
    
    resolver = get_industry_resolver()
    
    for i, test_string in enumerate(TEST_CASES, 1):
        print(f"[{i}/{len(TEST_CASES)}] Testing: '{test_string}'")
        
        # Try resolver directly (no DB, just fuzzy match)
        resolved_key = resolver.resolve(test_string)
        
        if resolved_key:
            print(f"  ✅ Resolved to: '{resolved_key}'")
        else:
            print(f"  ❌ Could not resolve (below threshold 0.70)")
        
        # Try full resolution pipeline (includes all fallbacks)
        full_key = resolve_industry_key(test_string)
        
        if full_key:
            print(f"  📊 Full pipeline result: '{full_key}'")
        else:
            print(f"  📊 Full pipeline result: None (logged to unmapped_industries)")
        
        print()
    
    print("="*80)
    print("TEST COMPLETE")
    print("="*80)
    print("\n💡 Next steps:")
    print("  1. Check unmapped_industries table for strings that couldn't be resolved")
    print("  2. Run: python scripts/review_unmapped_industries.py")
    print("  3. Use --resolve for interactive mapping or --llm-batch for auto-mapping\n")


if __name__ == "__main__":
    main()
