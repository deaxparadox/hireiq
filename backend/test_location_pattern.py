#!/usr/bin/env python3

import re

def test_location_patterns():
    """Test location refinement patterns"""

    message = "just in amsterdam"  # This is what gets passed (lowercased)

    location_refinement_patterns = [
        r'(?:just|only|specifically)\s+(?:in|at|for)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
        r'(?:based|located)\s+(?:in|at)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
        r'(?:in|at)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(?:area|region|market)'
    ]

    print(f"Testing message: '{message}'")
    print()

    for i, pattern in enumerate(location_refinement_patterns):
        print(f"Pattern {i+1}: {pattern}")
        match = re.search(pattern, message)
        print(f"Match: {bool(match)}")
        if match:
            print(f"Extracted location: '{match.group(1).strip()}'")
        print("-" * 50)

    # Test what happens if we fix the pattern for lowercase
    print("\nTesting FIXED patterns (case-insensitive):")
    fixed_patterns = [
        r'(?:just|only|specifically)\s+(?:in|at|for)\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)',
        r'(?:based|located)\s+(?:in|at)\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)',
        r'(?:in|at)\s+([a-zA-Z]+(?:\s+[a-zA-Z]+)*)\s+(?:area|region|market)'
    ]

    for i, pattern in enumerate(fixed_patterns):
        print(f"Fixed Pattern {i+1}: {pattern}")
        match = re.search(pattern, message)
        print(f"Match: {bool(match)}")
        if match:
            print(f"Extracted location: '{match.group(1).strip()}'")
        print("-" * 50)

if __name__ == "__main__":
    test_location_patterns()