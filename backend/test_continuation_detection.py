#!/usr/bin/env python3

# Test continuation detection directly
import sys
sys.path.append('.')

from graph.nodes.extraction import detect_continuation_context

def test_continuation_detection():
    # Test the function directly
    message = "What about ones hiring data scientists?"
    context = {
        "current_search": {
            "target_industry": "Financial Technology",
            "intent": "search_companies"
        }
    }

    result = detect_continuation_context(message, context)
    print(f"Message: {message}")
    print(f"Context: {context}")
    print(f"Continuation result: {result}")

    print("\n" + "="*50)

    # Test different variations
    test_cases = [
        "What about ones hiring data scientists?",
        "ones that need data scientists",
        "just in Amsterdam",
        "only startups",
        "What about companies in healthcare?"
    ]

    for msg in test_cases:
        result = detect_continuation_context(msg, context)
        print(f"'{msg}' -> {result}")

if __name__ == "__main__":
    test_continuation_detection()