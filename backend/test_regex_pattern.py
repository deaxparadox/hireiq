#!/usr/bin/env python3

import re

def test_pattern_matching():
    """Test the regex patterns directly"""

    message = "what about ones hiring data scientists?"

    # This is the first pattern from detect_continuation_context
    role_addition_patterns = [
        r'(?:what about|show me|find)\s+(?:ones?|companies?)\s+(?:hiring|looking for|need|want|seeking)\s+([a-z\s]+)',
        r'(?:companies?|ones?)\s+(?:that\s+)?(?:hire|need|want|are looking for)\s+([a-z\s]+)',
        r'(?:with|for)\s+([a-z\s]+)\s+(?:roles?|positions?|jobs?)',
        r'(?:hiring|recruiting)\s+([a-z\s]+)'
    ]

    print(f"Testing message: '{message}'")
    print(f"Message lower: '{message.lower()}'")
    print()

    for i, pattern in enumerate(role_addition_patterns):
        print(f"Pattern {i+1}: {pattern}")
        match = re.search(pattern, message.lower())
        print(f"Match: {bool(match)}")
        if match:
            print(f"Extracted role: '{match.group(1).strip()}'")
            print(f"Full match: '{match.group(0)}'")
        print("-" * 50)

if __name__ == "__main__":
    test_pattern_matching()